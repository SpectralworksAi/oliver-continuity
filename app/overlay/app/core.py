"""Oliver Overlay core logic. Pure stdlib, no GUI, testable headless.
No keylogging. Auto capture is OFF by default and patterns-only by
default: Windows UI Automation reads the active window text directly
from the accessibility tree first, fast, no picture. Screen capture +
Windows OCR is fallback only when UI Automation gives too little text.
Pattern extracted, image and exact words discarded. Content/context
save only if those rows are ticked plus consent.
"""
import hashlib, json, os, re, datetime, sys, urllib.error, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import engine_core  # Engine underneath always, no control UI

VERSION = "2.13.1"

PATTERN_CUES = ["always", "never", "one click", "plain", "simple", "automate",
                "don't", "do not", "stop", "wait", "one step", "show me",
                "prove", "test", "i want", "i need", "make it", "keep it"]
CONTEXT_CUES = ["because", "so that", "decided", "decision", "reason",
                "instead", "rather", "locked", "approved", "not approved",
                "until", "before", "after", "why"]

def sentences(text):
    parts = re.split(r"(?<=[.!?])\s+|\n+", text or "")
    return [p.strip() for p in parts if len(p.strip()) >= 12]

PATTERN_LABELS = {
    "always": "Says always: wants it every time, no exceptions",
    "never": "Says never: hard rule, do not do it",
    "one click": "Wants one click, not manual steps",
    "plain": "Wants plain words",
    "simple": "Wants it simple",
    "automate": "Wants it automated",
    "don't": "Says do not: correction or boundary",
    "do not": "Says do not: correction or boundary",
    "stop": "Says stop: halt and wait",
    "wait": "Says wait: hold on, one step at a time",
    "one step": "Wants one step at a time",
    "show me": "Wants to see proof on screen",
    "prove": "Wants proof, not claims",
    "test": "Wants it tested before offering",
    "i want": "States what he wants directly",
    "i need": "States what he needs directly",
    "make it": "Orders a build or change",
    "keep it": "Wants it kept as it is",
}

def extract_patterns(text):
    """Pattern labels with counts only. Exact words are NOT returned,
    so a patterns document never carries the captured sentences."""
    low = (text or "").lower()
    out, seen = [], set()
    for cue in PATTERN_CUES:
        n = low.count(cue)
        label = PATTERN_LABELS.get(cue)
        if n and label and label not in seen:
            seen.add(label)
            out.append(f"{label} ({n} time" + ("s" if n != 1 else "") + ")")
    return out[:50]

def extract_context(text):
    out = []
    for s in sentences(text):
        low = s.lower()
        if any(c in low for c in CONTEXT_CUES):
            out.append(s)
    return out[:50]

def program_marker(program, window_title, when=None):
    """Marker line when the program/window changes during capture:
    opened new program called X, window title, time."""
    stamp = (when or datetime.datetime.now()).strftime("%Y-%m-%d %H:%M:%S")
    prog = (program or "").strip() or "unknown program"
    title = (window_title or "").strip() or "no window title"
    return ("Marker: opened new program called " + prog +
            ", window title: " + title + ", time: " + stamp + ".")

def window_changed(prev_key, program, window_title):
    """True when program or window title differs from last capture."""
    return prev_key != ((program or "").strip(),
                        (window_title or "").strip())

def build_documents(text, want_patterns=True, want_context=True,
                    want_content=False, consent=False, source="clipboard",
                    marker=""):
    """Returns dict kind -> markdown text. Content refused without consent."""
    if not text or not text.strip():
        raise ValueError("No text captured yet. Copy text, then press Capture clipboard.")
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    words = len(text.split())
    marker_line = (marker.strip() + "\n") if marker and marker.strip() else ""
    docs = {}
    separated = engine_core.separate(text, extract_patterns, extract_context)
    if want_patterns:
        items = separated["patterns"]
        body = "\n".join("- " + i for i in items) or "- No pattern cues found in this capture."
        docs["patterns"] = f"# Oliver patterns\nSaved {stamp} from {source}, {words} words read.\n{marker_line}How you like things done, not every word.\nMethod: heuristic pattern extraction, not trained weights. Engine underneath, SPION plain condenser always on.\n\n{body}\n"
    if want_context:
        items = separated["context_items"]
        body = "\n".join("- " + i for i in items) or "- No decision or reason cues found in this capture."
        if separated["context_condensed"]:
            body = separated["context_condensed"]["text"] + "\nMethod: SPION plain condensed context, lossy, heuristic, not trained weights."
        docs["context"] = f"# Oliver context\nSaved {stamp} from {source}, {words} words read.\n{marker_line}Meaning, decisions and reason. Long-term memory.\nMethod: heuristic context extraction, not trained weights.\n\n{body}\n"
    if want_content:
        if not consent:
            raise ValueError("Content needs the I consent tick. Exact words were not saved.")
        docs["content"] = f"# Oliver content\nSaved {stamp} from {source}, {words} words, consent ticked.\n{marker_line}Exact words. Short-term memory.\n\n{text.strip()}\n"
    if not docs:
        raise ValueError("Nothing ticked to save.")
    return docs

def save_verified(folder, kind, text):
    """Write, fsync, read back, hash-compare. Returns path. Raises on mismatch."""
    os.makedirs(folder, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    probe = hashlib.sha256((text + stamp).encode("utf-8")).hexdigest()[:8]
    path = os.path.join(folder, f"{kind}-{stamp}-{probe}.md")
    data = text.encode("utf-8")
    with open(path, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    with open(path, "rb") as f:
        back = f.read()
    if hashlib.sha256(back).hexdigest() != hashlib.sha256(data).hexdigest():
        raise IOError(f"Save read-back did not match for {kind}. Not saved.")
    return path

def startup_folder(env=None):
    env = env or os.environ
    appdata = env.get("APPDATA", "")
    if not appdata:
        return None
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu",
                        "Programs", "Startup")

AUTOSTART_NAME = "OliverOverlay.bat"

def autostart_path(env=None):
    folder = startup_folder(env)
    return os.path.join(folder, AUTOSTART_NAME) if folder else None

def set_autostart(enabled, app_py, env=None):
    """Only ever called from the user's tick in the panel. Never silent."""
    path = autostart_path(env)
    if not path:
        raise IOError("Windows Startup folder not found. Autostart not changed.")
    if enabled:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        line = f'@echo off\r\nstart "" pythonw "{app_py}"\r\n'
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(line)
        if not os.path.exists(path):
            raise IOError("Autostart file was not written.")
        return path
    if os.path.exists(path):
        os.remove(path)
    return path

def autostart_on(env=None):
    path = autostart_path(env)
    return bool(path and os.path.exists(path))

def path_has_bang(p):
    return "!" in (p or "")


AUTO_WARNING = ("Auto capture is OFF until you turn it on.\n\n"
    "It captures everything happening on your screen every few seconds. "
    "First it reads the active window text directly with Windows UI "
    "Automation, the accessibility tree, fast, no picture. Only when "
    "that gives too little text does it take a screen picture and read "
    "it with Windows built-in OCR. Patterns only by default: Oliver "
    "extracts the pattern, then discards the screen image and the "
    "exact words. Nothing else is saved.\n\n"
    "No keylogging. Password fields are skipped. The round silk "
    "button with the golden Oe is BLUE while not recording and "
    "turns RED silk while recording, so you always see it. Context and "
    "content exact words save only if you tick those rows AND I "
    "consent.\n\n"
    "Untick Auto capture, or press Stop, and it stops at once. If UI "
    "Automation and OCR are both missing, Oliver says BLOCKED plainly "
    "and stops. Status shows UIA or OCR and the capture time.")

def text_hash(text):
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()

def should_auto_capture(prev_hash, text, enabled, paused, consent):
    """Auto capture gate: on, not paused, consent ticked, new non-empty text."""
    if not enabled or paused or not consent:
        return False
    if not text or not text.strip():
        return False
    return text_hash(text) != prev_hash

def auto_documents(text, want_context=False, want_content=False,
                   consent=False, window_title="", marker=""):
    """Patterns-only default. Exact words discarded unless content row
    ticked plus consent; context likewise needs its row plus consent."""
    src = "auto capture screen, window: " + (window_title or "unknown")
    return build_documents(text, True, bool(want_context and consent),
                           bool(want_content and consent), consent,
                           source=src, marker=marker)

# v1.2 eye documents and check-mark colours (the user Dec 26 22:00 EST)
# v1.7 colours corrected (the user Dec 26 22:07 EST): context YELLOW, content RED
ROW_COLORS = {"patterns": "#16a34a", "context": "#eab308", "content": "#dc2626"}
ROW_WARNINGS = {
    "patterns": "",
    "content": "Warning: saves your exact words. Needs I consent.",
    "context": "Warning: saves decisions and reason. Long-term.",
}
EYE_CLOSED = "\u25e1"  # closed eyelid, grey, until verified document exists
EYE_OPEN = "\U0001F441"

def latest_document(folder, kind):
    """Newest saved document for one row kind, or None. Eye opens this."""
    if not folder or not os.path.isdir(folder):
        return None
    cands = [os.path.join(folder, n) for n in os.listdir(folder)
             if n.startswith(kind + "-") and n.endswith(".md")]
    cands = [c for c in cands if os.path.isfile(c)]
    return max(cands, key=os.path.getmtime) if cands else None

def eye_open(folder, kind, saved=None):
    """Open eye only when a verified saved document exists for that row."""
    if saved and saved.get(kind) and os.path.exists(saved[kind]):
        return saved[kind]
    return latest_document(folder, kind)

# v1.4 design (the user Dec 26 22:02 EST): capital labels, nicer font,
# red auto-capture warning, button red while auto capture is on.
FONT_FAMILY = "Verdana"  # different, nicer, readable; ships with Windows
ROW_LABELS = {"patterns": "Just your patterns", "context": "Context",
              "content": "Content exact words"}
CONSENT_LABEL = "I consent to saving exact words"
WARNING_RED = "#b91c1c"
BUTTON_RED = "#dc2626"  # Capture card red while auto capture is on

# v2.1 icon (the user Dec 26 22:18 EST): exact uploaded image, golden
# Oe on flowing silk, in a circle, silk inside the circle not cut
# off, checker background removed. Recording/capturing: silk RED.
# Not recording: silk BLUE. Golden Oe stays gold both.
ICON_SILK = "#c1272d"       # --silk red, recording
ICON_SILK_BLUE = "#1234a0"  # silk blue, not recording
ICON_GOLD = "#d4a017"       # --gold rim, exact splash colour
ICON_FILES = {"red": "icon-red.png", "blue": "icon-blue.png"}
# v2.12: idle dim is baked into dim icon files. Window -alpha
# is never used: on Windows -alpha breaks -transparentcolor
# and the round Oe gets a pale white square around it.
ICON_FILES_DIM = {"red": "icon-red-dim.png",
                  "blue": "icon-blue-dim.png"}
TRANSPARENT_COLOR = "magenta"  # colour key, corners invisible
TASKBAR_ICON = "oliver.ico"  # v2.4 Windows taskbar Oe icon
TASKBAR_TITLE = "\u00d6liver"
GEAR_LINE_WIDTH = 1  # v2.5 settings gear, thinner lines
# v2.5: taskbar Oe single click opens panel, corner Oe double-click.
# All settings live inside the settings gear only.
# v2.3 exact icon (the user Dec 26 22:27 EST): black circle, gold
# Oe, red silk sides inside the circle, not cut off, same small
# 40px size. Idle 55 percent opacity semi-transparent, mouse
# over 100 percent solid, double-click opens panel, drag moves.
# Recording silk red (exact image), idle silk blue, gold untouched.
ICON_IDLE_ALPHA = 0.55
ICON_HOVER_ALPHA = 1.0
# First run only: golden rim 2px pulsates until the first
# double-click opens the panel, then never pulses again, saved.
PULSE_RIM_WIDTH = 2
PULSE_MS = 600

def default_icon_position(screen_w, screen_h):
    """Oe appears in the very top LEFT corner by default (v2.6):
    the other corner, because the close icon sits top right."""
    return (24, 24)  # inset: visible, not in the very corner

def first_run_pulse(settings):
    """True only before the panel was ever opened (saved flag)."""
    return not (settings or {}).get("first_open_done")

def icon_alpha(hover=False, recording=False):
    """Idle look 55 percent, solid on mouse-over or recording.

    v2.12: this is only the look. It is baked into the dim icon
    files, never set as window -alpha, because window alpha
    breaks the transparent corners on Windows (white square).
    """
    return ICON_HOVER_ALPHA if (hover or recording) else ICON_IDLE_ALPHA

def icon_file(state, hover=False, recording=False):
    """Icon file for a state: dim file idle, exact file solid."""
    files = ICON_FILES if (hover or recording) else ICON_FILES_DIM
    return files.get(state, files["blue"])

def icon_state(panel_open=False, auto_on=False, auto_paused=False):
    """Red silk while recording/capturing, blue silk when not.
    Panel open or paused does not change it: not capturing is blue."""
    return "red" if (auto_on and not auto_paused) else "blue"

def button_fill(auto_on, auto_paused=False):
    """Silk colour: red while capturing, blue when not."""
    return ICON_SILK if icon_state(False, auto_on, auto_paused) == "red" else ICON_SILK_BLUE

def last_capture_line(count, source, words, kinds, method=None, ms=None):
    """Status line naming last auto capture source and count.
    Method is UIA or OCR, ms is how long the capture took."""
    src = (source or "clipboard").strip() or "clipboard"
    tag = ""
    if method:
        tag = " (" + str(method)
        if ms is not None:
            tag += ", " + str(int(round(ms))) + " ms"
        tag += ")"
    return (f"Last capture {count}: {src}{tag}, {words} words, saved {kinds}.")

# Button 25 percent bigger than v1.2 ring (the user Dec 26 22:01 EST)
RING_SIZE = 56  # small round icon, silk and golden Oe readable
BUTTON_TEXT = "\u00d6"  # golden O with umlaut, stays gold both

def is_old_overlay_process(pid, name, cmdline, own_pid=None):
    """True only for a python process running oliver_overlay.py.
    Any version, any folder: the old big ring must close too."""
    if own_pid is not None and int(pid) == int(own_pid):
        return False
    base = os.path.basename((name or "").strip().lower())
    if base not in ("python.exe", "pythonw.exe", "python", "pythonw"):
        return False
    return "oliver_overlay.py" in (cmdline or "").lower().replace("\\", "/")

def old_overlay_pids(processes, own_pid=None):
    """processes: iterable of pid, name, cmdline triples."""
    return [int(pid) for pid, name, cmdline in processes
            if is_old_overlay_process(pid, name, cmdline, own_pid)]

# v1.5 screen capture + OCR (the user Dec 26 22:03 EST): auto capture
# captures everything happening on screen, not just clipboard.
OWN_UI_LINES = ("oliver overlay", "auto capture", "auto capturing",
                "last capture", "just your patterns", "content exact words",
                "i consent", "close oliver", "capture clipboard",
                "save verified", "start oliver with windows",
                "warning: saves", "walk: copy text", "talk: type a note",
                "everything below", "decisions, reason", "continue")

def clean_screen_text(text):
    """Drop Oliver's own panel lines from OCR text so auto capture
    does not capture itself in a loop."""
    out = []
    for line in (text or "").splitlines():
        low = line.strip().lower()
        if low and not any(u in low for u in OWN_UI_LINES):
            out.append(line.strip())
    return "\n".join(out)

def ocr_blocked_message(stderr, returncode):
    """Plain BLOCKED line naming the missing piece, never fake success."""
    err = (stderr or "").strip()
    for line in err.splitlines():
        if "BLOCKED" in line:
            return line.strip()
    if returncode:
        return ("BLOCKED: Windows OCR did not run (exit " + str(returncode) +
                "). Missing piece: Windows built-in OCR / PowerShell. "
                "Capture keeps going with UIA text.")
    return ""


# v1.6 UI Automation first (the user Dec 26 22:05 EST): OCR may be too
# slow. Read active window text directly from the accessibility tree,
# fast, no picture. OCR screen fallback only when UIA gives too little.
UIA_MIN_WORDS = 20  # below this, UIA text is too little, use OCR

def word_count(text):
    return len((text or "").split())

def uia_enough(text):
    """True when UI Automation gave enough text to skip OCR."""
    return word_count(text) >= UIA_MIN_WORDS

def choose_capture_method(uia_text):
    """UIA when it gave enough text, OCR fallback when too little."""
    return "UIA" if uia_enough(uia_text) else "OCR"

def uia_blocked_message(stderr, returncode):
    """Plain BLOCKED line when UI Automation is unavailable.
    Oliver still tries OCR fallback and reports this honestly."""
    err = (stderr or "").strip()
    for line in err.splitlines():
        if "BLOCKED" in line:
            return line.strip()
    if returncode:
        return ("BLOCKED: Windows UI Automation did not run (exit " +
                str(returncode) + "). Missing piece: UI Automation / "
                "PowerShell.")
    return ""

def capture_blocked_message(uia_err, uia_code, ocr_err, ocr_code):
    """Both readers failed: name both missing pieces, never fake it."""
    parts = [m for m in (uia_blocked_message(uia_err, uia_code),
                         ocr_blocked_message(ocr_err, ocr_code)) if m]
    if not parts:
        return ""
    return (" ".join(parts) + " Capture keeps going, waiting for readable text.")


# v1.8 (the user Dec 26 22:09 EST): big Start auto capture button,
# Pause state clearly shown, Talk connected to local Ollama.
AUTO_CAPTURE_LINE = ("Screen, patterns only. Screenshot converted "
                     "to text, image deleted. Words discarded.")
START_AUTO_LABEL = "Start auto capture"
PILL_BLUE = "#dceefb"  # light blue panel
# Exact Öliver splash pose-card colours, o-helper theme.css:
# white card, gold rim, olive-deep label, red silk pressed.
SPLASH_CARD = "#ffffff"
SPLASH_GOLD = "#d4a017"
SPLASH_LABEL = "#14532d"  # green OSO accent
SPLASH_SILK = "#c1272d"
SPLASH_BORDER = "#bfdbfe"
# v1.9 exact Öliver splash (o-helper theme.css, the user 22:12 EST):
# warm paper card, silk band, olive text, dim hint, leaf bubble.
SPLASH_PAPER = "#e8f3ff"    # light blue extension look v2.11
SPLASH_BG = "#dbeafe"       # light blue
SPLASH_TEXT = "#1f2a37"
SPLASH_DIM = "#5b7a99"
SPLASH_OLIVE = "#6b8e23"    # --olive
SPLASH_LEAF = "#8bc34a"     # --leaf
SPLASH_SILK_DEEP = "#8f1d22"
PANEL_W, PANEL_H = 470, 772
# v2.7: main panel shows only Capture Pause Stop (plus header and
# status). Continue, Capture clipboard, Load text file, Save
# verified and Talk: Ask Oliver are rolled up under a triangle,
# hidden by default; the panel is short until the triangle opens.
PANEL_COLLAPSED_H = 356  # header, Capture/Pause/Stop, status with saving path, indicator, triangle
MORE_TRIANGLE_CLOSED = "\u25b6"  # right-pointing triangle, rolled up
MORE_TRIANGLE_OPEN = "\u25bc"    # down-pointing triangle, unrolled
MORE_LABEL = "More"
MORE_ITEMS = ("Continue", "Capture clipboard", "Load text file",
              "Save verified", "Talk: Ask Oliver")
MINIMIZE_LABEL = "\u2013"  # en dash minimize button, back to Oe/taskbar
# Capturing indicator (v2.7): flashing dot, capture count that
# updates on every capture, plain status. No fake percent: auto
# capture has no total, so count plus status tells the truth.
CAPTURE_DOT_ON = "\u25cf"   # filled dot, flashes red while capturing
CAPTURE_DOT_OFF = "\u25cb"  # hollow dot, not capturing
CAPTURE_FLASH_MS = 600

def capture_indicator_line(auto_on, auto_paused, count=0, frames=0,
                           seconds=5):
    """One plain line that clearly tells the person capturing:
    flashing dot, captures count, frames checked count, status."""
    n = int(count or 0)
    word = "capture" if n == 1 else "captures"
    f = int(frames or 0)
    fword = "frame" if f == 1 else "frames"
    if auto_on and not auto_paused:
        return ("\U0001f441 " + CAPTURE_DOT_ON + " CAPTURING, eye open - " + str(n) + " " + word +
                ", " + str(f) + " " + fword + " checked, screen check " +
                str(FRAME_CHECK_FPS) + "/sec, reads only when the "
                "screen changes. Red silk recording.")
    if auto_on and auto_paused:
        return ("\u25e1 " + CAPTURE_DOT_OFF + " PAUSED, eye closed - " + str(n) + " " + word +
                ", " + str(f) + " " + fword +
                " checked. Nothing is being captured.")
    return ("\u25e1 " + CAPTURE_DOT_OFF + " Not capturing, eye closed - " + str(n) + " " + word +
            ", " + str(f) + " " + fword +
            " checked. Press Capture to start.")

# Frame check (v2.7): check the screen up to 10 frames/sec with a
# tiny in-process thumbnail hash, no subprocess, no black window.
# UIA/OCR runs only when the screen actually changed; unchanged
# frames are deduped and never read. Frames are counted.
FRAME_CHECK_FPS = 10
FRAME_CHECK_MS = 1000 // FRAME_CHECK_FPS
FRAME_THUMB_W, FRAME_THUMB_H = 64, 36

def frame_hash(data):
    """Hash of one thumbnail frame, quantized so tiny noise and
    clock digits do not count as a changed screen."""
    if not data:
        return None
    quantized = bytes(b & 0xF0 for b in data)
    return hashlib.sha256(quantized).hexdigest()

def screen_changed(prev_hash, new_hash):
    """True only when this frame differs from the last checked
    frame. First frame counts as changed; unknown never does."""
    if not new_hash:
        return False
    return prev_hash != new_hash

def mask_frame_pixels(data, width, height, rects=()):
    """Zero out thumbnail rectangles (Oliver panel, corner icon,
    taskbar strip) so Oliver's own flashing indicator and the
    clock never trigger a capture of itself. 4 bytes per pixel."""
    buf = bytearray(data or b"")
    stride = int(width) * 4
    def zero(x0, y0, x1, y1):
        x0 = max(0, min(int(width), int(x0)))
        x1 = max(0, min(int(width), int(x1)))
        y0 = max(0, min(int(height), int(y0)))
        y1 = max(0, min(int(height), int(y1)))
        for y in range(y0, y1):
            start = y * stride + x0 * 4
            end = y * stride + x1 * 4
            if start < len(buf):
                buf[start:min(end, len(buf))] = b"\x00" * (
                    min(end, len(buf)) - start)
    for rect in rects or ():
        zero(*rect)
    zero(0, int(height) - 2, int(width), int(height))  # taskbar/clock
    return bytes(buf)


# v2.7 PC bug: black PowerShell UIA/OCR consoles flashing on every
# capture. Every subprocess runs with CREATE_NO_WINDOW on Windows,
# so no black console window ever opens or closes on screen.
CREATE_NO_WINDOW = 0x08000000

def no_window_kwargs(platform=None):
    """subprocess kwargs that hide the console window on Windows.
    Empty elsewhere, where there is no console flash to hide."""
    plat = platform if platform is not None else sys.platform
    if str(plat).startswith("win"):
        return {"creationflags": CREATE_NO_WINDOW}
    return {}

# v2.8: eye documents are .md files. On the user's PC the .md
# default app is Antigravity, a heavy editor, so the eye must
# open them in Notepad directly, never through the Windows
# file association (os.startfile). Plain and fast.
EYE_DOC_NOTEPAD_EXTS = (".md",)
NOTEPAD_EXE = "notepad.exe"

def document_open_command(path, platform=None):
    """Command that opens an eye document, or None to use the
    system default opener. Windows .md always Notepad, so the
    .md association (Antigravity on the user's PC) is bypassed.
    Other Windows files keep the default opener. Elsewhere
    xdg-open, for the sandbox tests."""
    plat = platform if platform is not None else sys.platform
    ext = os.path.splitext(str(path or ""))[1].lower()
    if str(plat).startswith("win"):
        if ext in EYE_DOC_NOTEPAD_EXTS:
            return [NOTEPAD_EXE, str(path)]
        return None
    return ["xdg-open", str(path)]

# v2.8: default save folder on Windows is
# C:\OliverCapture\Documents (the user order), created on first
# save by save_verified. A folder chosen in Settings still
# wins. Capture status says the full path it is saving to.
DEFAULT_SAVE_FOLDER_WINDOWS = r"C:\OliverCapture\Documents"

def default_save_folder(platform=None, fallback=""):
    """Default save folder: C:\\OliverCapture\\Documents on
    Windows, the pack data/docs fallback elsewhere (sandbox)."""
    plat = platform if platform is not None else sys.platform
    if str(plat).startswith("win"):
        return DEFAULT_SAVE_FOLDER_WINDOWS
    return fallback or "."

def resolve_save_folder(settings, platform=None, fallback=""):
    """Full save path: Settings choice if chosen, else default."""
    chosen = str((settings or {}).get("save_folder") or "").strip()
    return full_save_path(chosen or default_save_folder(platform, fallback))

def saving_to_line(folder):
    """Plain capture-status line naming the full save path."""
    return "Saving to " + full_save_path(folder) + "."

CARD_H = 38  # Walk/Talk/Capture cards, not so tall (was 44)
# v2.3: nice rounded buttons, mouse-over hover changes colour,
# version small top right, no heavy text anywhere in the panel.
HOVER_FILL = "#dbeafe"    # light blue on mouse-over
# v2.6: buttons coloured inside with Oeliver colours, warm gold
# tint fill and gold rim, olive label; corners rounded 10
# percent more than v2.5 radius 14. Panel title Oliver Capture.
BUTTON_FILL = "#ffffff"        # white buttons v2.11
BUTTON_FILL_HOVER = "#dbeafe"  # light blue on mouse-over
BUTTON_BORDER = "#93c5fd"      # light blue rim
BUTTON_RADIUS = 17.0           # soft award radius v2.11
PANEL_TITLE = "\u00d6liver Capture"
HOVER_LABEL = "#1d4ed8"   # blue label on mouse-over
HOVER_BORDER = "#16a34a"  # green OSO accent on mouse-over
ROW_HOVER = "#eff6ff"     # pale blue row on mouse-over
ROW_WHITE = "#ffffff"     # rows white by default v2.11
ROW_BOX_OFF = "#cbd5e1"   # unticked box quiet grey-blue
EXT_BLUE = "#2563eb"
OSO_GREEN = "#16a34a"
HOVER_SURE = {
 "all": "Are you sure you want to capture everything below?",
 "patterns": "Are you sure you want to capture just your patterns?",
 "context": "Are you sure you want to capture context?",
 "content": "Are you sure you want to capture content exact words?",
 "consent": "Are you sure? You consent to saving exact words.",
 "tenth": "Are you sure you want to keep every tenth JPG?",
}
BELOW_H = 300             # everything below status unrolls to this
CHECK_ON = "\u2611"      # ticked box
CHECK_OFF = "\u2610"     # unticked box
CONSENT_REQUIRED_LINE = ("Tick I consent above first, then press "
                         "Continue or Capture. Capture did not start.")

def hover_fill(base_fill):
    """Mouse-over colour for a rounded button, always a change."""
    if base_fill == SPLASH_SILK:
        return SPLASH_SILK_DEEP
    if base_fill == "#eab308":
        return "#facc15"
    if base_fill == BUTTON_FILL:
        return BUTTON_FILL_HOVER
    return HOVER_FILL

def capture_gate(patterns, context, content, consent):
    """Capture acts like Continue: a ticked row plus the I consent
    box above it are required before capture launches. Returns ""
    when capture may start, else the plain line to show."""
    if not (patterns or context or content):
        return TICK_ONE_LINE
    if not consent:
        return CONSENT_REQUIRED_LINE
    return ""

OE_HEADER_PT = 13  # Ö a lot smaller in panel header
BOTTOM_LINE = ("Capture: screen, patterns only. Image and words "
               "discarded. UIA first, OCR fallback. Red silk recording, blue not. "
               "Engine underneath, always on. Heuristic, not trained.")
# v2.0 (the user Dec 26 22:13 EST): cards Walk / Content / Context,
# splash look. Clicking Walk unrolls All / Just your patterns /
# Continue, exactly like the Oeliver library Walk window.
CARD_LABELS = ("Walk", "Content", "Context")
CARD_HINTS = {"walk": "your patterns", "content": "exact words",
              "context": "decisions, reason"}
WALK_UNROLL = (("All", "everything below"),
               ("Just your patterns", "words discarded"))
CONTINUE_LABEL = "Continue"
TICK_ONE_LINE = ("Tick at least one box: All, Just your patterns, "
                 "Context, or Content.")
def all_ticked(patterns, context, content):
    return bool(patterns and context and content)

def auto_state(auto_on, auto_paused):
    """One clear state word: OFF, ON, or PAUSED. Never unclear."""
    if not auto_on:
        return "OFF"
    return "PAUSED" if auto_paused else "ON"

def auto_start_label(auto_on, auto_paused):
    st = auto_state(auto_on, auto_paused)
    if st == "OFF":
        return START_AUTO_LABEL
    if st == "PAUSED":
        return "Auto capture PAUSED"
    return "Auto capture is ON"

def auto_status_line(auto_on, auto_paused, count=0, folder=None):
    st = auto_state(auto_on, auto_paused)
    if st == "OFF":
        line = ("Auto capture OFF. Press Capture to turn it on. "
                "Screen, patterns only. Image deleted, words discarded.")
    elif st == "PAUSED":
        line = ("Auto capture PAUSED. Nothing is being captured. "
                "Press Resume to continue, or Stop to turn it off.")
    else:
        line = ("Auto capturing. UIA first, OCR fallback. Screenshot "
                "converted to text, image deleted. Patterns only, "
                "words discarded. Pause or Stop any time.")
    if folder:
        line += " " + saving_to_line(folder)
    return line

# Talk: local Ollama model oliver-next on this computer only.
OLLAMA_URL = "http://127.0.0.1:11434/api/generate"
OLLAMA_MODEL = "oliver-next"
OLLAMA_NOT_RUNNING = ("Oliver local model not running. Start Ollama with "
                      "oliver-next, then press Ask Oliver again. Your note "
                      "can still Save verified as context, local.")
TALK_LINE = ("Talk: type a note, press Ask Oliver. Save verified keeps "
             "it as context. Local only.")

class OllamaNotRunning(Exception):
    pass

def ollama_payload(note, model=None):
    return {"model": model or OLLAMA_MODEL, "prompt": (note or "").strip(),
            "stream": False}

def parse_ollama_answer(data):
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8", "replace")
    if isinstance(data, str):
        data = json.loads(data)
    answer = (data or {}).get("response", "").strip()
    if not answer:
        raise OllamaNotRunning(OLLAMA_NOT_RUNNING)
    return answer

def ask_local_oliver(note, timeout=120, opener=None, model=None):
    """Send the Talk note to local Ollama oliver-next, return its answer.
    Raises OllamaNotRunning with a plain line when it is not running.
    Nothing leaves this computer: 127.0.0.1 only."""
    if not note or not note.strip():
        raise ValueError("Type a note first, then press Ask Oliver.")
    req = urllib.request.Request(
        OLLAMA_URL, data=json.dumps(ollama_payload(note, model)).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            return parse_ollama_answer(resp.read())
    except OllamaNotRunning:
        raise
    except Exception:
        raise OllamaNotRunning(OLLAMA_NOT_RUNNING)


# v2.0 settings (the user Dec 26 22:14 EST): gear icon like library,
# choose save folder, choose engine local Ollama model. Components
# in library order, matching o-helper GEAR_LABELS.
SETTINGS_COMPONENTS = ("Memory book \u2014 in the back", "Patterns",
                       "Pattern \u2014 one file, content never saved",
                       "Pairs", "Engine \u2014 in the back")
ENGINE_MODELS = ("oliver-next", "oliver-chunk04", "qwen2.5:7b",
                 "qwen2.5:latest", "llama3.1:latest")
DEFAULT_SETTINGS = {"save_folder": "", "engine_model": OLLAMA_MODEL,
                    "capture_mode": "text_only", "capture_seconds": "5",
                    "never_capture": "", "panel_x": "", "panel_y": "",
                    "icon_x": "", "icon_y": "", "first_open_done": ""}
# Settings checkboxes (the user Dec 26 22:22 EST): default ticked
# Capture text only; unticked Save images PNG as well as text.
CAPTURE_TEXT_ONLY_LABEL = "Capture text only, images converted to text deleted"
SAVE_IMAGES_LABEL = "Save every tenth image JPG as well as text"
# v2.10 (the user Dec 26 23:00 EST): JPG medium-low quality, enough
# for OCR. Every capture scanned; keep every tenth JPG, scan and
# delete the other nine. Circled ? beside Capture explains size.
JPG_QUALITY = 68
KEEP_EVERY_NTH = 10
CAPTURE_HELP_LABEL = "?"
CAPTURE_HELP_TEXT = ("Capture checks the screen and reads only when it "
    "changed. Saving every image would take about 400-500 MB an "
    "hour. Oliver keeps every tenth JPG only, about 40-50 MB an "
    "hour kept. The other nine are scanned and deleted. Text only "
    "is a few MB an hour, images deleted after scan.")
def keep_image_this_capture(capture_number):
    """True only for capture 10, 20, 30... Bad number: False."""
    try:
        n = int(capture_number)
    except Exception:
        return False
    return n > 0 and n % KEEP_EVERY_NTH == 0
SAVE_IMAGES_TINY = ("JPG about 150-350 KB each. Every tenth kept, "
                    "about 40-50 MB an hour. Nine scanned, deleted.")
CAPTURE_MODES = ("text_only", "save_images")
OLLAMA_TAGS_URL = "http://127.0.0.1:11434/api/tags"

def load_settings(path):
    """Saved settings, defaults filled. Missing/broken file: defaults."""
    out = dict(DEFAULT_SETTINGS)
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k in DEFAULT_SETTINGS:
                if isinstance(data.get(k), str) and data[k].strip():
                    out[k] = data[k].strip()
    except Exception:
        pass
    return out

def save_settings_verified(path, settings):
    """Write settings, fsync, read back, compare. Verified or raises."""
    clean = {k: str(settings.get(k, "") or "").strip()
             for k in DEFAULT_SETTINGS}
    if not clean["engine_model"]:
        clean["engine_model"] = OLLAMA_MODEL
    if clean["capture_mode"] not in CAPTURE_MODES:
        clean["capture_mode"] = "text_only"
    if clean["capture_seconds"] not in [str(n) for n in CAPTURE_SECONDS_CHOICES]:
        clean["capture_seconds"] = "5"
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    data = json.dumps(clean, ensure_ascii=False, indent=2).encode("utf-8")
    with open(path, "wb") as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    with open(path, "rb") as f:
        back = f.read()
    if hashlib.sha256(back).hexdigest() != hashlib.sha256(data).hexdigest():
        raise IOError("Settings save read-back did not match. Not saved.")
    if load_settings(path) != clean:
        raise IOError("Settings read back different. Not saved.")
    return clean


# v2.2 settings (the user Dec 26 22:23 EST): capture every seconds
# choice, Start with Windows, Never capture these apps, Delete.
# Settings shows the full save path where it is saving.
CAPTURE_SECONDS_CHOICES = (2, 5, 10, 30, 60)
CAPTURE_EVERY_LABEL = "Capture every"
NEVER_CAPTURE_LABEL = "Never capture these apps"
NEVER_CAPTURE_TINY = ("One app per line, or commas. Example: bank, "
                      "password. Matching window titles are skipped, "
                      "nothing saved.")
DELETE_LABEL = "Delete saved Oliver documents"
DELETE_SCOPES = ("session", "today", "everything")
DELETE_SCOPE_LABELS = {
    "session": "This session only",
    "today": "Today only",
    "everything": "Everything Oliver saved here",
}
SAVED_KINDS = ("patterns", "context", "content")

def capture_seconds(settings):
    """Chosen capture interval, validated. Bad value: 5 seconds."""
    try:
        n = int(str((settings or {}).get("capture_seconds", "5")).strip())
    except Exception:
        return 5
    return n if n in CAPTURE_SECONDS_CHOICES else 5

def capture_poll_ms(settings):
    return capture_seconds(settings) * 1000

def parse_never_list(text):
    """Never-capture app names, one per line or commas, lower case."""
    parts = re.split(r"[,\n;]+", text or "")
    out = []
    for part in parts:
        name = part.strip().lower()
        if name and name not in out:
            out.append(name)
    return out

def never_capture_match(window_title, never_text):
    """Matched never-capture name in the window title, or None."""
    title = (window_title or "").lower()
    if not title:
        return None
    for name in parse_never_list(never_text):
        if name in title:
            return name
    return None

def full_save_path(folder):
    """Full path where Oliver is saving, shown in Settings and
    in the capture status. A Windows drive path stays exactly
    as written, even when checked from the sandbox."""
    text = str(folder or ".").strip() or "."
    if re.match(r"^[A-Za-z]:[\\/]", text):
        return text
    return os.path.abspath(text)

def saved_files(folder):
    """Oliver saved files in the save folder: pattern/context/
    content documents plus saved JPG images (old PNG too). Other user files in
    the folder are never listed, never deleted."""
    out = []
    if not folder or not os.path.isdir(folder):
        return out
    for name in sorted(os.listdir(folder)):
        path = os.path.join(folder, name)
        if os.path.isfile(path) and name.endswith(".md") and \
                any(name.startswith(k + "-") for k in SAVED_KINDS):
            out.append(path)
    images = os.path.join(folder, "images")
    if os.path.isdir(images):
        for name in sorted(os.listdir(images)):
            path = os.path.join(images, name)
            if os.path.isfile(path) and name.lower().endswith((".jpg", ".jpeg", ".png")):
                out.append(path)
    return out

def delete_candidates(folder, scope, session_start=None, now=None):
    """Files a delete scope would remove. Scope is checked, never
    guessed: session = saved since Oliver started, today = saved
    today, everything = all Oliver saved files in the folder."""
    if scope not in DELETE_SCOPES:
        raise ValueError("Unknown delete scope: " + str(scope))
    files = saved_files(folder)
    if scope == "everything":
        return files
    if scope == "session":
        start = float(session_start or 0)
        return [f for f in files if os.path.getmtime(f) >= start]
    day = (now or datetime.datetime.now()).date()
    return [f for f in files
            if datetime.datetime.fromtimestamp(os.path.getmtime(f)).date() == day]

def delete_saved(folder, scope, session_start=None, now=None):
    """Delete only the chosen scope. Returns (deleted, failed).
    Called only after the warning popup scope choice, never silent."""
    deleted, failed = [], []
    for path in delete_candidates(folder, scope, session_start, now):
        try:
            os.remove(path)
            deleted.append(path)
        except Exception:
            failed.append(path)
    return deleted, failed

def delete_warning(scope, folder, count):
    """Plain warning popup text: scope, count, full path, no undo."""
    label = DELETE_SCOPE_LABELS.get(scope, scope)
    return ("Warning: delete " + label.lower() + "?\n\n" +
            str(count) + " Oliver saved file" +
            ("s" if count != 1 else "") + " in:\n" +
            full_save_path(folder) +
            "\n\nThis cannot be undone. Cancel is safe, "
            "nothing is deleted.")


# Floating panel + icon (the user Dec 26 22:24 EST): panel always on
# top, movable, drag by header, position remembered. Icon floating
# movable too, position remembered.
def parse_position(settings, x_key, y_key):
    """Remembered (x, y) or None. Bad/missing values: None."""
    try:
        x = int(str((settings or {}).get(x_key, "")).strip())
        y = int(str((settings or {}).get(y_key, "")).strip())
    except Exception:
        return None
    return (x, y)

def clamp_position(x, y, width, height, screen_w, screen_h):
    """Keep a floating window reachable on screen."""
    x = max(0, min(int(x), max(0, int(screen_w) - int(width))))
    y = max(0, min(int(y), max(0, int(screen_h) - 40)))
    return (x, y)

def position_settings(settings, x_key, y_key, x, y):
    out = dict(settings or {})
    out[x_key] = str(int(x)); out[y_key] = str(int(y))
    return out

def parse_ollama_models(data):
    if isinstance(data, (bytes, bytearray)):
        data = data.decode("utf-8", "replace")
    if isinstance(data, str):
        data = json.loads(data)
    names = []
    for m in (data or {}).get("models", []):
        name = (m or {}).get("name", "").strip()
        if name and name not in names:
            names.append(name)
    return names

def list_local_ollama_models(timeout=5, opener=None):
    """Models actually in local Ollama. Not running: empty list,
    caller shows presets and says so plainly, never fakes."""
    req = urllib.request.Request(OLLAMA_TAGS_URL, method="GET")
    open_fn = opener or urllib.request.urlopen
    try:
        with open_fn(req, timeout=timeout) as resp:
            return parse_ollama_models(resp.read())
    except Exception:
        return []


CAPTURE_OUTLINE = "#c1272d"  # red line around Capture, always
CAPTURE_OUTLINE_WIDTH = 3

def resolve_capture(uia_text, ocr_text, ocr_code, ocr_err=""):
    """OCR exit 1 must not stop capture. If UIA gave any text,
    save that UIA text and keep capturing. If both gave nothing,
    keep capturing and wait, count stays honest, nothing faked."""
    if not ocr_code and (ocr_text or "").strip():
        return ocr_text, "OCR", "", ""
    if (uia_text or "").strip():
        note = ("Windows OCR did not run (exit " + str(ocr_code) +
                "), missing OCR piece. Saved UIA text instead, "
                "capture keeps going.")
        return uia_text, "UIA", note, ""
    return "", "UIA", ("No readable text yet, OCR exit " +
            str(ocr_code) + ". Capture keeps going, waiting."), ""
