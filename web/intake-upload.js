/* Private single-user browser uploader. The bearer token is entered by the user,
 * held only in this page's memory, and never persisted or embedded in source. */
(() => {
  const endpoint = document.querySelector("#intake-endpoint");
  const token = document.querySelector("#intake-token");
  const uploadButton = document.querySelector("#upload-packages");
  const status = document.querySelector("#upload-status");
  const progress = document.querySelector("#upload-progress");
  const progressText = document.querySelector("#upload-progress-text");
  if (!endpoint || !token || !uploadButton || !status || !progress || !progressText) return;

  const roles = ["base", "update", "dlc"];
  const selected = window.nxnativeSelectedFiles;
  const labels = {base: "Base", update: "Update", dlc: "DLC"};
  const supported = /\.(nsp|xci|nsz|xcz)$/i;
  const fmt = n => n < 1024 ** 3 ? (n / 1024 ** 2).toFixed(1) + " MB" : (n / 1024 ** 3).toFixed(2) + " GB";
  const setStatus = message => { status.textContent = message; };
  const setProgress = (done, total) => {
    const pct = total ? Math.floor(done / total * 100) : 0;
    progress.value = pct;
    progressText.textContent = pct + "% · " + fmt(done) + " / " + fmt(total);
  };
  const authHeaders = () => ({Authorization: "Bearer " + token.value.trim()});
  const apiUrl = path => endpoint.value.trim().replace(/\/+$/, "") + path;

  uploadButton.addEventListener("click", async () => {
    if (uploadButton.disabled) return;
    const base = selected.base || [];
    const files = roles.flatMap(role => (selected[role] || []).map(file => ({role, file})));
    if (base.length !== 1 || !files.length) {
      setStatus("ต้องเลือก Base 1 ไฟล์ก่อน");
      return;
    }
    let origin;
    try {
      origin = new URL(endpoint.value.trim());
      if (origin.protocol !== "https:" && origin.hostname !== "localhost" && origin.hostname !== "127.0.0.1") {
        throw new Error("HTTPS is required");
      }
      if (!token.value.trim()) throw new Error("กรุณาใส่ Upload Token");
    } catch (error) {
      setStatus("ตรวจสอบ HTTPS URL และ Upload Token: " + error.message);
      return;
    }
    for (const item of files) {
      if (!supported.test(item.file.name) || item.file.size <= 0) {
        setStatus("ไฟล์ไม่รองรับหรือมีขนาดเป็นศูนย์: " + item.file.name);
        return;
      }
    }
    const total = files.reduce((sum, item) => sum + item.file.size, 0);
    uploadButton.disabled = true;
    progress.value = 0;
    setProgress(0, total);
    try {
      const manifest = {
        schema: 2,
        created_at: new Date().toISOString(),
        files: files.map(({role, file}) => ({
          role, name: file.name, size_bytes: file.size, sha256: null,
          hash_status: "pending_server_verification"
        }))
      };
      setStatus("กำลังสร้าง Upload Session…");
      const createResponse = await fetch(apiUrl("/v1/uploads"), {
        method: "POST",
        headers: {...authHeaders(), "Content-Type": "application/json"},
        body: JSON.stringify(manifest)
      });
      if (!createResponse.ok) throw new Error("สร้าง session ไม่สำเร็จ (HTTP " + createResponse.status + ")");
      const session = await createResponse.json();
      if (!session.upload_id || !Number.isInteger(session.chunk_bytes) || session.chunk_bytes < 1) {
        throw new Error("เซิร์ฟเวอร์ตอบข้อมูล session ไม่ถูกต้อง");
      }
      let completed = 0;
      for (let index = 0; index < files.length; index++) {
        const file = files[index].file;
        let offset = 0;
        setStatus("กำลังอัปโหลด " + labels[files[index].role] + ": " + file.name);
        while (offset < file.size) {
          const endExclusive = Math.min(offset + session.chunk_bytes, file.size);
          const body = file.slice(offset, endExclusive);
          const response = await fetch(apiUrl("/v1/uploads/" + session.upload_id + "/files/" + index), {
            method: "PUT",
            headers: {
              ...authHeaders(),
              "Content-Type": "application/octet-stream",
              "Content-Range": "bytes " + offset + "-" + (endExclusive - 1) + "/" + file.size
            },
            body
          });
          if (!response.ok) {
            const detail = await response.json().catch(() => ({}));
            throw new Error("อัปโหลด " + file.name + " ไม่ผ่าน (HTTP " + response.status + "): " + (detail.detail || detail.error || "network error") + ". Session: " + session.upload_id);
          }
          const result = await response.json();
          if (result.received_bytes !== endExclusive) throw new Error("offset ที่เซิร์ฟเวอร์ยืนยันไม่ตรงกัน");
          offset = endExclusive;
          setProgress(completed + offset, total);
        }
        completed += file.size;
      }
      setStatus("กำลังตรวจ SHA-256 จากไฟล์จริงบนเซิร์ฟเวอร์…");
      const finalResponse = await fetch(apiUrl(session.finalize_url), {
        method: "POST", headers: authHeaders()
      });
      const finalResult = await finalResponse.json().catch(() => ({}));
      if (!finalResponse.ok || finalResult.status !== "integrity_verified") {
        throw new Error("ตรวจความถูกต้องไม่ผ่าน: " + (finalResult.detail || finalResult.error || "finalize failed"));
      }
      setProgress(total, total);
      setStatus("รับไฟล์และตรวจ SHA-256 ผ่านแล้ว · Session " + session.upload_id + " · ยังต้องตรวจ Title ID / เวอร์ชันก่อน Survey · ยังไม่มีการ Build IPA");
    } catch (error) {
      setStatus("หยุดการอัปโหลด: " + error.message);
    } finally {
      uploadButton.disabled = false;
    }
  });
})();
