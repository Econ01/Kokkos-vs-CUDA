# Fedora development environment

**Validated:** 2026-12-11<br>
**Role:** Primary development system and authoritative environment for CUDA and Kokkos CUDA builds, Nsight Compute profiling, JUBE benchmarks, and performance results.

## System and build tools

| Component | Version |
| --- | --- |
| Fedora | 45 |
| Kernel | `7.3.8-300.fc45.x86_64` |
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
| NVIDIA driver | 620.73.04; RPM Fusion packages |
| CUDA toolkit | 13.5.0 meta-package |
| NVCC | 13.5.37 |
| CUDA repository | NVIDIA `fedora44` repository, used on Fedora 45 as a documented compatibility choice |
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

## Python and JUBE

| Component | Validated value |
| --- | --- |
| Environment | Repository-local `.venv` |
| Python dependency lock | `requirements/fedora-lock.txt` |
| Lock SHA-256 | `277f80c7c48a251b8935f60c40aeba69611a06d78c30da0b42f876ee4d844e41` |
| JUBE | 2.7.1 |
| JUBE source | https://apps.fz-juelich.de/jsc/jube/download.php?version=2.7.1 |
| JUBE source SHA-256 | `fe8b505a8bf224d785df665af134a1e69063d34d1a7214700d8c7325fef9ecfc` |
| PyYAML | 6.0.3 |
| `ruamel.yaml` | 0.19.1 |

The lock file exactly matches `pip freeze`, and `pip check` reports no broken requirements. Functional examples, the end-to-end smoke workflow, deliberate failures, and result-schema checks are recorded in [Phase 5 evidence](../validation/phase-5-jube.md). Usage is documented in [benchmarks/jube/README.md](../../benchmarks/jube/README.md).

## Frozen pre-STREAM environment

The authoritative environment was frozen on 2026-12-11 at clean commit `abba7fe3c56a2c6da811f4f369f2f391cb0aa567` in [results/environment/fedora-pre-stream.json](../../results/environment/fedora-pre-stream.json). Its SHA-256 is `836f143114d43f5a2e157658c530ed28892dae381c23e9aac6407b41c43fcca7`.

The kernel update to 7.3.8 and the revalidated Nsight capability permissions are documented in [Phase 6 readiness evidence](../validation/phase-6-readiness.md). Stop routine OS, kernel, driver, CUDA, Kokkos, JUBE, and Python dependency updates. Any required environment change needs a new immutable manifest and affected smoke-test revalidation.
