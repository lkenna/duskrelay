"""Derive match statistics from snapshots, including hand-played fixtures.

All metrics describe visible changes between two successive recorded orders.
In particular, HP lost means actual damage sustained after clamping at zero.
"""

from collections import Counter
from dataclasses import dataclass, field


@dataclass
class Contribution:
    name: str
    side: int
    role: str
    tool: str
    actions: int = 0
    moves: int = 0
    displacement: int = 0
    outgoing: int = 0
    incoming: int = 0
    restored: int = 0
    healed: int = 0
    knockouts: int = 0
    signal_pickups: int = 0
    signal_losses: int = 0
    uses: Counter = field(default_factory=Counter)
    visits: Counter = field(default_factory=Counter)


@dataclass(frozen=True)
class Moment:
    order: int
    round: int
    event: str
    tags: tuple
    actor: int
    involved: tuple


def point(pawn):
    return pawn["x"], pawn["y"]


def margin(frame):
    return sum((1 if p["side"] == 0 else -1) * p["hp"] for p in frame["pawns"])


def leader(value):
    return (value > 0) - (value < 0)


class Film:
    def __init__(self, record):
        self.record = record
        frames = record["frames"]
        self.members = [
            Contribution(p["name"], p["side"], p["role"], p["tool"])
            for p in frames[0]["pawns"]
        ]
        for member, pawn in zip(self.members, frames[0]["pawns"]):
            member.visits[point(pawn)] += 1
        self.moments = []
        self.round_ends = {1: 0}
        for order in range(1, len(frames)):
            self.consume(order, frames[order - 1], frames[order])

    def consume(self, order, before, after):
        actor = after["actor"]
        contribution = self.members[actor]
        contribution.actions += 1
        tags = []
        involved = {actor}
        for i, (left, right) in enumerate(zip(before["pawns"], after["pawns"])):
            old, new = point(left), point(right)
            recipient = self.members[i]
            if old != new:
                travel = abs(old[0] - new[0]) + abs(old[1] - new[1])
                recipient.displacement += travel
                recipient.moves += 1
                recipient.visits[new] += 1
                tags.append("movement")
            loss = left["hp"] - right["hp"]
            if loss:
                involved.add(i)
            if loss > 0:
                recipient.incoming += loss
                contribution.outgoing += loss
                tags.append("damage")
                if right["hp"] == 0:
                    contribution.knockouts += 1
                    tags.append("knockout")
            elif loss < 0:
                recipient.healed -= loss
                contribution.restored -= loss
                tags.append("healing")
        if before["carrier"] != after["carrier"]:
            previous = before["carrier"]
            current = after["carrier"]
            if previous is not None:
                self.members[previous].signal_losses += 1
                involved.add(previous)
            if current is not None:
                self.members[current].signal_pickups += 1
                involved.add(current)
            tags.append("possession")
        if leader(margin(before)) != leader(margin(after)):
            tags.append("lead change")
        if not tags:
            tags.append("stationary")
        contribution.uses.update(tags)
        self.round_ends[after["round"]] = order
        self.moments.append(
            Moment(
                order,
                after["round"],
                after["event"],
                tuple(tags),
                actor,
                tuple(sorted(involved)),
            )
        )

    def search(self, *, member=None, side=None, tag=None, first=1, last=None):
        matches = []
        for moment in self.moments:
            if moment.round < first or last is not None and moment.round > last:
                continue
            if member is not None and member not in moment.involved:
                continue
            if side is not None and self.members[moment.actor].side != side:
                continue
            if tag is not None and tag not in moment.tags:
                continue
            matches.append(moment)
        return matches

    def occupation(self, side=None):
        visits = Counter()
        for member in self.members:
            if side is None or side == member.side:
                visits.update(member.visits)
        return visits

    def round_table(self):
        frames = self.record["frames"]
        for number, index in self.round_ends.items():
            frame = frames[index]
            alive = [
                sum(p["hp"] > 0 for p in frame["pawns"] if p["side"] == s)
                for s in (0, 1)
            ]
            owner = frame["carrier"]
            yield dict(
                round=number,
                order=index,
                margin=margin(frame),
                home=alive[0],
                away=alive[1],
                holder=self.members[owner].name if owner is not None else "loose",
            )

    def stats(self):
        lines = ["MEMBER       DEALT  TAKEN  HEALS  KOs  MOVES  PICKUPS"]
        for m in self.members:
            lines.append(
                f"{m.name:12} {m.outgoing:5}  {m.incoming:5}  {m.restored:5}"
                f"  {m.knockouts:3}  {m.moves:5}  {m.signal_pickups:7}"
            )
        return lines

    def heatmap(self, side):
        visits = self.occupation(side)
        result = []
        for y, row in enumerate(self.record["rows"]):
            result.append(
                " ".join(
                    (
                        "#"
                        if tile == "#"
                        else str(min(9, visits[x, y])) if visits[x, y] else "."
                    )
                    for x, tile in enumerate(row)
                )
            )
        return result


def inspect_film(film):
    from .terminal import choose

    while True:
        mode = choose(
            "Match analysis",
            [
                "Member contributions",
                "Round timeline",
                "Arrival heatmap",
                "Decisive orders",
                "Back",
            ],
        )
        if mode == 4:
            return
        if mode == 0:
            print("\n".join(film.stats()))
        if mode == 1:
            for row in film.round_table():
                print(
                    "Round {round:2} • {home} vs {away} active • HP margin {margin:+}"
                    " • signal {holder}".format(**row)
                )
        if mode == 2:
            side = choose("Arrivals by company", ["Orchard", "Loom", "Both"])
            print("\n".join(film.heatmap(None if side == 2 else side)))
            print("1–9 = arrivals including deployment; 9 includes higher counts")
        if mode == 3:
            tags = ["knockout", "possession", "lead change", "healing"]
            tag = tags[choose("Event", tags)]
            moments = film.search(tag=tag)
            if not moments:
                print("No matching orders.")
            for moment in moments:
                print(f"#{moment.order:3} • round {moment.round}: {moment.event}")
