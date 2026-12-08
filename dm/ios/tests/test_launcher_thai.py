"""Guard the Thai-first launcher strings that are supplied by runtime metadata."""
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
ROOT = REPO
IOS = REPO / "dm/ios/Sources"


class LauncherThaiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.row = (IOS / "LauncherRow.swift").read_text()
        cls.launcher = (IOS / "Launcher.swift").read_text()
        cls.prewarm = (IOS / "PrewarmUpload.swift").read_text()
        cls.menu = (IOS / "GameMenu.swift").read_text()
        cls.main = (IOS / "main.m").read_text()
        cls.cloud = (IOS / "CloudSaves.m").read_text()
        cls.gamepad = (IOS / "DmGamepad.m").read_text()
        cls.launcher_row = (IOS / "LauncherRow.swift").read_text()
        cls.front = (IOS / "front_ios.m").read_text()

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



    def test_translation_maps_have_no_duplicate_keys(self):
        import re
        for index in range(6):
            match = re.search(rf"let exact{index}: \[String: String\] = \[(.*?)\n    \](?:;)?", self.row, re.S)
            self.assertIsNotNone(match, f"exact{index} dictionary is missing")
            keys = re.findall(r'^\s*"((?:[^"\\]|\\.)*)"\s*:', match.group(1), re.M)
            duplicates = sorted({key for key in keys if keys.count(key) > 1})
            self.assertEqual([], duplicates, f"duplicate keys in exact{index}")

    def test_dynamic_cloud_save_labels_are_translated(self):
        self.assertIn('value.hasPrefix("This iPhone\'s: ")', self.row)
        self.assertIn('value.range(of: "\'s in iCloud: ")', self.row)
        self.assertIn('"ข้อมูลบันทึกใน iPhone: "', self.row)
        self.assertIn('"ข้อมูลบันทึกใน iCloud จาก "', self.row)
        self.assertIn('value.hasPrefix("Send This iPhone\'s Save")', self.row)

    def test_runtime_game_menu_payload_is_translated(self):
        self.assertIn("text.isEmpty ? label.english : dmThai(text)", self.menu)

    def test_prewarm_manifest_update_status_is_localized(self):
        prewarm = (IOS / "PrewarmUpload.swift").read_text()
        self.assertIn("Button(dmThai(PrewarmManifestUpdate.label))", prewarm)
        self.assertIn('Text(dmThai(status))', prewarm)
        self.assertIn('status = dmThai("Checking GitHub…")', prewarm)
        self.assertIn('status = dmThai("Updated (\\(n.formatted()) pipelines). New pipelines prepare on next launch.")', prewarm)
        self.assertIn('status = dmThai(n > 0 ? "Already up to date (\\(n.formatted()) pipelines)." : "Already up to date.")', prewarm)
        self.assertIn('"Checking GitHub…":"กำลังตรวจสอบ GitHub…"', self.row)
        self.assertIn('"No online prewarm list for this game yet.":"ยังไม่มีรายการเตรียม Shader ออนไลน์สำหรับเกมนี้"', self.row)
        self.assertIn('value.hasPrefix("Updated ("), value.hasSuffix(" pipelines). New pipelines prepare on next launch.")', self.row)
        self.assertIn('value.hasPrefix("Already up to date ("), value.hasSuffix(" pipelines).")', self.row)

    def test_prewarm_manifest_failure_statuses_are_localized(self):
        self.assertIn('"Prewarm list location is unavailable.":"ไม่พบตำแหน่งรายการเตรียม Shader"', self.row)
        self.assertIn('"Downloaded file is not a valid prewarm list.":"ไฟล์ที่ดาวน์โหลดไม่ใช่รายการเตรียม Shader ที่ถูกต้อง"', self.row)
        self.assertIn('"Unexpected server response.":"ได้รับการตอบกลับจากเซิร์ฟเวอร์ในรูปแบบที่ไม่คาดหมาย"', self.row)
        self.assertIn('value.hasPrefix("Server returned HTTP ")', self.row)
        self.assertIn('value.hasPrefix("Could not save prewarm list: ")', self.row)
        self.assertIn('value.hasPrefix("Update failed: ")', self.row)

    def test_all_static_game_setting_labels_and_options_have_thai_mappings(self):
        import re
        settings = (REPO / "dm/games/settings.tsv").read_text().splitlines()
        keys = set(re.findall(r'"([^"]+)"\s*:', self.row))
        rows = [line.split("\t") for line in settings if line and not line.startswith("#")]
        missing = []
        for fields in rows:
            for index in (5, 6, 7):
                if index < len(fields) and fields[index] and fields[index] not in keys:
                    missing.append(fields[index])
            if len(fields) > 2 and fields[2] not in ("", "-", "languages"):
                for option in fields[2].split(","):
                    if "=" not in option:
                        continue
                    label = option.split("=", 1)[1].split("?", 1)[0]
                    if label and label not in keys:
                        missing.append(label)
        self.assertEqual([], sorted(set(missing)), "settings.tsv contains untranslated labels/options")

    def test_cloud_save_footer_localizes_dynamic_notes(self):
        launcher = (IOS / "Launcher.swift").read_text()
        self.assertIn("Text(dmThai(note.isEmpty", launcher)
        self.assertIn('cloudNote = "Saved. The game uses this folder when you press Play."', launcher)
        self.assertIn('cloudNote = "That folder could not be remembered — try a different one."', launcher)
        self.assertIn('cloudNote = "That folder could not be opened — try a different one."', launcher)
        self.assertIn('cloudNote = "The folder you chose before is no longer readable. Please choose it again."', launcher)
        for phrase in (
            "Saved. The game uses this folder when you press Play.",
            "That folder could not be remembered — try a different one.",
            "That folder could not be opened — try a different one.",
            "The folder you chose before is no longer readable. Please choose it again.",
        ):
            self.assertIn(f'"{phrase}":', self.row)


    def test_ios_system_permission_prompts_are_thai(self):
        project = (REPO / "dm/ios/project.yml").read_text()
        required = (
            "ใช้ Bluetooth เพื่อเชื่อมต่อคอนโทรลเลอร์ Nintendo Switch 2",
            "ค้นหาผู้เล่นอื่นในเครือข่าย Wi-Fi นี้",
            "บันทึกภาพหน้าจอที่ถ่ายในเกมลงในคลังรูปภาพของคุณ",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, project)
        self.assertNotIn("Plays Nintendo Switch 2 controllers over Bluetooth", project)
        self.assertNotIn("Finds other players on this Wi-Fi", project)
        self.assertNotIn("Saves the screenshots you take in the game", project)


    def test_cloud_save_conflict_dialogs_have_thai_coverage(self):
        report = (IOS / "SaveSyncReport.swift").read_text()
        required = (
            "Which save do you want to play?",
            "No cloud save found",
            "The cloud save didn't come",
            "Both this ",
            "This ",
            "Send This ",
            "iCloud didn't deliver this game's save in ",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, report)
        for phrase in (
            "Which save do you want to play?",
            "No cloud save found",
            "The cloud save didn't come",
            "Both this iPhone's save and the one in iCloud changed since they were last the same. The newer one is not always the one with more progress: ",
        ):
            self.assertIn(f'"{phrase}', self.row)
        self.assertIn('value.hasPrefix("This iPhone\'s: ")', self.row)
        self.assertIn('value.range(of: "\'s in iCloud: ")', self.row)
        self.assertIn('value.hasPrefix("Send This iPhone\'s Save")', self.row)
        self.assertIn("Text(dmThai(r.chooseMessage(here: \"iPhone\")))", (IOS / "Launcher.swift").read_text())
        self.assertIn("Text(dmThai(r.unreadableMessage(here: \"iPhone\")))", (IOS / "Launcher.swift").read_text())
        self.assertIn("Text(dmThai(r.missingMessage(here: \"iPhone\")))", (IOS / "Launcher.swift").read_text())


    def test_launcher_cloud_save_actions_are_thai(self):
        launcher = (IOS / "Launcher.swift").read_text()
        required = (
            'Button("ยกเลิก", role: .cancel) {}',
            'Button("ใช้ข้อมูลบันทึกใน iPhone เครื่องนี้")',
            'Button("ลองอีกครั้ง")',
            'Button("เล่นโดยไม่ส่งข้อมูล")',
            'Text("กำลังตรวจสอบข้อมูลบันทึกบน iCloud…")',
            'Button("เล่นโดยไม่ใช้ข้อมูลนี้")',
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, launcher)

    def test_game_menu_fallback_labels_are_thai_and_payload_is_localized(self):
        menu = (IOS / "GameMenu.swift").read_text()
        required = (
            'case .moreSettings: return "การตั้งค่าเพิ่มเติมอยู่ที่หน้าก่อนเริ่มเกม"',
            'case .controllerLayout: return "รูปแบบปุ่มควบคุม"',
            'case .tap: return "แตะ"',
            'case .fixedSetting: return "กำหนดไว้ใน env.txt"',
            'case .screenshot: return "ถ่ายภาพหน้าจอ"',
            'return text.isEmpty ? label.english : dmThai(text)',
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, menu)
        self.assertIn('UIAction(title: dmThai(s.label)', menu)
        self.assertIn('dmThai(o[1])', menu)

    def test_launcher_settings_model_has_no_untranslated_ui_literals(self):
        settings = (IOS / "LauncherSettings.swift").read_text()
        # LauncherSettings.swift is a model/persistence layer, not a SwiftUI view.
        self.assertNotRegex(settings, r'\b(?:Text|Button|Picker|Section|Label)\s*\(')


    def test_dlc_import_recovery_and_prepared_layout_validation(self):
        launcher = (IOS / "Launcher.swift").read_text()
        required = (
            'if fm.fileExists(atPath: backup.path)',
            'try fm.moveItem(at: backup, to: target)',
            'โฟลเดอร์ DLC ต้องมีเฉพาะไฟล์ .img โดยตรง',
            '(0...2000).contains(index)',
            'seenIndices.insert(index).inserted',
            'values.isRegularFile == true',
            'values.isSymbolicLink != true',
            'before == after',
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, launcher)

    def test_launcher_header_and_runtime_status_are_localized(self):
        launcher = (IOS / "Launcher.swift").read_text()
        row = (IOS / "LauncherRow.swift").read_text()
        self.assertIn('Text(dmThai((info("CFBundleDisplayName") as? String) ?? "Game"))', launcher)
        self.assertIn('value.hasPrefix("Version ")', row)
        self.assertIn('Text(dmThai("Memory available"))', launcher)
        self.assertIn('Text(dmThai("Play"))', launcher)
        self.assertIn('"Memory available":"หน่วยความจำที่เหลือ"', row)
        self.assertIn('"Play":"เริ่มเกม"', row)
        self.assertIn('return "เวอร์ชัน " + String(value.dropFirst("Version ".count))', row)

    def test_pre_warm_status_translation_preserves_dynamic_counts_and_errors(self):
        row = (IOS / "LauncherRow.swift").read_text()
        for phrase in (
            'value.hasPrefix("Downloaded list active ("), value.hasSuffix(" pipelines).")',
            'value.hasPrefix("Updated ("), value.hasSuffix(" pipelines). New pipelines prepare on next launch.")',
            'value.hasPrefix("Already up to date ("), value.hasSuffix(" pipelines).")',
            'value.hasPrefix("Server returned HTTP ")',
            'value.hasPrefix("Could not save prewarm list: ")',
            'value.hasPrefix("Update failed: ")',
        ):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, row)


    def test_ios_runtime_alerts_notifications_and_save_errors_are_thai(self):
        runtime = (IOS / "front_ios.m").read_text()
        required = (
            "ไฟล์เกมใช้งานไม่ได้\\n%s",
            "ไม่พบไฟล์เกม",
            "อุปกรณ์นี้ไม่รองรับ",
            "เลือกผู้เล่น",
            "แต่ละผู้ใช้จะมีข้อมูลความคืบหน้าแยกจากกัน",
            "เพิ่มผู้ใช้",
            "บันทึกภาพหน้าจอไว้ในแอปไฟล์แล้ว",
            "บันทึกภาพหน้าจอไปยังแอปรูปภาพแล้ว",
            "พื้นที่จัดเก็บเต็ม",
            "บันทึกไม่สำเร็จ (errno %d)",
            "โปรดเปิดแอปอีกครั้งเพื่อเล่นต่อ",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, runtime)
        self.assertIn('NSString *title = [NSString stringWithFormat:@"%s (ผู้ใช้ %d)%s", users[i].nickname, slot + 1, users[i].open ? " - กำลังใช้งาน" : ""];', runtime)
        self.assertIn('l.text = @"-- เฟรม/วิ";', runtime)
        self.assertIn('@"%.0f เฟรม/วิ"', runtime)
        self.assertNotIn('@"%.0f fps"', runtime)
        self.assertNotIn('(user %d)', runtime)
        self.assertNotIn(' - in use', runtime)
        self.assertNotIn('@"Choose a user"', runtime)
        self.assertNotIn('@"Add user"', runtime)
        self.assertNotIn('@"Screenshot not saved"', runtime)
        self.assertNotIn('@"Save failed"', runtime)


    def test_gamepad_menu_accessibility_label_is_thai(self):
        gamepad = (IOS / "DmGamepad.m").read_text()
        self.assertIn('_menu.accessibilityLabel = @"เมนู";', gamepad)
        self.assertNotIn('_menu.accessibilityLabel = @"Menu";', gamepad)


    def test_romfs_identity_diagnostics_are_thai_and_keep_operational_tokens(self):
        identity = (ROOT / "dm/host/romfs_identity.h").read_text()
        required = (
            "ไม่พบไฟล์ภาพเกมบนอุปกรณ์นี้",
            "ไฟล์ภาพเกมบนอุปกรณ์นี้ไม่สมบูรณ์หรือไม่ถูกต้อง",
            "ไฟล์ภาพเกมบนอุปกรณ์นี้เป็นของเกมคนละเวอร์ชัน",
            "ไม่สามารถอ่านข้อมูลระบุตัวตนไฟล์เกมของแอปนี้ (romfs.id) ได้",
            "คาดว่าต้องใช้: %s",
            '" พบไฟล์: %" PRIu64 " ไบต์, index %016" PRIx64 ".",
            "scripts/push_romfs.sh <device UDID> %s <RomFS.img>",
            "build_ipa_from_nsp.py จะแสดงคำสั่งทั้งหมด",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, identity)
        self.assertNotIn("There is no game file image", identity)
        self.assertNotIn("The game file image on this device", identity)
        self.assertNotIn("On the Mac run:", identity)


    def test_boot_variant_error_is_thai(self):
        self.assertIn("ข้อมูลชุดเกมของแอปนี้ไม่ครบ (ขาดการตั้งค่าหรือไฟล์เกม) โปรดสร้างแอปใหม่", self.main)
        self.assertNotIn("This app's game variant is missing its settings or game data. Rebuild the app.", self.main)

    def test_cloud_save_diagnostics_are_thai_and_keep_dynamic_paths(self):
        required = (
            "ไม่สามารถเปิดบุ๊กมาร์กโฟลเดอร์เซฟบนคลาวด์ที่เลือกได้ (%s)",
            "ไม่สามารถเข้าถึงโฟลเดอร์เซฟบนคลาวด์ที่เลือกได้ (%s)",
            "ไม่สามารถบันทึกบุ๊กมาร์กของ %s: %s",
            "ตั้งค่าโฟลเดอร์เซฟบนคลาวด์เป็น %s",
            "ต้องเลือกโฟลเดอร์เซฟบนคลาวด์อีกครั้ง; ปิดการซิงก์เซฟบนคลาวด์แล้ว",
            "ซิงก์เซฟผ่าน %s",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.cloud)
        for phrase in (
            "the picked cloud-save folder bookmark does not resolve",
            "could not open access to the picked cloud-save folder",
            "could not bookmark",
            "cloud-save folder set to",
            "the cloud-save folder needs to be chosen again",
            "cloud saves through",
        ):
            self.assertNotIn(phrase, self.cloud)

    def test_launcher_accessibility_labels_are_thai_localized(self):
        self.assertIn('_menu.accessibilityLabel = @"เมนู";', self.gamepad)
        self.assertNotIn('_menu.accessibilityLabel = @"Menu";', self.gamepad)
        self.assertIn(".accessibilityLabel(dmThai(s.label))", self.launcher_row)
        self.assertIn(".accessibilityValue(label)", self.launcher_row)


    def test_program_handoff_and_import_progress_are_thai(self):
        self.assertIn('stringWithFormat:@"โปรแกรม %d", index', self.front)
        self.assertNotIn('stringWithFormat:@"program %d", index', self.front)
        self.assertIn('stringWithFormat:@"%@ จาก %@",', self.front)
        self.assertNotIn('stringWithFormat:@"%@ of %@",', self.front)

    def test_cloud_save_fallback_diagnostics_are_thai(self):
        self.assertIn('"ไม่ทราบสาเหตุ"', self.cloud)
        self.assertIn('"บุ๊กมาร์กไม่สามารถเปิดได้อีกครั้ง"', self.cloud)
        self.assertIn('"ไม่มีข้อมูลบุ๊กมาร์ก"', self.cloud)
        self.assertNotIn('"no reason given"', self.cloud)
        self.assertNotIn('"the bookmark does not resolve again"', self.cloud)
        self.assertNotIn('"no bookmark data"', self.cloud)


    def test_main_boot_diagnostics_are_thai_and_preserve_format_tokens(self):
        required = (
            "[RED] boot: ไฟล์ภาพ RomFS %s ไม่ถูกต้อง (errno=%d); กำลังลองใช้โฟลเดอร์แทน",
            "[RED] boot: Documents/%s ไม่ใช่ไฟล์ภาพเกมที่บิลด์นี้ต้องใช้ (ผลตรวจสอบ %d); จะไม่ใช้ไฟล์นี้",
            "boot: ย้าย Documents/romfs ไปไว้ชั่วคราวเพื่อรอลบ (ใช้ Documents/%s แทน)",
            "boot: โหลด DLC จาก %s",
            "[RED] boot: ไม่พบโปรแกรม %d ในแอปนี้; จะใช้โปรแกรม 0 แทน",
            "boot: โปรแกรม %d จาก %s (พารามิเตอร์เริ่มต้น %zu ไบต์)",
            "boot: ไฟล์เกม %s",
        )
        for phrase in required:
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, self.main)


    def test_launcher_uses_only_the_three_agreed_game_source_components(self):
        self.assertIn("Base · Update · DLC", self.launcher)
        self.assertIn("ไฟล์ต้นทาง Base, Update และ DLC", self.launcher)
        self.assertIn("ไม่ต้องเลือกไฟล์ romfs.img หรือโฟลเดอร์ DLC ใน Launcher", self.launcher)

    def test_launcher_does_not_expose_legacy_prepared_image_importers(self):
        forbidden = (
            "pickingGameData",
            "pickingAocFolder",
            "importGameData(from:",
            "importAocFolder(from:",
            "นำเข้าไฟล์เกม (RomFS.img)",
            "นำเข้าโฟลเดอร์ DLC (aoc)",
            "Documents/romfs.img",
            "Documents/aoc.importing",
        )
        for value in forbidden:
            with self.subTest(value=value):
                self.assertNotIn(value, self.launcher)

    def test_direct_swiftui_literals_are_not_english_only(self):
        import re
        paths = (
            IOS / "Launcher.swift",
            IOS / "LauncherRow.swift",
            IOS / "PrewarmUpload.swift",
            IOS / "GameMenu.swift",
        )
        pattern = re.compile(r'\b(?:Text|Button|Section|Label)\s*\(\s*"((?:[^"\\]|\\.)*)"')
        untranslated = []
        for path in paths:
            source = path.read_text()
            for match in pattern.finditer(source):
                value = match.group(1)
                if re.search(r"[A-Za-z]", value) and not re.search(r"[\u0E00-\u0E7F]", value):
                    line = source.count("\n", 0, match.start()) + 1
                    untranslated.append(f"{path.name}:{line}: {value}")
        self.assertEqual([], untranslated, "English-only SwiftUI literals must use Thai text or dmThai(...)")

if __name__ == "__main__":
    unittest.main()
