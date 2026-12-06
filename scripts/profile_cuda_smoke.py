#!/usr/bin/env python3
"""Profile the native CUDA smoke kernel and verify minimal DRAM metrics."""

import argparse
import csv
import hashlib
import io
import json
import os
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = Path("run/nsight-compute/cuda-smoke")
BINARY = Path("build/fedora-cuda/smoke/cuda_smoke")
KERNEL = "kernel_write"
METRICS = (
    "gpu__time_duration.sum",
    "dram__bytes_read.sum",
    "dram__bytes_write.sum",
)
REPORT_NAME = "cuda_smoke.ncu-rep"
CSV_NAME = "cuda_smoke.csv"
PERMISSION_URL = "https://developer.nvidia.com/ERR_NVGPUCTRPERM"


class ProfileError(RuntimeError):
    """A profiling command or artifact validation failed."""


def validate_output_path(path):
    if (
        path.is_absolute()
        or not path.parts
        or ".." in path.parts
        or path.parts[0] not in {"run", "results"}
    ):
        raise ValueError("Output must be a relative path beneath run/ or results/")
    return path


def resolve_output_path(path):
    relative = validate_output_path(path)
    root = ROOT.resolve()
    resolved = (ROOT / relative).resolve()
    try:
        resolved.relative_to(root)
    except ValueError as error:
        raise ValueError("Output path must remain inside the repository") from error
    return relative, resolved


def prepare_output_directory(path, force_overwrite=False):
    if path.exists() and not path.is_dir():
        raise ProfileError(f"Output path is not a directory: {path}")
    if path.exists() and any(path.iterdir()) and not force_overwrite:
        raise ProfileError(
            f"Output directory is not empty: {path}; use --force-overwrite or another directory"
        )
    path.mkdir(parents=True, exist_ok=True)


def profile_command(ncu, output, force_overwrite=False):
    command = [
        ncu,
        "--kernel-name",
        f"regex:^{KERNEL}$",
        "--launch-count",
        "1",
        "--metrics",
        ",".join(METRICS),
        "--disable-extra-suffixes",
        "--print-metric-name",
        "name",
        "--print-units",
        "base",
        "--export",
        str(output / REPORT_NAME),
    ]
    if force_overwrite:
        command.append("--force-overwrite")
    command.append(str(BINARY))
    return command


def export_command(ncu, output):
    return [
        ncu,
        "--import",
        str(output / REPORT_NAME),
        "--page",
        "details",
        "--csv",
        "--print-metric-name",
        "name",
        "--print-units",
        "base",
    ]


def execute(arguments, timeout):
    try:
        return subprocess.run(
            arguments,
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise ProfileError(f"Command timed out: {shlex.join(arguments)}") from error
    except OSError as error:
        raise ProfileError(f"Could not execute {arguments[0]}: {error}") from error


def command_log(arguments, result):
    output = [f"$ {shlex.join(arguments)}", f"Exit status: {result.returncode}"]
    if result.stdout:
        output.extend(["", "[stdout]", result.stdout.rstrip()])
    if result.stderr:
        output.extend(["", "[stderr]", result.stderr.rstrip()])
    text = "\n".join(output) + "\n"
    return text.replace(str(ROOT), "<repository>")


def parse_metric_rows(csv_text):
    reader = csv.DictReader(io.StringIO(csv_text))
    required_columns = {"Kernel Name", "Metric Name", "Metric Unit", "Metric Value"}
    if reader.fieldnames is None or not required_columns.issubset(reader.fieldnames):
        raise ProfileError("The Nsight Compute CSV export lacks the required raw-metric columns")

    collected = {metric: [] for metric in METRICS}
    for row in reader:
        metric = row["Metric Name"]
        if metric not in collected:
            continue
        value = row["Metric Value"].strip()
        try:
            Decimal(value.replace(",", ""))
        except InvalidOperation as error:
            raise ProfileError(f"Metric {metric} has a non-numeric value: {value!r}") from error
        collected[metric].append(
            {
                "kernel": row["Kernel Name"],
                "unit": row["Metric Unit"],
                "value": value,
            }
        )

    missing = [metric for metric, rows in collected.items() if not rows]
    if missing:
        raise ProfileError(f"Missing required metrics: {', '.join(missing)}")
    return collected


def source_state(timeout):
    commit_result = execute(["git", "rev-parse", "HEAD"], timeout)
    status_result = execute(["git", "status", "--porcelain"], timeout)
    if commit_result.returncode or status_result.returncode:
        raise ProfileError("Could not record the source revision and working-tree state")
    return {
        "commit": commit_result.stdout.strip(),
        "dirty": bool(status_result.stdout.strip()),
    }


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def artifact_metadata(path, relative_output):
    relative_path = relative_output / path.name
    return {
        "path": relative_path.as_posix(),
        "bytes": path.stat().st_size,
        "sha256": sha256(path),
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="relative output directory beneath run/ or results/ (default: %(default)s)",
    )
    parser.add_argument("--ncu", default="ncu", help="Nsight Compute executable (default: ncu)")
    parser.add_argument(
        "--force-overwrite",
        action="store_true",
        help="allow a nonempty output directory and overwrite this tool's named artifacts",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=300,
        help="timeout in seconds for each command (default: %(default)s)",
    )
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    return args


def main():
    args = parse_args()
    try:
        if os.geteuid() == 0:
            raise ProfileError("Run this gate check as a regular user, not with sudo or as root")
        relative_output, output = resolve_output_path(args.output_dir)
        binary = ROOT / BINARY
        if not binary.is_file() or not os.access(binary, os.X_OK):
            raise ProfileError(
                f"Missing executable {BINARY}; build it with: cmake --build --preset fedora-cuda"
            )

        source = source_state(args.timeout)
        version = execute([args.ncu, "--version"], args.timeout)
        if version.returncode:
            raise ProfileError("Could not query the Nsight Compute version")
        prepare_output_directory(output, args.force_overwrite)

        profile = profile_command(args.ncu, relative_output, args.force_overwrite)
        profile_result = execute(profile, args.timeout)
        (output / "profile.log").write_text(
            command_log(profile, profile_result), encoding="utf-8"
        )
        if profile_result.returncode:
            sys.stdout.write(profile_result.stdout)
            sys.stderr.write(profile_result.stderr)
            if "ERR_NVGPUCTRPERM" in profile_result.stdout + profile_result.stderr:
                raise ProfileError(f"Hardware-counter permission denied; see {PERMISSION_URL}")
            raise ProfileError(f"Nsight Compute profiling failed; see {relative_output / 'profile.log'}")

        report = output / REPORT_NAME
        if not report.is_file() or report.stat().st_size == 0:
            raise ProfileError("Nsight Compute did not create a nonempty report")

        export = export_command(args.ncu, relative_output)
        export_result = execute(export, args.timeout)
        (output / "export.log").write_text(command_log(export, export_result), encoding="utf-8")
        (output / CSV_NAME).write_text(export_result.stdout, encoding="utf-8")
        if export_result.returncode:
            sys.stderr.write(export_result.stderr)
            raise ProfileError(f"Report export failed; see {relative_output / 'export.log'}")

        metrics = parse_metric_rows(export_result.stdout)
        captured_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        summary = {
            "schema_version": 1,
            "captured_at_utc": captured_at,
            "target": "cuda_smoke",
            "build_preset": "fedora-cuda",
            "kernel": KERNEL,
            "source": source,
            "tool": {
                "name": "Nsight Compute",
                "version": (version.stdout + version.stderr).strip(),
            },
            "commands": {"profile": profile, "csv_export": export},
            "metrics": metrics,
            "artifacts": {
                "report": artifact_metadata(report, relative_output),
                "csv": artifact_metadata(output / CSV_NAME, relative_output),
                "profile_log": artifact_metadata(output / "profile.log", relative_output),
                "export_log": artifact_metadata(output / "export.log", relative_output),
            },
        }
        (output / "summary.json").write_text(
            json.dumps(summary, indent=2) + "\n", encoding="utf-8"
        )

        print(f"Profiled {KERNEL} as a regular user.")
        for metric, rows in metrics.items():
            for row in rows:
                print(f"{metric}: {row['value']} {row['unit']}")
        print(f"Saved and reopened {relative_output / REPORT_NAME}")
        print(f"Exported and validated {relative_output / CSV_NAME}")
        return 0
    except (ProfileError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
