"""Company books and equipment valuation derived from transactions and holdings."""

from collections import Counter
from dataclasses import dataclass

from .rules import ITEMS


@dataclass(frozen=True)
class Statement:
    side: int
    first: int
    last: int
    opening: int
    closing: int
    income: int
    expenses: int
    entries: tuple

    @property
    def change(self):
        return self.income - self.expenses

    def report(self):
        lines = [f"Weeks {self.first}–{self.last} • opening balance {self.opening}"]
        for entry in self.entries:
            lines.append(
                f"  W{entry['week']:3}  {entry['reason']:26}  "
                f"{entry['amount']:+5}  balance {entry['balance']}"
            )
        lines.append(
            f"Income {self.income} • expenses {self.expenses} • closing {self.closing}"
        )
        return lines


def statement(league, side, first=1, last=None):
    last = league["week"] if last is None else last
    if not 1 <= first <= last <= league["week"]:
        raise ValueError("Choose a week range within the league calendar.")
    opening = 160
    entries = []
    for row in league["ledger"]:
        if row["side"] != side:
            continue
        if row["week"] < first:
            opening = row["balance"]
        elif row["week"] <= last:
            entries.append(row.copy())
    income = sum(max(0, row["amount"]) for row in entries)
    expenses = sum(max(0, -row["amount"]) for row in entries)
    closing = entries[-1]["balance"] if entries else opening
    return Statement(
        side, first, last, opening, closing, income, expenses, tuple(entries)
    )


@dataclass(frozen=True)
class Holding:
    item: str
    equipped: int
    reserve: int
    stored: int
    unit_value: int

    @property
    def count(self):
        return self.equipped + self.reserve + self.stored

    @property
    def replacement(self):
        return self.count * self.unit_value


def holdings(club):
    active = Counter()
    reserve = Counter()
    stored = Counter(club["bag"])
    for index, member in enumerate(club["members"]):
        counts = active if index in club["active"] else reserve
        counts.update((member["tool"], member["coat"]))
    rows = []
    for item in sorted(set(active) | set(reserve) | set(stored)):
        rows.append(
            Holding(item, active[item], reserve[item], stored[item], ITEMS[item].price)
        )
    return rows


def inventory_lines(club):
    items = holdings(club)
    lines = ["ITEM               ACTIVE  RESERVE  STORED  REPLACEMENT"]
    for item in items:
        lines.append(
            f"{item.item:18} {item.equipped:6}  {item.reserve:7}  "
            f"{item.stored:6}  {item.replacement:11}"
        )
    lines.append(f"Total equipment at shop prices: {sum(i.replacement for i in items)}")
    lines.append(f"Unspent credits: {club['purse']}")
    return lines


@dataclass(frozen=True)
class Quote:
    requested: tuple
    in_stock: tuple
    purchases: tuple
    cost: int
    budget: int

    @property
    def remaining(self):
        return self.budget - self.cost

    def report(self):
        lines = [f"Budget {self.budget}"]
        for item in self.in_stock:
            lines.append(f"From stock: {item}")
        for item in self.purchases:
            lines.append(f"Purchase: {item} ({ITEMS[item].price})")
        lines.append(f"Total cost {self.cost} • remaining balance {self.remaining}")
        return lines


def quote(club, requested):
    requested = tuple(requested)
    stock = Counter(club["bag"])
    purchased = []
    used = []
    for item in requested:
        if item not in ITEMS:
            raise ValueError(f"Unknown equipment {item}")
        if stock[item]:
            stock[item] -= 1
            used.append(item)
        else:
            purchased.append(item)
    return Quote(
        requested,
        tuple(used),
        tuple(purchased),
        sum(ITEMS[item].price for item in purchased),
        club["purse"],
    )
