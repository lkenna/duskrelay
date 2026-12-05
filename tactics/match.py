"""A match alternates individual activations. Each activation allows a move and an order."""

from dataclasses import asdict, dataclass
from random import Random

from .field import distance, paths, visible
from .landscape import BUILDERS, create_field
from .forecast import evaluate
from .training import Practice
from .coaching import advise
from .signals import draw_conditions, recovery
from .rules import ROLES, TOOLS


@dataclass(frozen=True)
class Format:
    width: int = 11
    height: int = 7
    rounds: int = 12
    density: int = 36
    objective: str = "relay"
    pattern: str = "scattered"
    climate: str = "neutral"

    def __post_init__(self):
        if any(
            type(value) is not int
            for value in (self.width, self.height, self.rounds, self.density)
        ):
            raise ValueError("Field dimensions, rounds, and density must be integers.")
        if self.width not in (9, 11, 13, 15) or self.height not in (7, 9, 11):
            raise ValueError("Choose an odd supported board size.")
        if not 1 <= self.rounds <= 40 or not 0 <= self.density <= 80:
            raise ValueError("Rounds must be 1–40 and terrain density 0–80.")
        if self.climate not in ("neutral", "coastal", "upland", "variable"):
            raise ValueError("Unknown climate.")
        if self.pattern not in BUILDERS:
            raise ValueError("Unknown terrain pattern.")
        if self.objective not in ("relay", "elimination"):
            raise ValueError("Unknown objective.")


@dataclass
class Pawn:
    name: str
    role: str
    tool: str
    coat: str
    side: int
    x: int
    y: int
    hp: int
    braced: bool = False
    practice: Practice = Practice()

    @property
    def point(self):
        return self.x, self.y

    @property
    def max_hp(self):
        return ROLES[self.role].health


@dataclass(frozen=True)
class Order:
    kind: str
    target: int = -1
    point: tuple = ()


class Match:
    def __init__(self, league, seed, rules, record=True):
        self.rules = rules
        self.seed = seed
        self.rng = Random(seed)
        self.conditions = draw_conditions(seed, rules.climate)
        self.rows = create_field(
            seed, rules.width, rules.height, rules.density, rules.pattern
        )
        self.policies = tuple(c.get("policy", "balanced") for c in league["clubs"])
        self.pawns = []
        self.clock = seed % 2
        self.start = self.clock
        self.moved = False
        self.signal = rules.width // 2, rules.height // 2
        self.carrier = None
        self.delivered = None
        self.frames = []
        self.orders_taken = []
        self.record = record
        for slot in range(4):
            for side, club in enumerate(league["clubs"]):
                m = club["members"][club["active"][slot]]
                self.pawns.append(
                    Pawn(
                        m["name"],
                        m["role"],
                        m["tool"],
                        m["coat"],
                        side,
                        side * (rules.width - 1),
                        slot * (rules.height - 1) // 3,
                        ROLES[m["role"]].health,
                        practice=Practice.from_member(m),
                    )
                )
        self.log("Deployment")

    @property
    def actor_index(self):
        return self.clock % len(self.pawns)

    @property
    def actor(self):
        return self.pawns[self.actor_index]

    @property
    def round(self):
        return 1 + (self.clock - self.start) // len(self.pawns)

    def result(self):
        if self.delivered is not None:
            return self.delivered
        hp = [sum(p.hp for p in self.pawns if p.side == side) for side in (0, 1)]
        if min(hp) and self.round <= self.rules.rounds:
            return None
        if self.carrier is not None and min(hp):
            return self.pawns[self.carrier].side
        return -1 if hp[0] == hp[1] else int(hp[1] > hp[0])

    def log(self, text):
        self.last_event = text
        if self.record:
            self.frames.append(
                dict(
                    event=text,
                    clock=self.clock,
                    round=self.round,
                    actor=self.actor_index,
                    signal=self.signal,
                    carrier=self.carrier,
                    pawns=[asdict(p) for p in self.pawns],
                )
            )

    def brief(self):
        return dict(
            seed=self.seed,
            rules=asdict(self.rules),
            rows=self.rows,
            frames=self.frames,
            result=self.result(),
        )

    def forecast(self, defender):
        cast = evaluate(self.actor, self.pawns[defender], self.rows, self.conditions)
        return cast.chance, cast.minimum, cast.maximum

    def legal(self):
        if self.result() is not None:
            return []
        actor = self.actor
        orders = []
        if not self.moved:
            from .movement import stride

            budget = stride(self, self.actor_index)
            occupied = {p.point for p in self.pawns if p.hp and p is not actor}
            costs = paths(self.rows, actor.point, occupied, budget, self.conditions)
            orders.extend(Order("move", point=p) for p in costs if p != actor.point)
        for i, p in enumerate(self.pawns):
            if not p.hp or p is actor:
                continue
            gap = distance(p.point, actor.point)
            if actor.side != p.side:
                if gap <= TOOLS[actor.tool].reach and visible(
                    self.rows, actor.point, p.point
                ):
                    orders.append(Order("cast", target=i))
            elif actor.role == "Caller" and gap == 1 and p.hp < p.max_hp:
                orders.append(Order("mend", target=i))
        return orders + [Order("brace")]

    def apply(self, order):
        if order not in self.legal():
            raise ValueError("This order is unavailable.")
        self._resolve(order)

    def _resolve(self, order):
        if self.record:
            self.orders_taken.append(order)
        p = self.actor
        idx = self.actor_index
        if order.kind == "move":
            p.x, p.y = order.point
            self.moved = True
            text = f"{p.name} moves to {p.point}."
            if self.rules.objective == "relay":
                if self.carrier is None and p.point == self.signal:
                    self.carrier = idx
                    text += " Takes the signal."
                if self.carrier == idx:
                    self.signal = p.point
                    if p.x == (1 - p.side) * (self.rules.width - 1):
                        self.delivered = p.side
                        text += " Delivers the signal!"
            self.log(text)
            return
        if order.kind == "brace":
            p.braced = True
            text = f"{p.name} braces until their next activation."
        elif order.kind == "mend":
            target = self.pawns[order.target]
            healed = min(
                recovery(self.conditions, self.rows[p.y][p.x]),
                target.max_hp - target.hp,
            )
            target.hp += healed
            text = f"{p.name} restores {healed} HP to {target.name}."
        else:
            target = self.pawns[order.target]
            cast = evaluate(p, target, self.rows, self.conditions)
            chance = cast.chance
            damage = cast.roll(self.rng)
            target.hp = max(0, target.hp - damage)
            text = (
                f"{p.name} casts at {target.name}: {damage} damage ({chance}% chance)."
            )
            if target.hp == 0:
                text += " Out of play."
                if self.carrier == order.target:
                    self.carrier = None
                    text += " Drops the signal."
        self.log(text)
        self.clock += 1
        while not self.actor.hp:
            self.clock += 1
        self.actor.braced = False
        self.moved = False

    def auto(self):
        orders = self.legal()
        order = decide(self, orders)
        self._resolve(order)

    def finish(self):
        while self.result() is None:
            self.auto()
        return self.result()


def decide(game, orders):
    return advise(game, orders)[0].order
