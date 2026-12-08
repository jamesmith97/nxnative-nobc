// Launcher: the settings screen shown before the game starts (front_ios.m dm_show_launcher). Its settings come from the app's dm/launcher.json (an app of several programs: dm/p<N>/launcher.json), which build_ipa.sh writes for this game
// from dm/games/settings.tsv (dm/games/settings.py): each sets an environment variable the host reads when the game starts. A variable an env file set (Documents/env.txt, the bundle's
// dm/env.txt; main.m lists them in DM_ENV_FILE_KEYS) is shown but kept. All settings share one screen, grouped by section (rows: LauncherRow.swift). Choices that differ from the game's default are kept
// in UserDefaults; Reset to tested defaults shows the defaults, and Play then forgets them. DM_LAUNCHER=0 in Documents/env.txt starts the game at once with the saved choices; DM_SAVED_CHOICES=0 ignores them (and keeps them)
import SwiftUI
import UIKit
import UniformTypeIdentifiers
import os

private func info(_ key: String) -> Any? { Bundle.main.object(forInfoDictionaryKey: key) }


/// Cloud saves: an iCloud Drive folder shared with the Mac app (chosen in its settings window's
/// Cloud saves too). The host brings the save in from there when the game starts and
/// sends it there after each save (dm/host/save_sync.h); the folder is a bookmark (CloudSaves.m).
private struct CloudSavesSection: View {
    let checking: Bool
    let folder: String
    let note: String
    let choose: () -> Void
    let clear: () -> Void

    var body: some View {
        Section {
            HStack {
                Text(dmThai("Cloud saves"))
                Spacer()
                Text(folder.isEmpty ? dmThai("Off") : (folder as NSString).lastPathComponent)
                    .foregroundStyle(.secondary).lineLimit(1).truncationMode(.middle)
            }
            Button(folder.isEmpty ? dmThai("Choose a folder in iCloud Drive…") : dmThai("Choose a different folder…"), action: choose)
                .disabled(checking)
            if !folder.isEmpty {
                Button(dmThai("Turn off cloud saves"), role: .destructive, action: clear)
                    .disabled(checking)
            }
        } footer: {
            Text(dmThai(note.isEmpty
                 ? "Choose a folder in iCloud Drive, and the same one in the Mac app's Cloud saves. The save comes in when the game starts and goes out after each save; a save that is replaced is kept in save-backups."
                 : note))
        }
    }
}

private struct LauncherView: View {
    @ObservedObject var m: LauncherModel
    let play: () -> Void
    @State private var memory = os_proc_available_memory()
    @State private var checking = false
    @State private var check = 0   // which Play the running check is for: one the player went on from without it is dropped
    @State private var report: SaveSyncReport?
    @State private var asking: SaveSyncReport.Step?
    @State private var pickingCloudFolder = false
    @State private var pickingGameData = false
    @State private var pickingAocFolder = false
    @State private var importingAoc = false
    @State private var importingGameData = false
    @State private var gameDataNote = "เลือกไฟล์ RomFS.img ของเกมเพื่อให้แอปใช้รันเกมจากไฟล์ภายนอก IPA"
    @State private var cloudFolder = ""
    @State private var cloudNote = ""

    var body: some View {
        GeometryReader { geometry in
            // Landscape: the game's name and Play on the left third, the settings beside them; upright (Rotation, an iPad turned), the name and Play above the settings
            if geometry.size.width >= geometry.size.height {
                HStack(spacing: 0) {
                    header(icon: 96)
                        .padding(16)
                        .frame(width: geometry.size.width / 3, height: geometry.size.height)
                    settingsList.frame(width: geometry.size.width * 2 / 3)
                }
            } else {
                VStack(spacing: 0) {
                    header(icon: 64).padding(.horizontal, 16).padding(.vertical, 12)
                    settingsList
                }
            }
        }
        .preferredColorScheme(.dark)
        // Native fileImporter above the landscape/portrait split: presents UIDocumentPickerViewController directly (not embedded as a child of a SwiftUI sheet host), avoids per-row Section modifiers (LNPANDY/NX2Apple#315), and keeps picker identity across orientation changes (seedds/nxnative#3278).
        .fileImporter(isPresented: $pickingCloudFolder, allowedContentTypes: [.folder]) { result in
            switch result {
            case .success(let url):
                if dm_store_cloud_saves(url) {
                    cloudNote = "Saved. The game uses this folder when you press Play."
                    refreshCloudSaves()
                } else {
                    cloudNote = "That folder could not be remembered — try a different one."
                }
            case .failure(let error):
                let ns = error as NSError
                if error is CancellationError || (ns.domain == NSCocoaErrorDomain && ns.code == NSUserCancelledError) { return }
                fputs("launcher: cloud-save folder picker failed: \(error.localizedDescription)\n", stderr)
                cloudNote = "That folder could not be opened — try a different one."
            }
        }
        .fileImporter(isPresented: $pickingGameData, allowedContentTypes: [.data], allowsMultipleSelection: false) { result in
            switch result {
            case .success(let urls):
                guard let url = urls.first else { return }
                importGameData(from: url)
            case .failure(let error):
                let ns = error as NSError
                if error is CancellationError || (ns.domain == NSCocoaErrorDomain && ns.code == NSUserCancelledError) { return }
                gameDataNote = "เลือกไฟล์เกมไม่สำเร็จ: \(error.localizedDescription)"
            }
        }
        .fileImporter(isPresented: $pickingAocFolder, allowedContentTypes: [.folder], allowsMultipleSelection: false) { result in
            switch result {
            case .success(let urls):
                guard let url = urls.first else { return }
                importAocFolder(from: url)
            case .failure(let error):
                let ns = error as NSError
                if error is CancellationError || (ns.domain == NSCocoaErrorDomain && ns.code == NSUserCancelledError) { return }
                gameDataNote = "เลือกโฟลเดอร์ DLC ไม่สำเร็จ: \(error.localizedDescription)"
            }
        }
        .confirmationDialog(dmThai(SaveSyncReport.chooseTitle), isPresented: isAsking(.choose), titleVisibility: .visible, presenting: report) { r in
            Button(dmThai(r.localLabel(here: "iPhone"))) { go(r.localChoice) }
            Button(dmThai(r.cloudLabel)) { go(r.cloudChoice) }
            Button("ยกเลิก", role: .cancel) {}
        } message: { r in Text(dmThai(r.chooseMessage(here: "iPhone"))) }
        .confirmationDialog(dmThai(SaveSyncReport.unreadableTitle), isPresented: isAsking(.unreadable), titleVisibility: .visible, presenting: report) { r in
            Button("ใช้ข้อมูลบันทึกใน iPhone เครื่องนี้") { go("offline") }   // the mount does not wait for the cloud again
            Button("ลองอีกครั้ง") { DispatchQueue.main.async { start() } }
            Button("ยกเลิก", role: .cancel) {}
        } message: { r in Text(dmThai(r.unreadableMessage(here: "iPhone"))) }
        .confirmationDialog(dmThai(SaveSyncReport.missingTitle), isPresented: isAsking(.missing), titleVisibility: .visible, presenting: report) { r in
            Button("ลองอีกครั้ง") { DispatchQueue.main.async { start() } }
            Button("เล่นโดยไม่ส่งข้อมูล") { go("offline") }   // this iPhone's save, not sent: the next start compares again
            Button(dmThai(r.sendLabel(here: "iPhone")), role: .destructive) { go(r.localChoice) }   // local:none
            Button("ยกเลิก", role: .cancel) {}
        } message: { r in Text(dmThai(r.missingMessage(here: "iPhone"))) }
        .task {
            while !Task.isCancelled {
                memory = os_proc_available_memory()
                try? await Task.sleep(for: .seconds(2))
            }
        }
        // Rotation turns the screen as soon as it is picked, before Play (front_ios.m dm_rotation_set); the saved pick at once when the screen shows
        .onAppear {
            refreshCloudSaves()
            LanPlay.follow(m)
            if let v = m.values["DM_ROTATION"] { dm_rotation_set(v) }
        }
        .onChange(of: m.values["DM_NETWORK"] ?? "") { _, _ in LanPlay.follow(m) }
        .onChange(of: m.values["DM_ROTATION"]) { _, v in if let v { dm_rotation_set(v) } }
    }

    /// Import game data separately from the app bundle. A .part file is never used by main.m.
    private func importGameData(from source: URL) {
        guard source.pathExtension.lowercased() == "img" else {
            gameDataNote = "ไฟล์ไม่ถูกต้อง: กรุณาเลือกไฟล์ .img ของ RomFS"
            return
        }
        importingGameData = true
        gameDataNote = "กำลังคัดลอกไฟล์เกมไปยังพื้นที่จัดเก็บของแอป…"
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default
            let doc = fm.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let target = doc.appendingPathComponent("romfs.img")
            let partial = doc.appendingPathComponent("romfs.img.part")
            let backup = doc.appendingPathComponent("romfs.img.previous")
            var failure: String?
            var coordinatedRead = false
            // Recover the last known-good image if the app was terminated after moving it aside.
            if !fm.fileExists(atPath: target.path), fm.fileExists(atPath: backup.path) {
                do { try fm.moveItem(at: backup, to: target) }
                catch { failure = "กู้คืนไฟล์เกมเดิมไม่สำเร็จ: \(error.localizedDescription)" }
            }
            let scoped = source.startAccessingSecurityScopedResource()
            defer { if scoped { source.stopAccessingSecurityScopedResource() } }
            var coordinationError: NSError?
            if failure == nil {
                NSFileCoordinator(filePresenter: nil).coordinate(readingItemAt: source, options: .withoutChanges, error: &coordinationError) { coordinated in
                    coordinatedRead = true
                    do {
                        try? fm.removeItem(at: partial)
                        let sourceAttributes = try fm.attributesOfItem(atPath: coordinated.path)
                        let sourceSize = (sourceAttributes[.size] as? NSNumber)?.int64Value ?? 0
                        guard sourceSize > 0 else {
                            throw NSError(domain: "NxNative.GameDataImport", code: 1, userInfo: [NSLocalizedDescriptionKey: "ไฟล์เกมว่างเปล่า"])
                        }
                        try fm.copyItem(at: coordinated, to: partial)
                        let attributes = try fm.attributesOfItem(atPath: partial.path)
                        let copiedSize = (attributes[.size] as? NSNumber)?.int64Value ?? 0
                        guard copiedSize == sourceSize else {
                            throw NSError(domain: "NxNative.GameDataImport", code: 2, userInfo: [NSLocalizedDescriptionKey: "ขนาดไฟล์หลังคัดลอกไม่ตรงกับต้นฉบับ"])
                        }
                        try? fm.removeItem(at: backup)
                    if fm.fileExists(atPath: target.path) { try fm.moveItem(at: target, to: backup) }
                    do {
                        try fm.moveItem(at: partial, to: target)
                        try? fm.removeItem(at: backup)
                    } catch {
                        if fm.fileExists(atPath: backup.path) { try? fm.moveItem(at: backup, to: target) }
                        throw error
                    }
                    } catch {
                        failure = error.localizedDescription
                        try? fm.removeItem(at: partial)
                    }
                }
            }
            if let coordinationError, failure == nil { failure = coordinationError.localizedDescription }
            if !coordinatedRead, failure == nil {
                failure = "ระบบไม่สามารถเปิดอ่านไฟล์ที่เลือกได้"
            }
            DispatchQueue.main.async {
                importingGameData = false
                if let failure {
                    gameDataNote = "นำเข้าไม่สำเร็จ: \(failure)"
                } else {
                    let finalAttributes = try? fm.attributesOfItem(atPath: target.path)
                    let size = (finalAttributes?[.size] as? NSNumber)?.int64Value ?? 0
                    gameDataNote = "นำเข้าไฟล์แล้ว (\(ByteCountFormatter.string(fromByteCount: size, countStyle: .file))). ระบบจะตรวจ RomFS และ romfs.id อีกครั้งเมื่อเริ่มเกม"
                }
            }
        }
    }

    /// Import prepared DLC images (aoc/<numeric index>.img) separately from the app.
    private func importAocFolder(from source: URL) {
        importingAoc = true
        gameDataNote = "กำลังนำเข้าโฟลเดอร์ DLC…"
        DispatchQueue.global(qos: .userInitiated).async {
            let fm = FileManager.default
            let doc = fm.urls(for: .documentDirectory, in: .userDomainMask)[0]
            let target = doc.appendingPathComponent("aoc", isDirectory: true)
            let partial = doc.appendingPathComponent("aoc.importing", isDirectory: true)
            let backup = doc.appendingPathComponent("aoc.previous", isDirectory: true)
            var failure: String?
            var coordinatedRead = false
            let scoped = source.startAccessingSecurityScopedResource()
            defer { if scoped { source.stopAccessingSecurityScopedResource() } }
            // Recover an interrupted replacement before staging another import.
            // If the new target exists, promotion completed; otherwise restore the last known-good folder.
            if fm.fileExists(atPath: backup.path) {
                if !fm.fileExists(atPath: target.path) {
                    do { try fm.moveItem(at: backup, to: target) }
                    catch { failure = "กู้คืนโฟลเดอร์ DLC เดิมไม่สำเร็จ: \(error.localizedDescription)" }
                } else {
                    try? fm.removeItem(at: backup)
                }
            }
            var coordinationError: NSError?
            if failure == nil {
                NSFileCoordinator(filePresenter: nil).coordinate(readingItemAt: source, options: .withoutChanges, error: &coordinationError) { coordinated in
                coordinatedRead = true
                do {
                    var isDirectory: ObjCBool = false
                    guard fm.fileExists(atPath: coordinated.path, isDirectory: &isDirectory), isDirectory.boolValue else {
                        throw NSError(domain: "NxNative.DLCImport", code: 1, userInfo: [NSLocalizedDescriptionKey: "รายการที่เลือกไม่ใช่โฟลเดอร์"])
                    }
                    let entries = try fm.contentsOfDirectory(at: coordinated, includingPropertiesForKeys: [.isRegularFileKey, .fileSizeKey, .isSymbolicLinkKey], options: [.skipsHiddenFiles])
                    let images = entries.filter { $0.pathExtension.lowercased() == "img" }
                    guard !images.isEmpty else {
                        throw NSError(domain: "NxNative.DLCImport", code: 2, userInfo: [NSLocalizedDescriptionKey: "ไม่พบไฟล์ DLC .img ในโฟลเดอร์"])
                    }
                    guard entries.count == images.count else {
                        throw NSError(domain: "NxNative.DLCImport", code: 3, userInfo: [NSLocalizedDescriptionKey: "โฟลเดอร์ DLC ต้องมีเฉพาะไฟล์ .img โดยตรง ไม่มีโฟลเดอร์ย่อยหรือไฟล์ชนิดอื่น"])
                    }
                    var seenIndices = Set<Int>()
                    for image in images {
                        let name = image.deletingPathExtension().lastPathComponent
                        let values = try image.resourceValues(forKeys: [.isRegularFileKey, .fileSizeKey, .isSymbolicLinkKey])
                        guard let index = Int(name), (0...2000).contains(index),
                              seenIndices.insert(index).inserted,
                              values.isRegularFile == true, values.isSymbolicLink != true, (values.fileSize ?? 0) > 0 else {
                            throw NSError(domain: "NxNative.DLCImport", code: 4, userInfo: [NSLocalizedDescriptionKey: "ไฟล์ DLC ต้องเป็นไฟล์ .img ชื่อเลขลำดับ 0–2000 ไม่ซ้ำ และมีข้อมูล"])
                        }
                    }
                    try? fm.removeItem(at: partial)
                    try fm.copyItem(at: coordinated, to: partial)
                    let copied = try fm.contentsOfDirectory(at: partial, includingPropertiesForKeys: [.fileSizeKey], options: [.skipsHiddenFiles]).filter { $0.pathExtension.lowercased() == "img" }
                    guard copied.count == images.count else {
                        throw NSError(domain: "NxNative.DLCImport", code: 4, userInfo: [NSLocalizedDescriptionKey: "จำนวนไฟล์ DLC หลังคัดลอกไม่ตรงกับต้นฉบับ"])
                    }
                    for image in images {
                        let destination = partial.appendingPathComponent(image.lastPathComponent)
                        let before = try image.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
                        let after = try destination.resourceValues(forKeys: [.fileSizeKey]).fileSize ?? 0
                        guard before > 0, before == after else {
                            throw NSError(domain: "NxNative.DLCImport", code: 5, userInfo: [NSLocalizedDescriptionKey: "ขนาดไฟล์ DLC หลังคัดลอกไม่ตรงกับต้นฉบับ"])
                        }
                    }
                    try? fm.removeItem(at: backup)
                    if fm.fileExists(atPath: target.path) { try fm.moveItem(at: target, to: backup) }
                    do {
                        try fm.moveItem(at: partial, to: target)
                        try? fm.removeItem(at: backup)
                    } catch {
                        if fm.fileExists(atPath: backup.path) { try? fm.moveItem(at: backup, to: target) }
                        throw error
                    }
                } catch {
                    failure = error.localizedDescription
                    try? fm.removeItem(at: partial)
                }
                }
            }
            if let coordinationError, failure == nil { failure = coordinationError.localizedDescription }
            if !coordinatedRead, failure == nil { failure = "ระบบไม่สามารถเปิดอ่านโฟลเดอร์ DLC ที่เลือกได้" }
            DispatchQueue.main.async {
                importingAoc = false
                if let failure {
                    gameDataNote = "นำเข้า DLC ไม่สำเร็จ: \(failure)"
                } else {
                    gameDataNote = "นำเข้าโฟลเดอร์ DLC แล้ว ระบบจะโหลดจาก Documents/aoc เมื่อเริ่มเกม"
                }
            }
        }
    }

    private func refreshCloudSaves() {
        var stale: ObjCBool = false
        cloudFolder = dm_cloud_saves_path(&stale) ?? ""
        if stale.boolValue && cloudFolder.isEmpty {
            cloudNote = "The folder you chose before is no longer readable. Please choose it again."
        }
    }

    private func header(icon size: CGFloat) -> some View {
        VStack(spacing: size > 64 ? 16 : 8) {
            if let icon = appIcon() {
                Image(uiImage: icon).resizable().frame(width: size, height: size)
                    .clipShape(RoundedRectangle(cornerRadius: size * 22 / 96))
                    .accessibilityHidden(true)
            }
            Text(dmThai((info("CFBundleDisplayName") as? String) ?? "Game"))
                .font(.title.weight(.bold)).multilineTextAlignment(.center)
            Text(dmThai("Version \((info("CFBundleShortVersionString") as? String) ?? "")"))
                .font(.callout).foregroundStyle(.secondary)
            playButton
        }
    }

    private var settingsList: some View {
        List {
            ForEach(m.sections, id: \.self) { section in
                let rows = m.rows(in: section)
                if !rows.isEmpty {
                    Section(dmThai(section)) {
                        ForEach(rows) { row in
                            SettingRow(s: row, m: m)
                            if row.env == "DM_NETWORK", m.values["DM_NETWORK"] == "lan" { LanPeersField(m: m) }
                        }
                    }
                }
            }
            Section {
                Button(dmThai("Reset to tested defaults")) { m.reset() }
                    .disabled(!m.changed)
            } footer: {
                Text(dmThai("Brings back all settings this game was tested with."))
            }
            // The background save check reads the selected folder until it returns.
            Section {
                Button {
                    pickingGameData = true
                } label: {
                    HStack {
                        Label("นำเข้าไฟล์เกม (RomFS.img)", systemImage: "folder.badge.plus")
                        Spacer()
                        if importingGameData { ProgressView() }
                    }
                }
                .disabled(importingGameData)
                Text(dmThai(gameDataNote))
                    .font(.footnote).foregroundStyle(.secondary)
                Button {
                    pickingAocFolder = true
                } label: {
                    HStack {
                        Label("นำเข้าโฟลเดอร์ DLC (aoc)", systemImage: "folder.badge.plus")
                        Spacer()
                        if importingAoc { ProgressView() }
                    }
                }
                .disabled(importingAoc || importingGameData)
            } header: {
                Text("ไฟล์เกม")
            } footer: {
                Text("IPA เป็นตัวรันเกมเท่านั้น: RomFS.img และโฟลเดอร์ DLC (aoc ที่มีไฟล์เลขลำดับ .img) เก็บแยกใน Documents; Base.nsp / Update.nsp ต้องผ่านขั้นตอนเตรียมข้อมูลก่อน")
            }
            CloudSavesSection(
                checking: checking,
                folder: cloudFolder,
                note: cloudNote,
                choose: { pickingCloudFolder = true },
                clear: { dm_clear_cloud_saves(); refreshCloudSaves(); cloudNote = "" }
            )
            if PrewarmManifestUpdate.available || PrewarmUpload.available {
                Section {
                    if PrewarmManifestUpdate.available { PrewarmManifestSetting() }
                    if PrewarmUpload.available { PrewarmUploadSetting() }
                }
            }
            Section {
                HStack {
                    Text(dmThai("Memory available"))
                    Spacer()
                    Text(ByteCountFormatter.string(fromByteCount: Int64(memory), countStyle: .memory)).monospacedDigit().foregroundStyle(.secondary)
                }
            }
        }
        .listStyle(.insetGrouped)
        .contentMargins(.horizontal, 12, for: .scrollContent)
    }

    @ViewBuilder var playButton: some View {
        let button = Button(action: start) { Text(dmThai("Play")).font(.title3.weight(.semibold)).frame(maxWidth: 220) }.controlSize(.large).disabled(checking)
        if #available(iOS 26.0, *) { button.buttonStyle(.glassProminent) } else { button.buttonStyle(.borderedProminent) }
        if checking {
            VStack(spacing: 6) {
                HStack(spacing: 6) { ProgressView(); Text("กำลังตรวจสอบข้อมูลบันทึกบน iCloud…").font(.callout).foregroundStyle(.secondary) }
                Button("เล่นโดยไม่ใช้ข้อมูลนี้") { check += 1; go("offline") }.font(.callout)
            }
        }
    }

    private func isAsking(_ step: SaveSyncReport.Step) -> Binding<Bool> {
        Binding(get: { asking == step }, set: { if !$0 && asking == step { asking = nil } })
    }

    /// Play, once the cloud's save is compared with this iPhone's (save_sync_report, SaveSyncReport): a save that changed on both sides is the player's pick, not the
    /// newer file's, and a cloud save that did not come is said so before the game starts without it.
    private func start() {
        dm_cloud_saves_env()   // DM_SAVE_SYNC from the picked folder, as the game's mount will read it (front_ios.m calls it again at the start)
        let folder = getenv("DM_SAVE_SYNC").map { String(cString: $0) }
        guard let folder, SaveSyncReport.syncEnabled(folder) else { go(nil); return }
        check += 1; checking = true; asking = nil
        let mine = check
        DispatchQueue.global(qos: .userInitiated).async {
            let r = Self.compare(folder: folder)
            DispatchQueue.main.async {
                guard checking, check == mine else { return }   // the player played without it
                checking = false
                switch SaveSyncReport.step(r) {
                case .play(let choice): go(choice)
                case let step: report = r; asking = step
                }
            }
        }
    }

    /// Blocks while the cloud's file downloads (SaveSyncReport.waitMs at most). nil: no report (the host then decides as it always did)
    private static func compare(folder: String) -> SaveSyncReport? {
        // getenv, not ProcessInfo.environment: main.m sets DM_SAVE and applies env.txt after that snapshot
        guard let save = getenv("DM_SAVE") else { fputs("launcher: save sync: no DM_SAVE\n", stderr); return nil }
        var buf = [CChar](repeating: 0, count: 1024)
        let r = folder.withCString { save_sync_report(save, dm_save_title(), $0, SaveSyncReport.waitMs, &buf, buf.count) }
        guard r == 0 else {
            fputs("launcher: save sync: no report on \(String(cString: save))\n", stderr)
            return nil
        }
        let line = String(cString: buf)
        fputs("launcher: save sync: \(line)\n", stderr)
        return SaveSyncReport(line: line)
    }

    private func go(_ choice: String?) {
        asking = nil
        if let choice { setenv("DM_SAVE_SYNC_CHOICE", choice, 1); fputs("launcher: DM_SAVE_SYNC_CHOICE=\(choice)\n", stderr) }
        play()
    }

    private func appIcon() -> UIImage? {
        if let i = UIImage(named: "AppIcon") { return i }
        guard let icons = info("CFBundleIcons") as? [String: Any], let primary = icons["CFBundlePrimaryIcon"] as? [String: Any],
              let files = primary["CFBundleIconFiles"] as? [String], let last = files.last else { return nil }
        return UIImage(named: last)
    }
}

// Shows the launcher over the root view controller and calls done once the settings are in the environment; false (done is not called) when there is no launcher
@_cdecl("dm_show_launcher")
public func dmShowLauncher(_ viewController: UnsafeMutableRawPointer, _ done: @convention(c) () -> Void) -> Bool {
    // a game of several programs (main.m): the running program's settings, in its dm/p<N>
    let dir = getenv("DM_APP_DM").map { URL(fileURLWithPath: String(cString: $0)) } ?? Bundle.main.resourceURL?.appendingPathComponent("dm")
    guard let url = dir?.appendingPathComponent("launcher.json"), let data = try? Data(contentsOf: url) else { return false }
    guard let file = try? JSONDecoder().decode(SettingsFile.self, from: data), !file.settings.isEmpty else { fputs("[RED] launcher: dm/launcher.json cannot be read; starting the game\n", stderr); return false }
    let model = LauncherModel(file.settings)
    gameMenuModel = model   // the in-game menu shows and saves the same choices (GameMenu.swift)
    if ProcessInfo.processInfo.environment["DM_LAUNCHER"] == "0" { fputs("launcher: off (DM_LAUNCHER=0)\n", stderr); model.apply(persist: false); return false }
    let parent = Unmanaged<UIViewController>.fromOpaque(viewController).takeUnretainedValue()
    var host: UIViewController?
    let view = LauncherView(m: model) {
        guard let h = host else { return }
        model.apply()
        LanPlay.finish()
        host = nil
        h.dismiss(animated: false) { done() }
    }
    let h = DmHostingController(rootView: view)
    h.modalPresentationStyle = .fullScreen
    host = h
    parent.present(h, animated: false)
    fputs("launcher: \(file.settings.count) settings shown\n", stderr)
    return true
}
