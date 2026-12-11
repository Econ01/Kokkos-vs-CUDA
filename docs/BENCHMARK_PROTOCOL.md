# Benchmarking and reporting protocol

**Status:** Finalized protocol and schema; the pre-STREAM readiness gate passed on 2026-12-11. Each kernel phase must still freeze its own inputs, tolerances, and calibrated launch counts.

## 1. Comparison levels

### Level 1: equivalent baseline

Keep the following equivalent between Kokkos and native CUDA:

- Algorithm and mathematical operations.
- FP64 values and arithmetic.
- Data layout and input datasets.
- Domain decomposition and iteration mapping.
- Compiler family, optimization level, and GPU architecture target.
- Numerical validation requirements.
- Timing boundaries and synchronization methodology.

Do not use fast-math or model-specific cleverness in only one baseline.

### Level 2: tuned implementations

Before tuning each kernel, freeze:

- Maximum evaluated optimization variants per implementation, per kernel: **`N = 4`** beyond baseline.
- Maximum Nsight Compute profiling runs per implementation, per kernel: **`P = 2`**.
- The primary selection metric and acceptance criteria.

Both implementations receive the same `N` and `P` for each kernel. Every evaluated optimization source or configuration counts toward `N`, including rejected variants. Selecting an already evaluated variant as final does not create another variant. One `ncu` invocation counts as one profiling run regardless of its metric count or internal replay passes. Record accepted and rejected variants. A variant includes a documented hypothesis, source change, correctness evidence, measurement evidence, and decision. Phase 3 profiler smoke validation does not consume a kernel's profiling budget.

## 2. Builds and source state

- Use Release builds, C++20, and `sm_89` on the RTX 4080 Laptop GPU.
- Use the same host-compiler family and NVCC host-compiler selection for both implementations.
- Export and preserve relevant entries from `compile_commands.json` when flag questions arise.
- Do not enable fast-math in baselines. Any tuned experiment affecting arithmetic requires separate numerical review.
- Record the full Git commit. Authoritative measurements require a clean, committed source tree; dirty-tree measurements are development-only.
- Use the same Kokkos release and SHA-256 archive checksum on macOS and Fedora.

## 3. Timing boundaries

Exclude from timed kernel regions:

- Allocation and deallocation.
- Initialization and input generation.
- Host-device transfers.
- Numerical validation.
- Result-file output and other host-side reporting.

Use the same C++ `std::chrono::steady_clock` implementation for both programming models. The primary timing sequence for every measured batch is:

1. Synchronize the device with `cudaDeviceSynchronize()` for CUDA or `Kokkos::fence()` for Kokkos.
2. Record the host monotonic start time.
3. Execute the frozen number of kernel launches.
4. Synchronize again with the same model-specific operation.
5. Record the host monotonic stop time and preserve `batch_seconds = stop - start` plus the launch count.

This common host timing includes launch and synchronization overhead consistently and avoids comparing CUDA-event durations with a different Kokkos timer implementation. CUDA events may be collected as optional diagnostics, but not as the primary comparison. The schema identifier for this method is `steady_clock_device_synchronized`.

Derive per-launch seconds only during analysis:

```text
per_launch_seconds = median_batch_seconds / batch_launches
```

The Phase 5 `process_wall_seconds` smoke field has a different scope and is never valid as a production kernel timing.

## 4. Iterations, calibration, and ordering

- Use **10 warm-up launches** per implementation.
- Retain **at least 30 measured batches per implementation** for every configuration. Use an equal, even batch count for the pair.
- Do not profile during timing runs.

### Batch calibration procedure

Actual launch counts can be determined only after a kernel implementation exists. Freeze this procedure in Phase 6, then apply it separately to every baseline or tuned configuration before its authoritative measurement:

1. Complete correctness validation and warm-up.
2. Run five interleaved single-launch pilot batches per implementation. These are development-only and never enter accepted results.
3. Compute `t_cuda` and `t_kokkos` as the median pilot durations in seconds, then set `t_reference = max(t_cuda, t_kokkos)`.
4. Select a common launch count `L = min(10000, max(1, ceil(0.010 / t_reference)))`, targeting approximately 10 ms per batch using the slower implementation. Kernels already at or above the target use `L = 1`.
5. Freeze and record the same `L` for both implementations before measured runs. Record the pilot evidence and any cap activation.
6. Do not recalibrate selectively after seeing accepted results. If calibration changes, rerun both implementations under the revised protocol.

### ABBA ordering

Use `A = Kokkos` and `B = CUDA` in repeated `A B B A` blocks. One block retains two batches per implementation; fifteen blocks provide thirty per implementation. Record for every raw batch:

- `sequence_index`: zero-based position within the run.
- `abba_block = floor(sequence_index / 4)`.
- `abba_position = sequence_index % 4`.

The raw-record validator checks complete ABBA blocks, implementation assignment, sequence order, and equal batch launch counts. Any protocol adjustment after baseline measurement requires both implementations to be rerun under the adjusted protocol.

## 5. Validation

- Validate before accepting performance results.
- Use a host reference and operation-appropriate FP64 tolerances.
- Record tolerances in each kernel's experiment card.
- Treat a failed or missing validation result as a failed benchmark, not as a missing optional field.
- Include small and boundary-focused correctness cases in addition to performance-sized inputs.

Kernel-specific requirements are documented under [kernels/](kernels/).

## 6. Statistics and relative performance

Retain raw measured times and report:

- Median runtime.
- Interquartile range (IQR), computed from inclusive linear quartiles of raw batch durations.
- Minimum and maximum as diagnostic information, not as the sole selection statistic.
- Derived bandwidth, MLUP/s, or GFLOP/s as appropriate.
- Runtime ratio `R = t_Kokkos / t_CUDA`, using the median per-launch durations, and relative Kokkos performance:

\[
E_{\mathrm{Kokkos}} = \frac{t_{\mathrm{CUDA}}}{t_{\mathrm{Kokkos}}}
\]

Thus, values above 1 favor Kokkos, 1 indicates equal runtime, and values below 1 favor native CUDA.

## 7. Kernel metrics

- **STREAM Triad:** effective algorithmic traffic is `24 * N` bytes for FP64 `c[i] = a[i] + alpha * b[i]`. Report effective GB/s separately from profiler-measured traffic.
- **Stencil:** MLUP/s uses the number of interior lattice updates, excluding fixed boundaries.
- **CSR SpMV:** GFLOP/s uses `2 * nnz` operations. Preserve per-matrix results rather than reporting only aggregates.

Document all unit conversions in the analysis code.

## 8. Profiling

- Nsight Compute must collect memory-traffic metrics in the pre-STREAM environment gate.
- Profile separately from timing runs because profiling perturbs execution.
- Apply the same profiling budget to Kokkos and CUDA.
- Save selected reports or exports with the kernel, implementation, variant, input, source commit, and environment manifest identified.
- Do not compare algorithmic byte estimates directly with profiler counters without explaining their different meanings.

## 9. Benchmark-day conditions

Before authoritative runs:

- Connect the laptop to AC power.
- Stop unrelated GPU workloads and avoid interactive use.
- Prevent suspend or screen-lock interruption.
- Record power mode and relevant GPU state.
- Check temperature/clocks before and after runs when available.
- Do not change OS, kernel, driver, toolkit, compiler, dependencies, or source during a result group.

Record unavoidable deviations and mark affected results for review rather than silently accepting them.

## 10. Output and retention

The production output schema is versioned in [BENCHMARK_SCHEMA.md](BENCHMARK_SCHEMA.md) and tested through JUBE with synthetic `record_type=fixture` data. Raw batch JSONL and JUBE CSV retain measurements; summary JSON and CSV retain statistics and derived metrics. The Phase 5 smoke JSON/CSV schema remains a harness fixture: its `process_wall_seconds` field measures a whole smoke process and is never a substitute for raw kernel timings or a project performance result. Every final benchmark record must identify at least:

- Schema version, kernel, implementation, comparison level, and variant.
- Problem size or dataset, precision, iteration and batch counts.
- Raw timing values and units.
- Validation status and tolerance.
- Derived metrics.
- Git commit and environment-manifest checksum.

Track compact raw measurements, summary CSV files, plots, environment manifests, and selected profiler exports in `results/`. Exclude binaries and disposable JUBE sandboxes. JUBE result tables supplement rather than replace the raw timing data.

Each accepted result group uses this layout:

```text
results/<kernel>/<run-id>/
  environment.json
  raw/             Compact raw timing data
  summary/         Summary CSV tables
  plots/           Reproducible plots
  profiles/        Selected Nsight Compute reports or exports
  README.md        Commands, source revision, deviations, and artifact checksums
```

The per-run README records commands, source revision, deviations, and artifact checksums. Every result group identifies its Git commit and environment-manifest checksum. Dirty-tree or failed-validation runs are development-only and are not published as authoritative results.

## 11. Completion criteria for every kernel

A kernel is complete only when:

- Baseline and tuned implementations pass correctness tests.
- Baseline and tuned raw results are preserved.
- Summary tables and plots are reproducible.
- Equal tuning budgets and all deviations are documented.
- README and the kernel experiment card link to instructions and evidence.
- A fresh build passes correctness tests and a reduced end-to-end JUBE run.
