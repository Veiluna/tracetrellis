"""用 Flask、SQLite 和官方 OpenTelemetry 插桩录制三组本机 OTLP JSONL。"""

import json
import sqlite3
import sys
from base64 import b64decode
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from wsgiref.simple_server import WSGIRequestHandler, make_server

from flask import Flask
from google.protobuf.json_format import MessageToDict
from opentelemetry.exporter.otlp.proto.common.trace_encoder import encode_spans
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.sqlite3 import SQLite3Instrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

DETAIL = "/orders/<int:order_id>"
ROWS = [[i, i * 3] for i in range(1, 21)]
DB_KEYS = {"db.system", "db.system.name"}
KEEP = DB_KEYS | {"http.method", "http.request.method", "http.route"}


class QuietHandler(WSGIRequestHandler):
    def log_message(self, *args):
        pass


def otlp(spans):
    # SDK 编码后，按 OTLP JSON 规范使用整数枚举和十六进制 ID。去掉 SQL、地址等属性。
    doc = MessageToDict(encode_spans(spans), use_integers_for_enums=True)
    for resource in doc["resourceSpans"]:
        for scope in resource["scopeSpans"]:
            for span in scope["spans"]:
                for key in ("traceId", "spanId", "parentSpanId"):
                    if key in span:
                        span[key] = b64decode(span[key]).hex()
                span["attributes"] = [a for a in span["attributes"] if a["key"] in KEEP]
    return json.dumps(doc, separators=(",", ":"))


def request(server, url, expected):
    # 串行收发短请求，确保从 SQLite 到导出器都只看到这一条请求。
    with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=5)) as client:
        client.request("GET", url)
        server.handle_request()
        with client.getresponse() as response:
            if response.status != 200 or json.load(response) != expected:
                raise RuntimeError("HTTP 响应与预置的订单明细不符")


def record(db, provider, memory, out):
    db.execute("CREATE TABLE orders(id INTEGER PRIMARY KEY)")
    db.execute("CREATE TABLE items(order_id INTEGER PRIMARY KEY, qty INTEGER)")
    db.executemany("INSERT INTO orders VALUES (?)", [(i,) for i, _ in ROWS])
    db.executemany("INSERT INTO items VALUES (?, ?)", ROWS)
    db.commit()
    reads = 0

    def on_statement(sql):
        nonlocal reads
        if sql.startswith("SELECT"):
            reads += 1

    db.set_trace_callback(on_statement)
    conn = SQLite3Instrumentor().instrument_connection(db, tracer_provider=provider)
    cur = conn.cursor()
    app = Flask(__name__)
    FlaskInstrumentor().instrument_app(app, tracer_provider=provider)

    @app.get("/orders")
    def orders():
        ids = [row[0] for row in cur.execute("SELECT id FROM orders ORDER BY id")]
        if phase == "candidate":
            sql = "SELECT qty FROM items WHERE order_id=?"
            items = {i: cur.execute(sql, (i,)).fetchone()[0] for i in ids}
        else:
            placeholders = ",".join("?" for _ in ids)
            sql = f"SELECT order_id, qty FROM items WHERE order_id IN ({placeholders})"
            items = dict(cur.execute(sql, ids))
        return [[i, items[i]] for i in ids]

    @app.get(DETAIL)
    def detail(order_id):
        return cur.execute(
            "SELECT order_id, qty FROM items WHERE order_id=?", (order_id,)
        ).fetchall()

    counts, batches = {}, {}
    with make_server("127.0.0.1", 0, app, handler_class=QuietHandler) as server:
        for phase in ("baseline", "candidate", "fixed"):
            counts[phase] = {"/orders": [], DETAIL: []}
            batches[phase] = []
            for row in ROWS:
                for route, url, expected in (
                    ("/orders", "/orders", ROWS),
                    (DETAIL, f"/orders/{row[0]}", [row]),
                ):
                    reads = 0
                    memory.clear()
                    request(server, url, expected)
                    spans = memory.get_finished_spans()
                    measured = sum(bool(DB_KEYS.intersection(s.attributes)) for s in spans)
                    if measured != reads or len(spans) != measured + 1:
                        raise RuntimeError(f"{phase} {route} SQLite 与 SDK 计数不符")
                    counts[phase][route].append(reads)
                    batches[phase].append(otlp(spans))

    for phase, lines in batches.items():
        with (out / f"{phase}.jsonl").open("x", encoding="utf-8") as stream:
            print(*lines, sep="\n", file=stream)
    return counts


def capture(out):
    out.mkdir()
    provider = TracerProvider(resource=Resource({"service.name": "shop-api"}))
    memory = InMemorySpanExporter()
    provider.add_span_processor(SimpleSpanProcessor(memory))
    try:
        with closing(sqlite3.connect(":memory:")) as db:
            return record(db, provider, memory, out)
    finally:
        provider.shutdown()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("用法：python capture.py 新输出目录")
    try:
        print(json.dumps(capture(Path(sys.argv[1]))))
    except FileExistsError:
        raise SystemExit("输出路径已存在，请指定新目录。") from None
