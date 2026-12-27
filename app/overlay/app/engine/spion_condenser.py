"""SPION plain condenser for One Brain Engine v0.28.

SPION = Symbolic PION condenser. the user ruling Dec 26, 2026:
keep the plain condenser always in Engine, always on, auto-use on big
text/context. Remove symbol encoding, symbol tags and symbol packets
from runtime: measured about 10-12x worse than plain tokens.
The model always gets plain condensed text.

Lanes:
- context: lossy plain summary. Keeps source, decisions, why, patterns,
  proof state and open loops. Labelled LOSSY. Never a full copy.
- content: exact plain restore. Gzip of the original plain text plus
  SHA-256 checksum. Restore must match the hash or fail loud.
Small text passes untouched. No lore. Nothing here commits anything.
"""
import base64, gzip, hashlib, json, re

DEFAULT_THRESHOLD = 8000
VERSION = "0.28"

class SPIONError(ValueError):
    pass

def _sha(data):
    if isinstance(data, str):
        data = data.encode("utf-8")
    return hashlib.sha256(data).hexdigest()

def _canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))

def estimate_tokens(text):
    """Plain word/punctuation estimate. Labelled estimate, not a tokenizer."""
    return len(re.findall(r"\S+", text))

# Plain category words. Categories are plain English labels in the output.
CATEGORIES = (
    ("DECISION", ("decision", "decided", "locked", "rule", "never", "always",
                  "approved", "rejected", "final authority")),
    ("WHY", ("because", "why", "reason", "so that", "in order to")),
    ("SOURCE", ("source", "file", "drive", "screenshot", "screen", "report",
                "http", "zip", "version")),
    ("OPEN LOOP", ("open loop", "todo", "to do", "owed", "pending",
                   "unfinished", "next step", "blocked", "unknown",
                   "not done", "proof owed")),
    ("PATTERN", ("pattern", "remember", "preference", "how you like",
                 "how he likes", "every time")),
    ("PROOF", ("proof", "test", "verify", "verified", "pass", "fail",
               "sandbox", "pc proof")),
)

def _category(line):
    low = line.lower()
    best, best_hits = None, 0
    for name, words in CATEGORIES:
        hits = sum(1 for w in words if w in low)
        if hits > best_hits:
            best, best_hits = name, hits
    return best, best_hits

def _seal(record):
    record["checksum_sha256"] = _sha(_canonical(
        {k: v for k, v in record.items() if k != "checksum_sha256"}))
    return record

def verify_record(record):
    expect = record.get("checksum_sha256")
    got = _sha(_canonical(
        {k: v for k, v in record.items() if k != "checksum_sha256"}))
    if not expect or expect != got:
        raise SPIONError("checksum mismatch: record tampered or corrupt")
    return True

def condense_context(text, max_chars=None, previous_hash=None):
    """Lossy plain summary record. Output text is plain English lines."""
    if max_chars is None:
        max_chars = max(1200, min(6000, len(text) // 3))
    raw_lines = [ln.strip() for ln in re.split(r"\n+", text) if ln.strip()]
    if len(raw_lines) < 3:
        raw_lines = [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]
    seen, scored = set(), []
    for pos, line in enumerate(raw_lines):
        key = line.lower()
        if key in seen:
            continue
        seen.add(key)
        cat, hits = _category(line)
        score = hits * 3 + (1 if 40 < len(line) < 400 else 0)
        scored.append((score, pos, cat, line))
    kept = [s for s in scored if s[0] > 0]
    kept.sort(key=lambda s: (-s[0], s[1]))
    chosen, used = [], 0
    for score, pos, cat, line in kept:
        entry = (cat or "NOTE") + ": " + line
        if used + len(entry) + 1 > max_chars and chosen:
            continue
        chosen.append((pos, entry))
        used += len(entry) + 1
    if not chosen and scored:
        pos, line = scored[0][1], scored[0][3][:max_chars]
        chosen = [(pos, "NOTE: " + line)]
    chosen.sort()
    body = "\n".join(entry for _, entry in chosen)
    header = ("SPION PLAIN CONDENSED CONTEXT - LOSSY, not a full copy. "
              "Original %d chars, sha256 %s. Kept %d of %d unique lines."
              % (len(text), _sha(text), len(chosen), len(seen)))
    plain = header + "\n" + body if body else header
    record = {
        "kind": "SPION_PLAIN", "version": VERSION, "lane": "context",
        "exact": False, "lossy": True, "glyphs_enabled": False,
        "text": plain, "original_chars": len(text),
        "original_sha256": _sha(text), "previous_hash": previous_hash,
        "method": "plain-salience-source-decision-why-open-loops",
        "tokens_before_estimate": estimate_tokens(text),
        "tokens_after_estimate": estimate_tokens(plain),
        "note": "Context lane is lossy by design. Never call it full copy.",
    }
    record["hash"] = _sha(_canonical({k: record[k] for k in
        ("lane", "text", "original_sha256", "previous_hash")}))
    return _seal(record)

def read_context(record):
    verify_record(record)
    if record.get("lane") != "context":
        raise SPIONError("not a context record")
    return record["text"]

def condense_content(text, previous_hash=None):
    """Exact lane: gzip of original plain text, SHA-256 verified restore."""
    raw = text.encode("utf-8")
    packed = gzip.compress(raw, 9)
    record = {
        "kind": "SPION_PLAIN", "version": VERSION, "lane": "content",
        "exact": True, "lossy": False, "glyphs_enabled": False,
        "text": "SPION PLAIN EXACT CONTENT stored as gzip. "
                "Original %d chars, sha256 %s. Restore with restore_content."
                % (len(text), _sha(text)),
        "gzip_b64": base64.b64encode(packed).decode("ascii"),
        "gzip_bytes": len(packed),
        "original_chars": len(text), "original_sha256": _sha(text),
        "previous_hash": previous_hash,
        "method": "plain-gzip+sha256-exact-restore",
        "tokens_before_estimate": estimate_tokens(text),
    }
    record["hash"] = _sha(_canonical({k: record[k] for k in
        ("lane", "gzip_b64", "original_sha256", "previous_hash")}))
    return _seal(record)

def restore_content(record):
    verify_record(record)
    if record.get("lane") != "content":
        raise SPIONError("not a content record")
    try:
        text = gzip.decompress(base64.b64decode(record["gzip_b64"])).decode("utf-8")
    except Exception as e:
        raise SPIONError("exact restore failed: " + str(e))
    if _sha(text) != record["original_sha256"]:
        raise SPIONError("restore hash mismatch: fail loud, do not use")
    return text

def serendipity_bridge(a, b):
    """Proposal only. A+B -> C -> D. Nothing commits here."""
    return {"kind": "serendipity_proposal", "status": "PROPOSED_UNAPPROVED",
            "a": a, "b": b, "c_emergent": None, "d_follow_on": None,
            "three_agent_check": {"status": "STUB_NOT_RUN",
                "note": "Three agents must check real vs invented link before Book entry."},
            "commit_rule": "the user final authority. Proposal is not a commit."}

def condense_if_needed(text, budget_chars=None, threshold=DEFAULT_THRESHOLD,
                       lane="context", previous_hash=None):
    """Engine handoff entry point. Small plain text passes untouched.
    Big text auto-condenses to plain text. No symbol output, ever."""
    limit = budget_chars if budget_chars is not None else threshold
    if len(text) <= limit:
        return {"condensed": False, "text": text,
                "ledger": {"method": "plain-untouched", "before_chars": len(text),
                           "after_chars": len(text), "lane": None,
                           "glyphs_enabled": False}}
    if lane == "content":
        record = condense_content(text, previous_hash=previous_hash)
        after = record["gzip_bytes"]
    else:
        record = condense_context(text, previous_hash=previous_hash)
        after = len(record["text"])
    return {"condensed": True, "text": record["text"], "record": record,
            "ledger": {"method": record["method"], "lane": record["lane"],
                       "lossy": record["lossy"], "glyphs_enabled": False,
                       "before_chars": len(text), "after_chars": after,
                       "tokens_before_estimate": estimate_tokens(text),
                       "tokens_after_estimate": estimate_tokens(record["text"]),
                       "hash": record["hash"], "previous_hash": previous_hash}}
