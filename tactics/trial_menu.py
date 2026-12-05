from secrets import randbits

from .terminal import choose, number, review
from .trials import AXES, Trial, sweep, sweep_report


def trial_menu(league, rules):
    action = choose("Paired simulations", ["Home and away", "Parameter sweep", "Back"])
    if action == 2:
        return
    count = number("Number of paired fields", 1, 200)
    seed = randbits(32)
    print(f"First field seed {seed}")
    if action == 1:
        axes = list(AXES)
        axis = axes[choose("Parameter to vary", axes)]
        data = sweep(league, rules, seed, count, axis)
        print("\n".join(sweep_report(data)))
        return
    trial = Trial(league, rules).run(seed, count)
    print("\n".join(trial.summary()))
    worst, best = trial.extremes()
    while True:
        selection = choose(
            "Inspect paired result",
            [
                "Strongest field for Orchard",
                "Weakest field for Orchard",
                "Choose field",
                "Back",
            ],
        )
        if selection == 3:
            return
        if selection == 0:
            index = best
        elif selection == 1:
            index = worst
        else:
            index = number("Field index", 1, count) - 1
        pair = trial.pairs[index]
        for leg in (pair.direct, pair.reverse):
            name = "draw" if leg.winner == -1 else league["clubs"][leg.winner]["title"]
            print(
                f"Orchard {'away' if leg.seat else 'home'} • {name} • {leg.reason} • "
                f"HP margin {leg.health:+}"
            )
        leg = choose("Watch", ["Orchard home", "Orchard away", "Back"])
        if leg < 2:
            names = [c["title"] for c in trial.roster(bool(leg))["clubs"]]
            print("Uppercase:", names[0], "• lowercase:", names[1])
            review(trial.replay(index, bool(leg)))
