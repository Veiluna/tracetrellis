"""Named selection criteria persist in the same SQLite notebook."""
import json

from .errors import TraceError
from .model import canonical
from .query import criteria, select


def ensure_table(store):
    store.connection.execute("CREATE TABLE IF NOT EXISTS named_queries (name TEXT PRIMARY KEY, criteria TEXT NOT NULL)")


def validate_name(name):
    if not isinstance(name, str) or not name.strip() or len(name) > 160:
        raise TraceError("Query name must contain 1–160 characters")
    return name


def save_query(store, name, filters):
    validate_name(name)
    value = criteria(**filters)
    ensure_table(store)
    with store.transaction():
        store.connection.execute("INSERT INTO named_queries VALUES (?, ?) ON CONFLICT(name) DO UPDATE SET criteria=excluded.criteria", (name, canonical(value)))
    return {"name": name, "criteria": value}


def list_queries(store):
    ensure_table(store)
    return {name: json.loads(raw) for name, raw in store.connection.execute("SELECT name, criteria FROM named_queries ORDER BY name")}


def run_query(store, name):
    queries = list_queries(store)
    if name not in queries:
        raise TraceError("Named query not found: " + name)
    return select(store.spans(), **queries[name])
