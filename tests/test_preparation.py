from copy import deepcopy
import unittest

from tactics.company import establish, purchase
from tactics.match import Format, Match
from tactics.preparation import (
    exchange,
    formation,
    required,
    requisition,
    resale_value,
    sell,
)
from tactics.validation import validate_league


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(4)
        self.club = self.league["clubs"][0]

    def test_formation_matches_physical_deployment(self):
        for height in (7, 9, 11):
            game = Match(self.league, 4, Format(height=height))
            slots = formation(self.club, height)
            for slot, p in zip(slots, game.pawns[::2]):
                self.assertEqual(slot.row, p.y)
                self.assertEqual(slot.profile.member, p.name)

    def test_exchange_reorders_active_members_only(self):
        members = deepcopy(self.club["members"])
        exchange(self.club, 0, 3)
        self.assertEqual(self.club["active"], [3, 1, 2, 0])
        self.assertEqual(self.club["members"], members)
        game = Match(self.league, 2, Format())
        self.assertEqual(game.actor.name, members[3]["name"])

    def test_bad_slot_does_not_modify_formation(self):
        original = list(self.club["active"])
        for first, second in ((-1, 1), (0, 4), (True, 1)):
            with self.assertRaises(ValueError):
                exchange(self.club, first, second)
        self.assertEqual(self.club["active"], original)

    def test_existing_loadout_costs_nothing(self):
        member = self.club["members"][0]
        before = deepcopy(self.league)
        order = requisition(self.league, 0, 0, member["tool"], member["coat"])
        self.assertEqual(order.cost, 0)
        self.assertEqual(before, self.league)

    def test_full_loadout_uses_stock_and_shop(self):
        purchase(self.league, 0, "Quartz ring")
        budget = self.club["purse"]
        order = requisition(self.league, 0, 1, "Quartz ring", "Shell jacket")
        self.assertEqual(order.cost, 65)
        self.assertEqual(self.club["purse"], budget - 65)
        self.assertEqual(self.club["members"][1]["coat"], "Shell jacket")
        self.assertIn("Travel weave", self.club["bag"])
        validate_league(self.league)

    def test_insufficient_money_no_partial_purchase(self):
        original = deepcopy(self.league)
        with self.assertRaises(ValueError):
            requisition(self.league, 0, 0, "Wake bell", "Mirror mail")
        self.assertEqual(original, self.league)

    def test_invalid_slot_type_rejected(self):
        with self.assertRaises(ValueError):
            required(self.club, 0, "Felt mantle", "Mirror mail")
        with self.assertRaises(ValueError):
            required(self.club, 8, "Echo fork", "Mirror mail")

    def test_sale_debits_one_item_and_credits_wallet(self):
        purchase(self.league, 0, "Glint rod")
        budget = self.club["purse"]
        price = sell(self.league, 0, "Glint rod")
        self.assertEqual(price, resale_value("Glint rod"))
        self.assertEqual(self.club["purse"], budget + price)
        self.assertNotIn("Glint rod", self.club["bag"])
        self.assertEqual(self.league["ledger"][-1]["reason"], "Sold Glint rod")
        validate_league(self.league)

    def test_equipped_gear_cannot_be_sold(self):
        before = deepcopy(self.league)
        with self.assertRaises(ValueError):
            sell(self.league, 0, "Pulse mitt")
        self.assertEqual(before, self.league)
