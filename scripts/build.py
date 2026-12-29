"""Build a reproducible, standalone zipapp using only the standard library."""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
entries = {"__main__.py": b"from tracetrellis.cli import main\nraise SystemExit(main())\n"}
for path in (ROOT / "src").rglob("*"):
    if path.is_file() and "__pycache__" not in path.parts and path.suffix not in {".pyc", ".pyo"}:
        data = path.read_bytes()
        if path.suffix in {".py", ".json", ".css", ".js", ".html"}:
            data = data.replace(b"\r\n", b"\n")
        entries[path.relative_to(ROOT / "src").as_posix()] = data
with zipfile.ZipFile(ROOT / "tracetrellis.pyz", "w", compression=zipfile.ZIP_STORED) as archive:
    for name, data in sorted(entries.items()):
        info = zipfile.ZipInfo(name, (2020, 1, 1, 0, 0, 0))
        info.create_system = 3
        info.external_attr = 0o100644 << 16
        archive.writestr(info, data)
print("Built tracetrellis.pyz")
