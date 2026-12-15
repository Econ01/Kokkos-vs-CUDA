# From STREAM to SpMV: Kokkos vs. native CUDA

This project compares Kokkos and native CUDA implementations of STREAM Triad, a 3D seven-point stencil, and CSR SpMV. Each kernel has an equivalent FP64 baseline and a separately tuned level with an equal, documented variant budget.

**Research question:** How much native-CUDA performance does Kokkos retain before and after both versions are tuned?

## Project progress

<!-- PROGRESS_DASHBOARD:START -->
**Current focus:** Phase 7 — STREAM Triad<br>
**Next milestone:** Add isolated JUBE runs and curate the STREAM baseline results.
[![Project pipeline progress: Phase 7 — STREAM Triad is in progress](docs/assets/project-progress.svg)](docs/PIPELINE.md)


**Status legend:** ✅ Complete · 🔄 In progress · ⬜ Not started · 🔒 Blocked · ⚠️ Needs attention
### Environment readiness

| Phase | Milestone | Status | Evidence or next step |
| --- | --- | --- | --- |
| 0 | Repository foundation | ✅ Complete | CMake, kernel, benchmark, script, and result structure |
| 1 | Kokkos and JUBE foundation | ✅ Complete | Pinned Kokkos 5.2.2 and JUBE 2.7.1 |
| 2 | Fedora base and NVIDIA driver | ✅ Complete | [Fedora environment](docs/ENVIRONMENT.md); optional remote client utility retained |
| 3 | CUDA and Nsight Compute | ✅ Complete | Native CUDA execution and hardware counters checked during initial setup |
| 4 | Kokkos Serial and CUDA | ✅ Complete | Serial and CUDA backends target the intended host and ADA89 device |
| 5 | JUBE preparation | ✅ Complete | Pinned JUBE 2.7.1; real benchmark configurations belong to each kernel phase |
| 6 | Protocol and environment freeze | ✅ Complete | Protocol and current Fedora/CUDA environment validated |

### Kernel progress

| Kernel | Baseline | Tuned | Analysis | Overall status |
| --- | --- | --- | --- | --- |
| STREAM Triad | 🔄 | ⬜ | ⬜ | Development baseline measurements and analysis work; JUBE isolation and curated provenance remain |
| Seven-point stencil | ⬜ | ⬜ | ⬜ | Not started; follows STREAM |
| CSR SpMV | ⬜ | ⬜ | ⬜ | Not started; follows stencil |

**Final instructor reproduction:** ⬜ Not started<br>
**Final cross-kernel analysis:** ⬜ Not started
<!-- PROGRESS_DASHBOARD:END -->

The working checklist is [docs/PIPELINE.md](docs/PIPELINE.md).

## Systems

- **Fedora 45 laptop:** the only build, correctness, profiling, and benchmark target.
- **GPU:** RTX 4080 Laptop, 12 GB VRAM, compute capability 8.9 (`sm_89`).
- **macOS:** optional SSH client only. `scripts/remote_fedora.py` can synchronize and operate the Fedora checkout; macOS is not a CMake or benchmark target.

## Build and test

Requirements are CMake 3.25+, Ninja, a C++20 compiler, and the current CUDA toolchain. Kokkos 5.2.2 is pinned through `FetchContent`.

```bash
cmake --preset fedora-cuda
cmake --build --preset fedora-cuda
ctest --preset fedora-cuda --output-on-failure
```

A host-only Kokkos Serial correctness build is also available:

```bash
cmake --preset fedora-serial
cmake --build --preset fedora-serial
ctest --preset fedora-serial --output-on-failure
```

Serial results are correctness evidence only. Its timings are not part of the GPU comparison.

### STREAM targets

- `stream_cuda_baseline`: native CUDA correctness at small and odd sizes.
- `stream_kokkos_baseline`: equivalent Kokkos correctness with Serial or CUDA.
- `stream_baseline_benchmark`: combined CUDA/Kokkos driver under development; currently a lifecycle check only.

The frozen input recipe, tolerances, validation evidence, and target-specific commands are in [kernels/stream/README.md](kernels/stream/README.md). No performance results have been accepted.

## Python and JUBE

Create the Fedora environment from the pinned lock file when needed:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements/fedora-lock.txt
```

JUBE 2.7.1 will run each real benchmark configuration. The old smoke-only JUBE and synthetic-schema workflows were removed; a reduced STREAM workflow is part of the current phase.

## Results

Each accepted run should be small and self-describing:

```text
results/<kernel>/<run-id>/
  metadata.json       Inputs, validation, source, and environment provenance
  batches.csv         Raw measured batch durations
  summary.csv         Reproducible statistics and derived metrics
  plots/              Generated plots
  profiles/           Selected profiler exports
  README.md           Exact commands and any deviations
```

Dirty-tree results, failed validation, and profiler durations are development evidence only. See [the protocol](docs/PROTOCOL.md) for timing, ABBA ordering, tuning budgets, and raw-field definitions.

## Documentation

- [Project pipeline](docs/PIPELINE.md)
- [Benchmark protocol and output format](docs/PROTOCOL.md)
- [Fedora environment](docs/ENVIRONMENT.md)
- [Nsight Compute profiling](docs/PROFILING.md)
- [Optional remote Fedora utility](docs/REMOTE.md)
- [STREAM experiment](kernels/stream/README.md)
