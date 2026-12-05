"""Read-only battlefield overlays for the active player's decision."""

from collections import Counter
from dataclasses import dataclass

from .movement import stride
from .field import distance, paths, visible
from .forecast import evaluate
from .landscape import Survey
from .rules import TILES, TOOLS
from .terminal import choose, describe


@dataclass(frozen=True)
class Contact:
    index: int
    name: str
    distance: int
    reach: int
    clear: bool
    chance: int
    low: int
    high: int

    @property
    def immediate(self):
        return self.distance <= self.reach and self.clear

    def description(self):
        if self.distance > self.reach:
            reach = f"{self.distance-self.reach} beyond reach"
        elif not self.clear:
            reach = "sight blocked"
        else:
            reach = f"{self.chance}% for {self.low}–{self.high}"
        return f"{self.name} • gap {self.distance} • {reach}"


class Lens:
    def __init__(self, match):
        self.game = match

    def contacts(self, index):
        game = self.game
        attacker = game.pawns[index]
        output = []
        for i, opponent in enumerate(game.pawns):
            if not opponent.hp or opponent.side == attacker.side:
                continue
            forecast = evaluate(attacker, opponent, game.rows, game.conditions)
            output.append(
                Contact(
                    i,
                    opponent.name,
                    distance(attacker.point, opponent.point),
                    TOOLS[attacker.tool].reach,
                    visible(game.rows, attacker.point, opponent.point),
                    forecast.chance,
                    forecast.minimum,
                    forecast.maximum,
                )
            )
        return sorted(output, key=lambda c: (not c.immediate, c.distance, c.index))

    def positions(self):
        return {p.point: i for i, p in enumerate(self.game.pawns) if p.hp}

    def threats(self, side):
        """Number of enemies able to cast on each passable tile without moving."""
        rows = self.game.rows
        reach = Counter()
        for enemy in self.game.pawns:
            if not enemy.hp or enemy.side == side:
                continue
            radius = TOOLS[enemy.tool].reach
            for y in range(
                max(0, enemy.y - radius), min(len(rows), enemy.y + radius + 1)
            ):
                for x in range(
                    max(0, enemy.x - radius), min(len(rows[0]), enemy.x + radius + 1)
                ):
                    gap = distance(enemy.point, (x, y))
                    if (
                        0 < gap <= radius
                        and rows[y][x] != "#"
                        and visible(rows, enemy.point, (x, y))
                    ):
                        reach[x, y] += 1
        return reach

    def travel(self, index):
        game = self.game
        p = game.pawns[index]
        if not p.hp:
            return {}
        budget = stride(game, index)
        occupied = set(self.positions()) - {p.point}
        return paths(game.rows, p.point, occupied, budget, game.conditions)

    def overlay(self, values, *, caption, include_members=True):
        game = self.game
        tokens = "AaBbCcDd"
        occupied = self.positions() if include_members else {}
        lines = [caption, "    " + " ".join(f"{x:X}" for x in range(game.rules.width))]
        for y, row in enumerate(game.rows):
            cells = []
            for x, tile in enumerate(row):
                p = x, y
                if p in occupied:
                    cells.append(tokens[occupied[p]])
                elif p in values:
                    value = values[p]
                    cells.append(str(min(9, value)))
                elif tile == "#":
                    cells.append("#")
                else:
                    cells.append("·")
            lines.append(f" {y:X}  " + " ".join(cells))
        return lines

    def member_report(self, index):
        game = self.game
        p = game.pawns[index]
        tile = TILES[game.rows[p.y][p.x]]
        lines = [
            f"{p.name} • {p.role} • HP {p.hp}/{p.max_hp}",
            f"Location {p.x:X},{p.y:X} • {tile.name} • cover {tile.cover}",
            f"{p.tool} • {p.coat} • stride {stride(game,index)}",
        ]
        if p.braced:
            lines.append("Braced until next activation")
        if game.carrier == index:
            lines.append("Carrying the signal")
        if p.hp:
            lines.extend(c.description() for c in self.contacts(index))
        return lines


def inspect_field(game):
    lens = Lens(game)
    while True:
        mode = choose(
            "Field inspection",
            [
                "Movement costs",
                "Enemy reach",
                "Inspect member",
                "Cast forecast",
                "Terrain survey",
                "Back",
            ],
        )
        if mode == 5:
            return
        if mode == 0:
            if game.moved:
                print("Movement already used in this activation.")
            else:
                print(
                    "\n".join(
                        lens.overlay(
                            lens.travel(game.actor_index),
                            caption="Reachable tiles • cost to enter",
                        )
                    )
                )
        if mode == 1:
            print(
                "\n".join(
                    lens.overlay(
                        lens.threats(game.actor.side),
                        caption="Immediate threats • number of opposing casts",
                    )
                )
            )
        if mode == 2:
            who = choose("Member", [p.name for p in game.pawns])
            print("\n".join(lens.member_report(who)))
        if mode == 3:
            orders = [o for o in game.legal() if o.kind == "cast"]
            if not orders:
                print("No targets in range.")
                continue
            order = orders[choose("Target", [describe(game, o) for o in orders])]
            cast = evaluate(
                game.actor, game.pawns[order.target], game.rows, game.conditions
            )
            print("\n".join(cast.report()))
        if mode == 4:
            print("\n".join(Survey.measure(game.rows).report()))
