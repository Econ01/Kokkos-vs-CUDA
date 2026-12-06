# Phase 5 JUBE and shared harness validation evidence

**Date:** 2026-12-06<br>
**Source commit:** `26018ace44ec400017c25b2512cf43107c0f2e21`<br>
**Source state:** dirty during the final smoke run because the new harness and documentation were uncommitted<br>
**Configuration:** `benchmarks/jube/smoke.yaml`<br>
**Environment:** Fedora 45, JUBE 2.7.1, Python 3.15.2

## Scope

This is a development-only dummy workflow for build, execution, analysis, schema, failure handling, and retention. It contains no benchmark-kernel implementation and no accepted performance measurement. Whole-process smoke timings exist only to exercise the timing field and are explicitly marked `performance_result: false`.

## Installation and pinned environment

The Fedora virtual environment passed `pip check`, and `pip freeze` exactly matches `requirements/fedora-lock.txt`. JUBE 2.7.1, PyYAML 6.0.3, and `ruamel.yaml` 0.19.1 import successfully. `jube --version` and command-line help pass.

The official source archive was downloaded again during this phase:

- URL: https://apps.fz-juelich.de/jsc/jube/download.php?version=2.7.1
- SHA-256: `fe8b505a8bf224d785df665af134a1e69063d34d1a7214700d8c7325fef9ecfc`

The computed checksum matched the pinned lock-file provenance and Phase 1 evidence. The extracted official examples were used for generic functional checks. No package update was performed.

Reproduce the disposable source extraction with:

```bash
mkdir -p run/phase-5-jube/source
curl -fsSL 'https://apps.fz-juelich.de/jsc/jube/download.php?version=2.7.1' \
  -o run/phase-5-jube/jube-2.7.1.tar.gz
printf '%s  %s\n' \
  'fe8b505a8bf224d785df665af134a1e69063d34d1a7214700d8c7325fef9ecfc' \
  'run/phase-5-jube/jube-2.7.1.tar.gz' | sha256sum -c -
tar -xzf run/phase-5-jube/jube-2.7.1.tar.gz -C run/phase-5-jube/source
```

## Fedora-only pipeline policy

Fedora is now the primary development and authoritative benchmark system. The Phase 5 macOS repetition item is therefore changed to Fedora functional and authoritative validation. Phase 1 macOS results remain optional host-compatibility evidence, and no new macOS run was required. The pre-STREAM gate likewise uses Fedora Serial rather than requiring another macOS run; SSH is required only when remote development is used.

## Official functional examples

The following pinned JUBE 2.7.1 examples were run on Fedora with `jube run -e`:

| Example | Result |
| --- | --- |
| `hello_world` | 1 workpackage done, 0 errors |
| `parameterspace` | 6 workpackages done, 0 errors |
| `dependencies` | 3 first-step and 3 dependent second-step workpackages done, 0 errors |
| `result_creation` | 3 workpackages done; readable and CSV results contained numbers 1, 2, and 4 |

Representative commands:

```bash
.venv/bin/jube run -e --hide-animation \
  -o run/phase-5-jube/official-parameterspace \
  run/phase-5-jube/source/JUBE-2.7.1/examples/parameterspace/parameterspace.yaml
.venv/bin/jube run -e --hide-animation \
  -o run/phase-5-jube/official-result \
  run/phase-5-jube/source/JUBE-2.7.1/examples/result_creation/result_creation.yaml
.venv/bin/jube result run/phase-5-jube/official-result -a -s pretty
.venv/bin/jube result run/phase-5-jube/official-result -a -s csv
```

The project smoke workflow separately provides the dependent **configure, compile, then execute** check using CMake and the existing smoke targets.

## YAML validation

The project-specific smoke schema checks required sections, stable result columns, unique steps, and configure/build/execute dependencies. A duplicate-rejecting safe YAML loader is used before execution.

```bash
python3 scripts/jube_smoke.py validate-config
```

Result: passed.

The intentional `unknown_key.yaml` fixture was rejected with `Unknown smoke YAML keys: unknown_key`. The intentional `duplicate_key.yaml` fixture was rejected by both the preflight loader and JUBE 2.7.1's own `ruamel.yaml` parser. JUBE exited with status 1 and identified the duplicate `do` key. This validates the project smoke schema and duplicate-key handling; it is not a claim of generic validation for every possible JUBE document.

## Deliberate execution failure

Command:

```bash
.venv/bin/jube run -e --hide-animation \
  -o run/phase-5-jube/failure-nonzero \
  benchmarks/jube/failures/nonzero_exit.yaml
```

The configured command deliberately executes `exit 7`. JUBE returned status 1, created an error marker, and produced no raw record or result table. Its standalone `result` command emitted no result content. The project result gate independently returned status 1 because the required raw records were absent. Thus a nonzero execution cannot become a valid-looking accepted result.

Unit and temporary-directory integration tests also verify that missing fields, unknown fields, wrong types, invalid units, incorrect sizes, failed validation, invalid source revisions, timing mismatches, and mismatched source revisions fail the result gate.

## End-to-end dummy workflow

Final command:

```bash
.venv/bin/python scripts/jube_smoke.py run \
  --outpath run/phase-5-jube/final \
  --retain-dir results/smoke/phase-5-jube
```

JUBE reported:

- `configure`: 1 done, 0 errors.
- `build`: 1 done, 0 errors.
- `execute`: 2 done, 0 errors.

The execution parameter space covered Kokkos and CUDA. Both programs exited successfully and passed their existing numerical checks: 257 Kokkos values with reduction `65792`, and 256 CUDA values. JUBE analysis produced a readable table and a two-row CSV.

The result gate verified every raw and CSV field, including schema version, implementation, dummy comparison level, variant, problem size and unit, value type, validation state, expected and measured element counts, full source revision, dirty state, timing value and scope, and the false performance-result flag. Revalidation with `scripts/jube_smoke.py validate` also passed.

## Retained artifacts

- [Validation summary and artifact checksums](../../results/smoke/phase-5-jube/validation.json)
- [JUBE CSV](../../results/smoke/phase-5-jube/jube_results.csv)
- [Readable JUBE table](../../results/smoke/phase-5-jube/jube_results.txt)
- [Raw CUDA JSON](../../results/smoke/phase-5-jube/raw/cuda.json)
- [Raw Kokkos JSON](../../results/smoke/phase-5-jube/raw/kokkos.json)

Only these compact JSON, CSV, and text artifacts are retained. Build products and disposable JUBE workpackages remain under ignored directories. The raw `process_wall_seconds` values are whole-process harness measurements, not kernel timings, and must not be compared as Kokkos versus CUDA performance.

## Final checks and outcome

All 60 Python tests pass with both system Python and the project virtual environment. The end-to-end JUBE run, analysis, CSV generation, raw-record validation, YAML negative tests, and deliberate-failure gate pass. The Phase 5 stop gate is therefore complete. Phase 6 must still finalize the real benchmark schema, protocol, and Fedora environment freeze before STREAM begins.
