/// @file stream_benchmark.cu
/// @brief Combined native CUDA and Kokkos STREAM benchmark driver.

#include "cuda/cuda_check.cuh"
#include "stream_host.hpp"
#include "../common/cli_output.hpp"

#include <Kokkos_Core.hpp>

#include <iostream>
#include <cstddef>
#include <cstdio>
#include <vector>
#include <string_view>
#include <chrono>
#include <algorithm>
#include <array>
#include <cmath>
#include <iomanip>
#include <filesystem>
#include <fstream>
#include <string>

/// Compute one STREAM Triad element per CUDA thread.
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

/// Launch one native CUDA Triad without synchronizing.
void launch_cuda_triad(
    const double *a,
    const double *b,
    double *c,
    double alpha,
    int n,
    int blocks,
    int threads_per_block)
{
    stream_triad<<<blocks, threads_per_block>>>(a, b, c, alpha, n);
}

/// Time one native CUDA batch, including its final synchronization.
double measure_cuda_batch(
    const double *a,
    const double *b,
    double *c,
    double alpha,
    int n,
    int blocks,
    int threads_per_block,
    int batch_launches)
{
    CUDA_CHECK(cudaDeviceSynchronize());

    const auto start = std::chrono::steady_clock::now();

    for (int launch = 0; launch < batch_launches; ++launch)
    {
        launch_cuda_triad(a, b, c, alpha, n, blocks, threads_per_block);
    }

    CUDA_CHECK(cudaDeviceSynchronize());
    const auto stop = std::chrono::steady_clock::now();

    // Query and clear launch errors outside the measured interval.
    CUDA_CHECK(cudaGetLastError());

    return std::chrono::duration<double>(stop - start).count();
}

using StreamView = Kokkos::View<double *>;

/// Launch one Kokkos Triad without fencing.
void launch_kokkos_triad(
    const StreamView &a,
    const StreamView &b,
    const StreamView &c,
    double alpha,
    int n)
{
    Kokkos::parallel_for(
        "stream_triad",
        n,
        KOKKOS_LAMBDA(const int i) {
            c(i) = a(i) + alpha * b(i);
        });
}

/// Time one Kokkos batch, including its final fence.
double measure_kokkos_batch(
    const StreamView &a,
    const StreamView &b,
    const StreamView &c,
    double alpha,
    int n,
    int batch_launches)
{
    Kokkos::fence();

    const auto start = std::chrono::steady_clock::now();

    for (int launch = 0; launch < batch_launches; ++launch)
    {
        launch_kokkos_triad(a, b, c, alpha, n);
    }

    Kokkos::fence();
    const auto stop = std::chrono::steady_clock::now();

    return std::chrono::duration<double>(stop - start).count();
}

/// Raw measured batch; variant and input are run-wide metadata.
struct BatchRecord
{
    int sequence_index;
    std::string_view implementation;
    int batch_launches;
    double batch_seconds;
};

int main(int argc, char *argv[])
{
    int n = 1 << 24;
    std::string_view input_id = "n2p24";

    bool input_selected = false;
    bool verbose = false;

    for (int argument_index = 1;
         argument_index < argc;
         ++argument_index)
    {
        const std::string_view argument = argv[argument_index];

        if (argument == "--verbose")
        {
            if (verbose)
            {
                std::fprintf(stderr, "Duplicate --verbose option\n");
                return 2;
            }

            verbose = true;
            continue;
        }

        if (input_selected)
        {
            std::fprintf(stderr, "Usage: %s [n2p24|n2p26|n2p27] [--verbose]\n", argv[0]);
            return 2;
        }

        input_selected = true;
        input_id = argument;

        if (input_id == "n2p24")
        {
            n = 1 << 24;
        }
        else if (input_id == "n2p26")
        {
            n = 1 << 26;
        }
        else if (input_id == "n2p27")
        {
            n = 1 << 27;
        }
        else
        {
            std::fprintf(stderr, "Unknown input size: %s\n", argv[argument_index]);
            std::fprintf(stderr, "Expected n2p24, n2p26, or n2p27\n");
            return 2;
        }
    }

    int exit_status = 0;

    kvc::CliOutput output(verbose);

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

            const std::string subtitle = std::string(input_id) + " · " + std::to_string(n) + " elements · FP64";

            output.header("STREAM Triad baseline", subtitle);

            if (output.verbose())
            {
                Kokkos::print_configuration(std::cout);
                std::cout << '\n';
            }

            output.progress("Correctness", 0, 5, "steps");

            const std::size_t bytes = static_cast<std::size_t>(n) * sizeof(double);

            std::vector<double> host_a;
            std::vector<double> host_b;
            std::vector<double> host_c;
            std::vector<double> expected;

            stream::initialize_host_arrays(host_a, host_b, host_c, n);
            stream::compute_host_reference(host_a, host_b, expected, stream::alpha);
            output.progress("Correctness", 1, 5, "steps");

            double *cuda_a = nullptr;
            double *cuda_b = nullptr;
            double *cuda_c = nullptr;

            CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&cuda_a), bytes));
            CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&cuda_b), bytes));
            CUDA_CHECK(cudaMalloc(reinterpret_cast<void **>(&cuda_c), bytes));

            CUDA_CHECK(cudaMemcpy(cuda_a, host_a.data(), bytes, cudaMemcpyHostToDevice));
            CUDA_CHECK(cudaMemcpy(cuda_b, host_b.data(), bytes, cudaMemcpyHostToDevice));
            CUDA_CHECK(cudaMemcpy(cuda_c, host_c.data(), bytes, cudaMemcpyHostToDevice));
            output.progress("Correctness", 2, 5, "steps");

            Kokkos::View<double *> kokkos_a("kokkos_a", n);
            Kokkos::View<double *> kokkos_b("kokkos_b", n);
            Kokkos::View<double *> kokkos_c("kokkos_c", n);

            auto kokkos_mirror_a = Kokkos::create_mirror_view(kokkos_a);
            auto kokkos_mirror_b = Kokkos::create_mirror_view(kokkos_b);
            auto kokkos_mirror_c = Kokkos::create_mirror_view(kokkos_c);

            for (int i = 0; i < n; ++i)
            {
                kokkos_mirror_a(i) = host_a[i];
                kokkos_mirror_b(i) = host_b[i];
                kokkos_mirror_c(i) = host_c[i];
            }

            Kokkos::deep_copy(kokkos_a, kokkos_mirror_a);
            Kokkos::deep_copy(kokkos_b, kokkos_mirror_b);
            Kokkos::deep_copy(kokkos_c, kokkos_mirror_c);
            output.progress("Correctness", 3, 5, "steps");

            constexpr int threads_per_block = 256;
            const int blocks = (n + threads_per_block - 1) / threads_per_block;

            // Launch CUDA kernel
            launch_cuda_triad(cuda_a, cuda_b, cuda_c, stream::alpha, n, blocks, threads_per_block);

            CUDA_CHECK_KERNEL();
            CUDA_CHECK(cudaDeviceSynchronize());

            // Launch Kokkos kernel
            launch_kokkos_triad(kokkos_a, kokkos_b, kokkos_c, stream::alpha, n);

            Kokkos::fence();
            output.progress("Correctness", 4, 5, "steps");

            std::vector<double> cuda_output(n);

            CUDA_CHECK(cudaMemcpy(cuda_output.data(), cuda_c, bytes, cudaMemcpyDeviceToHost));

            Kokkos::deep_copy(kokkos_mirror_c, kokkos_c);

            std::vector<double> kokkos_output(n);

            for (int i = 0; i < n; ++i)
            {
                kokkos_output[i] = kokkos_mirror_c(i);
            }

            const bool cuda_valid = stream::validate_result(cuda_output, expected, stream::validation_atol, stream::validation_rtol);

            const bool kokkos_valid = stream::validate_result(kokkos_output, expected, stream::validation_atol, stream::validation_rtol);

            output.progress("Correctness", 5, 5, "steps");
            output.clear_progress();

            if (!cuda_valid)
            {
                std::fprintf(stderr, "Native CUDA Triad validation failed\n");
            }

            if (!kokkos_valid)
            {
                std::fprintf(stderr, "Kokkos Triad validation failed\n");
            }

            if (!cuda_valid || !kokkos_valid)
            {
                output.error("Correctness", "validation failed");
                exit_status = 1;
            }
            else
            {
                output.success("Correctness", "CUDA and Kokkos passed");

                output.progress("Warm-up", 0, 10, "rounds");

                for (int warmup_round = 0; warmup_round < 10; ++warmup_round)
                {
                    (void)measure_kokkos_batch(
                        kokkos_a, kokkos_b, kokkos_c, stream::alpha, n, 1);
                    (void)measure_cuda_batch(
                        cuda_a, cuda_b, cuda_c, stream::alpha, n,
                        blocks, threads_per_block, 1);

                    output.progress("Warm-up", warmup_round + 1, 10, "rounds");
                }

                output.clear_progress();
                output.note("Warm-up", "10 launches per implementation");

                std::array<double, 5> kokkos_pilot_seconds{};
                std::array<double, 5> cuda_pilot_seconds{};

                for (int pilot = 0; pilot < 5; ++pilot)
                {
                    kokkos_pilot_seconds[pilot] = measure_kokkos_batch(kokkos_a, kokkos_b, kokkos_c, stream::alpha, n, 1);

                    cuda_pilot_seconds[pilot] = measure_cuda_batch(cuda_a, cuda_b, cuda_c, stream::alpha, n, blocks, threads_per_block, 1);
                }

                if (output.verbose())
                {
                    for (int pilot = 0; pilot < 5; ++pilot)
                    {
                        std::printf("Pilot %d: Kokkos %.6f ms, CUDA %.6f ms\n", pilot, kokkos_pilot_seconds[pilot] * 1000.0, cuda_pilot_seconds[pilot] * 1000.0);
                    }
                }

                auto sorted_kokkos_pilots = kokkos_pilot_seconds;
                auto sorted_cuda_pilots = cuda_pilot_seconds;

                std::sort(sorted_kokkos_pilots.begin(), sorted_kokkos_pilots.end());
                std::sort(sorted_cuda_pilots.begin(), sorted_cuda_pilots.end());

                const double kokkos_pilot_median = sorted_kokkos_pilots[2];
                const double cuda_pilot_median = sorted_cuda_pilots[2];

                const double reference_seconds = std::max(kokkos_pilot_median, cuda_pilot_median);

                const double uncapped_launch_count = std::ceil(0.010 / reference_seconds);

                const int batch_launches = std::min(10000, std::max(1, static_cast<int>(uncapped_launch_count)));

                const bool launch_cap_active = uncapped_launch_count > 10000.0;

                char calibration[192];
                std::snprintf(
                    calibration,
                    sizeof(calibration),
                    "L = %d · Kokkos %.3f ms · CUDA %.3f ms%s",
                    batch_launches,
                    kokkos_pilot_median * 1000.0,
                    cuda_pilot_median * 1000.0,
                    launch_cap_active ? " · cap active" : "");

                output.accent("Calibration", calibration);

                std::vector<BatchRecord> batch_records;
                batch_records.reserve(60);

                int sequence_index = 0;

                for (int abba_block = 0; abba_block < 15; ++abba_block)
                {
                    for (int position = 0; position < 4; ++position)
                    {
                        std::string_view implementation;
                        double batch_seconds = 0.0;

                        if (position == 0 || position == 3)
                        {
                            implementation = "kokkos";

                            batch_seconds = measure_kokkos_batch(kokkos_a, kokkos_b, kokkos_c, stream::alpha, n, batch_launches);
                        }
                        else
                        {
                            implementation = "cuda";

                            batch_seconds = measure_cuda_batch(cuda_a, cuda_b, cuda_c, stream::alpha, n, blocks, threads_per_block, batch_launches);
                        }

                        batch_records.push_back({sequence_index, implementation, batch_launches, batch_seconds});

                        ++sequence_index;
                    }
                }

                output.success(
                    "Measuring",
                    "30/30 batches per implementation · 15 ABBA blocks");

                const std::filesystem::path output_directory = std::filesystem::path("run/stream-baseline") / std::string(input_id);

                std::filesystem::create_directories(output_directory);

                const std::filesystem::path output_path = output_directory / "batches.csv";

                std::ofstream csv_output(output_path);

                if (!csv_output.is_open())
                {
                    std::cerr << "Failed to open " << output_path << '\n';
                    exit_status = 1;
                }
                else
                {
                    csv_output << "variant_id,input_id,sequence_index,implementation,"
                                  "batch_launches,batch_seconds\n";

                    for (const auto &record : batch_records)
                    {
                        csv_output
                            << "baseline,"
                            << input_id << ','
                            << record.sequence_index << ','
                            << record.implementation << ','
                            << record.batch_launches << ','
                            << std::setprecision(17) << record.batch_seconds
                            << '\n';
                    }

                    if (!csv_output)
                    {
                        std::cerr << "Failed while writing " << output_path << '\n';
                        exit_status = 1;
                    }
                }

                const std::filesystem::path metadata_path = output_directory / "metadata.json";

                std::ofstream metadata(metadata_path);

                if (!metadata.is_open())
                {
                    std::cerr << "Failed to open " << metadata_path << '\n';
                    exit_status = 1;
                }
                else
                {
                    metadata << std::setprecision(17);

                    metadata << "{\n";
                    metadata << "  \"kernel\": \"stream\",\n";
                    metadata << "  \"comparison_level\": \"baseline\",\n";
                    metadata << "  \"input_id\": \"" << input_id << "\",\n";
                    metadata << "  \"n\": " << n << ",\n";
                    metadata << "  \"precision\": \"FP64\",\n";
                    metadata << "  \"alpha\": " << stream::alpha << ",\n";
                    metadata << "  \"validation\": true,\n";
                    metadata << "  \"validation_atol\": " << stream::validation_atol << ",\n";
                    metadata << "  \"validation_rtol\": " << stream::validation_rtol << ",\n";
                    metadata << "  \"warmup_launches\": 10,\n";
                    metadata << "  \"timing_method\": \"steady_clock_device_synchronized\",\n";
                    metadata << "  \"batch_time_unit\": \"s\",\n";
                    metadata << "  \"abba_blocks\": 15,\n";
                    metadata << "  \"measured_batches_per_implementation\": 30,\n";
                    metadata << "  \"batch_launches\": " << batch_launches << ",\n";
                    metadata << "  \"launch_cap_active\": " << (launch_cap_active ? "true" : "false") << ",\n";
                    metadata << "  \"kokkos_pilot_median_seconds\": " << kokkos_pilot_median << ",\n";
                    metadata << "  \"cuda_pilot_median_seconds\": " << cuda_pilot_median << ",\n";

                    metadata << "  \"kokkos_pilot_seconds\": [";
                    for (std::size_t i = 0; i < kokkos_pilot_seconds.size(); ++i)
                    {
                        if (i != 0)
                        {
                            metadata << ", ";
                        }
                        metadata << kokkos_pilot_seconds[i];
                    }
                    metadata << "],\n";

                    metadata << "  \"cuda_pilot_seconds\": [";
                    for (std::size_t i = 0; i < cuda_pilot_seconds.size(); ++i)
                    {
                        if (i != 0)
                        {
                            metadata << ", ";
                        }
                        metadata << cuda_pilot_seconds[i];
                    }
                    metadata << "]\n";
                    metadata << "}\n";

                    if (!metadata)
                    {
                        std::cerr << "Failed while writing " << metadata_path << '\n';
                        exit_status = 1;
                    }
                }

                std::cout << '\n';
                output.section("Artifacts");
                output.artifact(output_path);
                output.artifact(metadata_path);

                std::cout << '\n';
                if (exit_status == 0)
                {
                    output.success("Complete", "Benchmark finished successfully");
                }
                else
                {
                    output.error("Complete", "Benchmark failed; see diagnostics");
                }
            }

            CUDA_CHECK(cudaFree(cuda_a));
            CUDA_CHECK(cudaFree(cuda_b));
            CUDA_CHECK(cudaFree(cuda_c));
        }
    }

    if (!Kokkos::is_finalized())
    {
        std::cerr << "Kokkos failed to finalize\n";
        return 2;
    }

    return exit_status;
}