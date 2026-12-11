#pragma once

/// @file cuda_check.cuh
/// CUDA runtime error-checking macros and active GPU hardware info logger.

#include <cuda_runtime.h>
#include <cstdio>
#include <cstdlib>

/// Check a CUDA runtime API call; print file, line, expression, and error
/// description to stderr and exit non-zero on failure. Wrapped in
/// do { ... } while (0) so it is safe inside unbraced if/else branches.
#define CUDA_CHECK(expr)                                                  \
    do                                                                    \
    {                                                                     \
        const cudaError_t err = (expr);                                   \
        if (err != cudaSuccess)                                           \
        {                                                                 \
            std::fprintf(stderr, "CUDA error at %s:%d (%s): %s (%s)\n",   \
                         __FILE__, __LINE__, #expr,                       \
                         cudaGetErrorName(err), cudaGetErrorString(err)); \
            std::exit(EXIT_FAILURE);                                      \
        }                                                                 \
    } while (0)

/// Check the most recent CUDA kernel launch.
/// - Always calls cudaGetLastError() to catch synchronous launch errors
///   (e.g. invalid grid/block dimensions or excessive shared memory).
/// - In Debug builds (NDEBUG undefined), also calls cudaDeviceSynchronize()
///   to surface asynchronous in-kernel faults at the launch site; omitted in
///   Release builds so asynchronous streams and GPU timings are not serialized.
#ifndef NDEBUG
#define CUDA_CHECK_KERNEL()                  \
    do                                       \
    {                                        \
        CUDA_CHECK(cudaGetLastError());      \
        CUDA_CHECK(cudaDeviceSynchronize()); \
    } while (0)
#else
#define CUDA_CHECK_KERNEL()             \
    do                                  \
    {                                   \
        CUDA_CHECK(cudaGetLastError()); \
    } while (0)
#endif

/// Print active GPU hardware specs (name, compute capability, VRAM, SM count,
/// and theoretical peak memory bandwidth) to the given output stream.
inline void print_device_info(FILE* out = stdout) {
    int device = 0;
    CUDA_CHECK(cudaGetDevice(&device));

    cudaDeviceProp properties{};
    CUDA_CHECK(cudaGetDeviceProperties(&properties, device));

    std::fprintf(out, "Device Name: %s\n", properties.name);
    std::fprintf(out, "Device compute capability: %d.%d\n", properties.major, properties.minor);
    std::fprintf(out, "Device Total Memory: %zu MB\n", properties.totalGlobalMem / (1024 * 1024));
    std::fprintf(out, "Device Multi Processor Count: %d\n", properties.multiProcessorCount);

    // Query clock rate and bus width via cudaDeviceGetAttribute rather than
    // cudaDeviceProp fields, which were deprecated/removed in CUDA 13+.
    int memory_clock_kHz = 0;
    int bus_width_bits = 0;
    CUDA_CHECK(cudaDeviceGetAttribute(&memory_clock_kHz, cudaDevAttrMemoryClockRate, device));
    CUDA_CHECK(cudaDeviceGetAttribute(&bus_width_bits, cudaDevAttrGlobalMemoryBusWidth, device));

    // Factor of 2.0 accounts for double-data-rate (DDR/GDDR/HBM) transfers.
    const double bw_gbs = 2.0 * static_cast<double>(memory_clock_kHz) * 1e3 * (static_cast<double>(bus_width_bits) / 8.0) / 1e9;
    std::fprintf(out, "Device Peak Memory Bandwidth: %.1f GB/s\n", bw_gbs);
}
