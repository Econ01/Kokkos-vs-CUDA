# Fedora development environment

**Validated:** 2026-12-06<br>
**Role:** Primary development system and authoritative environment for CUDA and Kokkos CUDA builds, Nsight Compute profiling, JUBE benchmarks, and performance results.

## System and build tools

| Component | Version |
| --- | --- |
| Fedora | 45 |
| Kernel | `7.3.6-300.fc45.x86_64` |
| GCC and G++ | 16.2.1 20261029 (Red Hat 16.2.1-3) |
| glibc | 2.44 |
| CMake | 4.3.0 |
| Ninja | 1.13.2 |
| Git | 2.56.1 |
| Python | 3.15.2 |
| SQLite | 3.54.1 |
| OpenSSH | 10.6p1 with OpenSSL 4.0.3 |

## NVIDIA and CUDA

| Component | Validated value |
| --- | --- |
| GPU | NVIDIA GeForce RTX 4080 Laptop GPU |
| GPU memory reported by `nvidia-smi` | 12282 MiB |
| Compute capability | 8.9 (`sm_89`) |
| NVIDIA driver | 620.73.04 |
| CUDA toolkit and NVCC | 13.5.37 |
| NVCC host compiler | GNU 16.2.1; system default with `NVCC_CCBIN` unset |
| Nsight Compute | 2026.4.0.0, build 39012641 |

Regular-user Nsight Compute counter access and the R610+ permission procedure are documented in [PROFILING.md](../PROFILING.md).

## Kokkos

| Field | Validated value |
| --- | --- |
| Version | 5.2.2 |
| Integration | CMake `FetchContent` |
| Archive URL | https://github.com/kokkos/kokkos/releases/download/5.2.2/kokkos-5.2.2.tar.gz |
| SHA-256 | `d6557aaef39302282a15f9c770433d1fcdf4e961dfd6d9ed726b9d0d0f546b9f` |
| Fedora Serial backend | Serial |
| Fedora CUDA backends | Serial and CUDA |
| CUDA compilation method | `Kokkos_ENABLE_COMPILE_AS_CMAKE_LANGUAGE=ON`; CMake CUDA language with NVCC, not `nvcc_wrapper` |
| GPU architecture | `Kokkos_ARCH_ADA89=ON`, CUDA architecture 89 |
| Build type and language | Release, C++20 |

The archive hash matches the official checksum and the [macOS record](macos.md). Backend, architecture, numerical, and repeated lifecycle validation are recorded in [Phase 4 evidence](../validation/phase-4-kokkos.md).

## Project tools

| Component | Version |
| --- | --- |
| JUBE | 2.7.1 |

These versions are recorded during setup but are not yet frozen. Freeze them only after the pre-STREAM readiness requirements pass; any subsequent environment change requires documentation and affected smoke-test revalidation.
