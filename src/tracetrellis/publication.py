"""Publish new artifacts without overwriting files, aliases, or inputs."""

import os
import tempfile
from pathlib import Path

from .errors import TraceError as Invalid


def preflight_outputs(paths, inputs=()):
    """Validate the complete target set before creating even a temporary file."""
    targets = []
    seen = set()
    sources = {os.path.normcase(str(Path(p).resolve())) for p in inputs if p is not None}
    for value in paths:
        path = Path(value).absolute()
        for component in (path, *path.parents):
            if component.is_symlink():
                raise Invalid("output path contains a symbolic link: " + str(value))
            try:
                if component.lstat().st_file_attributes & 0x400:
                    raise Invalid("output path contains a reparse point: " + str(value))
            except (AttributeError, FileNotFoundError):
                pass
        normalized = os.path.normcase(str(path.resolve()))
        if normalized in seen:
            raise Invalid("output paths alias each other: " + str(value))
        if normalized in sources:
            raise Invalid("output aliases an input: " + str(value))
        if path.exists():
            raise Invalid("refusing to overwrite existing output: " + str(value))
        if not path.parent.is_dir():
            raise Invalid("output parent directory must already exist: " + str(value))
        seen.add(normalized)
        targets.append(path)
    return targets


def write_new_artifacts(artifacts, inputs=()):
    """Stage all content, publish exclusively, roll back this operation on error.

    Existing files are never replaced. Publication uses same-directory hard links,
    whose destination creation is exclusive even if another process races us.
    Filesystems without hard-link support fail safely instead of overwriting.
    """
    artifacts = list(artifacts)
    targets = preflight_outputs([p for p, _ in artifacts], inputs)
    staged = []
    published = []
    try:
        for target, (_, content) in zip(targets, artifacts):
            if not isinstance(content, bytes):
                raise Invalid("artifact content must be bytes")
            descriptor, name = tempfile.mkstemp(
                prefix=".fixtureharbor-", suffix=".tmp", dir=target.parent
            )
            temporary = Path(name)
            staged.append((temporary, target))
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
        preflight_outputs(targets, inputs)
        for temporary, target in staged:
            os.link(temporary, target)
            published.append((target, temporary.stat()))
    except BaseException:
        for target, identity in reversed(published):
            try:
                current = target.lstat()
                if (current.st_dev, current.st_ino) == (
                    identity.st_dev,
                    identity.st_ino,
                ):
                    target.unlink()
            except FileNotFoundError:
                pass
        raise
    finally:
        for temporary, _ in staged:
            try:
                temporary.unlink()
            except FileNotFoundError:
                pass
