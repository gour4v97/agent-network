"""One SQLite connection, shared by the log, the reviews and the tasks."""
import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager


class Database:
    def __init__(self, path: str = ":memory:"):
        self._lock = threading.RLock()  # the web page and a task share this
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Save everything inside, or nothing if there is an error.

        A transaction inside another one joins it.
        """
        with self._lock:
            if self._connection.in_transaction:
                yield self._connection
            else:
                with self._connection:
                    self._connection.execute("BEGIN")
                    yield self._connection
