"""Parameterised start conditions for fair trials on generated boards."""

from dataclasses import dataclass
from random import Random


@dataclass(frozen=True)
class Conditions:
    weather: str
    ground: str
    light: str

    def describe(self):
        return f"{self.weather} air • {self.ground} ground • {self.light} light"


WEATHER = ("still", "mist", "static")
GROUND = ("firm", "soft", "slick")
LIGHT = ("bright", "dusk", "glare")


def draw_conditions(seed, climate):
    if climate == "neutral":
        return Conditions("still", "firm", "bright")
    rng = Random(seed ^ 0xB4C77)
    if climate == "coastal":
        return Conditions(
            rng.choice(("still", "mist", "mist")),
            rng.choice(("firm", "soft", "slick")),
            rng.choice(("dusk", "bright")),
        )
    if climate == "upland":
        return Conditions(
            rng.choice(("still", "static", "static")),
            rng.choice(("firm", "firm", "slick")),
            rng.choice(("glare", "bright")),
        )
    if climate == "variable":
        return Conditions(rng.choice(WEATHER), rng.choice(GROUND), rng.choice(LIGHT))
    raise ValueError("Unknown climate")


def cast_modifiers(conditions, kind, gap, cover):
    adjustments = {}
    if conditions.weather == "mist" and gap > 1:
        adjustments["mist at distance"] = -3 * (gap - 1)
    if conditions.weather == "static" and kind == "arc":
        adjustments["charged air"] = 6
    if conditions.light == "glare" and not cover:
        adjustments["glare"] = -4
    if conditions.light == "dusk" and cover:
        adjustments["fading light"] = -4
    return adjustments


def step_cost(conditions, tile):
    if conditions.ground == "soft" and tile == ":":
        return 1
    if conditions.ground == "slick" and tile == "+":
        return 1
    return 0


def recovery(conditions, tile):
    base = 8
    if conditions.weather == "static":
        base += 1
    if conditions.weather == "mist" and tile == "+":
        base += 1
    return base
