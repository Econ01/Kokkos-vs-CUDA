# Benchmark protocol

This protocol applies to every kernel. It was simplified before any performance results were accepted; the old smoke-only schemas and validators are not production formats.

## Equivalent baselines and tuning

Keep the algorithm, FP64 arithmetic, data layout, inputs, iteration mapping, compiler family, Release optimization, and `sm_89` target equivalent. Do not use fast-math or model-specific cleverness in only one baseline.

Before tuning a kernel, freeze its baseline source and results. Each implementation may evaluate at most **4 optimization variants** and use at most **2 Nsight Compute runs** for that kernel's tuned work. Record every variant, including rejected ones, with its hypothesis, source change, correctness evidence, measurement evidence, and decision.

## Validation

Use identical deterministic or frozen inputs and an independent host reference. Check every output element using the kernel's frozen absolute and relative tolerances:

```text
|actual - expected| <= atol + rtol * |expected|
```

Failed, missing, or NaN validation rejects the run. Include small and boundary-focused cases as well as performance-sized inputs. Allocation, initialization, transfers, reference computation, and validation are never timed.

## Timing

Use `std::chrono::steady_clock` for both models. For every measured batch:

1. Synchronize with `cudaDeviceSynchronize()` or `Kokkos::fence()`.
2. Record the start time.
3. Execute the frozen number of kernel launches.
4. Synchronize again with the same model-specific operation.
5. Record the stop time and retain `batch_seconds` and `batch_launches`.

Run **10 warm-up launches per implementation** before pilots or measurements. Do not profile during timing runs.

### Batch calibration

After correctness and warm-up, run five interleaved single-launch pilot batches per implementation. Pilots are development data only.

Let `t_reference` be the slower implementation's median pilot duration and choose:

```text
L = min(10000, max(1, ceil(0.010 / t_reference)))
```

This targets approximately 10 ms per batch. Freeze and record the same `L` for both implementations for that configuration. Never recalibrate selectively after seeing accepted results; any recalibration requires both implementations to be rerun.

### ABBA ordering

Use `A = Kokkos` and `B = CUDA` in repeated `A B B A` blocks. Retain at least **30 measured batches per implementation** for every configuration, with an equal even count for the pair. Fifteen complete blocks provide 30 batches per implementation.

`sequence_index` is contiguous and zero-based within each `variant_id`/`input_id` configuration. The analyzer derives `abba_block = sequence_index / 4` and checks that positions 0/3 are Kokkos and positions 1/2 are CUDA.

## Statistics and metrics

Retain every accepted raw batch and report:

- Median and inclusive-linear interquartile range of batch durations.
- Minimum and maximum as diagnostics.
- `per_launch_seconds = median_batch_seconds / batch_launches`.
- Runtime ratio `R = t_Kokkos / t_CUDA` from median per-launch durations.
- Relative performance `E_Kokkos = t_CUDA / t_Kokkos`; values above 1 favor Kokkos.

Kernel metrics are:

- **STREAM:** effective GB/s = `24 * N / per_launch_seconds / 1e9`.
- **Stencil:** MLUP/s from actual interior updates, excluding fixed boundaries.
- **SpMV:** GFLOP/s = `2 * nnz / per_launch_seconds / 1e9`, retained per matrix.

Document unit conversions in the analysis code. Do not equate algorithmic byte estimates with profiler-reported physical traffic.

## Output format

Each result group uses:

```text
results/<kernel>/<run-id>/
  metadata.json
  batches.csv
  summary.csv
  plots/
  profiles/
  README.md
```

`batches.csv` contains only raw measurements:

```text
variant_id,input_id,sequence_index,implementation,batch_launches,batch_seconds
```

`implementation` is `kokkos` or `cuda`; durations are positive finite seconds. Baselines use `variant_id=baseline`.

`metadata.json` records the run ID, kernel, comparison level, precision, input recipe or dataset hashes, validation status and tolerances, warm-up count, timing method, full Git commit, clean-source state, environment-manifest path and SHA-256, and any protocol deviations.

Analysis generates `summary.csv`; it must not invent or overwrite raw records. JUBE result tables supplement these files rather than replacing them. Each run README records exact commands and deviations. Disposable JUBE work directories, binaries, and large binary profiler reports remain under ignored `run/` or `build/` paths.

## Authoritative conditions

Before accepting measurements:

- Resolve all environment errors and validate the current tools.
- Use a clean, committed source tree and a matching immutable environment manifest.
- Connect AC power, stop unrelated GPU workloads, and prevent suspend interruptions.
- Record power mode and relevant clocks, temperature, and GPU state.
- Do not change source or environment within a result group.

Dirty-tree or failed-validation runs are development-only. Profiling is separate from timing and is never accepted as benchmark timing evidence.
