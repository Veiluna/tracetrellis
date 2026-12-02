"""Verified investigation payloads, committed as one SQLite transaction."""
import hashlib
import io
import json
import zipfile
from pathlib import Path

from .errors import TraceError
from .exporter import document
from .model import canonical, native_document
from .outputs import write_bytes
from .query import criteria
from .saved import ensure_table, list_queries, validate_name

MAX_ARCHIVE = 32 * 1024 * 1024
MAX_PAYLOAD = 16 * 1024 * 1024
PAYLOADS = {"spans.json", "queries.json"}


def pack(store, path):
    ensure_table(store)
    with store.read_snapshot():
        spans = store.spans()
        queries = list_queries(store)
    payloads = {"spans.json": canonical(document(spans)).encode("utf-8"), "queries.json": canonical({"format": "tracetrellis/queries/1", "queries": queries}).encode("utf-8")}
    manifest = {"format": "tracetrellis/bundle/1", "files": {name: {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)} for name, data in payloads.items()}}
    payloads["manifest.json"] = canonical(manifest).encode("utf-8")
    if sum(map(len, payloads.values())) > MAX_PAYLOAD:
        raise TraceError("Investigation payload exceeds 16 MiB")
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_STORED) as archive:
        for name, data in sorted(payloads.items()):
            info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            archive.writestr(info, data)
    write_bytes(path, buffer.getvalue())
    return {"output": str(path), "manifest": manifest}


def read_bundle(path):
    if Path(path).stat().st_size > MAX_ARCHIVE:
        raise TraceError("Investigation archive exceeds 32 MiB")
    try:
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            if len(names) != 3 or set(names) != PAYLOADS | {"manifest.json"}:
                raise TraceError("Unexpected or duplicate bundle members")
            if sum(i.file_size for i in archive.infolist()) > MAX_PAYLOAD:
                raise TraceError("Investigation payload exceeds 16 MiB")
            payloads = {name: archive.read(name) for name in names}
        manifest = json.loads(payloads["manifest.json"])
        if not isinstance(manifest, dict) or manifest.get("format") != "tracetrellis/bundle/1" or not isinstance(manifest.get("files"), dict) or set(manifest["files"]) != PAYLOADS:
            raise TraceError("Unsupported bundle manifest")
        for name in PAYLOADS:
            expected = {"sha256": hashlib.sha256(payloads[name]).hexdigest(), "bytes": len(payloads[name])}
            if manifest["files"][name] != expected:
                raise TraceError("Bundle checksum mismatch: " + name)
        spans = native_document(json.loads(payloads["spans.json"]))
        records = {}
        for span in spans:
            key = (span["run_id"], span["trace_id"], span["span_id"])
            raw = canonical(span).encode("utf-8")
            if records.setdefault(key, raw) != raw:
                raise TraceError("Conflicting span ID in bundle: " + "/".join(key))
        query_document = json.loads(payloads["queries.json"])
        if not isinstance(query_document, dict) or query_document.get("format") != "tracetrellis/queries/1" or not isinstance(query_document.get("queries"), dict):
            raise TraceError("Invalid query payload")
        queries = {}
        for name, filters in query_document["queries"].items():
            validate_name(name)
            if not isinstance(filters, dict):
                raise TraceError("Invalid saved query criteria")
            queries[name] = criteria(**filters)
        canonical(queries).encode("utf-8")
    except UnicodeEncodeError as error:
        raise TraceError("Investigation text must be encodable as UTF-8") from error
    except (zipfile.BadZipFile, KeyError, UnicodeError, ValueError, TypeError, RecursionError, RuntimeError, NotImplementedError, EOFError) as error:
        if isinstance(error, TraceError):
            raise
        raise TraceError("Invalid investigation bundle: " + str(error)) from error
    return spans, queries


def apply_bundle(store, spans, queries):
    with store.transaction():
        store.ensure_spans()
        ensure_table(store)
        result = store.add_in_transaction(spans)
        for name, filters in queries.items():
            raw = canonical(filters)
            existing = store.connection.execute("SELECT criteria FROM named_queries WHERE name=?", (name,)).fetchone()
            if existing and existing[0] != raw:
                raise TraceError("Conflicting named query: " + name)
            if not existing:
                store.connection.execute("INSERT INTO named_queries VALUES (?, ?)", (name, raw))
    return {**result, "queries": len(queries)}


def restore(store, path):
    return apply_bundle(store, *read_bundle(path))
