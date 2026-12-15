#!/usr/bin/env python3
"""Plot absolute and relative STREAM results from multiple run directories."""

import argparse
import csv
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import plotform

try:
    from .benchmark_runs import discover_runs
    from .cli_output import CliOutput
except ImportError:
    from benchmark_runs import discover_runs
    from cli_output import CliOutput


MODEL_COLORS = {
    "kokkos": "#0072B2",
    "cuda": "#76B900",
}


def load_run(run_directory):
    """Load one validated run's metadata and per-model summaries."""
    metadata = json.loads((run_directory / "metadata.json").read_text(encoding="utf-8"))
    if metadata.get("validation") is not True:
        raise ValueError(f"{run_directory}: numerical validation did not pass")

    with (run_directory / "summary.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    by_implementation = {row["implementation"]: row for row in rows}
    if set(by_implementation) != {"kokkos", "cuda"}:
        raise ValueError(f"{run_directory}: expected one Kokkos and one CUDA summary")

    return {
        "input_id": metadata["input_id"],
        "n": int(metadata["n"]),
        "comparison_level": metadata["comparison_level"],
        "by_implementation": by_implementation,
    }


def size_label(n):
    """Use a power-of-two label when applicable."""
    exponent = n.bit_length() - 1
    if 1 << exponent == n:
        return rf"$2^{{{exponent}}}$"
    return f"{n / 1e6:.3g}M"


def configure_size_axis(axis, runs):
    """Apply the shared data-domain labels."""
    sizes = [run["n"] for run in runs]
    axis.set_xscale("log", base=2)
    axis.set_xticks(sizes)
    axis.set_xticklabels([size_label(n) for n in sizes])
    axis.set_xlabel("Array elements")


def create_bandwidth_figure(runs):
    """Create the absolute effective-bandwidth figure."""
    sizes = [run["n"] for run in runs]
    fig, axis = plt.subplots()
    fig.suptitle("STREAM Triad: FP64 baseline")

    for model, label in (("kokkos", "Kokkos"), ("cuda", "CUDA")):
        values = [
            float(run["by_implementation"][model]["effective_bandwidth_GB_per_s"])
            for run in runs
        ]
        axis.plot(
            sizes,
            values,
            marker="o",
            color=MODEL_COLORS[model],
            label=label,
        )

    axis.set_ylabel("Effective bandwidth (GB/s)")
    configure_size_axis(axis, runs)
    plotform.legend(axis)
    return fig


def create_relative_figure(runs):
    """Create the relative Kokkos/native-CUDA performance figure."""
    sizes = [run["n"] for run in runs]
    relative = [
        float(run["by_implementation"]["cuda"]["per_launch_seconds"])
        / float(run["by_implementation"]["kokkos"]["per_launch_seconds"])
        for run in runs
    ]

    fig, axis = plt.subplots()
    fig.suptitle("STREAM Triad: FP64 baseline")
    axis.axhline(1.0, color=plotform.MUTED, linestyle="--")
    axis.plot(
        sizes,
        relative,
        marker="o",
        color=MODEL_COLORS["kokkos"],
        label="$E_{Kokkos}$",
    )

    axis.set_ylabel("Relative performance $E_{Kokkos}$")
    configure_size_axis(axis, runs)
    plotform.legend(axis)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directories", nargs="*", type=Path)
    parser.add_argument(
        "--root",
        type=Path,
        default=Path("run/stream-baseline"),
        help="run-discovery root (default: run/stream-baseline)",
    )
    parser.add_argument(
        "--inputs",
        nargs="+",
        help="input IDs to select beneath the root instead of discovering all runs",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        help="figure destination (default: the discovery root)",
    )
    args = parser.parse_args()
    output = CliOutput()

    try:
        run_directories, skipped = discover_runs(
            root=args.root,
            required_files=("metadata.json", "summary.csv"),
            input_ids=args.inputs,
            explicit_paths=args.run_directories,
        )
        for path, missing in skipped:
            output.warning("Skipping", f"{path} (missing {', '.join(missing)})")

        runs = sorted(
            (load_run(path) for path in run_directories),
            key=lambda run: run["n"],
        )
        comparison_levels = {run["comparison_level"] for run in runs}
        if len(comparison_levels) != 1:
            raise ValueError("Cannot mix baseline and tuned results in one figure")

        output_directory = args.output_dir or args.root
        output_directory.mkdir(parents=True, exist_ok=True)
        bandwidth_path = output_directory / "stream-baseline-bandwidth.png"
        relative_path = output_directory / "stream-baseline-relative-performance.png"

        with plotform.theme():
            bandwidth_figure = create_bandwidth_figure(runs)
            bandwidth_figure.savefig(bandwidth_path, dpi=800)
            plt.close(bandwidth_figure)

            relative_figure = create_relative_figure(runs)
            relative_figure.savefig(relative_path, dpi=800)
            plt.close(relative_figure)

        output.header("STREAM Triad plots", f"{len(runs)} input sizes")
        output.success("Bandwidth", output.color(bandwidth_path, "path"))
        output.success("Relative", output.color(relative_path, "path"))
    except (OSError, ValueError, KeyError, csv.Error) as error:
        output.error("Plot", str(error))
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
