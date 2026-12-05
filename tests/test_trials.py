from copy import deepcopy
import unittest

from tactics.company import establish
from tactics.experiment import Observation
from tactics.match import Format, Match
from tactics.trials import AXES, Leg, Trial, sweep, sweep_report
from tactics.lens import Lens
from tactics.movement import stride


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(33)
        self.rules = Format(rounds=2)
        self.trial = Trial(self.league, self.rules)

    def test_return_leg_inverts_labels(self):
        obs = Observation(2, 0, 4, "possession", 100, 50, 4, 3)
        direct = Leg.from_observation(obs, False)
        reverse = Leg.from_observation(obs, True)
        self.assertEqual(direct.winner, 0)
        self.assertEqual(reverse.winner, 1)
        self.assertEqual(reverse.health, -50)
        self.assertEqual(reverse.survivors, -1)

    def test_draw_translates_to_one_point_either_way(self):
        obs = Observation(9, -1, 6, "health", 20, 20, 1, 1)
        for reverse in (True, False):
            leg = Leg.from_observation(obs, reverse)
            self.assertEqual(leg.winner, -1)
            self.assertEqual(leg.points, 1)

    def test_symmetric_lineups_split_points(self):
        self.trial.run(10, 5)
        for pair in self.trial.pairs:
            self.assertEqual(pair.total, 2)
            self.assertEqual(pair.avg_margin, 0)

    def test_swap_does_not_mutate_league(self):
        before = deepcopy(self.league)
        roster = self.trial.roster(True)
        self.assertEqual(roster["clubs"][0]["title"], before["clubs"][1]["title"])
        self.trial.run(20, 2)
        self.assertEqual(self.league, before)

    def test_reverse_replay_uses_reverse_names(self):
        self.trial.run(30, 1)
        record = self.trial.replay(0, True)
        expected = self.league["clubs"][1]["members"][0]["name"]
        self.assertEqual(record["frames"][0]["pawns"][0]["name"], expected)
        self.assertEqual(record["seed"], 30)

    def test_extremes_include_valid_indices(self):
        self.assertIsNone(self.trial.extremes())
        self.trial.run(60, 6)
        worst, best = self.trial.extremes()
        self.assertLessEqual(
            self.trial.pairs[worst].total, self.trial.pairs[best].total
        )

    def test_sweep_visits_each_axis_value(self):
        data = sweep(self.league, self.rules, 8, 2, "density")
        self.assertEqual(tuple(r.value for r in data), AXES["density"])
        self.assertTrue(all(row.capacity == 8 for row in data))
        self.assertEqual(len(sweep_report(data)), len(data) + 1)

    def test_invalid_sample_size_rejected(self):
        for count in (-1, 0, 1001):
            with self.assertRaises(ValueError):
                self.trial.run(10, count)


class LensTests(unittest.TestCase):
    def setUp(self):
        self.game = Match(establish(33), 0, Format(density=0))
        self.lens = Lens(self.game)

    def test_travel_overlay_matches_legal_moves(self):
        positions = set(self.lens.travel(self.game.actor_index))
        positions.remove(self.game.actor.point)
        self.assertEqual(
            positions, {o.point for o in self.game.legal() if o.kind == "move"}
        )

    def test_contact_excludes_allies(self):
        contacts = self.lens.contacts(0)
        self.assertEqual(len(contacts), 4)
        self.assertTrue(all(self.game.pawns[c.index].side == 1 for c in contacts))
        self.assertFalse(any(c.immediate for c in contacts))

    def test_incoming_coverage_matches_attack_reach(self):
        enemy = self.game.pawns[1]
        enemy.x, enemy.y = 1, 0
        self.assertGreater(self.lens.threats(0)[self.game.actor.point], 0)
        self.assertTrue(self.lens.contacts(0)[0].immediate)

    def test_fallen_unit_does_not_threaten(self):
        p = self.game.pawns[1]
        p.x, p.y = 1, 0
        p.hp = 0
        self.assertEqual(self.lens.threats(0)[self.game.actor.point], 0)
        self.assertEqual(self.lens.travel(1), {})

    def test_carrier_stride_and_runner_specialty(self):
        plain = stride(self.game, 0)
        self.game.carrier = 0
        self.assertEqual(stride(self.game, 0), max(1, plain - 2))
        runner = stride(self.game, 2)
        self.game.carrier = 2
        self.assertEqual(stride(self.game, 2), runner)

    def test_overlay_can_show_hidden_underlying_values(self):
        values = {self.game.pawns[0].point: 3}
        raw = self.lens.overlay(values, caption="Coverage", include_members=False)
        named = self.lens.overlay(values, caption="Coverage", include_members=True)
        self.assertIn("3", raw[2].split())
        self.assertIn("A", named[2].split())

    def test_inspection_is_read_only(self):
        before = deepcopy(self.game.brief())
        self.lens.member_report(3)
        self.lens.threats(0)
        self.lens.travel(1)
        self.assertEqual(self.game.brief(), before)
