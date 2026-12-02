"""Publish complete files without replacing existing paths or notebook sidecars."""
import os
import tempfile
from pathlib import Path

from .errors import TraceError


def check_output(path, protected=()):
    target = Path(path)
    resolved = os.path.normcase(str(target.resolve()))
    for item in protected:
        original = Path(item)
        for base in (original, original.resolve()):
            for suffix in ("", "-wal", "-shm", "-journal"):
                forbidden = os.path.normcase(str(Path(str(base) + suffix).resolve()))
                if resolved == forbidden:
                    raise TraceError("Output aliases the notebook or its SQLite sidecar")
    # lexists also rejects dangling symlinks. Refusing every existing target
    # protects hard links, symbolic links and input files without opening them.
    if os.path.lexists(target):
        raise TraceError("Output already exists; choose a new path")
    return target


def write_bytes(path, data):
    target = check_output(path)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".tracetrellis-", dir=target.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        # A same-directory hard link publishes the completed file atomically.
        # Unlike replace/rename, it refuses a destination created in a race.
        os.link(temporary, target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return str(target)
