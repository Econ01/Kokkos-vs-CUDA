# Phase 7 STREAM baseline correctness and environment transition

**Date:** 2026-12-11<br>
**CUDA correctness checkpoint:** `7ffeb50` (`feat(stream): add native CUDA Triad correctness baseline`)<br>
**Kokkos correctness checkpoint:** `959d2fa` (`feat(stream): add Kokkos Triad correctness baseline`)<br>
**Scope:** Equivalent baseline correctness, initial combined-driver lifecycle validation, and intentional CUDA environment transition

## Frozen STREAM experiment settings

The Level 1 experiment now fixes:

- Operation: `c[i] = a[i] + alpha * b[i]` with FP64 values and arithmetic.
- Scalar: `alpha = 3.0`.
- Inputs: `a[i] = 1.0 + (i % 13) / 13.0` and `b[i] = 2.0 + (i % 7) / 7.0` using FP64 conversion and division.
- Initial output: `c[i] = -1.0`.
- Correctness sizes: `1`, `31`, `257`, and `1027`.
- Performance sizes: `2^24 = 16,777,216` and `2^26 = 67,108,864` elements.
- Validation: every element must satisfy `|actual - expected| <= 1e-12 + 1e-12 * |expected|` against the shared host reference.
- Mapping: one native CUDA thread or one Kokkos iteration per element, with equivalent contiguous arrays and arithmetic.

The shared implementation of initialization, host-reference computation, and validation is `kernels/stream/stream_host.hpp`.

## Baseline correctness evidence

The native CUDA and Kokkos programs both passed the four small correctness sizes. Kokkos passed with both the Serial and CUDA backends. Native CUDA and Kokkos CUDA also both passed full host-reference validation at `2^24` and `2^26` elements.

The performance-sized checks were development runs completed before the intentional CUDA update described below. They must be repeated under the updated environment before authoritative measurement.

Post-update development checks reported:

- `ctest --preset fedora-serial --output-on-failure`: **2/2 passed**.
- `ctest --preset fedora-cuda --output-on-failure`: **4/4 passed**.
- The registered CUDA and Kokkos STREAM correctness tests covered the four small sizes.
- The combined `stream_baseline_benchmark` executable built with NVCC 13.5.79, initialized native CUDA and Kokkos CUDA in one process, selected the RTX 4080/`ADA89`, finalized Kokkos, and exited successfully.

The combined driver currently validates only joint lifecycle behavior. It does not yet allocate benchmark arrays, execute warm-up or pilot procedures, time ABBA batches, or emit production result records.

All STREAM checks in this checkpoint are development-only correctness evidence. CTest process durations and whole-program wall times are not kernel performance measurements. No authoritative result group exists.

## Intentional CUDA environment update

The pre-STREAM freeze recorded NVCC 13.5.37 and Nsight Compute 2026.4.0.0 build 39012641. The owner then intentionally updated the CUDA environment during Phase 7. The updated tools currently report:

- NVCC **13.5.79**.
- Nsight Compute **2026.4.1.0**, build **39427039**.
- Kokkos remains pinned at 5.2.2 with the same archive checksum and `ADA89` target.
- The host compiler remains GNU 16.2.1 and the kernel remains `7.3.8-300.fc45.x86_64`.

During documentation capture, `nvidia-smi` failed with `Failed to initialize NVML: Driver/library version mismatch` and reported NVML library version `620.85`. The frozen manifest records driver 620.73.04. The loaded-driver/userspace state must be reconciled before further environment validation or authoritative GPU work.

The original `results/environment/fedora-pre-stream.json` remains immutable historical evidence. It does not describe the updated NVCC/Nsight stack and must not be referenced by new measurements using those tools. A new manifest will be captured only after the driver state is healthy and revalidation completes at a clean source revision.

## Remaining environment gate

Before authoritative STREAM measurements:

- Resolve the NVIDIA loaded-driver/userspace mismatch and confirm normal `nvidia-smi` operation.
- Clean rebuild the affected Serial and CUDA targets so no objects from different NVCC builds are mixed.
- Repeat the complete Serial/CUDA smoke and STREAM correctness suites.
- Repeat ten fresh-process Kokkos lifecycle runs for each Fedora preset.
- Repeat performance-sized STREAM correctness under the updated environment.
- Revalidate the JUBE end-to-end smoke workflow and production-schema fixtures.
- Revalidate regular-user Nsight Compute counter collection and report export after the driver state changes.
- Record exact package provenance, create a new environment manifest, and link its validation evidence.

## Outcome

The equivalent native CUDA and Kokkos STREAM baselines have a validated correctness foundation, and the combined measurement driver has started. **No baseline timing, tuning, profiling result, or cross-model performance conclusion has been accepted.** Phase 7 remains in progress, and the intentional environment update is pending complete revalidation.
