import importlib.util
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[3] / "scripts" / "validate_source_manifest.py"
SPEC = importlib.util.spec_from_file_location("validate_source_manifest", MODULE_PATH)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def row(name="game.nsp", **overrides):
    item = {"role": "base", "name": name, "size_bytes": 1024, "sha256": "a" * 64}
    item.update(overrides)
    return item


class SourceManifestTests(unittest.TestCase):
    def test_package_is_valid_but_survey_is_not_yet_authorized(self):
        result = MODULE.validate_manifest({"schema": 2, "files": [row()]})
        self.assertTrue(result["valid"])
        self.assertTrue(result["ready_for_upload_verification"])
        self.assertFalse(result["ready_for_survey"])
        self.assertEqual(result["files"][0]["category"], "package")

    def test_rejects_archives_and_nup_containers(self):
        for name in ("dump.zip", "game.nup", "game.7z", "game.rar"):
            with self.subTest(name=name), self.assertRaises(MODULE.ManifestError):
                MODULE.validate_manifest({"schema": 2, "files": [row(name)]})

    def test_accepts_base_update_and_multiple_dlc_packages(self):
        result = MODULE.validate_manifest({
            "schema": 2,
            "files": [
                row("base.nsp", role="base"),
                row("update-v1.nsp", role="update"),
                row("update-v2.nsp", role="update"),
                row("dlc-01.nsp", role="dlc"),
                row("dlc-02.nsp", role="dlc"),
            ],
        })
        self.assertEqual(result["component_counts"], {"base": 1, "update": 2, "dlc": 2})
        self.assertEqual([item["role"] for item in result["files"]], [
            "base", "update", "update", "dlc", "dlc"
        ])
        self.assertFalse(result["ready_for_survey"])

    def test_rejects_missing_base(self):
        with self.assertRaisesRegex(MODULE.ManifestError, "exactly one Base"):
            MODULE.validate_manifest({
                "schema": 2,
                "files": [row("update.nsp", role="update")],
            })

    def test_rejects_duplicate_base(self):
        with self.assertRaisesRegex(MODULE.ManifestError, "exactly one Base"):
            MODULE.validate_manifest({
                "schema": 2,
                "files": [row("base-1.nsp"), row("base-2.nsp")],
            })

    def test_rejects_non_string_component_role(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({
                "schema": 2,
                "files": [row(role=["base"])],
            })

    def test_rejects_unknown_component_role(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({
                "schema": 2,
                "files": [row(role="extra")],
            })

    def test_rejects_path_traversal(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": [row("../game.nsp")]})

    def test_rejects_control_characters_in_filename(self):
        for name in ("game\x00.nsp", "game\n.nsp", "game\x7f.nsp"):
            with self.subTest(name=repr(name)), self.assertRaises(MODULE.ManifestError):
                MODULE.validate_manifest({"schema": 2, "files": [row(name)]})

    def test_rejects_non_nfc_filename(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": [row("cafe\u0301.nsp")]})

    def test_rejects_windows_ambiguous_trailing_filename_characters(self):
        for name in ("game.nsp ", "game.nsp."):
            with self.subTest(name=name), self.assertRaises(MODULE.ManifestError):
                MODULE.validate_manifest({"schema": 2, "files": [row(name)]})

    def test_rejects_duplicate_names_case_insensitively(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": [row(), row("GAME.NSP")]})

    def test_accepts_pending_server_digest(self):
        result = MODULE.validate_manifest({
            "schema": 2,
            "files": [row(sha256=None, hash_status="pending_server_verification")],
        })
        self.assertIsNone(result["files"][0]["sha256"])
        self.assertFalse(result["integrity_verified"])

    def test_rejects_bad_digest(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": [row(sha256="1234")]})

    def test_rejects_empty_manifest(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": []})

    def test_rejects_boolean_schema(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": True, "files": [row()]})

    def test_browser_intake_exposes_only_base_update_and_dlc_package_slots(self):
        web = (MODULE_PATH.parents[1] / "web" / "index.html").read_text()
        for role in ("base", "update", "dlc"):
            self.assertIn(f'id="{role}"', web)
            self.assertIn(f'id="choose-{role}"', web)
        self.assertIn("schema:2", web)
        self.assertIn('components:{base:"exactly_one",update:"zero_or_more",dlc:"zero_or_more"}', web)
        self.assertNotIn(".nup", web)
        self.assertNotIn(".zip", web)
        self.assertNotIn(".7z", web)
        self.assertNotIn(".rar", web)

    def test_browser_upload_client_streams_file_slices_without_persisting_token(self):
        web_root = MODULE_PATH.parents[1] / "web"
        page = (web_root / "index.html").read_text(encoding="utf-8")
        client = (web_root / "intake-upload.js").read_text(encoding="utf-8")
        self.assertIn('src="./intake-upload.js"', page)
        self.assertIn('id="intake-endpoint"', page)
        self.assertIn('id="intake-token"', page)
        self.assertIn('file.slice(offset, endExclusive)', client)
        self.assertIn('"Content-Range"', client)
        self.assertIn("session.finalize_url", client)
        self.assertNotIn("localStorage", client)
        self.assertNotIn("sessionStorage", client)
        self.assertNotIn("NXNATIVE_UPLOAD_TOKEN", client)
        self.assertIn("integrity_verified", client)

    def test_intake_workflow_runs_launcher_regression_for_push_and_pull_request(self):
        workflow = (Path(__file__).resolve().parents[3] / ".github/workflows/intake-tests.yml").read_text(encoding="utf-8")
        for path in ("dm/ios/Sources/Launcher.swift", "dm/ios/tests/test_launcher_thai.py"):
            with self.subTest(path=path):
                self.assertEqual(workflow.count(f"      - '{path}'"), 2)

    def test_rejects_boolean_size(self):
        with self.assertRaises(MODULE.ManifestError):
            MODULE.validate_manifest({"schema": 2, "files": [row(size_bytes=True)]})


if __name__ == "__main__":
    unittest.main()
