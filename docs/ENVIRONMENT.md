# Environment

Fedora 45 is the only build, correctness, profiling, and benchmark target. macOS can act as an SSH client through [the remote utility](REMOTE.md), but has no CMake preset and supplies no results.

## Validated toolchain

Validated on **2026-12-14** with clean Fedora Serial/CUDA builds, STREAM correctness checks, repeated Kokkos lifecycle runs, and a real CUDA Triad Nsight Compute profile.

| Component | Current value |
| --- | --- |
| OS and kernel | Fedora 45; `7.3.8-300.fc45.x86_64` |
| GPU | RTX 4080 Laptop; 12282 MiB; capability 8.9 (`sm_89`) |
| NVIDIA driver | 620.85.02 |
| Host compiler | GNU GCC/G++ 16.2.1 |
| CMake / Ninja | 4.3.0 / 1.13.2 |
| NVCC | 13.5.79 |
| Nsight Compute | 2026.4.1.0 build 39427039 |
| Kokkos | 5.2.2; pinned archive and SHA-256 in `cmake/Kokkos.cmake` |
| CUDA compilation | CMake CUDA language with NVCC, not `nvcc_wrapper` |
| Python / JUBE | 3.15.2 / 2.7.1; exact dependencies in `requirements/fedora-lock.txt` |
| Plotting | Plotform 0.1.0 with Matplotlib 3.11.2 |
| Build | Release, C++20, `sm_89`, no baseline fast-math |

CUDA packages use NVIDIA's `fedora44` repository on Fedora 45, and driver packages come from RPM Fusion. Fedora 45 is not an NVIDIA-qualified OS for this stack; this is a declared compatibility choice.

## Version policy

- Keep exact tool versions and the Python lock file with the project.
- Avoid OS, kernel, driver, CUDA, Kokkos, JUBE, and Python updates during a result group.
- After an intentional update, rebuild and recheck the affected workflows and update this record.
- Each accepted run records its source commit, environment details or manifest hash, and benchmark conditions as described in [the protocol](PROTOCOL.md).
- Keep machine-specific paths, credentials, and SSH details out of tracked files.

The original pre-STREAM manifest is retained as historical evidence under `results/environment/`; current development uses the versions above.
