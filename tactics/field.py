"""Generated arenas have an open middle corridor and clear deployment columns."""

from heapq import heappop, heappush

from .rules import TILES
from .signals import step_cost


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def neighbors(rows, point):
    x, y = point
    for p in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
        a, b = p
        if 0 <= a < len(rows[0]) and 0 <= b < len(rows) and TILES[rows[b][a]].cost:
            yield p


def paths(rows, origin, occupied, budget, conditions=None):
    costs = {origin: 0}
    todo = [(0, origin)]
    while todo:
        cost, here = heappop(todo)
        if cost != costs[here]:
            continue
        for there in neighbors(rows, here):
            if there in occupied:
                continue
            x, y = there
            total = cost + TILES[rows[y][x]].cost
            if conditions is not None:
                total += step_cost(conditions, rows[y][x])
            if total <= budget and total < costs.get(there, float("inf")):
                costs[there] = total
                heappush(todo, (total, there))
    return costs


def visible(rows, origin, target):
    """Check crossed cells in both axes using an integer supercover walk."""
    x, y = origin
    tx, ty = target
    dx, dy = abs(tx - x), abs(ty - y)
    sx = 1 if tx > x else -1
    sy = 1 if ty > y else -1
    ix = iy = 0
    while (x, y) != target:
        cross_x = (1 + 2 * ix) * dy
        cross_y = (1 + 2 * iy) * dx
        if cross_x == cross_y:
            if rows[y][x + sx] == "#" and rows[y + sy][x] == "#":
                return False
        if cross_x <= cross_y:
            x += sx
            ix += 1
        if cross_y <= cross_x:
            y += sy
            iy += 1
        if (x, y) != target and TILES[rows[y][x]].blocks_sight:
            return False
    return True
