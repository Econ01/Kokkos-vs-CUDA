/// @file cuda_baseline.cu
/// @brief Native CUDA baseline for the FP64 STREAM Triad operation.

#include "cuda_check.cuh"
#include "../stream_host.hpp"

#include <cmath>
#include <cstddef>
#include <cstdio>
#include <vector>

/// Compute c[i] = a[i] + alpha * b[i] with one CUDA thread per element.
__global__ void stream_triad(
    const double *a,
    const double *b,
    double *c,
    double alpha,
    int n)
{
    const int i = blockIdx.x * blockDim.x + threadIdx.x;

    if (i < n)
    {
        c[i] = a[i] + alpha * b[i];
    }
}

/// Run the native CUDA Triad correctness check for one array size.
bool run_cuda_correctness(int n)
{
    constexpr int threads_per_block = 256;

    if (n <= 0)
    {
        std::fprintf(stderr, "Array size must be positive: %d\n", n);
        return false;
    }

    const std::size_t bytes = static_cast<std::size_t>(n) * sizeof(double);

    const int blocks = (n + threads_per_block - 1) / threads_per_block;

    std::vector<double> host_a;
    std::vector<double> host_b;
    std::vector<double> host_c;
    std::vector<double> expected;

    // Initialize inputs and compute the validation reference outside any timed region.
    stream::initialize_host_arrays(host_a, host_b, host_c, n);
    stream::compute_host_reference(host_a, host_b, expected, stream::alpha);

    double *device_a = nullptr;
    double *device_b = nullptr;
    double *device_c = nullptr;

    CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&device_a), bytes));
    CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&device_b), bytes));
    CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&device_c), bytes));

    CUDA_CHECK(cudaMemcpy(device_a, host_a.data(), bytes, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(device_b, host_b.data(), bytes, cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(device_c, host_c.data(), bytes, cudaMemcpyHostToDevice));

    stream_triad<<<blocks, threads_per_block>>>(device_a, device_b, device_c, stream::alpha, n);
    CUDA_CHECK_KERNEL();

    CUDA_CHECK(cudaDeviceSynchronize());

    CUDA_CHECK(cudaMemcpy(host_c.data(), device_c, bytes, cudaMemcpyDeviceToHost));

    const bool passed = stream::validate_result(host_c, expected, stream::validation_atol, stream::validation_rtol);

    CUDA_CHECK(cudaFree(device_a));
    CUDA_CHECK(cudaFree(device_b));
    CUDA_CHECK(cudaFree(device_c));

    if (!passed)
    {
        return false;
    }

    std::printf("CUDA STREAM Triad validated %d elements\n", n);
    return true;
}

int main()
{
    constexpr int correctness_sizes[] = {1, 31, 257, 1027};

    CUDA_CHECK(cudaSetDevice(0));
    print_device_info();

    for (int n : correctness_sizes)
    {
        if (!run_cuda_correctness(n))
        {
            std::fprintf(stderr, "CUDA STREAM Triad correctness failed for n=%d\n", n);
            return 1;
        }
    }

    return 0;
}