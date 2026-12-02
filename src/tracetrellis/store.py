"""SQLite persistence with an explicit transaction per import."""
import json
import sqlite3
from contextlib import contextmanager

from .errors import TraceError
from .model import canonical


class Store:
    def __init__(self, path):
        self.connection = sqlite3.connect(str(path))
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.execute("CREATE TABLE IF NOT EXISTS spans (run_id TEXT NOT NULL, trace_id TEXT NOT NULL, span_id TEXT NOT NULL, raw TEXT NOT NULL, PRIMARY KEY (run_id, trace_id, span_id))")
        self.connection.commit()

    def close(self):
        self.connection.close()

    @contextmanager
    def transaction(self):
        try:
            self.connection.execute("BEGIN IMMEDIATE")
            yield
            self.connection.commit()
        except Exception:
            self.connection.rollback()
            raise

    def add(self, spans):
        inserted = unchanged = 0
        with self.transaction():
            for span in spans:
                key = (span["run_id"], span["trace_id"], span["span_id"])
                raw = canonical(span)
                row = self.connection.execute("SELECT raw FROM spans WHERE run_id=? AND trace_id=? AND span_id=?", key).fetchone()
                if row:
                    if row[0] != raw:
                        raise TraceError("Conflicting span ID: " + "/".join(key))
                    unchanged += 1
                else:
                    self.connection.execute("INSERT INTO spans VALUES (?, ?, ?, ?)", (*key, raw))
                    inserted += 1
        return {"inserted": inserted, "unchanged": unchanged}

    def spans(self):
        return [json.loads(row[0]) for row in self.connection.execute("SELECT raw FROM spans ORDER BY run_id, trace_id, span_id")]
