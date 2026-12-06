import unittest
from pathlib import Path

from scripts.smoke_record import (
    RecordError,
    build_record,
    resolve_output,
    validate_application_output,
)


CUDA_OUTPUT = "Validated all 256 values successfully.\n"
KOKKOS_OUTPUT = """Validated 257 values; reduction = 65792
Kokkos initialization, parallel execution, reduction, and finalization passed
"""


class ApplicationValidationTests(unittest.TestCase):
    def test_accepts_valid_implementation_outputs(self):
        self.assertEqual(validate_application_output("cuda", CUDA_OUTPUT), 256)
        self.assertEqual(validate_application_output("kokkos", KOKKOS_OUTPUT), 257)

    def test_rejects_missing_validation_markers(self):
        for implementation in ("cuda", "kokkos"):
            with self.subTest(implementation=implementation):
                with self.assertRaises(RecordError):
                    validate_application_output(implementation, "program exited without validation")

    def test_rejects_wrong_element_count(self):
        with self.assertRaisesRegex(RecordError, "expected 256"):
            validate_application_output("cuda", "Validated all 255 values successfully.")

    def test_rejects_wrong_kokkos_reduction(self):
        with self.assertRaisesRegex(RecordError, "reduction mismatch"):
            validate_application_output("kokkos", KOKKOS_OUTPUT.replace("65792", "1"))

    def test_rejects_missing_kokkos_lifecycle_marker(self):
        output = KOKKOS_OUTPUT.splitlines()[0]
        with self.assertRaisesRegex(RecordError, "lifecycle success"):
            validate_application_output("kokkos", output)


class RecordTests(unittest.TestCase):
    def test_builds_explicit_nonperformance_records(self):
        for implementation, elements, value_type in (("cuda", 256, "int32"), ("kokkos", 257, "FP64")):
            with self.subTest(implementation=implementation):
                record = build_record(implementation, 0.25, "a" * 40, False)
                self.assertEqual(record["schema_version"], 1)
                self.assertEqual(record["problem_size"], elements)
                self.assertEqual(record["validated_elements"], elements)
                self.assertEqual(record["value_type"], value_type)
                self.assertIs(record["validation"], True)
                self.assertIs(record["performance_result"], False)
                self.assertEqual(record["process_wall_scope"], "whole_smoke_process")

    def test_rejects_nonpositive_or_nonfinite_wall_time(self):
        for elapsed in (0, -1, float("nan"), float("inf")):
            with self.subTest(elapsed=elapsed):
                with self.assertRaises(RecordError):
                    build_record("cuda", elapsed, "a" * 40, False)

    def test_output_must_be_beneath_run_or_results(self):
        for value in ("../outside", "docs/record.json"):
            with self.subTest(value=value):
                with self.assertRaises(RecordError):
                    resolve_output(Path(value))


if __name__ == "__main__":
    unittest.main()
