#!/usr/bin/env python3
"""Shared terminal formatting for benchmark analysis tools."""

import os
import sys


class CliOutput:
    """Consistent colors and sections for benchmark CLI output."""

    COLORS = {
        "title": "\033[1;96m",
        "subtitle": "\033[2;97m",
        "section": "\033[1;94m",
        "table_header": "\033[1;94m",
        "success": "\033[1;32m",
        "error": "\033[1;31m",
        "warning": "\033[1;33m",
        "metric": "\033[1;97m",
        "path": "\033[2;36m",
        "muted": "\033[2;37m",
        "kokkos": "\033[1;96m",
        "cuda": "\033[1;33m",
    }
    RESET = "\033[0m"

    def __init__(self, stream=None):
        self.stream = stream or sys.stdout
        self.color_enabled = self.stream.isatty() and "NO_COLOR" not in os.environ

    def color(self, text, color_name):
        """Apply a named color when terminal colors are enabled."""
        text = str(text)
        if not self.color_enabled:
            return text
        return f"{self.COLORS[color_name]}{text}{self.RESET}"

    def header(self, title, subtitle=""):
        """Print a title and optional subtitle."""
        print(self.color(title, "title"), file=self.stream)
        if subtitle:
            print(self.color(subtitle, "subtitle"), file=self.stream)
        print(file=self.stream)

    def section(self, title):
        """Print a section heading."""
        print(self.color(title, "section"), file=self.stream)

    def success(self, label, detail=""):
        """Print a successful status line."""
        self._status("✓", "success", "success", label, detail)

    def error(self, label, detail=""):
        """Print an error status line."""
        self._status("✗", "error", "error", label, detail)

    def warning(self, label, detail=""):
        """Print a warning status line."""
        self._status("!", "warning", "warning", label, detail)

    def model(self, name):
        """Color an implementation name consistently."""
        normalized = name.lower()
        display = {"kokkos": "Kokkos", "cuda": "CUDA"}.get(normalized, name)
        return self.color(display, normalized if normalized in {"kokkos", "cuda"} else "metric")

    def _status(self, symbol, symbol_color, label_color, label, detail):
        line = (
            f"{self.color(symbol, symbol_color)} "
            f"{self.color(f'{label:<13}', label_color)}"
        )
        if detail:
            line += str(detail)
        print(line, file=self.stream)
