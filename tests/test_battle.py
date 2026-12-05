"""Behavior checks around the exact move, attack and scoring rules."""

import unittest

from tactics.company import establish
from tactics.match import Format, Match, Order, decide


class RuleTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(2)
        self.game = Match(self.league, 0, Format(density=0))

    def adjacent(self):
        actor = self.game.actor
        enemy = self.game.pawns[1]
        enemy.x, enemy.y = actor.x + 1, actor.y
        return enemy

    def test_deployment_order_alternates_companies(self):
        sides = []
        for _ in range(8):
            sides.append(self.game.actor.side)
            self.game.apply(Order("brace"))
        self.assertEqual(sides, [0, 1] * 4)
        self.assertEqual(self.game.round, 2)

    def test_second_side_can_open(self):
        game = Match(self.league, 1, Format())
        self.assertEqual(game.actor.side, 1)
        self.assertEqual(game.round, 1)

    def test_illegal_action_keeps_state(self):
        before = self.game.brief()
        with self.assertRaises(ValueError):
            self.game.apply(Order("move", point=(100, -1)))
        self.assertEqual(before, self.game.brief())
        self.assertEqual(self.game.orders_taken, [])

    def test_only_one_move_before_action(self):
        move = next(o for o in self.game.legal() if o.kind == "move")
        self.game.apply(move)
        self.assertEqual(self.game.actor_index, 0)
        self.assertEqual(self.game.actor.point, move.point)
        self.assertNotIn("move", [o.kind for o in self.game.legal()])
        self.game.apply(Order("brace"))
        self.assertEqual(self.game.actor_index, 1)
        self.assertFalse(self.game.moved)

    def test_occupied_position_excluded(self):
        ally = self.game.pawns[2]
        ally.x, ally.y = 1, 0
        self.assertNotIn(Order("move", point=ally.point), self.game.legal())

    def test_bracing_ends_on_next_activation(self):
        defender = self.game.actor
        self.game.apply(Order("brace"))
        self.assertTrue(defender.braced)
        for _ in range(7):
            self.game.apply(Order("brace"))
        self.assertIs(self.game.actor, defender)
        self.assertFalse(defender.braced)

    def test_attack_only_on_live_opposing_units(self):
        enemy = self.adjacent()
        orders = self.game.legal()
        self.assertIn(Order("cast", target=1), orders)
        self.assertNotIn(Order("cast", target=0), orders)
        enemy.hp = 0
        self.assertNotIn(Order("cast", target=1), self.game.legal())

    def test_cast_consumes_activation_and_respects_bounds(self):
        target = self.adjacent()
        hp = target.hp
        chance, low, high = self.game.forecast(1)
        self.game.apply(Order("cast", target=1))
        self.assertIn(hp - target.hp, [0, *range(low, high + 1)])
        self.assertEqual(self.game.actor_index, 1)

    def test_mend_never_exceeds_maximum(self):
        self.game.clock = 4
        caller = self.game.actor
        target = self.game.pawns[0]
        target.x, target.y = caller.x + 1, caller.y
        target.hp -= 2
        self.game.apply(Order("mend", target=0))
        self.assertEqual(target.hp, target.max_hp)
        self.assertIn("2 HP", self.game.last_event)

    def test_mend_cannot_revive(self):
        self.game.clock = 4
        target = self.game.pawns[0]
        target.x, target.y = self.game.actor.x + 1, self.game.actor.y
        target.hp = 0
        self.assertNotIn(Order("mend", target=0), self.game.legal())

    def test_keeper_cannot_mend(self):
        ally = self.game.pawns[2]
        ally.x, ally.y = 1, 0
        ally.hp -= 1
        self.assertNotIn(Order("mend", target=2), self.game.legal())

    def test_runner_can_deliver(self):
        self.game.clock = 2
        actor = self.game.actor
        actor.x, actor.y = self.game.rules.width - 2, 3
        self.game.carrier = self.game.actor_index
        self.game.signal = actor.point
        order = Order("move", point=(actor.x + 1, actor.y))
        self.game.apply(order)
        self.assertEqual(self.game.delivered, 0)
        self.assertEqual(self.game.result(), 0)
        self.assertEqual(self.game.legal(), [])

    def test_elimination_ignores_signal(self):
        game = Match(self.league, 0, Format(objective="elimination", density=0))
        game.actor.x, game.actor.y = game.signal[0] - 1, game.signal[1]
        game.apply(Order("move", point=game.signal))
        self.assertIsNone(game.carrier)
        self.assertIsNone(game.result())

    def test_pickup_changes_carrier(self):
        game = self.game
        game.actor.x, game.actor.y = game.signal[0] - 1, game.signal[1]
        game.apply(Order("move", point=game.signal))
        self.assertEqual(game.carrier, game.actor_index)
        self.assertEqual(game.signal, game.actor.point)

    def test_defeated_carrier_drops_signal(self):
        target = self.adjacent()
        target.hp = 1
        self.game.carrier = 1
        self.game.signal = target.point
        self.game.rng.seed(1)
        self.game.apply(Order("cast", target=1))
        self.assertEqual(target.hp, 0)
        self.assertIsNone(self.game.carrier)
        self.assertEqual(self.game.signal, target.point)
        self.assertEqual(self.game.actor_index, 2)

    def test_timeout_possession_beats_health(self):
        game = self.game
        game.clock = 8 * game.rules.rounds
        game.carrier = 0
        game.pawns[0].hp = 1
        self.assertEqual(game.result(), 0)

    def test_timeout_equal_health_draw(self):
        self.game.clock = 8 * self.game.rules.rounds
        self.assertEqual(self.game.result(), -1)
        self.game.pawns[0].hp -= 1
        self.assertEqual(self.game.result(), 1)

    def test_elimination_before_round_limit(self):
        for p in self.game.pawns:
            if p.side == 1:
                p.hp = 0
        self.assertEqual(self.game.result(), 0)

    def test_no_orders_after_result(self):
        self.game.delivered = 1
        with self.assertRaises(ValueError):
            self.game.apply(Order("brace"))

    def test_zone_of_reach_respects_walls(self):
        self.game.actor.tool = "Thread spool"
        self.game.pawns[1].x, self.game.pawns[1].y = 3, 0
        rows = self.game.rows
        rows[0] = ".#." + rows[0][3:]
        self.assertNotIn(Order("cast", target=1), self.game.legal())
        rows[0] = "." * self.game.rules.width
        self.assertIn(Order("cast", target=1), self.game.legal())

    def test_bot_choices_are_all_legal(self):
        while self.game.result() is None:
            orders = self.game.legal()
            self.game.apply(decide(self.game, orders))
        self.assertGreater(len(self.game.frames), 1)

    def test_batch_and_hand_paths_agree(self):
        clone = Match(self.league, self.game.seed, self.game.rules, record=False)
        while self.game.result() is None:
            orders = self.game.legal()
            self.game.apply(decide(self.game, orders))
        self.assertEqual(self.game.result(), clone.finish())
        self.assertEqual(self.game.pawns, clone.pawns)
        self.assertEqual(clone.frames, [])
        self.assertEqual(clone.orders_taken, [])

    def test_frame_is_independent_of_mutation(self):
        hp = self.game.frames[0]["pawns"][0]["hp"]
        self.game.pawns[0].hp = 1
        self.assertEqual(self.game.frames[0]["pawns"][0]["hp"], hp)


class ConfigurationTests(unittest.TestCase):
    def test_supported_dimensions(self):
        for width in (9, 11, 13, 15):
            for height in (7, 9, 11):
                with self.subTest(width=width, height=height):
                    rule = Format(width=width, height=height)
                    game = Match(establish(1), 2, rule)
                    self.assertEqual(len(game.rows), height)
                    self.assertTrue(all(len(row) == width for row in game.rows))

    def test_unknown_parameters_rejected(self):
        for kw in (
            dict(width=8),
            dict(height=5),
            dict(rounds=0),
            dict(rounds=41),
            dict(density=-1),
            dict(density=81),
            dict(objective="fetch"),
            dict(pattern="missing"),
            dict(climate="ice"),
        ):
            with self.subTest(kw=kw), self.assertRaises(ValueError):
                Format(**kw)
