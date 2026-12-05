"""Pregame lineup ordering and equipment requisitions."""

from dataclasses import dataclass

from .accounts import quote
from .company import equip, post, purchase
from .rules import COATS, ITEMS, TOOLS
from .scouting import Profile
from .terminal import choose


@dataclass(frozen=True)
class Slot:
    number: int
    row: int
    index: int
    profile: Profile

    def describe(self):
        p = self.profile
        return (
            f"{self.number+1}. row {self.row}  {p.member:8} {p.role:8}  "
            f"stride {p.stride}  reach {p.reach}  guard {p.guard}"
        )


def formation(club, height):
    return [
        Slot(
            slot, slot * (height - 1) // 3, member, Profile.of(club["members"][member])
        )
        for slot, member in enumerate(club["active"])
    ]


def exchange(club, first, second):
    slots = club["active"]
    if not all(type(i) is int and 0 <= i < len(slots) for i in (first, second)):
        raise ValueError("Choose two active slots.")
    slots[first], slots[second] = slots[second], slots[first]


def required(club, member, tool, coat):
    if tool not in TOOLS or coat not in COATS:
        raise ValueError("A loadout needs a valid tool and coat.")
    if not 0 <= member < len(club["members"]):
        raise ValueError("Unknown member.")
    profile = club["members"][member]
    items = []
    if profile["tool"] != tool:
        items.append(tool)
    if profile["coat"] != coat:
        items.append(coat)
    return quote(club, items)


def requisition(league, side, member, tool, coat):
    club = league["clubs"][side]
    order = required(club, member, tool, coat)
    if order.remaining < 0:
        raise ValueError("The company cannot afford the complete loadout.")
    for name in order.purchases:
        purchase(league, side, name)
    for name in order.requested:
        equip(club, member, name)
    return order


def resale_value(name):
    return ITEMS[name].price // 2


def sell(league, side, name):
    club = league["clubs"][side]
    if name not in club["bag"]:
        raise ValueError("Only stockroom gear can be sold.")
    price = resale_value(name)
    club["bag"].remove(name)
    post(league, side, price, "Sold " + name)
    return price


def reorder_menu(desk, side, height):
    league = desk.read()
    club = league["clubs"][side]
    slots = formation(club, height)
    print("Earlier slots activate first. Deployment rows run from top to bottom.")
    labels = [s.describe() for s in slots]
    first = choose("Reposition member", labels + ["Back"])
    if first == len(slots):
        return
    second = choose("Exchange deployment slots", labels + ["Back"])
    if second == len(slots):
        return
    with desk.edit() as live:
        target = live["clubs"][side]
        if target["active"] != club["active"]:
            raise ValueError("Formation changed. Reopen the formation board.")
        exchange(target, first, second)


def requisition_menu(desk, side):
    previous = desk.read()
    club = previous["clubs"][side]
    people = club["members"]
    who = choose("Prepare member", [m["name"] for m in people] + ["Back"])
    if who == len(people):
        return
    tools = list(TOOLS)
    coats = list(COATS)
    primary = choose(
        "Select tool", [f"{name} • {TOOLS[name].kind}" for name in tools] + ["Back"]
    )
    if primary == len(tools):
        return
    armor = choose(
        "Select coat", [f"{c} • guard {COATS[c].guard}" for c in coats] + ["Back"]
    )
    if armor == len(coats):
        return
    member = dict(people[who], tool=tools[primary], coat=coats[armor])
    print("\n".join(Profile.of(member).report()))
    order = required(club, who, tools[primary], coats[armor])
    print("\n".join(order.report()))
    if order.remaining < 0:
        print(f"Short by {-order.remaining} credits.")
        return
    if choose("Place requisition", ["Equip loadout", "Back"]) == 1:
        return
    with desk.edit() as current:
        if current["clubs"][side] != club:
            raise ValueError("Company changed. Review the new quote.")
        requisition(current, side, who, tools[primary], coats[armor])


def sell_menu(desk, side):
    club = desk.read()["clubs"][side]
    names = sorted(set(club["bag"]))
    if not names:
        print("Stockroom is empty.")
        return
    selected = choose(
        "Sell one stored item",
        [
            f"{name}  ×{club['bag'].count(name)}  • receive {resale_value(name)} credits"
            for name in names
        ]
        + ["Back"],
    )
    if selected < len(names):
        with desk.edit() as league:
            value = sell(league, side, names[selected])
        print(f"Received {value} credits.")
