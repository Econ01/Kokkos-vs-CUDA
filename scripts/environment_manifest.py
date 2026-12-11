#!/usr/bin/env python3
"""Validate project environment manifests and compute their SHA-256 checksums."""

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path, PurePosixPath


ROOT = Path(__file__).resolve().parents[1]
MANIFEST_KEYS = {
    "schema_version",
    "manifest_status",
    "captured_at_utc",
    "platform",
    "source",
    "hardware",
    "nvidia",
    "toolchain",
    "kokkos",
    "python",
    "build",
    "compatibility",
    "benchmark_conditions",
}
SECTIONS = {
    "platform": {"role", "os", "kernel", "glibc"},
    "source": {"commit", "dirty"},
    "hardware": {"gpu", "vram", "compute_capability"},
    "nvidia": {
        "driver",
        "cuda_toolkit",
        "nvcc",
        "installation_method",
        "repository_distribution",
    },
    "toolchain": {"host_compiler", "cmake", "generator", "ninja", "nvcc_ccbin"},
    "kokkos": {
        "version",
        "archive_url",
        "sha256",
        "backends",
        "cuda_architecture",
        "cuda_compilation_method",
    },
    "python": {"version", "jube", "lock_file", "lock_sha256"},
    "build": {"preset", "build_type", "cxx_standard", "fast_math"},
    "compatibility": {"nvidia_qualified_os", "notes"},
    "benchmark_conditions": {"ac_power", "other_gpu_workloads", "power_mode", "notes"},
}


class ManifestError(RuntimeError):
    """A manifest is malformed, inconsistent, or not authoritative."""


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def require_keys(mapping, expected, context):
    if not isinstance(mapping, dict) or set(mapping) != expected:
        actual = set(mapping) if isinstance(mapping, dict) else set()
        missing = expected - actual
        extra = actual - expected
        details = []
        if missing:
            details.append(f"missing {', '.join(sorted(missing))}")
        if extra:
            details.append(f"unknown {', '.join(sorted(extra))}")
        if not details:
            details.append("must be an object")
        raise ManifestError(f"{context}: {'; '.join(details)}")


def require_type(value, expected, context):
    if type(value) is not expected:
        raise ManifestError(f"{context} must be {expected.__name__}")


def require_nonempty_string(value, context):
    require_type(value, str, context)
    if not value.strip():
        raise ManifestError(f"{context} must not be empty")
    if "latest" in value.lower():
        raise ManifestError(f"{context} must contain an exact value, not 'latest'")


def require_relative_path(value, context):
    require_nonempty_string(value, context)
    path = PurePosixPath(value)
    if path.is_absolute() or ".." in path.parts or not path.parts:
        raise ManifestError(f"{context} must be a safe repository-relative path")


def reject_sensitive_text(value, context="manifest"):
    if isinstance(value, dict):
        for key, child in value.items():
            reject_sensitive_text(child, f"{context}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            reject_sensitive_text(child, f"{context}[{index}]")
    elif isinstance(value, str):
        if re.search(r"/home/|/Users/|BEGIN [A-Z ]*PRIVATE KEY", value):
            raise ManifestError(f"{context} contains a local path or private-key material")
        if re.search(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", value):
            raise ManifestError(f"{context} contains an IP address")


def validate_manifest(data, require_frozen=False):
    require_keys(data, MANIFEST_KEYS, "manifest")
    reject_sensitive_text(data)
    require_type(data["schema_version"], int, "schema_version")
    if data["schema_version"] != 1:
        raise ManifestError("schema_version must be 1")
    require_type(data["manifest_status"], str, "manifest_status")
    if data["manifest_status"] not in {"fixture", "frozen", "run"}:
        raise ManifestError("manifest_status must be fixture, frozen, or run")
    require_nonempty_string(data["captured_at_utc"], "captured_at_utc")
    try:
        datetime.strptime(data["captured_at_utc"], "%Y-%m-%dT%H:%M:%SZ")
    except ValueError as error:
        raise ManifestError("captured_at_utc must be UTC ISO 8601 with second precision") from error

    for section, keys in SECTIONS.items():
        require_keys(data[section], keys, section)

    for section, fields in {
        "platform": ("role", "os", "kernel", "glibc"),
        "hardware": ("gpu", "vram", "compute_capability"),
        "nvidia": (
            "driver",
            "cuda_toolkit",
            "nvcc",
            "installation_method",
            "repository_distribution",
        ),
        "toolchain": ("host_compiler", "cmake", "generator", "ninja"),
        "kokkos": ("version", "archive_url", "sha256", "cuda_architecture", "cuda_compilation_method"),
        "python": ("version", "jube", "lock_file", "lock_sha256"),
        "build": ("preset", "build_type"),
    }.items():
        for field in fields:
            require_nonempty_string(data[section][field], f"{section}.{field}")

    require_type(data["toolchain"]["nvcc_ccbin"], str, "toolchain.nvcc_ccbin")
    require_type(data["source"]["dirty"], bool, "source.dirty")
    require_type(data["build"]["cxx_standard"], int, "build.cxx_standard")
    require_type(data["build"]["fast_math"], bool, "build.fast_math")
    require_type(data["compatibility"]["nvidia_qualified_os"], bool, "compatibility.nvidia_qualified_os")
    require_type(data["benchmark_conditions"]["ac_power"], bool, "benchmark_conditions.ac_power")
    require_type(
        data["benchmark_conditions"]["other_gpu_workloads"],
        bool,
        "benchmark_conditions.other_gpu_workloads",
    )
    require_nonempty_string(data["benchmark_conditions"]["power_mode"], "benchmark_conditions.power_mode")
    for section in ("compatibility", "benchmark_conditions"):
        require_type(data[section]["notes"], list, f"{section}.notes")
        for index, note in enumerate(data[section]["notes"]):
            require_type(note, str, f"{section}.notes[{index}]")

    require_nonempty_string(data["source"]["commit"], "source.commit")
    if not re.fullmatch(r"[0-9a-f]{40}", data["source"]["commit"]):
        raise ManifestError("source.commit must be a full lowercase Git hash")
    for context, value in (
        ("kokkos.sha256", data["kokkos"]["sha256"]),
        ("python.lock_sha256", data["python"]["lock_sha256"]),
    ):
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            raise ManifestError(f"{context} must be a lowercase SHA-256 hash")
    require_relative_path(data["python"]["lock_file"], "python.lock_file")
    require_type(data["kokkos"]["backends"], list, "kokkos.backends")
    if data["kokkos"]["backends"] != ["Serial", "CUDA"]:
        raise ManifestError("kokkos.backends must be ['Serial', 'CUDA']")
    if data["hardware"]["compute_capability"] != "8.9":
        raise ManifestError("hardware.compute_capability must be 8.9")
    if data["kokkos"]["cuda_architecture"] != "89":
        raise ManifestError("kokkos.cuda_architecture must be '89'")
    if data["build"]["build_type"] != "Release":
        raise ManifestError("build.build_type must be Release")
    if data["build"]["cxx_standard"] != 20:
        raise ManifestError("build.cxx_standard must be 20")
    if data["build"]["fast_math"] is not False:
        raise ManifestError("build.fast_math must be false")
    if data["toolchain"]["generator"] != "Ninja":
        raise ManifestError("toolchain.generator must be Ninja")

    if require_frozen:
        if data["manifest_status"] != "frozen":
            raise ManifestError("An authoritative pre-STREAM manifest must have manifest_status=frozen")
        if data["source"]["dirty"] is not False:
            raise ManifestError("A frozen manifest requires a clean source tree")


def validate_manifest_file(path, require_frozen=False):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise ManifestError(f"Could not read manifest {path}: {error}") from error
    validate_manifest(data, require_frozen=require_frozen)

    lock_file = ROOT / data["python"]["lock_file"]
    try:
        actual_lock_hash = file_sha256(lock_file)
    except OSError as error:
        raise ManifestError(f"Could not hash Python lock file {lock_file}: {error}") from error
    if actual_lock_hash != data["python"]["lock_sha256"]:
        raise ManifestError("python.lock_sha256 does not match the recorded lock file")
    return data


def parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--frozen", action="store_true", help="require a frozen, clean-source manifest")
    return parser.parse_args()


def main():
    args = parse_args()
    try:
        path = args.manifest if args.manifest.is_absolute() else ROOT / args.manifest
        data = validate_manifest_file(path, require_frozen=args.frozen)
        print(f"Environment manifest passed: {args.manifest}")
        print(f"SHA-256: {file_sha256(path)}")
        print(f"Status: {data['manifest_status']}; source dirty: {str(data['source']['dirty']).lower()}")
        return 0
    except (ManifestError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
