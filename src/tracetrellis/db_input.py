"""Read OTLP JSON batches, keeping only the relationships needed by db-check."""

import hashlib
import json
import re
from dataclasses import dataclass

from .errors import TraceError
from .model import canonical
from .otlp import attributes, decode


def _unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise TraceError("JSON 字段重复，无法确定应采用的值。")
        result[name] = value
    return result


def _reject_constant(_):
    raise TraceError("输入包含无效的 JSON 数值。")


def _loads(text):
    return json.loads(text, object_pairs_hook=_unique, parse_constant=_reject_constant)


def read_batches(path):
    """Collector exports one object per line. Also accept a single indented document."""
    with open(path, encoding="utf-8-sig") as stream:
        lines = enumerate(stream, 1)
        for _, first in lines:
            if first.strip():
                break
        else:
            raise TraceError("导出文件为空。")
        try:
            batch = _loads(first)
        except json.JSONDecodeError:
            yield _loads(first + stream.read())
            return
        yield batch
        for number, line in lines:
            if line.strip():
                try:
                    yield _loads(line)
                except json.JSONDecodeError:
                    raise TraceError(f"第 {number} 行无法解析为完整的 OTLP JSON。") from None


def _attribute(attributes, name, legacy=None):
    value = attributes.get(name)
    if legacy and legacy in attributes:
        if name in attributes and value != attributes[legacy]:
            raise TraceError(f"{name} 与 {legacy} 的值冲突。")
        value = attributes[legacy]
    if value is not None and (not isinstance(value, str) or not value.strip()):
        raise TraceError(f"{name} 必须是非空字符串。")
    return value


def valid_service(name):
    return (
        name.isprintable()
        and name.strip() == name
        and name not in {"unknown-service", "unknown_service"}
        and not name.startswith("unknown_service:")
        and not any(text in name for text in ("//", "?", "#", "@"))
    )


def valid_route(route):
    # Optional parameters such as ":id?" and "{id:int?}" are templates.
    if not route.isprintable() or not route.startswith("/") or "//" in route or "#" in route:
        return False
    return all(
        "?" not in part or re.fullmatch(r":[\w-]+\?|\{[\w:-]+\?\}", part)
        for part in route.split("/")
    )


def _http_endpoint(attrs, service):
    method = _attribute(attrs, "http.request.method", "http.method")
    route = _attribute(attrs, "http.route")
    if not (service and method and route and valid_route(route)):
        return None
    if method == "_OTHER" or not re.fullmatch(r"[A-Za-z0-9!#$%&'*+.^_\x60|~-]+", method):
        return None
    return service, method, route


@dataclass(frozen=True, slots=True)
class Observation:
    parent: tuple[str, str] | None
    service: str | None
    namespace: str | None
    server: bool
    endpoint: tuple[str, str, str] | None
    database: bool
    incomplete: bool
    digest: bytes


def _observation(span):
    original = span["otlp"]["span"]
    attrs = span["attributes"]
    kind = original.get("kind", 0)
    dropped = original.get("droppedAttributesCount", 0)
    origin = span["otlp"]["resource"]
    resource_drops = origin.get("droppedAttributesCount", 0)
    if type(kind) is not int or kind not in range(6):
        raise TraceError("span.kind 必须是有效的 OTLP 枚举整数。")
    if any(type(n) is not int or not 0 <= n < 2**32 for n in (dropped, resource_drops)):
        raise TraceError("droppedAttributesCount 必须是 32 位无符号整数。")
    service = span["service"] if valid_service(span["service"]) else None
    resource = attributes(origin.get("attributes", []))
    # OpenTelemetry defines an empty namespace as the default namespace.
    namespace = resource.get("service.namespace", "")
    if not isinstance(namespace, str):
        raise TraceError("service.namespace 必须是字符串。")
    # Missing is ambiguous when the exporter has discarded resource fields.
    lost_identity = resource_drops > 0 and "service.namespace" not in resource
    endpoint = _http_endpoint(attrs, service) if kind == 2 else None
    system = _attribute(attrs, "db.system.name", "db.system")
    database = bool(system) and kind in (1, 3)
    partial_http = (
        kind in (0, 2) and not endpoint and any(key.startswith(("http.", "url.")) for key in attrs)
    )
    partial_db = kind in (0, 1, 3) and not database and any(key.startswith("db.") for key in attrs)
    parent = (span["trace_id"], span["parent_id"]) if span.get("parent_id") else None
    # A content digest identifies redeliveries without retaining statements or events.
    digest = hashlib.sha256(canonical(span["otlp"]).encode("utf-8")).digest()
    return Observation(
        parent,
        service,
        None if lost_identity else namespace,
        kind == 2,
        endpoint,
        database,
        dropped > 0 or lost_identity or partial_http or partial_db,
        digest,
    )


def observations(batches, side):
    index = {}
    duplicates = 0
    try:
        for batch in batches:
            if not isinstance(batch, dict) or "resourceSpans" not in batch:
                raise TraceError("需要包含 resourceSpans 的 OTLP JSON，或每行一批的 JSONL。")
            try:
                spans = decode(batch, side)
            except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
                # The generic decoder's detailed errors can contain input attribute names.
                raise TraceError("OTLP span 无效，请检查标识、属性类型和时间范围。") from None
            for span in spans:
                key = (span["trace_id"], span["span_id"])
                item = _observation(span)
                if key in index:
                    if index[key].digest != item.digest:
                        raise TraceError("同一 trace 和 span 标识对应不同内容，请重新导出。")
                    duplicates += 1
                else:
                    index[key] = item
    except TraceError as error:
        raise TraceError(f"{side}：{error}") from None
    except OSError:
        raise TraceError(f"{side}：无法读取文件，请检查路径和读取权限。") from None
    except (ValueError, TypeError, OverflowError, RecursionError):
        raise TraceError(f"{side}：请输入有效的 UTF-8 OTLP JSON 或 JSONL。") from None
    return index, duplicates
