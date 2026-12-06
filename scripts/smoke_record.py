#!/usr/bin/env python3
"""Execute one smoke target and emit a validated, non-performance JSON record."""

import argparse
import json
import math
import re
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCHEMA_VERSION = 1
SPECS = {
    "cuda": {
        "binary": Path("build/fedora-cuda/smoke/cuda_smoke"),
        "elements": 256,
        "value_type": "int32",
    },
    "kokkos": {
        "binary": Path("build/fedora-cuda/smoke/kokkos_smoke"),
        "elements": 257,
        "value_type": "FP64",
    },
}


class RecordError(RuntimeError):
    """The smoke target or record generation failed."""


def validate_application_output(implementation, stdout):
    expected = SPECS[implementation]["elements"]
    if implementation == "cuda":
        match = re.search(r"Validated all (\d+) values successfully\.", stdout)
        if match is None:
            raise RecordError("CUDA smoke output lacks a successful validation marker")
        validated_elements = int(match.group(1))
    else:
        match = re.search(r"Validated (\d+) values; reduction = (\d+(?:\.\d+)?)", stdout)
        if match is None:
            raise RecordError("Kokkos smoke output lacks successful validation and reduction markers")
        validated_elements = int(match.group(1))
        reduction = float(match.group(2))
        if reduction != 65792.0:
            raise RecordError(f"Kokkos reduction mismatch: expected 65792, got {match.group(2)}")
        if "Kokkos initialization, parallel execution, reduction, and finalization passed" not in stdout:
            raise RecordError("Kokkos smoke output lacks its lifecycle success marker")

    if validated_elements != expected:
        raise RecordError(
            f"{implementation} validated {validated_elements} elements; expected {expected}"
        )
    return validated_elements


def execute(arguments, timeout, cwd=ROOT):
    try:
        return subprocess.run(
            [str(argument) for argument in arguments],
            cwd=cwd,
            text=True,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise RecordError(f"Command timed out: {arguments[0]}") from error
    except OSError as error:
        raise RecordError(f"Could not execute {arguments[0]}: {error}") from error


def source_state(timeout):
    commit = execute(["git", "rev-parse", "HEAD"], timeout)
    status = execute(["git", "status", "--porcelain"], timeout)
    if commit.returncode or status.returncode:
        raise RecordError("Could not determine the source revision and working-tree state")
    revision = commit.stdout.strip()
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise RecordError("Git returned an invalid full source revision")
    return revision, bool(status.stdout.strip())


def resolve_output(path):
    candidate = path if path.is_absolute() else ROOT / path
    resolved = candidate.resolve()
    try:
        relative = resolved.relative_to(ROOT.resolve())
    except ValueError as error:
        raise RecordError("Output must remain inside the repository") from error
    if not relative.parts or relative.parts[0] not in {"run", "results"}:
        raise RecordError("Output must be beneath run/ or results/")
    return resolved


def build_record(implementation, elapsed_seconds, revision, source_dirty):
    if not math.isfinite(elapsed_seconds) or elapsed_seconds <= 0:
        raise RecordError("Process wall time must be a finite positive number")
    spec = SPECS[implementation]
    return {
        "schema_version": SCHEMA_VERSION,
        "kernel": "smoke",
        "implementation": implementation,
        "comparison_level": "dummy",
        "variant": "smoke",
        "problem_size": spec["elements"],
        "problem_size_unit": "elements",
        "value_type": spec["value_type"],
        "validation": True,
        "validated_elements": spec["elements"],
        "source_revision": revision,
        "source_dirty": source_dirty,
        "process_wall_seconds": round(elapsed_seconds, 9),
        "process_wall_scope": "whole_smoke_process",
        "performance_result": False,
    }


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--implementation", choices=tuple(SPECS), required=True)
    parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="new JSON output path beneath run/ or results/",
    )
    parser.add_argument(
        "--timeout",
        type=float,
        default=60,
        help="timeout in seconds for each command (default: %(default)s)",
    )
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive")
    return args


def main():
    args = parse_args()
    try:
        output = resolve_output(args.output)
        if output.exists():
            raise RecordError(f"Refusing to overwrite an existing record: {args.output}")
        binary = ROOT / SPECS[args.implementation]["binary"]
        if not binary.is_file():
            raise RecordError(
                f"Missing {args.implementation} smoke binary: {SPECS[args.implementation]['binary']}"
            )

        revision, dirty = source_state(args.timeout)
        started = time.perf_counter()
        result = execute([binary], args.timeout)
        elapsed = time.perf_counter() - started
        if result.returncode:
            details = (result.stdout + result.stderr).strip()
            raise RecordError(
                f"{args.implementation} smoke exited with status {result.returncode}"
                + (f":\n{details}" if details else "")
            )
        validate_application_output(args.implementation, result.stdout)
        record = build_record(args.implementation, elapsed, revision, dirty)
        encoded = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"

        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(encoded, encoding="utf-8")
        sys.stdout.write(encoded)
        return 0
    except RecordError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
