# TraceTrellis

A local trace notebook for following a request across services. Python 3.11+ · standard library · SQLite · MIT.

**v0.2.0 — Import once, inspect again**

[Download this version](https://github.com/Veiluna/tracetrellis/releases/download/v0.2.0/tracetrellis.pyz) · [All releases](https://github.com/Veiluna/tracetrellis/releases)

## Quick start

```sh
python tracetrellis.pyz sample -o demo.json
python tracetrellis.pyz --db demo.sqlite import demo.json
python tracetrellis.pyz --db demo.sqlite list
```

The sample has two synthetic runs, concurrent child spans and a deliberately missing duration. Data stays in your chosen SQLite file. Importing a native file needs no account or collector.

## 中文上手

需要 Python 3.11 或更新版本，无第三方依赖。下载本版 `tracetrellis.pyz`。执行上面的三条命令即可把两次模拟运行导入 SQLite 并查看。数据库路径可自行选择；缺失时间和状态保留为未知。`--help` 和子命令 `--help` 展示参数。

## Native data

A file is `{"format":"tracetrellis/1","spans":[...]}`. Each span requires nonempty `run_id`, `trace_id`, `span_id`, `service` and `name`. Optional `parent_id`, `start_ns`, `end_ns`, `status`, `attributes` and `events` are preserved. Events use `name`, optional `at_ns` and `attributes`. Native IDs are opaque strings, unique as `(run_id, trace_id, span_id)`. Unknown fields remain in stored span JSON. Times must be nonnegative integers; a known end cannot precede a known start.

## Develop and reproduce

```sh
python scripts/build.py
python -m unittest discover -s tests -v
```

Tests load `src` themselves. The zipapp builder uses sorted paths, stored ZIP entries and fixed timestamps. Rebuilding the same source on Python 3.11+ yields identical bytes. The archive includes samples and all resources required by this release, and runs from any directory. `python tracetrellis.pyz sample -o demo.json` writes the bundled synthetic sample. No telemetry or external assets.

Source is split into dedicated modules, with responsibilities growing as features arrive. Each release adds one working behavior; earlier tags do not contain later features.

## Release downloads

- [v0.1.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.1.0/tracetrellis.pyz)
- [v0.2.0](https://github.com/Veiluna/tracetrellis/releases/download/v0.2.0/tracetrellis.pyz)

## Safe output files

File-producing commands require a new output path. They reject existing files, hard links, symbolic links, the selected database and its `-wal`, `-shm` and `-journal` sidecars. Complete bytes are flushed to a temporary file and published with an exclusive hard link; a failed write leaves existing files untouched. The destination filesystem must support same-directory hard links. Choose a fresh filename for each export.
