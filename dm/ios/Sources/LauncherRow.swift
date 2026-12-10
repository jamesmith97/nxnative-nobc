// One launcher setting as a row (a menu, a slider with its percentage, a toggle), shared by the iOS launcher (Launcher.swift) and the Mac app's settings window (dm/mac/Launcher.swift).
// A row whose setting is fixed by an env file or by the launch environment is shown but disabled.
import SwiftUI

// Shared by the iOS launcher and standalone Swift source tests.
// Thai-first display strings for the iOS launcher and in-game menu.
// Values and environment keys remain unchanged; this only translates presentation text.
import Foundation

func dmThai(_ value: String) -> String {
    let noteParts = value.components(separatedBy: " · ")
    if noteParts.count > 1 { return noteParts.map { dmThai($0) }.joined(separator: " · ") }
    let exact0: [String: String] = [
"Game":"เกม","Controls":"การควบคุม","Performance":"ประสิทธิภาพ",
        "Frame rate":"อัตราเฟรม","Frame generation":"สร้างเฟรมแทรก","Dynamic resolution":"ความละเอียดแบบไดนามิก",
        "Render scale":"สเกลการเรนเดอร์","Console mode":"โหมดเครื่องเล่น","Docked":"โหมดเชื่อมต่อจอ","Handheld":"โหมดพกพา",
        "Auto":"อัตโนมัติ","TV resolution":"ความละเอียดทีวี","Upscaling":"เพิ่มความละเอียดภาพ","Standard":"มาตรฐาน",
        "Game's own":"ของเกม","Off":"ปิด","On":"เปิด","Texture filtering":"การกรองพื้นผิว","Game default":"ค่าเริ่มต้นของเกม",
        "Game language":"ภาษาเกม","Window":"หน้าต่าง","Fullscreen":"เต็มหน้าจอ","Picture":"ภาพ","Fit":"พอดีจอ","Fill":"เต็มจอ",
        "Rotation":"การหมุนหน้าจอ","Automatic":"อัตโนมัติ","Landscape":"แนวนอน","Portrait":"แนวตั้ง",
        "Frame-rate counter":"ตัวแสดงอัตราเฟรม","Touch feedback":"การตอบสนองการสัมผัส","Motion controls":"การควบคุมด้วยการเคลื่อนไหว",
        "Game rumble":"แรงสั่นจากเกม","Rumble strength":"ระดับแรงสั่น","Rumble cutoff":"เกณฑ์เริ่มแรงสั่น",
        "Press a button to join":"กดปุ่มเพื่อเข้าร่วม","Switch 2 controllers":"คอนโทรลเลอร์ Switch 2",
        "LAN play":"เล่นผ่านเครือข่าย LAN","Microphone":"ไมโครโฟน","Picture shape":"สัดส่วนภาพ",
        "Frame buffering":"บัฟเฟอร์เฟรม","Metal 4 pipelines":"ไปป์ไลน์ Metal 4","Pipeline prebuild":"เตรียมไปป์ไลน์ล่วงหน้า",
    ]
    let exact1: [String: String] = [
        "Encode thread":"เธรดเข้ารหัส","Hold frames when late":"คงเฟรมเมื่อเรนเดอร์ไม่ทัน","Performance HUD":"HUD ประสิทธิภาพ",
        "30 fps":"30 fps","40 fps":"40 fps","60 fps":"60 fps","120 fps":"120 fps",
        "720p":"720p","1080p":"1080p","1440p":"1440p","4K":"4K","BT.2446":"BT.2446",
        "Cloud saves":"บันทึกเกมบน iCloud","Choose a folder in iCloud Drive…":"เลือกโฟลเดอร์ใน iCloud Drive…",
        "Choose a different folder…":"เลือกโฟลเดอร์อื่น…","Turn off cloud saves":"ปิดการบันทึกบน iCloud",
        "Reset to tested defaults":"คืนค่าเริ่มต้นที่ทดสอบแล้ว",
        "Brings back all settings this game was tested with.":"คืนค่าการตั้งค่าทั้งหมดตามค่าที่ทดสอบกับเกมนี้",
        "Memory available":"หน่วยความจำที่เหลือ","Play":"เริ่มเกม","Players on this network":"ผู้เล่นในเครือข่ายนี้",
        "Set at launch":"กำหนดตอนเปิดเกม","Set by an env file":"กำหนดจากไฟล์ env",
        "More settings on the start screen":"การตั้งค่าเพิ่มเติมอยู่ที่หน้าก่อนเริ่มเกม",
        "Controller layout":"รูปแบบปุ่มควบคุม","Tap":"แตะ","Set in env.txt":"กำหนดไว้ใน env.txt",
        "Take Screenshot":"ถ่ายภาพหน้าจอ","Cancel":"ยกเลิก","Try Again":"ลองอีกครั้ง",
    ]
    let exact2: [String: String] = [
        "Play Without It":"เล่นโดยไม่ใช้ข้อมูลนี้","Play Without Sending":"เล่นโดยไม่ส่งข้อมูล",
        "Play This iPhone's Save":"ใช้ข้อมูลบันทึกใน iPhone เครื่องนี้","Game files":"ไฟล์เกม",
        "MetalFX":"MetalFX","Game's HDR":"HDR ของเกม","2x":"2 เท่า","4x":"4 เท่า","8x":"8 เท่า","16x":"16 เท่า",
        "Display mode":"โหมดการแสดงผล","Game's upscaler":"ตัวเพิ่มความละเอียดของเกม","HDR":"HDR",
        "Microphone gain":"ระดับเสียงไมโครโฟน","Match screen":"ปรับตามหน้าจอ","MacBook (16:10)":"MacBook (16:10)","iPhone Duo screen (1.43:1)":"หน้าจอ iPhone Duo (1.43:1)","16:9 (Switch)":"16:9 (Switch)",
        "Shows 60 frames a second while the game draws 30 by synthesizing a frame between each two presents. Less work and heat than 60 fps, with more input delay than real 60; fast motion can smear.":"แสดงผล 60 เฟรมต่อวินาทีจากการสร้างเฟรมแทรกระหว่างเฟรมจริง 30 เฟรม ใช้ภาระ GPU และความร้อนน้อยกว่าการเรนเดอร์ 60 fps จริง แต่เพิ่มความหน่วงอินพุตและอาจเกิดภาพเบลอเมื่อเคลื่อนไหวเร็ว",
        "Lets the game lower its resolution under load. Turn off to keep full resolution for the selected console mode.":"อนุญาตให้เกมลดความละเอียดเมื่อเครื่องทำงานหนัก ปิดตัวเลือกนี้เพื่อคงความละเอียดเต็มตามโหมดเครื่องเล่นที่เลือก",
        "Auto follows the game (Dread: 60 in play, 30 in cutscenes); 30 runs the GPU less and keeps the phone cooler.":"อัตโนมัติจะใช้ค่าตามเกม (Dread: 60 fps ระหว่างเล่น และ 30 fps ในฉากคัตซีน) ส่วน 30 fps ช่วยลดภาระ GPU และความร้อน",
        "Higher renders more pixels: slower and warmer.":"ความละเอียดสูงขึ้นทำให้เรนเดอร์จำนวนพิกเซลมากขึ้น จึงทำงานช้าลงและเกิดความร้อนมากขึ้น",
        "Uses more GPU time and can increase heat.":"ใช้เวลาประมวลผล GPU มากขึ้นและอาจทำให้เครื่องร้อนขึ้น",
        "Sharper ground and walls seen at an angle. 16x costs little on a Mac.":"ทำให้พื้นผิวและกำแพงที่มองเฉียงคมชัดขึ้น ค่า 16x ใช้ทรัพยากรเพิ่มไม่มากบน Mac",
        "Fill crops the game's 16:9 picture to cover the screen. Health bars, subtitles or maps near the edges can be cut off. A full-screen picture without cropping needs a patch for each game.":"โหมดเต็มจอจะตัดภาพ 16:9 ของเกมเพื่อให้เต็มหน้าจอ แถบพลังชีวิต คำบรรยาย หรือแผนที่บริเวณขอบภาพอาจถูกตัด หากต้องการเต็มจอโดยไม่ตัดภาพ ต้องมีแพตช์เฉพาะเกม",
    ]
    let exact3: [String: String] = [
        "Tilt and gyro aiming; hold L3 and R3 for one second to recenter. Shaking works either way.":"ใช้การเอียงและไจโรในการเล็ง กด L3 และ R3 ค้างหนึ่งวินาทีเพื่อปรับจุดศูนย์กลาง การเขย่ายังใช้งานได้ทั้งสองโหมด",
        "Plays Joy-Con 2 and Pro Controller 2 over Bluetooth: hold Sync on one during the game to pair it (on iPhone and iPad, after each start). The system asks once for Bluetooth access.":"เชื่อมต่อ Joy-Con 2 และ Pro Controller 2 ผ่าน Bluetooth โดยกดปุ่ม Sync ระหว่างเล่นเพื่อจับคู่ (บน iPhone และ iPad ต้องจับคู่ใหม่หลังเปิดเกมแต่ละครั้ง) ระบบจะขออนุญาต Bluetooth หนึ่งครั้ง",
        "Finds other players on the same Wi-Fi. For Ethernet, enter peer addresses. The system asks for local network access when this is turned on. If a player does not appear, add their address.":"ค้นหาผู้เล่นอื่นในเครือข่าย Wi-Fi เดียวกัน หากใช้ Ethernet ให้กรอกที่อยู่ของผู้เล่น ระบบจะขออนุญาตเข้าถึงเครือข่ายภายในเมื่อเปิดใช้งาน หากไม่พบผู้เล่น ให้เพิ่มที่อยู่ด้วยตนเอง",
        "Lets the game hear your microphone. macOS asks for access when you launch with this enabled.":"อนุญาตให้เกมรับเสียงจากไมโครโฟน macOS จะขออนุญาตเมื่อเริ่มเกมขณะเปิดตัวเลือกนี้",
        "Taller shapes render more pixels and can increase GPU time and heat.":"สัดส่วนภาพที่สูงขึ้นทำให้เรนเดอร์พิกเซลมากขึ้น และอาจเพิ่มภาระ GPU กับความร้อน",
        "Up to one frame more display latency.":"อาจเพิ่มความหน่วงในการแสดงผลได้สูงสุดหนึ่งเฟรม",
        "Keeps a pipeline archive; uses more memory.":"เก็บคลัง Pipeline ไว้และใช้หน่วยความจำเพิ่มขึ้น",
        "The first start waits a few minutes for it, once.":"การเปิดเกมครั้งแรกจะใช้เวลารอสักครู่เพื่อเตรียมข้อมูล ขั้นตอนนี้เกิดขึ้นครั้งเดียว",
        "กำหนดตอนเปิดเกม":"กำหนดเมื่อเริ่มเกม",
        "Choose a user":"เลือกผู้เล่น","Choose who will play. Each user keeps separate progress.":"เลือกผู้เล่น แต่ละคนจะมีข้อมูลความคืบหน้าแยกกัน",
"Brighter picture on an HDR (EDR) screen. A brighter screen uses more power.":"ภาพสว่างขึ้นบนหน้าจอ HDR (EDR) โดยหน้าจอที่สว่างขึ้นจะใช้พลังงานมากขึ้น",
        "System Default":"ค่าเริ่มต้นของระบบ","Selected device unavailable":"อุปกรณ์ที่เลือกไม่พร้อมใช้งาน","Microphone input":"อินพุตไมโครโฟน",
        "Advanced settings":"การตั้งค่าขั้นสูง","Show this window at launch":"แสดงหน้าต่างนี้เมื่อเปิดแอป","Expanded":"ขยายแล้ว","Collapsed":"ย่อแล้ว",
        "Checking the cloud save…":"กำลังตรวจสอบข้อมูลบันทึกบน iCloud…","Waiting for iCloud to deliver this game's save.":"กำลังรอให้ iCloud ดาวน์โหลดข้อมูลบันทึกของเกมนี้",
        "Quit":"ออกจากเกม","Cancel":"ยกเลิก","Reset to tested defaults":"คืนค่าเริ่มต้นที่ทดสอบแล้ว",
        "Choose a folder in iCloud Drive, and the same one in the Mac app's Cloud saves. The save comes in when the game starts and goes out after each save; a save that is replaced is kept in save-backups.":"เลือกโฟลเดอร์ใน iCloud Drive และเลือกโฟลเดอร์เดียวกันในส่วนบันทึกเกมบน iCloud ของแอป Mac ข้อมูลบันทึกจะถูกดาวน์โหลดเมื่อเริ่มเกมและอัปโหลดหลังบันทึกแต่ละครั้ง โดยข้อมูลที่ถูกแทนที่จะเก็บไว้ใน save-backups",
        "Saved. The game uses this folder when you press Play.":"บันทึกแล้ว เกมจะใช้โฟลเดอร์นี้เมื่อคุณกดเริ่มเกม",
        "That folder could not be remembered — try a different one.":"ไม่สามารถจดจำโฟลเดอร์นี้ได้ โปรดลองเลือกโฟลเดอร์อื่น",
        "That folder could not be opened — try a different one.":"ไม่สามารถเปิดโฟลเดอร์นี้ได้ โปรดลองเลือกโฟลเดอร์อื่น",
        "The folder you chose before is no longer readable. Please choose it again.":"ไม่สามารถอ่านโฟลเดอร์ที่เลือกไว้ก่อนหน้านี้แล้ว โปรดเลือกโฟลเดอร์อีกครั้ง",

        "Add user":"เพิ่มผู้เล่น","Skip":"ข้าม","Save failed":"บันทึกไม่สำเร็จ"
    ]
    let exact5: [String: String] = [
        "Contribute prewarm lists automatically":"ร่วมส่งรายการเตรียม Shader โดยอัตโนมัติ",
        "Sends pso_user.tsv, the game title ID, and version to the nxnative inbox.":"ส่งไฟล์ pso_user.tsv, รหัสเกม และเวอร์ชันไปยังกล่องรับข้อมูลของ nxnative",
        "Update prewarm list":"อัปเดตรายการเตรียม Shader",
        "Download the latest community prewarm list from GitHub.":"ดาวน์โหลดรายการเตรียม Shader ล่าสุดจากชุมชนผ่าน GitHub",
        "Downloaded list active (":"เปิดใช้รายการที่ดาวน์โหลดแล้ว (",
        " pipelines).":" ไปป์ไลน์)",
        "Downloaded prewarm list active.":"เปิดใช้รายการเตรียม Shader ที่ดาวน์โหลดแล้ว",
        "Checking GitHub…":"กำลังตรวจสอบ GitHub…",
        "Already up to date.":"เป็นรายการเวอร์ชันล่าสุดอยู่แล้ว",
        "No online prewarm list for this game yet.":"ยังไม่มีรายการเตรียม Shader ออนไลน์สำหรับเกมนี้",
        "Prewarm list location is unavailable.":"ไม่พบตำแหน่งรายการเตรียม Shader",
        "Downloaded file is not a valid prewarm list.":"ไฟล์ที่ดาวน์โหลดไม่ใช่รายการเตรียม Shader ที่ถูกต้อง",
        "Unexpected server response.":"ได้รับการตอบกลับจากเซิร์ฟเวอร์ในรูปแบบที่ไม่คาดหมาย",
        "Show this window at launch":"แสดงหน้าต่างนี้เมื่อเปิดแอป",
        "Render scale":"สเกลการเรนเดอร์","Rumble cutoff":"เกณฑ์เริ่มแรงสั่น",
        "Frame-rate counter":"ตัวแสดงอัตราเฟรม","Picture shape":"สัดส่วนภาพ",
        "Encode thread":"เธรดเข้ารหัส","Hold frames when late":"คงเฟรมเมื่อเรนเดอร์ไม่ทัน",
        "The system asks once for Bluetooth access.":"ระบบจะขออนุญาตใช้ Bluetooth หนึ่งครั้ง",
        "Finds other players on the same Wi-Fi. For Ethernet, enter peer addresses. The system asks for local network access when this is turned on. If a player does not appear, add their address.":"ค้นหาผู้เล่นอื่นใน Wi-Fi เดียวกัน หากใช้ Ethernet ให้กรอกที่อยู่ของผู้เล่น ระบบจะขออนุญาตเข้าถึงเครือข่ายภายในเมื่อเปิดใช้งาน หากไม่พบผู้เล่น ให้เพิ่มที่อยู่ด้วยตนเอง",
    ];
    let exact4: [String: String] = [
        "Which save do you want to play?":"ต้องการใช้ข้อมูลบันทึกชุดใด",
        "No cloud save found":"ไม่พบข้อมูลบันทึกบน iCloud",
        "The cloud save didn't come":"ไม่ได้รับข้อมูลบันทึกจาก iCloud",
        "This iPhone synced a save here before, but iCloud shows none now: not listed yet (often after choosing the folder again), or removed. Sending replaces any save iCloud has not shown yet.":"iPhone เครื่องนี้เคยซิงค์ข้อมูลบันทึกไว้ แต่ขณะนี้ iCloud ไม่พบข้อมูลดังกล่าว อาจยังไม่แสดงรายการหรือถูกลบแล้ว การส่งข้อมูลจะเขียนทับข้อมูลที่ iCloud ยังไม่แสดง",
        "iCloud didn't deliver this game's save in 60 seconds. If you play this iPhone's save now, it is not sent to iCloud until it has been compared with the cloud's at a later start.":"iCloud ไม่ได้ส่งข้อมูลบันทึกของเกมนี้ภายใน 60 วินาที หากเลือกเล่นด้วยข้อมูลใน iPhone ตอนนี้ ระบบจะยังไม่ส่งข้อมูลขึ้น iCloud จนกว่าจะเปรียบเทียบกับข้อมูลบนคลาวด์เมื่อเปิดเกมครั้งถัดไป",
        "Both this iPhone's save and the one in iCloud changed since they were last the same. The newer one is not always the one with more progress: a new game saved a minute later is newer. The one you don't pick is kept in the save's backups folder.":"ข้อมูลบันทึกใน iPhone และ iCloud ต่างมีการเปลี่ยนแปลงนับจากครั้งล่าสุดที่ตรงกัน ข้อมูลที่ใหม่กว่าไม่ได้หมายความว่ามีความคืบหน้ามากกว่าเสมอไป ข้อมูลชุดที่ไม่ได้เลือกจะถูกเก็บไว้ในโฟลเดอร์สำรอง",
    ];
    if let translated = exact0[value] { return translated }
    if let translated = exact1[value] { return translated }
    if let translated = exact2[value] { return translated }
    if let translated = exact3[value] { return translated }
    if let translated = exact4[value] { return translated }
    if let translated = exact5[value] { return translated }
    if value.hasPrefix("Downloaded list active ("), value.hasSuffix(" pipelines).") {
        let count = String(value.dropFirst("Downloaded list active (".count).dropLast(" pipelines).".count))
        return "เปิดใช้รายการที่ดาวน์โหลดแล้ว (" + count + " ไปป์ไลน์)"
    }
    if value.hasPrefix("Updated ("), value.hasSuffix(" pipelines). New pipelines prepare on next launch.") {
        let count = String(value.dropFirst("Updated (".count).dropLast(" pipelines). New pipelines prepare on next launch.".count))
        return "อัปเดตแล้ว (" + count + " ไปป์ไลน์) ไปป์ไลน์ใหม่จะเริ่มเตรียมเมื่อเปิดเกมครั้งถัดไป"
    }
    if value.hasPrefix("Already up to date ("), value.hasSuffix(" pipelines).") {
        let count = String(value.dropFirst("Already up to date (".count).dropLast(" pipelines).".count))
        return "เป็นรายการเวอร์ชันล่าสุดอยู่แล้ว (" + count + " ไปป์ไลน์)"
    }
    if value.hasPrefix("Server returned HTTP ") {
        return "เซิร์ฟเวอร์ตอบกลับ HTTP " + String(value.dropFirst("Server returned HTTP ".count))
    }
    if value.hasPrefix("Could not save prewarm list: ") {
        return "บันทึกรายการเตรียม Shader ไม่สำเร็จ: " + String(value.dropFirst("Could not save prewarm list: ".count))
    }
    if value.hasPrefix("Update failed: ") {
        return "อัปเดตไม่สำเร็จ: " + String(value.dropFirst("Update failed: ".count))
    }
    if value.hasPrefix("This iPhone's: ") {
        return "ข้อมูลบันทึกใน iPhone: " + String(value.dropFirst("This iPhone's: ".count))
    }
    if value.hasPrefix("The "), let marker = value.range(of: "'s in iCloud: ") {
        let device = String(value[value.index(value.startIndex, offsetBy: 4)..<marker.lowerBound])
        let detail = String(value[marker.upperBound...])
        let thaiDevice = device == "iPhone" ? "iPhone" : (device == "iPad" ? "iPad" : (device == "Mac" ? "Mac" : device))
        return "ข้อมูลบันทึกใน iCloud จาก " + thaiDevice + ": " + detail
    }
    if value.hasPrefix("Send This iPhone's Save") { return "ส่งข้อมูลบันทึกจาก iPhone เครื่องนี้" }
    if value.hasPrefix("Version ") { return "เวอร์ชัน " + String(value.dropFirst("Version ".count)) }
    return value
}


extension LauncherModel {
    func binding(_ s: Setting) -> Binding<String> { Binding(get: { self.values[s.env] ?? s.def }, set: { self.values[s.env] = $0 }) }
}

struct SettingRow: View {
    let s: Setting
    @ObservedObject var m: LauncherModel

    private var locked: Bool { m.fixed.contains(s.env) }
    private var note: String {
        guard locked else { return s.note }
        return (s.note.isEmpty ? "" : s.note + " · ") + (m.fromLaunch.contains(s.env) ? "Set at launch" : "Set by an env file")
    }

    private var settingLabel: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(dmThai(s.label))
            if !note.isEmpty { Text(dmThai(note)).font(.footnote).foregroundStyle(.secondary) }
        }
    }

    var body: some View {
        Group {
            switch s.kind {
            case "choice":
                Picker(selection: m.binding(s)) {
                    ForEach(offeredOptions(s, current: m.values[s.env]), id: \.[0]) { Text(dmThai($0[1])).tag($0[0]) }
                } label: {
                    settingLabel
                }
                .pickerStyle(.menu)
            case "range":
                switch m.rangeDisplay(s) {
                case .slider(let value, let bounds, let step, let label):
                    VStack(alignment: .leading, spacing: 8) {
                        HStack {
                            settingLabel
                            Spacer()
                            Text(label).monospacedDigit().foregroundStyle(.secondary)
                        }
                        Slider(value: Binding(get: { s.validRangeValue(m.values[s.env] ?? s.def) ?? value },
                                              set: { m.values[s.env] = String(format: "%.2f", $0) }),
                               in: bounds, step: step)
                            .accessibilityLabel(dmThai(s.label))
                            .accessibilityValue(label)
                    }
                case .raw(let text):
                    HStack {
                        settingLabel
                        Spacer()
                        Text(text).monospacedDigit().foregroundStyle(.secondary)
                    }
                }
            default:
                Toggle(isOn: Binding(get: { (m.values[s.env] ?? s.def) == s.onValue }, set: { m.values[s.env] = $0 ? s.onValue : s.offValue })) {
                    settingLabel
                }
            }
        }
        .disabled(locked)
    }
}

@_silgen_name("dm_lan_discovery_start")
private func dm_lan_discovery_start()
@_silgen_name("dm_lan_request_access")
private func dm_lan_request_access()
@_silgen_name("dm_lan_discovery_stop")
private func dm_lan_discovery_stop()
@_silgen_name("dm_lan_apply_saved_peers")
private func dm_lan_apply_saved_peers()

// LAN play is off until DM_NETWORK=lan. Turning it on starts discovery, which is what asks for local network access.
// The system alert can reject that first attempt. Discovery keeps waiting, and the player's choice stays lan.
enum LanPlay {
    /// Saved peers, then discovery. The Mac launcher only asks for permission. The game process is the one that advertises, so the two do not look like two consoles.
    static func enable() {
        dm_lan_apply_saved_peers()
        #if os(macOS)
        dm_lan_request_access()
        #else
        dm_lan_discovery_start()
        #endif
    }


    static func follow(_ model: LauncherModel) {
        let on = model.values["DM_NETWORK"] == "lan"
        if on {
            if !model.fixed.contains("DM_NETWORK") { setenv("DM_NETWORK", "lan", 1) }
            enable()
        } else {
            if !model.fixed.contains("DM_NETWORK") { setenv("DM_NETWORK", "off", 1) }
            dm_lan_discovery_stop()
        }
    }


    /// Play does not wait on the system prompt. The player's choice stays lan while access is still unavailable.
    static func finish() {
        guard let v = getenv("DM_NETWORK"), String(cString: v) == "lan" else { return }
        enable()
    }
}

struct LanPeersField: View {
    @ObservedObject var m: LauncherModel
    @AppStorage("launcher.DM_LAN_PEERS") private var saved = ""
    @State private var text = ""

    private var locked: Bool { m.fixed.contains("DM_LAN_PEERS") }

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(dmThai("Players on this network"))
            Text("เพิ่มที่อยู่ของผู้เล่นคนอื่นโดยคั่นด้วยจุลภาค เมื่อระบบไม่พบโดยอัตโนมัติ ทุกเครื่องต้องใช้ Wi-Fi หรือ Ethernet เครือข่ายเดียวกัน")
                .font(.footnote).foregroundStyle(.secondary)
            TextField("192.168.0.101, 192.168.0.102", text: $text)
                .disabled(locked)
                .onChange(of: text) { _, new in
                    guard !locked else { return }   // a launch override or an env file stays
                    if !m.ignoreSaved { saved = new }   // DM_SAVED_CHOICES=0 applies to this launch and leaves the stored choice
                    if new.isEmpty { unsetenv("DM_LAN_PEERS") } else { setenv("DM_LAN_PEERS", new, 1) }
                    dm_lan_apply_saved_peers()
                }
        }
        .onAppear {
            if locked, let v = getenv("DM_LAN_PEERS") { text = String(cString: v) }
            else if m.ignoreSaved { if let v = getenv("DM_LAN_PEERS") { text = String(cString: v) } }
            else { text = saved }
        }
    }
}
