// Oliver Continuity v1.0.23 panel + walk.
// Floating draggable compact horizontal panel. Position remembered.
// Save proven in browser storage first; helper optional mirror.
// Halo: yellow finding names, green content, purple context, gold patterns.
// v1.0.19: auto-continue. Batch after batch until no new thread names:
// capture batch, download that batch volume, scroll sidebar further,
// find next batch, capture, repeat. Checkpoint seenUrls means a thread
// is never captured twice and Resume never rescans from the top queue.
(function () {
  "use strict";
  if (window.__oc1021) return; window.__oc1021 = true;
  // Auto-open fix: remove any old-version panel/ring/halo left in
  // this tab, so the new panel is the one that shows.
  for (const id of ["oc-panel", "oc-ring", "oc-halo"])
    document.querySelectorAll("#" + id).forEach(el => el.remove());
  const C = window.OC_CORE;
  const send = (msg) => new Promise(res => {
    try { chrome.runtime.sendMessage(msg, r => res(r || { ok: false, error: "no reply" })); }
    catch (e) { res({ ok: false, error: String(e) }); }
  });
  const sleep = ms => new Promise(r => setTimeout(r, ms));

  const css = document.createElement("style");
  css.textContent = `
  #oc-panel{position:fixed;left:18px;bottom:18px;width:440px;max-width:94vw;z-index:2147483647;background:#eef4fb;color:#16324f;
   font:13px/1.35 system-ui,sans-serif;border-radius:14px;padding:8px 12px 10px;box-shadow:0 8px 32px rgba(0,0,0,.35)}
  #oc-head{display:flex;align-items:center;gap:8px;cursor:move;user-select:none;touch-action:none;padding:2px 0}
  #oc-head h1{font-size:15px;margin:0;font-weight:600;white-space:nowrap} #oc-head .v{font-size:11px;color:#5b7a99}
  #oc-pct{margin-left:auto;font-size:16px;color:#2b6cb0} #oc-x{border:0;background:none;font-size:16px;cursor:pointer;color:#16324f;padding:2px 4px}
  #oc-ring{position:fixed;left:18px;bottom:18px;z-index:2147483647;width:46px;height:46px;border-radius:50%;
   border:3px solid #e8c46a;background:#10233a;color:#e8c46a;font-size:20px;cursor:pointer;display:none}
  #oc-halo{position:fixed;inset:0;z-index:2147483646;pointer-events:none;border:4px solid transparent;border-radius:6px;
   box-shadow:inset 0 0 0 transparent;transition:border-color .25s,box-shadow .25s;display:none}
  .oc-rows{display:flex;flex-wrap:wrap;gap:4px 12px;margin:4px 0}
  .oc-row{display:inline-flex;align-items:center;gap:4px;cursor:pointer;white-space:nowrap;border-radius:8px;padding:2px 4px}
  .oc-row{background:#fff;border:1px solid #b9cadd}
  .oc-row input{width:18px;height:18px;margin:0;flex:none;opacity:1!important;
   visibility:visible!important;appearance:auto!important;-webkit-appearance:checkbox!important;
   accent-color:#16a34a;background:#fff!important;cursor:pointer;position:relative;z-index:2}
  .oc-tick{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;flex:none;
   border:2px solid #5b7a99;border-radius:4px;background:#fff;color:transparent;font-size:14px;line-height:1}
  .oc-tick.on{background:#16a34a;border-color:#16a34a;color:#fff}
  .oc-eye{border:0;background:none;cursor:pointer;font-size:14px;padding:0 1px;opacity:.3;filter:grayscale(1)}
  .oc-eye.open{opacity:1;filter:none}
  #oc-status{margin:4px 0;min-height:18px} #oc-progress{font-size:12px;color:#2b6cb0;min-height:16px}
  #oc-conn{font-size:11px;color:#5b7a99;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .oc-btns{display:flex;gap:6px;margin-top:6px}
  #oc-walk{flex:2;padding:8px;border:0;border-radius:20px;background:#2b5ea7;color:#fff;font-size:14px;cursor:pointer}
  #oc-walk:disabled{opacity:.45;cursor:default}
  .oc-btns button{flex:1;padding:7px 4px;border:1px solid #b9cadd;border-radius:18px;background:#fff;cursor:pointer;font-size:12px}
  .oc-btns #oc-walk{flex:2}`;
  document.documentElement.appendChild(css);

  const halo = document.createElement("div"); halo.id = "oc-halo";
  const ring = document.createElement("button"); ring.id = "oc-ring"; ring.textContent = "Ö";
  ring.title = "Oliver Continuity — open panel";
  const panel = document.createElement("div"); panel.id = "oc-panel";
  panel.innerHTML = `
    <div id="oc-head" title="Drag to move"><h1><span style="color:#c99612">Ö</span> Oliver Continuity</h1>
    <span class="v">v${C.VERSION}</span><span id="oc-pct">0%</span>
    <button id="oc-x" title="Close panel">✕</button></div>
    <div id="oc-conn">Helper: checking…</div>
    <div class="oc-rows">
    <label class="oc-row"><span class="oc-tick" id="tick-oc-all">✓</span><input type="checkbox" id="oc-all" checked> All</label>
    <label class="oc-row" id="oc-row-patterns" title="just your patterns — how you like things done"><span class="oc-tick" id="tick-oc-patterns">✓</span><input type="checkbox" id="oc-patterns" checked> patterns</label><button class="oc-eye" id="oc-eye-patterns" title="Patterns document — opens after first verified save">👁</button>
    <label class="oc-row" id="oc-row-context" title="context of every thread — long-term memory. Meaning, decisions and reason."><span class="oc-tick" id="tick-oc-context">✓</span><input type="checkbox" id="oc-context" checked> context</label><button class="oc-eye" id="oc-eye-context" title="Context document — opens after first verified save">👁</button>
    <label class="oc-row" id="oc-row-content" title="content of every thread — short-term memory. Exact words, full memory."><span class="oc-tick" id="tick-oc-content">✓</span><input type="checkbox" id="oc-content" checked> content</label><button class="oc-eye" id="oc-eye-content" title="Content document — opens after first verified save">👁</button>
    <label class="oc-row" title="Ticking this starts the walk. It continues batch after batch until no new threads. Oliver may rename threads percent-first."><span class="oc-tick" id="tick-oc-consent">✓</span><input type="checkbox" id="oc-consent"> I consent</label>
    </div>
    <div id="oc-progress"></div>
    <div id="oc-status">Checking that saving really works…</div>
    <div class="oc-btns"><button id="oc-walk" disabled>Walk your threads</button>
    <button id="oc-pause">Pause</button><button id="oc-stop">Stop</button>
    <button id="oc-dl" title="Download everything saved so far">Download</button></div>`;
  document.documentElement.append(halo, panel, ring);
  const $ = id => panel.querySelector("#" + id);
  let userClosedPanel = false;
  function showPanel() {  // auto-open: panel visible, ring hidden
    panel.style.display = "block"; ring.style.display = "none";
    if (!panel.isConnected) document.documentElement.append(halo, panel, ring);
  }
  function syncTicks() {  // tick marks always visible, host CSS or not
    for (const id of ["oc-all","oc-patterns","oc-context","oc-content","oc-consent"]) {
      const box = $(id), tick = $("tick-" + id);
      if (box && tick) tick.classList.toggle("on", !!box.checked);
    }
  }
  const status = t => { $("oc-status").textContent = t; };
  function showProgress(state) {
    if (!state) return;
    $("oc-progress").textContent = C.progressLine(state);
    $("oc-pct").textContent = C.percent(state.totalCaptured || 0, (state.seenUrls || []).length) + "%";
  }

  // Halo + checkbox colours: yellow names, green content, purple context, gold patterns.
  const PHASE = { names: "#eab308", content: "#16a34a", context: "#7c3aed", patterns: "#d4a017" };
  function setPhase(name) {
    for (const k of ["patterns", "context", "content"]) {
      const row = $("oc-row-" + k), box = $("oc-" + k);
      const on = name === k;
      row.style.background = on ? PHASE[k] + "33" : "";
      box.style.accentColor = on ? PHASE[k] : "";
      box.style.boxShadow = on ? "0 0 0 3px " + PHASE[k] : "";
    }
    if (!name) { halo.style.display = "none"; return; }
    halo.style.display = "block";
    halo.style.borderColor = PHASE[name];
    halo.style.boxShadow = "inset 0 0 24px " + PHASE[name] + "88";
  }

  // Drag by header; position remembered across tabs and reloads.
  function clampPos(left, top) {
    const w = panel.offsetWidth || 440, h = panel.offsetHeight || 160;
    return { left: Math.min(Math.max(0, left), Math.max(0, innerWidth - w)),
             top: Math.min(Math.max(0, top), Math.max(0, innerHeight - h)) };
  }
  function applyPos(p) {
    const c = clampPos(p.left, p.top);
    panel.style.left = c.left + "px"; panel.style.top = c.top + "px"; panel.style.bottom = "auto";
    ring.style.left = c.left + "px"; ring.style.top = c.top + "px"; ring.style.bottom = "auto";
  }
  try {
    chrome.storage.local.get("oc:panel-pos", got => {
      const p = got && got["oc:panel-pos"];
      if (p && typeof p.left === "number") applyPos(p);
    });
  } catch (e) { /* position memory is a nicety, never a gate */ }
  let drag = null;
  $("oc-head").addEventListener("pointerdown", e => {
    if (e.target.id === "oc-x") return;
    const r = panel.getBoundingClientRect();
    drag = { dx: e.clientX - r.left, dy: e.clientY - r.top };
    e.preventDefault();
  });
  addEventListener("pointermove", e => { if (drag) applyPos({ left: e.clientX - drag.dx, top: e.clientY - drag.dy }); });
  addEventListener("pointerup", () => {
    if (!drag) return; drag = null;
    const r = panel.getBoundingClientRect();
    try { chrome.storage.local.set({ "oc:panel-pos": { left: r.left, top: r.top } }); } catch (e) {}
  });
  $("oc-x").onclick = () => { userClosedPanel = true; panel.style.display = "none"; ring.style.display = "block"; };
  ring.onclick = () => { userClosedPanel = false; showPanel(); };

  // Eyes: grey closed until that document has a verified save, then open; click opens it.
  const eyeOpen = { patterns: false, context: false, content: false };
  function markEye(kind) { eyeOpen[kind] = true; $("oc-eye-" + kind).classList.add("open"); }
  for (const kind of ["patterns", "context", "content"]) {
    $("oc-eye-" + kind).onclick = async () => {
      if (!eyeOpen[kind]) { status("The " + kind + " document opens after its first verified save."); return; }
      const r = await send({ type: "oc-doc", kind });
      if (!r.ok) { status("Could not open " + kind + " document: " + r.error); return; }
      const w = window.open("", "_blank");
      if (!w) { status("Popup blocked — allow popups for this site to open the " + kind + " document."); return; }
      const pre = w.document.createElement("pre");
      pre.style.cssText = "font:14px/1.5 system-ui,sans-serif;white-space:pre-wrap;padding:20px;max-width:900px;margin:auto";
      pre.textContent = r.text;
      w.document.title = "Oliver Continuity — " + kind;
      w.document.body.appendChild(pre);
    };
  }

  let saveProven = false;
  async function proveSave() {
    for (let attempt = 1; attempt <= 3 && !saveProven; attempt++) {
      const r = await send({ type: "oc-save-test" });
      if (r.ok) {
        saveProven = true;
        $("oc-conn").textContent = r.helper && r.helper.connected
          ? "● Connected — helper mirror on. Saving in browser too."
          : "○ Not connected — helper off. Saving in browser, download per batch. Nothing is blocked.";
        status("Save test passed. Saving works on this PC. Tick I consent to walk all threads, batch after batch.");
        $("oc-walk").disabled = false;
      } else { status("Save test retry " + attempt + " of 3…"); await sleep(800); }
    }
    if (!saveProven) status("Save test failed in browser storage. Press Download to keep what exists, then reload this tab once.");
  }

  async function loadState() {
    const raw = (await send({ type: "oc-state" })).state;
    return C.migrateState(raw);
  }
  async function saveState(state) { await send({ type: "oc-state", set: state }); showProgress(state); }
  async function flags() {
    const st = await loadState();
    return st ? { paused: st.paused, stopped: st.stopped } : {};
  }

  // --- Finding names: harvest sidebar links, scroll sidebar further. ---
  function sidebarItems() {
    const links = [...document.querySelectorAll("a[href]")]
      .filter(a => !panel.contains(a))
      .map(a => ({ url: a.href, title: a.textContent, el: a }));
    const thready = links.filter(l => {
      try {
        const u = new URL(l.url, location.href);
        return u.origin === location.origin
          && (/\/(app|c|chat|conversation)\//.test(u.pathname) || /[?&](conversation|chat)=/.test(l.url));
      } catch (e) { return false; }
    });
    return thready;
  }
  function findSidebarScroller(items) {
    for (const it of items.slice(0, 5)) {
      let el = it.el;
      while (el && el !== document.body) {
        if (el.scrollHeight > el.clientHeight + 40 && el.clientHeight > 100) return el;
        el = el.parentElement;
      }
    }
    const nav = document.querySelector("nav, aside");
    if (nav && nav.scrollHeight > nav.clientHeight + 40) return nav;
    return null;
  }
  function clickShowMore() {
    const btns = [...document.querySelectorAll("button")]
      .filter(b => !panel.contains(b) && /^(show more|see more|load more|more)$/i.test((b.textContent || "").trim()));
    if (btns.length) { btns[0].click(); return true; }
    return false;
  }
  // Scroll the sidebar from the top, harvesting names as they appear
  // (virtual lists drop names above, so harvest every step). Seen names
  // scrolling past never count as empty; only attempts stuck at the
  // bottom with no new names count, MAX_EMPTY of them ends discovery.
  async function findNextBatch(state) {
    setPhase("names"); // yellow halo while finding names
    let seenUrls = state.seenUrls.slice();
    let fresh = [];
    let empty = 0;
    const harvestNow = () => {
      const items = sidebarItems().map(({ url, title }) => ({ url, title }));
      const got = C.harvest(seenUrls, items, C.BATCH_SIZE - fresh.length);
      if (got.fresh.length) { fresh = fresh.concat(got.fresh); seenUrls = got.seenUrls; }
      return got.fresh.length;
    };
    let scroller = findSidebarScroller(sidebarItems());
    if (scroller) { scroller.scrollTop = 0; await sleep(500); }
    harvestNow();
    status("Finding next batch of names… " + fresh.length + " new so far, "
      + state.totalCaptured + " captured already. It continues by itself.");
    for (let step = 0; step < 3000 && fresh.length < C.BATCH_SIZE && !C.discoveryExhausted(empty); step++) {
      const f = await flags();
      if (f.paused || f.stopped) { setPhase(null); return f; }
      if (!scroller) scroller = findSidebarScroller(sidebarItems());
      const beforeFresh = fresh.length;
      const beforeTop = scroller ? scroller.scrollTop : 0;
      const beforeH = scroller ? scroller.scrollHeight : 0;
      clickShowMore();
      if (scroller) scroller.scrollTop += Math.max(300, scroller.clientHeight * 0.9);
      await sleep(450);
      harvestNow();
      const atBottom = !scroller
        || scroller.scrollTop + scroller.clientHeight >= scroller.scrollHeight - 4;
      const moved = scroller && (scroller.scrollTop !== beforeTop || scroller.scrollHeight !== beforeH);
      if (fresh.length > beforeFresh) {
        empty = 0;
        status("Finding names… " + fresh.length + " new in this batch, "
          + (seenUrls.length) + " found so far. Continuing by itself.");
      } else if (atBottom && !moved) {
        empty++; // stuck at bottom, no new names: counts toward Walk done
        await sleep(400);
        harvestNow();
        if (fresh.length > beforeFresh) empty = 0;
      }
      // else: still scrolling through already-seen names — keep going.
    }
    return { fresh, seenUrls };
  }

  function humanTexts() {
    const sels = ['[data-message-author-role="user"]', '.user-query', '[class*="user-message"]',
      '[class*="human"]', 'div[data-testid="user-message"]'];
    for (const s of sels) {
      const els = [...document.querySelectorAll(s)].map(e => e.innerText.trim()).filter(Boolean);
      if (els.length) return els;
    }
    return []; // unknown markup: patterns stay empty, never guessed from AI words
  }
  function findThreadScroller() {
    // Many chat apps scroll an inner div, not the document. Pick the
    // scrollable element with the most hidden height; document last.
    let best = document.scrollingElement || document.documentElement;
    let bestHidden = best ? best.scrollHeight - best.clientHeight : 0;
    for (const el of document.querySelectorAll("div, main, section")) {
      const hidden = el.scrollHeight - el.clientHeight;
      if (hidden > bestHidden + 40 && el.clientHeight > 200) {
        const oy = getComputedStyle(el).overflowY;
        if (oy === "auto" || oy === "scroll" || el === document.body) {
          best = el; bestHidden = hidden;
        }
      }
    }
    return best;
  }
  async function scrollWholeThread() {
    const scroller = findThreadScroller();
    const snaps = []; let stable = 0, lastH = -1, moved = false;
    scroller.scrollTop = 0; await sleep(600);
    const reachedTop = scroller.scrollTop <= 4;
    for (let step = 0; step < 400 && stable < 3; step++) {
      snaps.push(document.body.innerText);
      const before = scroller.scrollTop;
      scroller.scrollTop += Math.max(400, (scroller.clientHeight || innerHeight) * 0.8);
      await sleep(350);
      if (scroller.scrollTop > before) moved = true;
      const atBottom = scroller.scrollTop + (scroller.clientHeight || innerHeight)
        >= scroller.scrollHeight - 4;
      if (atBottom && scroller.scrollHeight === lastH) stable++;
      else stable = 0;
      lastH = scroller.scrollHeight;
      const f = await flags();
      if (f.paused || f.stopped) return f;
    }
    snaps.push(document.body.innerText);
    const needsScroll = scroller.scrollHeight > (scroller.clientHeight || innerHeight) + 40;
    return { text: C.mergeSnapshots(snaps), reachedTop, moved,
             needsScroll, scrollHeight: scroller.scrollHeight };
  }
  async function captureCurrent(state) {
    const item = state.queue[state.index];
    setPhase("content"); // green halo + green content checkbox while capturing exact words
    status("Batch " + state.batch + " · capturing " + (state.index + 1) + " of " + state.queue.length
      + " (total captured " + state.totalCaptured + "): " + item.title);
    const got = await scrollWholeThread();
    if (got.paused || got.stopped) { setPhase(null); return got; }
    let blocked = C.isBlocked(got.text, item.url, item.title);
    if (!blocked && got.needsScroll && !got.moved)
      blocked = "BLOCKED, not saved: thread would not scroll, whole content not read.";
    if (!blocked && !got.reachedTop)
      blocked = "BLOCKED, not saved: could not scroll to the top of the thread.";
    if (blocked) { setPhase(null); status(blocked + " (" + item.title + ")"); return { blocked: true }; }
    // Audit each thread BEFORE capture is saved: superprompt audit,
    // percent shown first, then capture with that percent in its name.
    const audit = C.auditThread(item.title, got.text, humanTexts());
    $("oc-pct").textContent = audit.percent + "%";
    status("Audit before capture: " + audit.percent + "% — " + item.title
      + " (" + audit.keyword_hits.length + " One Brain signals, "
      + audit.decision_lines + " decision lines). Capturing now…");
    await sleep(350);
    const record = { name: C.auditedName(audit.percent, item.title), title: item.title, url: item.url,
      batch: state.batch, captured_at: new Date().toISOString(), audit,
      words: got.text.split(/\s+/).filter(Boolean).length };
    if (state.opts.context) { setPhase("context"); record.context = C.contextFrom(item.title, got.text); await sleep(250); }
    if (state.opts.patterns) { setPhase("patterns"); record.patterns = C.patternsFromHuman(humanTexts()); await sleep(250); }
    if (state.opts.content) record.content = got.text;
    const r = await send({ type: "oc-save-record", key: String(state.seq).padStart(5, "0"), record });
    if (!r.ok) { setPhase(null); status("Save failed, thread kept first in queue: " + r.error); return { failed: true }; }
    // PION accumulates thread to thread, checkpointed with state.
    state.pion = C.pionAdd(state.pion, record);
    await send({ type: "oc-save-pion", pion: state.pion });
    if (record.patterns) markEye("patterns");
    if (record.context) markEye("context");
    if (record.content) markEye("content");
    status("Saved and read back ✓ " + record.name + " — " + record.words + " words"
      + (r.mirrored ? ", helper mirror ✓" : ", browser save ✓"));
    return { saved: true };
  }

  // The auto-continue loop: capture batch -> download batch volume ->
  // find next batch -> capture -> ... until discovery finds no new
  // names after repeated bottom attempts, or Pause/Stop.
  async function runWalk(state) {
    while (true) {
      showProgress(state);
      // Capture current batch.
      while (state.index < state.queue.length) {
        const f = await flags();
        if (f.paused) { state.paused = true; await saveState(state); setPhase(null);
          status("Paused at batch " + state.batch + ", thread " + (state.index + 1)
            + ". Press Walk your threads to continue where it stopped."); return; }
        if (f.stopped) { state.stopped = true; state.running = false; await saveState(state); setPhase(null);
          status("Stopped. " + state.totalCaptured + " threads saved stay saved. Download keeps a copy."); return; }
        const cur = location.href.split("#")[0], want = state.queue[state.index].url;
        if (cur !== want) {
          state.navAttempts = state.navAttempts || {};
          state.navAttempts[want] = (state.navAttempts[want] || 0) + 1;
          if (C.attemptExceeded(state.navAttempts, want, C.MAX_NAV_ATTEMPTS + 1)) {
            // Redirect loop: mark BLOCKED and move to next thread.
            // Resume must never loop to the same blocked point.
            status("BLOCKED, not saved: thread kept redirecting away: " + state.queue[state.index].title);
            state.totalBlocked++; state.index++; state.seq++;
            await saveState(state); continue;
          }
          setPhase("names"); state.phase = "capture"; await saveState(state); location.href = want; return;
        }
        const res = await captureCurrent(state);
        if (res.paused) { state.paused = true; await saveState(state); setPhase(null);
          status("Paused. Press Walk your threads to continue where it stopped."); return; }
        if (res.stopped) { state.stopped = true; state.running = false; await saveState(state); setPhase(null);
          status("Stopped. Everything saved so far stays saved."); return; }
        if (res.failed) {
          state.saveAttempts = state.saveAttempts || {};
          const u = state.queue[state.index].url;
          state.saveAttempts[u] = (state.saveAttempts[u] || 0) + 1;
          if (C.attemptExceeded(state.saveAttempts, u, C.MAX_SAVE_ATTEMPTS)) {
            status("BLOCKED, not saved: save failed " + C.MAX_SAVE_ATTEMPTS + " times, moving to next thread.");
            state.totalBlocked++; state.index++; state.seq++;
            await saveState(state); continue;
          }
          await saveState(state); return;
        }
        if (res.saved) state.totalCaptured++;
        if (res.blocked) state.totalBlocked++;
        state.index++; state.seq++;
        await saveState(state); // checkpoint after every thread
      }
      // Batch finished: download this batch as its own bounded volume.
      if (state.batch >= 1 && !state.batchDownloaded) {
        const dl = await send({ type: "oc-download-batch", batch: state.batch });
        await send({ type: "oc-download-pion-master", pion: state.pion });
        state.batchDownloaded = true;
        await saveState(state);
        status("Batch " + state.batch + " done. "
          + (dl.ok && dl.count ? "Downloaded " + dl.filename + " (" + dl.count + " records). " : "")
          + "Finding the next batch by itself…");
      }
      // Find next batch.
      state.phase = "discover";
      await saveState(state);
      const found = await findNextBatch(state);
      if (found.paused) { state.paused = true; await saveState(state);
        status("Paused while finding names. Press Walk your threads to continue."); return; }
      if (found.stopped) { state.stopped = true; state.running = false; await saveState(state);
        status("Stopped. " + state.totalCaptured + " threads saved stay saved."); return; }
      if (!found.fresh.length) {
        // Sidebar may be collapsed on a thread page: try the home page once.
        const cur = location.href.split("#")[0];
        if (!state.triedHome && state.homeUrl && cur !== state.homeUrl.split("#")[0]) {
          state.triedHome = true; await saveState(state);
          status("No new names here. Opening the home page to check the full sidebar…");
          location.href = state.homeUrl; return;
        }
        state.running = false; state.phase = "done"; await saveState(state); setPhase(null);
        const pionDl = await send({ type: "oc-download-pion-master", pion: state.pion });
        await send({ type: "oc-download-pion", pion: state.pion, batch: state.batch, final: true });
        if (!state.seenUrls.length) {
          status("No thread names found in the sidebar yet. Open the sidebar so names load, then press Walk.");
        } else {
          status("Walk done. Captured " + state.totalCaptured + " threads in " + state.batch
            + " batches, " + state.totalBlocked + " blocked not saved, "
            + state.seenUrls.length + " found. No new thread names after repeated sidebar scrolls."
            + (pionDl.ok ? " PION MASTER one file updated: " + pionDl.filename + ", final all context too." : ""));
        }
        return;
      }
      state.batch++;
      state.queue = found.fresh;
      state.index = 0;
      state.seenUrls = found.seenUrls;
      state.batchDownloaded = false;
      state.triedHome = false;
      state.phase = "capture";
      await saveState(state);
      status("Batch " + state.batch + ": " + found.fresh.length + " new threads found, "
        + state.seenUrls.length + " found so far. Capturing by itself…");
    }
  }

  async function startWalk() {
    if (!saveProven) { await proveSave(); if (!saveProven) return; }
    let state = await loadState();
    const opts = { patterns: $("oc-patterns").checked, context: $("oc-context").checked, content: $("oc-content").checked };
    if (!state) {
      state = C.freshState(opts, location.href);
    } else if (!state.running && state.phase === "done") {
      // Walk again: keep the checkpoint, capture only threads not seen yet.
      state.running = true; state.paused = false; state.stopped = false;
      state.queue = []; state.index = 0; state.phase = "discover";
      state.triedHome = false; state.opts = opts;
      if (!state.homeUrl) state.homeUrl = location.href;
      status("Checking for threads not captured yet. " + state.totalCaptured
        + " already saved will not be captured again.");
    } else {
      // Resume exactly where it stopped: same batch, next unfinished thread.
      state.paused = false; state.stopped = false; state.running = true;
      if (!state.homeUrl) state.homeUrl = location.href;
      status("Walk continues where it stopped — batch " + Math.max(1, state.batch)
        + ", " + state.totalCaptured + " captured so far. It continues batch after batch by itself.");
    }
    await saveState(state);
    runWalk(state);
  }
  $("oc-all").onchange = e => { for (const id of ["oc-patterns", "oc-context", "oc-content"]) $(id).checked = e.target.checked; syncTicks(); };
  for (const id of ["oc-patterns","oc-context","oc-content"]) $(id).addEventListener("change", syncTicks);
  $("oc-consent").onchange = e => { syncTicks(); if (e.target.checked) startWalk(); };
  $("oc-walk").onclick = () => { if (!$("oc-consent").checked) { status("Tick I consent first — that is your yes to walk and save."); return; } startWalk(); };
  $("oc-pause").onclick = async () => { const s = await loadState(); if (s) { s.paused = true; await saveState(s); } status("Pausing…"); };
  $("oc-stop").onclick = async () => { const s = await loadState(); if (s) { s.stopped = true; s.running = false; await saveState(s); } setPhase(null); status("Stopped. Saved threads stay saved."); };
  $("oc-dl").onclick = async () => { const r = await send({ type: "oc-download" });
    const st = await loadState();
    const m = st && st.pion ? await send({ type: "oc-download-pion-master", pion: st.pion }) : null;
    status(r.ok ? "Downloaded " + r.count + " saved records."
      + (m && m.ok ? " PION MASTER one file: " + m.filename + " (" + m.threads + " threads)." : "")
      : "Download failed: " + r.error); };

  showPanel(); syncTicks();
  // Auto-open fix: if the host page removes or hides the panel in
  // the first seconds, put it back — unless the user closed it here.
  for (const ms of [800, 2000, 4000]) setTimeout(() => {
    if (!userClosedPanel && (!panel.isConnected || panel.style.display === "none")) showPanel();
    syncTicks();
  }, ms);
  (async () => {
    await proveSave();
    // Eyes reflect documents already saved verified in earlier runs.
    const docs = await send({ type: "oc-doc-kinds" });
    if (docs.ok) for (const k of docs.kinds) markEye(k);
    const state = await loadState();
    if (state) showProgress(state);
    if (state && state.running && !state.paused && !state.stopped) {
      $("oc-consent").checked = true; syncTicks(); showPanel();
      status(state.phase === "discover"
        ? "Walk continues by itself — finding the next batch of names. "
          + state.totalCaptured + " captured so far."
        : "Walk continues by itself — batch " + Math.max(1, state.batch)
          + ", thread " + (state.index + 1) + " of " + state.queue.length
          + ", " + state.totalCaptured + " captured so far.");
      runWalk(state);
    }
  })();
})();
