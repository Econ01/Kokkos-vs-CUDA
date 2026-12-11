# Benchmark output schema

**Schema version:** 1<br>
**Status:** Phase 6 production schema validated with synthetic fixtures. Fixtures are not performance results.

The authoritative field definitions and validators are implemented in `scripts/benchmark_schema.py` and `scripts/environment_manifest.py`. JSON numeric types are strict: integers must not be encoded as strings or booleans, and timing/tolerance fields must be JSON floating-point numbers. CSV booleans use lowercase `true` and `false`.

## Artifact layout

```text
<benchmark-run>/
  environment.json          Run-specific or frozen environment manifest
  raw/
    batches.jsonl           One JSON object per measured batch
  result/
    benchmark_batches.dat   JUBE CSV representation of raw batches
  summary/
    configurations.json     Array of per-implementation summaries
    configurations.csv      CSV representation of the same summaries
```

Raw batches contain no derived statistics. Summaries contain no invented raw measurements. Both reference the environment manifest by relative path and SHA-256; summaries additionally identify the raw JSONL file by SHA-256.

## Raw batch schema

| Field | JSON type | Rule or meaning |
| --- | --- | --- |
| `schema_version` | integer | Exactly `1`. |
| `record_type` | string | `fixture` or `measurement`; fixtures are never authoritative performance data. |
| `run_id` | string | Stable result-group identifier. |
| `kernel` | string | `stream`, `stencil`, or `spmv`. |
| `implementation` | string | `cuda` or `kokkos`. |
| `comparison_level` | string | `baseline` or `tuned`. |
| `variant_id` | string | `baseline` for baseline; a distinct stable optimization ID for tuned records. |
| `input_id` | string | Stable input/dataset identifier. |
| `input_sha256` | string | SHA-256 of the frozen input data or deterministic input-generation recipe. |
| `precision` | string | `FP64`. |
| `warmup_launches` | integer | Nonnegative; exactly 10 for authoritative measurements. |
| `sequence_index` | integer | Unique, contiguous, zero-based execution position within the run. |
| `abba_block` | integer | `floor(sequence_index / 4)`. |
| `abba_position` | integer | `sequence_index % 4`, from 0 through 3. |
| `batch_launches` | integer | Positive, frozen, and identical for both implementations of a configuration. |
| `batch_seconds` | float | Positive, finite raw duration of the complete batch. |
| `batch_time_unit` | string | `s`. |
| `timing_method` | string | `steady_clock_device_synchronized`. |
| `validation` | boolean | Must be `true`; failed or missing validation rejects the data. |
| `validation_atol` | float | Finite, nonnegative absolute tolerance frozen by the kernel experiment card. |
| `validation_rtol` | float | Finite, nonnegative relative tolerance frozen by the kernel experiment card. |
| `source_commit` | string | Full 40-character lowercase Git commit. |
| `source_dirty` | boolean | Must be `false` for authoritative measurements. |
| `environment_manifest` | string | Safe repository-relative path without `..`. |
| `environment_sha256` | string | Lowercase SHA-256 of that exact manifest file. |

The JUBE raw CSV contains these columns in the same order with `_json` appended to each field name. For example, `batch_seconds` becomes `batch_seconds_json`. This suffix distinguishes parsed JUBE columns from the canonical raw JSON fields.

### ABBA invariants

For each ABBA block, positions 0 and 3 are Kokkos (`A`), positions 1 and 2 are CUDA (`B`), and all four records share one configuration and batch launch count. An authoritative run has at least 30 measured batches per implementation and an equal, even count for the pair. Multiple configurations require complete, non-overlapping ABBA blocks for each configuration.

## Summary schema

Every summary corresponds to one run/kernel/implementation/comparison-level/variant/input configuration.

| Field | JSON type | Rule or meaning |
| --- | --- | --- |
| `schema_version`, `record_type` | integer, string | Same rules as raw records. |
| `run_id`, `kernel`, `implementation` | string | Same rules and values as its raw records. |
| `comparison_level`, `variant_id`, `input_id` | string | Identify the measured configuration. |
| `precision` | string | `FP64`. |
| `sample_count` | integer | Number of raw batches; at least 30 per implementation for authoritative summaries. |
| `warmup_launches`, `batch_launches` | integer | Match every associated raw record. |
| `median_batch_seconds` | float | Median raw batch duration. |
| `iqr_batch_seconds` | float | Inclusive-linear Q3 minus Q1 of raw batch durations. |
| `min_batch_seconds`, `max_batch_seconds` | float | Raw batch extrema; the median must lie between them. |
| `per_launch_seconds` | float | `median_batch_seconds / batch_launches`, within floating-point validation tolerance. |
| `batch_time_unit`, `timing_method` | string | Match the raw records and their required values. |
| `validation`, `validation_atol`, `validation_rtol` | boolean, float, float | Match the accepted raw records. |
| `derived_metric_name` | string | `effective_bandwidth`, `mlup_per_second`, or `gflop_per_second`, according to the kernel. |
| `derived_metric_value` | float | Finite and nonnegative; calculated by kernel-specific analysis from validated measurements. |
| `derived_metric_unit` | string | `GB/s`, `MLUP/s`, or `GFLOP/s`, matching the metric and kernel. |
| `source_commit`, `source_dirty` | string, boolean | Match the raw records and environment manifest. |
| `environment_manifest`, `environment_sha256` | string, string | Match the raw records and actual manifest bytes. |
| `raw_records_sha256` | string | Lowercase SHA-256 of the complete raw `batches.jsonl` file. |

The summary CSV uses exactly the field names above in schema order, without the raw-JUBE `_json` suffix. Pair-level reports use median per-launch durations to calculate `R = t_Kokkos / t_CUDA` and `E_Kokkos = t_CUDA / t_Kokkos`; those pair-level values are not duplicated in every per-implementation summary.

## Fixture validation through JUBE

Run the synthetic STREAM, stencil, and SpMV schema fixtures with:

```bash
.venv/bin/jube run -e --hide-animation \
  -o run/jube-schema/example \
  benchmarks/jube/schema.yaml
.venv/bin/jube result run/jube-schema/example --id 0 -a -s pretty
.venv/bin/jube result run/jube-schema/example --id 0 -a -s csv
.venv/bin/python scripts/benchmark_schema.py validate-run \
  run/jube-schema/example/000000
```

The fixture generator emits 12 raw records and six summaries with `record_type=fixture`. JUBE analyzes one selected record per workpackage and produces the raw CSV. The validator cross-checks every raw and summary field, both CSV files, statistics, ABBA ordering, source state, manifest hash, and raw-file hash.

Validate the generated fixture manifest separately with:

```bash
.venv/bin/python scripts/environment_manifest.py \
  run/jube-schema/example/000000/environment.json
```

For real benchmark output, add `--authoritative` to `validate-run`. This rejects fixtures, dirty source trees, incorrect warm-up counts, fewer than 30 batches, and fixture manifests. Kernel implementation must still provide the actual numerical and derived-metric checks; schema validation alone does not prove performance validity.
