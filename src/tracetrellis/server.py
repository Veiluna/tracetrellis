"""A loopback-only workbench, with finite requests and bundled assets."""
import json
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from urllib.parse import parse_qs, urlsplit

from .errors import TraceError
from .graph import visible_diagnostics
from .health import inspect_span
from .model import duration_ns
from .query import select
from .store import Store
from .timeline import timeline

MAX_BODY = 8 * 1024 * 1024


def wire(value):
    # JavaScript receives nanosecond strings, preserving all 64 bits.
    if isinstance(value, dict):
        return {k: str(v) if k in {"start_ns", "end_ns", "at_ns", "duration_ns", "total_duration_ns", "duration_delta_ns", "p50_ns", "p95_ns", "covered_child_ns", "self_ns", "self_upper_bound_ns"} and isinstance(v, int) else wire(v) for k, v in value.items()}
    if isinstance(value, list):
        return [wire(v) for v in value]
    return str(value) if isinstance(value, int) and abs(value) > 9007199254740991 else value


def create_server(database, port=8765):
    database = str(database)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            pass

        def send(self, status, data, kind="application/json; charset=utf-8"):
            if not isinstance(data, bytes):
                data = json.dumps(wire(data), ensure_ascii=False, allow_nan=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            self.end_headers()
            self.wfile.write(data)

        def boundary(self):
            expected = "127.0.0.1:" + str(self.server.server_port)
            if self.headers.get("Host") != expected:
                self.send(403, {"error": "Unexpected Host"})
                return False
            origin = self.headers.get("Origin")
            if origin is not None and origin != "http://" + expected:
                self.send(403, {"error": "Unexpected Origin"})
                return False
            return True

        def do_POST(self):
            if not self.boundary():
                return
            expected_origin = "http://127.0.0.1:" + str(self.server.server_port)
            if self.headers.get("Origin") != expected_origin or not secrets.compare_digest(self.headers.get("X-TraceTrellis-Token", ""), self.server.token):
                self.send(403, {"error": "Same-origin token required"})
                return
            try:
                length = int(self.headers.get("Content-Length", "-1"))
                if self.headers.get("Transfer-Encoding") or not 0 <= length <= MAX_BODY:
                    self.send(413, {"error": "Request body limit is 8 MiB"})
                    return
                if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                    self.send(415, {"error": "Expected application/json"})
                    return
                self.connection.settimeout(5)
                body = json.loads(self.rfile.read(length))
                if not isinstance(body, dict):
                    raise TraceError("Expected object body")
                import hashlib

                from .importer import parse_document
                from .model import canonical
                document = json.loads(body["document_text"]) if "document_text" in body else body.get("document")
                spans = parse_document(document, body.get("run_id", "default"))
                digest = hashlib.sha256(canonical(spans).encode("utf-8")).hexdigest()
                if self.path == "/api/preview":
                    self.send(200, {"spans": len(spans), "runs": sorted({s["run_id"] for s in spans}), "digest": digest})
                elif self.path == "/api/import":
                    if body.get("digest") != digest:
                        raise TraceError("Preview changed; preview this file again")
                    store = Store(database)
                    try:
                        result = store.add(spans)
                    finally:
                        store.close()
                    self.send(200, result)
                else:
                    self.send(404, {"error": "Not found"})
            except (TraceError, ValueError, TypeError, OSError, RecursionError) as error:
                self.send(400, {"error": str(error)})

        def do_GET(self):
            if not self.boundary():
                return
            url = urlsplit(self.path)
            query = {k: v[-1] for k, v in parse_qs(url.query).items()}
            if url.path in {"/", "/app.js", "/style.css"}:
                name = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css"}[url.path]
                kind = {"index.html": "text/html", "app.js": "text/javascript", "style.css": "text/css"}[name]
                self.send(200, files("tracetrellis").joinpath("web/" + name).read_bytes(), kind + "; charset=utf-8")
                return
            store = Store(database)
            try:
                spans = store.spans()
                if url.path == "/api/config":
                    self.send(200, {"runs": sorted({s["run_id"] for s in spans}), "token": self.server.token})
                elif url.path == "/api/spans":
                    selected = select(spans, **{k: query.get(k) or None for k in ("run", "service", "status", "min_ms")})
                    self.send(200, {"spans": [{**s, "duration_ns": duration_ns(s), **inspect_span(s)} for s in selected], "tokens": __import__("tracetrellis.tokens", fromlist=["token_usage"]).token_usage(selected), "statistics": __import__("tracetrellis.statistics", fromlist=["statistics"]).statistics(selected), "diagnostics": visible_diagnostics(spans, selected), "waterfall": __import__("tracetrellis.waterfall", fromlist=["waterfall"]).waterfall(selected)})
                elif url.path == "/api/parent-window":
                    from .parent_window import window_observations

                    target = tuple(query.get(field) for field in ("run_id", "trace_id", "span_id"))
                    if query.get("scope") == "trace":
                        from .parent_window import trace_windows

                        self.send(200, {"parents": trace_windows(spans, *target[:2])})
                        return
                    result = window_observations(spans, target)
                    if result is None:
                        self.send(404, {"error": "当前数据库没有该组合身份的父窗。"})
                    else:
                        self.send(200, result)
                elif url.path == "/api/compare":
                    from .compare import compare
                    self.send(200, compare(spans, query.get("before"), query.get("after")))
                elif url.path == "/api/span":
                    found = next((s for s in spans if all(s[k] == query.get(k) for k in ("run_id", "trace_id", "span_id"))), None)
                    if found is None:
                        self.send(404, {"error": "Span not found"})
                    else:
                        self.send(200, {"span": found, "health": inspect_span(found), "timeline": timeline([found]), "self_time": next(r for r in __import__("tracetrellis.selftime", fromlist=["self_times"]).self_times(spans) if all(r[k] == found[k] for k in ("run_id", "trace_id", "span_id")))})
                else:
                    self.send(404, {"error": "Not found"})
            except (TraceError, ValueError, TypeError) as error:
                self.send(400, {"error": str(error)})
            finally:
                store.close()

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.token = secrets.token_urlsafe(32)
    return server


def serve(database, port=8765):
    server = create_server(database, port)
    print("TraceTrellis at http://127.0.0.1:" + str(server.server_port), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
