import csv
import json
import tempfile
import unittest
from pathlib import Path

from scripts.benchmark_schema import (
    KERNEL_METRICS,
    RAW_CSV_COLUMNS,
    RAW_FIELDS,
    ROOT,
    SUMMARY_CSV_COLUMNS,
    SUMMARY_FIELDS,
    TIMING_METHOD,
    BenchmarkError,
    configuration_key,
    csv_scalar,
    emit_fixtures,
    read_jsonl,
    statistics_for,
    validate_abba,
    validate_raw_csv,
    validate_raw_record,
    validate_run,
    validate_summary_record,
)


def make_raw(implementation="cuda", position=1, kernel="stream"):
    launches = {"stream": 4, "stencil": 1, "spmv": 8}[kernel]
    return {
        "schema_version": 1,
        "record_type": "fixture",
        "run_id": f"fixture-{kernel}",
        "kernel": kernel,
        "implementation": implementation,
        "comparison_level": "baseline",
        "variant_id": "baseline",
        "input_id": f"{kernel}-small",
        "input_sha256": "1" * 64,
        "precision": "FP64",
        "warmup_launches": 10,
        "sequence_index": position,
        "abba_block": 0,
        "abba_position": position,
        "batch_launches": launches,
        "batch_seconds": 0.01 + position * 0.001,
        "batch_time_unit": "s",
        "timing_method": TIMING_METHOD,
        "validation": True,
        "validation_atol": 1e-12,
        "validation_rtol": 1e-12,
        "source_commit": "a" * 40,
        "source_dirty": False,
        "environment_manifest": "run/test/environment.json",
        "environment_sha256": "b" * 64,
    }


def make_summary(records):
    first = records[0]
    metric_name, metric_unit = KERNEL_METRICS[first["kernel"]]
    stats = statistics_for(records)
    return {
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
        "source_commit": "a" * 40,
        "source_dirty": False,
        "environment_manifest": "run/test/environment.json",
        "environment_sha256": "b" * 64,
        "raw_records_sha256": "c" * 64,
    }


def write_raw_csv(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=RAW_CSV_COLUMNS)
        writer.writeheader()
        for record in records:
            writer.writerow({f"{field}_json": csv_scalar(record[field]) for field in RAW_FIELDS})


class RawRecordTests(unittest.TestCase):
    def test_valid_records_for_every_kernel_pass(self):
        for kernel in KERNEL_METRICS:
            for implementation in ("cuda", "kokkos"):
                with self.subTest(kernel=kernel, implementation=implementation):
                    validate_raw_record(make_raw(implementation, 1, kernel))

    def test_missing_unknown_and_wrong_types_fail(self):
        record = make_raw()
        record.pop("validation")
        with self.assertRaisesRegex(BenchmarkError, "missing validation"):
            validate_raw_record(record)
        record = make_raw()
        record["extra"] = 1
        with self.assertRaisesRegex(BenchmarkError, "unknown extra"):
            validate_raw_record(record)
        for field, value in (("batch_seconds", 1), ("batch_launches", True), ("validation", "true")):
            with self.subTest(field=field):
                record = make_raw()
                record[field] = value
                with self.assertRaises(BenchmarkError):
                    validate_raw_record(record)

    def test_units_validation_and_hashes_are_enforced(self):
        for field, value in (
            ("precision", "FP32"),
            ("batch_time_unit", "ms"),
            ("timing_method", "cuda_events"),
            ("validation", False),
            ("validation_atol", -1.0),
            ("input_sha256", "abc"),
            ("environment_sha256", "abc"),
            ("source_commit", "abc"),
        ):
            with self.subTest(field=field):
                record = make_raw()
                record[field] = value
                with self.assertRaises(BenchmarkError):
                    validate_raw_record(record)

    def test_authoritative_records_require_measurement_clean_source_and_warmup(self):
        for field, value in (("record_type", "fixture"), ("source_dirty", True), ("warmup_launches", 5)):
            with self.subTest(field=field):
                record = make_raw()
                record["record_type"] = "measurement"
                record[field] = value
                with self.assertRaises(BenchmarkError):
                    validate_raw_record(record, authoritative=True)


class AbbaTests(unittest.TestCase):
    def valid_block(self):
        return [
            make_raw("kokkos", 0),
            make_raw("cuda", 1),
            make_raw("cuda", 2),
            make_raw("kokkos", 3),
        ]

    def test_valid_abba_block_passes(self):
        validate_abba(self.valid_block(), authoritative=False)

    def test_invalid_abba_assignment_fails(self):
        records = self.valid_block()
        records[3]["implementation"] = "cuda"
        with self.assertRaisesRegex(BenchmarkError, "ABBA"):
            validate_abba(records, authoritative=False)

    def test_noncontiguous_sequence_fails(self):
        records = self.valid_block()
        records[3]["sequence_index"] = 9
        with self.assertRaisesRegex(BenchmarkError, "contiguous"):
            validate_abba(records, authoritative=False)

    def test_fixture_count_cannot_pass_authoritative_gate(self):
        records = self.valid_block()
        for record in records:
            record["record_type"] = "measurement"
        with self.assertRaisesRegex(BenchmarkError, "at least 30"):
            validate_abba(records, authoritative=True)


class SummaryTests(unittest.TestCase):
    def setUp(self):
        self.records = [make_raw("cuda", 1), make_raw("cuda", 2)]
        self.summary = make_summary(self.records)

    def test_valid_summary_passes(self):
        validate_summary_record(self.summary)

    def test_single_development_sample_has_zero_iqr(self):
        summary = make_summary([self.records[0]])
        validate_summary_record(summary)
        self.assertEqual(summary["iqr_batch_seconds"], 0.0)

    def test_per_launch_and_metric_units_are_enforced(self):
        self.summary["per_launch_seconds"] = 1.0
        with self.assertRaisesRegex(BenchmarkError, "per_launch_seconds"):
            validate_summary_record(self.summary)
        self.summary = make_summary(self.records)
        self.summary["derived_metric_unit"] = "MLUP/s"
        with self.assertRaisesRegex(BenchmarkError, "derived_metric_unit"):
            validate_summary_record(self.summary)

    def test_authoritative_summary_requires_30_samples(self):
        self.summary["record_type"] = "measurement"
        with self.assertRaisesRegex(BenchmarkError, "at least 30"):
            validate_summary_record(self.summary, authoritative=True)


class CsvGateTests(unittest.TestCase):
    def test_raw_csv_matches_records(self):
        records = [
            make_raw("kokkos", 0),
            make_raw("cuda", 1),
            make_raw("cuda", 2),
            make_raw("kokkos", 3),
        ]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "batches.dat"
            write_raw_csv(path, records)
            self.assertEqual(len(validate_raw_csv(path, records)), 4)
            text = path.read_text(encoding="utf-8").replace("steady_clock_device_synchronized", "", 1)
            path.write_text(text, encoding="utf-8")
            with self.assertRaisesRegex(BenchmarkError, "Missing or empty"):
                validate_raw_csv(path, records)


class CompleteArtifactGateTests(unittest.TestCase):
    def make_run(self, directory):
        output = Path(directory) / "run"
        emit_fixtures(output)
        records = read_jsonl(output / "raw/batches.jsonl")
        write_raw_csv(output / "result/benchmark_batches.dat", records)
        return output, records

    def test_generated_json_and_csv_artifacts_pass(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "run") as directory:
            output, records = self.make_run(directory)
            raw, summaries = validate_run(output)
        self.assertEqual(len(raw), 12)
        self.assertEqual(len(summaries), 6)
        self.assertEqual(len(records), 12)

    def test_missing_raw_field_fails_complete_gate(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "run") as directory:
            output, records = self.make_run(directory)
            records[0].pop("validation")
            (output / "raw/batches.jsonl").write_text(
                "".join(json.dumps(record) + "\n" for record in records), encoding="utf-8"
            )
            with self.assertRaisesRegex(BenchmarkError, "missing validation"):
                validate_run(output)

    def test_manifest_checksum_change_fails_complete_gate(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "run") as directory:
            output, _ = self.make_run(directory)
            path = output / "environment.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["platform"]["kernel"] = "changed"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaisesRegex(BenchmarkError, "environment SHA-256 mismatch"):
                validate_run(output)

    def test_missing_summary_field_fails_cleanly(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "run") as directory:
            output, _ = self.make_run(directory)
            path = output / "summary/configurations.json"
            summaries = json.loads(path.read_text(encoding="utf-8"))
            summaries[0].pop("median_batch_seconds")
            path.write_text(json.dumps(summaries), encoding="utf-8")
            with self.assertRaisesRegex(BenchmarkError, "missing median_batch_seconds"):
                validate_run(output)

    def test_fixture_cannot_pass_authoritative_gate(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "run") as directory:
            output, _ = self.make_run(directory)
            with self.assertRaisesRegex(BenchmarkError, "record_type"):
                validate_run(output, authoritative=True)


if __name__ == "__main__":
    unittest.main()
