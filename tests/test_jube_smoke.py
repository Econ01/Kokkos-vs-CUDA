import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.jube_smoke import (
    CONFIG,
    CSV_COLUMNS,
    CSV_NAME,
    IMPLEMENTATIONS,
    RECORD_FIELDS,
    ROOT,
    SmokeError,
    csv_scalar,
    load_config,
    validate_benchmark,
    validate_config,
    validate_csv,
    validate_record,
)


def make_record(implementation):
    expected = IMPLEMENTATIONS[implementation]
    return {
        "schema_version": 1,
        "kernel": "smoke",
        "implementation": implementation,
        "comparison_level": "dummy",
        "variant": "smoke",
        "problem_size": expected["elements"],
        "problem_size_unit": "elements",
        "value_type": expected["value_type"],
        "validation": True,
        "validated_elements": expected["elements"],
        "source_revision": "a" * 40,
        "source_dirty": False,
        "process_wall_seconds": 0.25 if implementation == "cuda" else 0.5,
        "process_wall_scope": "whole_smoke_process",
        "performance_result": False,
    }


def make_row(record):
    row = {f"{field}_json": csv_scalar(record[field]) for field in RECORD_FIELDS}
    row["expected_elements"] = str(IMPLEMENTATIONS[record["implementation"]]["elements"])
    return row


def write_csv(path, records):
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for record in records.values():
            writer.writerow(make_row(record))


class ConfigurationTests(unittest.TestCase):
    def test_repository_configuration_matches_stable_schema(self):
        data = load_config(ROOT / CONFIG)
        self.assertEqual(data["name"], "phase5_smoke")
        self.assertEqual(data["result"]["table"]["column"], CSV_COLUMNS)

    def test_duplicate_yaml_key_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "duplicate.yaml"
            path.write_text((ROOT / CONFIG).read_text(encoding="utf-8") + "\nname: duplicate\n")
            with self.assertRaisesRegex(SmokeError, "duplicate key"):
                load_config(path)

    def test_unknown_root_key_is_rejected(self):
        data = load_config(ROOT / CONFIG)
        data["unknown"] = True
        with self.assertRaisesRegex(SmokeError, "Unknown smoke YAML keys"):
            validate_config(data)

    def test_missing_build_dependency_is_rejected(self):
        data = load_config(ROOT / CONFIG)
        data["step"][1].pop("depend")
        with self.assertRaisesRegex(SmokeError, "build step must depend"):
            validate_config(data)


class RawRecordTests(unittest.TestCase):
    def test_valid_records_pass(self):
        for implementation in IMPLEMENTATIONS:
            with self.subTest(implementation=implementation):
                validate_record(make_record(implementation), implementation)

    def test_missing_or_unknown_fields_fail(self):
        record = make_record("cuda")
        del record["validation"]
        with self.assertRaisesRegex(SmokeError, "missing validation"):
            validate_record(record, "cuda")
        record = make_record("cuda")
        record["unexpected"] = 1
        with self.assertRaisesRegex(SmokeError, "unknown unexpected"):
            validate_record(record, "cuda")

    def test_wrong_types_fail(self):
        for field, value in (
            ("schema_version", "1"),
            ("problem_size", True),
            ("validation", "true"),
            ("source_dirty", 0),
            ("process_wall_seconds", 1),
        ):
            with self.subTest(field=field):
                record = make_record("cuda")
                record[field] = value
                with self.assertRaisesRegex(SmokeError, field):
                    validate_record(record, "cuda")

    def test_failed_validation_or_performance_flag_fails(self):
        for field, value in (("validation", False), ("performance_result", True)):
            with self.subTest(field=field):
                record = make_record("cuda")
                record[field] = value
                with self.assertRaisesRegex(SmokeError, field):
                    validate_record(record, "cuda")

    def test_invalid_units_sizes_and_timing_fail(self):
        for field, value in (
            ("problem_size_unit", "bytes"),
            ("validated_elements", 255),
            ("process_wall_scope", "kernel"),
            ("process_wall_seconds", 0.0),
            ("process_wall_seconds", float("nan")),
            ("source_revision", "abc"),
        ):
            with self.subTest(field=field, value=value):
                record = make_record("cuda")
                record[field] = value
                with self.assertRaises(SmokeError):
                    validate_record(record, "cuda")


class ResultCsvTests(unittest.TestCase):
    def test_valid_csv_matches_raw_records(self):
        records = {implementation: make_record(implementation) for implementation in IMPLEMENTATIONS}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / CSV_NAME
            write_csv(path, records)
            rows = validate_csv(path, records)
        self.assertEqual(set(rows), set(IMPLEMENTATIONS))

    def test_missing_value_fails_result_gate(self):
        records = {implementation: make_record(implementation) for implementation in IMPLEMENTATIONS}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / CSV_NAME
            write_csv(path, records)
            text = path.read_text(encoding="utf-8").replace("whole_smoke_process", "", 1)
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(SmokeError, "Missing or empty"):
                validate_csv(path, records)

    def test_wrong_type_or_unit_fails_result_gate(self):
        records = {implementation: make_record(implementation) for implementation in IMPLEMENTATIONS}
        for column, value in (("process_wall_seconds_json", "not-a-number"), ("problem_size_unit_json", "bytes")):
            with self.subTest(column=column):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / CSV_NAME
                    rows = [make_row(record) for record in records.values()]
                    rows[0][column] = value
                    with path.open("w", encoding="utf-8", newline="") as handle:
                        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
                        writer.writeheader()
                        writer.writerows(rows)
                    with self.assertRaises(SmokeError):
                        validate_csv(path, records)


class BenchmarkGateTests(unittest.TestCase):
    def make_benchmark(self, directory):
        root = Path(directory)
        (root / "raw").mkdir()
        (root / "result").mkdir()
        records = {implementation: make_record(implementation) for implementation in IMPLEMENTATIONS}
        for implementation, record in records.items():
            (root / "raw" / f"{implementation}.json").write_text(
                json.dumps(record), encoding="utf-8"
            )
        write_csv(root / "result" / CSV_NAME, records)
        return records

    def test_complete_benchmark_passes(self):
        with tempfile.TemporaryDirectory() as directory:
            self.make_benchmark(directory)
            result = validate_benchmark(Path(directory))
        self.assertEqual(len(result["records"]), 2)

    def test_missing_raw_field_fails_complete_gate(self):
        with tempfile.TemporaryDirectory() as directory:
            records = self.make_benchmark(directory)
            records["cuda"].pop("source_revision")
            (Path(directory) / "raw/cuda.json").write_text(
                json.dumps(records["cuda"]), encoding="utf-8"
            )
            with self.assertRaisesRegex(SmokeError, "missing source_revision"):
                validate_benchmark(Path(directory))

    def test_mismatched_source_revisions_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            records = self.make_benchmark(directory)
            records["kokkos"]["source_revision"] = "b" * 40
            (Path(directory) / "raw/kokkos.json").write_text(
                json.dumps(records["kokkos"]), encoding="utf-8"
            )
            write_csv(Path(directory) / "result" / CSV_NAME, records)
            with self.assertRaisesRegex(SmokeError, "different source revisions"):
                validate_benchmark(Path(directory))


if __name__ == "__main__":
    unittest.main()
