"""What agents did and why, in an SQLite log that shows if it was edited.

Each entry's hash also covers the entry before it, so changing or removing an
old entry breaks the chain. It can't show that the newest entries were cut
off, or that somebody rewrote the whole file.
"""
import hashlib
import json
import sqlite3
import threading
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    id: int
    time: float
    actor: str
    action: str
    why: str

    def __str__(self) -> str:
        return f"{self.actor} {self.action}" + (f": {self.why}" if self.why else "")


class ActivityLog:
    def __init__(self, path: str = ":memory:"):
        self._lock = threading.Lock()  # the web page and a task share the log
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS log (id INTEGER PRIMARY KEY, time REAL,"
            " actor TEXT, action TEXT, why TEXT, hash TEXT)")

    def record(self, actor: str, action: str, why: str = "") -> None:
        with self._lock, self._db:
            last = self._db.execute(
                "SELECT hash FROM log ORDER BY id DESC LIMIT 1").fetchone()
            row = (time.time(), actor, action, why)
            self._db.execute(
                "INSERT INTO log (time, actor, action, why, hash)"
                " VALUES (?, ?, ?, ?, ?)",
                (*row, _hash(last[0] if last else "", row)))

    def entries(self, newest: int = -1) -> list[Entry]:
        """Oldest first. Give a number to get only the newest ones."""
        with self._lock:
            rows = self._db.execute(
                "SELECT id, time, actor, action, why FROM log"
                " ORDER BY id DESC LIMIT ?", (newest,)).fetchall()
        return [Entry(*row) for row in reversed(rows)]

    def is_intact(self) -> bool:
        with self._lock:
            rows = self._db.execute(
                "SELECT time, actor, action, why, hash FROM log ORDER BY id"
            ).fetchall()
        previous = ""
        for *row, stored in rows:
            if stored != _hash(previous, row):
                return False
            previous = stored
        return True


def _hash(previous: str, row) -> str:
    return hashlib.sha256(json.dumps([previous, *row]).encode()).hexdigest()
