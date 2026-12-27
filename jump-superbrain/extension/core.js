// Oliver Jump Superbrain v0.2 extension core: pure DOM logic, testable.
// Finds composer, fills it, clicks send, waits for a stable reply.
// Where the page refuses, returns BLOCKED with a plain reason. No
// credentials are read, asked for, or sent. Password fields never touched.
(function (root) {
  "use strict";
  var SEAT_SELECTORS = {
    "chatgpt.com": { composer: ["#prompt-textarea", "div[contenteditable='true']", "textarea"],
      reply: ["[data-message-author-role='assistant']"] },
    "claude.ai": { composer: ["div[contenteditable='true']", "textarea"],
      reply: [".font-claude-message", "[data-testid='assistant-message']"] },
    "grok.com": { composer: ["textarea", "div[contenteditable='true']"],
      reply: [".message-bubble", "[class*='assistant']"] },
    "gemini.google.com": { composer: ["rich-textarea div[contenteditable='true']", "div[contenteditable='true']", "textarea"],
      reply: ["model-response", ".model-response-text"] },
    "chat.deepseek.com": { composer: ["textarea", "div[contenteditable='true']"],
      reply: [".ds-markdown", "[class*='assistant']"] },
    "chat.mistral.ai": { composer: ["textarea", "div[contenteditable='true']"],
      reply: ["[class*='assistant']", ".prose"] },
    "www.perplexity.ai": { composer: ["textarea", "div[contenteditable='true']"],
      reply: [".prose", "[class*='answer']"] },
    "www.kimi.com": { composer: ["div[contenteditable='true']", "textarea"],
      reply: ["[class*='assistant']", ".markdown"] },
    "www.meta.ai": { composer: ["div[contenteditable='true']", "textarea"],
      reply: ["[class*='assistant']", ".prose"] },
    "copilot.microsoft.com": { composer: ["textarea", "div[contenteditable='true']"],
      reply: ["[class*='assistant']", ".prose"] }
  };
  var GENERIC_COMPOSER = ["div[contenteditable='true']", "textarea"];
  var GENERIC_REPLY = ["[data-message-author-role='assistant']", ".prose", "[class*='assistant']"];
  var SEND_LABELS = ["send", "submit", "send message", "ask", "run"];

  function selectorsFor(host) {
    return SEAT_SELECTORS[host] || { composer: GENERIC_COMPOSER, reply: GENERIC_REPLY };
  }
  function firstMatch(doc, selectors) {
    for (var i = 0; i < selectors.length; i++) {
      var els = doc.querySelectorAll(selectors[i]);
      for (var j = 0; j < els.length; j++) {
        var el = els[j];
        if (el && el.type !== "password" && !el.disabled) return el;
      }
    }
    return null;
  }
  function findComposer(doc, host) { return firstMatch(doc, selectorsFor(host).composer); }
  function findSend(doc) {
    var btns = doc.querySelectorAll("button");
    for (var i = 0; i < btns.length; i++) {
      var b = btns[i];
      var label = ((b.getAttribute && (b.getAttribute("aria-label") || "")) + " " +
                   (b.textContent || "")).trim().toLowerCase();
      if (!b.disabled && SEND_LABELS.some(function (s) { return label === s || label.indexOf(s) === 0; })) return b;
    }
    return null;
  }
  function fillComposer(el, text, win) {
    el.focus && el.focus();
    if (el.tagName === "TEXTAREA" || el.tagName === "INPUT") {
      var proto = win && win.HTMLTextAreaElement && win.HTMLTextAreaElement.prototype;
      var setter = proto && Object.getOwnPropertyDescriptor(proto, "value");
      if (setter && setter.set) setter.set.call(el, text); else el.value = text;
    } else {
      el.textContent = text;
    }
    ["input", "change"].forEach(function (type) {
      try { el.dispatchEvent(new (win.Event)(type, { bubbles: true })); } catch (e) {}
    });
    return (el.value || el.textContent || "").indexOf(text.slice(0, 40)) >= 0;
  }
  function replyTexts(doc, host) {
    var sels = selectorsFor(host).reply, out = [];
    for (var i = 0; i < sels.length && !out.length; i++) {
      var els = doc.querySelectorAll(sels[i]);
      for (var j = 0; j < els.length; j++) {
        var t = (els[j].innerText || els[j].textContent || "").trim();
        if (t) out.push(t);
      }
    }
    return out;
  }
  function lastReply(doc, host) {
    var all = replyTexts(doc, host);
    return all.length ? all[all.length - 1] : "";
  }
  // Poll until a new reply appears and stops growing (stable 3 checks).
  function waitReply(doc, host, before, opts, done) {
    var timeout = (opts && opts.timeoutMs) || 110000;
    var step = (opts && opts.stepMs) || 1000;
    var started = Date.now(), last = "", stable = 0;
    (function tick() {
      var now = lastReply(doc, host);
      if (now && now !== before) {
        if (now === last) { stable++; } else { stable = 0; last = now; }
        if (stable >= 3) return done({ state: "done", reply: now });
      }
      if (Date.now() - started > timeout)
        return done({ state: "blocked", reason: "reply timeout, seat dropped as stalled" });
      setTimeout(tick, step);
    })();
  }
  function runJob(doc, win, host, packet, opts, done) {
    var composer = findComposer(doc, host);
    if (!composer) return done({ state: "blocked",
      reason: "no composer found, sign in or page changed" });
    var before = lastReply(doc, host);
    if (!fillComposer(composer, packet, win))
      return done({ state: "blocked", reason: "composer refused the text" });
    var send = findSend(doc);
    if (send) { send.click(); }
    else {
      try {
        composer.dispatchEvent(new win.KeyboardEvent("keydown",
          { key: "Enter", bubbles: true }));
      } catch (e) {
        return done({ state: "blocked", reason: "no send button found" });
      }
    }
    waitReply(doc, host, before, opts, done);
  }
  var api = { SEAT_SELECTORS: SEAT_SELECTORS, selectorsFor: selectorsFor,
    findComposer: findComposer, findSend: findSend, fillComposer: fillComposer,
    replyTexts: replyTexts, lastReply: lastReply, waitReply: waitReply, runJob: runJob };
  root.OliverJumpCore = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof window !== "undefined" ? window : globalThis);
