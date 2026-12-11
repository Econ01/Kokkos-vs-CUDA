if(KVC_ENABLE_CUDA)
    add_executable(
        stream_cuda_baseline
        cuda/cuda_baseline.cu
    )

    set_target_properties(
        stream_cuda_baseline
        PROPERTIES CUDA_ARCHITECTURES 89
    )

    add_test(
        NAME stream_cuda_baseline
        COMMAND stream_cuda_baseline
    )

    set_tests_properties(
        stream_cuda_baseline
        PROPERTIES LABELS "stream;cuda;correctness"
    )

    add_executable(
    stream_baseline_benchmark
    stream_benchmark.cu
    )

    target_link_libraries(
        stream_baseline_benchmark
        PRIVATE Kokkos::kokkos
    )

    set_target_properties(
        stream_baseline_benchmark
        PROPERTIES CUDA_ARCHITECTURES 89
    )
endif()

add_executable(
    stream_kokkos_baseline
    kokkos/kokkos_baseline.cpp
)

target_link_libraries(
    stream_kokkos_baseline
    PRIVATE Kokkos::kokkos
)

if(KVC_ENABLE_CUDA)
    set_source_files_properties(
        kokkos/kokkos_baseline.cpp
        PROPERTIES LANGUAGE CUDA
    )

    set_target_properties(
        stream_kokkos_baseline
        PROPERTIES CUDA_ARCHITECTURES 89
    )
endif()

add_test(
    NAME stream_kokkos_baseline
    COMMAND stream_kokkos_baseline
)

set_tests_properties(
    stream_kokkos_baseline
    PROPERTIES LABELS "stream;kokkos;correctness"
)
