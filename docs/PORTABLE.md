# TraceTrellis portable workflow

Plan JSON (`plan.json`):

```json
{
  "name": "Local checklist",
  "sections": [
    {
      "name": "overview",
      "analysis": "runs"
    }
  ]
}
```

Optional section selectors (all combine):

- `run`: "synthetic" — exact run identifier.
- `service`: "api" — exact service.
- `status`: "error" — exact reported status.
- `operation`: "request" — exact operation name.
- `missing_duration`: true — missing interval; false selects known intervals.
- `min_ns`: 50 — nonnegative integer; excludes unknown intervals.

## Explicit local notebook

```sh
python tracetrellis.pyz sample -o traces.json
python tracetrellis.pyz --db notebook.sqlite import traces.json
python tracetrellis.pyz playbook plan.json --db notebook.sqlite -o result.json
```

Replace traces.json with your own native `tracetrellis/1` or OTLP JSON. The notebook stays local. `plan.json` can contain multiple unique section names and supported analysis names (`runs`, `handoff`, etc.; pairwise dependency-diff is excluded). Unknown measurements stay unknown. No selector means all imported runs; explicit run selection applies inside its section.

The playbook command opens only an existing notebook with a spans table, in SQLite read-only mode. A missing/mistyped notebook never becomes an empty database. Selector counts use selected spans; graph/topology diagnostics preserve the complete declared run context and expose that separate scope in diagnostic_scope, so filtering cannot invent missing parents.

## Preview without execution

```sh
python tracetrellis.pyz playbook-preview plan.json
```

The bundled demo includes the same validated plan preview.
