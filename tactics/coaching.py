"""Company instructions for the baseline auto-player.

Each candidate order is valued in the same units. The coach sheet uses the
same breakdown that selects the actual order, which makes bot turns inspectable.
"""

from dataclasses import dataclass
from .field import distance, visible
from .rules import TILES, TOOLS


@dataclass(frozen=True)
class Policy:
    name: str
    advance: float
    engage: float
    heal: float
    screen: float
    possession: float
    pressure: float


POLICIES = {
    "balanced": Policy("balanced", 2, 15, 14, 1, 32, 8),
    "courier": Policy("courier", 5, 10, 10, 0.5, 40, 4),
    "pressure": Policy("pressure", 1.5, 19, 9, 0.5, 24, 12),
    "support": Policy("support", 2, 12, 22, 2, 28, 6),
}


@dataclass(frozen=True)
class Reason:
    name: str
    value: float


@dataclass(frozen=True)
class Candidate:
    order: object
    reasons: tuple

    @property
    def value(self):
        return sum(reason.value for reason in self.reasons)


class Coach:
    def __init__(self, game, policy):
        self.game = game
        self.policy = policy
        self.actor = game.actor
        self.enemies = [
            (i, p)
            for i, p in enumerate(game.pawns)
            if p.hp and p.side != self.actor.side
        ]
        self.nearest = min(
            self.enemies, key=lambda pair: distance(self.actor.point, pair[1].point)
        )[1]
        self.goal = self.destination()

    def destination(self):
        game = self.game
        if game.rules.objective == "elimination":
            return self.nearest.point
        if game.actor_index == game.carrier:
            return (1 - self.actor.side) * (game.rules.width - 1), self.actor.y
        if game.carrier is not None:
            carrier = game.pawns[game.carrier]
            if carrier.side == self.actor.side:
                # Avoid piling into an ally's path to the opposing edge.
                return self.nearest.point
        return game.signal

    def cast_value(self, target):
        chance, low, high = self.game.forecast(target)
        results = [
            Reason("engagement", self.policy.engage),
            Reason("expected impact", (low + high) * chance / 200),
        ]
        if self.game.pawns[target].hp <= high:
            results.append(Reason("possible knockout", 10))
        if self.game.carrier == target:
            results.append(Reason("disrupt possession", 6))
        return results

    def mend_value(self, target):
        ally = self.game.pawns[target]
        return [
            Reason("support priority", self.policy.heal),
            Reason("recoverable health", min(8, ally.max_hp - ally.hp)),
        ]

    def move_value(self, point):
        p = self.actor
        before = distance(p.point, self.goal)
        after = distance(point, self.goal)
        result = [Reason("advance", (before - after) * self.policy.advance)]
        if self.game.rules.objective == "relay" and point == self.goal:
            result.append(Reason("objective", self.policy.possession))
        threats = [
            enemy
            for _, enemy in self.enemies
            if distance(point, enemy.point) <= TOOLS[p.tool].reach
            and visible(self.game.rows, point, enemy.point)
        ]
        if threats:
            result.append(Reason("in casting range", self.policy.pressure))
        x, y = point
        cover = TILES[self.game.rows[y][x]].cover
        if cover:
            result.append(Reason("terrain shelter", cover * self.policy.screen / 20))
        return result

    def candidate(self, order):
        if order.kind == "cast":
            reasons = self.cast_value(order.target)
        elif order.kind == "mend":
            reasons = self.mend_value(order.target)
        elif order.kind == "move":
            reasons = self.move_value(order.point)
        else:
            reasons = [Reason("hold position", 0)]
        return Candidate(order, tuple(reasons))

    def ranked(self, orders):
        choices = [self.candidate(order) for order in orders]
        return sorted(choices, key=lambda c: c.value, reverse=True)


def advise(game, orders):
    policy = POLICIES[game.policies[game.actor.side]]
    return Coach(game, policy).ranked(orders)


def print_advice(game, orders):
    from .terminal import describe

    policies = game.policies
    print(f"{game.actor.name} • {policies[game.actor.side]} instructions")
    for rank, candidate in enumerate(advise(game, orders)[:5], 1):
        print(f"{rank}. {describe(game,candidate.order)} • {candidate.value:.1f}")
        for reason in candidate.reasons:
            print(f"     {reason.name} {reason.value:+.1f}")
