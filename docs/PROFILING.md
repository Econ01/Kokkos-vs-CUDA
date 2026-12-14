# Nsight Compute profiling

Use Fedora as a regular user. Keep profiling separate from timing: Nsight Compute replays kernels and perturbs execution, so profiler durations are not benchmark timings.

## Check the environment

First verify normal GPU and counter access:

```bash
nvidia-smi
ncu --query-metrics >/dev/null
```

If `ncu` reports `ERR_NVGPUCTRPERM`, follow [NVIDIA's counter-permission guidance](https://developer.nvidia.com/ERR_NVGPUCTRPERM). Do not use root profiling as a substitute.

For R610 or newer, NVIDIA's quick-start procedure for granting all local users access is:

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

These settings can reset after a driver reload or reboot. On a shared system, use NVIDIA's per-user or per-group ACL method instead.

## Profile the real CUDA Triad correctness target

Build and validate the target first:

```bash
cmake --build --preset fedora-cuda --target stream_cuda_baseline
ctest --preset fedora-cuda -R '^stream_cuda_baseline$' --output-on-failure
```

Collect one real `stream_triad` launch and representative duration/DRAM counters:

```bash
ncu --kernel-name stream_triad --launch-count 1 \
  --metrics gpu__time_duration.sum,dram__bytes_read.sum,dram__bytes_write.sum \
  --export run/nsight-compute/stream-cuda \
  ./build/fedora-cuda/kernels/stream/stream_cuda_baseline
```

Inspect or export the saved report:

```bash
ncu --import run/nsight-compute/stream-cuda.ncu-repz
ncu --import run/nsight-compute/stream-cuda.ncu-repz \
  --page details --csv --print-metric-name name --print-units base \
  > run/nsight-compute/stream-cuda.csv
```

Binary `.ncu-repz` files can contain local paths and remain ignored. Curate only selected compact CSV exports for accepted result groups, with the kernel, variant, input, source commit, and environment identified.

Add equivalent Kokkos profiling commands when the combined benchmark driver provides a real Kokkos Triad workload. Each implementation receives the same profiling budget in [the protocol](PROTOCOL.md).
