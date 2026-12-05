import json
from tempfile import TemporaryDirectory
import unittest

from tactics.checkpoints import (
    Bookmarks,
    deserialize_order,
    digest,
    pack,
    serialize_order,
    state_key,
    unpack,
)
from tactics.company import purchase
from tactics.fixtures import persist_result
from tactics.match import Format, Match, Order
from tactics.storage import Desk
from tactics.validation import InvalidRecord, validate_league, validate_replay


class PersistenceTests(unittest.TestCase):
    def setUp(self):
        self.root = TemporaryDirectory()
        self.addCleanup(self.root.cleanup)
        self.desk = Desk(self.root.name)
        self.addCleanup(self.desk.close)
        self.book = Bookmarks(self.desk)
        self.league = self.desk.read()
        self.game = Match(self.league, 14, Format())

    def test_rollback_on_validation_failure(self):
        with self.assertRaises(InvalidRecord):
            with self.desk.edit() as current:
                current["clubs"][1]["purse"] = -100
        self.assertEqual(self.desk.read(), self.league)

    def test_rollback_on_user_interruption(self):
        with self.assertRaises(KeyboardInterrupt):
            with self.desk.edit() as current:
                purchase(current, 0, "Thread spool")
                raise KeyboardInterrupt
        self.assertEqual(self.desk.read(), self.league)

    def test_two_connections_share_committed_values(self):
        other = Desk(self.root.name)
        self.addCleanup(other.close)
        with self.desk.edit() as current:
            purchase(current, 0, "Thread spool")
        self.assertEqual(other.read(), self.desk.read())
        self.assertEqual(other.read()["clubs"][0]["bag"], ["Thread spool"])

    def test_resume_same_rng_after_manual_move(self):
        move = next(o for o in self.game.legal() if o.kind == "move")
        self.game.apply(move)
        revision = self.book.keep(self.league, self.game, None)
        resumed_league, resumed, new_revision = self.book.resume()
        self.assertEqual(revision, new_revision)
        self.assertEqual(state_key(self.game), state_key(resumed))
        self.assertEqual(resumed_league, self.league)
        self.game.finish()
        resumed.finish()
        self.assertEqual(resumed.brief(), self.game.brief())

    def test_replay_and_rewards_commit_together(self):
        self.game.finish()
        persist_result(self.desk, self.book, self.league, self.game, None)
        live = self.desk.read()
        self.assertEqual(live["week"], 2)
        self.assertEqual(len(live["ledger"]), 2)
        replay = self.desk.replay(1)
        self.assertEqual(replay["result"], self.game.result())
        self.assertEqual(len(replay["frames"]), len(self.game.frames))
        validate_replay(replay)

    def test_double_settlement_rejected(self):
        self.game.finish()
        persist_result(self.desk, self.book, self.league, self.game, None)
        with self.assertRaises(ValueError):
            persist_result(self.desk, self.book, self.league, self.game, None)
        self.assertEqual(self.desk.read()["week"], 2)

    def test_settlement_rejects_changed_roster(self):
        self.game.finish()
        with self.desk.edit() as current:
            purchase(current, 1, "Echo fork")
        with self.assertRaises(ValueError):
            persist_result(self.desk, self.book, self.league, self.game, None)
        self.assertEqual(self.desk.read()["week"], 1)
        with self.assertRaises(ValueError):
            self.desk.replay(1)

    def test_failure_to_write_replay_preserves_bookmark(self):
        revision = self.book.keep(self.league, self.game, None)
        self.game.finish()
        self.game.frames[0]["signal"] = (-1, 0)
        with self.assertRaises(InvalidRecord):
            persist_result(self.desk, self.book, self.league, self.game, revision)
        self.assertEqual(self.desk.read(), self.league)
        self.assertEqual(self.book.read().revision, revision)

    def test_newer_checkpoint_survives_stale_writer(self):
        first = self.book.keep(self.league, self.game, None)
        self.game.auto()
        second = self.book.keep(self.league, self.game, first)
        self.assertNotEqual(first, second)
        with self.assertRaises(ValueError):
            self.book.clear(first)
        self.assertEqual(self.book.read().revision, second)

    def test_completed_fixture_cannot_be_suspended(self):
        self.game.finish()
        with self.assertRaises(ValueError):
            self.book.keep(self.league, self.game, None)

    def test_unscored_match_cannot_be_settled(self):
        with self.assertRaises(ValueError):
            persist_result(self.desk, self.book, self.league, self.game, None)
        self.assertEqual(self.desk.read(), self.league)

    def test_resume_requires_same_roster(self):
        self.book.keep(self.league, self.game, None)
        with self.desk.edit() as current:
            purchase(current, 1, "Glint rod")
        with self.assertRaises(ValueError):
            self.book.resume()

    def test_settlement_clears_bookmark(self):
        revision = self.book.keep(self.league, self.game, None)
        self.game.finish()
        persist_result(self.desk, self.book, self.league, self.game, revision)
        self.assertIsNone(self.book.read())


class CheckpointTests(unittest.TestCase):
    def setUp(self):
        from tactics.company import establish

        self.league = establish(91)
        self.game = Match(self.league, 44, Format())

    def test_encoding_round_trip(self):
        for order in (
            Order("brace"),
            Order("cast", 3),
            Order("mend", 2),
            Order("move", point=(3, 2)),
        ):
            self.assertEqual(deserialize_order(serialize_order(order)), order)

    def test_unrecognized_or_malformed_orders(self):
        for bad in (
            [],
            {},
            ["turn"],
            ["move"],
            ["move", True, 2],
            ["cast", 8],
            ["brace", 0],
        ):
            with self.subTest(data=bad), self.assertRaises(InvalidRecord):
                deserialize_order(bad)

    def test_portable_checkpoint(self):
        for _ in range(6):
            self.game.auto()
        body = json.loads(json.dumps(pack(self.league, self.game)))
        roster, game = unpack(body)
        self.assertEqual(roster, self.league)
        self.assertEqual(state_key(game), state_key(self.game))

    def test_tampered_seed_detected(self):
        body = pack(self.league, self.game)
        body["seed"] += 2
        with self.assertRaises(InvalidRecord):
            unpack(body)

    def test_out_of_turn_order_detected(self):
        body = pack(self.league, self.game)
        body["orders"] = [["cast", 7]]
        with self.assertRaisesRegex(InvalidRecord, "orders"):
            unpack(body)

    def test_too_many_orders(self):
        body = pack(self.league, self.game)
        body["orders"] = [["brace"]] * 10000
        with self.assertRaisesRegex(InvalidRecord, "too many"):
            unpack(body)

    def test_unrecorded_match_has_no_checkpoint(self):
        with self.assertRaises(ValueError):
            pack(self.league, Match(self.league, 0, Format(), record=False))

    def test_digest_treats_dict_order_as_irrelevant(self):
        self.assertEqual(digest(dict(a=2, b=4)), digest(dict(b=4, a=2)))


class CorruptionTests(unittest.TestCase):
    def setUp(self):
        from tactics.company import establish

        self.league = establish(713)
        game = Match(self.league, 713, Format(rounds=1))
        game.finish()
        self.replay = game.brief()

    def test_valid_initial_league_and_replay(self):
        validate_league(self.league)
        validate_replay(self.replay)

    def test_invalid_active_index(self):
        self.league["clubs"][0]["active"][0] = 101
        with self.assertRaisesRegex(InvalidRecord, "active"):
            validate_league(self.league)

    def test_duplicate_lineup(self):
        self.league["clubs"][1]["active"][1] = 0
        with self.assertRaisesRegex(InvalidRecord, "duplicate"):
            validate_league(self.league)

    def test_unknown_catalog_item(self):
        self.league["clubs"][0]["members"][1]["tool"] = "missing"
        with self.assertRaisesRegex(InvalidRecord, "tool"):
            validate_league(self.league)

    def test_double_spend_detected_by_statement(self):
        purchase(self.league, 0, "Glint rod")
        self.league["ledger"][0]["amount"] -= 1
        with self.assertRaisesRegex(InvalidRecord, "balance"):
            validate_league(self.league)

    def test_appearance_total(self):
        self.league["clubs"][1]["members"][0]["appearances"] = 40
        with self.assertRaisesRegex(InvalidRecord, "appearance"):
            validate_league(self.league)

    def test_closed_purse_must_match_ledger(self):
        self.league["clubs"][0]["purse"] += 100
        with self.assertRaisesRegex(InvalidRecord, "closing"):
            validate_league(self.league)

    def test_replay_actor_locations_unique(self):
        pawns = self.replay["frames"][0]["pawns"]
        pawns[3]["x"], pawns[3]["y"] = pawns[1]["x"], pawns[1]["y"]
        with self.assertRaisesRegex(InvalidRecord, "occupy"):
            validate_replay(self.replay)

    def test_unknown_terrain(self):
        self.replay["rows"][0] = "?" + self.replay["rows"][0][1:]
        with self.assertRaisesRegex(InvalidRecord, "terrain"):
            validate_replay(self.replay)

    def test_signal_must_follow_carrier(self):
        self.replay["frames"][0]["carrier"] = 0
        with self.assertRaisesRegex(InvalidRecord, "signal"):
            validate_replay(self.replay)

    def test_frame_clocks_monotonic(self):
        self.replay["frames"][-1]["clock"] = -1
        with self.assertRaisesRegex(InvalidRecord, "clock"):
            validate_replay(self.replay)

    def test_truncated_board(self):
        self.replay["rows"].pop()
        with self.assertRaisesRegex(InvalidRecord, "size"):
            validate_replay(self.replay)

    def test_supplied_schema_version(self):
        self.league["version"] = 10
        with self.assertRaisesRegex(InvalidRecord, "version"):
            validate_league(self.league)
