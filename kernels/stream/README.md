# STREAM Triad

**Status:** Equivalent native CUDA and Kokkos baselines pass development correctness checks. The combined measurement driver is under development; no performance result has been accepted.

## Operation

```text
c[i] = a[i] + alpha * b[i]
```

STREAM is a regular, memory-bound baseline. Each FP64 element reads `a` and `b` and writes `c`, giving `24 * N` algorithmic bytes per launch.

## Frozen experiment

| Field | Value |
| --- | --- |
| Precision / alpha | FP64 / `3.0` |
| Input `a` | `1.0 + (i % 13) / 13.0` |
| Input `b` | `2.0 + (i % 7) / 7.0` |
| Initial `c` | `-1.0` |
| Correctness sizes | `1`, `31`, `257`, `1027` |
| Performance sizes | `2^24`, `2^26` |
| Validation | Every element: `|actual-expected| <= 1e-12 + 1e-12*|expected|` |
| Warm-up / measurement | 10 launches / at least 30 measured batches per implementation |
| Tuning / profiling budget | 4 evaluated variants / 2 Nsight Compute runs per implementation |

`stream_host.hpp` is the single implementation of input generation, host-reference computation, and validation for both models.

## Baseline mapping

- CUDA: one thread per element, 256 threads per block, and an `i < n` guard.
- Kokkos: a one-dimensional `parallel_for` over exactly `n` iterations.
- Both use contiguous arrays, identical inputs, and no fast-math or model-specific optimization.
- Kokkos Serial is a host correctness aid only and is not included in GPU performance tables.

Development validation passed for all correctness sizes with both models and both Kokkos backends. Native CUDA and Kokkos CUDA also passed `2^24` and `2^26`. CTest process durations are not kernel timings.

## Build and test

```bash
cmake --preset fedora-serial
cmake --preset fedora-cuda
cmake --build --preset fedora-serial --target stream_kokkos_baseline
cmake --build --preset fedora-cuda \
  --target stream_cuda_baseline stream_kokkos_baseline
ctest --preset fedora-serial --output-on-failure
ctest --preset fedora-cuda --output-on-failure
```

The combined driver skeleton can be checked with:

```bash
cmake --build --preset fedora-cuda --target stream_baseline_benchmark
./build/fedora-cuda/kernels/stream/stream_baseline_benchmark
```

The combined driver currently checks joint CUDA/Kokkos initialization and finalization only. It does not yet time kernels or write result records.

## Measurement and tuning

The completed driver will implement the warm-up, pilot calibration, ABBA ordering, validation, raw CSV, and metadata rules in [the benchmark protocol](../../docs/PROTOCOL.md). A real JUBE configuration and analysis commands will be added with it.

No tuning variant has been evaluated. For each future variant, record its ID, model, hypothesis, source change, correctness evidence, timing/profile evidence, and accept/reject decision.

## Results

Baseline or tuned performance results, plots, profiles, and conclusions are not yet available. Accepted artifacts will live under `results/stream/<run-id>/` with the exact reproduction commands in that run's README.
