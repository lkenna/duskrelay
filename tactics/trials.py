"""Paired home/away evaluations for league companies.

A pair swaps the complete rosters on the same field. The first result uses
the usual seats. The return result is translated back to company identity.
"""

from copy import deepcopy
from dataclasses import dataclass, replace
from statistics import mean

from .experiment import Observation, median
from .match import Match


@dataclass(frozen=True)
class Leg:
    seat: int
    winner: int
    reason: str
    rounds: int
    health: int
    survivors: int

    @classmethod
    def from_observation(cls, row, reverse):
        if reverse:
            winner = 1 - row.outcome if row.outcome >= 0 else -1
            return cls(
                1,
                winner,
                row.reason,
                row.rounds,
                -row.differential,
                row.away_alive - row.home_alive,
            )
        return cls(
            0,
            row.outcome,
            row.reason,
            row.rounds,
            row.differential,
            row.home_alive - row.away_alive,
        )

    @property
    def points(self):
        return {0: 2, 1: 0, -1: 1}[self.winner]


@dataclass(frozen=True)
class Pair:
    seed: int
    direct: Leg
    reverse: Leg

    @property
    def total(self):
        return self.direct.points + self.reverse.points

    @property
    def consistent(self):
        return self.direct.winner == self.reverse.winner

    @property
    def seat_delta(self):
        return self.direct.points - self.reverse.points

    @property
    def avg_margin(self):
        return (self.direct.health + self.reverse.health) / 2


class Trial:
    def __init__(self, league, rules):
        self.league = deepcopy(league)
        self.rules = rules
        self.pairs = []

    def roster(self, reverse):
        if not reverse:
            return self.league
        return dict(self.league, clubs=list(reversed(self.league["clubs"])))

    def leg(self, seed, reverse):
        match = Match(self.roster(reverse), seed, self.rules, record=False)
        match.finish()
        return Leg.from_observation(Observation.measure(match), reverse)

    def run(self, first, count):
        if not 1 <= count <= 1000:
            raise ValueError("Trial size must be 1–1000 pairs")
        self.pairs = [
            Pair(seed, self.leg(seed, False), self.leg(seed, True))
            for seed in range(first, first + count)
        ]
        return self

    def replay(self, index, reverse):
        pair = self.pairs[index]
        match = Match(self.roster(reverse), pair.seed, self.rules)
        match.finish()
        observed = Leg.from_observation(Observation.measure(match), reverse)
        if observed != (pair.reverse if reverse else pair.direct):
            raise RuntimeError("Trial replay diverged")
        return match.brief()

    def summary(self):
        if not self.pairs:
            return ["No pairs."]
        first, second = [c["title"] for c in self.league["clubs"]]
        points = sum(pair.total for pair in self.pairs)
        available = len(self.pairs) * 4
        stable = sum(pair.consistent for pair in self.pairs)
        seat_delta = mean(pair.seat_delta for pair in self.pairs)
        health = median(pair.avg_margin for pair in self.pairs)
        return [
            f"{len(self.pairs)} paired fields • {len(self.pairs)*2} games",
            f"{first}: {points} points • {second}: {available-points} points",
            f"Same winner or draw across both seats: {stable}/{len(self.pairs)}",
            f"{first} average home-minus-away points per field: {seat_delta:+.2f}",
            f"{first} median field HP margin: {health:+.1f}",
        ]

    def extremes(self):
        if not self.pairs:
            return None

        def key(index):
            pair = self.pairs[index]
            return pair.total, pair.avg_margin

        indices = range(len(self.pairs))
        return min(indices, key=key), max(indices, key=key)


@dataclass(frozen=True)
class SweepRow:
    value: object
    points: int
    capacity: int
    stable: int
    fields: int
    rounds: float

    @property
    def percentage(self):
        return self.points / self.capacity if self.capacity else 0


AXES = {
    "density": (0, 20, 40, 60, 80),
    "rounds": (4, 8, 12, 20),
    "objective": ("relay", "elimination"),
    "climate": ("neutral", "coastal", "upland", "variable"),
    "pattern": ("scattered", "orchard", "terrace", "channels", "foundry"),
}


def sweep(league, rules, first, count, axis):
    if axis not in AXES:
        raise ValueError("Unknown trial axis")
    data = []
    for value in AXES[axis]:
        trial = Trial(league, replace(rules, **{axis: value})).run(first, count)
        pairs = trial.pairs
        elapsed = [leg.rounds for pair in pairs for leg in (pair.direct, pair.reverse)]
        data.append(
            SweepRow(
                value,
                sum(p.total for p in pairs),
                len(pairs) * 4,
                sum(p.consistent for p in pairs),
                len(pairs),
                mean(elapsed),
            )
        )
    return data


def sweep_report(data):
    result = ["VALUE           ORCHARD POINTS    SAME RESULT    ROUNDS/LEG"]
    for row in data:
        result.append(
            f"{str(row.value):14}  {row.points:4}/{row.capacity:<4} {row.percentage:4.0%}"
            f"    {row.stable:3}/{row.fields:<3}       {row.rounds:5.1f}"
        )
    return result
