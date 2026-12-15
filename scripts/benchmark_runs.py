#!/usr/bin/env python3
"""Shared discovery of self-describing benchmark run directories."""

from pathlib import Path


def discover_runs(root, required_files, input_ids=None, explicit_paths=None):
    """Return complete runs and automatically skipped incomplete directories."""
    required_files = tuple(required_files)
    input_ids = tuple(input_ids or ())
    explicit_paths = tuple(explicit_paths or ())

    if input_ids and explicit_paths:
        raise ValueError("Use either explicit run paths or --inputs, not both")

    selected = bool(input_ids or explicit_paths)
    if explicit_paths:
        candidates = [Path(path) for path in explicit_paths]
    elif input_ids:
        candidates = [root / input_id for input_id in input_ids]
    else:
        if not root.is_dir():
            raise FileNotFoundError(f"Run root does not exist: {root}")
        candidates = sorted(
            (path for path in root.iterdir() if path.is_dir()),
            key=lambda path: path.name,
        )

    runs = []
    skipped = []
    for path in candidates:
        missing = [name for name in required_files if not (path / name).is_file()]
        if not missing:
            runs.append(path)
        elif selected:
            raise ValueError(f"{path}: missing required files: {', '.join(missing)}")
        else:
            skipped.append((path, missing))

    if not runs:
        raise ValueError(f"No complete benchmark runs found under {root}")

    return runs, skipped
