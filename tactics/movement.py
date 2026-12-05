from .rules import ROLES, COATS, TOOLS


def stride(game, index):
    p = game.pawns[index]
    base = ROLES[p.role].stride - COATS[p.coat].burden - TOOLS[p.tool].burden
    if game.carrier == index and p.role != "Runner":
        base -= 2
    return max(1, base)
