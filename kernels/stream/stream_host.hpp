#pragma once

/// @file stream_host.hpp
/// @brief Shared host-side input, reference, and validation helpers for STREAM.

#include <cmath>
#include <cstddef>
#include <cstdio>
#include <vector>

namespace stream
{
    inline constexpr double alpha = 3.0;
    inline constexpr double validation_atol = 1e-12;
    inline constexpr double validation_rtol = 1e-12;

    /// Initialize the host arrays using the frozen deterministic input recipe.
    inline void initialize_host_arrays(
        std::vector<double> &a,
        std::vector<double> &b,
        std::vector<double> &c,
        int n)
    {
        a.resize(n);
        b.resize(n);
        c.resize(n);

        for (int i = 0; i < n; ++i)
        {
            a[i] = 1.0 + static_cast<double>(i % 13) / 13.0;
            b[i] = 2.0 + static_cast<double>(i % 7) / 7.0;
            c[i] = -1.0;
        }
    }

    /// Compute the FP64 STREAM Triad reference on the host.
    inline void compute_host_reference(
        const std::vector<double> &a,
        const std::vector<double> &b,
        std::vector<double> &expected,
        double alpha)
    {
        const std::size_t size_of_a = a.size();
        expected.resize(size_of_a);

        for (std::size_t i = 0; i < size_of_a; ++i)
        {
            expected[i] = a[i] + alpha * b[i];
        }
    }

    /// Return true if all elements satisfy the combined FP64 tolerance.
    inline bool validate_result(
        const std::vector<double> &actual,
        const std::vector<double> &expected,
        double atol,
        double rtol)
    {
        const std::size_t size_of_actual = actual.size();
        const std::size_t size_of_expected = expected.size();

        if (size_of_actual != size_of_expected)
        {
            std::fprintf(stderr, "validate_result: size mismatch: actual=%zu expected=%zu\n", size_of_actual, size_of_expected);
            return false;
        }

        for (std::size_t i = 0; i < size_of_actual; ++i)
        {
            const double error = std::abs(actual[i] - expected[i]);
            const double tolerance = atol + rtol * std::abs(expected[i]);

            if (!(error <= tolerance))
            {
                std::fprintf(stderr, "validate_result: index=%zu actual=%.17g expected=%.17g "
                                     "error=%.17g tolerance=%.17g\n",
                             i, actual[i], expected[i], error, tolerance);
                return false;
            }
        }

        return true;
    }
} // namespace stream
