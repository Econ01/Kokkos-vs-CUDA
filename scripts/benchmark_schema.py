#!/usr/bin/env python3
"""Emit synthetic benchmark fixtures and validate raw, summary, and JUBE schemas."""

import argparse
import csv
import json
import math
import re
import statistics
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

if __package__:
    from .environment_manifest import ManifestError, file_sha256, validate_manifest_file
else:
    from environment_manifest import ManifestError, file_sha256, validate_manifest_file


ROOT = Path(__file__).resolve().parents[1]
TIMING_METHOD = "steady_clock_device_synchronized"
RAW_FIELDS = (
    "schema_version",
    "record_type",
    "run_id",
    "kernel",
    "implementation",
    "comparison_level",
    "variant_id",
    "input_id",
    "input_sha256",
    "precision",
    "warmup_launches",
    "sequence_index",
    "abba_block",
    "abba_position",
    "batch_launches",
    "batch_seconds",
    "batch_time_unit",
    "timing_method",
    "validation",
    "validation_atol",
    "validation_rtol",
    "source_commit",
    "source_dirty",
    "environment_manifest",
    "environment_sha256",
)
SUMMARY_FIELDS = (
    "schema_version",
    "record_type",
    "run_id",
    "kernel",
    "implementation",
    "comparison_level",
    "variant_id",
    "input_id",
    "precision",
    "sample_count",
    "warmup_launches",
    "batch_launches",
    "median_batch_seconds",
    "iqr_batch_seconds",
    "min_batch_seconds",
    "max_batch_seconds",
    "per_launch_seconds",
    "batch_time_unit",
    "timing_method",
    "validation",
    "validation_atol",
    "validation_rtol",
    "derived_metric_name",
    "derived_metric_value",
    "derived_metric_unit",
    "source_commit",
    "source_dirty",
    "environment_manifest",
    "environment_sha256",
    "raw_records_sha256",
)
RAW_CSV_COLUMNS = [f"{field}_json" for field in RAW_FIELDS]
SUMMARY_CSV_COLUMNS = list(SUMMARY_FIELDS)
ID_PATTERN = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
KERNEL_METRICS = {
    "stream": ("effective_bandwidth", "GB/s"),
    "stencil": ("mlup_per_second", "MLUP/s"),
    "spmv": ("gflop_per_second", "GFLOP/s"),
}


class BenchmarkError(RuntimeError):
    """A benchmark record or artifact violates the frozen schema."""


def require_keys(record, expected, context):
    expected = set(expected)
    if not isinstance(record, dict) or set(record) != expected:
        actual = set(record) if isinstance(record, dict) else set()
        missing = expected - actual
        extra = actual - expected
        details = []
        if missing:
            details.append(f"missing {', '.join(sorted(missing))}")
        if extra:
            details.append(f"unknown {', '.join(sorted(extra))}")
        if not details:
            details.append("must be an object")
        raise BenchmarkError(f"{context}: {'; '.join(details)}")


def require_type(record, field, expected, context):
    if type(record[field]) is not expected:
        raise BenchmarkError(f"{context}.{field} must be {expected.__name__}")


def require_id(value, context):
    if type(value) is not str or not ID_PATTERN.fullmatch(value):
        raise BenchmarkError(f"{context} must be a stable identifier using letters, digits, '.', '_' or '-'")


def require_relative_path(value, context):
    if type(value) is not str:
        raise BenchmarkError(f"{context} must be a relative path")
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise BenchmarkError(f"{context} must be a safe repository-relative path")


def require_hash(value, context, length=64):
    if type(value) is not str or not re.fullmatch(rf"[0-9a-f]{{{length}}}", value):
        raise BenchmarkError(f"{context} must be {length} lowercase hexadecimal characters")


def require_finite(value, context, positive=False, nonnegative=False):
    if not math.isfinite(value):
        raise BenchmarkError(f"{context} must be finite")
    if positive and value <= 0:
        raise BenchmarkError(f"{context} must be positive")
    if nonnegative and value < 0:
        raise BenchmarkError(f"{context} must be nonnegative")


def validate_common_fields(record, context, authoritative):
    require_type(record, "schema_version", int, context)
    if record["schema_version"] != 1:
        raise BenchmarkError(f"{context}.schema_version must be 1")
    require_type(record, "record_type", str, context)
    if record["record_type"] not in {"fixture", "measurement"}:
        raise BenchmarkError(f"{context}.record_type must be fixture or measurement")
    for field in ("run_id", "kernel", "implementation", "comparison_level", "variant_id", "input_id"):
        require_id(record[field], f"{context}.{field}")
    if record["kernel"] not in KERNEL_METRICS:
        raise BenchmarkError(f"{context}.kernel is unsupported")
    if record["implementation"] not in {"cuda", "kokkos"}:
        raise BenchmarkError(f"{context}.implementation must be cuda or kokkos")
    if record["comparison_level"] not in {"baseline", "tuned"}:
        raise BenchmarkError(f"{context}.comparison_level must be baseline or tuned")
    if (record["comparison_level"] == "baseline") != (record["variant_id"] == "baseline"):
        raise BenchmarkError(f"{context} baseline records must use variant_id=baseline and tuned records must not")
    require_type(record, "precision", str, context)
    if record["precision"] != "FP64":
        raise BenchmarkError(f"{context}.precision must be FP64")
    require_type(record, "warmup_launches", int, context)
    if record["warmup_launches"] < 0:
        raise BenchmarkError(f"{context}.warmup_launches must be nonnegative")
    require_type(record, "batch_launches", int, context)
    if record["batch_launches"] < 1:
        raise BenchmarkError(f"{context}.batch_launches must be positive")
    require_type(record, "batch_time_unit", str, context)
    if record["batch_time_unit"] != "s":
        raise BenchmarkError(f"{context}.batch_time_unit must be 's'")
    require_type(record, "timing_method", str, context)
    if record["timing_method"] != TIMING_METHOD:
        raise BenchmarkError(f"{context}.timing_method must be {TIMING_METHOD}")
    require_type(record, "validation", bool, context)
    if record["validation"] is not True:
        raise BenchmarkError(f"{context}.validation must be true")
    for field in ("validation_atol", "validation_rtol"):
        require_type(record, field, float, context)
        require_finite(record[field], f"{context}.{field}", nonnegative=True)
    require_hash(record["source_commit"], f"{context}.source_commit", length=40)
    require_type(record, "source_dirty", bool, context)
    require_relative_path(record["environment_manifest"], f"{context}.environment_manifest")
    require_hash(record["environment_sha256"], f"{context}.environment_sha256")
    if authoritative:
        if record["record_type"] != "measurement":
            raise BenchmarkError(f"{context}.record_type must be measurement for authoritative data")
        if record["source_dirty"]:
            raise BenchmarkError(f"{context} authoritative data requires a clean source tree")
        if record["warmup_launches"] != 10:
            raise BenchmarkError(f"{context} authoritative data requires 10 warm-up launches")


def validate_raw_record(record, authoritative=False):
    context = f"raw:{record.get('run_id', '<unknown>')}" if isinstance(record, dict) else "raw"
    require_keys(record, RAW_FIELDS, context)
    validate_common_fields(record, context, authoritative)
    for field in ("sequence_index", "abba_block", "abba_position"):
        require_type(record, field, int, context)
        if record[field] < 0:
            raise BenchmarkError(f"{context}.{field} must be nonnegative")
    if record["abba_position"] > 3:
        raise BenchmarkError(f"{context}.abba_position must be between 0 and 3")
    require_hash(record["input_sha256"], f"{context}.input_sha256")
    require_type(record, "batch_seconds", float, context)
    require_finite(record["batch_seconds"], f"{context}.batch_seconds", positive=True)


def validate_summary_record(record, authoritative=False):
    context = f"summary:{record.get('run_id', '<unknown>')}" if isinstance(record, dict) else "summary"
    require_keys(record, SUMMARY_FIELDS, context)
    validate_common_fields(record, context, authoritative)
    require_type(record, "sample_count", int, context)
    if record["sample_count"] < 1:
        raise BenchmarkError(f"{context}.sample_count must be positive")
    if authoritative and record["sample_count"] < 30:
        raise BenchmarkError(f"{context} authoritative data requires at least 30 measured batches")
    for field in (
        "median_batch_seconds",
        "iqr_batch_seconds",
        "min_batch_seconds",
        "max_batch_seconds",
        "per_launch_seconds",
        "derived_metric_value",
    ):
        require_type(record, field, float, context)
        require_finite(record[field], f"{context}.{field}")
    for field in ("median_batch_seconds", "min_batch_seconds", "max_batch_seconds", "per_launch_seconds"):
        require_finite(record[field], f"{context}.{field}", positive=True)
    require_finite(record["iqr_batch_seconds"], f"{context}.iqr_batch_seconds", nonnegative=True)
    require_finite(record["derived_metric_value"], f"{context}.derived_metric_value", nonnegative=True)
    if not record["min_batch_seconds"] <= record["median_batch_seconds"] <= record["max_batch_seconds"]:
        raise BenchmarkError(f"{context} median must lie between minimum and maximum")
    expected_per_launch = record["median_batch_seconds"] / record["batch_launches"]
    if not math.isclose(record["per_launch_seconds"], expected_per_launch, rel_tol=1e-12, abs_tol=1e-15):
        raise BenchmarkError(f"{context}.per_launch_seconds does not match median/batch_launches")
    expected_name, expected_unit = KERNEL_METRICS[record["kernel"]]
    if record["derived_metric_name"] != expected_name:
        raise BenchmarkError(f"{context}.derived_metric_name must be {expected_name}")
    if record["derived_metric_unit"] != expected_unit:
        raise BenchmarkError(f"{context}.derived_metric_unit must be {expected_unit}")
    require_hash(record["raw_records_sha256"], f"{context}.raw_records_sha256")


def csv_scalar(value):
    if type(value) is bool:
        return "true" if value else "false"
    return str(value)


def read_jsonl(path):
    records = []
    try:
        with path.open(encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError as error:
                    raise BenchmarkError(f"Invalid JSON at {path}:{line_number}: {error}") from error
    except OSError as error:
        raise BenchmarkError(f"Could not read raw records {path}: {error}") from error
    return records


def read_csv(path, columns):
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != columns:
                raise BenchmarkError(f"CSV columns do not match the frozen schema: {path}")
            rows = list(reader)
    except OSError as error:
        raise BenchmarkError(f"Could not read CSV {path}: {error}") from error
    for row_number, row in enumerate(rows, start=2):
        if None in row or any(value is None or value == "" for value in row.values()):
            raise BenchmarkError(f"Missing or empty CSV field at {path}:{row_number}")
    return rows


def validate_raw_csv(path, raw_records):
    rows = read_csv(path, RAW_CSV_COLUMNS)
    if len(rows) != len(raw_records):
        raise BenchmarkError("JUBE CSV row count does not match raw batch count")
    raw_by_key = {
        (record["run_id"], record["kernel"], record["implementation"], record["sequence_index"]): record
        for record in raw_records
    }
    if len(raw_by_key) != len(raw_records):
        raise BenchmarkError("Raw batch identity is not unique")
    for row in rows:
        try:
            key = (
                row["run_id_json"],
                row["kernel_json"],
                row["implementation_json"],
                int(row["sequence_index_json"]),
            )
        except ValueError as error:
            raise BenchmarkError("sequence_index_json must be an integer") from error
        if key not in raw_by_key:
            raise BenchmarkError(f"JUBE CSV contains an unknown raw record: {key}")
        record = raw_by_key[key]
        for field in RAW_FIELDS:
            actual = row[f"{field}_json"]
            expected = csv_scalar(record[field])
            if type(record[field]) is float:
                try:
                    matches = float(actual) == record[field]
                except ValueError:
                    matches = False
            else:
                matches = actual == expected
            if not matches:
                raise BenchmarkError(f"JUBE CSV mismatch for {key}: {field}")
    return rows


def validate_summary_csv(path, summaries):
    rows = read_csv(path, SUMMARY_CSV_COLUMNS)
    if len(rows) != len(summaries):
        raise BenchmarkError("Summary CSV row count does not match summary JSON")
    by_key = {
        (record["run_id"], record["kernel"], record["implementation"]): record
        for record in summaries
    }
    for row in rows:
        key = (row["run_id"], row["kernel"], row["implementation"])
        if key not in by_key:
            raise BenchmarkError(f"Summary CSV contains an unknown configuration: {key}")
        record = by_key[key]
        for field in SUMMARY_FIELDS:
            actual = row[field]
            if type(record[field]) is float:
                try:
                    matches = float(actual) == record[field]
                except ValueError:
                    matches = False
            else:
                matches = actual == csv_scalar(record[field])
            if not matches:
                raise BenchmarkError(f"Summary CSV mismatch for {key}: {field}")


def configuration_key(record, include_implementation=True):
    key = (
        record["run_id"],
        record["kernel"],
        record["comparison_level"],
        record["variant_id"],
        record["input_id"],
    )
    return key + (record["implementation"],) if include_implementation else key


def validate_abba(raw_records, authoritative):
    by_run = {}
    for record in raw_records:
        by_run.setdefault(record["run_id"], []).append(record)
    for run_id, records in by_run.items():
        sequences = sorted(record["sequence_index"] for record in records)
        if sequences != list(range(len(records))):
            raise BenchmarkError(f"{run_id}: sequence_index values must be unique and contiguous")
        blocks = {}
        for record in records:
            blocks.setdefault(record["abba_block"], []).append(record)
        for block, block_records in blocks.items():
            if len(block_records) != 4 or {r["abba_position"] for r in block_records} != {0, 1, 2, 3}:
                raise BenchmarkError(f"{run_id}: ABBA block {block} must contain positions 0, 1, 2, 3")
            ordered = sorted(block_records, key=lambda record: record["abba_position"])
            if [record["abba_position"] for record in ordered] != [0, 1, 2, 3]:
                raise BenchmarkError(f"{run_id}: ABBA block {block} has inconsistent sequence ordering")
            if ordered[0]["implementation"] != ordered[3]["implementation"]:
                raise BenchmarkError(f"{run_id}: ABBA block {block} has inconsistent A implementation")
            if ordered[1]["implementation"] != ordered[2]["implementation"]:
                raise BenchmarkError(f"{run_id}: ABBA block {block} has inconsistent B implementation")
            if ordered[0]["implementation"] == ordered[1]["implementation"]:
                raise BenchmarkError(f"{run_id}: ABBA positions must alternate implementations")
            configurations = {configuration_key(record, include_implementation=False) for record in ordered}
            if len(configurations) != 1:
                raise BenchmarkError(f"{run_id}: ABBA block {block} mixes configurations")
            if len({record["batch_launches"] for record in ordered}) != 1:
                raise BenchmarkError(f"{run_id}: ABBA block {block} mixes batch launch counts")
            if [record["sequence_index"] for record in ordered] != list(range(4 * block, 4 * block + 4)):
                raise BenchmarkError(f"{run_id}: ABBA block {block} sequence does not match its positions")
        if authoritative:
            counts = {implementation: 0 for implementation in ("cuda", "kokkos")}
            for record in records:
                counts[record["implementation"]] += 1
            if (
                counts["cuda"] != counts["kokkos"]
                or counts["cuda"] < 30
                or counts["cuda"] % 2
            ):
                raise BenchmarkError(
                    f"{run_id}: authoritative runs require at least 30 equal, even batch counts per implementation"
                )


def statistics_for(records):
    values = [record["batch_seconds"] for record in records]
    quartiles = (
        statistics.quantiles(values, n=4, method="inclusive")
        if len(values) > 1
        else [values[0], values[0], values[0]]
    )
    return {
        "median_batch_seconds": statistics.median(values),
        "iqr_batch_seconds": quartiles[2] - quartiles[0],
        "min_batch_seconds": min(values),
        "max_batch_seconds": max(values),
    }


def validate_summary_against_raw(summary, raw_records):
    key = configuration_key(summary)
    matches = [record for record in raw_records if configuration_key(record) == key]
    if len(matches) != summary["sample_count"]:
        raise BenchmarkError(f"{key}: summary sample_count does not match raw records")
    for field in (
        "record_type",
        "warmup_launches",
        "batch_launches",
        "batch_time_unit",
        "timing_method",
        "validation",
        "validation_atol",
        "validation_rtol",
        "source_commit",
        "source_dirty",
        "environment_manifest",
        "environment_sha256",
    ):
        if len({record[field] for record in matches}) != 1 or matches[0][field] != summary[field]:
            raise BenchmarkError(f"{key}: summary {field} is inconsistent with raw records")
    for field, value in statistics_for(matches).items():
        if not math.isclose(summary[field], value, rel_tol=1e-12, abs_tol=1e-15):
            raise BenchmarkError(f"{key}: summary {field} is inconsistent with raw records")


def validate_run(directory, authoritative=False):
    directory = directory.resolve()
    raw_path = directory / "raw/batches.jsonl"
    raw_records = read_jsonl(raw_path)
    if not raw_records:
        raise BenchmarkError("Raw batch file is empty")
    for record in raw_records:
        validate_raw_record(record, authoritative=authoritative)
    validate_abba(raw_records, authoritative)
    raw_hash = file_sha256(raw_path)
    validate_raw_csv(directory / "result/benchmark_batches.dat", raw_records)

    manifest_paths = {record["environment_manifest"] for record in raw_records}
    if len(manifest_paths) != 1:
        raise BenchmarkError("A result group must reference exactly one environment manifest")
    manifest_path = ROOT / next(iter(manifest_paths))
    manifest = validate_manifest_file(manifest_path)
    expected_environment_hash = file_sha256(manifest_path)
    for record in raw_records:
        if record["environment_sha256"] != expected_environment_hash:
            raise BenchmarkError("Raw record environment SHA-256 mismatch")
        if record["source_commit"] != manifest["source"]["commit"]:
            raise BenchmarkError("Raw record and environment manifest source commits differ")
        if record["source_dirty"] != manifest["source"]["dirty"]:
            raise BenchmarkError("Raw record and environment manifest dirty states differ")
        if authoritative and manifest["source"]["dirty"]:
            raise BenchmarkError("Authoritative data requires a clean-source environment manifest")
        if authoritative and manifest["manifest_status"] == "fixture":
            raise BenchmarkError("Authoritative data cannot reference a fixture environment manifest")

    summary_path = directory / "summary/configurations.json"
    try:
        summaries = json.loads(summary_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise BenchmarkError(f"Could not read summaries {summary_path}: {error}") from error
    if not isinstance(summaries, list) or not summaries:
        raise BenchmarkError("Summary JSON must be a nonempty array")
    for summary in summaries:
        validate_summary_record(summary, authoritative=authoritative)
    summary_keys = [configuration_key(summary) for summary in summaries]
    if len(set(summary_keys)) != len(summaries):
        raise BenchmarkError("Summary configurations must be unique objects")
    for summary in summaries:
        if summary["raw_records_sha256"] != raw_hash:
            raise BenchmarkError("Summary raw_records_sha256 mismatch")
        validate_summary_against_raw(summary, raw_records)
    validate_summary_csv(directory / "summary/configurations.csv", summaries)
    return raw_records, summaries


def source_state():
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, capture_output=True, check=True
    ).stdout.strip()
    dirty = bool(
        subprocess.run(
            ["git", "status", "--porcelain"], cwd=ROOT, text=True, capture_output=True, check=True
        ).stdout.strip()
    )
    return commit, dirty


def fixture_manifest(commit, dirty):
    return {
        "schema_version": 1,
        "manifest_status": "fixture",
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "platform": {
            "role": "fedora-cuda",
            "os": "Fedora Linux 45",
            "kernel": "fixture-kernel",
            "glibc": "fixture-glibc",
        },
        "source": {"commit": commit, "dirty": dirty},
        "hardware": {"gpu": "Fixture RTX 4080 Laptop GPU", "vram": "12282 MiB", "compute_capability": "8.9"},
        "nvidia": {
            "driver": "fixture-driver",
            "cuda_toolkit": "fixture-toolkit",
            "nvcc": "fixture-nvcc",
            "installation_method": "fixture",
            "repository_distribution": "fixture",
        },
        "toolchain": {
            "host_compiler": "fixture-host-compiler",
            "cmake": "fixture-cmake",
            "generator": "Ninja",
            "ninja": "fixture-ninja",
            "nvcc_ccbin": "",
        },
        "kokkos": {
            "version": "5.2.2",
            "archive_url": "https://github.com/kokkos/kokkos/releases/download/5.2.2/kokkos-5.2.2.tar.gz",
            "sha256": "d6557aaef39302282a15f9c770433d1fcdf4e961dfd6d9ed726b9d0d0f546b9f",
            "backends": ["Serial", "CUDA"],
            "cuda_architecture": "89",
            "cuda_compilation_method": "fixture",
        },
        "python": {
            "version": "fixture-python",
            "jube": "2.7.1",
            "lock_file": "requirements/fedora-lock.txt",
            "lock_sha256": file_sha256(ROOT / "requirements/fedora-lock.txt"),
        },
        "build": {"preset": "fedora-cuda", "build_type": "Release", "cxx_standard": 20, "fast_math": False},
        "compatibility": {
            "nvidia_qualified_os": False,
            "notes": ["Synthetic schema fixture; not an environment freeze."],
        },
        "benchmark_conditions": {
            "ac_power": True,
            "other_gpu_workloads": False,
            "power_mode": "fixture",
            "notes": ["Synthetic values only; no benchmark was executed."],
        },
    }


def emit_fixtures(directory):
    candidate = directory if directory.is_absolute() else ROOT / directory
    output = candidate.resolve()
    try:
        relative = output.relative_to(ROOT.resolve())
    except ValueError as error:
        raise BenchmarkError("Fixture output must remain inside the repository") from error
    if not relative.parts or relative.parts[0] not in {"run", "results"}:
        raise BenchmarkError("Fixture output must be beneath run/ or results/")
    targets = [
        output / "environment.json",
        output / "raw/batches.jsonl",
        output / "summary/configurations.json",
        output / "summary/configurations.csv",
    ]
    if any(path.exists() for path in targets):
        raise BenchmarkError("Refusing to overwrite existing fixture artifacts")
    (output / "raw").mkdir(parents=True, exist_ok=True)
    (output / "summary").mkdir(parents=True, exist_ok=True)

    commit, dirty = source_state()
    manifest_path = output / "environment.json"
    manifest_path.write_text(json.dumps(fixture_manifest(commit, dirty), indent=2) + "\n", encoding="utf-8")
    environment_manifest = relative.joinpath("environment.json").as_posix()
    environment_hash = file_sha256(manifest_path)

    raw_records = []
    fixture_specs = {
        "stream": {"input": "stream-small", "launches": 4, "base": 0.004, "rtol": 1e-12},
        "stencil": {"input": "stencil-8x9x10", "launches": 1, "base": 0.006, "rtol": 1e-12},
        "spmv": {"input": "spmv-small-csr", "launches": 8, "base": 0.002, "rtol": 1e-10},
    }
    for kernel, spec in fixture_specs.items():
        input_hash = hashlib_sha256_text(spec["input"])
        for position, implementation in enumerate(("kokkos", "cuda", "cuda", "kokkos")):
            seconds = spec["base"] * (1.0 + 0.01 * position) * (1.05 if implementation == "kokkos" else 1.0)
            raw_records.append(
                {
                    "schema_version": 1,
                    "record_type": "fixture",
                    "run_id": f"fixture-{kernel}",
                    "kernel": kernel,
                    "implementation": implementation,
                    "comparison_level": "baseline",
                    "variant_id": "baseline",
                    "input_id": spec["input"],
                    "input_sha256": input_hash,
                    "precision": "FP64",
                    "warmup_launches": 10,
                    "sequence_index": position,
                    "abba_block": 0,
                    "abba_position": position,
                    "batch_launches": spec["launches"],
                    "batch_seconds": seconds,
                    "batch_time_unit": "s",
                    "timing_method": TIMING_METHOD,
                    "validation": True,
                    "validation_atol": 1e-12,
                    "validation_rtol": spec["rtol"],
                    "source_commit": commit,
                    "source_dirty": dirty,
                    "environment_manifest": environment_manifest,
                    "environment_sha256": environment_hash,
                }
            )

    raw_path = output / "raw/batches.jsonl"
    raw_path.write_text(
        "".join(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n" for record in raw_records),
        encoding="utf-8",
    )
    raw_hash = file_sha256(raw_path)

    summaries = []
    groups = {}
    for record in raw_records:
        groups.setdefault(configuration_key(record), []).append(record)
    for key in sorted(groups):
        records = groups[key]
        first = records[0]
        stats = statistics_for(records)
        metric_name, metric_unit = KERNEL_METRICS[first["kernel"]]
        summary = {
            "schema_version": 1,
            "record_type": "fixture",
            "run_id": first["run_id"],
            "kernel": first["kernel"],
            "implementation": first["implementation"],
            "comparison_level": "baseline",
            "variant_id": "baseline",
            "input_id": first["input_id"],
            "precision": "FP64",
            "sample_count": len(records),
            "warmup_launches": 10,
            "batch_launches": first["batch_launches"],
            **stats,
            "per_launch_seconds": stats["median_batch_seconds"] / first["batch_launches"],
            "batch_time_unit": "s",
            "timing_method": TIMING_METHOD,
            "validation": True,
            "validation_atol": first["validation_atol"],
            "validation_rtol": first["validation_rtol"],
            "derived_metric_name": metric_name,
            "derived_metric_value": 1.0,
            "derived_metric_unit": metric_unit,
            "source_commit": commit,
            "source_dirty": dirty,
            "environment_manifest": environment_manifest,
            "environment_sha256": environment_hash,
            "raw_records_sha256": raw_hash,
        }
        summaries.append(summary)

    summary_json = output / "summary/configurations.json"
    summary_json.write_text(json.dumps(summaries, indent=2) + "\n", encoding="utf-8")
    with (output / "summary/configurations.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SUMMARY_CSV_COLUMNS)
        writer.writeheader()
        for summary in summaries:
            writer.writerow({field: csv_scalar(summary[field]) for field in SUMMARY_FIELDS})

    print(f"Emitted 12 synthetic raw records and 6 summaries beneath {relative}")
    print("record_type=fixture; these are not performance measurements.")


def hashlib_sha256_text(text):
    import hashlib

    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def select_record(path, index):
    records = read_jsonl(path)
    if index < 0 or index >= len(records):
        raise BenchmarkError(f"Fixture index {index} is outside 0..{len(records) - 1}")
    record = records[index]
    validate_raw_record(record)
    print(json.dumps(record, sort_keys=True, separators=(",", ":")))


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="operation", required=True)
    emit = subparsers.add_parser("emit-fixtures", help="emit deterministic non-performance fixtures")
    emit.add_argument("--output-dir", type=Path, required=True)
    select = subparsers.add_parser("select-record", help="print one indexed raw fixture as JSON")
    select.add_argument("source", type=Path)
    select.add_argument("--index", type=int, required=True)
    validate = subparsers.add_parser("validate-run", help="validate raw, summary, manifest, and CSV artifacts")
    validate.add_argument("directory", type=Path)
    validate.add_argument("--authoritative", action="store_true")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        if args.operation == "emit-fixtures":
            emit_fixtures(args.output_dir)
        elif args.operation == "select-record":
            path = args.source if args.source.is_absolute() else ROOT / args.source
            select_record(path, args.index)
        else:
            directory = args.directory if args.directory.is_absolute() else ROOT / args.directory
            raw, summaries = validate_run(directory, authoritative=args.authoritative)
            print(f"Validated {len(raw)} raw records, {len(summaries)} summaries, and both CSV schemas.")
        return 0
    except (BenchmarkError, ManifestError, OSError, subprocess.CalledProcessError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
