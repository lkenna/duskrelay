"""An inspectable list of the contributions used to resolve a cast."""

from dataclasses import dataclass
from .field import distance
from .rules import ADVANTAGE, COATS, ROLES, TILES, TOOLS
from .signals import cast_modifiers


@dataclass(frozen=True)
class Factor:
    source: str
    amount: int


@dataclass(frozen=True)
class Cast:
    attacker: str
    defender: str
    chance_factors: tuple
    impact_factors: tuple

    @property
    def chance(self):
        return max(25, min(96, sum(f.amount for f in self.chance_factors)))

    @property
    def raw_impact(self):
        return sum(f.amount for f in self.impact_factors)

    @property
    def minimum(self):
        return max(1, self.raw_impact)

    @property
    def maximum(self):
        return max(1, self.raw_impact + 3)

    @property
    def expected(self):
        values = range(self.minimum, self.maximum + 1)
        return sum(values) / len(values) * self.chance / 100

    def roll(self, rng):
        if rng.randrange(100) >= self.chance:
            return 0
        return rng.randint(self.minimum, self.maximum)

    def report(self):
        lines = [f"{self.attacker} → {self.defender}"]
        for title, factors in (
            ("Accuracy", self.chance_factors),
            ("Impact", self.impact_factors),
        ):
            lines.append(title)
            for factor in factors:
                lines.append(f"  {factor.amount:+3}  {factor.source}")
        lines.append(
            f"{self.chance}% hit • {self.minimum}–{self.maximum} damage on hit"
        )
        return lines


def evaluate(attacker, defender, rows, conditions):
    role = ROLES[attacker.role]
    tool = TOOLS[attacker.tool]
    armor = COATS[defender.coat]
    defended = ROLES[defender.role]
    tile = TILES[rows[defender.y][defender.x]]
    acc = [Factor(role.name, role.skill), Factor(tool.name, tool.aim)]
    power = [
        Factor(role.name, role.force),
        Factor(tool.name, tool.force),
        Factor(defended.name + " guard", -defended.guard),
        Factor(armor.name, -armor.guard),
    ]
    if attacker.practice.aim_bonus:
        acc.append(Factor("focus practice", attacker.practice.aim_bonus))
    if attacker.practice.drive:
        power.append(Factor("drive practice", attacker.practice.drive))
    if defender.practice.ward:
        power.append(Factor("ward practice", -defender.practice.ward))
    if tile.cover:
        acc.append(Factor(tile.name, -tile.cover))
    if ADVANTAGE[tool.kind] == TOOLS[defender.tool].kind:
        acc.append(Factor("resonance advantage", 8))
        power.append(Factor("resonance advantage", 2))
    if defender.braced:
        power.append(Factor("braced", -4 if defender.role == "Keeper" else -2))
        if attacker.role == "Breaker":
            power.append(Factor("breaker specialty", 3))
    adjustment = cast_modifiers(
        conditions, tool.kind, distance(attacker.point, defender.point), tile.cover
    )
    acc.extend(Factor(key, value) for key, value in adjustment.items())
    return Cast(attacker.name, defender.name, tuple(acc), tuple(power))
