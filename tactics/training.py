"""Three freely reassignable practice points per member."""

from dataclasses import dataclass

BUDGET = 3


@dataclass(frozen=True)
class Practice:
    focus: int = 0
    drive: int = 0
    ward: int = 0

    def __post_init__(self):
        ranks = self.focus, self.drive, self.ward
        if any(type(rank) is not int or rank < 0 for rank in ranks):
            raise ValueError("Practice ranks must be nonnegative integers.")
        if sum(ranks) > BUDGET:
            raise ValueError("Practice allocation exceeds three points.")

    @property
    def unused(self):
        return BUDGET - self.focus - self.drive - self.ward

    @property
    def aim_bonus(self):
        return self.focus * 3

    @classmethod
    def from_member(cls, member):
        ranks = member.get("practice", [0, 0, 0])
        if not isinstance(ranks, (list, tuple)) or len(ranks) != 3:
            raise ValueError("Expected three practice ranks.")
        return cls(*ranks)

    def ranks(self):
        return [self.focus, self.drive, self.ward]

    def describe(self):
        return (
            f"Focus {self.focus} (+{self.aim_bonus} aim) • drive {self.drive} "
            f"(+{self.drive} impact) • ward {self.ward} (+{self.ward} guard)"
        )


def training_menu(desk, side):
    from .terminal import choose, number

    original = desk.read()["clubs"][side]
    people = original["members"]
    who = choose(
        "Allocate practice", [p["name"] + " • " + p["role"] for p in people] + ["Back"]
    )
    if who == len(people):
        return
    member = people[who]
    previous = Practice.from_member(member)
    print("Current:", previous.describe())
    print("Assign up to three points. Unused points can be assigned later.")
    focus = number("Focus", 0, BUDGET)
    remaining = BUDGET - focus
    drive = number("Drive", 0, remaining) if remaining else 0
    remaining -= drive
    ward = number("Ward", 0, remaining) if remaining else 0
    proposal = Practice(focus, drive, ward)
    print(proposal.describe())
    if choose("Save practice", ["Apply to future matches", "Back"]) == 1:
        return
    with desk.edit() as current:
        target = current["clubs"][side]["members"][who]
        if target != member:
            raise ValueError("Member changed while allocating practice.")
        target["practice"] = proposal.ranks()
