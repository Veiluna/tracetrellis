"""Native span export preserves stored JSON, including unknown span fields."""
import json

from .outputs import write_bytes


def document(spans):
    return {"format": "tracetrellis/1", "spans": spans}


def write_native(path, spans):
    write_bytes(path, (json.dumps(document(spans), ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8"))
    return {"output": str(path), "spans": len(spans)}
