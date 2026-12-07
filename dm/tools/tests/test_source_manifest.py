import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "validate_source_manifest.py"
SPEC = importlib.util.spec_from_file_location("validate_source_manifest", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def row(name="game.nsp", **overrides):
    item = {"name": name, "size_bytes": 1024, "sha256": "a" * 64}
    item.update(overrides)
    return item


class SourceManifestTests(unittest.TestCase):
    def test_package_is_valid_but_survey_is_not_yet_authorized(self):
        result = MODULE.validate_manifest({"schema": 1, "files": [row()]})
        self.assertTrue(result["valid"])
        self.assertTrue(result["ready_for_upload_verification"])
        self.assertFalse(result["ready_for_survey"])
        self.assertEqual(result["files"][0]["category"], "package")

    def test_archive_requires_extraction(self):
        result = MODULE.validate_manifest({"schema": 1, "files": [row("dump.zip")]})
        self.assertFalse(result["ready_for_upload_verification"])
        self.assertEqual(result["files"][0]["category"], "archive_requires_extraction")

    def test_rejects_path_traversal(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": [row("../game.nsp")]})

    def test_rejects_control_characters_in_filename(self):
        for name in ("game\x00.nsp", "game\n.nsp", "game\x7f.nsp"):
            with self.subTest(name=repr(name)), self.assertRaises(MODULE.ManifestError):
                MODULE.validate_manifest({"schema": 1, "files": [row(name)]})

    def test_rejects_non_nfc_filename(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": [row("cafe\u0301.nsp")]})

    def test_rejects_windows_ambiguous_trailing_filename_characters(self):
        for name in ("game.nsp ", "game.nsp."):
            with self.subTest(name=name), self.assertRaises(MODULE.ManifestError):
                MODULE.validate_manifest({"schema": 1, "files": [row(name)]})

    def test_rejects_duplicate_names_case_insensitively(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": [row(), row("GAME.NSP")]})

    def test_accepts_pending_server_digest(self):
        result = MODULE.validate_manifest({
            "schema": 1,
            "files": [row(sha256=None, hash_status="pending_server_verification")],
        })
        self.assertIsNone(result["files"][0]["sha256"])
        self.assertFalse(result["integrity_verified"])

    def test_rejects_bad_digest(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": [row(sha256="1234")]})

    def test_rejects_empty_manifest(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": []})

    def test_rejects_boolean_schema(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": True, "files": [row()]})

    def test_rejects_boolean_size(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 1, "files": [row(size_bytes=True)]})


if __name__ == "__main__":
    unittest.main()
