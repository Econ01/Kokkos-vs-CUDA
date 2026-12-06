# Phase 4 Kokkos Serial and CUDA validation evidence

**Date:** 2026-12-06<br>
**Source commit:** `398b47290f08c7f0a54963178bb9ff5b72b2a851`<br>
**Source state:** clean during all configure, build, and test commands<br>
**Target:** `kokkos_smoke`<br>
**Build presets:** `fedora-serial`, `fedora-cuda`

## Scope

This phase validates the pinned Kokkos source, separate Serial and CUDA builds, execution backends, Ada 89 targeting, numerical correctness, and initialization/finalization stability. It is not a performance benchmark.

## Kokkos source identity and macOS evidence

Both systems use the following pinned source through [CMake FetchContent](../../cmake/Kokkos.cmake):

- Version: 5.2.2
- Archive: https://github.com/kokkos/kokkos/releases/download/5.2.2/kokkos-5.2.2.tar.gz
- SHA-256: `d6557aaef39302282a15f9c770433d1fcdf4e961dfd6d9ed726b9d0d0f546b9f`

The downloaded Fedora archive was checked directly:

```bash
sha256sum build/fedora-cuda/_deps/kokkos-subbuild/kokkos-populate-prefix/src/kokkos-5.2.2.tar.gz
```

The computed hash matched the pinned value and the [macOS environment record](../environments/macos.md). CMake also enforces this value through `URL_HASH` whenever it downloads the archive.

The Phase 4 run deliberately reuses the [Phase 1 macOS Serial evidence](phase-1-kokkos.md). `cmake/Kokkos.cmake` and `smoke/kokkos_smoke.cpp` were both introduced by commit `b7e0cfa` and have no later changes in their file histories. Thus the macOS evidence covers the same pinned archive, checksum, and smoke source used here; no new macOS run was required.

## Compilation method

The Fedora CUDA build uses CMake's native CUDA language support:

```cmake
Kokkos_ENABLE_COMPILE_AS_CMAKE_LANGUAGE=ON
```

The [smoke target](../../smoke/CMakeLists.txt) marks `kokkos_smoke.cpp` as CUDA when CUDA is enabled. This selects NVCC directly rather than `nvcc_wrapper`. This method is now fixed for subsequent Kokkos CUDA comparisons unless an environment change is explicitly documented and validated.

The compile commands and CMake caches were checked programmatically. Both builds use C++20, Release flags `-O3 -DNDEBUG`, and no fast-math option. The CUDA build uses NVCC 13.5.37 with `--generate-code=arch=compute_89,code=[compute_89,sm_89]`; the Serial build uses the host GNU compiler and has no CUDA architecture flag.

| Preset | Host/compiler | Kokkos backends | GPU architecture |
| --- | --- | --- | --- |
| `fedora-serial` | GNU 16.2.1 | Serial | None |
| `fedora-cuda` | NVCC 13.5.37 with GNU 16.2.1 host compiler | Serial and CUDA | `ADA89`, `sm_89` |

The complete tool versions are recorded in the [Fedora environment record](../environments/fedora.md).

## Fedora Serial

Commands:

```bash
cmake --preset fedora-serial
cmake --build --preset fedora-serial
./build/fedora-serial/smoke/kokkos_smoke
ctest --preset fedora-serial --verbose
```

Results:

- Configuration and build passed with Kokkos 5.2.2 and C++20.
- CMake reported `Kokkos Backends: SERIAL`.
- Runtime output reported `Default Device: Serial`, `GPU architecture: none`, and `KOKKOS_ENABLE_SERIAL: yes`.
- All 257 values matched the host reference.
- The reduction result was `65792`, matching the host reference.
- Initialization, parallel execution, reduction, and finalization passed.
- CTest reported **100% tests passed, 0 tests failed out of 1**.

## Fedora CUDA

Commands:

```bash
cmake --preset fedora-cuda
cmake --build --preset fedora-cuda
./build/fedora-cuda/smoke/kokkos_smoke
ctest --preset fedora-cuda --verbose
```

Results:

- Configuration and build passed with Kokkos 5.2.2 and C++20.
- CMake reported `Kokkos Backends: SERIAL;CUDA` and architecture `ADA89`.
- Runtime output reported `Default Device: Cuda`, `GPU architecture: ADA89`, and `KOKKOS_ENABLE_CUDA: yes`.
- The selected device was the RTX 4080 Laptop GPU with compute capability 8.9.
- All 257 values matched the host reference, and the reduction result was `65792`.
- Initialization, parallel execution, reduction, and finalization passed.
- CTest reported **100% tests passed, 0 tests failed out of 2**, including the native CUDA smoke test.

## Repeated initialization/finalization stability

Kokkos 5.2.2 permits initialization at most once in a process, so the stability check intentionally uses fresh processes rather than attempting to reinitialize a finalized process.

Commands:

```bash
ctest --preset fedora-serial -R '^kokkos_smoke$' --repeat until-fail:10
ctest --preset fedora-cuda -R '^kokkos_smoke$' --repeat until-fail:10
```

Result: **all ten invocations passed for each preset**, with no failure before the repetition limit. Every invocation initialized Kokkos, validated the operation and reduction, finalized Kokkos, and exited successfully.

## Outcome

The pinned source and checksum match across the Phase 1 macOS evidence and Fedora. Separate Fedora Serial and CUDA builds configure, compile, run, report the intended backends and architecture, and validate numerical operations. Repeated fresh-process lifecycle checks are stable. The Phase 4 stop gate therefore passes; no performance measurements were taken.
