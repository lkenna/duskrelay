"""Small integer rules keep forecasts, rolls and reports in the same units."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Role:
    name: str
    health: int
    force: int
    guard: int
    stride: int
    skill: int
    specialty: str


ROLES = {
    r.name: r
    for r in (
        Role("Keeper", 32, 4, 3, 4, 72, "Holding grants extra guard"),
        Role("Runner", 22, 3, 1, 6, 77, "Carries the signal without slowing"),
        Role("Caller", 24, 3, 1, 4, 82, "Can mend an adjacent ally"),
        Role("Breaker", 28, 6, 2, 4, 70, "Hits harder against braced enemies"),
    )
}


@dataclass(frozen=True)
class Tool:
    name: str
    price: int
    force: int
    reach: int
    aim: int
    burden: int
    kind: str


TOOLS = {
    t.name: t
    for t in (
        Tool("Glint rod", 45, 4, 2, 5, 0, "arc"),
        Tool("Pulse mitt", 38, 6, 1, 8, 0, "pulse"),
        Tool("Echo fork", 70, 5, 3, -4, 1, "arc"),
        Tool("Wake bell", 90, 9, 1, -2, 1, "pulse"),
        Tool("Thread spool", 78, 3, 4, -6, 1, "thread"),
        Tool("Quartz ring", 55, 5, 2, 1, 0, "thread"),
    )
}


@dataclass(frozen=True)
class Coat:
    name: str
    price: int
    guard: int
    burden: int


COATS = {
    c.name: c
    for c in (
        Coat("Travel weave", 20, 0, 0),
        Coat("Felt mantle", 40, 1, 0),
        Coat("Shell jacket", 65, 3, 1),
        Coat("Mirror mail", 95, 4, 2),
    )
}

ITEMS = {**TOOLS, **COATS}
ADVANTAGE = {"arc": "thread", "thread": "pulse", "pulse": "arc"}


@dataclass(frozen=True)
class Tile:
    glyph: str
    name: str
    cost: int
    cover: int
    blocks_sight: bool = False


TILES = {
    t.glyph: t
    for t in (
        Tile(".", "floor", 1, 0),
        Tile(":", "gravel", 2, 6),
        Tile("+", "screens", 2, 14),
        Tile("#", "pillar", 0, 0, True),
    )
}
