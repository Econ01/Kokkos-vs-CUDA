import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts.profile_cuda_smoke import (
    BINARY,
    KERNEL,
    METRICS,
    ROOT,
    ProfileError,
    command_log,
    export_command,
    parse_metric_rows,
    prepare_output_directory,
    profile_command,
    validate_output_path,
)


SAMPLE_CSV = """\"ID\",\"Kernel Name\",\"Metric Name\",\"Metric Unit\",\"Metric Value\"
\"0\",\"kernel_write(int *, int)\",\"gpu__time_duration.sum\",\"nsecond\",\"1234\"
\"0\",\"kernel_write(int *, int)\",\"dram__bytes_read.sum\",\"byte\",\"0\"
\"0\",\"kernel_write(int *, int)\",\"dram__bytes_write.sum\",\"byte\",\"1024\"
"""


class OutputPathTests(unittest.TestCase):
    def test_allows_only_run_and_results_paths(self):
        for value in ("run/profile", "results/smoke/profile"):
            with self.subTest(value=value):
                self.assertEqual(validate_output_path(Path(value)), Path(value))

    def test_rejects_unsafe_output_paths(self):
        for value in (".", "docs/profile", "../outside", "run/../outside", "/tmp/profile"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_output_path(Path(value))

    def test_nonempty_output_requires_explicit_overwrite(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            existing = output / "keep.txt"
            existing.write_text("keep", encoding="utf-8")
            with self.assertRaises(ProfileError):
                prepare_output_directory(output)
            prepare_output_directory(output, force_overwrite=True)
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep")


class CommandTests(unittest.TestCase):
    def test_profile_is_limited_to_smoke_kernel_and_required_metrics(self):
        command = profile_command("ncu", Path("run/profile"))
        self.assertIn(f"regex:^{KERNEL}$", command)
        self.assertIn(",".join(METRICS), command)
        self.assertEqual(command[-1], str(BINARY))
        self.assertNotIn("--force-overwrite", command)

    def test_force_overwrite_is_explicit(self):
        command = profile_command("ncu", Path("run/profile"), force_overwrite=True)
        self.assertIn("--force-overwrite", command)

    def test_export_reopens_saved_report_as_compact_csv(self):
        command = export_command("ncu", Path("run/profile"))
        self.assertIn("--import", command)
        self.assertIn("run/profile/cuda_smoke.ncu-rep", command)
        self.assertIn("--csv", command)
        self.assertIn("details", command)
        self.assertIn("--print-metric-name", command)

    def test_log_records_command_status_and_stderr(self):
        result = subprocess.CompletedProcess(["ncu"], 1, stdout="out", stderr="failed")
        log = command_log(["ncu", "--version"], result)
        self.assertIn("$ ncu --version", log)
        self.assertIn("Exit status: 1", log)
        self.assertIn("[stdout]\nout", log)
        self.assertIn("[stderr]\nfailed", log)

    def test_log_hides_absolute_repository_path(self):
        result = subprocess.CompletedProcess(
            ["ncu"], 0, stdout=f"Report: {ROOT}/run/profile.ncu-rep", stderr=""
        )
        log = command_log(["ncu"], result)
        self.assertIn("Report: <repository>/run/profile.ncu-rep", log)
        self.assertNotIn(str(ROOT), log)


class MetricValidationTests(unittest.TestCase):
    def test_extracts_required_metrics_and_allows_zero_traffic(self):
        metrics = parse_metric_rows(SAMPLE_CSV)
        self.assertEqual(set(metrics), set(METRICS))
        self.assertEqual(metrics["dram__bytes_read.sum"][0]["value"], "0")
        self.assertEqual(metrics["dram__bytes_write.sum"][0]["value"], "1024")
        self.assertEqual(metrics["gpu__time_duration.sum"][0]["unit"], "nsecond")

    def test_missing_metric_fails_gate_validation(self):
        lines = SAMPLE_CSV.splitlines()
        incomplete = "\n".join(line for line in lines if "dram__bytes_write.sum" not in line)
        with self.assertRaisesRegex(ProfileError, "dram__bytes_write.sum"):
            parse_metric_rows(incomplete)

    def test_nonnumeric_metric_fails_gate_validation(self):
        invalid = SAMPLE_CSV.replace('\"1024\"', '\"N/A\"')
        with self.assertRaisesRegex(ProfileError, "non-numeric"):
            parse_metric_rows(invalid)

    def test_non_csv_output_is_rejected(self):
        with self.assertRaisesRegex(ProfileError, "required raw-metric columns"):
            parse_metric_rows("==ERROR== profiling failed\n")


if __name__ == "__main__":
    unittest.main()
