#!/usr/bin/env python3
"""Run and validate the Fedora JUBE smoke workflow without benchmark results."""

import argparse
import csv
import hashlib
import json
import math
import re
import shlex
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
CONFIG = Path("benchmarks/jube/smoke.yaml")
JUBE = ROOT / ".venv/bin/jube"
CSV_NAME = "smoke_results.dat"
IMPLEMENTATIONS = {
    "cuda": {"elements": 256, "value_type": "int32"},
    "kokkos": {"elements": 257, "value_type": "FP64"},
}
RECORD_FIELDS = (
    "schema_version",
    "kernel",
    "implementation",
    "comparison_level",
    "variant",
    "problem_size",
    "problem_size_unit",
    "value_type",
    "validation",
    "validated_elements",
    "source_revision",
    "source_dirty",
    "process_wall_seconds",
    "process_wall_scope",
    "performance_result",
)
CSV_COLUMNS = [f"{field}_json" for field in RECORD_FIELDS[:10]]
CSV_COLUMNS += ["expected_elements"]
CSV_COLUMNS += [f"{field}_json" for field in RECORD_FIELDS[10:]]
CONFIG_KEYS = {
    "name",
    "outpath",
    "comment",
    "parameterset",
    "patternset",
    "step",
    "analyser",
    "result",
}


class SmokeError(RuntimeError):
    """A configuration, command, raw record, or result table is invalid."""


class UniqueKeyLoader(yaml.SafeLoader):
    """Safe YAML loader that rejects duplicate mapping keys."""


def construct_unique_mapping(loader, node, deep=False):
    loader.flatten_mapping(node)
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in mapping:
            raise yaml.constructor.ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                f"found duplicate key {key!r}",
                key_node.start_mark,
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


UniqueKeyLoader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, construct_unique_mapping
)


def load_config(path):
    try:
        data = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueKeyLoader)
    except (OSError, yaml.YAMLError) as error:
        raise SmokeError(f"Invalid YAML configuration {path}: {error}") from error
    validate_config(data)
    return data


def validate_config(data):
    if not isinstance(data, dict):
        raise SmokeError("Smoke YAML root must be a mapping")
    unknown = set(data) - CONFIG_KEYS
    if unknown:
        raise SmokeError(f"Unknown smoke YAML keys: {', '.join(sorted(unknown))}")
    required = CONFIG_KEYS - {"comment"}
    missing = required - set(data)
    if missing:
        raise SmokeError(f"Missing smoke YAML keys: {', '.join(sorted(missing))}")
    for key in ("name", "outpath"):
        if not isinstance(data[key], str) or not data[key]:
            raise SmokeError(f"Smoke YAML {key} must be a nonempty string")
    if not isinstance(data["parameterset"], list) or not data["parameterset"]:
        raise SmokeError("Smoke YAML parameterset must be a nonempty list")
    if not isinstance(data["patternset"], dict):
        raise SmokeError("Smoke YAML patternset must be a mapping")
    steps = data["step"]
    if not isinstance(steps, list):
        raise SmokeError("Smoke YAML step must be a list")
    by_name = {}
    for step in steps:
        if not isinstance(step, dict) or not isinstance(step.get("name"), str):
            raise SmokeError("Every smoke YAML step must be a mapping with a name")
        if step["name"] in by_name:
            raise SmokeError(f"Duplicate smoke step name: {step['name']}")
        by_name[step["name"]] = step
    if set(by_name) != {"configure", "build", "execute"}:
        raise SmokeError("Smoke workflow requires configure, build, and execute steps")
    if by_name["build"].get("depend") != "configure":
        raise SmokeError("The build step must depend on configure")
    if by_name["execute"].get("depend") != "build":
        raise SmokeError("The execute step must depend on build")
    analyser = data["analyser"]
    analysis = analyser.get("analyse") if isinstance(analyser, dict) else None
    if not isinstance(analysis, dict) or analysis.get("step") != "execute":
        raise SmokeError("Smoke analysis must read the execute step")
    result = data["result"]
    if not isinstance(result, dict) or not isinstance(result.get("table"), dict):
        raise SmokeError("Smoke YAML result must contain one table mapping")
    table = result["table"]
    if table.get("name") != "smoke_results" or table.get("style") != "csv":
        raise SmokeError("Smoke result table must be named smoke_results and use CSV style")
    if table.get("column") != CSV_COLUMNS:
        raise SmokeError("Smoke result columns do not match the stable Phase 5 schema")


def require_exact_type(record, field, expected_type):
    if type(record[field]) is not expected_type:
        raise SmokeError(
            f"{record.get('implementation', '<unknown>')}.{field} must be {expected_type.__name__}"
        )


def validate_record(record, implementation):
    if not isinstance(record, dict):
        raise SmokeError(f"{implementation} raw record must be a JSON object")
    if set(record) != set(RECORD_FIELDS):
        missing = set(RECORD_FIELDS) - set(record)
        extra = set(record) - set(RECORD_FIELDS)
        details = []
        if missing:
            details.append(f"missing {', '.join(sorted(missing))}")
        if extra:
            details.append(f"unknown {', '.join(sorted(extra))}")
        raise SmokeError(f"{implementation} raw record schema mismatch: {'; '.join(details)}")
    if record["implementation"] != implementation:
        raise SmokeError(f"Raw record implementation mismatch: {record['implementation']}")

    for field in ("schema_version", "problem_size", "validated_elements"):
        require_exact_type(record, field, int)
    for field in ("validation", "source_dirty", "performance_result"):
        require_exact_type(record, field, bool)
    require_exact_type(record, "process_wall_seconds", float)
    for field in (
        "kernel",
        "implementation",
        "comparison_level",
        "variant",
        "problem_size_unit",
        "value_type",
        "source_revision",
        "process_wall_scope",
    ):
        require_exact_type(record, field, str)

    expected = IMPLEMENTATIONS[implementation]
    constants = {
        "schema_version": 1,
        "kernel": "smoke",
        "comparison_level": "dummy",
        "variant": "smoke",
        "problem_size": expected["elements"],
        "problem_size_unit": "elements",
        "value_type": expected["value_type"],
        "validation": True,
        "validated_elements": expected["elements"],
        "process_wall_scope": "whole_smoke_process",
        "performance_result": False,
    }
    for field, value in constants.items():
        if record[field] != value:
            raise SmokeError(
                f"{implementation}.{field} must be {value!r}, got {record[field]!r}"
            )
    if not re.fullmatch(r"[0-9a-f]{40}", record["source_revision"]):
        raise SmokeError(f"{implementation}.source_revision must be a full lowercase Git hash")
    if not math.isfinite(record["process_wall_seconds"]) or record["process_wall_seconds"] <= 0:
        raise SmokeError(f"{implementation}.process_wall_seconds must be finite and positive")


def csv_scalar(value):
    if type(value) is bool:
        return "true" if value else "false"
    return str(value)


def validate_csv(path, records):
    try:
        with path.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if reader.fieldnames != CSV_COLUMNS:
                raise SmokeError(f"JUBE CSV columns do not match the stable schema: {path}")
            rows = list(reader)
    except OSError as error:
        raise SmokeError(f"Could not read JUBE CSV: {path}") from error
    if len(rows) != 2:
        raise SmokeError(f"JUBE CSV must contain exactly two records, found {len(rows)}")

    by_implementation = {}
    for row in rows:
        implementation = row["implementation_json"]
        if implementation not in IMPLEMENTATIONS:
            raise SmokeError(f"Unexpected implementation in JUBE CSV: {implementation}")
        if implementation in by_implementation:
            raise SmokeError(f"Duplicate implementation in JUBE CSV: {implementation}")
        if None in row or any(value is None or value == "" for value in row.values()):
            raise SmokeError(f"Missing or empty JUBE CSV field for {implementation}")
        record = records[implementation]
        for field in RECORD_FIELDS[:10] + RECORD_FIELDS[10:]:
            column = f"{field}_json"
            expected = csv_scalar(record[field])
            if field == "process_wall_seconds":
                try:
                    actual = float(row[column])
                except ValueError as error:
                    raise SmokeError("process_wall_seconds_json must be numeric") from error
                if not math.isclose(actual, record[field], rel_tol=0, abs_tol=1e-12):
                    raise SmokeError(f"CSV timing mismatch for {implementation}")
            elif row[column] != expected:
                raise SmokeError(
                    f"CSV field mismatch for {implementation}.{column}: "
                    f"expected {expected!r}, got {row[column]!r}"
                )
        expected_elements = str(IMPLEMENTATIONS[implementation]["elements"])
        if row["expected_elements"] != expected_elements:
            raise SmokeError(f"CSV expected_elements mismatch for {implementation}")
        by_implementation[implementation] = row
    return by_implementation


def validate_benchmark(directory):
    directory = directory.resolve()
    raw_directory = directory / "raw"
    try:
        raw_paths = sorted(raw_directory.glob("*.json"))
    except OSError as error:
        raise SmokeError(f"Could not inspect raw records: {raw_directory}") from error
    expected_names = {f"{implementation}.json" for implementation in IMPLEMENTATIONS}
    if {path.name for path in raw_paths} != expected_names:
        raise SmokeError("Raw directory must contain exactly cuda.json and kokkos.json")

    records = {}
    for implementation in IMPLEMENTATIONS:
        path = raw_directory / f"{implementation}.json"
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise SmokeError(f"Invalid raw JSON record: {path}") from error
        validate_record(record, implementation)
        records[implementation] = record

    revisions = {record["source_revision"] for record in records.values()}
    if len(revisions) != 1:
        raise SmokeError("Kokkos and CUDA records have different source revisions")
    dirty_states = {record["source_dirty"] for record in records.values()}
    if len(dirty_states) != 1:
        raise SmokeError("Kokkos and CUDA records have different source dirty states")
    rows = validate_csv(directory / "result" / CSV_NAME, records)
    return {"records": records, "rows": rows, "benchmark_dir": directory}


def resolve_repository_path(path, root_name):
    candidate = path if path.is_absolute() else ROOT / path
    resolved = candidate.resolve()
    try:
        relative = resolved.relative_to(ROOT.resolve())
    except ValueError as error:
        raise SmokeError(f"Path must remain inside the repository: {path}") from error
    if not relative.parts or relative.parts[0] != root_name:
        raise SmokeError(f"Path must be beneath {root_name}/: {path}")
    return relative, resolved


def execute(arguments, timeout, log_path=None):
    try:
        result = subprocess.run(
            [str(argument) for argument in arguments],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise SmokeError(f"Command timed out: {arguments[0]}") from error
    except OSError as error:
        raise SmokeError(f"Could not execute {arguments[0]}: {error}") from error
    if log_path is not None:
        text = shlex.join(str(argument) for argument in arguments)
        content = f"$ {text}\nExit status: {result.returncode}\n\n{result.stdout}{result.stderr}"
        log_path.write_text(content.replace(str(ROOT), "<repository>"), encoding="utf-8")
    sys.stdout.write(result.stdout)
    sys.stderr.write(result.stderr)
    if result.returncode:
        raise SmokeError(f"Command failed with exit status {result.returncode}: {arguments[0]}")
    return result


def artifact_metadata(path, retain_directory):
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "path": path.relative_to(retain_directory).as_posix(),
        "bytes": path.stat().st_size,
        "sha256": digest,
    }


def retain_evidence(validation, retain_path, readable_path):
    relative, retain_directory = resolve_repository_path(retain_path, "results")
    if retain_directory.exists() and not retain_directory.is_dir():
        raise SmokeError(f"Retention path is not a directory: {relative}")
    if retain_directory.exists() and any(retain_directory.iterdir()):
        raise SmokeError(f"Retention directory is not empty: {relative}")
    if not readable_path.is_file():
        raise SmokeError("Readable result output is missing; use the run subcommand")

    benchmark_dir = validation["benchmark_dir"]
    copies = {
        benchmark_dir / "raw/cuda.json": retain_directory / "raw/cuda.json",
        benchmark_dir / "raw/kokkos.json": retain_directory / "raw/kokkos.json",
        benchmark_dir / "result" / CSV_NAME: retain_directory / "jube_results.csv",
        readable_path: retain_directory / "jube_results.txt",
    }
    for source in copies:
        if not source.is_file():
            raise SmokeError(f"Cannot retain missing artifact: {source.name}")
    (retain_directory / "raw").mkdir(parents=True, exist_ok=False)
    for source, destination in copies.items():
        shutil.copyfile(source, destination)

    records = validation["records"]
    first = records["cuda"]
    summary = {
        "schema_version": 1,
        "captured_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "benchmark": "phase5_smoke",
        "configuration": CONFIG.as_posix(),
        "source": {
            "commit": first["source_revision"],
            "dirty": first["source_dirty"],
        },
        "validation": "passed",
        "record_count": len(records),
        "implementations": sorted(records),
        "timing_scope": "whole_smoke_process",
        "performance_results": False,
        "artifacts": {
            destination.relative_to(retain_directory).as_posix(): artifact_metadata(
                destination, retain_directory
            )
            for destination in copies.values()
        },
    }
    (retain_directory / "validation.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Retained smoke-only evidence in {relative}")


def run_workflow(args):
    load_config(ROOT / CONFIG)
    if not JUBE.is_file():
        raise SmokeError("Missing .venv/bin/jube; install the pinned Fedora environment")
    if args.outpath is None:
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        args.outpath = Path("run/jube-smoke") / timestamp
    relative_output, output = resolve_repository_path(args.outpath, "run")
    if output.exists() and not output.is_dir():
        raise SmokeError(f"JUBE output path is not a directory: {relative_output}")
    if output.exists() and any(output.iterdir()):
        raise SmokeError(f"JUBE output directory is not empty: {relative_output}")

    execute(
        [JUBE, "run", "-e", "--hide-animation", "--outpath", relative_output, CONFIG],
        args.timeout,
    )
    benchmark_dir = output / "000000"
    readable_path = benchmark_dir / "readable_results.txt"
    readable = execute(
        [JUBE, "result", relative_output, "--id", "0", "-a", "-s", "pretty"],
        args.timeout,
        benchmark_dir / "pretty-result-command.log",
    )
    readable_path.write_text(readable.stdout, encoding="utf-8")
    execute(
        [JUBE, "result", relative_output, "--id", "0", "-a", "-s", "csv"],
        args.timeout,
        benchmark_dir / "csv-result-command.log",
    )
    validation = validate_benchmark(benchmark_dir)
    print("Validated raw JSON and JUBE CSV records for Kokkos and CUDA.")
    if args.retain_dir is not None:
        retain_evidence(validation, args.retain_dir, readable_path)
    print(f"Disposable JUBE run: {relative_output / '000000'}")


def add_retention_argument(parser):
    parser.add_argument(
        "--retain-dir",
        type=Path,
        help="empty destination beneath results/ for compact non-performance evidence",
    )


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="operation", required=True)

    run_parser = subparsers.add_parser("run", help="run, analyse, and validate the smoke workflow")
    run_parser.add_argument("--outpath", type=Path, help="new output directory beneath run/")
    run_parser.add_argument("--timeout", type=float, default=300)
    add_retention_argument(run_parser)

    validate_parser = subparsers.add_parser("validate", help="revalidate an existing benchmark run")
    validate_parser.add_argument("benchmark_dir", type=Path)
    add_retention_argument(validate_parser)

    config_parser = subparsers.add_parser("validate-config", help="validate the smoke YAML schema")
    config_parser.add_argument("path", type=Path, nargs="?", default=CONFIG)
    args = parser.parse_args()
    if hasattr(args, "timeout") and args.timeout <= 0:
        parser.error("--timeout must be positive")
    return args


def main():
    args = parse_args()
    try:
        if args.operation == "run":
            run_workflow(args)
        elif args.operation == "validate":
            validation = validate_benchmark(args.benchmark_dir)
            print("Validated raw JSON and JUBE CSV records for Kokkos and CUDA.")
            if args.retain_dir is not None:
                retain_evidence(
                    validation,
                    args.retain_dir,
                    validation["benchmark_dir"] / "readable_results.txt",
                )
        else:
            path = args.path if args.path.is_absolute() else ROOT / args.path
            load_config(path)
            print(f"Smoke YAML schema and duplicate-key checks passed: {args.path}")
        return 0
    except SmokeError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
