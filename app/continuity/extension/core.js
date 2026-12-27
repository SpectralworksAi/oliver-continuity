// Oliver Continuity core — pure functions, shared by panel and tests.
(function (root) {
  "use strict";
  function hash(str) { // FNV-1a 32-bit, hex. Read-back equality check.
    let h = 0x811c9dc5;
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 0x01000193) >>> 0; }
    return ("0000000" + h.toString(16)).slice(-8) + ":" + str.length;
  }
  function verifyReadBack(written, readBack) {
    return typeof readBack === "string" && hash(written) === hash(readBack) && written === readBack;
  }
  function percent(done, total) { return total > 0 ? Math.floor((done / total) * 100) : 0; }
  function dedupeQueue(items) {
    const seen = new Set(), out = [];
    for (const it of items || []) {
      if (!it || !it.url) continue;
      const key = it.url.split("#")[0];
      if (seen.has(key)) continue;
      seen.add(key); out.push({ url: key, title: (it.title || "").trim() || "Untitled thread" });
    }
    return out;
  }
  // Patterns: human words only. Caller passes human turn texts; never AI text.
  function patternsFromHuman(humanTexts) {
    const texts = (humanTexts || []).filter(t => typeof t === "string" && t.trim());
    const words = texts.join(" ").split(/\s+/).filter(Boolean);
    const short = texts.filter(t => t.trim().split(/\s+/).length <= 5).length;
    const questions = texts.filter(t => t.includes("?")).length;
    const cyr = (texts.join(" ").match(/[а-яё]/gi) || []).length;
    const lat = (texts.join(" ").match(/[a-z]/gi) || []).length;
    return {
      human_turns: texts.length, human_words: words.length,
      short_directives: short, questions: questions,
      language_mix: cyr > 20 && lat > 20 ? "mixed RU/EN" : cyr > lat ? "mostly Russian" : "mostly English",
      median_words: texts.length ? texts.map(t => t.trim().split(/\s+/).length).sort((a, b) => a - b)[Math.floor(texts.length / 2)] : 0
    };
  }
  function contextFrom(title, fullText) {
    const lines = (fullText || "").split("\n").map(s => s.trim()).filter(Boolean);
    const decisions = lines.filter(l => /\b(decided|decision|locked|never|always|must|rule|approved|reject)\b/i.test(l)).slice(0, 12);
    return { title: title || "", opening: lines.slice(0, 3), closing: lines.slice(-3), decision_lines: decisions };
  }
  function isBlocked(fullText, url, title) {
    const text = (fullText || "").trim();
    if (/login|sign in to continue|verify you are human/i.test(text.slice(0, 2000)) && text.length < 3000)
      return "BLOCKED, not saved: sign-in or check wall, thread text not visible.";
    const words = text.split(/\s+/).filter(Boolean).length;
    if (!text || words < 20)
      return "BLOCKED, not saved: under 20 readable words (" + words + "), thread did not really open.";
    if (title && text.replace(/\s+/g, " ").toLowerCase() === String(title).trim().toLowerCase())
      return "BLOCKED, not saved: title only, no thread body read.";
    return null;
  }
  // Merge scroll snapshots without duplicating the whole thread per
  // step: each line kept at most as many times as it appeared in any
  // single snapshot, first-appearance order kept.
  function mergeSnapshots(snaps) {
    const maxCount = new Map(), order = [], inOrder = new Set();
    for (const snap of snaps || []) {
      const counts = new Map();
      for (const line of String(snap || "").split("\n")) {
        const key = line.trim(); if (!key) continue;
        counts.set(key, (counts.get(key) || 0) + 1);
        if (!inOrder.has(key)) { inOrder.add(key); order.push(key); }
      }
      for (const [key, n] of counts) maxCount.set(key, Math.max(maxCount.get(key) || 0, n));
    }
    const out = [];
    for (const key of order) for (let i = 0; i < (maxCount.get(key) || 1); i++) out.push(key);
    return out.join("\n");
  }
  const MAX_NAV_ATTEMPTS = 2, MAX_SAVE_ATTEMPTS = 3;
  function attemptExceeded(attempts, url, max) {
    return ((attempts || {})[url] || 0) >= max;
  }
  function recordName(index, title) {
    const clean = (title || "thread").replace(/[\\/:*?"<>|]/g, " ").trim().slice(0, 80);
    return "★ " + String(index + 1).padStart(4, "0") + " " + clean;
  }

  // --- v1.0.19 auto-continue: batch after batch until no new names. ---
  const BATCH_SIZE = 27;      // one volume per batch, file size bounded
  const MAX_EMPTY = 6;        // sidebar-at-bottom attempts with no new names before Walk done

  // Harvest fresh (never-seen) items from a sidebar listing.
  // seenUrls is the checkpoint: every url ever queued, across batches and
  // across walks. A url in seenUrls is never queued or captured again.
  function harvest(seenUrls, items, limit) {
    const seen = new Set(seenUrls || []);
    const fresh = [];
    for (const it of dedupeQueue(items)) {
      if (fresh.length >= (limit || BATCH_SIZE)) break;
      if (seen.has(it.url)) continue;
      seen.add(it.url); fresh.push(it);
    }
    return { fresh, seenUrls: [...seen] };
  }
  // Discovery keeps going while the sidebar can still scroll further
  // (seen names scrolling past do not count as empty). It is exhausted
  // only after MAX_EMPTY attempts at the bottom with no new names.
  function discoveryExhausted(emptyAttempts) { return emptyAttempts >= MAX_EMPTY; }
  function batchFilename(batch) {
    return "Oliver-Continuity-walk-batch-" + String(batch).padStart(3, "0") + ".json";
  }
  function progressLine(state) {
    const found = (state.seenUrls || []).length;
    return "Batch " + Math.max(1, state.batch || 1)
      + " · captured " + (state.totalCaptured || 0)
      + " · found " + found + " so far"
      + " · " + percent(state.totalCaptured || 0, found) + "%";
  }
  // Migrate a v1.0.17/v1.0.18 state {queue,index,running,...} so the walk
  // continues from the next set instead of rescanning the first batch.
  function migrateState(old) {
    if (!old || !Array.isArray(old.queue)) return null;
    if (Array.isArray(old.seenUrls)) return old; // already v1.0.19 shape
    const queue = dedupeQueue(old.queue);
    const index = Math.min(old.index || 0, queue.length);
    return {
      running: !!old.running, paused: !!old.paused, stopped: !!old.stopped,
      batch: 1, queue, index,
      seenUrls: queue.map(q => q.url),
      totalCaptured: index, totalBlocked: 0, seq: queue.length,
      batchDownloaded: false, phase: "capture",
      homeUrl: old.homeUrl || null,
      opts: old.opts || { patterns: true, context: true, content: true },
      pion: old.pion || emptyPion()
    };
  }
  function freshState(opts, homeUrl) {
    return {
      running: true, paused: false, stopped: false,
      batch: 0, queue: [], index: 0, seenUrls: [],
      totalCaptured: 0, totalBlocked: 0, seq: 0,
      batchDownloaded: true, phase: "discover",
      homeUrl: homeUrl || null,
      opts: opts || { patterns: true, context: true, content: true },
      pion: emptyPion()
    };
  }
  // --- v1.0.23 audit each thread BEFORE capture, percent first. ---
  // Superprompt saved with every audit and in the PION, so a judge
  // AI can re-audit exactly the same way. The percent shown before
  // capture is a local heuristic audit, labelled as such, never a
  // fake judge score.
  const SUPERPROMPT_AUDIT = [
    "SUPERPROMPT — AUDIT THIS THREAD BEFORE CAPTURE.",
    "You are Oliver's auditor. Read the whole thread top to bottom.",
    "Give one percent, 0-100: usefulness for One Brain / Oliver",
    "compared with the baseline of all other threads. Percent first,",
    "no number before it. Then: patterns (how the user likes things",
    "done, not what he said), context (meaning, decisions and",
    "reason — reason, not why), content value (exact words worth",
    "keeping), corrections he made, open loops still unfinished.",
    "FOUND / CLAIMED / MISSING / UNKNOWN stay separate. Unknown",
    "stays unknown. Never invent a score reason you did not read.",
    "End with a PION carry-next block: everything the next thread",
    "or next AI needs so nothing is lost, accumulated with every",
    "thread before it. Final PION holds all context together."
  ].join("\n");
  const AUDIT_KEYWORDS = ["one brain","oliver","ö-kernel","o-kernel","chimera",
    "pion","serendipity","engine","continuity","patterns","context","training",
    "pairs","threadwalker","öso","oso","trinity","spion","condenser","capture",
    "walk","consent","decision","locked","rule","never","always"];
  function auditThread(title, fullText, humanTexts) {
    const text = fullText || "";
    const low = (" " + (title || "") + " " + text + " ").toLowerCase();
    const words = text.split(/\s+/).filter(Boolean).length;
    const hits = AUDIT_KEYWORDS.filter(k => low.includes(k));
    const lines = text.split("\n").map(s => s.trim()).filter(Boolean);
    const decisions = lines.filter(l =>
      /\b(decided|decision|locked|approved|reject|never|always|must)\b/i.test(l)).length;
    const corrections = lines.filter(l =>
      /\b(no,|stop|wrong|fix|don't|do not|never again)\b/i.test(l)).length;
    const openLoops = lines.filter(l =>
      /\b(todo|next step|blocked|missing|unknown|not done|still need)\b/i.test(l)).length;
    const human = patternsFromHuman(humanTexts || []);
    let pct = 0;
    pct += Math.min(20, Math.floor(words / 250));          // substance
    pct += Math.min(35, hits.length * 4);                  // One Brain fit
    pct += Math.min(20, decisions * 2);                    // decisions/reason
    pct += Math.min(10, corrections);                      // corrections teach
    pct += Math.min(15, human.human_turns * 2);            // his own words
    if (words < 40) pct = Math.min(pct, 5);
    pct = Math.max(0, Math.min(100, pct));
    return { percent: pct, words, keyword_hits: hits,
      decision_lines: decisions, correction_lines: corrections,
      open_loop_lines: openLoops, human_turns: human.human_turns,
      method: "local heuristic audit before capture; superprompt saved for judge re-audit; not a judge score",
      superprompt: SUPERPROMPT_AUDIT };
  }
  function auditedName(pct, title) {
    const clean = (title || "thread").replace(/[\\/:*?"<>|]/g, " ").trim().slice(0, 80);
    return String(Math.max(0, Math.min(100, pct | 0))) + "% " + clean;
  }
  // --- PION accumulate thread to thread, final holds all context. ---
  function emptyPion() {
    return { pion: "Oliver Continuity PION", version: "1.0.23",
      started_at: new Date().toISOString(), threads: [], context: [],
      patterns: [], open_loops: [], total_words: 0 };
  }
  function pionAdd(pion, record) {
    const p = pion && Array.isArray(pion.threads) ? pion : emptyPion();
    const audit = record.audit || {};
    if (!p.threads.some(t => t.url === record.url)) {
      p.threads.push({ name: record.name, title: record.title, url: record.url,
        percent: audit.percent != null ? audit.percent : null,
        words: record.words || 0, batch: record.batch || 1 });
      p.total_words += record.words || 0;
    }
    const ctx = record.context || {};
    for (const line of (ctx.decision_lines || [])) {
      const entry = "[" + (record.title || "thread") + "] " + line;
      if (!p.context.includes(entry) && p.context.length < 2000) p.context.push(entry);
    }
    if (record.patterns) {
      const entry = "[" + (record.title || "thread") + "] human turns "
        + record.patterns.human_turns + ", words " + record.patterns.human_words
        + ", short directives " + record.patterns.short_directives
        + ", questions " + record.patterns.questions
        + ", " + record.patterns.language_mix;
      if (!p.patterns.includes(entry) && p.patterns.length < 500) p.patterns.push(entry);
    }
    for (const line of (ctx.decision_lines || [])) {
      if (/\b(blocked|missing|unknown|not done|still need|next)\b/i.test(line)) {
        const entry = "[" + (record.title || "thread") + "] " + line;
        if (!p.open_loops.includes(entry) && p.open_loops.length < 500) p.open_loops.push(entry);
      }
    }
    return p;
  }
  function pionMarkdown(pion, final) {
    const p = pion && Array.isArray(pion.threads) ? pion : emptyPion();
    const pcts = p.threads.map(t => t.percent).filter(x => x != null);
    const avg = pcts.length ? Math.round(pcts.reduce((a, b) => a + b, 0) / pcts.length) : 0;
    const out = ["# PION — " + (final ? "FINAL, all context accumulated" : "carry to next"),
      "", SUPERPROMPT_AUDIT, "",
      "Threads accumulated: " + p.threads.length + " · total words " + p.total_words
        + " · average audit percent " + avg + "%",
      "Audit percent is a local heuristic before capture, superprompt above is for judge re-audit.",
      "", "## Threads, percent first", ""];
    for (const t of p.threads.slice().sort((a, b) => (b.percent || 0) - (a.percent || 0)))
      out.push("- " + (t.percent == null ? "?%" : t.percent + "%") + " " + t.title
        + " (" + t.words + " words, batch " + t.batch + ") " + t.url);
    out.push("", "## Context accumulated — meaning, decisions and reason", "");
    out.push(...(p.context.length ? p.context.map(x => "- " + x) : ["- none yet"]));
    out.push("", "## Patterns accumulated — how he likes things done", "");
    out.push(...(p.patterns.length ? p.patterns.map(x => "- " + x) : ["- none yet"]));
    out.push("", "## Open loops carried next", "");
    out.push(...(p.open_loops.length ? p.open_loops.map(x => "- " + x) : ["- none recorded"]));
    out.push("", "## Carry next",
      "Load this PION first in the next thread or next AI. Continue from the open loops.",
      "Do not recapture threads listed above. Proposals are not commits; the user is final authority.", "");
    return out.join("\n");
  }
  function pionFilename(batch, final) {
    return final ? "Oliver-PION-FINAL-all-context.md"
      : "Oliver-PION-carry-next-batch-" + String(batch || 1).padStart(3, "0") + ".md";
  }
  // Master PION workaround: ONE master file, same name every time,
  // overwritten in place. No pile of batch fragments to merge by
  // hand, no data-URL size dead-end: master is stored verified in
  // browser storage first, download is only a copy of it.
  const PION_MASTER_FILENAME = "Oliver-PION-MASTER.md";
  function pionMasterMarkdown(pion) {
    return pionMarkdown(pion, false).replace(
      "# PION — carry to next",
      "# PION MASTER — one file, accumulated thread to thread, all context so far");
  }

  const api = { hash, verifyReadBack, percent, dedupeQueue, patternsFromHuman, contextFrom,
    isBlocked, recordName, harvest, discoveryExhausted, batchFilename, progressLine,
    migrateState, freshState, auditThread, auditedName, emptyPion, pionAdd,
    pionMarkdown, pionFilename, pionMasterMarkdown, PION_MASTER_FILENAME, SUPERPROMPT_AUDIT, BATCH_SIZE, MAX_EMPTY, mergeSnapshots, attemptExceeded, MAX_NAV_ATTEMPTS, MAX_SAVE_ATTEMPTS, VERSION: "1.0.23" };
  root.OC_CORE = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof self !== "undefined" ? self : globalThis);
