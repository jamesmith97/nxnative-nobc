// Thai-first display strings for the iOS launcher and in-game menu.
// Values and environment keys remain unchanged; this only translates presentation text.
import Foundation

func dmThai(_ value: String) -> String {
    let exact: [String: String] = [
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
        "Play Without It":"เล่นโดยไม่ใช้ข้อมูลนี้","Play Without Sending":"เล่นโดยไม่ส่งข้อมูล",
        "Play This iPhone's Save":"ใช้ข้อมูลบันทึกใน iPhone เครื่องนี้","Game files":"ไฟล์เกม",
        "Choose a user":"เลือกผู้เล่น","Choose who will play. Each user keeps separate progress.":"เลือกผู้เล่น แต่ละคนจะมีข้อมูลความคืบหน้าแยกกัน",
        "Add user":"เพิ่มผู้เล่น","Skip":"ข้าม","Save failed":"บันทึกไม่สำเร็จ"
    ]
    if let translated = exact[value] { return translated }
    if value.hasPrefix("Version ") { return "เวอร์ชัน " + value.dropFirst("Version ".count) }
    return value
}
