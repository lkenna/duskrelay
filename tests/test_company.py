from copy import deepcopy
import unittest

from tactics.accounts import holdings, inventory_lines, quote, statement
from tactics.company import equip, establish, purchase, settle, swap
from tactics.rules import ITEMS
from tactics.validation import validate_league


class CompanyTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(711)
        self.home, self.away = self.league["clubs"]

    def test_new_league(self):
        validate_league(self.league)
        self.assertEqual(len(self.home["active"]), 4)
        self.assertEqual(len(self.home["members"]), 5)
        self.assertEqual(self.home["bag"], [])
        self.assertNotEqual(self.home["title"], self.away["title"])

    def test_names_vary_but_company_strength_does_not(self):
        other = establish(20)["clubs"][0]["members"]
        self.assertNotEqual(
            [m["name"] for m in other], [m["name"] for m in self.home["members"]]
        )
        self.assertEqual(
            [m["role"] for m in other], [m["role"] for m in self.home["members"]]
        )

    def test_purchase_moves_exact_price(self):
        before = self.home["purse"]
        item = "Echo fork"
        purchase(self.league, 0, item)
        self.assertEqual(self.home["purse"], before - ITEMS[item].price)
        self.assertEqual(self.home["bag"], [item])
        self.assertEqual(self.away["bag"], [])
        validate_league(self.league)

    def test_insufficient_funds_no_partial_sale(self):
        purchase(self.league, 0, "Mirror mail")
        before = deepcopy(self.league)
        with self.assertRaises(ValueError):
            purchase(self.league, 0, "Mirror mail")
        self.assertEqual(self.league, before)

    def test_unknown_item_no_debit(self):
        before = deepcopy(self.league)
        with self.assertRaises(KeyError):
            purchase(self.league, 1, "missing")
        self.assertEqual(self.league, before)

    def test_swap_equipment_returns_old_item(self):
        purchase(self.league, 0, "Thread spool")
        previous = self.home["members"][0]["tool"]
        equip(self.home, 0, "Thread spool")
        self.assertEqual(self.home["members"][0]["tool"], "Thread spool")
        self.assertEqual(self.home["bag"], [previous])
        equip(self.home, 0, previous)
        self.assertEqual(self.home["bag"], ["Thread spool"])

    def test_coat_equips_in_correct_slot(self):
        member = self.home["members"][2]
        tool = member["tool"]
        old = member["coat"]
        purchase(self.league, 0, "Shell jacket")
        equip(self.home, 2, "Shell jacket")
        self.assertEqual(member["coat"], "Shell jacket")
        self.assertEqual(member["tool"], tool)
        self.assertEqual(self.home["bag"], [old])

    def test_missing_equipment_no_change(self):
        before = deepcopy(self.home)
        with self.assertRaises(ValueError):
            equip(self.home, 2, "Shell jacket")
        self.assertEqual(self.home, before)

    def test_substitute_enters_selected_slot(self):
        initial = self.home["active"].copy()
        swap(self.home, 2, 4)
        self.assertEqual(self.home["active"], [0, 1, 4, 3])
        swap(self.home, 2, 2)
        self.assertEqual(self.home["active"], initial)

    def test_bad_substitution_rejected(self):
        for slot, incoming in ((-1, 4), (4, 4), (1, 0), (0, 7)):
            with self.subTest(slot=slot, incoming=incoming), self.assertRaises(
                ValueError
            ):
                swap(self.home, slot, incoming)
        self.assertEqual(self.home["active"], [0, 1, 2, 3])

    def test_settlement_rewards_both_sides(self):
        settle(self.league, 0)
        self.assertEqual((self.home["wins"], self.away["losses"]), (1, 1))
        self.assertEqual(self.home["purse"], 230)
        self.assertEqual(self.away["purse"], 190)
        self.assertEqual(self.league["week"], 2)
        validate_league(self.league)

    def test_draw_rewards(self):
        settle(self.league, -1)
        self.assertEqual(self.home["draws"], 1)
        self.assertEqual(self.away["draws"], 1)
        self.assertEqual(self.home["purse"], self.away["purse"])
        validate_league(self.league)

    def test_appearance_follows_lineup(self):
        swap(self.away, 0, 4)
        settle(self.league, 1)
        self.assertEqual(self.away["members"][4]["appearances"], 1)
        self.assertEqual(self.away["members"][0]["appearances"], 0)
        self.assertEqual(self.home["members"][0]["appearances"], 1)


class BookTests(unittest.TestCase):
    def setUp(self):
        self.league = establish(42)
        self.club = self.league["clubs"][0]
        purchase(self.league, 0, "Thread spool")
        settle(self.league, 0)
        purchase(self.league, 0, "Felt mantle")
        settle(self.league, -1)

    def test_statement_closes_to_wallet(self):
        report = statement(self.league, 0)
        self.assertEqual(report.opening, 160)
        self.assertEqual(report.closing, self.club["purse"])
        self.assertEqual(report.opening + report.change, report.closing)
        self.assertEqual(report.income, 115)
        self.assertEqual(report.expenses, 118)

    def test_week_range_starts_at_prior_close(self):
        initial = statement(self.league, 0, 1, 1)
        second = statement(self.league, 0, 2, 2)
        self.assertEqual(initial.closing, second.opening)
        self.assertEqual(second.income, 45)
        self.assertEqual(second.expenses, 40)
        self.assertEqual(len(second.entries), 2)

    def test_empty_week_has_unchanged_balance(self):
        report = statement(self.league, 0, 3, 3)
        self.assertEqual(report.entries, ())
        self.assertEqual(report.opening, report.closing)

    def test_bad_date_range(self):
        for first, last in ((2, 1), (0, 2), (1, 5)):
            with self.assertRaises(ValueError):
                statement(self.league, 0, first, last)

    def test_report_does_not_modify_ledger(self):
        report = statement(self.league, 0)
        report.entries[0]["reason"] = "changed locally"
        self.assertNotEqual(self.league["ledger"][0]["reason"], "changed locally")

    def test_holdings_tracks_gear_as_it_moves(self):
        before = holdings(self.club)
        equip(self.club, 1, "Thread spool")
        after = holdings(self.club)
        self.assertEqual(
            sum(r.replacement for r in before), sum(r.replacement for r in after)
        )
        row = next(r for r in after if r.item == "Thread spool")
        self.assertEqual((row.equipped, row.stored), (1, 0))
        self.assertEqual(sum(r.reserve for r in after), 2)

    def test_quote_uses_one_copy_per_requested_item(self):
        result = quote(self.club, ["Thread spool", "Thread spool", "Felt mantle"])
        self.assertEqual(result.in_stock, ("Thread spool", "Felt mantle"))
        self.assertEqual(result.purchases, ("Thread spool",))
        self.assertEqual(result.cost, 78)
        self.assertEqual(self.club["bag"], ["Thread spool", "Felt mantle"])

    def test_unknown_quote_line(self):
        with self.assertRaises(ValueError):
            quote(self.club, ["Unknown"])

    def test_inventory_report_contains_total_and_cash(self):
        lines = inventory_lines(self.club)
        self.assertIn("replacement", " ".join(lines).lower())
        self.assertIn(str(self.club["purse"]), lines[-1])
