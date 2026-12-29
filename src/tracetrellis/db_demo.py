"""Synthetic requests with SQLite reads measured in memory, exported as OTLP JSON."""

import sqlite3
from collections import defaultdict
from contextlib import closing
from itertools import count

_ORDERS = 20
_REQUESTS = 20
_ROUTES = ("/orders", "/orders/{id}", "/customers")


def _seed(db):
    db.executescript("""
        CREATE TABLE customers (id INTEGER PRIMARY KEY);
        CREATE TABLE orders (id INTEGER PRIMARY KEY, customer_id INTEGER);
        CREATE TABLE items (order_id INTEGER, line INTEGER, sku TEXT, PRIMARY KEY(order_id, line));
    """)
    for order_id in range(1, _ORDERS + 1):
        db.execute("INSERT INTO customers VALUES (?)", (order_id,))
        db.execute("INSERT INTO orders VALUES (?, ?)", (order_id, order_id))
        for line in range(1, 3):
            db.execute(
                "INSERT INTO items VALUES (?, ?, ?)", (order_id, line, f"sku-{order_id}-{line}")
            )
    db.commit()


def _request(db, route, order_id, lazy):
    if route == "/customers":
        return db.execute("SELECT id FROM customers ORDER BY id").fetchall()
    if route == "/orders/{id}":
        orders = db.execute(
            "SELECT id, customer_id FROM orders WHERE id = ?", (order_id,)
        ).fetchall()
    else:
        orders = db.execute("SELECT id, customer_id FROM orders ORDER BY id").fetchall()

    items = defaultdict(list)
    if lazy and route == "/orders":
        for key, _ in orders:
            rows = db.execute("SELECT sku FROM items WHERE order_id = ? ORDER BY line", (key,))
            items[key].extend(sku for (sku,) in rows)
    elif orders:
        keys = [key for key, _ in orders]
        placeholders = ",".join("?" for _ in keys)
        rows = db.execute(
            f"SELECT order_id, sku FROM items WHERE order_id IN ({placeholders}) ORDER BY order_id, line",
            keys,
        )
        for key, sku in rows:
            items[key].append(sku)
    return [(key, customer, items[key]) for key, customer in orders]


def _measure(db, route, order_id, lazy):
    reads = 0

    def observe(statement):
        nonlocal reads
        if statement.lstrip().upper().startswith("SELECT"):
            reads += 1

    db.set_trace_callback(observe)
    try:
        result = _request(db, route, order_id, lazy)
    finally:
        db.set_trace_callback(None)
    return result, reads


def _attribute(key, value):
    return {"key": key, "value": {"stringValue": value}}


def _trace(number, route, reads):
    # The callback counts reads but does not measure duration. Leave timestamps absent.
    def span(index, name, kind, attributes, parent=None):
        record = {
            "traceId": f"{number:032x}",
            "spanId": f"{number:08x}{index:08x}",
            "flags": 1,
            "kind": kind,
            "name": name,
            "attributes": attributes,
        }
        if parent:
            record["parentSpanId"] = parent["spanId"]
        return record

    http = [_attribute("http.route", route), _attribute("http.request.method", "GET")]
    root = span(1, "GET " + route, 2, http)
    handler = span(2, "handler", 1, [], root)
    yield root
    yield handler
    for index in range(reads):
        yield span(index + 3, "sqlite", 1, [_attribute("db.system.name", "sqlite")], handler)


def _document(spans):
    resource = {"attributes": [_attribute("service.name", "shop-api")]}
    scope = {"scope": {"name": "tracetrellis.synthetic"}, "spans": spans}
    return {"resourceSpans": [{"resource": resource, "scopeSpans": [scope]}]}


def run_demo(mode):
    """Execute paired requests and return two documents only if all responses agree."""
    if mode not in ("regression", "fixed"):
        raise ValueError("未知的演示模式")
    before, after = [], []
    trace_ids = count(1)
    with closing(sqlite3.connect(":memory:")) as db:
        _seed(db)
        for route in _ROUTES:
            for order_id in range(1, _REQUESTS + 1):
                expected, baseline = _measure(db, route, order_id, False)
                actual, candidate = _measure(db, route, order_id, mode == "regression")
                if actual != expected:
                    raise RuntimeError("演示请求的返回结果不一致")
                before.extend(_trace(next(trace_ids), route, baseline))
                after.extend(_trace(next(trace_ids), route, candidate))
    return (
        _document(before),
        _document(after),
        {
            "mode": mode,
            "orders": _ORDERS,
            "requests_per_route": _REQUESTS,
            "equal_results": True,
        },
    )
