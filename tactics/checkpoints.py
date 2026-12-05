"""Portable checkpoints made of initial conditions and accepted player orders.

Reconstructing a match runs the same legality checks as interactive play. The
file contains no executable expressions and no Python-specific RNG state.
"""

from copy import deepcopy
from dataclasses import asdict, dataclass
from hashlib import sha256
import json

from .match import Format, Match, Order
from .validation import InvalidRecord, array, bounded, mapping, validate_league


def digest(value):
    data = json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(data).hexdigest()


def serialize_order(order):
    if order.kind == "move":
        return ["move", *order.point]
    if order.kind in ("cast", "mend"):
        return [order.kind, order.target]
    if order.kind == "brace":
        return ["brace"]
    raise ValueError("Unsupported order")


def deserialize_order(data):
    if not isinstance(data, list) or not data:
        raise InvalidRecord("order", "expected nonempty list")
    name = data[0]
    if name == "move" and len(data) == 3:
        x = bounded(data[1], "order.x", 0, 14)
        y = bounded(data[2], "order.y", 0, 10)
        return Order("move", point=(x, y))
    if name in ("cast", "mend") and len(data) == 2:
        return Order(name, target=bounded(data[1], "order.target", 0, 7))
    if data == ["brace"]:
        return Order("brace")
    raise InvalidRecord("order", "unknown order encoding")


def state_key(match):
    return digest(
        dict(
            clock=match.clock,
            moved=match.moved,
            pawns=[asdict(p) for p in match.pawns],
            signal=match.signal,
            carrier=match.carrier,
            delivered=match.delivered,
            rows=match.rows,
            seed=match.seed,
            rules=asdict(match.rules),
            random_state=match.rng.getstate(),
        )
    )


def pack(league, match):
    if not match.record:
        raise ValueError("Checkpoint requires a recorded match")
    return dict(
        version=1,
        league=deepcopy(league),
        seed=match.seed,
        rules=asdict(match.rules),
        orders=[serialize_order(order) for order in match.orders_taken],
        key=state_key(match),
    )


def unpack(body):
    mapping(body, "checkpoint")
    bounded(body.get("version"), "version", 1, 1)
    league = body.get("league")
    validate_league(league)
    rules = Format(**mapping(body.get("rules"), "rules"))
    seed = body.get("seed")
    if type(seed) is not int:
        raise InvalidRecord("seed", "expected integer")
    orders = array(body.get("orders"), "orders")
    if len(orders) > rules.rounds * 16:
        raise InvalidRecord("orders", "too many orders for match length")
    match = Match(league, seed, rules)
    for index, entry in enumerate(orders):
        try:
            match.apply(deserialize_order(entry))
        except ValueError as exc:
            raise InvalidRecord(f"orders[{index}]", str(exc)) from exc
    if body.get("key") != state_key(match):
        raise InvalidRecord("key", "reconstructed match state differs")
    return deepcopy(league), match


@dataclass(frozen=True)
class Pending:
    week: int
    revision: str
    checkpoint: dict


class Bookmarks:
    def __init__(self, desk):
        self.desk = desk
        self.db = desk.db
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS bookmark ("
            "id INTEGER PRIMARY KEY CHECK(id=1), week INTEGER, revision TEXT, body TEXT)"
        )

    def read(self):
        row = self.db.execute(
            "SELECT week,revision,body FROM bookmark WHERE id=1"
        ).fetchone()
        if row is None:
            return None
        return Pending(row[0], row[1], json.loads(row[2]))

    def keep(self, league, match, previous):
        if match.result() is not None:
            raise ValueError("A completed match must be settled.")
        payload = pack(league, match)
        revision = digest(payload)
        with self.desk.edit() as current:
            if current != league:
                raise ValueError(
                    "League changed during play. Checkpoint was not saved."
                )
            self.compare(previous)
            self.db.execute(
                "INSERT OR REPLACE INTO bookmark VALUES (1,?,?,?)",
                (league["week"], revision, json.dumps(payload)),
            )
        return revision

    def compare(self, revision):
        row = self.db.execute("SELECT revision FROM bookmark WHERE id=1").fetchone()
        actual = row[0] if row else None
        if actual != revision:
            raise ValueError("The saved fixture changed in another session.")

    def clear(self, revision):
        self.compare(revision)
        self.db.execute("DELETE FROM bookmark WHERE id=1")

    def resume(self):
        pending = self.read()
        if pending is None:
            raise ValueError("No suspended fixture")
        league, match = unpack(pending.checkpoint)
        if self.desk.read() != league:
            raise ValueError(
                "The saved roster has changed. Discard the suspended fixture."
            )
        return league, match, pending.revision
