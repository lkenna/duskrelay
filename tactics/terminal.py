"""Text board and menus; accepts ordinary piped input for offline verification."""

from .rules import TILES


def choose(title, labels):
    print("\n" + title)
    for number, label in enumerate(labels, 1):
        print(f" {number:2}  {label}")
    while True:
        answer = input("> ").strip()
        if answer.isdecimal() and 1 <= int(answer) <= len(labels):
            return int(answer) - 1
        print(f"Choose 1 through {len(labels)}.")


def number(title, minimum, maximum):
    while True:
        answer = input(f"{title} [{minimum}–{maximum}] > ").strip()
        if answer.isdecimal() and minimum <= int(answer) <= maximum:
            return int(answer)
        print("Enter a number in range.")


def render(rows, frame, objective):
    cells = [list(row) for row in rows]
    if objective == "relay":
        x, y = frame["signal"]
        cells[y][x] = "@"
    letters = "AaBbCcDd"
    for i, p in enumerate(frame["pawns"]):
        if p["hp"]:
            cells[p["y"]][p["x"]] = letters[i]
    print("    " + " ".join(f"{i:X}" for i in range(len(rows[0]))))
    for y, row in enumerate(cells):
        print(f" {y:X}  " + " ".join(row))
    print("Uppercase = home   lowercase = away   @ = signal")
    print("   ".join(f"{tile.glyph} {tile.name}" for tile in TILES.values()))
    for side in (0, 1):
        print(
            " | ".join(
                f"{letters[i]} {p['name']} {p['hp']}HP"
                + (" @" if i == frame["carrier"] else "")
                for i, p in enumerate(frame["pawns"])
                if p["side"] == side
            )
        )
    print(f"Round {frame['round']} • {frame['event']}")


def describe(game, order):
    if order.kind == "move":
        x, y = order.point
        return f"Move to {x:X},{y:X} ({TILES[game.rows[y][x]].name})"
    if order.kind == "brace":
        return "Brace and end activation"
    name = game.pawns[order.target].name
    if order.kind == "mend":
        return "Mend " + name
    chance, low, high = game.forecast(order.target)
    return f"Cast at {name} • {chance}% hit • {low}–{high} damage"


def play(game):
    print(game.conditions.describe())
    print(
        "Relay: take @ to the opposite edge. At timeout, possession then remaining HP decides."
        if game.rules.objective == "relay"
        else "Elimination: defeat all opponents or lead on HP at timeout."
    )
    while game.result() is None:
        if game.actor.side:
            game.auto()
            print(game.last_event)
            continue
        # End-of-order frames show the preceding activation. The board positions
        # and health are still current; the prompt names the new actor.
        render(game.rows, game.frames[-1], game.rules.objective)
        orders = game.legal()
        kinds = [
            kind
            for kind in ("move", "cast", "mend", "brace")
            if any(o.kind == kind for o in orders)
        ]
        options = kinds + [
            "Autoplay to result",
            "Suspend fixture",
            "Coach advice",
            "Inspect field",
            "Leave unscored",
        ]
        selected = options[
            choose(
                f"{game.actor.name} • {game.actor.role} • {game.actor.tool}", options
            )
        ]
        if selected == "Autoplay to result":
            game.finish()
            break
        if selected == "Inspect field":
            from .lens import inspect_field

            inspect_field(game)
            continue
        if selected == "Coach advice":
            from .coaching import print_advice

            print_advice(game, orders)
            continue
        if selected == "Suspend fixture":
            return "suspend"
        if selected == "Leave unscored":
            return "leave"
        subset = [o for o in orders if o.kind == selected]
        if len(subset) == 1:
            game.apply(subset[0])
        else:
            index = choose(
                "Choose order", [describe(game, o) for o in subset] + ["Back"]
            )
            if index < len(subset):
                game.apply(subset[index])
    render(game.rows, game.frames[-1], game.rules.objective)
    return "complete"


def review(replay):
    frames = replay["frames"]
    index = 0
    while True:
        render(replay["rows"], frames[index], replay["rules"]["objective"])
        action = choose(
            f"Order {index}/{len(frames)-1}",
            ["Next", "Previous", "Jump to order", "Match analysis", "Back"],
        )
        if action == 0:
            index = min(index + 1, len(frames) - 1)
        elif action == 1:
            index = max(index - 1, 0)
        elif action == 2:
            index = number("Order", 0, len(frames) - 1)
        elif action == 3:
            from .film import Film, inspect_film

            inspect_film(Film(replay))
        else:
            return
