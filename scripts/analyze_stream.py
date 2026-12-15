#!/usr/bin/env python3
"""Validate and summarize one STREAM benchmark run."""

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

try:
    from .benchmark_runs import discover_runs
    from .cli_output import CliOutput
except ImportError:
    from benchmark_runs import discover_runs
    from cli_output import CliOutput


def summarize(implementation, rows, metadata):
    """Calculate statistics for one implementation."""
    values = np.array(
        [
            float(row["batch_seconds"])
            for row in rows
            if row["implementation"] == implementation
        ],
        dtype=float,
    )

    expected_samples = metadata["measured_batches_per_implementation"]
    if values.size != expected_samples:
        raise ValueError(
            f"{implementation}: expected {expected_samples} batches, "
            f"found {values.size}"
        )

    if not np.all(np.isfinite(values)) or np.any(values <= 0):
        raise ValueError(f"{implementation}: batch durations must be positive and finite")

    batch_launches = metadata["batch_launches"]
    median = float(np.median(values))
    q1, q3 = np.percentile(values, [25, 75], method="linear")
    per_launch = median / batch_launches
    bandwidth = 24 * metadata["n"] / per_launch / 1e9

    return {
        "comparison_level": metadata["comparison_level"],
        "variant_id": rows[0]["variant_id"],
        "input_id": metadata["input_id"],
        "implementation": implementation,
        "sample_count": int(values.size),
        "batch_launches": batch_launches,
        "median_batch_seconds": median,
        "iqr_batch_seconds": float(q3 - q1),
        "min_batch_seconds": float(np.min(values)),
        "max_batch_seconds": float(np.max(values)),
        "per_launch_seconds": per_launch,
        "effective_bandwidth_GB_per_s": bandwidth,
    }


def write_summary(run_directory, summaries):
    """Write per-implementation summaries without pair-level duplication."""
    fieldnames = [
        "comparison_level",
        "variant_id",
        "input_id",
        "implementation",
        "sample_count",
        "batch_launches",
        "median_batch_seconds",
        "iqr_batch_seconds",
        "min_batch_seconds",
        "max_batch_seconds",
        "per_launch_seconds",
        "effective_bandwidth_GB_per_s",
    ]

    summary_path = run_directory / "summary.csv"
    with summary_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(summaries)
    return summary_path


def print_results(metadata, rows, summaries, summary_path, output):
    """Print the aligned analysis table and pair-level comparison."""
    output.header(
        "STREAM Triad analysis",
        f"{metadata['input_id']} · {metadata['n']:,} elements · "
        f"{metadata['comparison_level']} · L = {metadata['batch_launches']}",
    )
    output.success(
        "Raw data",
        f"{len(rows)} batches · {metadata['abba_blocks']} ABBA blocks · validation passed",
    )
    print()

    output.section("Performance")
    header = (
        f"{'Implementation':<15}"
        f"{'Time/launch':>14}"
        f"{'Effective BW':>18}"
        f"{'Batch IQR':>14}"
    )
    print(output.color(header, "table_header"))
    print(output.color("─" * 61, "muted"))

    for summary in summaries:
        implementation = summary["implementation"]
        model = output.color(f"{implementation:<15}", implementation)
        print(
            model
            + f"{summary['per_launch_seconds'] * 1000:>11.3f} ms"
            + f"{summary['effective_bandwidth_GB_per_s']:>13.3f} GB/s"
            + f"{summary['iqr_batch_seconds'] * 1000:>11.3f} ms"
        )

    by_implementation = {summary["implementation"]: summary for summary in summaries}
    kokkos_seconds = by_implementation["kokkos"]["per_launch_seconds"]
    cuda_seconds = by_implementation["cuda"]["per_launch_seconds"]
    runtime_ratio = kokkos_seconds / cuda_seconds
    relative_performance = cuda_seconds / kokkos_seconds

    if relative_performance > 1:
        faster = "kokkos"
        advantage = f"Kokkos · +{(relative_performance - 1) * 100:.2f}% effective BW"
    elif relative_performance < 1:
        faster = "cuda"
        advantage = f"CUDA · +{(1 / relative_performance - 1) * 100:.2f}% effective BW"
    else:
        faster = "metric"
        advantage = "Equal median performance"

    print()
    output.section("Comparison")
    print(
        f"  {'R = t_Kokkos / t_CUDA':<34}"
        f"{output.color(f'{runtime_ratio:.6f}', 'metric')}"
    )
    print(
        f"  {'E_Kokkos = t_CUDA / t_Kokkos':<34}"
        f"{output.color(f'{relative_performance:.6f}', 'metric')}"
    )
    print(f"  {'Faster median':<34}{output.color(advantage, faster)}")

    print()
    output.success("Summary", output.color(summary_path, "path"))


def analyze_run(run_directory):
    """Validate, summarize, and write one run."""
    metadata = json.loads((run_directory / "metadata.json").read_text(encoding="utf-8"))
    if metadata.get("validation") is not True:
        raise ValueError(f"{run_directory}: numerical validation did not pass")

    with (run_directory / "batches.csv").open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))

    expected_total = 4 * metadata["abba_blocks"]
    if len(rows) != expected_total:
        raise ValueError(f"Expected {expected_total} total batches, found {len(rows)}")

    for index, row in enumerate(rows):
        expected_implementation = "kokkos" if index % 4 in (0, 3) else "cuda"
        if int(row["sequence_index"]) != index:
            raise ValueError(f"Noncontiguous sequence index at row {index}")
        if row["implementation"] != expected_implementation:
            raise ValueError(f"Invalid ABBA implementation at row {index}")
        if row["input_id"] != metadata["input_id"]:
            raise ValueError(f"Input mismatch at row {index}")
        if int(row["batch_launches"]) != metadata["batch_launches"]:
            raise ValueError(f"Batch launch mismatch at row {index}")

    variant_ids = {row["variant_id"] for row in rows}
    if len(variant_ids) != 1:
        raise ValueError("A run must contain exactly one variant ID")

    summaries = [
        summarize(implementation, rows, metadata)
        for implementation in ("kokkos", "cuda")
    ]
    summary_path = write_summary(run_directory, summaries)
    return metadata, rows, summaries, summary_path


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
    args = parser.parse_args()
    output = CliOutput()

    try:
        run_directories, skipped = discover_runs(
            root=args.root,
            required_files=("metadata.json", "batches.csv"),
            input_ids=args.inputs,
            explicit_paths=args.run_directories,
        )

        for path, missing in skipped:
            output.warning(
                "Skipping",
                f"{path} (missing {', '.join(missing)})",
            )

        for index, run_directory in enumerate(run_directories):
            metadata, rows, summaries, summary_path = analyze_run(run_directory)
            print_results(metadata, rows, summaries, summary_path, output)
            if index + 1 < len(run_directories):
                print()

        output.success("Analyzed", f"{len(run_directories)} run(s)")
    except (OSError, ValueError, KeyError, csv.Error) as error:
        output.error("Analysis", str(error))
        return 1

    return 0


if __name__ == "__main__":
    sys.exit(main())
