# Project pipeline

This is the working checklist for the project. Complete one kernel at a time and do not tune before its baseline results are validated.

- Current phase: **Phase 7, STREAM Triad**.
- Current work: finish the combined STREAM measurement driver.
- Authoritative results require numerical correctness, a clean commit, a matching environment record, and the rules in [PROTOCOL.md](PROTOCOL.md).

## Phase 0 — Repository foundation

- [x] Establish the CMake, kernel, benchmark, script, and result structure.

## Phase 1 — Kokkos and JUBE foundation

- [x] Pin Kokkos 5.2.2 and JUBE 2.7.1 and validate the initial host tooling.

## Phase 2 — Fedora base and NVIDIA driver

- [x] Install the Fedora build tools, NVIDIA driver, and optional SSH client-to-Fedora workflow.

## Phase 3 — CUDA and Nsight Compute

- [x] Validate native CUDA execution and regular-user hardware-counter collection during initial setup.

## Phase 4 — Kokkos Serial and CUDA

- [x] Validate the Serial and CUDA backends, `ADA89`, numerical execution, and lifecycle behavior.

## Phase 5 — JUBE preparation

- [x] Pin and exercise JUBE; add each real benchmark configuration during its kernel phase.

## Phase 6 — Protocol and environment freeze

- [x] Freeze the common comparison, timing, validation, tuning, profiling, and reporting rules.
- [x] Validate Fedora, driver 620.85.02, NVCC 13.5.79, Nsight Compute 2026.4.1.0, and pinned Kokkos/JUBE tools.
- [x] Clean rebuild both Fedora presets and pass the current correctness, repeated lifecycle, and real-kernel profiling checks.

## Phase 7 — STREAM Triad

Use [the STREAM README](../kernels/stream/README.md) for inputs and commands.

### Baseline

- [x] Freeze FP64 Triad, `alpha = 3.0`, deterministic inputs, sizes, and tolerances.
- [x] Implement equivalent native CUDA and Kokkos one-element-per-iteration baselines.
- [x] Validate `1`, `31`, `257`, `1027`, `2^24`, and `2^26` elements during development.
- [x] Check CUDA errors and Kokkos initialization/finalization in the correctness programs.
- [ ] Keep persistent allocations and all setup, transfers, validation, and reporting outside timed regions in the combined driver.

### Measurements

- [x] Implement 10 warm-up launches per implementation.
- [x] Run five interleaved single-launch pilots per implementation and freeze a common batch launch count.
- [x] Record at least 30 measured batches per implementation in ABBA order.
- [x] Emit the simple raw CSV and run metadata defined in [PROTOCOL.md](PROTOCOL.md).
- [x] Add the real JUBE configuration and reduced reproduction run.
- [x] Generate median, IQR, effective bandwidth, runtime ratio, and `E_Kokkos` tables and plots.
- [ ] Preserve validated baseline raw results and environment/source provenance.

### Tuning and completion

- [ ] Freeze baseline source/results before evaluating at most four variants per implementation.
- [ ] Record each variant's hypothesis, change, correctness, evidence, and decision.
- [ ] Use at most two separate Nsight Compute runs per implementation.
- [ ] Measure the final tuned implementations under the same protocol.
- [ ] Curate results and answer the STREAM research question at both levels.
- [ ] Verify a fresh build and reduced end-to-end JUBE run.

## Phase 8 — Seven-point stencil

- [ ] Freeze out-of-place FP64 coefficients, fixed boundaries, inputs, grids, and tolerances.
- [ ] Implement and validate equivalent flattened contiguous-x baselines.
- [ ] Measure baselines using the common protocol and report MLUP/s.
- [ ] Evaluate mapping, layout, or hierarchical variants within the equal budget.
- [ ] Complete the tuned comparison, analysis, and fresh reproduction run.

## Phase 9 — CSR SpMV

- [ ] Freeze matrix sources, licenses, hashes, FP64 values, 32-bit indices, and vector inputs.
- [ ] Implement and validate one-thread-per-row serial-inner-loop baselines.
- [ ] Cover empty, single-entry, imbalanced, and general rows.
- [ ] Measure per-matrix GFLOP/s using the common protocol.
- [ ] Evaluate mapping or balancing variants within the equal budget and complete the analysis.

## Phase 10 — Instructor reproduction and closure

- [ ] Start from a fresh clone using only the public documentation.
- [ ] Reinstall locked Python dependencies and build pinned Kokkos.
- [ ] Run correctness tests and a reduced JUBE benchmark for every kernel.
- [ ] Regenerate summaries and check them against retained raw data.
- [ ] Produce the final report, state limitations, and assess where a consistent “Kokkos tax” does or does not appear.
