# Oliver Jump Superbrain v0.2 panel. Face: OSO-wizard sparse, light blue
# and white, golden O, big readable text, thin buttons, no bold.
# Jump is blue continuity. OSO stays green training, separate.
# One prompt, 3-8 seats parallel. Extension sends and captures in the
# browser with consent; BLOCKED plain per seat; stalled seats dropped.
import json
import os
import subprocess
import sys
import threading
import tkinter as tk
import urllib.request
import webbrowser
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import jump_core as core
import helper

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
BLUE = "#2f7fc4"
BTN_BLUE = "#cfe6f7"
BTN_HOVER = "#a9d2f2"
SOFT_YELLOW = "#f2e3a1"  # rim on hover only, never bright yellow
PALE = "#eaf3fb"
WHITE = "#ffffff"
GOLD = "#d4af37"
INK = "#17324a"
FONT = ("Segoe UI", 13)
FONT_BIG = ("Segoe UI", 17)
TIMEOUT = 120


def http_json(path, payload=None):
    url = "http://127.0.0.1:%d%s" % (helper.PORT, path)
    if payload is None:
        with urllib.request.urlopen(url, timeout=5) as r:
            return json.loads(r.read().decode("utf-8"))
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


class JumpApp(object):
    def __init__(self):
        try:
            helper.serve()
        except OSError:
            pass  # helper already running from an earlier start
        self.seats = list(core.SEATS)
        for s in core.load_json(os.path.join(DATA, "custom_seats.json"), []):
            if isinstance(s, dict) and s.get("name") and s.get("target"):
                self.seats.append(s)
        self.patterns = core.load_json(os.path.join(DATA, "patterns.json"), [])
        self.pion = core.load_json(os.path.join(DATA, "pion_context.json"), {})
        self.records = []

        self.root = tk.Tk()
        self.root.title("Oliver Jump Superbrain v" + core.VERSION)
        self.root.geometry("820x780+80+40")
        self.root.configure(bg=WHITE)
        self._build()
        self.status("Ready. Tick 3 to 8 seats, write one prompt, press Jump.")

    def _label(self, parent, text, font=FONT, fg=INK, bg=WHITE):
        return tk.Label(parent, text=text, font=font, fg=fg, bg=bg,
                        anchor="w", justify="left", wraplength=760)

    def _thin(self, parent, text, cmd, bg=BTN_BLUE):
        btn = tk.Button(parent, text=text, font=FONT, fg=INK, bg=bg,
                        activebackground=BTN_HOVER, bd=1, relief="solid",
                        highlightthickness=2, highlightbackground=WHITE,
                        highlightcolor=SOFT_YELLOW,
                        padx=14, pady=4, command=cmd)
        # Soft yellow rim appears on mouse hover only.
        btn.bind("<Enter>", lambda e: btn.configure(
            bg=BTN_HOVER, highlightbackground=SOFT_YELLOW))
        btn.bind("<Leave>", lambda e: btn.configure(
            bg=bg, highlightbackground=WHITE))
        return btn

    def _build(self):
        head = tk.Frame(self.root, bg=PALE)
        head.pack(fill="x")
        tk.Label(head, text="\u00d6", font=("Segoe UI", 34), fg=GOLD,
                 bg=PALE).pack(side="left", padx=16, pady=6)
        box = tk.Frame(head, bg=PALE)
        box.pack(side="left", pady=10)
        self._label(box, "Oliver Jump Superbrain v" + core.VERSION,
                    FONT_BIG, INK, PALE).pack(anchor="w")
        self._label(box, "One prompt. Many AIs. One answer back.",
                    FONT, BLUE, PALE).pack(anchor="w")

        self._label(self.root, "Seats, tick 3 to 8").pack(
            anchor="w", padx=20, pady=(14, 4))
        grid = tk.Frame(self.root, bg=WHITE)
        grid.pack(fill="x", padx=20)
        self.ticks = {}
        for i, seat in enumerate(self.seats):
            var = tk.BooleanVar(value=i < 4)
            self.ticks[seat["name"]] = var
            tk.Checkbutton(grid, text=seat["name"], variable=var, font=FONT,
                           fg=INK, bg=WHITE, activebackground=WHITE,
                           selectcolor=PALE).grid(row=i // 4, column=i % 4,
                                                   sticky="w", padx=6, pady=2)
        self._label(self.root, "Your one prompt").pack(
            anchor="w", padx=20, pady=(14, 4))
        self.prompt = tk.Text(self.root, height=4, font=FONT, fg=INK,
                              bg=WHITE, bd=1, relief="solid", wrap="word")
        self.prompt.pack(fill="x", padx=20)

        row = tk.Frame(self.root, bg=WHITE)
        row.pack(fill="x", padx=20, pady=10)
        self.consent = tk.BooleanVar(value=False)
        tk.Checkbutton(row, text="I consent", variable=self.consent,
                       font=FONT, fg=INK, bg=WHITE, activebackground=WHITE,
                       selectcolor=PALE).pack(side="left")
        self.keep = {}
        for key, text in (("patterns", "Patterns"), ("context", "Context"),
                          ("content", "Exact words")):
            var = tk.BooleanVar(value=(key != "content"))
            self.keep[key] = var
            tk.Checkbutton(row, text=text, variable=var, font=FONT, fg=INK,
                           bg=WHITE, activebackground=WHITE,
                           selectcolor=PALE).pack(side="left", padx=8)
        self._thin(row, "Jump", self.jump).pack(side="right")

        self.status_label = self._label(self.root, "", FONT, BLUE)
        self.status_label.pack(anchor="w", padx=20, pady=4)
        self.out = tk.Text(self.root, height=14, font=FONT, fg=INK, bg=PALE,
                           bd=1, relief="solid", wrap="word")
        self.out.pack(fill="both", expand=True, padx=20, pady=(4, 16))

    def status(self, text):
        self.status_label.configure(text=text)

    def show(self, text):
        self.out.delete("1.0", "end")
        self.out.insert("1.0", text)

    def jump(self):
        prompt = self.prompt.get("1.0", "end").strip()
        picked = [s for s in self.seats if self.ticks[s["name"]].get()]
        if not prompt:
            self.status("Write one prompt first.")
            return
        if not (3 <= len(picked) <= 8):
            self.status("Tick 3 to 8 seats. Picked now: %d." % len(picked))
            return
        if not self.consent.get():
            self.status("Tick I consent first. Nothing sent.")
            return
        if core.find_secrets(prompt):
            self.status("BLOCKED. Prompt looks like it holds a secret. "
                        "Remove it. Nothing sent.")
            return
        risky = core.risky_prompt(prompt)
        if risky and not messagebox.askyesno(
                "Risky words", "Prompt mentions: " + ", ".join(risky) +
                ". Send to %d seats anyway?" % len(picked)):
            self.status("Stopped by you. Nothing sent.")
            return
        self.records = []
        self.status("Jumping to %d seats in parallel..." % len(picked))
        threading.Thread(target=self._run, args=(prompt, picked),
                         daemon=True).start()

    def _run(self, prompt, picked):
        pion_text = self.pion.get("text", "") if isinstance(self.pion, dict) else ""
        web = [s for s in picked if s["kind"] == "web"]
        results = {}
        run_id = None
        if web:
            seats_payload = []
            for s in web:
                host = s.get("host") or s["target"].split("/")[2]
                seats_payload.append({
                    "name": s["name"], "host": host,
                    "packet": core.build_packet(prompt, self.patterns,
                                                pion_text, s["name"])})
            try:
                run_id = http_json("/run", {"prompt": prompt,
                                            "seats": seats_payload,
                                            "timeout": TIMEOUT})["run_id"]
            except Exception as exc:
                for s in web:
                    results[s["name"]] = {"seat": s["name"], "state": "blocked",
                                          "reply": "", "reason": "helper not answering: %s" % exc}
            if run_id:
                for s in web:
                    webbrowser.open(s["target"])
        threads = []
        for s in picked:
            if s["kind"] == "ollama":
                t = threading.Thread(target=self._ollama,
                                     args=(s, prompt, pion_text, results))
                t.start(); threads.append(t)
            elif s["kind"] == "local":
                results[s["name"]] = self._local(s)
        if run_id:
            self._poll(run_id, results)
        for t in threads:
            t.join(timeout=TIMEOUT)
        self.root.after(0, self._finish, prompt, picked, results)

    def _ollama(self, seat, prompt, pion_text, results):
        try:
            reply = core.ollama_chat(
                "oliver-next",
                core.build_packet(prompt, self.patterns, pion_text, seat["name"]),
                timeout=TIMEOUT)
            results[seat["name"]] = {"seat": seat["name"], "state": "done",
                                     "reply": reply, "reason": ""}
        except Exception as exc:
            results[seat["name"]] = {"seat": seat["name"], "state": "blocked",
                                     "reply": "", "reason": "Ollama not answering: %s" % exc}

    def _local(self, seat):
        try:
            subprocess.Popen([seat["target"]])
            return {"seat": seat["name"], "state": "blocked", "reply": "",
                    "reason": "program opened, reply cannot be captured automatically"}
        except Exception as exc:
            return {"seat": seat["name"], "state": "blocked", "reply": "",
                    "reason": "program did not open: %s" % exc}

    def _poll(self, run_id, results):
        import time
        deadline = time.time() + TIMEOUT + 10
        while time.time() < deadline:
            try:
                st = http_json("/run?id=" + run_id)
            except Exception:
                break
            for seat in st["seats"]:
                results[seat["seat"]] = seat
            done = sum(1 for s in st["seats"] if s["state"] == "done")
            self.root.after(0, self.status,
                            "Waiting... %d done, %d seats, %ss" %
                            (done, len(st["seats"]), st["elapsed"]))
            if st["finished"]:
                return
            time.sleep(2)

    def _finish(self, prompt, picked, results):
        ticks = {k: v.get() for k, v in self.keep.items()}
        ordered = [results.get(s["name"], {"seat": s["name"], "state": "blocked",
                                           "reply": "", "reason": "no result"})
                   for s in picked]
        self.records = [core.capture_reply(r["seat"], r["reply"], ticks)
                        for r in ordered if r["state"] == "done" and r["reply"]]
        summary = core.seat_status_summary(ordered)
        syn = core.synthesize(self.records)
        lines = ["Done %d of %d seats." % (summary["done_count"], len(picked))]
        for b in summary["blocked"]:
            lines.append("BLOCKED " + b)
        lines.append("")
        lines.append("Best parts, agreement counted not trusted:")
        for item in syn["best"]:
            lines.append("- [%s, support %d] %s" %
                         (item["seat"], item["support"], item["text"]))
        if syn["conflicts"]:
            lines.append("")
            lines.append("Conflicts and weak points, shown not hidden:")
            for c in syn["conflicts"]:
                lines.append("- [%s] %s" % (c["seat"], c["text"]))
        lines.append("")
        lines.append("Test: rerun same prompt, check best parts survive and "
                     "blocked seats named. Votes are not proof.")
        self.show("\n".join(lines))
        self.status("Done. %d done, %d blocked." %
                    (summary["done_count"], summary["blocked_count"]))
        core.save_json(os.path.join(DATA, "last_session.json"),
                       {"prompt": prompt, "seats": [s["name"] for s in picked],
                        "summary": summary})


if __name__ == "__main__":
    JumpApp().root.mainloop()
