"""Member sheets and transparent matchup calculations using the live rules."""

from dataclasses import dataclass

from .forecast import evaluate
from .match import Pawn
from .rules import ADVANTAGE, COATS, ROLES, TILES, TOOLS
from .signals import Conditions
from .training import Practice


@dataclass(frozen=True)
class Profile:
    member: str
    role: str
    tool: str
    coat: str
    health: int
    guard: int
    stride: int
    carrying_stride: int
    force: int
    reach: int
    accuracy: int
    resonance: str
    practice: Practice

    @classmethod
    def of(cls, member):
        practice = Practice.from_member(member)
        role = ROLES[member["role"]]
        tool = TOOLS[member["tool"]]
        coat = COATS[member["coat"]]
        stride = max(1, role.stride - tool.burden - coat.burden)
        carrying = stride if role.name == "Runner" else max(1, stride - 2)
        return cls(
            member["name"],
            role.name,
            tool.name,
            coat.name,
            role.health,
            role.guard + coat.guard + practice.ward,
            stride,
            carrying,
            role.force + tool.force + practice.drive,
            tool.reach,
            role.skill + tool.aim + practice.aim_bonus,
            tool.kind,
            practice,
        )

    def report(self):
        return [
            f"{self.member} • {self.role}",
            f"{self.tool} / {self.coat}",
            f"HP {self.health} • guard {self.guard} • stride {self.stride} "
            f"({self.carrying_stride} carrying)",
            f"Force {self.force} • reach {self.reach} • base aim {self.accuracy}",
            f"{self.resonance} gains advantage against {ADVANTAGE[self.resonance]}",
            ROLES[self.role].specialty,
            self.practice.describe(),
        ]

    def pawn(self, side, x, y):
        return Pawn(
            self.member,
            self.role,
            self.tool,
            self.coat,
            side,
            x,
            y,
            self.health,
            practice=self.practice,
        )


def changes(before, after):
    lines = []
    for name in (
        "health",
        "guard",
        "stride",
        "carrying_stride",
        "force",
        "reach",
        "accuracy",
    ):
        previous = getattr(before, name)
        current = getattr(after, name)
        if previous != current:
            lines.append(
                f"{name.replace('_',' ')}: {previous} → {current} ({current-previous:+})"
            )
    if before.resonance != after.resonance:
        lines.append(f"Resonance: {before.resonance} → {after.resonance}")
    if not lines:
        lines.append("Combat profile unchanged.")
    return lines


def inspect_pair(attacking, defending, tile, braced, distance):
    if tile not in TILES or not TILES[tile].cost:
        raise ValueError("Select passable terrain.")
    if distance < 1:
        raise ValueError("Select a positive distance.")
    a = attacking.pawn(0, 0, 0)
    d = defending.pawn(1, distance, 0)
    d.braced = braced
    rows = ["." * distance + tile]
    if distance > attacking.reach:
        return [f"Out of range: reach {attacking.reach}, distance {distance}."]
    cast = evaluate(a, d, rows, Conditions("still", "firm", "bright"))
    return cast.report() + [f"Expected damage per attempt {cast.expected:.2f}"]


def scout(league):
    from .terminal import choose, number

    clubs = league["clubs"]
    side = choose("Scout company", [c["title"] for c in clubs] + ["Back"])
    if side == len(clubs):
        return
    club = clubs[side]
    members = club["members"]
    index = choose("Member", [m["name"] + " • " + m["role"] for m in members])
    member = members[index]
    profile = Profile.of(member)
    print("\n".join(profile.report()))
    while True:
        action = choose(
            "Member sheet",
            ["Inspect an opposing matchup", "Preview an equipment change", "Back"],
        )
        if action == 2:
            return
        if action == 0:
            opposing = clubs[1 - side]["members"]
            selected = choose(
                "Opponent", [m["name"] + " • " + m["role"] for m in opposing]
            )
            defender = Profile.of(opposing[selected])
            tiles = [t for t in TILES.values() if t.cost]
            tile = tiles[choose("Opponent terrain", [t.name for t in tiles])]
            braced = choose("Opponent stance", ["Unbraced", "Braced"]) == 1
            gap = number("Distance in cells", 1, 8)
            print("\n".join(inspect_pair(profile, defender, tile.glyph, braced, gap)))
        else:
            slot = ("tool", "coat")[choose("Equipment slot", ["Tool", "Coat"])]
            catalog = TOOLS if slot == "tool" else COATS
            keys = list(catalog)
            chosen = keys[
                choose("Preview", [f"{k} • {catalog[k].price} credits" for k in keys])
            ]
            candidate = dict(member)
            candidate[slot] = chosen
            print("\n".join(changes(profile, Profile.of(candidate))))
