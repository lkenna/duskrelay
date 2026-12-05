"""Procedural terrain builders with two guaranteed deployment lanes.

Each generator writes only the left half of the field. Mirroring makes the
result suitable for paired comparisons where the companies swap starting sides.
"""

from collections import Counter
from dataclasses import dataclass
from random import Random

from .field import neighbors, paths, visible
from .rules import TILES


class Canvas:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.center = width // 2, height // 2
        self.cells = [["." for x in range(width)] for y in range(height)]

    def editable(self, x, y):
        return 1 < x <= self.center[0] and 0 <= y < self.height and y != self.center[1]

    def paint(self, x, y, tile):
        if tile not in TILES:
            raise ValueError("Unknown terrain glyph")
        if self.editable(x, y):
            self.cells[y][x] = tile

    def rectangle(self, left, top, right, bottom, tile):
        for y in range(top, bottom + 1):
            for x in range(left, right + 1):
                self.paint(x, y, tile)

    def cross(self, x, y, radius, tile):
        for step in range(-radius, radius + 1):
            self.paint(x + step, y, tile)
            self.paint(x, y + step, tile)

    def reflect(self):
        for row in self.cells:
            for x in range(self.width // 2):
                row[-1 - x] = row[x]

    def finish(self):
        self.reflect()
        return ["".join(row) for row in self.cells]

    def walk(self, rng, point, steps, tile):
        x, y = point
        for step in range(steps):
            self.paint(x, y, tile)
            dx, dy = rng.choice(((-1, 0), (1, 0), (0, 1), (0, -1)))
            x = min(self.center[0], max(2, x + dx))
            y = min(self.height - 1, max(0, y + dy))

    def anchors(self):
        return [
            (x, y)
            for y in range(self.height)
            for x in range(2, self.center[0] + 1)
            if self.editable(x, y)
        ]


def terrace(canvas, rng, density):
    """Stepped gravel landings, bounded by one-cell cover screens."""
    for y in range(0, canvas.height, 2):
        if rng.randrange(100) >= density:
            continue
        x = rng.randint(2, canvas.center[0])
        run = rng.randint(1, canvas.center[0] - 1)
        canvas.rectangle(x, y, x + run, y, ":")
        canvas.paint(x, y - 1, "+")
        if rng.choice((True, False)):
            canvas.paint(x + run, y + 1, "#")


def orchard(canvas, rng, density):
    """Rows of insulating pillars with working aisles between rows."""
    parity = rng.randrange(2)
    for x, y in canvas.anchors():
        if y % 2 != parity or rng.randrange(100) >= density:
            continue
        if x % 2 == 0:
            canvas.paint(x, y, "#")
            canvas.paint(x, y + 1, "+")
        else:
            canvas.paint(x, y, ":")


def channels(canvas, rng, density):
    """Wandering gravel channels with occasional deeper screening pockets."""
    length = len(canvas.anchors()) * density // 100
    while length > 0:
        steps = min(length, rng.randint(2, 6))
        x, y = rng.choice(canvas.anchors())
        canvas.walk(rng, (x, y), steps, ":")
        if rng.random() < 0.65:
            canvas.paint(x, y, "+")
        length -= steps


def foundry(canvas, rng, density):
    """Individual workstations occupy rectangular parcels."""
    for y in range(0, canvas.height, 3):
        for x in range(2, canvas.center[0] + 1, 3):
            if rng.randrange(100) >= density:
                continue
            canvas.rectangle(x, y, x + 1, y + 1, ":")
            canvas.paint(x, y, "#")
            canvas.paint(x + 1, y, "+")
            if rng.random() < 0.5:
                canvas.paint(x, y + 1, "+")


def scattered(canvas, rng, density):
    for x, y in canvas.anchors():
        if rng.randrange(100) < density:
            canvas.paint(x, y, rng.choice("::++#"))


BUILDERS = {
    "scattered": scattered,
    "terrace": terrace,
    "orchard": orchard,
    "channels": channels,
    "foundry": foundry,
}


def create_field(seed, width, height, density, pattern):
    rng = Random(seed)
    canvas = Canvas(width, height)
    BUILDERS[pattern](canvas, rng, density)
    return canvas.finish()


@dataclass(frozen=True)
class Survey:
    width: int
    height: int
    tiles: Counter
    passable_cells: int
    connected_cells: int
    crossing_cost: int
    signal_cost: int
    covered_approaches: int
    sight_lines: int

    @classmethod
    def measure(cls, rows):
        width, height = len(rows[0]), len(rows)
        center = width // 2, height // 2
        left_gate = 0, height // 2
        right_gate = width - 1, height // 2
        costs = paths(rows, left_gate, set(), width * height * 2)
        tiles = Counter(tile for row in rows for tile in row)
        approaches = sum(
            TILES[rows[y][x]].cover > 0 for x, y in neighbors(rows, center)
        )
        sight = 0
        for y in range(height):
            if visible(rows, (0, y), (width - 1, y)):
                sight += 1
        return cls(
            width,
            height,
            tiles,
            width * height - tiles["#"],
            len(costs),
            costs.get(right_gate, -1),
            costs.get(center, -1),
            approaches,
            sight,
        )

    def report(self):
        return [
            f"{self.width} × {self.height} field",
            f"{self.connected_cells}/{self.passable_cells} passable cells connected to home gate",
            f"Minimum movement cost gate to gate: {self.crossing_cost}",
            f"Minimum movement cost to signal: {self.signal_cost}",
            f"Adjacent screens or gravel at signal: {self.covered_approaches}",
            f"Unbroken horizontal sight lines: {self.sight_lines}/{self.height}",
            "Terrain: "
            + ", ".join(f"{TILES[k].name} {v}" for k, v in sorted(self.tiles.items())),
        ]
