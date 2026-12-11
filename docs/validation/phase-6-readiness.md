# Phase 6 final readiness and Fedora freeze evidence

**Date:** 2026-12-11<br>
**Validated source commit:** `abba7fe3c56a2c6da811f4f369f2f391cb0aa567`<br>
**Source state during all readiness checks:** clean<br>
**Frozen manifest:** `results/environment/fedora-pre-stream.json`<br>
**Manifest SHA-256:** `836f143114d43f5a2e157658c530ed28892dae381c23e9aac6407b41c43fcca7`

## Scope

This checkpoint freezes the authoritative Fedora environment and closes the pre-STREAM readiness gate. No benchmark-kernel implementation or performance measurement is included. Phase 5 process timings, Phase 6 synthetic fixture values, and Nsight smoke counters remain non-performance evidence.

## Environment changes and compatibility

The recorded Fedora kernel changed from `7.3.6-300.fc45.x86_64` to `7.3.8-300.fc45.x86_64`, so all affected smoke and harness checks were rerun. CUDA 13.5/NVCC 13.5.37 packages come from NVIDIA's `fedora44` repository on Fedora 45; NVIDIA driver 620.73.04 packages come from RPM Fusion. Fedora 45 remains a documented non-qualified-OS compatibility choice.

The NVIDIA R610+ profiling capability nodes had reset to root-only access after a driver/kernel reload. The documented regular-user permission procedure was reapplied without reboot or root profiling. A complete Nsight kernel profile—not only `ncu --query-metrics`—then passed at the clean commit. Runtime permission checks remain mandatory after reboot or driver reload.

Exact versions, repository provenance, lock checksum, build settings, compatibility notes, and current benchmark conditions are frozen in the [manifest](../../results/environment/fedora-pre-stream.json). The kernel and all tool versions match the [Fedora environment record](../environments/fedora.md).

## Clean-source readiness checks

### Python and schemas

- All **87 tests** passed with system Python and `.venv` Python.
- The production-schema JUBE run completed one preparation and twelve record workpackages with zero errors.
- Twelve raw records and six summaries passed raw JSONL, raw CSV, summary JSON, summary CSV, ABBA, statistics, and checksum validation.
- The generated fixture manifest recorded `source.dirty: false`.
- Synthetic fixtures correctly remain ineligible for authoritative performance acceptance.

### Kokkos and native CUDA

Commands included configure/build, verbose CTest, and ten repeated fresh-process Kokkos lifecycle runs for each preset.

- `fedora-serial`: Kokkos 5.2.2, Serial-only, all values/reduction correct, CTest 1/1 passed, 10/10 lifecycle repetitions passed.
- `fedora-cuda`: Serial and CUDA backends, `ADA89`, capability 8.9, all values/reduction correct, CTest 2/2 passed, 10/10 lifecycle repetitions passed.

### JUBE smoke workflow

Command:

```bash
.venv/bin/python scripts/jube_smoke.py run \
  --outpath run/phase-6-readiness/jube-smoke
```

Configure, build, and both execute workpackages completed with zero errors. Raw JSON and JUBE CSV validation passed. Both records identify commit `abba7fe3c56a2c6da811f4f369f2f391cb0aa567` and `source.dirty: false`.

### Nsight Compute

Command:

```bash
python3 scripts/profile_cuda_smoke.py \
  --output-dir run/phase-6-readiness/nsight \
  --force-overwrite
```

Regular-user profiling, hardware counters, representative DRAM read/write metrics, report saving, report reopening, and CSV export passed. The profile summary records the same clean commit and `source.dirty: false`. Its tiny cached smoke workload is not a benchmark timing or traffic result.

## Frozen manifest validation

Commands:

```bash
python3 scripts/environment_manifest.py \
  results/environment/fedora-pre-stream.json --frozen
sha256sum -c results/environment/fedora-pre-stream.sha256
```

Both checks passed. The manifest has `manifest_status=frozen` and `source.dirty=false`, and its Python lock checksum matches `requirements/fedora-lock.txt`.

AC power was online. The tuned power profile was balanced and `powerprofilesctl` was unavailable. One unrelated compute application remained active and is explicitly recorded as `other_gpu_workloads: true`; no performance measurement was attempted. This is a recorded condition, not an unresolved tool failure. Future authoritative runs must stop other GPU workloads and capture fresh run-specific conditions.

## Outcome

Native CUDA, Nsight Compute, Kokkos CUDA, Fedora Serial, JUBE, YAML/failure handling, production schemas, environment freeze, and clean-source provenance all pass. No unresolved environment errors remain. The Phase 6 stop gate is complete and **Phase 7 STREAM baseline work is authorized**, subject to the frozen protocol and kernel-specific experiment-card decisions.
