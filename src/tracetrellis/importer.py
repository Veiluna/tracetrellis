"""One importer shared by all interfaces."""
import json

from .errors import TraceError
from .model import native_document


def parse_document(document, run_id="default"):
    if isinstance(document, dict) and "resourceSpans" in document:
        from .otlp import decode
        return decode(document, run_id)
    return native_document(document)


def load_file(path, run_id="default"):
    try:
        with open(path, encoding="utf-8-sig") as source:
            document = json.load(source)
        return parse_document(document, run_id)
    except (OSError, ValueError, TypeError, RecursionError) as error:
        if isinstance(error, TraceError):
            raise
        raise TraceError("Cannot read valid trace JSON: " + str(error)) from error
