"""Rebuild the public examples from the same live SQLite scenario as the CLI."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tracetrellis.cli import build_parser, execute
from tracetrellis.db_report import render_db_report


def main():
    parser = build_parser()
    for mode, state, page in [
        ("regression", "fail", "index.html"),
        ("fixed", "pass", "fixed.html"),
    ]:
        result = execute(parser.parse_args(["db-check", "--demo", mode]))
        if result["state"] != state:
            raise RuntimeError(f"{mode} 实验未得到预期结果，请检查查询逻辑。")
        html = render_db_report(result, published_demo=True)
        (ROOT / "docs" / page).write_text(html, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
