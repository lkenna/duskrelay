"""Keep each finished fixture, its replay and both payouts in one transaction."""

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from secrets import randbits

from .company import establish
from .validation import validate_league, validate_replay


class Desk:
    def __init__(self, root):
        root = Path(root)
        root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(root / "league.sqlite", isolation_level=None)
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS league(id INTEGER PRIMARY KEY, body TEXT)"
        )
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS replay(id INTEGER PRIMARY KEY, body TEXT)"
        )
        self.db.execute(
            "INSERT OR IGNORE INTO league VALUES(1,?)",
            (json.dumps(establish(randbits(32))),),
        )

    def read(self):
        return json.loads(
            self.db.execute("SELECT body FROM league WHERE id=1").fetchone()[0]
        )

    @contextmanager
    def edit(self):
        self.db.execute("BEGIN IMMEDIATE")
        try:
            league = self.read()
            yield league
            validate_league(league)
            self.db.execute(
                "UPDATE league SET body=? WHERE id=1", (json.dumps(league),)
            )
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def record(self, week, match):
        validate_replay(match.brief())
        self.db.execute(
            "INSERT INTO replay VALUES(?,?)", (week, json.dumps(match.brief()))
        )

    def replay(self, week):
        row = self.db.execute("SELECT body FROM replay WHERE id=?", (week,)).fetchone()
        if not row:
            raise ValueError("No recorded fixture with that number.")
        return json.loads(row[0])

    def close(self):
        self.db.close()
