"""Optional transport for a future host. The game does not import this package."""

from dataclasses import dataclass
import json
import struct

VERSION = 1
MAX_BODY = 4096


class ProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class Intent:
    revision: int
    kind: str
    target: int | None = None
    point: tuple | None = None


def integer(value, low, high):
    return type(value) is int and low <= value <= high


def parse(body):
    try:
        message = json.loads(body.decode("utf-8"))
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ProtocolError("Invalid JSON") from exc
    if not isinstance(message, dict):
        raise ProtocolError("Expected an object")
    if not integer(message.get("version"), VERSION, VERSION):
        raise ProtocolError("Unsupported protocol")
    revision = message.get("revision")
    if not integer(revision, 0, 2**31 - 1):
        raise ProtocolError("Invalid match revision")
    kind = message.get("kind")
    fields = {"version", "revision", "kind"}
    target = None
    point = None
    if kind in ("cast", "mend"):
        fields.add("target")
        target = message.get("target")
        if not integer(target, 0, 7):
            raise ProtocolError("Invalid actor index")
    elif kind == "move":
        fields.add("point")
        point = message.get("point")
        if (
            not isinstance(point, list)
            or len(point) != 2
            or not all(integer(v, 0, 255) for v in point)
        ):
            raise ProtocolError("Invalid coordinates")
        point = tuple(point)
    elif kind != "brace":
        raise ProtocolError("Unknown order")
    if set(message) != fields:
        raise ProtocolError("Unexpected message fields")
    return Intent(revision, kind, target, point)


def encode(intent):
    message = dict(version=VERSION, revision=intent.revision, kind=intent.kind)
    if intent.target is not None:
        message["target"] = intent.target
    if intent.point is not None:
        message["point"] = intent.point
    body = json.dumps(message, separators=(",", ":")).encode("utf-8")
    parse(body)
    return struct.pack("!I", len(body)) + body


def receive_exact(stream, length):
    pieces = bytearray()
    while len(pieces) < length:
        data = stream.recv(length - len(pieces))
        if not data:
            raise EOFError("Peer disconnected")
        pieces.extend(data)
    return bytes(pieces)


def receive(stream):
    (size,) = struct.unpack("!I", receive_exact(stream, 4))
    if not 0 < size <= MAX_BODY:
        raise ProtocolError("Invalid message length")
    return parse(receive_exact(stream, size))
