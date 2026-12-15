/// @file cli_output.hpp
/// @brief Shared terminal formatting for benchmark drivers.

#pragma once

#include <cstdlib>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <string_view>

#include <unistd.h>

namespace kvc
{
    /// Consistent colored output and progress display for benchmark CLIs.
    class CliOutput
    {
    public:
        explicit CliOutput(bool verbose = false)
            : interactive_(::isatty(STDOUT_FILENO) != 0),
              colors_(interactive_ && std::getenv("NO_COLOR") == nullptr),
              verbose_(verbose)
        {
        }

        bool verbose() const
        {
            return verbose_;
        }

        void header(
            std::string_view title,
            std::string_view subtitle = {}) const
        {
            color("\033[1;96m");
            std::cout << title;
            color("\033[0m");
            std::cout << '\n';

            if (!subtitle.empty())
            {
                color("\033[2;97m");
                std::cout << subtitle;
                color("\033[0m");
                std::cout << '\n';
            }

            std::cout << '\n';
        }

        void success(
            std::string_view label,
            std::string_view detail = {}) const
        {
            status("✓", "\033[1;32m", "\033[1;32m", label, detail);
        }

        void note(
            std::string_view label,
            std::string_view detail = {}) const
        {
            status("✓", "\033[1;32m", "\033[1;33m", label, detail);
        }

        void accent(
            std::string_view label,
            std::string_view detail = {}) const
        {
            status("✓", "\033[1;32m", "\033[1;35m", label, detail);
        }

        void info(
            std::string_view label,
            std::string_view detail = {}) const
        {
            status("•", "\033[1;36m", "\033[1;36m", label, detail);
        }

        void error(
            std::string_view label,
            std::string_view detail = {}) const
        {
            status("✗", "\033[1;31m", "\033[1;31m", label, detail);
        }

        void progress(
            std::string_view label,
            int current,
            int total,
            std::string_view unit) const
        {
            if (!interactive_ || total <= 0 || current >= total)
            {
                return;
            }

            constexpr int width = 20;
            const int filled = width * current / total;
            const int percent = 100 * current / total;

            std::cout << "\r\033[K";
            color("\033[1;96m");
            std::cout << "›";
            color("\033[0m");

            std::cout << ' '
                      << std::left << std::setw(13) << label
                      << ' ';

            color("\033[1;96m");
            for (int i = 0; i < filled; ++i)
            {
                std::cout << "█";
            }

            color("\033[2;37m");
            for (int i = filled; i < width; ++i)
            {
                std::cout << "░";
            }
            color("\033[0m");

            std::cout << "  " << current << '/' << total << ' ' << unit;

            color("\033[1;94m");
            std::cout << "  " << percent << '%';
            color("\033[0m");
            std::cout.flush();
        }

        void clear_progress() const
        {
            if (interactive_)
            {
                std::cout << "\r\033[K";
                std::cout.flush();
            }
        }

        void section(std::string_view title) const
        {
            color("\033[1;94m");
            std::cout << title << ':';
            color("\033[0m");
            std::cout << '\n';
        }

        void artifact(const std::filesystem::path &path) const
        {
            color("\033[2;36m");
            std::cout << "  " << path.string();
            color("\033[0m");
            std::cout << '\n';
        }

    private:
        void color(const char *code) const
        {
            if (colors_)
            {
                std::cout << code;
            }
        }

        void status(
            std::string_view symbol,
            const char *symbol_color,
            const char *label_color,
            std::string_view label,
            std::string_view detail) const
        {
            color(symbol_color);
            std::cout << symbol;
            color("\033[0m");

            std::cout << ' ';
            color(label_color);
            std::cout << std::left << std::setw(13) << label;
            color("\033[0m");

            if (!detail.empty())
            {
                std::cout << detail;
            }

            std::cout << '\n';
        }

        bool interactive_;
        bool colors_;
        bool verbose_;
    };
} // namespace kvc
