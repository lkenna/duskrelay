import unittest

from tactics.checkpoints import pack, unpack
from tactics.company import establish
from tactics.match import Format, Match
from tactics.scouting import Profile
from tactics.training import Practice
from tactics.validation import InvalidRecord, validate_league


class PracticeTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(82)
        self.clubs = self.league["clubs"]

    def game(self):
        return Match(self.league, 4, Format(density=0))

    def test_old_roster_defaults(self):
        m = self.clubs[0]["members"][0]
        self.assertNotIn("practice", m)
        practice = Practice.from_member(m)
        self.assertEqual(practice.unused, 3)
        self.assertEqual(practice.aim_bonus, 0)
        self.assertEqual(self.game().actor.practice, practice)

    def test_practice_budget(self):
        for values in ([1, 1, 2], [True, 0, 0], [-1, 0, 0], [0.5, 0, 0], ["3", 0, 0]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                Practice(*values)

    def test_unspent_points(self):
        self.assertEqual(Practice(0, 1, 0).unused, 2)
        self.assertEqual(Practice(1, 1, 1).unused, 0)
        self.assertEqual(Practice(2, 0, 0).ranks(), [2, 0, 0])

    def test_invalid_saved_training(self):
        for values in (None, [], [2, 2, 0], {"focus": 1}):
            self.clubs[1]["members"][0]["practice"] = values
            with self.assertRaises(InvalidRecord):
                validate_league(self.league)

    def test_focus_increases_accuracy(self):
        original = self.game().forecast(1)
        self.clubs[0]["members"][0]["practice"] = [2, 0, 0]
        updated = self.game().forecast(1)
        self.assertEqual(updated[0], original[0] + 6)
        self.assertEqual(updated[1:], original[1:])

    def test_drive_raises_impact(self):
        original = self.game().forecast(1)
        self.clubs[0]["members"][0]["practice"] = [0, 2, 0]
        updated = self.game().forecast(1)
        self.assertEqual(updated[0], original[0])
        self.assertEqual(updated[1], original[1] + 2)

    def test_ward_reduces_incoming_impact(self):
        original = self.game().forecast(1)
        self.clubs[1]["members"][0]["practice"] = [0, 0, 2]
        updated = self.game().forecast(1)
        self.assertEqual(updated[2], original[2] - 2)

    def test_sheet_matches_battle(self):
        member = self.clubs[0]["members"][0]
        old = Profile.of(member)
        member["practice"] = [1, 1, 1]
        new = Profile.of(member)
        self.assertEqual(new.guard, old.guard + 1)
        self.assertEqual(new.force, old.force + 1)
        self.assertEqual(new.accuracy, old.accuracy + 3)
        self.assertEqual(new.pawn(0, 0, 0).practice, self.game().actor.practice)

    def test_checkpoint_preserves_practice(self):
        self.clubs[0]["members"][1]["practice"] = [0, 1, 2]
        game = self.game()
        game.auto()
        roster, resumed = unpack(pack(self.league, game))
        self.assertEqual(resumed.pawns[2].practice, Practice(0, 1, 2))
        self.assertEqual(roster, self.league)

    def test_invalid_recorded_ranks_rejected(self):
        from tactics.validation import validate_replay

        game = self.game()
        game.finish()
        film = game.brief()
        film["frames"][0]["pawns"][0]["practice"]["drive"] = 9
        with self.assertRaisesRegex(InvalidRecord, "practice"):
            validate_replay(film)
