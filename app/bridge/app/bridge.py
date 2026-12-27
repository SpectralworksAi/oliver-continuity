#!/usr/bin/env python3
"""Oliver Bridge Tailscale v3.1 - stdlib only, safe commands, no shell.

New in v2.0 (the user full permission 2026-12-26, organize C:):
- C:/Oliverse is an allowed root. Also all-C inventory.
- inventory: recursive walk of C:/ (or a given folder), SKIPPING
  Windows, Program Files, Program Files (x86), ProgramData and other
  system folders. Names/sizes/dates only, never file contents.
  Writes full inventory JSON+MD to C:/Oliverse/_BridgeReports
  (fallback: work folder) and returns a summary.
- organize_plan: builds a move plan from the inventory heuristics.
  Nothing moves. Plan is saved, returns plan_id.
- organize_apply: moves ONLY items from a saved plan, only with
  plan_id + confirm true, only into an _Archive folder.
  NEVER deletes. Never overwrites. Writes an undo manifest.
- move_to_archive: single move into _Archive, confirm true. No delete.
- undo_last: move back everything from the last apply manifest.
- Args may be sent as {"command":..., "args":{...}} OR top-level
  {"command":..., "path":...} (v1 bug: top-level path was ignored).

Auth: /health no token. /work token required except from a Tailscale
address (100.64.0.0/10) when allow_tailscale_without_token is true.
Token lives only in app/token.txt on the user PC. Never paste it in chat.
"""
import argparse, base64, threading, collections, ctypes, struct, hashlib, hmac, ipaddress, json, os, platform
import re, secrets, shutil, socket, subprocess, sys, time
import urllib.request, urllib.error
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

VERSION = "3.1"
APP_DIR = Path(__file__).resolve().parent
ROOT_DIR = APP_DIR.parent
WORK_DIR = ROOT_DIR / "work"
TOKEN_FILE = APP_DIR / "token.txt"
CONFIG_FILE = APP_DIR / "config.json"
STARTED = time.time()

def safe_print(*args):
    """Print that can never kill a request. Under pythonw or a closed
    console sys.stdout can be missing or broken; a print exception in
    log_message closed the socket with an empty reply (curl exit 52
    class). Logging must never break health."""
    try:
        sys.stdout.write(' '.join(str(a) for a in args) + '\n'); sys.stdout.flush()
    except Exception:
        pass

def heartbeat():
    """Write work/bridge-heartbeat.json every 10s so a dead bridge is
    provable from the file time, and a live one is provable too."""
    while True:
        try:
            WORK_DIR.mkdir(exist_ok=True)
            tmp = WORK_DIR / "bridge-heartbeat.tmp"
            tmp.write_text(json.dumps({"ok": True, "version": VERSION,
                "pid": os.getpid(), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                "uptime_s": int(time.time() - STARTED)}), encoding="utf-8")
            tmp.replace(WORK_DIR / "bridge-heartbeat.json")
        except Exception:
            pass
        time.sleep(10)

MAX_BODY = 1024 * 1024
MAX_READ = 200 * 1024
SECRET_WORDS = (".env", "token", "secret", "credential", "password",
                ".pem", ".key", "id_rsa", ".pfx", "api_key", "apikey")
# System folders never inventoried, never moved. Lower-case names.
SYSTEM_DIRS = {
    "windows", "program files", "program files (x86)", "programdata",
    "system volume information", "$recycle.bin", "recovery", "perflogs",
    "msocache", "intel", "$winreagent", "boot", "efi", "documents and settings",
    "syswow64", "system32",
}
# Reinstallable / cache folder names: archive candidates.
CACHE_DIRS = {"__pycache__", "node_modules", ".venv", "venv", ".cache",
              "cache", "tmp", "temp", ".pytest_cache", ".mypy_cache"}
JUNK_EXTS = {".pyc", ".pyo", ".tmp", ".log", ".bak", ".old", ".crdownload",
             ".part", ".dmp"}
KEEP_WORDS = ("checkpoint", "adapter", "model", "gguf", "safetensors",
              "pairs", "pion", "book", "memory", "token")


def oliverse_root():
    env = os.environ.get("OLIVER_OLIVERSE_ROOT")
    if env:
        return Path(env)
    cfg = load_config()
    return Path(cfg.get("oliverse_root", "C:/Oliverse"))


def c_root():
    env = os.environ.get("OLIVER_C_ROOT")
    if env:
        return Path(env)
    return Path("C:/")


def load_config():
    cfg = {"allow_tailscale_without_token": True, "port": 8795,
           "oliverse_root": "C:/Oliverse"}
    try:
        if CONFIG_FILE.exists():
            cfg.update(json.loads(CONFIG_FILE.read_text(encoding="utf-8")))
    except Exception:
        pass
    return cfg


def ensure_token():
    if TOKEN_FILE.exists():
        t = TOKEN_FILE.read_text(encoding="utf-8").strip()
        if len(t) >= 32:
            return t
    t = secrets.token_urlsafe(36)
    TOKEN_FILE.write_text(t + "\n", encoding="utf-8")
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass
    return t


def rotate_token():
    t = secrets.token_urlsafe(36)
    TOKEN_FILE.write_text(t + "\n", encoding="utf-8")
    try:
        os.chmod(TOKEN_FILE, 0o600)
    except Exception:
        pass
    fp = hashlib.sha256(t.encode()).hexdigest()[:8]
    safe_print("New token written to app/token.txt")
    safe_print("Token fingerprint: " + fp)
    safe_print("Old token no longer works. Restart the bridge.")
    safe_print("Do not paste the token in chat.")
    return fp


def allowed_roots():
    home = Path.home()
    roots = [ROOT_DIR, oliverse_root(), c_root(), home / "Desktop",
             home / "Documents", home / "Downloads",
             Path("C:/OliverCapture"), Path("C:/OneBrain")]
    out = []
    for r in roots:
        try:
            if r.exists():
                rr = r.resolve()
                if rr not in out:
                    out.append(rr)
        except Exception:
            pass
    return out


def is_system_path(p):
    try:
        rel = p.resolve().relative_to(c_root().resolve())
    except Exception:
        return False
    parts = [x.lower() for x in rel.parts]
    return bool(parts) and parts[0] in SYSTEM_DIRS


def safe_path(raw, allow_secret_name=False):
    if not raw or not isinstance(raw, str):
        return None, "BLOCKED: path missing"
    p = Path(raw)
    if not p.is_absolute():
        p = ROOT_DIR / p
    try:
        p = p.resolve()
    except Exception:
        return None, "BLOCKED: bad path"
    if is_system_path(p):
        return None, "BLOCKED: system folder, skipped always"
    if not allow_secret_name:
        name = p.name.lower()
        if any(w in name for w in SECRET_WORDS):
            return None, "BLOCKED: secret-looking file name"
    for root in allowed_roots():
        try:
            p.relative_to(root)
            return p, None
        except ValueError:
            continue
    return None, "BLOCKED: outside allowed folders"


def is_tailscale(ip):
    try:
        return ipaddress.ip_address(ip) in ipaddress.ip_network("100.64.0.0/10")
    except Exception:
        return False


def reports_dir():
    d = oliverse_root() / "_BridgeReports"
    try:
        d.mkdir(parents=True, exist_ok=True)
        return d
    except Exception:
        WORK_DIR.mkdir(parents=True, exist_ok=True)
        return WORK_DIR


def stamp():
    return time.strftime("%Y%m%d-%H%M%S")


# ---------- inventory ----------
def walk_inventory(root, max_entries=200000, max_depth=30):
    entries, skipped_system, errors = [], [], 0
    root = root.resolve()
    stack = [(root, 0)]
    while stack and len(entries) < max_entries:
        cur, depth = stack.pop()
        try:
            children = sorted(cur.iterdir(), key=lambda x: x.name.lower())
        except Exception:
            errors += 1
            continue
        for child in children:
            if len(entries) >= max_entries:
                break
            try:
                is_dir = child.is_dir() and not child.is_symlink()
                st = child.stat()
            except Exception:
                errors += 1
                continue
            rel = str(child.relative_to(root)) if child != root else child.name
            if is_dir and depth == 0 and child.name.lower() in SYSTEM_DIRS \
                    and root == c_root().resolve():
                skipped_system.append(child.name)
                continue
            if is_dir and child.name in ("_Archive", "_BridgeReports") \
                    and depth <= 1:
                entries.append({"path": str(child), "rel": rel, "dir": True,
                                "bytes": 0, "mtime": int(st.st_mtime),
                                "note": "archive/reports, not walked"})
                continue
            entries.append({"path": str(child), "rel": rel, "dir": is_dir,
                            "bytes": 0 if is_dir else st.st_size,
                            "mtime": int(st.st_mtime)})
            if is_dir and depth < max_depth:
                stack.append((child, depth + 1))
    return entries, skipped_system, errors


def summarize(root, entries):
    files = [e for e in entries if not e["dir"]]
    dirs = [e for e in entries if e["dir"]]
    total = sum(e["bytes"] for e in files)
    by_top = collections.defaultdict(lambda: {"files": 0, "bytes": 0})
    by_ext = collections.defaultdict(lambda: {"files": 0, "bytes": 0})
    for e in files:
        top = Path(e["rel"]).parts[0] if Path(e["rel"]).parts else "."
        by_top[top]["files"] += 1
        by_top[top]["bytes"] += e["bytes"]
        ext = Path(e["path"]).suffix.lower() or "(none)"
        by_ext[ext]["files"] += 1
        by_ext[ext]["bytes"] += e["bytes"]
    largest = sorted(files, key=lambda e: -e["bytes"])[:50]
    # duplicate candidates: same name + same size, size > 0
    groups = collections.defaultdict(list)
    for e in files:
        if e["bytes"] > 0:
            groups[(Path(e["path"]).name.lower(), e["bytes"])].append(e["path"])
    dupes = [{"name": k[0], "bytes": k[1], "count": len(v), "paths": v[:10]}
             for k, v in groups.items() if len(v) > 1]
    dupes.sort(key=lambda d: -d["bytes"] * (d["count"] - 1))
    secret_named = sum(1 for e in files
                       if any(w in Path(e["path"]).name.lower()
                              for w in SECRET_WORDS))
    return {
        "root": str(root), "files": len(files), "dirs": len(dirs),
        "total_bytes": total, "total_gb": round(total / 1e9, 3),
        "by_top_folder": dict(sorted(by_top.items(),
                                     key=lambda kv: -kv[1]["bytes"])),
        "by_extension_top": dict(sorted(by_ext.items(),
                                        key=lambda kv: -kv[1]["bytes"])[:30]),
        "largest_files": [{"path": e["path"], "bytes": e["bytes"]}
                          for e in largest],
        "duplicate_groups": len(dupes),
        "duplicate_wasted_bytes": sum(d["bytes"] * (d["count"] - 1)
                                      for d in dupes),
        "duplicates_top": dupes[:30],
        "secret_named_files_count_only": secret_named,
        "empty_dirs": sum(1 for e in dirs if e.get("bytes", 0) == 0),
    }


def cmd_inventory(a):
    raw = a.get("path") or "C:/"
    # C:/ itself and C:/Oliverse are the two main cases.
    if str(raw).replace("\\", "/").rstrip("/") in ("C:", "C:/", "c:", "c:/"):
        root = c_root()
    else:
        root, err = safe_path(str(raw), allow_secret_name=True)
        if err:
            return {"error": err}
    if not root.exists() or not root.is_dir():
        return {"error": "BLOCKED: not a folder: " + str(root)}
    max_entries = min(int(a.get("max_entries", 200000) or 200000), 500000)
    entries, skipped, errors = walk_inventory(root, max_entries=max_entries)
    summary = summarize(root, entries)
    summary["skipped_system_folders"] = skipped
    summary["walk_errors"] = errors
    summary["capped"] = len(entries) >= max_entries
    # Full inventory saved on the user PC; summary returned over the bridge.
    rd = reports_dir()
    name = "inventory-" + stamp()
    jpath = rd / (name + ".json")
    mpath = rd / (name + ".md")
    try:
        jpath.write_text(json.dumps(
            {"summary": summary, "entries": entries}, indent=1),
            encoding="utf-8")
        lines = ["# Bridge inventory " + name, "",
                 "Root: " + str(root),
                 "Files: %d  Dirs: %d  Total GB: %s" % (
                     summary["files"], summary["dirs"], summary["total_gb"]),
                 "Skipped system: " + ", ".join(skipped), "",
                 "## By top folder"]
        for k, v in summary["by_top_folder"].items():
            lines.append("- %s: %d files, %.3f GB" % (
                k, v["files"], v["bytes"] / 1e9))
        lines += ["", "## Largest files"]
        for e in summary["largest_files"]:
            lines.append("- %.3f GB  %s" % (e["bytes"] / 1e9, e["path"]))
        mpath.write_text("\n".join(lines) + "\n", encoding="utf-8")
        summary["inventory_json"] = str(jpath)
        summary["inventory_md"] = str(mpath)
    except Exception as e:
        summary["save_error"] = str(e)[:200]
    offset = int(a.get("offset", 0) or 0)
    limit = min(int(a.get("limit", 0) or 0), 2000)
    if limit:
        summary["entries_page"] = entries[offset:offset + limit]
        summary["entries_total"] = len(entries)
    return summary


# ---------- organize plan / apply (archive only, never delete) ----------
def archive_dest(src):
    src = Path(src)
    try:
        rel = src.resolve().relative_to(oliverse_root().resolve())
        return oliverse_root() / "_Archive" / time.strftime("%Y-%m-%d") / rel
    except Exception:
        pass
    try:
        rel = src.resolve().relative_to(c_root().resolve())
        return c_root() / "_Archive" / time.strftime("%Y-%m-%d") / rel
    except Exception:
        return None


def plan_items(root, entries):
    items, seen_src = [], set()
    files = [e for e in entries if not e["dir"]]
    # 1) cache / reinstallable folders (whole folder, once)
    for e in entries:
        if e["dir"] and Path(e["path"]).name.lower() in CACHE_DIRS:
            if any(str(Path(e["path"])).startswith(s) for s in seen_src):
                continue
            seen_src.add(str(Path(e["path"])))
            items.append({"src": e["path"], "reason": "cache/reinstallable folder",
                          "bytes": 0, "confidence": "high"})
    # 2) junk-extension files, unless keep-word in path
    for e in files:
        p = Path(e["path"])
        if p.suffix.lower() in JUNK_EXTS and \
                not any(w in str(p).lower() for w in KEEP_WORDS):
            if any(str(p).startswith(s) for s in seen_src):
                continue
            items.append({"src": e["path"], "reason": "junk extension " + p.suffix,
                          "bytes": e["bytes"], "confidence": "medium"})
    # 3) exact duplicates by name+size: keep newest, archive the rest
    groups = collections.defaultdict(list)
    for e in files:
        if e["bytes"] > 0:
            groups[(Path(e["path"]).name.lower(), e["bytes"])].append(e)
    for (name, size), group in groups.items():
        if len(group) < 2:
            continue
        if any(w in name for w in SECRET_WORDS):
            continue
        group.sort(key=lambda e: -e["mtime"])
        for e in group[1:]:
            if any(str(Path(e["path"])).startswith(s) for s in seen_src):
                continue
            items.append({"src": e["path"],
                          "reason": "duplicate of " + group[0]["path"],
                          "bytes": size, "confidence": "medium"})
    # Safety filter: never system, never bridge itself, never _Archive,
    # never secret-named, never the Oliverse root itself.
    safe = []
    for it in items:
        p = Path(it["src"])
        low = str(p).lower()
        if is_system_path(p) or "_archive" in low or "_bridgereports" in low:
            continue
        if str(ROOT_DIR).lower() in low or low in str(ROOT_DIR).lower():
            continue
        if any(w in p.name.lower() for w in SECRET_WORDS):
            continue
        dst = archive_dest(p)
        if dst is None:
            continue
        it["dst"] = str(dst)
        safe.append(it)
    safe.sort(key=lambda x: -x["bytes"])
    return safe


def cmd_organize_plan(a):
    raw = a.get("path") or "C:/Oliverse"
    if str(raw).replace("\\", "/").rstrip("/") in ("C:", "C:/", "c:", "c:/"):
        root = c_root()
    else:
        root, err = safe_path(str(raw), allow_secret_name=True)
        if err:
            return {"error": err}
    if not root.exists():
        return {"error": "BLOCKED: not a folder: " + str(root)}
    entries, skipped, errors = walk_inventory(
        root, max_entries=min(int(a.get("max_entries", 200000) or 200000),
                              500000))
    items = plan_items(root, entries)
    plan_id = hashlib.sha256(json.dumps(
        [i["src"] for i in items]).encode()).hexdigest()[:12]
    plan = {"plan_id": plan_id, "root": str(root),
            "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "note": "Move to _Archive only. Nothing is deleted.",
            "items": items}
    rd = reports_dir()
    ppath = rd / ("organize-plan-" + plan_id + ".json")
    ppath.write_text(json.dumps(plan, indent=1), encoding="utf-8")
    return {"plan_id": plan_id, "plan_file": str(ppath), "root": str(root),
            "items": len(items),
            "bytes": sum(i["bytes"] for i in items),
            "skipped_system_folders": skipped,
            "items_preview": items[:100],
            "next": "organize_apply with plan_id and confirm true moves "
                    "these to _Archive. Nothing deleted."}


def do_move(src, dst):
    src, dst = Path(src), Path(dst)
    if not src.exists():
        return {"src": str(src), "error": "missing, skipped"}
    dst.parent.mkdir(parents=True, exist_ok=True)
    final, n = dst, 1
    while final.exists():
        final = dst.with_name(dst.name + " (" + str(n) + ")")
        n += 1
    shutil.move(str(src), str(final))
    return {"src": str(src), "dst": str(final), "ok": True}


def cmd_organize_apply(a):
    if a.get("confirm") is not True:
        return {"error": "BLOCKED: send confirm true"}
    plan_id = str(a.get("plan_id", ""))
    if not re.fullmatch(r"[0-9a-f]{12}", plan_id):
        return {"error": "BLOCKED: bad plan_id"}
    ppath = reports_dir() / ("organize-plan-" + plan_id + ".json")
    if not ppath.exists():
        return {"error": "BLOCKED: plan not found, run organize_plan first"}
    plan = json.loads(ppath.read_text(encoding="utf-8"))
    only = a.get("only_confidence")
    results = []
    for it in plan["items"]:
        if only and it.get("confidence") != only:
            continue
        p = Path(it["src"])
        if is_system_path(p) or "_archive" in str(p).lower():
            results.append({"src": it["src"], "error": "system/archive, skipped"})
            continue
        try:
            results.append(do_move(it["src"], it["dst"]))
        except Exception as e:
            results.append({"src": it["src"], "error": str(e)[:200]})
    manifest = {"plan_id": plan_id,
                "applied": time.strftime("%Y-%m-%d %H:%M:%S"),
                "moves": [r for r in results if r.get("ok")],
                "failed": [r for r in results if not r.get("ok")]}
    mpath = reports_dir() / ("undo-manifest-" + stamp() + ".json")
    mpath.write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    (reports_dir() / "undo-last.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8")
    return {"plan_id": plan_id, "moved": len(manifest["moves"]),
            "failed": len(manifest["failed"]), "undo_manifest": str(mpath),
            "results_preview": results[:100],
            "note": "Moved to _Archive only. Nothing deleted. "
                    "undo_last moves them back."}


def cmd_move_to_archive(a):
    if a.get("confirm") is not True:
        return {"error": "BLOCKED: send confirm true"}
    src, err = safe_path(str(a.get("path", "")), allow_secret_name=True)
    if err:
        return {"error": err}
    if src in (oliverse_root().resolve(), c_root().resolve(), ROOT_DIR):
        return {"error": "BLOCKED: will not move a root or the bridge"}
    dst = archive_dest(src)
    if dst is None:
        return {"error": "BLOCKED: no archive destination"}
    r = do_move(src, dst)
    manifest = {"applied": time.strftime("%Y-%m-%d %H:%M:%S"),
                "moves": [r] if r.get("ok") else [], "failed": []}
    (reports_dir() / "undo-last.json").write_text(
        json.dumps(manifest, indent=1), encoding="utf-8")
    return r


def cmd_undo_last(a):
    if a.get("confirm") is not True:
        return {"error": "BLOCKED: send confirm true"}
    mpath = reports_dir() / "undo-last.json"
    if not mpath.exists():
        return {"error": "BLOCKED: no undo manifest"}
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    results = []
    for m in reversed(manifest.get("moves", [])):
        try:
            results.append(do_move(m["dst"], m["src"]))
        except Exception as e:
            results.append({"src": m.get("dst"), "error": str(e)[:200]})
    return {"moved_back": sum(1 for r in results if r.get("ok")),
            "results_preview": results[:100]}


# ---------- v1 commands, kept ----------
def cmd_echo(a):
    return {"echo": str(a.get("text", ""))[:2000]}


def cmd_system_info(a):
    total, used, free = shutil.disk_usage(str(ROOT_DIR))
    return {"platform": platform.platform(),
            "python": platform.python_version(),
            "hostname": socket.gethostname(),
            "uptime_sec": int(time.time() - STARTED),
            "disk_free_gb": round(free / 1e9, 1),
            "disk_total_gb": round(total / 1e9, 1),
            "allowed_roots": [str(r) for r in allowed_roots()],
            "oliverse_root": str(oliverse_root()),
            "skipped_system_folders": sorted(SYSTEM_DIRS)}


def cmd_list_dir(a):
    raw = a.get("path", ".")
    if str(raw).replace("\\", "/").rstrip("/") in ("C:", "C:/", "c:", "c:/"):
        p = c_root()
    else:
        p, err = safe_path(str(raw), allow_secret_name=True)
        if err:
            return {"error": err}
    if not p.is_dir():
        return {"error": "BLOCKED: not a folder"}
    items = []
    for child in sorted(p.iterdir(), key=lambda x: x.name.lower())[:1000]:
        try:
            items.append({"name": child.name, "dir": child.is_dir(),
                          "system_skipped": child.name.lower() in SYSTEM_DIRS
                          and p.resolve() == c_root().resolve(),
                          "bytes": child.stat().st_size
                          if child.is_file() else None})
        except Exception:
            items.append({"name": child.name, "dir": child.is_dir(),
                          "bytes": None})
    return {"path": str(p), "count": len(items), "items": items}


def cmd_read_text(a):
    p, err = safe_path(str(a.get("path", "")))
    if err:
        return {"error": err}
    if not p.is_file():
        return {"error": "BLOCKED: not a file"}
    cap = min(int(a.get("max_bytes", MAX_READ) or MAX_READ), MAX_READ)
    offset = int(a.get("offset", 0) or 0)
    with p.open("rb") as f:
        f.seek(offset)
        data = f.read(cap)
    return {"path": str(p), "bytes_read": len(data), "offset": offset,
            "file_bytes": p.stat().st_size,
            "text": data.decode("utf-8", errors="replace")}


def cmd_write_text(a):
    WORK_DIR.mkdir(exist_ok=True)
    name = Path(str(a.get("name", ""))).name
    if not name or any(w in name.lower() for w in SECRET_WORDS):
        return {"error": "BLOCKED: bad file name"}
    p = (WORK_DIR / name).resolve()
    try:
        p.relative_to(WORK_DIR.resolve())
    except ValueError:
        return {"error": "BLOCKED: outside work folder"}
    content = str(a.get("content", ""))
    if len(content.encode("utf-8")) > MAX_BODY:
        return {"error": "BLOCKED: too big"}
    if p.exists() and not a.get("overwrite"):
        return {"error": "BLOCKED: file exists, send overwrite true to replace"}
    p.write_text(content, encoding="utf-8")
    return {"path": str(p), "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def _ollama(path, payload=None, timeout=120):
    url = "http://127.0.0.1:11434" + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", errors="replace"))


def cmd_ollama_list(a):
    try:
        d = _ollama("/api/tags", timeout=10)
        return {"models": [m.get("name") for m in d.get("models", [])]}
    except Exception as e:
        return {"error": "BLOCKED: Ollama not answering: " + str(e)[:200]}


def cmd_ollama_ask(a):
    model = str(a.get("model", "oliver-next"))[:100]
    prompt = str(a.get("prompt", ""))[:20000]
    if not prompt:
        return {"error": "BLOCKED: prompt missing"}
    try:
        d = _ollama("/api/generate",
                    {"model": model, "prompt": prompt, "stream": False})
        return {"model": model, "answer": str(d.get("response", ""))[:20000]}
    except Exception as e:
        return {"error": "BLOCKED: Ollama not answering: " + str(e)[:200]}


def cmd_process_check(a):
    names = ["python.exe", "pythonw.exe", "ollama.exe", "ollama app.exe"]
    found = []
    if os.name == "nt":
        try:
            out = subprocess.run(
                ["tasklist", "/FO", "CSV", "/NH"], capture_output=True,
                text=True, timeout=15,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            low = out.stdout.lower()
            found = [n for n in names if n in low]
        except Exception as e:
            return {"error": "BLOCKED: " + str(e)[:200]}
    return {"running": found}


# ---------- v3 hands and eyes (Windows ctypes, stdlib only) ----------
# Safe rule (the user 2026-12-26): normal click/type/screenshot run at once.
# Delete, send, spend, publish, install: pass risk="delete" etc and the
# bridge pops a Yes/No box on the user PC first. No Yes = nothing happens.
# ask_user pops that same box for any question. Every hands action is
# printed in the bridge window and logged to work/hands-log.txt.
RISKY = {"delete", "send", "spend", "publish", "install", "pay", "buy"}
BLOCKED_KEYS = {"alt+f4", "win+l", "ctrl+alt+del", "alt+tab"}


def hands_log(text):
    line = time.strftime("%Y-%m-%d %H:%M:%S") + " " + text
    safe_print("HANDS " + line); sys.stdout.flush()
    try:
        WORK_DIR.mkdir(exist_ok=True)
        with open(WORK_DIR / "hands-log.txt", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def ask_popup(question):
    """Yes/No box on the user PC. Returns True only on Yes. Windows only."""
    if os.name != "nt":
        return False
    MB_YESNO, MB_ICONQUESTION, MB_TOPMOST, IDYES = 0x04, 0x20, 0x40000, 6
    r = ctypes.windll.user32.MessageBoxW(
        None, str(question)[:900], "Oliver Bridge v3.1 asks",
        MB_YESNO | MB_ICONQUESTION | MB_TOPMOST)
    return r == IDYES


def risk_gate(a, what):
    """Return error dict if risky and he did not click Yes, else None."""
    risk = str(a.get("risk", "")).lower()
    if risk in RISKY or a.get("confirm") == "ask":
        q = str(a.get("ask") or ("Muse wants to " + what +
              ". Risk: " + (risk or "confirm") + ". Allow it?"))
        hands_log("ASK " + q)
        if not ask_popup(q):
            hands_log("NO - blocked " + what)
            return {"error": "BLOCKED: the user clicked No (or box closed). "
                             "Nothing was done.", "asked": q}
        hands_log("YES - allowed " + what)
    return None


def cmd_ask_user(a):
    q = str(a.get("question", ""))[:900]
    if not q:
        return {"error": "BLOCKED: question missing"}
    if os.name != "nt":
        return {"error": "BLOCKED: ask box needs Windows"}
    hands_log("ASK " + q)
    yes = ask_popup(q)
    hands_log("ANSWER " + ("YES" if yes else "NO"))
    return {"question": q, "answer": "yes" if yes else "no"}


def _screen_size():
    u = ctypes.windll.user32
    return u.GetSystemMetrics(0), u.GetSystemMetrics(1)


def cmd_screenshot(a):
    if os.name != "nt":
        return {"error": "BLOCKED: screenshot needs Windows"}
    err = risk_gate(a, "take a screenshot")
    if err:
        return err
    u, g = ctypes.windll.user32, ctypes.windll.gdi32
    sw, sh = _screen_size()
    max_w = max(320, min(int(a.get("max_width", 1280) or 1280), 2560))
    scale = min(1.0, max_w / float(sw))
    w, h = int(sw * scale), int(sh * scale)
    hdc = u.GetDC(None)
    mem = g.CreateCompatibleDC(hdc)
    bmp = g.CreateCompatibleBitmap(hdc, w, h)
    g.SelectObject(mem, bmp)
    g.SetStretchBltMode(mem, 4)  # HALFTONE
    g.StretchBlt(mem, 0, 0, w, h, hdc, 0, 0, sw, sh, 0x00CC0020)
    # BITMAPINFOHEADER 32bpp top-down, then raw BGRA rows -> BMP bytes
    class BMIH(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("w", ctypes.c_int32),
                    ("h", ctypes.c_int32), ("planes", ctypes.c_uint16),
                    ("bpp", ctypes.c_uint16), ("comp", ctypes.c_uint32),
                    ("img", ctypes.c_uint32), ("xppm", ctypes.c_int32),
                    ("yppm", ctypes.c_int32), ("used", ctypes.c_uint32),
                    ("important", ctypes.c_uint32)]
    bmi = BMIH(ctypes.sizeof(BMIH), w, -h, 1, 32, 0, w * h * 4, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    g.GetDIBits(mem, bmp, 0, h, buf, ctypes.byref(bmi), 0)
    g.DeleteObject(bmp); g.DeleteDC(mem); u.ReleaseDC(None, hdc)
    header = b"BM" + struct.pack("<IHHI", 54 + len(buf), 0, 0, 54)
    header += struct.pack("<IiiHHIIiiII", 40, w, -h, 1, 32, 0,
                          len(buf), 0, 0, 0, 0)
    data = header + buf.raw
    hands_log("SCREENSHOT %dx%d from %dx%d" % (w, h, sw, sh))
    out = {"width": w, "height": h, "screen_width": sw,
           "screen_height": sh, "format": "bmp",
           "note": "Click coordinates are real screen pixels. Multiply "
                   "image x/y by screen_width/width.",
           "image_base64": base64.b64encode(data).decode()}
    if a.get("save"):
        WORK_DIR.mkdir(exist_ok=True)
        fp = WORK_DIR / ("screenshot-" + stamp() + ".bmp")
        fp.write_bytes(data); out["saved"] = str(fp)
    return out


def _mouse(x, y, flags_list):
    u = ctypes.windll.user32
    u.SetCursorPos(int(x), int(y)); time.sleep(0.05)
    for fl in flags_list:
        u.mouse_event(fl, 0, 0, 0, 0); time.sleep(0.04)


def cmd_click(a):
    if os.name != "nt":
        return {"error": "BLOCKED: click needs Windows"}
    try:
        x, y = int(a["x"]), int(a["y"])
    except Exception:
        return {"error": "BLOCKED: x and y needed"}
    sw, sh = _screen_size()
    if not (0 <= x < sw and 0 <= y < sh):
        return {"error": "BLOCKED: click outside screen %dx%d" % (sw, sh)}
    err = risk_gate(a, "click at %d,%d" % (x, y))
    if err:
        return err
    btn = str(a.get("button", "left")).lower()
    down, up = (0x0008, 0x0010) if btn == "right" else (0x0002, 0x0004)
    n = 2 if a.get("double") else 1
    for _ in range(n):
        _mouse(x, y, [down, up])
    hands_log("CLICK %s x%d at %d,%d" % (btn, n, x, y))
    return {"clicked": [x, y], "button": btn, "double": bool(a.get("double"))}


def cmd_move_mouse(a):
    if os.name != "nt":
        return {"error": "BLOCKED: mouse needs Windows"}
    x, y = int(a.get("x", 0)), int(a.get("y", 0))
    ctypes.windll.user32.SetCursorPos(x, y)
    hands_log("MOVE mouse %d,%d" % (x, y))
    return {"moved": [x, y]}


def cmd_scroll(a):
    if os.name != "nt":
        return {"error": "BLOCKED: scroll needs Windows"}
    clicks = max(-20, min(int(a.get("clicks", -3) or -3), 20))
    if "x" in a and "y" in a:
        ctypes.windll.user32.SetCursorPos(int(a["x"]), int(a["y"]))
    ctypes.windll.user32.mouse_event(0x0800, 0, 0, clicks * 120, 0)
    hands_log("SCROLL %d" % clicks)
    return {"scrolled": clicks}


class _KEYBD(ctypes.Structure):
    _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort),
                ("flags", ctypes.c_uint32), ("time", ctypes.c_uint32),
                ("extra", ctypes.POINTER(ctypes.c_ulong))]


class _INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [("ki", _KEYBD), ("pad", ctypes.c_byte * 32)]
    _fields_ = [("type", ctypes.c_uint32), ("u", _U)]


def _send_key(vk, scan=0, flags=0):
    inp = _INPUT(1, _INPUT._U(ki=_KEYBD(vk, scan, flags, 0, None)))
    ctypes.windll.user32.SendInput(1, ctypes.byref(inp),
                                   ctypes.sizeof(_INPUT))


def cmd_type_text(a):
    if os.name != "nt":
        return {"error": "BLOCKED: typing needs Windows"}
    text = str(a.get("text", ""))[:5000]
    if not text:
        return {"error": "BLOCKED: text missing"}
    err = risk_gate(a, "type text")
    if err:
        return err
    for ch in text:
        if ch == "\n":
            _send_key(0x0D); _send_key(0x0D, flags=2)
        elif ch == "\t":
            _send_key(0x09); _send_key(0x09, flags=2)
        else:
            _send_key(0, ord(ch), 4)       # KEYEVENTF_UNICODE
            _send_key(0, ord(ch), 4 | 2)   # + KEYUP
        time.sleep(0.005)
    hands_log("TYPE %d chars" % len(text))
    return {"typed_chars": len(text)}


KEYS = {"enter": 0x0D, "tab": 0x09, "esc": 0x1B, "escape": 0x1B,
        "space": 0x20, "backspace": 0x08, "delete": 0x2E,
        "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27,
        "home": 0x24, "end": 0x23, "pageup": 0x21, "pagedown": 0x22,
        "ctrl": 0x11, "alt": 0x12, "shift": 0x10, "win": 0x5B}
KEYS.update({"f%d" % i: 0x6F + i for i in range(1, 13)})
KEYS.update({c: ord(c.upper()) for c in
             "abcdefghijklmnopqrstuvwxyz0123456789"})


def cmd_key_press(a):
    if os.name != "nt":
        return {"error": "BLOCKED: keys need Windows"}
    combo = str(a.get("keys", "")).lower().replace(" ", "")
    if not combo:
        return {"error": "BLOCKED: keys missing, example enter or ctrl+a"}
    if combo in BLOCKED_KEYS and a.get("confirm") is not True:
        return {"error": "BLOCKED: " + combo + " needs confirm true"}
    if combo in ("delete", "backspace") or "delete" in combo:
        a = dict(a); a.setdefault("risk", "delete")
    err = risk_gate(a, "press " + combo)
    if err:
        return err
    parts = combo.split("+")
    vks = []
    for part in parts:
        if part not in KEYS:
            return {"error": "BLOCKED: unknown key " + part}
        vks.append(KEYS[part])
    for vk in vks:
        _send_key(vk)
    for vk in reversed(vks):
        _send_key(vk, flags=2)
    hands_log("KEY " + combo)
    return {"pressed": combo}


def cmd_window_list(a):
    if os.name != "nt":
        return {"error": "BLOCKED: windows need Windows"}
    u = ctypes.windll.user32
    wins = []
    CB = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def cb(hwnd, _):
        if u.IsWindowVisible(hwnd):
            n = u.GetWindowTextLengthW(hwnd)
            if n:
                buf = ctypes.create_unicode_buffer(n + 1)
                u.GetWindowTextW(hwnd, buf, n + 1)
                wins.append({"title": buf.value, "hwnd": int(hwnd)})
        return True
    u.EnumWindows(CB(cb), 0)
    fg = u.GetForegroundWindow()
    buf = ctypes.create_unicode_buffer(512)
    u.GetWindowTextW(fg, buf, 512)
    hands_log("WINDOW LIST %d, front: %s" % (len(wins), buf.value[:80]))
    return {"foreground": buf.value, "windows": wins[:100]}


def cmd_focus_window(a):
    if os.name != "nt":
        return {"error": "BLOCKED: windows need Windows"}
    want = str(a.get("title", "")).lower()
    if not want:
        return {"error": "BLOCKED: title part needed"}
    for w in cmd_window_list(a).get("windows", []):
        if want in w["title"].lower():
            u = ctypes.windll.user32
            u.ShowWindow(w["hwnd"], 9)  # SW_RESTORE
            u.SetForegroundWindow(w["hwnd"]); time.sleep(0.3)
            hands_log("FOCUS " + w["title"][:80])
            return {"focused": w["title"]}
    return {"error": "BLOCKED: no window title contains " + want}



COMMANDS = {"echo": cmd_echo, "system_info": cmd_system_info,
            "list_dir": cmd_list_dir, "read_text": cmd_read_text,
            "write_text": cmd_write_text, "ollama_list": cmd_ollama_list,
            "ollama_ask": cmd_ollama_ask, "process_check": cmd_process_check,
            "inventory": cmd_inventory, "organize_plan": cmd_organize_plan,
            "organize_apply": cmd_organize_apply,
            "move_to_archive": cmd_move_to_archive,
            "undo_last": cmd_undo_last,
            "screenshot": cmd_screenshot, "click": cmd_click,
            "move_mouse": cmd_move_mouse, "scroll": cmd_scroll,
            "type_text": cmd_type_text, "key_press": cmd_key_press,
            "window_list": cmd_window_list, "focus_window": cmd_focus_window,
            "ask_user": cmd_ask_user}


class BridgeServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

class Handler(BaseHTTPRequestHandler):
    server_version = "OliverBridge/" + VERSION

    timeout = 30
    protocol_version = "HTTP/1.1"
    def log_message(self, fmt, *args):
        safe_print(self.client_address[0], fmt % args)

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def authorized(self):
        cfg = load_config()
        if cfg.get("allow_tailscale_without_token") and \
                is_tailscale(self.client_address[0]):
            return True
        auth = self.headers.get("Authorization", "")
        given = auth[7:].strip() if auth.lower().startswith("bearer ") else ""
        if not given:
            given = self.headers.get("X-Oliver-Token", "").strip()
        token = ensure_token()
        return bool(given) and hmac.compare_digest(given, token)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/health", "/"):
            self.send_json(200, {"ok": True, "service": "Oliver Bridge",
                                 "version": VERSION, "pid": os.getpid(),
                                 "uptime_s": int(time.time() - STARTED),
                                 "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                                 "commands": sorted(COMMANDS)})
        elif path == "/commands":
            self.send_json(200, {"commands": sorted(COMMANDS)})
        else:
            self.send_json(404, {"ok": False, "error": "not found"})

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/work":
            self.send_json(404, {"ok": False, "error": "not found"})
            return
        if not self.authorized():
            self.send_json(401, {"ok": False, "error": "BLOCKED: token required"})
            return
        try:
            length = int(self.headers.get("Content-Length", 0) or 0)
            if length < 0 or length > MAX_BODY:
                self.send_json(413, {"ok": False, "error": "BLOCKED: body too large"})
                return
            payload = json.loads(self.rfile.read(length).decode("utf-8") or "{}")
        except Exception:
            self.send_json(400, {"ok": False, "error": "BLOCKED: bad JSON"})
            return
        name = str(payload.get("command", ""))
        fn = COMMANDS.get(name)
        if fn is None:
            self.send_json(400, {"ok": False,
                                 "error": "BLOCKED: unknown command " + name[:80],
                                 "commands": sorted(COMMANDS)})
            return
        # Args inside "args" OR top-level fields (v1 bug fix).
        args = dict(payload.get("args") or {})
        for k, v in payload.items():
            if k not in ("command", "args"):
                args.setdefault(k, v)
        try:
            result = fn(args)
        except Exception as e:
            result = {"error": "BLOCKED: " + str(e)[:300]}
        self.send_json(200, {"ok": "error" not in result, "command": name,
                             "result": result})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=None)
    ap.add_argument("--rotate-token", action="store_true")
    args = ap.parse_args()
    if args.rotate_token:
        rotate_token()
        return
    cfg = load_config()
    port = args.port or int(cfg.get("port", 8795))
    ensure_token()
    WORK_DIR.mkdir(exist_ok=True)
    threading.Thread(target=heartbeat, daemon=True).start()
    while True:
        server = None
        for attempt in range(6):
            try:
                server = BridgeServer(("0.0.0.0", port), Handler)
                break
            except OSError as e:
                safe_print("Oliver Bridge could not start on port " + str(port) + " try " + str(attempt + 1) + " of 6")
                safe_print(str(e))
                time.sleep(2)
        if server is None:
            safe_print("The old bridge window is probably still open.")
            safe_print("Close the old bridge window first, then double-click START again.")
            return
        safe_print("Oliver Bridge v" + VERSION + " ON")
        safe_print("Listening on 0.0.0.0:" + str(port))
        safe_print("Muse reaches it over Tailscale. Health: /health  Work: /work")
        safe_print("Heartbeat file: work/bridge-heartbeat.json every 10 seconds.")
        safe_print("Hands and eyes ON: screenshot click type keys windows.")
        safe_print("Delete send spend publish install ask Yes or No first.")
        safe_print("Token stays in app/token.txt - never paste it in chat.")
        safe_print("Leave this window open. Ctrl+C stops the bridge.")
        try:
            server.serve_forever(poll_interval=0.5)
            return
        except KeyboardInterrupt:
            safe_print("Oliver Bridge stopped.")
            return
        except Exception as e:
            try:
                with open(WORK_DIR / "bridge-errors.log", "a", encoding="utf-8") as f:
                    f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + repr(e) + "\n")
            except Exception:
                pass
            safe_print("Bridge hit an error and is restarting itself: " + str(e))
            try: server.server_close()
            except Exception: pass
            time.sleep(2)

if __name__ == "__main__":
    main()
