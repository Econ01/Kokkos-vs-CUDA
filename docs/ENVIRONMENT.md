# Environment and version policy

## Roles

- **Fedora 45:** primary development system and the authoritative environment for CUDA and Kokkos CUDA builds, Nsight Compute profiling, and JUBE performance runs.
- **macOS:** secondary host-only development, Kokkos Serial correctness tests, and JUBE smoke tests. Its timings are never authoritative GPU measurements.
- **Target GPU:** RTX 4080 Laptop GPU with 12 GB VRAM and compute capability 8.9 (`sm_89`).

## Latest, then freeze

During initial setup, select the latest mutually compatible releases. After all pre-STREAM smoke tests pass:

1. Record exact OS, kernel, driver, compiler, CUDA, Kokkos, JUBE, Python, and analysis-package versions.
2. Record source archive URLs and SHA-256 checksums.
3. Stop routine OS, kernel, driver, CUDA, Kokkos, JUBE, and Python dependency updates.
4. Treat every required update as an environment change: document it, rerun all smoke tests, and decide whether prior performance results must be repeated.

The word `latest` must not appear in a frozen manifest in place of an exact version.

## Environment manifest

Every authoritative result group must reference an environment manifest. Store manifests as UTF-8 JSON with the following shape. The example documents fields, not validated values.

```json
{
  "schema_version": 1,
  "manifest_status": "fixture, frozen, or run",
  "captured_at_utc": "YYYY-MM-DDTHH:MM:SSZ",
  "platform": {
    "role": "fedora-cuda",
    "os": "Fedora Linux 45",
    "kernel": "exact kernel release",
    "glibc": "exact glibc version"
  },
  "source": {
    "commit": "full Git commit hash",
    "dirty": false
  },
  "hardware": {
    "gpu": "RTX 4080 Laptop GPU",
    "vram": "value reported by nvidia-smi",
    "compute_capability": "8.9"
  },
  "nvidia": {
    "driver": "exact driver version",
    "cuda_toolkit": "exact toolkit version",
    "nvcc": "exact NVCC version",
    "installation_method": "official repository, compatibility repository, or runfile",
    "repository_distribution": "fedora45, fedora44, or not applicable"
  },
  "toolchain": {
    "host_compiler": "compiler name and exact version",
    "cmake": "exact CMake version",
    "generator": "Ninja",
    "ninja": "exact Ninja version",
    "nvcc_ccbin": "selected host compiler or empty"
  },
  "kokkos": {
    "version": "exact release",
    "archive_url": "official release archive URL",
    "sha256": "archive checksum",
    "backends": ["Serial", "CUDA"],
    "cuda_architecture": "89",
    "cuda_compilation_method": "Kokkos_ENABLE_COMPILE_AS_CMAKE_LANGUAGE=ON with NVCC"
  },
  "python": {
    "version": "exact Python version",
    "jube": "exact JUBE version",
    "lock_file": "relative path to the recorded dependency lock file",
    "lock_sha256": "exact lock-file SHA-256"
  },
  "build": {
    "preset": "fedora-cuda",
    "build_type": "Release",
    "cxx_standard": 20,
    "fast_math": false
  },
  "compatibility": {
    "nvidia_qualified_os": false,
    "notes": ["Describe every unsupported compatibility choice"]
  },
  "benchmark_conditions": {
    "ac_power": true,
    "other_gpu_workloads": false,
    "power_mode": "recorded value",
    "notes": "Relevant clocks, temperature, or background-activity observations"
  }
}
```

### Manifest rules

- Use UTC ISO 8601 timestamps.
- Use relative repository paths for lock files and related evidence.
- Manifests exclude usernames, home-directory paths, IP addresses, SSH aliases, access tokens, and private keys.
- Authoritative measurements require `source.dirty` to be `false`; dirty-tree runs are development-only.
- Record the manifest's SHA-256 checksum alongside the associated result summary and the lock file's SHA-256 inside the manifest.
- Use `manifest_status=frozen` for a clean-source environment freeze, `run` for a result-group capture, and `fixture` only for synthetic tests.
- Validate manifests with `python3 scripts/environment_manifest.py <path>`; add `--frozen` when checking an authoritative environment freeze.
- Manifests are immutable after a run; source or environment changes produce a new manifest.
- `fedora-pre-stream.json` documents the original NVCC 13.5.37/Nsight Compute 2026.4.0.0 environment. It must not be used for results produced by the intentionally updated Phase 7 tools.

## Phase 7 environment transition

An intentional update to NVCC 13.5.79 and Nsight Compute 2026.4.1.0 is under revalidation. Development correctness checks have passed, but the current NVIDIA loaded-driver/userspace mismatch must be resolved and the affected smoke, STREAM correctness, JUBE, and profiling checks must be repeated before authoritative measurements. No accepted performance results from the old environment need to be repeated.

See the [Fedora environment record](environments/fedora.md) and [Phase 7 transition evidence](validation/phase-7-stream-baseline.md). The original pre-STREAM manifest remains historical evidence; a new manifest is required for the updated environment.

## Documentation to complete during setup

- [x] macOS exact tool versions and smoke-test evidence ([record](environments/macos.md)).
- [x] Fedora OS, kernel, driver, CUDA, compiler, and compatibility evidence ([record](environments/fedora.md)).
- [x] Kokkos version, checksum, backend configuration, and architecture evidence ([validation](validation/phase-4-kokkos.md)).
- [x] JUBE source archive, checksum, Python lock file, and validation evidence ([evidence](validation/phase-1-jube.md)).
- [x] Frozen authoritative pre-STREAM manifest for Fedora ([manifest](../results/environment/fedora-pre-stream.json), [validation](validation/phase-6-readiness.md)); the existing macOS record remains optional host-compatibility evidence.
