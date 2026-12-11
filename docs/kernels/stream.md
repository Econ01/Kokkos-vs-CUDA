# STREAM Triad experiment card

**Status:** Equivalent native CUDA and Kokkos baselines are implemented and correctness-tested. The combined baseline measurement driver is under development; no performance measurement has been accepted. The intentional Phase 7 CUDA update still requires complete environment revalidation.

## Research role

STREAM is the regular, streaming, memory-bound starting point. It establishes whether Kokkos and native CUDA behave similarly when the access pattern is simple and regular.

## Experiment definition

| Field | Frozen value |
| --- | --- |
| Operation | `c[i] = a[i] + alpha * b[i]` |
| Precision | FP64 values and arithmetic |
| Alpha | `3.0` |
| Input initialization | `a[i] = 1.0 + (i % 13) / 13.0`; `b[i] = 2.0 + (i % 7) / 7.0`; initial `c[i] = -1.0` |
| Correctness sizes | `1`, `31`, `257`, and `1027` |
| Performance sizes | `2^24` and `2^26` elements; larger than cache with safe headroom in 12 GB VRAM |
| Warm-up | 10 launches per implementation |
| Measured iterations | At least 30 measured batches per implementation, with a common calibrated batch launch count |
| Validation tolerance | `atol = 1e-12` and `rtol = 1e-12` |
| Level 2 variant budget `N` | **4** evaluated variants beyond baseline per implementation |
| Level 2 profiling budget `P` | **2** Nsight Compute runs per implementation |

The input recipe is deterministic and shared by both implementations through `kernels/stream/stream_host.hpp`. Integer remainders are converted to FP64 before division.

## Level 1 baseline

- One native CUDA thread or one Kokkos iteration per element.
- GPU-resident arrays larger than cache.
- Equivalent contiguous memory layout and iteration mapping.
- Identical input values and arithmetic.
- No fast-math or model-specific launch cleverness.
- Allocation, initialization, transfers, and validation outside timed regions.

The native CUDA kernel uses 256 threads per block and guards excess threads with `i < n`. The Kokkos implementation uses a one-dimensional `parallel_for` over exactly `n` iterations. Kokkos Serial builds provide an additional host-only correctness check and are not part of the GPU performance comparison.

## Validation

Both implementations use a host reference with identical inputs and check every output element using:

```text
|actual - expected| <= atol + rtol * |expected|
```

A failed or missing validation rejects the associated benchmark. A NaN result fails this comparison.

Correctness evidence covers small, odd-sized, and performance-sized arrays, CUDA runtime and launch checks, and Kokkos initialization/finalization. See [Phase 7 STREAM baseline correctness and environment transition](../validation/phase-7-stream-baseline.md). Performance-sized checks predate the intentional CUDA update and must be repeated before authoritative measurement.

## Measurements

The combined `stream_baseline_benchmark` target currently verifies only that native CUDA and Kokkos CUDA can initialize, select the intended device, and finalize in one process. It does not yet produce timings.

The completed driver must implement the frozen warm-up, pilot calibration, common batch launch count, ABBA ordering, raw JSONL output, and provenance requirements. Planned measurements are:

- Raw batch and per-launch timing data.
- Median runtime and IQR.
- Runtime ratio and `E_Kokkos`.
- Effective bandwidth in GB/s using `24 * N` algorithmic bytes per Triad.
- Selected Nsight Compute memory-traffic measurements during separate profiling runs.

## Correctness reproduction

Configure and build the baseline correctness targets on Fedora:

```bash
cmake --preset fedora-serial
cmake --preset fedora-cuda
cmake --build --preset fedora-serial --target stream_kokkos_baseline
cmake --build --preset fedora-cuda \
  --target stream_cuda_baseline stream_kokkos_baseline
```

Run the registered small-input correctness tests:

```bash
ctest --preset fedora-serial --output-on-failure
ctest --preset fedora-cuda --output-on-failure
```

The combined driver skeleton can be built and run with:

```bash
cmake --build --preset fedora-cuda --target stream_baseline_benchmark
./build/fedora-cuda/kernels/stream/stream_baseline_benchmark
```

The driver command is a lifecycle check only, not a benchmark invocation. Durable commands for performance-sized correctness and authoritative measurement will be added with the completed benchmark driver.

## Level 2 variant log

`N = 4` and `P = 2` are frozen before tuning. No variant has been evaluated.

| Variant | Model | Hypothesis and change | Correctness | Timing/profile evidence | Decision |
| --- | --- | --- | --- | --- | --- |
| _Not started_ | | | | | |

## Results and reproduction

- Baseline correctness instructions: available above.
- Baseline timing instructions: not yet available.
- Tuned instructions: not yet available.
- Raw performance results: not yet available.
- Summary and plots: not yet available.
- Updated environment manifest: pending driver recovery and complete revalidation.
- Final STREAM conclusion: not yet available.
