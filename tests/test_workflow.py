import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from tracetrellis.store import Store
from tracetrellis.importer import parse_document
from tracetrellis.errors import TraceError


def make_span(sid="a", **changes):
    value = dict(run_id="run", trace_id="trace", span_id=sid, service="api", name="request", start_ns=10, end_ns=30)
    value.update(changes)
    return value


def native(*spans):
    return {"format": "tracetrellis/1", "spans": list(spans)}


class PersistenceTests(unittest.TestCase):
    def test_import_persists_across_connections(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.sqlite"
            store = Store(path)
            store.add(parse_document(native(make_span())))
            store.close()
            store = Store(path)
            self.assertEqual(store.spans(), [make_span()])
            store.close()

    def test_invalid_time_rejected(self):
        with self.assertRaises(TraceError):
            parse_document(native(make_span(start_ns=True)))
        with self.assertRaises(TraceError):
            parse_document(native(make_span(start_ns=31)))
