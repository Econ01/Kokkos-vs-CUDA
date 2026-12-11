# Phase 6 protocol and schema checkpoint evidence

**Date:** 2026-12-06<br>
**Source commit:** `71b6d1ba2cf8329ecd18c4dddadde11a0c81d7e8`<br>
**Source state:** dirty during this development checkpoint because the protocol, tools, and documentation were uncommitted<br>
**Scope:** Protocol, schema, synthetic JUBE fixtures, and validators only

## Protocol decisions

The [benchmark protocol](../BENCHMARK_PROTOCOL.md) now fixes:

- `N = 4` evaluated optimization variants and `P = 2` Nsight Compute runs per implementation, per kernel.
- Common `steady_clock` batch timing with explicit CUDA synchronization or Kokkos fences.
- Ten warm-up launches and at least 30 measured batches per implementation.
- Recorded ABBA ordering and raw batch launch counts.
- A five-pilot-batch, approximately 10 ms batch-calibration procedure applied after kernel implementation and before authoritative measurements.
- Inclusive-linear IQR, median-based per-launch derivation, and pair-level runtime ratio/`E_Kokkos` definitions.
- Numerical validation, environment hashes, clean-source requirements, and benchmark-day conditions.

Actual launch counts, kernel-specific inputs, and validation tolerances are intentionally left to their kernel phases under this frozen procedure.

## Production schema

The [benchmark output schema](../BENCHMARK_SCHEMA.md) defines raw batch JSONL, JUBE raw CSV, summary JSON, and summary CSV. Validators check exact fields, types, units, hashes, ABBA structure, statistics, source state, and environment consistency. Synthetic records use `record_type=fixture` and cannot pass the authoritative gate.

## JUBE fixture validation

Final development command sequence:

```bash
.venv/bin/jube run -e --hide-animation \
  -o run/phase-6-schema/final-protocol \
  benchmarks/jube/schema.yaml
.venv/bin/jube result run/phase-6-schema/final-protocol --id 0 -a -s pretty
.venv/bin/jube result run/phase-6-schema/final-protocol --id 0 -a -s csv
python3 scripts/benchmark_schema.py validate-run \
  run/phase-6-schema/final-protocol/000000
python3 scripts/environment_manifest.py \
  run/phase-6-schema/final-protocol/000000/environment.json
```

Results:

- One fixture-preparation workpackage completed with no error.
- Twelve record-selection workpackages completed with no errors.
- Twelve synthetic raw records covered STREAM, stencil, and SpMV with both implementations in ABBA order.
- Six raw-derived summaries passed JSON and CSV cross-validation.
- The fixture environment manifest and Python lock checksum passed.
- The fixture manifest SHA-256 was `18605df617602438ca125435b0ee1a8d977a2ee219a7bcd41291308d7fbe2c87`.

These artifacts remain disposable under `run/`; no synthetic values are published as benchmark results.

## Tests

All **87 Python tests** pass with both system Python and the project virtual environment. Tests cover valid records for every kernel, missing and unknown fields, strict JSON types, units, tolerances, hashes, lifecycle constants, clean-source requirements, ABBA errors, summary statistics, CSV mismatches, manifest tampering, and complete artifact-gate failures.

## Remaining work

This checkpoint does not close Phase 6. After the protocol/tools commit, the final checkpoint must capture and validate a clean-source frozen Fedora manifest, rerun all affected smoke and JUBE checks, complete every pre-STREAM readiness item, and regenerate the project progress files. No STREAM implementation has started.
