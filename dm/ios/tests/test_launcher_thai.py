"""Guard the Thai-first launcher strings that are supplied by runtime metadata."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
IOS = REPO / "dm/ios/Sources"


class LauncherThaiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = (IOS / "LauncherRow.swift").read_text()
        cls.prewarm = (IOS / "PrewarmUpload.swift").read_text()
        cls.menu = (IOS / "GameMenu.swift").read_text()

    def test_pre_warm_labels_have_thai_mappings(self):
        required = (
            "Contribute prewarm lists automatically",
            "Sends pso_user.tsv, the game title ID, and version to the nxnative inbox.",
            "Update prewarm list",
            "Download the latest community prewarm list from GitHub.",
            "Downloaded prewarm list active.",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(f'"{phrase}":', self.row)

    def test_dynamic_pre_warm_count_is_translated_without_losing_count(self):
        self.assertIn('value.hasPrefix("Downloaded list active ("), value.hasSuffix(" pipelines).")', self.row)
        self.assertIn('" + count + " ไปป์ไลน์)"', self.row)

    def test_pre_warm_labels_and_details_are_localized_at_display_sites(self):
        self.assertIn("Text(dmThai(PrewarmUpload.label))", self.prewarm)
        self.assertIn("Text(dmThai(PrewarmUpload.detail))", self.prewarm)
        self.assertIn("UIAction(title: dmThai(PrewarmUpload.label)", self.menu)
        self.assertIn("upload.subtitle = dmThai(PrewarmUpload.detail)", self.menu)

    def test_all_translation_maps_are_reachable(self):
        for index in range(6):
            self.assertIn(f"let exact{index}: [String: String]", self.row)
            self.assertIn(f"if let translated = exact{index}[value]", self.row)


if __name__ == "__main__":
    unittest.main()
