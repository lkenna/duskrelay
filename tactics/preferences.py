"""Rule preferences persist separately from rosters and active fixture state."""

from dataclasses import asdict, replace
import json

from .match import Format


class Preferences:
    def __init__(self, desk):
        self.db = desk.db
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS preferences("
            "name TEXT PRIMARY KEY, value TEXT NOT NULL)"
        )

    def rules(self):
        row = self.db.execute(
            "SELECT value FROM preferences WHERE name='rules'"
        ).fetchone()
        if row is None:
            return Format()
        try:
            value = json.loads(row[0])
            if not isinstance(value, dict):
                raise ValueError("Rule settings must be an object")
            return Format(**value)
        except (ValueError, TypeError) as exc:
            raise ValueError(f"Invalid saved field settings: {exc}") from exc

    def store(self, rules):
        if not isinstance(rules, Format):
            raise TypeError("Expected a match format")
        self.db.execute(
            "INSERT INTO preferences(name,value) VALUES('rules',?) "
            "ON CONFLICT(name) DO UPDATE SET value=excluded.value",
            (json.dumps(asdict(rules)),),
        )

    def reset(self):
        self.db.execute("DELETE FROM preferences WHERE name='rules'")

    def overrides(self, choices):
        fields = Format.__dataclass_fields__
        unknown = set(choices) - set(fields)
        if unknown:
            raise ValueError("Unknown field settings: " + ", ".join(sorted(unknown)))
        selected = {key: value for key, value in choices.items() if value is not None}
        return replace(self.rules(), **selected)
