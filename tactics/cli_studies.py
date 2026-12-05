"""One-command read-only simulations using the league on disk."""

from secrets import randbits
from .experiment import Study
from .trials import AXES, Trial, sweep, sweep_report


def add_simulation_arguments(parser):
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--batch",
        type=int,
        metavar="GAMES",
        help="simulate games without changing standings",
    )
    mode.add_argument(
        "--paired",
        type=int,
        metavar="FIELDS",
        help="simulate both home and away on every generated field",
    )
    parser.add_argument(
        "--sweep", choices=list(AXES), help="vary one parameter across paired fields"
    )
    parser.add_argument("--seed", type=int, help="first field seed in a simulation")
    parser.add_argument("--width", type=int, choices=(9, 11, 13, 15))
    parser.add_argument("--height", type=int, choices=(7, 9, 11))
    parser.add_argument("--rounds", type=int, metavar="1..40")
    parser.add_argument("--density", type=int, metavar="0..80")
    parser.add_argument("--climate", choices=AXES["climate"])
    parser.add_argument("--pattern", choices=AXES["pattern"])
    parser.add_argument("--objective", choices=AXES["objective"])


def verify_arguments(parser, args):
    if args.batch is not None and not 1 <= args.batch <= 10000:
        parser.error("Batch size must be 1–10000.")
    if args.paired is not None and not 1 <= args.paired <= 1000:
        parser.error("Paired field count must be 1–1000.")
    if args.sweep and args.paired is None:
        parser.error("--sweep needs --paired FIELDS")
    if args.seed is not None and args.paired is None and args.batch is None:
        parser.error("--seed applies to --batch or --paired")


def selected_format(preferences, args):
    fields = ("width", "height", "rounds", "density", "climate", "pattern", "objective")
    return preferences.overrides({name: getattr(args, name) for name in fields})


def run_cli_study(league, rules, args):
    seed = args.seed if args.seed is not None else randbits(32)
    if args.batch is not None:
        study = Study(league, rules).run(seed, args.batch)
        return study.report()
    if args.paired is not None:
        if args.sweep:
            data = sweep(league, rules, seed, args.paired, args.sweep)
            return [f"{args.sweep} sweep • starting seed {seed}", *sweep_report(data)]
        trial = Trial(league, rules).run(seed, args.paired)
        return [f"Starting seed {seed}", *trial.summary()]
    raise ValueError("Expected a simulation mode")
