# Oliver Jump Superbrain v0.2 core. Extension sends/captures in the
# user browser with consent; BLOCKED plain where DOM refuses.
# Never asks for, stores, or sends credentials.
import json
import os
import re
import urllib.request

VERSION = "0.2"

# kind: web = open browser tab; local = program on this PC; ollama = local API
SEATS = [
    {"name": "ChatGPT", "kind": "web", "host": "chatgpt.com", "target": "https://chatgpt.com/"},
    {"name": "Claude", "kind": "web", "host": "claude.ai", "target": "https://claude.ai/"},
    {"name": "Grok", "kind": "web", "host": "grok.com", "target": "https://grok.com/"},
    {"name": "Gemini", "kind": "web", "host": "gemini.google.com", "target": "https://gemini.google.com/"},
    {"name": "DeepSeek", "kind": "web", "host": "chat.deepseek.com", "target": "https://chat.deepseek.com/"},
    {"name": "Mistral", "kind": "web", "host": "chat.mistral.ai", "target": "https://chat.mistral.ai/"},
    {"name": "Perplexity", "kind": "web", "host": "www.perplexity.ai", "target": "https://www.perplexity.ai/"},
    {"name": "Kimi", "kind": "web", "host": "www.kimi.com", "target": "https://www.kimi.com/"},
    {"name": "Meta AI", "kind": "web", "host": "www.meta.ai", "target": "https://www.meta.ai/"},
    {"name": "Copilot", "kind": "web", "host": "copilot.microsoft.com", "target": "https://copilot.microsoft.com/"},
    {"name": "Ollama local", "kind": "ollama", "target": "http://localhost:11434"},
]

SECRET_PATTERNS = [
    r"(?i)\bpassword\s*[:=]\s*\S+",
    r"(?i)\bapi[_ -]?key\s*[:=]\s*\S+",
    r"(?i)\bsecret\s*[:=]\s*\S+",
    r"\bsk-[A-Za-z0-9]{16,}\b",
    r"\bghp_[A-Za-z0-9]{16,}\b",
    r"(?i)\bbearer\s+[A-Za-z0-9._-]{16,}",
]

PATTERN_HINTS = ("prefer", "always", "never", "i like", "i want", "please",
                 "short", "plain", "step by step", "one step", "do not",
                 "don't", "avoid", "keep it")
CONFLICT_HINTS = ("but ", "however", "instead", "not ", "never", "avoid",
                  "risk", "fail", "wrong", "disagree")


def find_secrets(text):
    hits = []
    for pat in SECRET_PATTERNS:
        if re.search(pat, text or ""):
            hits.append(pat)
    return hits


def validate_custom(name, target):
    name = (name or "").strip()
    target = (target or "").strip()
    if not name:
        return None, "Give the seat a name."
    if target.startswith("https://") or target.startswith("http://"):
        return {"name": name, "kind": "web", "target": target}, ""
    if target.lower().endswith(".exe"):
        return {"name": name, "kind": "local", "target": target}, ""
    return None, "Target must be a web address starting https:// or a program path ending .exe"


def build_packet(prompt, patterns, pion_context, seat_name=""):
    lines = []
    lines.append("[Oliver Jump packet - carried by the user, with consent]")
    if seat_name:
        lines.append("Seat: " + seat_name)
    lines.append("")
    lines.append("HOW TO WORK WITH ME (adaptation patterns - how, not what):")
    clean = [p.strip() for p in (patterns or []) if p and p.strip()]
    if clean:
        for p in clean:
            lines.append("- " + p)
    else:
        lines.append("- No patterns saved yet. Answer plainly and briefly.")
    lines.append("")
    lines.append("CONTEXT CARRIED OVER (PION - why and what was decided):")
    lines.append((pion_context or "").strip() or "No context carried yet.")
    lines.append("")
    lines.append("RULES: Do not just agree with me. Name the weak point and a test")
    lines.append("that could prove the idea wrong. Say UNKNOWN when you do not know.")
    lines.append("Never ask for passwords or keys.")
    lines.append("")
    lines.append("MY PROMPT:")
    lines.append((prompt or "").strip())
    return "\n".join(lines)


def split_sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    out = []
    for p in parts:
        p = p.strip(" \t-*\u2022")
        if len(p) >= 25:
            out.append(p)
    return out


def extract_patterns(text, limit=8):
    found = []
    for s in split_sentences(text):
        low = s.lower()
        if any(h in low for h in PATTERN_HINTS):
            if s not in found:
                found.append(s)
        if len(found) >= limit:
            break
    return found


def extract_context(text, limit=5):
    return split_sentences(text)[:limit]


def capture_reply(seat_name, text, ticks):
    """ticks: dict patterns/context/content booleans. Content kept verbatim
    only when its tick is on. Returns a record; caller must have consent."""
    text = text or ""
    rec = {"seat": seat_name, "chars": len(text)}
    if ticks.get("patterns"):
        rec["patterns"] = extract_patterns(text)
    if ticks.get("context"):
        rec["context"] = extract_context(text)
    if ticks.get("content"):
        rec["content"] = text
    return rec


def _words(s):
    return set(w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 3)


def synthesize(records):
    """Extractive best-parts synthesis. Agreement is counted, not trusted:
    votes are not proof. Conflicts are shown, not hidden."""
    per_seat = {}
    for r in records:
        text = r.get("content") or " ".join(r.get("context") or [])
        if text.strip():
            per_seat[r["seat"]] = split_sentences(text)
    if not per_seat:
        return {"best": [], "conflicts": [], "seats": [],
                "note": "No captured replies yet. Capture a reply first."}
    scored = []
    for seat, sents in per_seat.items():
        for s in sents:
            ws = _words(s)
            support = 0
            for other, osents in per_seat.items():
                if other == seat:
                    continue
                for o in osents:
                    ow = _words(o)
                    if ws and len(ws & ow) >= max(3, len(ws) // 3):
                        support += 1
                        break
            scored.append((support, seat, s))
    scored.sort(key=lambda x: (-x[0], len(x[2])))
    best, seen = [], []
    for support, seat, s in scored:
        ws = _words(s)
        if any(ws and len(ws & _words(t)) >= max(4, len(ws) // 2) for t in seen):
            continue
        seen.append(s)
        best.append({"seat": seat, "support": support, "text": s})
        if len(best) >= 8:
            break
    conflicts = []
    for seat, sents in per_seat.items():
        for s in sents:
            if any(h in s.lower() for h in CONFLICT_HINTS):
                conflicts.append({"seat": seat, "text": s})
                break
    return {
        "best": best,
        "conflicts": conflicts[:6],
        "seats": sorted(per_seat.keys()),
        "note": ("Support counts how many other seats said something similar. "
                 "Agreement is not proof. Check the weak points and conflicts."),
    }


def synthesis_prompt(prompt, records):
    lines = ["Synthesize the best parts of these AI replies to one prompt.",
             "Do not just agree. Keep conflicts visible. Votes are not proof.",
             "Name the weak point and one test that could prove it wrong.",
             "", "PROMPT:", prompt or "", ""]
    for r in records:
        text = r.get("content") or " ".join(r.get("context") or [])
        if text.strip():
            lines.append("--- " + r["seat"] + " ---")
            lines.append(text.strip())
            lines.append("")
    return "\n".join(lines)


def ollama_chat(model, packet, timeout=120):
    """Real local round trip to Ollama on this PC. No cloud, no key."""
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": packet}],
        "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        "http://localhost:11434/api/chat", data=body,
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return (data.get("message") or {}).get("content", "")


def save_json(path, obj):
    folder = os.path.dirname(path)
    if folder and not os.path.isdir(folder):
        os.makedirs(folder)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


RISKY_WORDS = ("delete", "send email", "publish", "pay", "buy", "transfer",
               "password", "install", "format", "erase", "post publicly")

def risky_prompt(prompt):
    low = (prompt or "").lower()
    return [w for w in RISKY_WORDS if w in low]

def seat_status_summary(results):
    """results: list of dicts seat/state. Plain counts, BLOCKED named."""
    done = [r["seat"] for r in results if r.get("state") == "done"]
    blocked = [r["seat"] + ": " + r.get("reason", "blocked")
               for r in results if r.get("state") == "blocked"]
    return {"done": done, "blocked": blocked,
            "done_count": len(done), "blocked_count": len(blocked)}
