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
python tracetrellis.pyz playbook plan.json --db notebook.sqlite -o result.json --receipt receipt.json
```

Replace traces.json with your own native `tracetrellis/1` or OTLP JSON. The notebook stays local. `plan.json` can contain multiple unique section names and supported analysis names (`runs`, `handoff`, etc.; pairwise dependency-diff is excluded). Unknown measurements stay unknown. No selector means all imported runs; explicit run selection applies inside its section.

The playbook command opens only an existing notebook with a spans table, in SQLite read-only mode. A missing/mistyped notebook never becomes an empty database. Selector counts use selected spans; graph/topology diagnostics preserve the complete declared run context and expose that separate scope in diagnostic_scope, so filtering cannot invent missing parents.
## Detached receipt comparison

Run the plan again with changed explicit local inputs and a new `--receipt after.json` path. Rename the first receipt to `before.json`. Copy only `tracetrellis.pyz`, before.json, and after.json into a second directory:

```sh
python tracetrellis.pyz audit before.json after.json -o changes.json --gate --html report.html
```

Neither original inputs nor a running server are needed for this command. Never overwrite or edit a receipt. SHA256 checks validate content integrity, not trust in its author.

The same entry point also reads native v2 `-o` results directly:

```sh
python tracetrellis.pyz audit before-result.json after-result.json -o native-changes.json --gate
```

An explicit run selector compares only that declared run scope; unrelated notebook runs do not invalidate it. Older missing service_counts or error-identity evidence remains null. Error gate semantics: newly observed exact imported (run_id, trace_id, span_id) error identities within identical declared scope/configuration. Hashes preserve matching without exposing original identifiers. There is no inferred identity stability across different runs, no causal diagnosis, and no claim of anonymization. errors_delta remains the separate net count change; one recovered error cannot cancel a new observed identity. Missing identity evidence or changed scope makes --gate exit 2.

A recovery requires a matching span identity with an explicit ok status in the new selection. A previously observed error that disappears or has unknown status counts under `no_longer_observed_errors` and the gate exits 2. When an older report lacks the evidence needed to distinguish a disappearance from recovery, the recovery count is null. An explicitly selected run must be observed on both sides.
