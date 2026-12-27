"""Oliver One v1.3 - ONE program: Overlay + Bridge + Continuity.
Part of Oeliverse, the whole project (One Brain inside it).
Double-click START-OLIVER-ONE.exe. No black window.

CLEAN START (new in v1.2, his order 2026-12-26): before starting,
close every previous Oliver piece, any version, any folder - old
Bridge windows (their black windows close with them), old Continuity
helpers, old Overlay rings, old Oliver One launchers. Then start one
fresh Bridge v3.1 hidden on 8795, one Continuity helper hidden on
8796, one Overlay v2.13.1 big solid golden Oe top-left. No doubles,
no old bridge left running, nothing reused from before.

Never touched: training, Ollama, Trinity, OSO, any other python
program. Only python processes running Oliver's own scripts close,
plus a python process holding port 8795 or 8796.

First run only: opens browser extensions page + extension folder so
Continuity loads once; Chrome blocks silent extension install, that
one Load-unpacked click is his. After that, one click starts all.
Close: right-click little Oe, Close Oliver (overlay only; Bridge and
helper keep running so Muse can reach the PC until next START,
which closes them clean and starts fresh ones).
"""
import os, sys, subprocess, time, urllib.request, json, socket
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NW = {"creationflags": 0x08000000} if os.name == "nt" else {}
PORTS = (8795, 8796)
OWN_SCRIPTS = (
    ("oliver_overlay.py", "old Overlay ring"),
    ("boe_helper.py", "old Continuity helper"),
    ("oliver_one.py", "old Oliver One launcher"),
    ("close_old_oliver.py", "old ring closer"),
)
BRIDGE_MARKERS = ("oliver-bridge", "oliver_bridge", "muse-bridge",
                  "oliver-one", "bridge/app/bridge.py", "app/bridge.py",
                  "bridge\\app\\bridge.py", "app\\bridge.py")
# Script-level only: a folder named OSO/Trinity must not protect an
# old Bridge from closing. Training scripts themselves never close.
NEVER_MARKERS = ("train.py", "training.py", "train_", "_train",
                 "lora", "ollama", "gguf", "finetune", "fine_tune")

def log(msg):
    try:
        with open(os.path.join(ROOT, "oliver-one.log"), "a", encoding="utf-8") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except Exception: pass

def health(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % port, timeout=2) as r:
            return json.loads(r.read().decode())
    except Exception:
        return None

def port_busy(port):
    s = socket.socket(); s.settimeout(0.5)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()

def classify(pid, name, cmdline, own_pid=None, parent_pid=None):
    """Label if previous Oliver piece to close, else None. Pure."""
    try: pid = int(pid)
    except Exception: return None
    if own_pid is not None and pid == int(own_pid): return None
    if parent_pid is not None and pid == int(parent_pid): return None
    base = os.path.basename((name or "").strip().lower())
    if not (base.startswith("python") or base in ("py.exe", "pyw.exe", "py", "pyw")):
        return None
    cmd = (cmdline or "").lower()
    if any(m in cmd for m in NEVER_MARKERS): return None
    for marker, label in OWN_SCRIPTS:
        if marker in cmd: return label
    if "bridge.py" in cmd and any(m in cmd for m in BRIDGE_MARKERS):
        return "old Bridge"
    return None

def list_processes():
    if os.name != "nt":
        rows = []
        try: pids = [d for d in os.listdir("/proc") if d.isdigit()]
        except Exception: return rows
        for d in pids:
            try:
                with open("/proc/%s/cmdline" % d, "rb") as f:
                    cmd = f.read().replace(b"\0", b" ").decode("utf-8", "ignore")
            except Exception:
                continue
            try:
                with open("/proc/%s/comm" % d) as cf:
                    comm = cf.read().strip()
            except Exception:
                continue
            if comm.startswith(("python", "py")):
                rows.append((int(d), comm, cmd))
        return rows
    ps = ("Get-CimInstance Win32_Process | "
          "Where-Object { $_.Name -like 'python*' -or $_.Name -like 'py*.exe' } | "
          "ForEach-Object { \"$($_.ProcessId)|$($_.Name)|$($_.CommandLine)\" }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30, **NW)
    except Exception as e:
        log("list processes failed: " + str(e)); return []
    rows = []
    for line in out.stdout.splitlines():
        parts = line.split("|", 2)
        if len(parts) == 3 and parts[0].strip().isdigit():
            rows.append((int(parts[0]), parts[1], parts[2]))
    return rows

def port_owner_pids():
    owners = {}
    if os.name != "nt": return owners
    ps = ("Get-NetTCPConnection -State Listen -LocalPort 8795,8796 "
          "-ErrorAction SilentlyContinue | "
          "ForEach-Object { \"$($_.LocalPort)|$($_.OwningProcess)\" }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps],
                             capture_output=True, text=True, timeout=30, **NW)
    except Exception as e:
        log("port owners failed: " + str(e)); return owners
    for line in out.stdout.splitlines():
        parts = line.strip().split("|")
        if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
            owners[int(parts[0])] = int(parts[1])
    return owners

def kill(pid):
    if os.name == "nt":
        r = subprocess.run(["taskkill", "/PID", str(pid), "/F"],
                           capture_output=True, text=True, **NW)
        return r.returncode == 0
    try:
        os.kill(pid, 15); return True
    except Exception:
        return False

def close_previous():
    own, parent = os.getpid(), os.getppid()
    targets = {}
    procs = list_processes()
    by_pid = {pid: (name, cmd) for pid, name, cmd in procs}
    for pid, name, cmd in procs:
        label = classify(pid, name, cmd, own, parent)
        if label: targets[pid] = label
    for port, pid in port_owner_pids().items():
        if pid in targets or pid in (own, parent): continue
        name, cmd = by_pid.get(pid, ("", ""))
        base = os.path.basename((name or "").lower())
        if classify(pid, name, cmd, own, parent) or (
                base.startswith(("python", "py"))
                and not any(m in (cmd or "").lower() for m in NEVER_MARKERS)):
            targets[pid] = "old Bridge/helper on port %d" % port
    counts = {}
    for pid, label in sorted(targets.items()):
        if kill(pid):
            counts[label] = counts.get(label, 0) + 1
            log("closed %s pid %d" % (label, pid))
        else:
            log("could not close %s pid %d" % (label, pid))
    if counts:
        log("clean start: closed " + ", ".join(
            "%d %s" % (n, label) for label, n in sorted(counts.items())))
    else:
        log("clean start: no previous Oliver piece was running")
    for _ in range(20):
        if not any(port_busy(p) for p in PORTS): break
        time.sleep(0.5)
    for p in PORTS:
        if port_busy(p):
            log("WARNING port %d still busy after clean close" % p)
    return counts

def start(name, script, cwd):
    py = sys.executable
    if os.name == "nt" and py.lower().endswith("python.exe"):
        w = py[:-10] + "pythonw.exe"
        if os.path.exists(w): py = w
    # No black window, but never DEVNULL: each piece logs to its own
    # file so a silent death leaves evidence, not an empty reply.
    logname = name.lower().replace(" ", "-").replace(".", "") + ".log"
    try:
        lf = open(os.path.join(ROOT, logname), "a", encoding="utf-8")
    except Exception:
        lf = subprocess.DEVNULL
    p = subprocess.Popen([py, script], cwd=cwd,
                         stdout=lf, stderr=subprocess.STDOUT, **NW)
    log(name + " started pid " + str(p.pid) + " log " + logname); return p

def wait_health(port, tries=20):
    for _ in range(tries):
        h = health(port)
        if h: return h
        time.sleep(0.5)
    return None

def fail_box(text):
    try:
        import tkinter.messagebox as mb, tkinter as tk
        r = tk.Tk(); r.withdraw()
        mb.showerror("Oliver One", text)
    except Exception: pass

def main():
    if "!" in ROOT:
        log("BLOCKED path has ! move folder to plain path")
        fail_box("Oliver One cannot run from a folder path with an exclamation mark. Move the Oliver One folder to Desktop or another plain path, then double-click START-OLIVER-ONE again.")
        return 2
    log("Oliver One v1.3 starting, clean close first")
    close_previous()
    bp = start("Bridge v3.1", os.path.join(ROOT, "bridge", "app", "bridge.py"),
          os.path.join(ROOT, "bridge"))
    h = wait_health(8795)
    if not h:
        log("Bridge health failed once, restarting Bridge one time")
        try:
            if bp.poll() is None: bp.terminate()
        except Exception: pass
        time.sleep(1)
        bp = start("Bridge v3.1", os.path.join(ROOT, "bridge", "app", "bridge.py"),
              os.path.join(ROOT, "bridge"))
        h = wait_health(8795)
    if h: log("Bridge ON 8795 version " + str(h.get("version")))
    else: log("BLOCKED Bridge did not answer health on 8795")
    start("Continuity helper",
          os.path.join(ROOT, "continuity", "helper", "boe_helper.py"),
          os.path.join(ROOT, "continuity"))
    h2 = wait_health(8796)
    if h2: log("Continuity helper ON 8796 version " + str(h2.get("version")))
    else: log("Continuity helper did not answer health on 8796")
    ov = start("Overlay v2.13.1",
               os.path.join(ROOT, "overlay", "app", "oliver_overlay.py"),
               os.path.join(ROOT, "overlay"))
    time.sleep(2)
    if ov.poll() is not None:
        log("BLOCKED Overlay died at start, code " + str(ov.returncode))
        fail_box("Overlay did not start. See oliver-one.log in the Oliver One folder.")
        return 1
    log("Overlay running, big solid Oe top-left")
    if not h:
        fail_box("Bridge did not start. See oliver-one.log in the Oliver One folder.")
        return 1
    marker = os.path.join(ROOT, "continuity-loaded-once.txt")
    if not os.path.exists(marker):
        ext = os.path.join(ROOT, "continuity", "extension")
        try:
            if os.name == "nt": os.startfile(ext)
        except Exception as e: log("open extension folder: " + str(e))
        try:
            import webbrowser; webbrowser.open("chrome://extensions")
        except Exception as e: log("open extensions page: " + str(e))
        with open(marker, "w", encoding="utf-8") as f:
            f.write("Delete this file to see Continuity load steps again.\n")
        log("Continuity first-run: extensions page + folder opened")
    log("Oliver One v1.3 done: one Bridge, one helper, one ring, clean")
    return 0

if __name__ == "__main__":
    sys.exit(main())
