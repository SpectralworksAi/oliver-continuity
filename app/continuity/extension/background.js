// Background: the save that can never dead-end.
// Primary save = chrome.storage.local with read-back hash verify.
// Helper on 127.0.0.1:8796 is an optional mirror, never a gate.
// Download fallback exports everything saved, any time.
// v1.0.23: audit before capture, PION accumulate + final download.
importScripts("core.js");
const C = self.OC_CORE;
const HELPER = "http://127.0.0.1:8796";

async function storageSave(key, value) {
  const text = JSON.stringify(value);
  await chrome.storage.local.set({ [key]: text });
  const got = await chrome.storage.local.get(key);
  if (!C.verifyReadBack(text, got[key])) throw new Error("browser storage read-back mismatch for " + key);
  return { ok: true, hash: C.hash(text), bytes: text.length };
}
async function helperProbe() {
  try {
    const ctl = new AbortController(); const t = setTimeout(() => ctl.abort(), 1200);
    const r = await fetch(HELPER + "/health", { signal: ctl.signal }); clearTimeout(t);
    if (!r.ok) return { connected: false };
    const j = await r.json().catch(() => ({}));
    return { connected: true, version: j.version || "unknown" };
  } catch (e) { return { connected: false }; }
}
async function helperMirror(key, value) {
  try {
    const r = await fetch(HELPER + "/save", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ key, value }) });
    const j = await r.json().catch(() => ({}));
    return !!(r.ok && j.ok && j.hash === C.hash(JSON.stringify(value)));
  } catch (e) { return false; }
}
async function allRecords() {
  const all = await chrome.storage.local.get(null);
  return Object.keys(all).filter(k => k.startsWith("oc:record:")).sort()
    .map(k => JSON.parse(all[k]));
}
async function downloadPayload(payload, filename) {
  const url = "data:application/json;charset=utf-8," + encodeURIComponent(payload);
  return chrome.downloads.download({ url, filename, saveAs: false });
}
chrome.runtime.onMessage.addListener((msg, sender, reply) => {
  (async () => {
    try {
      if (msg.type === "oc-save-test") {
        const probe = { probe: "oliver-continuity", at: Date.now(), nonce: Math.random().toString(36).slice(2) };
        const r = await storageSave("oc:save-test", probe);
        const h = await helperProbe();
        reply({ ok: true, save: "browser", hash: r.hash, helper: h });
      } else if (msg.type === "oc-save-record") {
        const r = await storageSave("oc:record:" + msg.key, msg.record);
        const idx = (await chrome.storage.local.get("oc:index"))["oc:index"];
        const list = idx ? JSON.parse(idx) : [];
        if (!list.includes(msg.key)) list.push(msg.key);
        await storageSave("oc:index", list);
        const mirrored = await helperMirror(msg.key, msg.record);
        reply({ ok: true, hash: r.hash, bytes: r.bytes, mirrored });
      } else if (msg.type === "oc-helper") {
        reply({ ok: true, helper: await helperProbe() });
      } else if (msg.type === "oc-state") {
        if (msg.set) await storageSave("oc:state", msg.set);
        const got = (await chrome.storage.local.get("oc:state"))["oc:state"];
        reply({ ok: true, state: got ? JSON.parse(got) : null });
      } else if (msg.type === "oc-download") {
        const records = await allRecords();
        const payload = JSON.stringify({ oliver_continuity: C.VERSION, exported_at: new Date().toISOString(),
          count: records.length, records }, null, 2);
        const id = await downloadPayload(payload, "Oliver-Continuity-walk.json");
        reply({ ok: true, downloadId: id, count: records.length, hash: C.hash(payload) });
      } else if (msg.type === "oc-download-batch") {
        // One bounded volume per batch. Records saved before v1.0.19
        // carry no batch field; they are batch 1.
        const batch = msg.batch || 1;
        const records = (await allRecords()).filter(r => (r.batch || 1) === batch);
        if (!records.length) { reply({ ok: true, count: 0, filename: C.batchFilename(batch) }); return; }
        const payload = JSON.stringify({ oliver_continuity: C.VERSION, exported_at: new Date().toISOString(),
          batch, count: records.length, records }, null, 2);
        const id = await downloadPayload(payload, C.batchFilename(batch));
        reply({ ok: true, downloadId: id, count: records.length,
          filename: C.batchFilename(batch), hash: C.hash(payload) });
      } else if (msg.type === "oc-save-pion") {
        const r = await storageSave("oc:pion", msg.pion);
        reply({ ok: true, hash: r.hash, threads: (msg.pion.threads || []).length });
      } else if (msg.type === "oc-download-pion-master") {
        // Master workaround: store verified first, then download the
        // SAME filename with overwrite, so one master file grows.
        await storageSave("oc:pion-master", msg.pion);
        await storageSave("oc:pion", msg.pion);
        const md = C.pionMasterMarkdown(msg.pion);
        const url = "data:text/markdown;charset=utf-8," + encodeURIComponent(md);
        const id = await chrome.downloads.download({ url,
          filename: C.PION_MASTER_FILENAME, saveAs: false,
          conflictAction: "overwrite" });
        reply({ ok: true, downloadId: id, filename: C.PION_MASTER_FILENAME,
          hash: C.hash(md), threads: ((msg.pion || {}).threads || []).length });
      } else if (msg.type === "oc-download-pion") {
        const md = C.pionMarkdown(msg.pion, !!msg.final);
        const filename = C.pionFilename(msg.batch, !!msg.final);
        const url = "data:text/markdown;charset=utf-8," + encodeURIComponent(md);
        const id = await chrome.downloads.download({ url, filename, saveAs: false });
        await storageSave("oc:pion", msg.pion);
        reply({ ok: true, downloadId: id, filename, hash: C.hash(md),
          threads: ((msg.pion || {}).threads || []).length });
      } else if (msg.type === "oc-doc-kinds" || msg.type === "oc-doc") {
        const all = await chrome.storage.local.get(null);
        const records = await allRecords();
        const kinds = ["patterns", "context", "content"]
          .filter(k => records.some(r => r[k] && (Array.isArray(r[k]) ? r[k].length : String(r[k]).length)));
        if (msg.type === "oc-doc-kinds") { reply({ ok: true, kinds }); return; }
        const kind = msg.kind;
        if (!kinds.includes(kind)) { reply({ ok: false, error: "no verified " + kind + " saved yet" }); return; }
        const st = all["oc:state"] ? JSON.parse(all["oc:state"]) : null;
        const partial = !!(st && (st.running || (st.queue && st.index < st.queue.length)));
        const parts = ["Oliver Continuity — " + kind + " document",
          (partial ? "PARTIAL — walk still running, batch " + (st.batch || 1)
                     + ", " + (st.totalCaptured || records.length) + " threads captured so far"
                   : records.length + " threads saved and read back verified"), ""];
        for (const r of records) {
          if (!r[kind]) continue;
          parts.push("## " + r.name + " (" + r.words + " words)", "",
            Array.isArray(r[kind]) ? r[kind].join("\n") : String(r[kind]), "");
        }
        reply({ ok: true, text: parts.join("\n"), count: records.length, partial });
      } else reply({ ok: false, error: "unknown message" });
    } catch (e) { reply({ ok: false, error: String(e && e.message || e) }); }
  })();
  return true;
});
