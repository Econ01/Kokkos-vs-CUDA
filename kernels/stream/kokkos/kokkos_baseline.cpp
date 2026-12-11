/// @file kokkos_baseline.cpp
/// @brief Kokkos baseline for FP64 STREAM Triad operation.

#include <Kokkos_Core.hpp>
#include "../stream_host.hpp"

#include <iostream>
#include <cstdio>
#include <vector>

/// Run the Kokkos Triad correctness check for one array size.
bool run_kokkos_correctness(int n)
{
    if (n <= 0)
    {
        std::fprintf(stderr, "Array size must be positive: %d\n", n);
        return false;
    }

    std::vector<double> host_a;
    std::vector<double> host_b;
    std::vector<double> host_c;
    std::vector<double> expected;

    stream::initialize_host_arrays(host_a, host_b, host_c, n);
    stream::compute_host_reference(host_a, host_b, expected, stream::alpha);

    Kokkos::View<double *> device_a("device_a", n);
    Kokkos::View<double *> device_b("device_b", n);
    Kokkos::View<double *> device_c("device_c", n);

    auto mirror_a = Kokkos::create_mirror_view(device_a);
    auto mirror_b = Kokkos::create_mirror_view(device_b);
    auto mirror_c = Kokkos::create_mirror_view(device_c);

    for (int i = 0; i < n; ++i)
    {
        mirror_a(i) = host_a[i];
        mirror_b(i) = host_b[i];
        mirror_c(i) = host_c[i];
    }

    Kokkos::deep_copy(device_a, mirror_a);
    Kokkos::deep_copy(device_b, mirror_b);
    Kokkos::deep_copy(device_c, mirror_c);

    const double alpha = stream::alpha;

    Kokkos::parallel_for("stream_triad", n, KOKKOS_LAMBDA(const int i) { device_c(i) = device_a(i) + alpha * device_b(i); });

    Kokkos::fence();

        Kokkos::deep_copy(mirror_c, device_c);

            for (int i = 0; i < n; ++i)
    {
        host_c[i] = mirror_c(i);
    }

    const bool passed = stream::validate_result(host_c, expected, stream::validation_atol, stream::validation_rtol);

    if (!passed)
    {
        return false;
    }

    std::printf("Kokkos STREAM Triad validated %d elements\n", n);
    return true;
}

int main(int argc, char *argv[])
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
            Kokkos::print_configuration(std::cout);

            constexpr int correctness_sizes[] = {1, 31, 257, 1027};

            for (int n : correctness_sizes)
            {
                if (!run_kokkos_correctness(n))
                {
                    std::fprintf(stderr, "Kokkos STREAM Triad correctness failed for n=%d\n", n);
                    exit_status = 1;
                    break;
                }
            }
        }
    }

    if (!Kokkos::is_finalized())
    {
        std::cerr << "Kokkos failed to finalize\n";
        return 2;
    }

    return exit_status;
}