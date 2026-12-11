# From STREAM to SpMV: Kokkos vs. native CUDA

This project compares Kokkos and native CUDA implementations of STREAM Triad, a 3D seven-point stencil, and CSR SpMV. Each kernel has an equivalent baseline level and a separately tuned level with a documented, equal variant budget.

**Research question:** How much native-CUDA performance does Kokkos retain before and after both versions are tuned?

## Project progress

<!-- PROGRESS_DASHBOARD:START -->
**Current focus:** Phase 7 — STREAM Triad<br>
**Next milestone:** Implement and validate the combined STREAM baseline measurement driver.
[![Project pipeline progress: Phase 7 — STREAM Triad is in progress](docs/assets/project-progress.svg)](docs/PIPELINE.md)


**Status legend:** ✅ Complete · 🔄 In progress · ⬜ Not started · 🔒 Blocked · ⚠️ Needs attention
### Environment readiness

| Phase | Milestone | Status | Evidence or next step |
| --- | --- | --- | --- |
| 0 | Repository foundation | ✅ Complete | [Validation evidence](docs/validation/phase-0.md) |
| 1 | macOS host environment | ✅ Complete | [Kokkos evidence](docs/validation/phase-1-kokkos.md) and [JUBE evidence](docs/validation/phase-1-jube.md) |
| 2 | Fedora base and NVIDIA driver | ✅ Complete | Fedora post-install setup |
| 3 | CUDA and Nsight Compute | ✅ Complete | [CUDA evidence](docs/validation/phase-3-cuda.md) and [Nsight Compute evidence](docs/validation/phase-3-nsight-compute.md) |
| 4 | Kokkos Serial and CUDA | ✅ Complete | [Serial and CUDA validation](docs/validation/phase-4-kokkos.md) |
| 5 | JUBE workflow | ✅ Complete | [End-to-end smoke workflow](docs/validation/phase-5-jube.md) |
| 6 | Pre-STREAM readiness gate | ✅ Complete | [Frozen environment and readiness](docs/validation/phase-6-readiness.md) |

### Kernel progress

| Kernel | Baseline | Tuned | Analysis | Overall status |
| --- | --- | --- | --- | --- |
| STREAM Triad | 🔄 | ⬜ | ⬜ | Equivalent baselines are correctness-tested; combined measurement driver in progress |
| Seven-point stencil | ⬜ | ⬜ | ⬜ | Not started; follows STREAM |
| CSR SpMV | ⬜ | ⬜ | ⬜ | Not started; follows stencil |

**Final instructor reproduction:** ⬜ Not started<br>
**Final cross-kernel analysis:** ⬜ Not started
<!-- PROGRESS_DASHBOARD:END -->

The authoritative checklist is [docs/PIPELINE.md](docs/PIPELINE.md). No benchmark-kernel implementation begins until its pre-STREAM gate passes.

> **Current environment caveat:** The intentional update to NVCC 13.5.79 and Nsight Compute 2026.4.1.0 is under revalidation, and an NVIDIA loaded-driver/userspace mismatch must be resolved. The original pre-STREAM manifest is historical evidence only for its recorded toolchain. Do not begin authoritative measurements until the [Phase 7 environment-transition checks](docs/validation/phase-7-stream-baseline.md) pass and a new manifest is captured.

## Execution model

| System | Role |
| --- | --- |
| Fedora 45 laptop | Primary development, authoritative CUDA/Kokkos builds, Nsight Compute profiling, JUBE benchmarks, and performance results |
| M4 MacBook Air | Secondary host-only development, Kokkos Serial correctness smoke tests, and JUBE smoke tests only |
| RTX 4080 Laptop GPU | 12 GB VRAM, compute capability 8.9 (`sm_89`) |

Development runs directly on Fedora. When working from macOS, the machines synchronize through Git and key-based SSH. macOS timings never enter GPU comparison tables.

## Build scaffold

Requirements are CMake 3.25 or newer, Ninja, and a C++20 compiler. Every preset uses the pinned Kokkos 5.2.2 release through `FetchContent`; the Serial presets build the host-only smoke test, while `fedora-cuda` builds Kokkos Serial/CUDA and native CUDA smoke tests.

```bash
cmake --preset macos-serial
cmake --build --preset macos-serial
ctest --preset macos-serial
```

Available preset names are `macos-serial`, `fedora-serial`, and `fedora-cuda`. The Fedora presets are validated for their respective smoke configurations; Fedora CUDA uses CMake's CUDA language support with NVCC and targets Ada 89. Phase 7 adds the `stream_cuda_baseline` and `stream_kokkos_baseline` correctness targets plus the `stream_baseline_benchmark` combined-driver target under development. The driver currently checks joint CUDA/Kokkos lifecycle behavior only and produces no performance results. Machine-specific overrides use an untracked `CMakeUserPresets.json`.

Build and run the STREAM small-input correctness targets with:

```bash
cmake --build --preset fedora-cuda \
  --target stream_cuda_baseline stream_kokkos_baseline
ctest --preset fedora-cuda --output-on-failure
```

The frozen inputs, tolerances, correctness evidence, and current environment-transition caveats are documented in the [STREAM experiment card](docs/kernels/stream.md).

## Documentation

- [Detailed project pipeline](docs/PIPELINE.md)
- [Phase 0 validation evidence](docs/validation/phase-0.md)
- [Environment and version policy](docs/ENVIRONMENT.md)
- [Benchmarking and reporting protocol](docs/BENCHMARK_PROTOCOL.md)
- [Benchmark output schema](docs/BENCHMARK_SCHEMA.md)
- [Nsight Compute profiling](docs/PROFILING.md)
- [JUBE smoke workflow](benchmarks/jube/README.md)
- [Fedora remote development](docs/REMOTE.md)
- Kernel experiment cards:
  - [STREAM Triad](docs/kernels/stream.md)
  - [Seven-point stencil](docs/kernels/stencil.md)
  - [CSR SpMV](docs/kernels/spmv.md)
