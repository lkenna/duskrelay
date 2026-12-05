"""Read-only matchup studies using the player's current roster.

An observation is cheap to store. Inspecting a single fixture replays its
seed against the *study's* roster, so later shopping cannot alter a result.
"""

from collections import Counter, defaultdict
from copy import deepcopy
from dataclasses import dataclass, replace
from math import sqrt

from .match import Match
from .rules import TOOLS, COATS


@dataclass(frozen=True)
class Observation:
    seed: int
    outcome: int
    rounds: int
    reason: str
    home_hp: int
    away_hp: int
    home_alive: int
    away_alive: int

    @property
    def differential(self):
        return self.home_hp - self.away_hp

    @classmethod
    def measure(cls, match):
        outcome = match.result()
        if outcome is None:
            raise ValueError("Cannot score a match in progress.")
        home = [p.hp for p in match.pawns if p.side == 0]
        away = [p.hp for p in match.pawns if p.side == 1]
        if match.delivered is not None:
            reason = "delivery"
        elif not all((sum(home), sum(away))):
            reason = "elimination"
        elif match.carrier is not None:
            reason = "possession"
        elif outcome == -1:
            reason = "level health"
        else:
            reason = "health"
        return cls(
            match.seed,
            outcome,
            min(match.round, match.rules.rounds),
            reason,
            sum(home),
            sum(away),
            sum(value > 0 for value in home),
            sum(value > 0 for value in away),
        )


def interval(successes, total):
    """Wilson 95% interval for a binary proportion."""
    if total == 0:
        return None
    if not 0 <= successes <= total:
        raise ValueError("Success count must be within sample size.")
    z = 1.959963984540054
    p = successes / total
    scale = 1 + z * z / total
    center = (p + z * z / (2 * total)) / scale
    spread = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / scale
    return max(0, center - spread), min(1, center + spread)


def median(numbers):
    values = sorted(numbers)
    if not values:
        return None
    mid = len(values) // 2
    if len(values) % 2:
        return values[mid]
    return (values[mid - 1] + values[mid]) / 2


class Study:
    def __init__(self, league, rules):
        self.league = deepcopy(league)
        self.rules = rules
        self.rows = []

    def run(self, first, count):
        if not 1 <= count <= 10000:
            raise ValueError("Study size must be 1–10000.")
        observations = []
        for seed in range(first, first + count):
            game = Match(self.league, seed, self.rules, record=False)
            game.finish()
            observations.append(Observation.measure(game))
        self.rows = observations
        return self

    def inspect(self, index):
        sample = self.rows[index]
        game = Match(self.league, sample.seed, self.rules)
        game.finish()
        if Observation.measure(game) != sample:
            raise RuntimeError("Replay diverged from the recorded sample.")
        return game.brief()

    def group(self, key):
        if key not in ("outcome", "reason", "rounds", "home_alive", "away_alive"):
            raise ValueError("Unknown grouping")
        groups = defaultdict(list)
        for row in self.rows:
            groups[getattr(row, key)].append(row)
        return dict(groups)

    def report(self):
        if not self.rows:
            return ["No samples."]
        rows = self.rows
        first = rows[0].seed
        output = [
            f"{len(rows)} matches • starting seed {first} • {self.rules.objective}"
        ]
        groups = self.group("outcome")
        labels = [club["title"] for club in self.league["clubs"]]
        for outcome, name in ((0, labels[0]), (1, labels[1]), (-1, "Draw")):
            won = len(groups.get(outcome, []))
            low, high = interval(won, len(rows))
            output.append(
                f"{name}: {won} ({won/len(rows):.1%}; 95% interval {low:.0%}–{high:.0%})"
            )
        finishes = Counter(row.reason for row in rows)
        output.append(
            "Resolved by " + ", ".join(f"{k}: {v}" for k, v in finishes.items())
        )
        output.append(f"Median rounds {median(row.rounds for row in rows):g}")
        return output

    def with_gear(self, side, member, item):
        league = deepcopy(self.league)
        if item in TOOLS:
            slot = "tool"
        elif item in COATS:
            slot = "coat"
        else:
            raise ValueError("Unknown equipment")
        league["clubs"][side]["members"][member][slot] = item
        return Study(league, self.rules)

    def with_format(self, **changes):
        return Study(self.league, replace(self.rules, **changes))


def paired_summary(before, after):
    if not before.rows or len(before.rows) != len(after.rows):
        raise ValueError("Compare equal, nonempty samples.")
    changed = []
    hp_delta = []
    improvement = 0
    decline = 0
    home_points = {0: 2, -1: 1, 1: 0}
    for index, (left, right) in enumerate(zip(before.rows, after.rows)):
        if left.seed != right.seed:
            raise ValueError("Studies must share seeds in the same order.")
        delta = home_points[right.outcome] - home_points[left.outcome]
        hp_delta.append(right.differential - left.differential)
        if delta:
            changed.append(index)
        improvement += delta > 0
        decline += delta < 0
    return dict(
        changed=changed,
        improved=improvement,
        declined=decline,
        median_hp_change=median(hp_delta),
    )
