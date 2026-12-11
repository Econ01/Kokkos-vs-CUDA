import json
import tempfile
import unittest
from pathlib import Path

from scripts.benchmark_schema import fixture_manifest
from scripts.environment_manifest import (
    ManifestError,
    file_sha256,
    validate_manifest,
    validate_manifest_file,
)


class EnvironmentManifestTests(unittest.TestCase):
    def setUp(self):
        self.manifest = fixture_manifest("a" * 40, False)

    def test_valid_fixture_and_frozen_manifest_pass(self):
        validate_manifest(self.manifest)
        self.manifest["manifest_status"] = "frozen"
        validate_manifest(self.manifest, require_frozen=True)

    def test_missing_and_unknown_fields_fail(self):
        self.manifest.pop("source")
        with self.assertRaisesRegex(ManifestError, "missing source"):
            validate_manifest(self.manifest)
        self.manifest = fixture_manifest("a" * 40, False)
        self.manifest["unexpected"] = True
        with self.assertRaisesRegex(ManifestError, "unknown unexpected"):
            validate_manifest(self.manifest)

    def test_non_exact_or_invalid_versions_fail(self):
        self.manifest["platform"]["kernel"] = "latest"
        with self.assertRaisesRegex(ManifestError, "exact value"):
            validate_manifest(self.manifest)
        self.manifest = fixture_manifest("a" * 40, False)
        self.manifest["captured_at_utc"] = "not-a-timestamp"
        with self.assertRaisesRegex(ManifestError, "captured_at_utc"):
            validate_manifest(self.manifest)

    def test_frozen_manifest_requires_clean_source(self):
        self.manifest["manifest_status"] = "frozen"
        self.manifest["source"]["dirty"] = True
        with self.assertRaisesRegex(ManifestError, "clean source"):
            validate_manifest(self.manifest, require_frozen=True)

    def test_project_build_and_architecture_are_enforced(self):
        for section, field, value in (
            ("hardware", "compute_capability", "8.0"),
            ("kokkos", "cuda_architecture", "80"),
            ("build", "build_type", "Debug"),
            ("build", "cxx_standard", 17),
            ("build", "fast_math", True),
            ("toolchain", "generator", "Makefiles"),
        ):
            with self.subTest(section=section, field=field):
                self.manifest = fixture_manifest("a" * 40, False)
                self.manifest[section][field] = value
                with self.assertRaises(ManifestError):
                    validate_manifest(self.manifest)

    def test_source_commit_type_is_rejected_cleanly(self):
        self.manifest["source"]["commit"] = 123
        with self.assertRaisesRegex(ManifestError, "source.commit must be str"):
            validate_manifest(self.manifest)

    def test_hash_and_lock_path_validation(self):
        self.manifest["python"]["lock_sha256"] = "not-a-hash"
        with self.assertRaisesRegex(ManifestError, "lock_sha256"):
            validate_manifest(self.manifest)
        self.manifest = fixture_manifest("a" * 40, False)
        self.manifest["python"]["lock_file"] = "../outside"
        with self.assertRaisesRegex(ManifestError, "relative path"):
            validate_manifest(self.manifest)

    def test_sensitive_values_are_rejected(self):
        for value in ("/home/user/project", "192.0.2.1", "-----BEGIN PRIVATE KEY-----"):
            with self.subTest(value=value):
                self.manifest = fixture_manifest("a" * 40, False)
                self.manifest["compatibility"]["notes"] = [value]
                with self.assertRaises(ManifestError):
                    validate_manifest(self.manifest)

    def test_file_validation_checks_lock_checksum(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "environment.json"
            path.write_text(json.dumps(self.manifest), encoding="utf-8")
            validate_manifest_file(path)
            self.assertEqual(len(file_sha256(path)), 64)
            self.manifest["python"]["lock_sha256"] = "0" * 64
            path.write_text(json.dumps(self.manifest), encoding="utf-8")
            with self.assertRaisesRegex(ManifestError, "does not match"):
                validate_manifest_file(path)


if __name__ == "__main__":
    unittest.main()
