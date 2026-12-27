// Simulated DOM test for extension core. No real browser, no account.
"use strict";
const assert = require("assert");
const core = require("../extension/core.js");

function el(tag, opts) {
  opts = opts || {};
  return Object.assign({
    tagName: tag.toUpperCase(), type: opts.type || "", disabled: !!opts.disabled,
    value: "", textContent: opts.text || "", innerText: opts.text || "",
    attrs: opts.attrs || {}, clicked: false, focused: false,
    getAttribute(k) { return this.attrs[k] || ""; },
    focus() { this.focused = true; },
    click() { this.clicked = true; if (this.onClick) this.onClick(); },
    dispatchEvent() { return true; }
  }, opts.extra || {});
}
function doc(map) {
  return { querySelectorAll(sel) { return map[sel] || []; } };
}

// Composer found, password field never chosen
const pw = el("textarea", { type: "password" });
const box = el("textarea");
assert.strictEqual(core.findComposer(doc({ textarea: [pw, box] }), "grok.com"), box);

// Send button by aria-label
const send = el("button", { attrs: { "aria-label": "Send message" } });
assert.strictEqual(core.findSend(doc({ button: [el("button", { text: "Attach" }), send] })), send);

// Fill textarea
const win = { Event: function () {}, KeyboardEvent: function () {} };
assert.ok(core.fillComposer(box, "packet text here for the seat", win));
assert.ok(box.value.indexOf("packet text") === 0);

// Full job: send click makes a stable reply appear, captured done
const reply = el("div", { text: "old reply text that is long enough" });
const composer = el("div");
const sendBtn = el("button", { attrs: { "aria-label": "Send" } });
sendBtn.onClick = () => { reply.innerText = "new reply: one step, weak point, test"; reply.textContent = reply.innerText; };
const d = doc({
  "#prompt-textarea": [composer],
  "button": [sendBtn],
  "[data-message-author-role='assistant']": [reply]
});
core.runJob(d, win, "chatgpt.com", "packet for chatgpt seat test", { timeoutMs: 5000, stepMs: 10 },
  (r) => {
    assert.strictEqual(r.state, "done");
    assert.ok(r.reply.indexOf("new reply") === 0);
    assert.ok(sendBtn.clicked);

    // No composer -> BLOCKED plain
    core.runJob(doc({}), win, "claude.ai", "x", {}, (r2) => {
      assert.strictEqual(r2.state, "blocked");
      assert.ok(r2.reason.indexOf("no composer") === 0);

      // Reply never changes -> timeout BLOCKED
      const stuck = doc({ "textarea": [el("textarea")], "button": [send],
        ".ds-markdown": [el("div", { text: "same old reply text here" })] });
      core.runJob(stuck, win, "chat.deepseek.com", "packet text", { timeoutMs: 120, stepMs: 10 },
        (r3) => {
          assert.strictEqual(r3.state, "blocked");
          assert.ok(r3.reason.indexOf("timeout") >= 0);
          console.log("DOM tests PASS");
        });
    });
  });
