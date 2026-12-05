"""Run from the extracted project root with python3 -m tactics."""

import argparse
from .cli_studies import (
    add_simulation_arguments,
    verify_arguments,
    selected_format,
    run_cli_study,
)
from .preferences import Preferences
from .fixtures import play_fixture
from .history import browse
from .accounts import statement, inventory_lines
from .scouting import scout
from .training import training_menu
from .preparation import reorder_menu, requisition_menu, sell_menu
from .coaching import POLICIES
from .lab import laboratory
from .trial_menu import trial_menu
from pathlib import Path

from .company import equip, purchase, swap
from .match import Format
from .landscape import BUILDERS
from .rules import ITEMS, ROLES
from .storage import Desk
from .terminal import choose, number, review


def club_menu(desk):
    league = desk.read()
    side = choose("Company", [c["title"] for c in league["clubs"]] + ["Back"])
    if side == 2:
        return
    club = league["clubs"][side]
    print(f"{club['title']} • {club['purse']} credits")
    for i, m in enumerate(club["members"]):
        status = "active" if i in club["active"] else "reserve"
        print(f"{m['name']} • {m['role']} • {status} • {m['tool']} / {m['coat']}")
        print("  " + ROLES[m["role"]].specialty)
    action = choose(
        "Company desk",
        [
            "Buy equipment",
            "Equip from bag",
            "Change lineup",
            "Ledger",
            "Inventory",
            "Scout members",
            "Coach instructions",
            "Deployment order",
            "Requisition a loadout",
            "Sell stored items",
            "Allocate practice points",
            "Back",
        ],
    )
    if action == 0:
        keys = list(ITEMS)
        index = choose(
            "Shop",
            [f"{name} • {ITEMS[name].price} credits" for name in keys] + ["Back"],
        )
        if index < len(keys):
            with desk.edit() as live:
                purchase(live, side, keys[index])
    if action == 1:
        bag = sorted(set(club["bag"]))
        if not bag:
            print("Your stockroom is empty.")
            return
        index = choose("Stockroom", bag + ["Back"])
        if index < len(bag):
            who = choose("Equip member", [m["name"] for m in club["members"]])
            with desk.edit() as live:
                equip(live["clubs"][side], who, bag[index])
    if action == 2:
        slot = choose(
            "Select active member", [club["members"][i]["name"] for i in club["active"]]
        )
        reserves = [i for i in range(len(club["members"])) if i not in club["active"]]
        incoming = reserves[
            choose("Select reserve", [club["members"][i]["name"] for i in reserves])
        ]
        with desk.edit() as live:
            swap(live["clubs"][side], slot, incoming)
    if action == 3:
        print("\n".join(statement(league, side).report()))
    if action == 4:
        print("\n".join(inventory_lines(club)))
    if action == 5:
        scout(league)
    if action == 6:
        options = list(POLICIES)
        selected = choose("Autoplay policy", options)
        with desk.edit() as live:
            live["clubs"][side]["policy"] = options[selected]
    if action == 7:
        reorder_menu(desk, side, Preferences(desk).rules().height)
    if action == 8:
        requisition_menu(desk, side)
    if action == 9:
        sell_menu(desk, side)
    if action == 10:
        training_menu(desk, side)


def configure(rules):
    width = (9, 11, 13, 15)[choose("Width", ["9", "11", "13", "15"])]
    height = (7, 9, 11)[choose("Height", ["7", "9", "11"])]
    rounds = number("Round limit", 1, 40)
    density = number("Terrain density (%)", 0, 80)
    objective = ("relay", "elimination")[choose("Objective", ["Relay", "Elimination"])]
    patterns = list(BUILDERS)
    pattern = patterns[choose("Field pattern", patterns)]
    climates = ["neutral", "coastal", "upland", "variable"]
    climate = climates[choose("Climate", climates)]
    return Format(width, height, rounds, density, objective, pattern, climate)


def desk_menu(desk, rules):
    while True:
        league = desk.read()
        print(
            f"\nDUSK RELAY • Week {league['week']} • {rules.width}×{rules.height} • {rules.objective}"
        )
        for c in league["clubs"]:
            print(
                f"{c['title']}  W{c['wins']} D{c['draws']} L{c['losses']}  {c['purse']} credits"
            )
        action = choose(
            "League desk",
            [
                "Play next fixture",
                "Simulate matchups",
                "Manage companies",
                "Match rules",
                "Recorded fixtures",
                "Quit",
            ],
        )
        if action == 5:
            break
        if action == 0:
            try:
                play_fixture(desk, rules)
            except ValueError as exc:
                print(exc)
        if action == 1:
            if choose("Simulation desk", ["Run matchups", "Paired trials"]) == 0:
                laboratory(league, rules)
            else:
                trial_menu(league, rules)
        if action == 2:
            try:
                club_menu(desk)
            except ValueError as exc:
                print(exc)
        if action == 3:
            rules = configure(rules)
            Preferences(desk).store(rules)
        if action == 4:
            if league["week"] == 1:
                print("Finish a fixture to view its record.")
            else:
                if choose("Records", ["Watch a fixture", "League history"]) == 0:
                    review(desk.replay(number("Fixture", 1, league["week"] - 1)))
                else:
                    browse(desk, league)


def main():
    parser = argparse.ArgumentParser(description="Dusk Relay tactical company league")
    parser.add_argument("--home", type=Path, default=Path(".duskrelay"))
    add_simulation_arguments(parser)
    args = parser.parse_args()
    verify_arguments(parser, args)
    desk = Desk(args.home)
    try:
        try:
            rules = selected_format(Preferences(desk), args)
        except ValueError as exc:
            parser.error(str(exc))
        if args.batch is not None or args.paired is not None:
            print("\n".join(run_cli_study(desk.read(), rules, args)))
        else:
            desk_menu(desk, rules)
    except (KeyboardInterrupt, EOFError):
        print("\nLeague closed.")
    finally:
        desk.close()


if __name__ == "__main__":
    main()
