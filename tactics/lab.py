"""Interactive experiments never spend league funds or advance standings."""

from secrets import randbits
from .experiment import Study, paired_summary
from .rules import ITEMS
from .terminal import choose, number, review


def select_member(league, side):
    club = league["clubs"][side]
    members = club["active"]
    slot = choose(
        "Active member",
        [
            f"{club['members'][i]['name']} • {club['members'][i]['role']}"
            for i in members
        ],
    )
    return members[slot]


def inspect_study(study):
    labels = ["Any outcome", "Orchard win", "Loom win", "Draw", "Delivery", "Back"]
    preference = choose("Filter samples", labels)
    if preference == 5:
        return
    eligible = []
    for i, row in enumerate(study.rows):
        if preference in (1, 2, 3) and row.outcome != (0, 1, -1)[preference - 1]:
            continue
        if preference == 4 and row.reason != "delivery":
            continue
        eligible.append(i)
    if not eligible:
        print("No matching fixtures.")
        return
    print(f"{len(eligible)} matching samples")
    selection = number("Matching fixture number", 1, len(eligible))
    index = eligible[selection - 1]
    row = study.rows[index]
    print(f"Seed {row.seed} • {row.reason} • {row.rounds} rounds")
    review(study.inspect(index))


def variant(study):
    action = choose(
        "Change one parameter",
        ["Equipment", "Terrain density", "Round limit", "Objective", "Cancel"],
    )
    if action == 0:
        side = choose("Company", [c["title"] for c in study.league["clubs"]])
        index = select_member(study.league, side)
        items = list(ITEMS)
        item = items[choose("Trial equipment", items)]
        return study.with_gear(side, index, item)
    if action == 1:
        return study.with_format(density=number("Terrain density", 0, 80))
    if action == 2:
        return study.with_format(rounds=number("Round limit", 1, 40))
    if action == 3:
        mode = ("relay", "elimination")[choose("Objective", ["Relay", "Elimination"])]
        return study.with_format(objective=mode)
    return None


def laboratory(league, rules):
    size = number("Match count", 1, 1000)
    seed = randbits(32)
    study = Study(league, rules).run(seed, size)
    print("\n".join(study.report()))
    while True:
        action = choose(
            "Study", ["Watch a sample", "Compare one change", "Return to league"]
        )
        if action == 2:
            return
        if action == 0:
            inspect_study(study)
            continue
        other = variant(study)
        if other is None:
            continue
        other.run(seed, size)
        result = paired_summary(study, other)
        print("\n".join(other.report()))
        print(
            f"Orchard improved in {result['improved']} pairs and declined in {result['declined']}."
        )
        print(f"Median HP margin change: {result['median_hp_change']:+g}")
        if result["changed"]:
            first = result["changed"][0]
            inspect = choose(
                "First changed result", ["Watch original", "Watch variant", "Back"]
            )
            if inspect < 2:
                review((study, other)[inspect].inspect(first))
