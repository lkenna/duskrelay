from argparse import ArgumentParser
from tempfile import TemporaryDirectory
import unittest

from tactics.cli_studies import add_simulation_arguments, run_cli_study, selected_format
from tactics.match import Format
from tactics.preferences import Preferences
from tactics.storage import Desk


class PreferenceTests(unittest.TestCase):
    def setUp(self):
        self.home = TemporaryDirectory()
        self.addCleanup(self.home.cleanup)
        self.desk = Desk(self.home.name)
        self.addCleanup(self.desk.close)
        self.prefs = Preferences(self.desk)

    def test_defaults_and_reset(self):
        self.assertEqual(self.prefs.rules(), Format())
        self.prefs.store(Format(climate="coastal"))
        self.assertEqual(self.prefs.rules().climate, "coastal")
        self.prefs.reset()
        self.assertEqual(self.prefs.rules(), Format())

    def test_new_process_connection_reads_settings(self):
        new = Format(width=15, height=9, objective="elimination", climate="variable")
        self.prefs.store(new)
        other = Desk(self.home.name)
        self.addCleanup(other.close)
        self.assertEqual(Preferences(other).rules(), new)

    def test_overrides_preserve_preferences(self):
        self.prefs.store(Format(rounds=8, pattern="foundry"))
        result = self.prefs.overrides({"rounds": 5, "pattern": None})
        self.assertEqual(result.rounds, 5)
        self.assertEqual(result.pattern, "foundry")
        self.assertEqual(self.prefs.rules().rounds, 8)

    def test_unknown_field_rejected(self):
        with self.assertRaises(ValueError):
            self.prefs.overrides({"unknown": 1})

    def test_invalid_saved_configuration(self):
        self.desk.db.execute("INSERT INTO preferences VALUES ('rules','[]')")
        with self.assertRaisesRegex(ValueError, "Invalid saved"):
            self.prefs.rules()

    def test_changing_rules_does_not_touch_roster(self):
        starting = self.desk.read()
        self.prefs.store(Format(rounds=40, density=78))
        self.assertEqual(self.desk.read(), starting)

    def test_paired_cli_reads_preferences(self):
        parser = ArgumentParser()
        add_simulation_arguments(parser)
        self.prefs.store(Format(rounds=1))
        args = parser.parse_args(["--paired", "2", "--seed", "5"])
        rules = selected_format(self.prefs, args)
        lines = run_cli_study(self.desk.read(), rules, args)
        self.assertIn("2 paired fields", " ".join(lines))
        self.assertIn("Starting seed 5", lines)

    def test_sweep_report_identifies_axis_and_first_seed(self):
        parser = ArgumentParser()
        add_simulation_arguments(parser)
        args = parser.parse_args(
            ["--paired", "1", "--seed", "11", "--sweep", "objective"]
        )
        lines = run_cli_study(self.desk.read(), Format(rounds=1), args)
        self.assertIn("objective sweep", lines[0])
        self.assertIn("relay", lines[2])
        self.assertIn("elimination", lines[3])
