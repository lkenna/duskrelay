"""Run offline cross-system checks with temporary leagues and live generated games."""

from dataclasses import dataclass
from tempfile import TemporaryDirectory

from .accounts import statement
from .checkpoints import Bookmarks, pack, state_key, unpack
from .company import establish
from .experiment import Observation, Study
from .film import Film
from .fixtures import persist_result
from .landscape import BUILDERS, Survey, create_field
from .match import Format, Match, decide
from .preparation import requisition, sell
from .storage import Desk
from .trials import Trial
from .validation import validate_league, validate_replay


class VerificationError(RuntimeError):
    pass


def require(condition, detail):
    if not condition:
        raise VerificationError(detail)


@dataclass(frozen=True)
class Finding:
    subject: str
    detail: str


def field_checks():
    inspected = 0
    for index, pattern in enumerate(BUILDERS):
        for width, height in ((9, 7), (11, 9), (13, 7), (15, 11)):
            for density in (0, 40, 80):
                rows = create_field(81 + index, width, height, density, pattern)
                survey = Survey.measure(rows)
                require(
                    survey.signal_cost == width // 2, "generated signal inaccessible"
                )
                require(
                    survey.crossing_cost == width - 1, "central corridor obstructed"
                )
                require(all(row == row[::-1] for row in rows), "deployment asymmetry")
                inspected += 1
    return Finding("Terrain", f"{inspected} fields surveyed across all five generators")


def match_checks():
    league = establish(301)
    samples = 0
    orders_checked = 0
    for climate in ("neutral", "coastal", "upland", "variable"):
        for objective in ("relay", "elimination"):
            rules = Format(climate=climate, objective=objective, rounds=4)
            seed = 301 + samples
            official = Match(league, seed, rules)
            fast = Match(league, seed, rules, record=False)
            while official.result() is None:
                options = official.legal()
                order = decide(official, options)
                official.apply(order)
                orders_checked += 1
            fast.finish()
            require(
                Observation.measure(official) == Observation.measure(fast),
                "autoplay diverged from ordinary order resolution",
            )
            require(fast.pawns == official.pawns, "terminal pawns differ")
            require(not fast.frames, "simulation retained unnecessary frames")
            validate_replay(official.brief())
            samples += 1
    return Finding(
        "Orders", f"{orders_checked} legal orders; {samples} matched outcomes"
    )


def continuation_checks():
    league = establish(44)
    game = Match(league, 315, Format(rounds=4))
    for _ in range(9):
        if game.result() is not None:
            break
        game.auto()
    _, resumed = unpack(pack(league, game))
    require(state_key(resumed) == state_key(game), "checkpoint reconstruction differs")
    game.finish()
    resumed.finish()
    require(game.frames == resumed.frames, "resumed timeline diverged")
    return Finding(
        "Checkpoint", f"exact continuation through {len(game.frames)} frames"
    )


def accounting_checks():
    with TemporaryDirectory() as root:
        desk = Desk(root)
        try:
            with desk.edit() as league:
                requisition(league, 0, 0, "Thread spool", "Felt mantle")
                sell(league, 0, "Pulse mitt")
            league = desk.read()
            game = Match(league, 31, Format(rounds=2))
            game.finish()
            persist_result(desk, Bookmarks(desk), league, game, None)
            current = desk.read()
            validate_league(current)
            validate_replay(desk.replay(1))
            for side, c in enumerate(current["clubs"]):
                report = statement(current, side)
                require(
                    report.opening + report.change == c["purse"],
                    "wallet differs from statement",
                )
            require(current["week"] == 2, "settlement did not advance the week")
            try:
                persist_result(desk, Bookmarks(desk), league, game, None)
            except ValueError:
                pass
            else:
                raise VerificationError("retry duplicated the payout")
            require(desk.read() == current, "retry changed company books")
            return Finding(
                "Settlement",
                "purchase, equipment sale, payout and duplicate retry reconciled",
            )
        finally:
            desk.close()


def report_checks():
    study = Study(establish(11), Format(rounds=4)).run(15, 8)
    inspected = 0
    for index, observation in enumerate(study.rows):
        replay = study.inspect(index)
        film = Film(replay)
        members = film.members
        damage = sum(m.incoming for m in members)
        inflicted = sum(m.outgoing for m in members)
        require(damage == inflicted, "damage ledger differs between sides")
        require(
            sum(m.moves + 1 for m in members) == sum(film.occupation().values()),
            "arrival heatmap disagrees with member movements",
        )
        require(observation.outcome == replay["result"], "film shows different winner")
        inspected += 1
    return Finding(
        "Simulation reports", f"{inspected} sampled games reconstructed and reconciled"
    )


def trial_checks():
    league = establish(93)
    trials = Trial(league, Format(rounds=3)).run(64, 4)
    for pair in trials.pairs:
        require(pair.total == 2, "equal rosters failed to split points in paired seats")
        require(pair.avg_margin == 0, "equal rosters show asymmetric paired margins")
    first = trials.replay(0, True)
    require(
        first["frames"][0]["pawns"][0]["name"]
        == league["clubs"][1]["members"][0]["name"],
        "return leg used the wrong home roster",
    )
    return Finding(
        "Home/away", "four paired fields balanced; return leg retained company identity"
    )


def main():
    checks = [
        field_checks,
        match_checks,
        continuation_checks,
        accounting_checks,
        report_checks,
        trial_checks,
    ]
    for check in checks:
        result = check()
        print(f"PASS  {result.subject}: {result.detail}")
    print(f"{len(checks)} system checks passed.")


if __name__ == "__main__":
    main()
