import contextlib
from io import StringIO
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tactics import terminal
from tactics.__main__ import club_menu, configure, desk_menu
from tactics.company import establish
from tactics.match import Format, Match
from tactics.storage import Desk


class InputTests(unittest.TestCase):
    def test_choose_retries_after_bad_selection(self):
        with patch(
            "builtins.input", side_effect=["?", "0", "5", "2"]
        ), contextlib.redirect_stdout(StringIO()):
            self.assertEqual(terminal.choose("Menu", ["first", "second"]), 1)

    def test_number_accepts_bounds(self):
        with patch(
            "builtins.input", side_effect=["-1", "99", "0"]
        ), contextlib.redirect_stdout(StringIO()):
            self.assertEqual(terminal.number("Round", 0, 4), 0)

    def test_render_shows_members_both_sides_and_signal(self):
        game = Match(establish(2), 5, Format())
        text = StringIO()
        with contextlib.redirect_stdout(text):
            terminal.render(game.rows, game.frames[0], game.rules.objective)
        output = text.getvalue()
        self.assertIn("@", output)
        self.assertIn("Uppercase", output)
        self.assertTrue(all(p.name in output for p in game.pawns))

    def test_manual_move_then_autoplay(self):
        game = Match(establish(4), 0, Format(rounds=2))
        commands = iter(("move", "destination", "Autoplay to result"))

        def select(title, options):
            value = next(commands)
            return 0 if value == "destination" else options.index(value)

        with patch(
            "tactics.terminal.choose", side_effect=select
        ), contextlib.redirect_stdout(StringIO()):
            self.assertEqual(terminal.play(game), "complete")
        self.assertEqual(game.orders_taken[0].kind, "move")
        self.assertIsNotNone(game.result())

    def test_player_can_leave_unscored(self):
        game = Match(establish(2), 0, Format())
        with patch(
            "tactics.terminal.choose",
            side_effect=lambda title, opts: opts.index("Leave unscored"),
        ), contextlib.redirect_stdout(StringIO()):
            self.assertEqual(terminal.play(game), "leave")
        self.assertIsNone(game.result())

    def test_suspend_returns_before_autoplay(self):
        game = Match(establish(2), 0, Format())
        with patch(
            "tactics.terminal.choose",
            side_effect=lambda title, opts: opts.index("Suspend fixture"),
        ), contextlib.redirect_stdout(StringIO()):
            self.assertEqual(terminal.play(game), "suspend")
        self.assertEqual(game.orders_taken, [])

    def test_replay_scrubbing_clamps_and_jumps(self):
        game = Match(establish(9), 2, Format(rounds=1))
        game.finish()
        positions = []

        def draw(rows, frame, objective):
            positions.append(frame["event"])

        with patch("tactics.terminal.render", side_effect=draw), patch(
            "tactics.terminal.choose", side_effect=[1, 0, 2, 4]
        ), patch("tactics.terminal.number", return_value=len(game.frames) - 1):
            terminal.review(game.brief())
        self.assertEqual(positions, [game.frames[i]["event"] for i in (0, 0, 1, -1)])

    def test_rules_reach_game(self):
        with patch("tactics.__main__.choose", side_effect=[2, 1, 1, 3, 2]), patch(
            "tactics.__main__.number", side_effect=[8, 70]
        ):
            rules = configure(Format())
        self.assertEqual((rules.width, rules.height), (13, 9))
        self.assertEqual((rules.rounds, rules.density), (8, 70))
        self.assertEqual(rules.objective, "elimination")
        self.assertEqual(rules.climate, "upland")


class DeskFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.desk = Desk(self.temp.name)
        self.addCleanup(self.desk.close)

    def test_manage_purchase_then_equip(self):
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.__main__.choose", side_effect=[0, 0, 0]
        ):
            club_menu(self.desk)
        club = self.desk.read()["clubs"][0]
        item = club["bag"][0]
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.__main__.choose", side_effect=[0, 1, 0, 0]
        ):
            club_menu(self.desk)
        after = self.desk.read()["clubs"][0]
        self.assertEqual(after["members"][0]["tool"], item)
        self.assertEqual(after["purse"], club["purse"])

    def test_manage_lineup(self):
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.__main__.choose", side_effect=[1, 2, 1, 0]
        ):
            club_menu(self.desk)
        self.assertEqual(self.desk.read()["clubs"][1]["active"], [0, 4, 2, 3])

    def test_select_policy(self):
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.__main__.choose", side_effect=[1, 6, 1]
        ):
            club_menu(self.desk)
        self.assertEqual(self.desk.read()["clubs"][1]["policy"], "courier")

    def test_play_settle_view_available_after_restart(self):
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.__main__.choose", side_effect=[0, 5]
        ), patch(
            "tactics.terminal.choose",
            side_effect=lambda title, opts: opts.index("Autoplay to result"),
        ):
            desk_menu(self.desk, Format(rounds=2))
        second = Desk(self.temp.name)
        self.addCleanup(second.close)
        self.assertEqual(second.read()["week"], 2)
        self.assertIn(second.replay(1)["result"], (-1, 0, 1))

    def test_suspension_survives_fresh_connection(self):
        from tactics.fixtures import play_fixture
        from tactics.checkpoints import Bookmarks

        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.terminal.choose",
            side_effect=lambda title, opts: opts.index("Suspend fixture"),
        ):
            play_fixture(self.desk, Format(rounds=2))
        other = Desk(self.temp.name)
        self.addCleanup(other.close)
        self.assertIsNotNone(Bookmarks(other).read())
        with contextlib.redirect_stdout(StringIO()), patch(
            "tactics.fixtures.choose", return_value=0
        ), patch(
            "tactics.terminal.choose",
            side_effect=lambda title, opts: opts.index("Autoplay to result"),
        ):
            play_fixture(other, Format())
        self.assertEqual(other.read()["week"], 2)
        self.assertIsNone(Bookmarks(other).read())

    def test_empty_history_returns_to_desk(self):
        text = StringIO()
        with contextlib.redirect_stdout(text), patch(
            "tactics.__main__.choose", side_effect=[4, 5]
        ):
            desk_menu(self.desk, Format())
        self.assertIn("Finish a fixture", text.getvalue())


class ProcessTests(unittest.TestCase):
    def invoke(self, home, arguments, data=""):
        return subprocess.run(
            [sys.executable, "-m", "tactics", "--home", home, *arguments],
            cwd=Path(__file__).resolve().parents[1],
            input=data,
            text=True,
            capture_output=True,
            timeout=30,
        )

    def test_fresh_launch_and_quit(self):
        with TemporaryDirectory() as home:
            process = self.invoke(home, [], "6\n")
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertIn("Week 1", process.stdout)
            self.assertIn("Play next fixture", process.stdout)

    def test_eof_leaves_cleanly(self):
        with TemporaryDirectory() as home:
            process = self.invoke(home, [])
            self.assertEqual(process.returncode, 0, process.stderr)
            self.assertIn("League closed.", process.stdout)

    def test_cli_seed_reproduces_aggregate(self):
        with TemporaryDirectory() as home:
            options = [
                "--batch",
                "8",
                "--seed",
                "319",
                "--objective",
                "elimination",
                "--rounds",
                "3",
                "--climate",
                "upland",
                "--pattern",
                "foundry",
            ]
            one = self.invoke(home, options)
            two = self.invoke(home, options)
            self.assertEqual(one.returncode, 0, one.stderr)
            self.assertEqual(one.stdout, two.stdout)
            self.assertIn("8 matches", one.stdout)
            self.assertIn("elimination", one.stdout)

    def test_cli_invalid_round_limit(self):
        with TemporaryDirectory() as home:
            process = self.invoke(home, ["--rounds", "0"])
            self.assertNotEqual(process.returncode, 0)
            self.assertIn("Rounds", process.stderr)
