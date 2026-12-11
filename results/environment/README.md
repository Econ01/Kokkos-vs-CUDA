# Frozen Fedora environment

`fedora-pre-stream.json` is the authoritative pre-STREAM environment freeze captured at clean source commit `abba7fe3c56a2c6da811f4f369f2f391cb0aa567` on 2026-12-11.

Validate its schema, clean-source status, and lock-file checksum with:

```bash
python3 scripts/environment_manifest.py \
  results/environment/fedora-pre-stream.json --frozen
sha256sum -c results/environment/fedora-pre-stream.sha256
```

Expected manifest SHA-256:

```text
836f143114d43f5a2e157658c530ed28892dae381c23e9aac6407b41c43fcca7
```

The manifest is immutable. OS, kernel, driver, CUDA, Kokkos, JUBE, Python, or dependency changes require a new manifest and affected smoke-test revalidation. Later benchmark source changes require run-specific manifests referencing the same frozen tool environment unless an environment change is explicitly declared.

The capture records actual conditions: AC power was online, the tuned profile was balanced, and one unrelated GPU compute application was active. No performance measurement was taken. These conditions do not authorize a benchmark run. Every authoritative result group must freshly verify AC power, no other GPU workloads, no suspend interruption, clean source, and relevant clocks/temperature/workload observations.

Regular-user Nsight Compute access was revalidated after a runtime permission reset. Recheck the documented NVIDIA capability permissions after every driver reload or reboot before profiling.

## Phase 7 environment transition

The owner intentionally updated the CUDA environment after starting STREAM baseline correctness work. The current tools include NVCC 13.5.79 and Nsight Compute 2026.4.1.0. The frozen manifest above remains valid only as historical evidence for the original pre-STREAM environment and must not accompany measurements produced by the updated tools.

The current NVIDIA loaded-driver/userspace mismatch and pending revalidation are documented in [Phase 7 STREAM baseline and environment-transition evidence](../../docs/validation/phase-7-stream-baseline.md). Resolve that mismatch, repeat all affected checks, and capture a new immutable manifest at a clean source revision before authoritative measurement. No prior performance results require repetition because none have been accepted.
