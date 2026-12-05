"""Consistency checks for persisted league state and archived battle records.

These checks can also be used by extensions before importing an edited save.
They deliberately identify the failing field, since debugging a simulation by
reading an entire JSON document is impractical.
"""

from .coaching import POLICIES
from .training import Practice
from .rules import COATS, ITEMS, ROLES, TOOLS, TILES


class InvalidRecord(ValueError):
    def __init__(self, location, problem):
        self.location = location
        self.problem = problem
        super().__init__(f"{location}: {problem}")


def mapping(value, location):
    if not isinstance(value, dict):
        raise InvalidRecord(location, "expected an object")
    return value


def array(value, location, length=None):
    if not isinstance(value, (list, tuple)):
        raise InvalidRecord(location, "expected a list")
    if length is not None and len(value) != length:
        raise InvalidRecord(location, f"expected {length} entries")
    return value


def bounded(value, location, low, high=None):
    if type(value) is not int:
        raise InvalidRecord(location, "expected an integer")
    if value < low or high is not None and value > high:
        raise InvalidRecord(location, f"{value} outside allowed range")
    return value


def word(value, location):
    if not isinstance(value, str) or not value.strip():
        raise InvalidRecord(location, "expected text")
    return value


def member_of(value, location, choices):
    if not isinstance(value, str) or value not in choices:
        raise InvalidRecord(location, f"unknown value {value!r}")
    return value


def field(record, name, location):
    if name not in record:
        raise InvalidRecord(location, f"missing {name}")
    return record[name]


def validate_member(record, location):
    mapping(record, location)
    name = word(record.get("name"), location + ".name")
    member_of(record.get("role"), location + ".role", ROLES)
    member_of(record.get("tool"), location + ".tool", TOOLS)
    member_of(record.get("coat"), location + ".coat", COATS)
    bounded(record.get("appearances"), location + ".appearances", 0)
    try:
        Practice.from_member(record)
    except ValueError as exc:
        raise InvalidRecord(location + ".practice", str(exc)) from exc
    return name


def validate_club(record, location, weeks):
    mapping(record, location)
    member_of(record.get("policy", "balanced"), location + ".policy", POLICIES)
    word(record.get("title"), location + ".title")
    members = array(record.get("members"), location + ".members")
    if len(members) < 4:
        raise InvalidRecord(location, "at least four members required")
    names = set()
    appearances = 0
    for index, member in enumerate(members):
        name = validate_member(member, f"{location}.members[{index}]")
        if name in names:
            raise InvalidRecord(location, "duplicate member name")
        names.add(name)
        appearances += member["appearances"]
    if appearances != weeks * 4:
        raise InvalidRecord(
            location, "appearance total disagrees with settled fixtures"
        )
    active = array(record.get("active"), location + ".active", 4)
    for index in active:
        bounded(index, location + ".active", 0, len(members) - 1)
    if len(set(active)) != len(active):
        raise InvalidRecord(location + ".active", "duplicate formation slot")
    for item in array(record.get("bag"), location + ".bag"):
        member_of(item, location + ".bag", ITEMS)
    bounded(record.get("purse"), location + ".purse", 0)
    played = sum(
        bounded(record.get(k), location + "." + k, 0)
        for k in ("wins", "draws", "losses")
    )
    if played != weeks:
        raise InvalidRecord(location, "standings disagree with settled fixtures")


def validate_league(record):
    mapping(record, "league")
    bounded(record.get("version"), "version", 1, 1)
    week = bounded(record.get("week"), "week", 1)
    clubs = array(record.get("clubs"), "clubs", 2)
    for i, club in enumerate(clubs):
        validate_club(club, f"clubs[{i}]", week - 1)
    if clubs[0]["wins"] != clubs[1]["losses"] or clubs[1]["wins"] != clubs[0]["losses"]:
        raise InvalidRecord("clubs", "opposing records do not balance")
    balances = [160, 160]
    prev_week = 1
    for index, row in enumerate(array(record.get("ledger"), "ledger")):
        label = f"ledger[{index}]"
        mapping(row, label)
        side = bounded(row.get("side"), label + ".side", 0, 1)
        prev_week = bounded(row.get("week"), label + ".week", prev_week, week)
        word(row.get("reason"), label + ".reason")
        if type(row.get("amount")) is not int:
            raise InvalidRecord(label, "invalid transaction amount")
        balances[side] += row["amount"]
        if bounded(row.get("balance"), label + ".balance", 0) != balances[side]:
            raise InvalidRecord(label, "running balance mismatch")
    if balances != [c["purse"] for c in clubs]:
        raise InvalidRecord("ledger", "closing balance differs from purse")


def coordinate(value, location, width, height):
    x, y = array(value, location, 2)
    return bounded(x, location + ".x", 0, width - 1), bounded(
        y, location + ".y", 0, height - 1
    )


def validate_rows(rows):
    array(rows, "rows")
    if not rows:
        raise InvalidRecord("rows", "empty field")
    width = len(word(rows[0], "rows[0]"))
    for index, row in enumerate(rows):
        if len(word(row, f"rows[{index}]")) != width:
            raise InvalidRecord("rows", "field is not rectangular")
        if set(row) - set(TILES):
            raise InvalidRecord("rows", "unknown terrain")
    return width, len(rows)


def validate_frame(frame, rows, last_clock):
    width, height = len(rows[0]), len(rows)
    mapping(frame, "frame")
    word(frame.get("event"), "event")
    clock = bounded(frame.get("clock"), "clock", last_clock)
    bounded(frame.get("round"), "round", 1)
    bounded(frame.get("actor"), "actor", 0, 7)
    signal = coordinate(frame.get("signal"), "signal", width, height)
    pawns = array(frame.get("pawns"), "pawns", 8)
    occupied = set()
    for index, pawn in enumerate(pawns):
        key = f"pawns[{index}]"
        mapping(pawn, key)
        word(pawn.get("name"), key + ".name")
        role = member_of(pawn.get("role"), key + ".role", ROLES)
        member_of(pawn.get("tool"), key + ".tool", TOOLS)
        member_of(pawn.get("coat"), key + ".coat", COATS)
        side = bounded(pawn.get("side"), key + ".side", 0, 1)
        if side != index % 2:
            raise InvalidRecord(key, "sides do not alternate")
        hp = bounded(pawn.get("hp"), key + ".hp", 0, ROLES[role].health)
        point = coordinate((pawn.get("x"), pawn.get("y")), key, width, height)
        if "practice" in pawn:
            ranks = mapping(pawn["practice"], key + ".practice")
            try:
                Practice(**ranks)
            except (TypeError, ValueError) as exc:
                raise InvalidRecord(key + ".practice", str(exc)) from exc
        if type(pawn.get("braced")) is not bool:
            raise InvalidRecord(key, "invalid brace state")
        if rows[point[1]][point[0]] == "#":
            raise InvalidRecord(key, "occupies a pillar")
        if hp and point in occupied:
            raise InvalidRecord(key, "two active pawns occupy one cell")
        if hp:
            occupied.add(point)
    carrier = frame.get("carrier")
    if carrier is not None:
        carrier = bounded(carrier, "carrier", 0, 7)
        pawn = pawns[carrier]
        if not pawn["hp"] or (pawn["x"], pawn["y"]) != signal:
            raise InvalidRecord("carrier", "signal location disagrees with carrier")
    return clock


def validate_replay(record):
    from .match import Format

    mapping(record, "replay")
    bounded(record.get("result"), "result", -1, 1)
    if type(record.get("seed")) is not int:
        raise InvalidRecord("seed", "expected an integer")
    width, height = validate_rows(record.get("rows"))
    try:
        rules = Format(**mapping(record.get("rules"), "rules"))
    except (TypeError, ValueError) as exc:
        raise InvalidRecord("rules", str(exc)) from exc
    if (width, height) != (rules.width, rules.height):
        raise InvalidRecord("rows", "field size disagrees with rules")
    frames = array(record.get("frames"), "frames")
    if not frames:
        raise InvalidRecord("frames", "missing deployment")
    previous = 0
    for index, frame in enumerate(frames):
        try:
            previous = validate_frame(frame, record["rows"], previous)
        except InvalidRecord as exc:
            raise InvalidRecord(f"frames[{index}].{exc.location}", exc.problem) from exc
