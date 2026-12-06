# Phase 3 Nsight Compute validation evidence

**Date:** 2026-12-06  
**Source commit:** `9b472233ff0531946d9ce8febf86b77a06bef59e`  
**Target:** `cuda_smoke`, kernel `kernel_write`  
**Build preset:** `fedora-cuda`

## Scope

This is an environment and counter-access smoke validation, not a performance benchmark. It checks regular-user Nsight Compute profiling, representative DRAM counters, report saving and reopening, CSV export, and continued numerical correctness. No profiler duration is accepted as benchmark timing evidence.

The recorded working tree was dirty because the profiling automation and documentation were being added. No CUDA source, CMake configuration, or smoke-kernel changes were present. The summary records this state explicitly as `source.dirty: true`.

## Environment

| Component | Validated value |
| --- | --- |
| OS | Fedora Linux 45 |
| Kernel | `7.3.6-300.fc45.x86_64` |
| GPU | NVIDIA GeForce RTX 4080 Laptop GPU, compute capability 8.9 |
| NVIDIA driver | `620.73.04` |
| CUDA toolkit | `13.5` (`nvcc` 13.5.37) |
| Nsight Compute | `2026.4.0.0`, build `39012641` |

## Counter-permission failure and resolution

The initial regular-user query failed:

```bash
ncu --query-metrics
```

Result: `ERR_NVGPUCTRPERM`; `/proc/driver/nvidia/params` reported `RmProfilingAdminOnly: 1`.

The NVIDIA R610+ capabilities method documented in [the profiling guide](../PROFILING.md#hardware-counter-permissions) was applied with sudo. This changed access to the profiling/tracing capability device nodes; Nsight Compute and the smoke executable were not run with sudo. No reboot or display-driver reload was performed.

The following regular-user check subsequently exited with status 0:

```bash
ncu --query-metrics >/dev/null
```

The `profiler-device`, `profiler-context`, and `trace-device` nodes were readable by regular users, and their `DeviceFileModify` values were `0`. These runtime settings can require reapplication after a driver reload or reboot.

## Correctness revalidation

After the environment change, the native smoke executable passed directly and validated all 256 output values. The complete Fedora CUDA smoke suite was also rerun:

```bash
ctest --preset fedora-cuda --verbose
```

Result: **100% tests passed, 0 tests failed out of 2**.

- `kokkos_smoke`: passed; validated 257 values and reduction result `65792`.
- `cuda_smoke`: passed; validated all 256 values.

## Profile and metric collection

Command used for the final retained export:

```bash
python3 scripts/profile_cuda_smoke.py \
  --output-dir results/smoke/phase-3-nsight-compute \
  --force-overwrite
```

The driver selected only one `kernel_write` launch and collected the following metrics:

| Metric | Value | Unit |
| --- | ---: | --- |
| `gpu__time_duration.sum` | 1,824 | ns |
| `dram__bytes_read.sum` | 2,944 | byte |
| `dram__bytes_write.sum` | 0 | byte |

Nsight Compute completed profiling in one pass, and the instrumented application still validated all 256 values. The zero DRAM-write value is valid counter-access evidence for this tiny cached smoke workload, not a claim that the algorithm performs no writes. In particular, the kernel's algorithmic 1,024-byte output and profiler-reported DRAM traffic have different meanings and are not equated here.

## Report reopening and export

The script saved `cuda_smoke.ncu-rep` and successfully reopened it using the equivalent of:

```bash
ncu --import results/smoke/phase-3-nsight-compute/cuda_smoke.ncu-rep \
  --page details --csv --print-metric-name name --print-units base
```

The export exited with status 0 and contained exactly the three requested metrics with numeric values. Binary reports are ignored because they embed absolute local paths. Public evidence consists of sanitized text logs and compact exports:

- [Metric CSV](../../results/smoke/phase-3-nsight-compute/cuda_smoke.csv)
- [Commands, values, source state, and artifact checksums](../../results/smoke/phase-3-nsight-compute/summary.json)
- [Sanitized profile log](../../results/smoke/phase-3-nsight-compute/profile.log)
- [Report-export log](../../results/smoke/phase-3-nsight-compute/export.log)

## Outcome

Regular-user hardware-counter access, representative DRAM read/write metric collection, report saving, report reopening, and CSV export all passed. Profiling remained separate from timing runs. Together with the previously validated native CUDA smoke execution, this completes the Phase 3 stop gate. The optional independent `deviceQuery`-style sample was waived; it was not run and is not required by the gate.
