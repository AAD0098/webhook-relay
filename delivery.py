"""Persistent dead letters for a single delivery worker.

Supply a sender that accepts (event_id, target_url, payload_bytes, metadata)
and raises DeliveryError on failure. Use a sanitized error message and a
finite request timeout. The sender owns transport, target policy and backoff.
"""

import json
import sqlite3
from contextlib import closing


class DeliveryError(Exception):
    """A transport failure safe to report to the operator."""


class DeliveryQueue:
    def __init__(self, database, send, *, max_attempts=3):
        if type(max_attempts) is not int or max_attempts < 1:
            raise ValueError("max_attempts must be a positive integer")
        self.database = database
        self.send = send
        self.max_attempts = max_attempts
        with closing(sqlite3.connect(database)) as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS dead_letters (
                    event_id TEXT PRIMARY KEY NOT NULL,
                    target_url TEXT NOT NULL,
                    payload BLOB NOT NULL,
                    metadata TEXT NOT NULL,
                    last_error TEXT NOT NULL,
                    attempts INTEGER NOT NULL
                )
            """)

    def deliver(self, event_id, target_url, payload, metadata=None):
        """Return True on success or False after persisting an exhausted event."""
        encoded = json.dumps({} if metadata is None else metadata, allow_nan=False)
        with closing(sqlite3.connect(self.database)) as db:
            if db.execute("SELECT 1 FROM dead_letters WHERE event_id = ?", (event_id,)).fetchone():
                raise ValueError("Event already queued. Use replay(event_id).")
        return self._attempt(event_id, target_url, payload, encoded, previous=0)

    def _attempt(self, event_id, url, payload, encoded, previous):
        for _ in range(self.max_attempts):
            try:
                self.send(event_id, url, payload, json.loads(encoded))
            except DeliveryError as exc:
                last_error = str(exc)
            else:
                if previous:
                    with closing(sqlite3.connect(self.database)) as db, db:
                        db.execute("DELETE FROM dead_letters WHERE event_id = ?", (event_id,))
                return True

        with closing(sqlite3.connect(self.database)) as db, db:
            db.execute("""
                INSERT INTO dead_letters
                    (event_id, target_url, payload, metadata, last_error, attempts)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(event_id) DO UPDATE SET
                    attempts = dead_letters.attempts + excluded.attempts,
                    last_error = excluded.last_error
            """, (event_id, url, payload, encoded, last_error, self.max_attempts))
        return False

    def list_dead_letters(self):
        with closing(sqlite3.connect(self.database)) as db:
            db.row_factory = sqlite3.Row
            rows = db.execute("SELECT * FROM dead_letters ORDER BY event_id")
            return [dict(row, metadata=json.loads(row["metadata"])) for row in rows]

    def replay(self, event_id):
        """Remove the original only after successful delivery."""
        with closing(sqlite3.connect(self.database)) as db:
            row = db.execute("""
                SELECT target_url, payload, metadata, attempts
                FROM dead_letters WHERE event_id = ?
            """, (event_id,)).fetchone()
        if row is None:
            raise KeyError(event_id)
        return self._attempt(event_id, *row)
