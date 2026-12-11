# JUBE smoke workflow

`smoke.yaml` validates the shared benchmark harness without implementing a benchmark kernel. It configures and builds `fedora-cuda`, executes the existing Kokkos and native CUDA smoke targets, analyses one JSON record per implementation, and creates a CSV result table.

The `failures/` configurations are intentional negative tests and must not be used as successful examples.

## Run on Fedora

Use the pinned project virtual environment:

```bash
.venv/bin/python scripts/jube_smoke.py validate-config
.venv/bin/python scripts/jube_smoke.py run
```

Each run uses a new timestamped directory beneath `run/jube-smoke/`. To choose a specific new disposable directory and retain compact evidence in a new result directory:

```bash
.venv/bin/python scripts/jube_smoke.py run \
  --outpath run/jube-smoke/example \
  --retain-dir results/smoke/example-jube
```

The runner performs these stages:

1. Validate the project smoke YAML structure and reject duplicate keys.
2. Run JUBE with `-e`, so a workpackage failure makes the run command fail.
3. Configure and build through dependent JUBE steps.
4. Execute `kokkos_smoke` and `cuda_smoke` through `scripts/smoke_record.py`.
5. Generate readable and CSV results through JUBE analysis.
6. Require exactly one valid raw record and one matching CSV row per implementation.

`process_wall_seconds` measures the whole smoke executable process only to test timing parsing and retention. It includes non-kernel work and is not a CUDA event or Kokkos kernel timing. `performance_result` is always `false`; smoke timings must not enter project performance tables.

## Revalidate an existing run

```bash
.venv/bin/python scripts/jube_smoke.py validate run/jube-smoke/example/000000
```

Validation checks the raw schema, required types and units, numerical-validation markers, implementation-specific sizes, full source revision, source dirty state, and every JUBE CSV field. Missing, unknown, mismatched, or malformed fields fail the gate.

Retention copies only:

```text
raw/cuda.json
raw/kokkos.json
jube_results.csv
jube_results.txt
validation.json
```

Build products and disposable JUBE work directories remain untracked.

## Deliberate failures

These commands are expected to fail:

```bash
.venv/bin/python scripts/jube_smoke.py validate-config \
  benchmarks/jube/failures/unknown_key.yaml
.venv/bin/python scripts/jube_smoke.py validate-config \
  benchmarks/jube/failures/duplicate_key.yaml
.venv/bin/jube --debug run -e \
  --outpath run/jube-failures/duplicate \
  benchmarks/jube/failures/duplicate_key.yaml
.venv/bin/jube run -e \
  --outpath run/jube-failures/nonzero \
  benchmarks/jube/failures/nonzero_exit.yaml
```

The final command deliberately executes `exit 7`. It must produce a JUBE error and no accepted raw record or result table.

See [Phase 5 validation evidence](../../docs/validation/phase-5-jube.md) for the validated run and retained artifacts.

## Production-schema fixtures

`schema.yaml` emits and analyzes synthetic STREAM, stencil, and SpMV records without executing a benchmark kernel. It validates the Phase 6 raw-batch JSON/CSV schema and produces summary JSON/CSV fixtures. Every record has `record_type=fixture`; these values are not performance results.

```bash
.venv/bin/jube run -e --hide-animation \
  -o run/jube-schema/example \
  benchmarks/jube/schema.yaml
.venv/bin/jube result run/jube-schema/example --id 0 -a -s pretty
.venv/bin/jube result run/jube-schema/example --id 0 -a -s csv
.venv/bin/python scripts/benchmark_schema.py validate-run \
  run/jube-schema/example/000000
```

See [Benchmark output schema](../../docs/BENCHMARK_SCHEMA.md) for exact fields, types, units, ABBA rules, and authoritative validation.
