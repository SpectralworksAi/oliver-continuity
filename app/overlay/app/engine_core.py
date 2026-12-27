"""Engine core, underneath always, no control UI.

SPION plain condenser always on (the user law Dec 26 2026): auto-use
on big text/context, model gets plain condensed text only, glyphs
off. Startup fails loud BLOCKED if condenser missing, broken, or
switched off. Pattern extraction and retrieval here are heuristic,
labelled honestly: not trained weights.
"""
import json, os, re, sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ENGINE_DIR = os.path.join(_HERE, "engine")
if _ENGINE_DIR not in sys.path:
    sys.path.insert(0, _ENGINE_DIR)

METHOD_LABEL = "heuristic, not trained weights"
ENGINE_LINE = "Engine underneath, always on. Heuristic, not trained."


class EngineBlocked(RuntimeError):
    pass


def _load_condenser(engine_dir=None):
    folder = engine_dir or _ENGINE_DIR
    path = os.path.join(folder, "spion_condenser.py")
    if not os.path.exists(path):
        raise EngineBlocked(
            "BLOCKED: SPION plain condenser missing (" + path + "). "
            "Engine cannot start. Unzip the whole pack again.")
    if folder not in sys.path:
        sys.path.insert(0, folder)
    try:
        import spion_condenser
        return spion_condenser
    except Exception as e:
        raise EngineBlocked(
            "BLOCKED: SPION plain condenser broken: " + str(e) +
            ". Engine cannot start.")


def startup_check(engine_dir=None):
    """Fail loud if condenser missing/off/glyphs on/self-test fails."""
    folder = engine_dir or _ENGINE_DIR
    spion = _load_condenser(folder)
    cfg_path = os.path.join(folder, "spion_config.json")
    try:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)["spion_condenser"]
    except Exception as e:
        raise EngineBlocked("BLOCKED: SPION config missing: " + str(e))
    if cfg.get("enabled") is not True or cfg.get("always_on") is not True:
        raise EngineBlocked(
            "BLOCKED: SPION law: enabled and always_on must be true. "
            "Condenser is switched off, Engine cannot start.")
    if cfg.get("glyphs_enabled") is not False:
        raise EngineBlocked(
            "BLOCKED: SPION law: glyphs_enabled must be false, "
            "plain text only.")
    small = spion.condense_if_needed("hello Oliver")
    if small["condensed"] or small["text"] != "hello Oliver":
        raise EngineBlocked("BLOCKED: SPION small text must pass untouched.")
    big = ("Decision locked: patterns not content, because switching "
           "resets fit. Source: local notes. Open loop: PC "
           "proof owed. ") * 120
    r = spion.condense_if_needed(big)
    if not r["condensed"] or r["record"]["lossy"] is not True:
        raise EngineBlocked("BLOCKED: SPION big text did not plain-condense.")
    exact = spion.condense_if_needed(big, lane="content")
    if spion.restore_content(exact["record"]) != big:
        raise EngineBlocked("BLOCKED: SPION exact restore self-test failed.")
    return {"status": "ON", "always_on": True, "glyphs_enabled": False,
            "method": METHOD_LABEL,
            "threshold_chars": cfg.get("threshold_chars", 8000)}


def condense(text, lane="context"):
    """Always-on plain condenser: big text auto-condenses, small
    passes untouched. Context lane lossy labelled, content exact."""
    spion = _load_condenser()
    return spion.condense_if_needed(text or "", lane=lane)


def separate(text, extract_patterns, extract_context):
    """Context/content separation, Engine underneath: patterns and
    context are heuristic extraction, content is exact words only.
    Big context plain-condenses (lossy, labelled)."""
    patterns = extract_patterns(text)
    context_items = extract_context(text)
    context_text = "\n".join("- " + i for i in context_items)
    condensed = condense(context_text, lane="context") \
        if len(context_text) > 8000 else None
    return {"patterns": patterns, "context_items": context_items,
            "context_condensed": condensed,
            "content": (text or "").strip(),
            "method": METHOD_LABEL}


def retrieve(docs_dir, query, limit=5):
    """Keyword retrieval over saved verified documents for Talk.
    Heuristic retrieval, labelled: not trained weights."""
    words = [w for w in re.findall(r"[a-z0-9']+", (query or "").lower())
             if len(w) > 2]
    if not words or not docs_dir or not os.path.isdir(docs_dir):
        return []
    scored = []
    for name in os.listdir(docs_dir):
        if not name.endswith(".md"):
            continue
        path = os.path.join(docs_dir, name)
        try:
            with open(path, encoding="utf-8", errors="replace") as f:
                body = f.read()
        except OSError:
            continue
        low = body.lower()
        score = sum(low.count(w) for w in words)
        if score:
            scored.append((score, name, body))
    scored.sort(key=lambda x: -x[0])
    return [{"name": n, "score": s, "text": b[:2000],
             "method": "retrieval, " + METHOD_LABEL}
            for s, n, b in scored[:limit]]


def talk_prompt(note, retrieved):
    """Talk prompt: retrieved documents first, then the note.
    Big prompt plain-condenses, always on."""
    parts = []
    if retrieved:
        parts.append("Oliver saved documents, retrieved "
                     "(heuristic, not trained weights):")
        for r in retrieved:
            parts.append("[" + r["name"] + "]\n" + r["text"])
    parts.append("the user note: " + (note or "").strip())
    prompt = "\n\n".join(parts)
    result = condense(prompt, lane="context")
    return result["text"]


if __name__ == "__main__":
    try:
        s = startup_check()
    except EngineBlocked as e:
        print(str(e))
        sys.exit(1)
    print("ENGINE ON. SPION plain condenser always on, glyphs OFF. "
          + METHOD_LABEL + ".")
