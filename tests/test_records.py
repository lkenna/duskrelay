from dataclasses import replace
import unittest

from tactics.company import establish
from tactics.coaching import POLICIES, advise
from tactics.experiment import Observation, Study, interval, median, paired_summary
from tactics.film import Film, margin
from tactics.history import Almanac, streaks
from tactics.match import Format, Match, decide
from tactics.scouting import Profile, changes, inspect_pair
from tactics.forecast import Cast, Factor, evaluate


class ExperimentTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(9)
        self.study = Study(self.league, Format(rounds=2))
        self.study.run(100, 6)

    def test_observations_keep_seed_order(self):
        self.assertEqual([r.seed for r in self.study.rows], list(range(100, 106)))
        self.assertEqual(sum(len(v) for v in self.study.group("outcome").values()), 6)

    def test_inspection_matches_observation(self):
        replay = self.study.inspect(4)
        self.assertEqual(self.study.rows[4].seed, replay["seed"])
        self.assertEqual(replay["result"], self.study.rows[4].outcome)
        self.assertGreater(len(replay["frames"]), 1)

    def test_study_isolated_from_roster_changes(self):
        before = self.study.inspect(1)
        self.league["clubs"][0]["members"][0]["tool"] = "Echo fork"
        self.assertEqual(self.study.inspect(1), before)

    def test_trial_coat_is_equipped_without_spending(self):
        other = self.study.with_gear(1, 2, "Mirror mail")
        old = self.study.league["clubs"][1]
        new = other.league["clubs"][1]
        self.assertEqual(new["members"][2]["coat"], "Mirror mail")
        self.assertNotEqual(old["members"][2]["coat"], "Mirror mail")
        self.assertEqual(old["purse"], new["purse"])

    def test_format_variant_is_independent(self):
        other = self.study.with_format(rounds=1, density=70)
        self.assertEqual(other.rules.rounds, 1)
        self.assertEqual(self.study.rules.rounds, 2)
        self.assertEqual(other.rows, [])

    def test_replacing_study_results_clears_old_rows(self):
        self.study.run(70, 1)
        self.assertEqual(len(self.study.rows), 1)
        self.assertEqual(self.study.rows[0].seed, 70)

    def test_unknown_dimension(self):
        with self.assertRaises(ValueError):
            self.study.group("name")

    def test_invalid_study_size(self):
        for count in (0, 10001):
            with self.assertRaises(ValueError):
                self.study.run(0, count)

    def test_matched_study_has_no_difference(self):
        other = self.study.with_format().run(100, 6)
        comparison = paired_summary(self.study, other)
        self.assertEqual(comparison["changed"], [])
        self.assertEqual(comparison["median_hp_change"], 0)

    def test_pairing_rejects_mismatched_seeds(self):
        other = self.study.with_format().run(101, 6)
        with self.assertRaises(ValueError):
            paired_summary(self.study, other)

    def test_pairing_classifies_result_changes(self):
        self.study.rows = [
            replace(self.study.rows[0], outcome=1),
            replace(self.study.rows[1], outcome=0),
        ]
        other = self.study.with_format()
        other.rows = [
            replace(self.study.rows[0], outcome=-1),
            replace(self.study.rows[1], outcome=1),
        ]
        summary = paired_summary(self.study, other)
        self.assertEqual(summary["changed"], [0, 1])
        self.assertEqual(summary["improved"], 1)
        self.assertEqual(summary["declined"], 1)

    def test_partial_match_cannot_be_scored(self):
        with self.assertRaises(ValueError):
            Observation.measure(Match(self.league, 0, Format()))

    def test_intervals_and_medians(self):
        self.assertIsNone(interval(0, 0))
        self.assertIsNone(median([]))
        self.assertEqual(median([9]), 9)
        self.assertEqual(median([10, 2, 9, 3]), 6)
        lower, upper = interval(50, 100)
        self.assertLess(lower, 0.5)
        self.assertGreater(upper, 0.5)
        with self.assertRaises(ValueError):
            interval(8, 7)


class FilmTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.game = Match(establish(3), 23, Format())
        cls.game.finish()
        cls.record = cls.game.brief()

    def setUp(self):
        self.film = Film(self.record)

    def test_cast_damage_matches_hp_ledger(self):
        members = self.film.members
        self.assertEqual(
            sum(m.outgoing for m in members), sum(m.incoming for m in members)
        )
        self.assertEqual(
            sum(m.restored for m in members), sum(m.healed for m in members)
        )
        for i, member in enumerate(members):
            opening = self.record["frames"][0]["pawns"][i]["hp"]
            closing = self.record["frames"][-1]["pawns"][i]["hp"]
            self.assertEqual(opening + member.healed - member.incoming, closing)

    def test_every_order_attributed_once(self):
        self.assertEqual(
            sum(m.actions for m in self.film.members), len(self.game.orders_taken)
        )
        self.assertEqual(len(self.film.moments), len(self.game.frames) - 1)

    def test_occupation_counts_arrivals(self):
        for side in (0, 1):
            moves = sum(m.moves for m in self.film.members if m.side == side)
            self.assertEqual(sum(self.film.occupation(side).values()), 4 + moves)
        total = self.film.occupation(0) + self.film.occupation(1)
        self.assertEqual(self.film.occupation(), total)

    def test_round_table_matches_closing_positions(self):
        table = list(self.film.round_table())
        self.assertEqual(table[-1]["order"], len(self.game.frames) - 1)
        self.assertEqual(table[-1]["margin"], margin(self.game.frames[-1]))

    def test_search_combines_constraints(self):
        results = self.film.search(side=1, tag="movement", first=1, last=2)
        self.assertTrue(results)
        for moment in results:
            self.assertEqual(self.film.members[moment.actor].side, 1)
            self.assertIn("movement", moment.tags)
            self.assertLessEqual(moment.round, 2)

    def test_knockouts_match_final_survivors(self):
        dead = sum(not p.hp for p in self.game.pawns)
        self.assertEqual(sum(m.knockouts for m in self.film.members), dead)
        self.assertEqual(len(self.film.search(tag="knockout")), dead)

    def test_heatmap_dimensions_match_board(self):
        heat = self.film.heatmap(None)
        self.assertEqual(len(heat), self.game.rules.height)
        self.assertTrue(
            all(len(line.split()) == self.game.rules.width for line in heat)
        )

    def test_member_search_includes_recipient(self):
        for i, member in enumerate(self.film.members):
            events = self.film.search(member=i)
            self.assertGreaterEqual(len(events), member.actions)
            self.assertTrue(all(i in e.involved for e in events))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(8)
        self.book = Almanac()
        for week in range(1, 4):
            game = Match(self.league, week, Format(rounds=2))
            game.finish()
            self.book.include(week, game.brief())

    def test_careers_accumulate_active_members(self):
        self.assertEqual(len(self.book.members), 8)
        self.assertTrue(all(m.appearances == 3 for m in self.book.members.values()))
        self.assertEqual(len(self.book.lines), 3)

    def test_leaders_sorted(self):
        ranked = self.book.leader_table("damage")
        values = [m.damage for m in ranked]
        self.assertEqual(values, sorted(values, reverse=True))
        with self.assertRaises(ValueError):
            self.book.leader_table("password")

    def test_filter_known_and_absent_objectives(self):
        self.assertEqual(self.book.filter(objective="relay"), self.book.lines)
        self.assertEqual(self.book.filter(objective="elimination"), [])

    def test_streaks_require_consecutive_fixture_numbers(self):
        base = self.book.lines[0]
        rows = [
            replace(base, week=i, result=r)
            for i, r in [(1, 0), (2, 0), (4, 0), (5, -1)]
        ]
        runs = streaks(rows)
        self.assertEqual(
            [(r.first, r.last, r.result) for r in runs],
            [(1, 2, 0), (4, 4, 0), (5, 5, -1)],
        )

    def test_same_week_rejected(self):
        with self.assertRaises(ValueError):
            self.book.include(3, {})

    def test_empty_report(self):
        self.assertEqual(Almanac().report(["A", "B"]), ["No scored fixtures."])


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(0)
        self.member = self.league["clubs"][0]["members"][0]
        self.profile = Profile.of(self.member)

    def test_preview_shows_burden_and_protection(self):
        updated = Profile.of(dict(self.member, coat="Mirror mail"))
        self.assertGreater(updated.guard, self.profile.guard)
        self.assertLess(updated.stride, self.profile.stride)
        self.assertTrue(
            any("stride" in line for line in changes(self.profile, updated))
        )

    def test_preview_reach(self):
        result = inspect_pair(self.profile, self.profile, ".", False, 5)
        self.assertIn("Out of range", result[0])
        hit = inspect_pair(self.profile, self.profile, ".", False, 1)
        self.assertIn("Expected damage", hit[-1])

    def test_attack_factors_match_actual_forecast(self):
        game = Match(self.league, 1, Format())
        target = game.pawns[0]
        cast = evaluate(game.actor, target, game.rows, game.conditions)
        self.assertEqual(game.forecast(0), (cast.chance, cast.minimum, cast.maximum))

    def test_damage_floor(self):
        cast = Cast("one", "two", (Factor("aim", 200),), (Factor("armor", -12),))
        self.assertEqual(cast.chance, 96)
        self.assertEqual(cast.minimum, 1)
        self.assertEqual(cast.maximum, 1)

    def test_coaching_explanation_selects_same_order(self):
        game = Match(self.league, 4, Format())
        options = game.legal()
        ranked = advise(game, options)
        self.assertEqual(ranked[0].order, decide(game, options))
        self.assertTrue(all(c.reasons for c in ranked))
        self.assertEqual(set(c.order for c in ranked), set(options))

    def test_each_policy_completes_with_legal_orders(self):
        for policy in POLICIES:
            self.league["clubs"][0]["policy"] = policy
            game = Match(self.league, 94, Format(rounds=1))
            while game.result() is None:
                orders = game.legal()
                game.apply(decide(game, orders))
            self.assertIn(game.result(), (-1, 0, 1))
