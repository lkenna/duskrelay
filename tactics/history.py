"""League history calculated from scored fixtures only."""

from collections import Counter
from dataclasses import dataclass
from statistics import mean

from .film import Film
from .match import Format


@dataclass(frozen=True)
class FixtureLine:
    week: int
    result: int
    rounds: int
    orders: int
    objective: str
    pattern: str
    climate: str
    signal_holder: str
    margin: int
    reason: str

    @classmethod
    def read(cls, week, replay):
        frame = replay["frames"][-1]
        rules = Format(**replay["rules"])
        holder = frame["carrier"]
        name = "loose"
        delivered = False
        if holder is not None:
            carrier = frame["pawns"][holder]
            name = carrier["name"]
            delivered = carrier["x"] == (1 - carrier["side"]) * (rules.width - 1)
        health = [
            sum(p["hp"] for p in frame["pawns"] if p["side"] == s) for s in (0, 1)
        ]
        if delivered:
            reason = "delivery"
        elif min(health) == 0:
            reason = "elimination"
        elif holder is not None:
            reason = "possession"
        elif health[0] == health[1]:
            reason = "draw"
        else:
            reason = "health"
        return cls(
            week,
            replay["result"],
            frame["round"],
            len(replay["frames"]) - 1,
            rules.objective,
            rules.pattern,
            rules.climate,
            name,
            health[0] - health[1],
            reason,
        )


@dataclass
class Career:
    name: str
    side: int
    appearances: int = 0
    wins: int = 0
    damage: int = 0
    damage_received: int = 0
    healing: int = 0
    knockouts: int = 0
    pickups: int = 0
    survivals: int = 0

    def include(self, member, outcome, survived):
        self.appearances += 1
        self.wins += outcome == self.side
        self.damage += member.outgoing
        self.damage_received += member.incoming
        self.healing += member.restored
        self.knockouts += member.knockouts
        self.pickups += member.signal_pickups
        self.survivals += survived


@dataclass(frozen=True)
class Run:
    result: int
    first: int
    last: int

    @property
    def count(self):
        return self.last - self.first + 1


def streaks(lines):
    runs = []
    for line in lines:
        if runs and runs[-1].result == line.result and line.week == runs[-1].last + 1:
            tail = runs.pop()
            runs.append(Run(line.result, tail.first, line.week))
        else:
            runs.append(Run(line.result, line.week, line.week))
    return runs


class Almanac:
    def __init__(self):
        self.lines = []
        self.members = {}

    def include(self, week, replay):
        if self.lines and self.lines[-1].week >= week:
            raise ValueError("Fixture numbers must increase.")
        line = FixtureLine.read(week, replay)
        film = Film(replay)
        last = replay["frames"][-1]
        self.lines.append(line)
        for m, p in zip(film.members, last["pawns"]):
            key = m.side, m.name
            if key not in self.members:
                self.members[key] = Career(m.name, m.side)
            self.members[key].include(m, line.result, p["hp"] > 0)

    @classmethod
    def from_desk(cls, desk, first, last):
        book = cls()
        for week in range(first, last + 1):
            book.include(week, desk.replay(week))
        return book

    def filter(self, *, outcome=None, objective=None, reason=None):
        result = self.lines
        if outcome is not None:
            result = [row for row in result if row.result == outcome]
        if objective is not None:
            result = [row for row in result if row.objective == objective]
        if reason is not None:
            result = [row for row in result if row.reason == reason]
        return result

    def leader_table(self, metric):
        allowed = {
            "appearances",
            "damage",
            "damage_received",
            "healing",
            "knockouts",
            "pickups",
            "survivals",
            "wins",
        }
        if metric not in allowed:
            raise ValueError("Unknown career metric")
        return sorted(
            self.members.values(), key=lambda m: (-getattr(m, metric), m.side, m.name)
        )

    def report(self, names):
        if not self.lines:
            return ["No scored fixtures."]
        wins = Counter(line.result for line in self.lines)
        reasons = Counter(line.reason for line in self.lines)
        runs = streaks(self.lines)
        longest = max(runs, key=lambda s: s.count)
        label = "Draw" if longest.result == -1 else names[longest.result]
        return [
            f"{len(self.lines)} scored fixtures",
            f"{names[0]} {wins[0]} wins • {names[1]} {wins[1]} wins • {wins[-1]} draws",
            f"Mean rounds {mean(line.rounds for line in self.lines):.1f}",
            f"Longest result streak: {label}, weeks {longest.first}–{longest.last}",
            ", ".join(f"{name}: {count}" for name, count in reasons.items()),
        ]


def browse(desk, league):
    from .terminal import choose, number, review

    final = league["week"] - 1
    if final == 0:
        print("Finish a fixture to start the almanac.")
        return
    first = number("From fixture", 1, final)
    last = number("Through fixture", first, final)
    book = Almanac.from_desk(desk, first, last)
    names = [c["title"] for c in league["clubs"]]
    print("\n".join(book.report(names)))
    while True:
        mode = choose(
            "League history",
            ["Fixture list", "Member leaders", "Company streaks", "Back"],
        )
        if mode == 3:
            return
        if mode == 0:
            for row in book.lines:
                winner = "draw" if row.result == -1 else names[row.result]
                print(
                    f"W{row.week:3} • {winner} • {row.objective} • {row.reason} • {row.rounds} rounds"
                )
            if choose("Fixture list", ["Open replay", "Back"]) == 0:
                review(desk.replay(number("Week", first, last)))
        if mode == 1:
            metrics = [
                "wins",
                "damage",
                "damage_received",
                "healing",
                "knockouts",
                "pickups",
                "survivals",
            ]
            key = metrics[choose("Rank members", metrics)]
            for rank, member in enumerate(book.leader_table(key), 1):
                print(
                    f"{rank:2}. {member.name:10} {getattr(member,key):4} • {member.appearances} played"
                )
        if mode == 2:
            for run in streaks(book.lines):
                label = "Draw" if run.result == -1 else names[run.result]
                print(f"Week {run.first}–{run.last}: {label} ({run.count})")
