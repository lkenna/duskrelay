"""League roster and ledger. Each equipped item belongs to exactly one member."""

from dataclasses import asdict, dataclass
from random import Random

from .rules import ITEMS, ROLES, TOOLS


@dataclass
class Member:
    name: str
    role: str
    tool: str
    coat: str
    appearances: int = 0


def establish(seed):
    rng = Random(seed)
    names = "Kest Sola Tave Nell Orru Beck Hali Iven Risa Mora Penn Etti".split()
    rng.shuffle(names)
    clubs = []
    for side, title in enumerate(("Glass Orchard", "Night Loom")):
        members = []
        for i, role in enumerate((*ROLES, "Runner")):
            tool = ("Pulse mitt", "Quartz ring", "Echo fork", "Wake bell", "Glint rod")[
                i
            ]
            coat = "Felt mantle" if i in (0, 3) else "Travel weave"
            members.append(asdict(Member(names[side * 5 + i], role, tool, coat)))
        clubs.append(
            dict(
                title=title,
                members=members,
                active=[0, 1, 2, 3],
                purse=160,
                bag=[],
                wins=0,
                draws=0,
                losses=0,
            )
        )
    return dict(version=1, clubs=clubs, ledger=[], week=1)


def post(league, side, amount, reason):
    club = league["clubs"][side]
    balance = club["purse"] + amount
    if balance < 0:
        raise ValueError("The company cannot afford that.")
    club["purse"] = balance
    league["ledger"].append(
        dict(
            week=league["week"],
            side=side,
            amount=amount,
            reason=reason,
            balance=balance,
        )
    )


def purchase(league, side, name):
    item = ITEMS[name]
    post(league, side, -item.price, "Purchased " + name)
    league["clubs"][side]["bag"].append(name)


def equip(club, member, name):
    if name not in club["bag"]:
        raise ValueError("Purchase this item first.")
    slot = "tool" if name in TOOLS else "coat"
    person = club["members"][member]
    old = person[slot]
    club["bag"].remove(name)
    club["bag"].append(old)
    person[slot] = name


def swap(club, slot, reserve):
    if not 0 <= slot < len(club["active"]):
        raise ValueError("Unknown formation slot.")
    if reserve in club["active"] or not 0 <= reserve < len(club["members"]):
        raise ValueError("Choose a reserve member.")
    club["active"][slot] = reserve


def settle(league, result):
    if type(result) is not int or result not in (-1, 0, 1):
        raise ValueError("Expected a final match outcome.")
    for side, club in enumerate(league["clubs"]):
        outcome = "draws" if result == -1 else "wins" if result == side else "losses"
        club[outcome] += 1
        for index in club["active"]:
            club["members"][index]["appearances"] += 1
        post(
            league,
            side,
            {"wins": 70, "draws": 45, "losses": 30}[outcome],
            "Match purse",
        )
    league["week"] += 1
