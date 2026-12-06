# From STREAM to SpMV: Kokkos vs. native CUDA

This project compares Kokkos and native CUDA implementations of STREAM Triad, a 3D seven-point stencil, and CSR SpMV. Each kernel has an equivalent baseline level and a separately tuned level with a documented, equal variant budget.

**Research question:** How much native-CUDA performance does Kokkos retain before and after both versions are tuned?

## Project progress

<!-- PROGRESS_DASHBOARD:START -->
**Current focus:** Phase 4 — Kokkos Serial and CUDA<br>
**Next milestone:** Validate Kokkos Serial and CUDA builds, execution, and the sm_89 architecture.
[![Project pipeline progress: Phase 4 — Kokkos Serial and CUDA is in progress](docs/assets/project-progress.svg)](docs/PIPELINE.md)


**Status legend:** ✅ Complete · 🔄 In progress · ⬜ Not started · 🔒 Blocked · ⚠️ Needs attention
### Environment readiness

| Phase | Milestone | Status | Evidence or next step |
| --- | --- | --- | --- |
| 0 | Repository foundation | ✅ Complete | [Validation evidence](docs/validation/phase-0.md) |
| 1 | macOS host environment | ✅ Complete | [Kokkos evidence](docs/validation/phase-1-kokkos.md) and [JUBE evidence](docs/validation/phase-1-jube.md) |
| 2 | Fedora base and NVIDIA driver | ✅ Complete | Fedora post-install setup |
| 3 | CUDA and Nsight Compute | ✅ Complete | [CUDA evidence](docs/validation/phase-3-cuda.md) and [Nsight Compute evidence](docs/validation/phase-3-nsight-compute.md) |
| 4 | Kokkos Serial and CUDA | 🔄 In progress | Kokkos architecture validation |
| 5 | JUBE workflow | ⬜ Not started | End-to-end dummy benchmark |
| 6 | Pre-STREAM readiness gate | 🔒 Blocked | [Requires Phases 1–5](docs/PIPELINE.md#pre-stream-readiness-gate) |

### Kernel progress

| Kernel | Baseline | Tuned | Analysis | Overall status |
| --- | --- | --- | --- | --- |
| STREAM Triad | 🔒 | 🔒 | 🔒 | Blocked by readiness gate |
| Seven-point stencil | ⬜ | ⬜ | ⬜ | Not started; follows STREAM |
| CSR SpMV | ⬜ | ⬜ | ⬜ | Not started; follows stencil |

**Final instructor reproduction:** ⬜ Not started<br>
**Final cross-kernel analysis:** ⬜ Not started
<!-- PROGRESS_DASHBOARD:END -->

The authoritative checklist is [docs/PIPELINE.md](docs/PIPELINE.md). No benchmark-kernel implementation begins until its pre-STREAM gate passes.

## Execution model

| System | Role |
| --- | --- |
| Fedora 45 laptop | Primary development, authoritative CUDA/Kokkos builds, Nsight Compute profiling, JUBE benchmarks, and performance results |
| M4 MacBook Air | Secondary host-only development, Kokkos Serial correctness smoke tests, and JUBE smoke tests only |
| RTX 4080 Laptop GPU | 12 GB VRAM, compute capability 8.9 (`sm_89`) |

Development runs directly on Fedora. When working from macOS, the machines synchronize through Git and key-based SSH. macOS timings never enter GPU comparison tables.

## Build scaffold

Requirements are CMake 3.25 or newer, Ninja, and a C++20 compiler. The `macos-serial` preset downloads the pinned Kokkos 5.2.2 release through `FetchContent` and builds its Serial smoke test.

```bash
cmake --preset macos-serial
cmake --build --preset macos-serial
ctest --preset macos-serial
```

Available preset names are `macos-serial`, `fedora-serial`, and `fedora-cuda`. The CUDA preset configures Kokkos for Ada 89 but remains unvalidated until the Fedora environment phases. No benchmark-kernel targets are present. Machine-specific overrides use an untracked `CMakeUserPresets.json`.

## Documentation

- [Detailed project pipeline](docs/PIPELINE.md)
- [Phase 0 validation evidence](docs/validation/phase-0.md)
- [Environment and version policy](docs/ENVIRONMENT.md)
- [Benchmarking and reporting protocol](docs/BENCHMARK_PROTOCOL.md)
- [Nsight Compute profiling](docs/PROFILING.md)
- [Fedora remote development](docs/REMOTE.md)
- Kernel experiment cards:
  - [STREAM Triad](docs/kernels/stream.md)
  - [Seven-point stencil](docs/kernels/stencil.md)
  - [CSR SpMV](docs/kernels/spmv.md)
