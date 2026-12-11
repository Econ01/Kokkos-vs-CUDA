/// @file stream_benchmark.cu
/// @brief Combined native CUDA and Kokkos STREAM benchmark driver.

#include "cuda/cuda_check.cuh"

#include <Kokkos_Core.hpp>

#include <iostream>

int main(int argc, char* argv[])
{
    int exit_status = 0;

    {
        Kokkos::ScopeGuard guard(argc, argv);

        if (!Kokkos::is_initialized())
        {
            std::cerr << "Kokkos failed to initialize\n";
            exit_status = 1;
        }
        else
        {
            CUDA_CHECK(cudaSetDevice(0));
            Kokkos::print_configuration(std::cout);
        }
    }

    if (!Kokkos::is_finalized())
    {
        std::cerr << "Kokkos failed to finalize\n";
        return 2;
    }

    return exit_status;
}