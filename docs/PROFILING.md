# Nsight Compute profiling

Use Fedora for CUDA profiling. Keep profiler runs separate from timing runs: profiling replays kernels and perturbs execution, so profiler output is not benchmark timing evidence.

## CUDA smoke gate

Build and validate the smoke target before profiling it:

```bash
cmake --build --preset fedora-cuda
./build/fedora-cuda/smoke/cuda_smoke
ctest --preset fedora-cuda --output-on-failure
```

Run the minimal profiling gate as a regular user:

```bash
python3 scripts/profile_cuda_smoke.py
```

The default output directory is the ignored `run/nsight-compute/cuda-smoke/` path. The script:

- profiles only one launch of `kernel_write` from `cuda_smoke`;
- collects `gpu__time_duration.sum`, `dram__bytes_read.sum`, and `dram__bytes_write.sum`;
- saves `cuda_smoke.ncu-rep` and the profiler console log;
- reopens the report with `ncu --import` and exports the requested metrics to a compact `cuda_smoke.csv`;
- rejects missing or non-numeric required metrics; and
- records commands, source revision, working-tree state, metric values, and artifact checksums in `summary.json`.

The script intentionally refuses to run as root. A small smoke kernel can report zero DRAM traffic; this still tests counter collection but is not a performance result. Text logs replace the repository's absolute path with `<repository>`. Binary `.ncu-rep` files are untracked because Nsight Compute can embed local paths; retain the compact CSV and JSON exports as public evidence and regenerate the report when needed.

To retain a selected smoke profile as project evidence, choose a new curated directory beneath `results/smoke/`:

```bash
python3 scripts/profile_cuda_smoke.py --output-dir results/smoke/example-profile
```

An existing nonempty output directory is rejected unless `--force-overwrite` is supplied. That option overwrites only the profiler driver's named artifacts and does not clear the directory.

To inspect the saved report manually:

```bash
ncu --import run/nsight-compute/cuda-smoke/cuda_smoke.ncu-rep
```

## Hardware-counter permissions

If `ncu` reports `ERR_NVGPUCTRPERM`, follow [NVIDIA's counter-permission guidance](https://developer.nvidia.com/ERR_NVGPUCTRPERM). Do not use root profiling as a substitute for fixing regular-user access.

For NVIDIA R610 or newer drivers, the following is NVIDIA's documented quick-start procedure for granting all local users profiling and tracing access:

```bash
sudo bash <<'EOF'
set -euo pipefail
for cap in profiler-device profiler-context trace-device; do
    minor=$(awk -v c="$cap" '$1==c{print $2}' /proc/driver/nvidia-caps/sys-minors)
    nvidia-modprobe -f "/proc/driver/nvidia/capabilities/$cap"
    chmod a+r "/dev/nvidia-caps/nvidia-cap$minor"
    echo "DeviceFileModify: 0" > "/proc/driver/nvidia/capabilities/$cap"
done
EOF
```

This changes system-wide device-node permissions. On a shared system, use the per-user or per-group ACL method in NVIDIA's guide instead. These runtime capability settings can be reset by a driver reload or reboot; verify access again afterward. No reboot or display-driver reload is required for this procedure itself.

Verify regular-user access before profiling:

```bash
ncu --query-metrics >/dev/null
```

For drivers older than R610, use the legacy `NVreg_RestrictProfilingToAdminUsers` method in NVIDIA's guidance instead. A legacy module-option change can require an initrd rebuild and reboot; do not unload the active display driver during an interactive session.
