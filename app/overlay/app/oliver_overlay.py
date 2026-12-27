"""Oliver Overlay v2.12.0 - standalone Windows overlay, Python stdlib only.
Golden \u00d6 on silk in a circle, exact uploaded image, always-on-top
and apps, 25 percent bigger than v1.2 so it is easy to grab and click.
Click button opens panel. X closes panel back to the button. Auto capture OFF by default,
patterns only, words discarded, warning plus consent before it starts.
No keylogging. Auto capture: Windows UI Automation reads the active
window text directly first, fast, no picture. Screen capture + OCR
fallback only when UIA gives too little. Patterns only by default,
image and exact words discarded, red silk while recording. Status names
UIA or OCR and capture time in ms.
Autostart changes only when the user ticks the box in the panel.
Big Start auto capture button, Pause state clearly shown pressed.
Talk sends the note to local Ollama oliver-next on 127.0.0.1 and
shows the answer inside Talk; not running says so plainly.
v2.0: cards Walk / Content / Context, splash look. Clicking Walk
unrolls All / Just your patterns / Continue, exactly like the
Oeliver library Walk window. Capture start button at the bottom
with Pause and X. Talk stays accessible: Talk: Ask Oliver.
v2.1: icon in a circle from the exact uploaded image, golden Oe
on flowing silk inside the circle, checker removed. Recording
silk RED, not recording silk BLUE, golden Oe stays gold both.
v2.2: Settings adds only capture every seconds choice, Start with
Windows, Never capture these apps list, Delete button. Delete
warning popup asks scope this session only / today only /
everything, cannot undo, cancel safe. Settings shows full save
path where saving. Panel floating always on top, movable, drag
by header, position remembered. Icon floating movable, position
remembered.
v2.3: Oe icon and panel draggable movable floating. All buttons
nice rounded like the Oeliver interface, mouse-over hover changes
colour. Version small in the top right corner, no heavy text
anywhere. Whole checkbox rows clickable (consent, content and
context boxes did not flip on PC in v2.2): click anywhere on the
row to tick or untick, eye still opens the document. Consent box
sits above Continue and Capture and is required: Capture acts
like Continue and launches capture only with a ticked row plus
consent. Capture Pause Stop rounded row, status line, everything
below unrolls. Start with Windows checkbox only controls it.
All popups modal, topmost, lifted and focused above the panel;
the panel never rises above a popup. Exact icon: black circle,
gold Oe, red silk sides not cut off, same small size, idle 55
percent opacity, mouse over solid, double-click opens panel,
drag moves, recording red silk, idle blue silk.
v2.4: Oliver appears on the Windows taskbar with the Oe icon.
Click the taskbar button and the panel comes to the front.
Right-click the taskbar button and choose Close window to close
Oliver fully. Floating Oe top corner and everything else kept.
v2.5: Taskbar Oe single click once opens the panel. Corner Oe
double-click opens the panel. All settings are inside the
settings gear only, nothing settings-like on the main panel.
Gear drawn with thinner lines. X to close the panel sits to
the right of the gear, in the top right corner.
v2.6: Floating Oe default very top LEFT corner, the other
corner, because the close icon sits in the top right corner.
Dragged position still remembered. Panel title says Oliver
Capture. Panel floating movable: drag anywhere on the header
(title, version, gaps, silk band, panel border) moves it.
Button corners rounded 10 percent more. Buttons coloured
inside with Oeliver colours, warm gold tint and gold rim.
v2.7: Main panel only Capture Pause Stop visible, plus header
and status. Continue, Capture clipboard, Load text file, Save
verified and Talk: Ask Oliver are rolled up under a triangle
expand/collapse, hidden by default; panel stays short until
the triangle opens it. Pressing Capture without consent opens
the triangle so the I consent box can be ticked. Minimize
button in the header minimizes the open panel back to the
corner Oe and taskbar, capture keeps running. Capturing indicator on the main
panel: flashing red dot, capture count updates on every
capture, plain CAPTURING status, red silk recording. Screen
check up to 10 frames/sec, tiny in-process thumbnail hash, no
subprocess; UIA/OCR only when the screen changed, unchanged
frames deduped, frames counted on the indicator. When the
program/window changes, the capture document gets a marker:
opened new program called X, window title, time. PC bug fixed:
black PowerShell UIA/OCR console windows flashing on every
capture; every subprocess now runs hidden, CREATE_NO_WINDOW,
no black flash ever.
v2.12: little Oe close fixed, no white square. Window alpha
removed (it broke transparent corners on Windows); idle dim
baked into dim icon files, hard alpha edge, hover solid exact.
Close Oliver always quits: stay-on-top timer cannot bring it
back, hover name hidden, all windows destroyed, process ends.
v2.11: light blue extension look, white rows/buttons, green OSO accent, hover are-you-sure beside row, little Oe always on top of panel.
v2.10: tenth row visible main panel, Capture red outline always, OCR fail saves UIA keeps going.
v2.9: Saved images are JPG quality 68, every tenth kept, nine
scanned and deleted. Circled ? beside Capture: saving every
image about 400-500 MB an hour, tenth kept about 40-50 MB.
v2.8: Eye documents (.md) open in Notepad by default, not
Antigravity. The eye launches notepad.exe directly and
bypasses the Windows .md file association. Default save
folder C:\\OliverCapture\\Documents; capture status says
Saving to that full path. Settings choice still wins.
"""
import math, os, subprocess, sys, threading, time, tkinter as tk
from tkinter import filedialog, messagebox
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import core, engine_core

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "data", "docs")
SETTINGS_PATH = os.path.join(ROOT, "data", "settings.json")
GOLD, BLUE, INK = core.SPLASH_GOLD, core.SPLASH_PAPER, core.SPLASH_TEXT

class Oliver:
    def __init__(self):
        # Engine underneath always. Startup fails loud if the SPION
        # plain condenser is missing, broken, or switched off.
        try:
            engine_core.startup_check()
        except engine_core.EngineBlocked as e:
            root = tk.Tk(); root.withdraw()
            messagebox.showerror("Oliver Engine BLOCKED", str(e))
            print(str(e))
            raise SystemExit(1)
        self.root = tk.Tk()
        self.root.title("Oliver")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self._closing = False
        try:
            self.root.attributes("-transparentcolor",
                                 core.TRANSPARENT_COLOR)
            bg = core.TRANSPARENT_COLOR
        except tk.TclError:
            bg = BLUE
        # No border, no focus ring: nothing square around the Oe.
        self.root.configure(bg=bg, bd=0, highlightthickness=0,
                            takefocus=0)
        self.settings = core.load_settings(SETTINGS_PATH)
        icon_pos = core.parse_position(self.settings, "icon_x", "icon_y")
        if icon_pos:
            ix, iy = core.clamp_position(
                icon_pos[0], icon_pos[1], core.RING_SIZE, core.RING_SIZE,
                self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        else:
            # Very top LEFT corner by default (v2.6).
            ix, iy = core.default_icon_position(
                self.root.winfo_screenwidth(),
                self.root.winfo_screenheight())
        self.root.geometry(f"{core.RING_SIZE}x{core.RING_SIZE}+{ix}+{iy}")
        c = tk.Canvas(self.root, width=core.RING_SIZE, height=core.RING_SIZE,
                      bg=bg, bd=0, highlightthickness=0, takefocus=0)
        c.pack()
        # Round icon, exact image: golden Oe on silk inside a
        # circle. Blue silk not recording, red silk recording.
        # Whole circle clickable and draggable. Drawn fallback
        # disc underneath if the image file is missing.
        m = core.RING_SIZE
        self.ring = c.create_oval(1, 1, m - 1, m - 1,
                                  fill=core.ICON_SILK_BLUE,
                                  outline=core.ICON_GOLD, width=2)
        self.ring_text = c.create_text(m // 2, m // 2 + 1,
                                       text=core.BUTTON_TEXT,
                                       fill=core.ICON_GOLD,
                                       font=(core.FONT_FAMILY, 15))
        self._icon_images = {}
        for state, fname in list(core.ICON_FILES.items()) + \
                [(s + "-dim", f) for s, f in core.ICON_FILES_DIM.items()]:
            path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "assets", fname)
            try:
                img = tk.PhotoImage(file=path)
                self._icon_images[state] = img.subsample(3, 3)  # 120 -> 40
            except tk.TclError:
                pass
        self.ring_image = None
        if "blue-dim" in self._icon_images or "blue" in self._icon_images:
            self.ring_image = c.create_image(
                m // 2, m // 2,
                image=self._icon_images.get("blue-dim",
                                            self._icon_images["blue"]))
        self._drag = None; self._moved = False
        self._icon_hover = False
        self._bind_corner_icon((self.root, c))
        self._icon_alpha(False)
        # First run only: golden rim 2px pulsates until the first
        # double-click opens the panel, then never again, saved.
        # Windows start shows only this little Oe, no big panel.
        self.canvas = c
        self._pulse_id = None
        self._pulse_rim = None
        if core.first_run_pulse(self.settings):
            self._pulse_rim = c.create_oval(
                1, 1, m - 1, m - 1, outline=core.ICON_GOLD,
                width=core.PULSE_RIM_WIDTH)
            self._pulse_step(False)
        self.ring_menu = tk.Menu(self.root, tearoff=0)
        self.ring_menu.add_command(label="Open Oliver", command=self.open_panel)
        self.ring_menu.add_separator()
        self.ring_menu.add_command(label="Close Oliver", command=self.close_oliver)
        for w in (self.root, c):
            w.bind("<Button-3>", self._ring_menu)
        self.panel = None
        self.settings_win = None
        self._popups = []  # popups stay above the panel, always
        self.mode = "walk"
        self.saved = {}
        self.auto_on = False; self.auto_paused = False
        self.auto_count = 0; self._capture_seq = 0; self._last_hash = None; self._capture_busy = False
        self.frames_checked = 0; self.frames_changed = 0
        self._last_window_key = None
        self._last_frame_hash = None; self._last_fallback_at = 0
        self.session_start = time.time()  # delete scope: this session only
        self.taskbar = None
        self._make_taskbar()
        self.root.after(700, self._stay_top)
        self.root.mainloop()

    def _bind_corner_icon(self, widgets):
        # Corner Oe: double-click opens the panel, drag moves it.
        # A single click does not open it.
        for w in widgets:
            w.bind("<ButtonPress-1>", self._press)
            w.bind("<B1-Motion>", self._move)
            w.bind("<ButtonRelease-1>", self._release)
            w.bind("<Double-Button-1>", self._corner_double_click)
            # Idle 55 percent opacity, mouse over 100 percent solid.
            w.bind("<Enter>", lambda e: (self._icon_alpha(True), self._icon_tip_show()))
            w.bind("<Leave>", lambda e: (self._icon_alpha(False), self._icon_tip_hide()))

    def _icon_tip_show(self):
        # Hover name below the little Oe, far enough not to cover it.
        self._icon_tip_hide()
        tip = tk.Toplevel(self.root); self._icon_tip = tip
        tip.overrideredirect(True); tip.attributes("-topmost", True)
        tk.Label(tip, text=core.PANEL_TITLE, bg="white", fg=core.EXT_BLUE,
                 bd=1, relief="solid", padx=8, pady=3,
                 font=(core.FONT_FAMILY, 9)).pack()
        tip.update_idletasks()
        x = self.root.winfo_x() + core.RING_SIZE // 2 - tip.winfo_reqwidth() // 2
        y = self.root.winfo_y() + core.RING_SIZE + 18  # 18px below, no cover
        x = max(0, min(x, tip.winfo_screenwidth() - tip.winfo_reqwidth()))
        if y + tip.winfo_reqheight() > tip.winfo_screenheight():
            y = self.root.winfo_y() - tip.winfo_reqheight() - 18
        tip.geometry(f"+{x}+{y}"); tip.lift()

    def _icon_tip_hide(self):
        tip = getattr(self, "_icon_tip", None)
        if tip is not None:
            try: tip.destroy()
            except tk.TclError: pass
            self._icon_tip = None

    def _corner_double_click(self, e=None):
        self.open_panel()
        return "break"

    def _make_taskbar(self):
        """Windows taskbar button with the Oe icon.

        The floating Oe and the panel are borderless, so Windows
        keeps them off the taskbar. This small normal window is
        the taskbar button: it starts minimized, so no stray
        window shows. A single click once on the taskbar Oe
        restores it, which opens/brings the panel to the front,
        then it minimizes itself again. No double-click needed
        on the taskbar. Right-click on the taskbar,
        Close window, closes Oliver fully.
        """
        try:
            if sys.platform == "win32":
                import ctypes
                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                    "Oliver.Overlay")
        except Exception:
            pass  # taskbar grouping hint only, never blocks Oliver
        try:
            tb = tk.Toplevel(self.root)
            self.taskbar = tb
            tb.title(core.TASKBAR_TITLE)
            ico = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "assets", core.TASKBAR_ICON)
            try:
                tb.iconbitmap(ico)
            except tk.TclError:
                try:
                    tb.iconphoto(True, *[
                        tk.PhotoImage(file=os.path.join(
                            os.path.dirname(os.path.abspath(__file__)),
                            "assets", core.ICON_FILES["red"]))])
                except tk.TclError:
                    pass
            tb.geometry("1x1+0+0")
            tb.protocol("WM_DELETE_WINDOW", self.close_oliver)
            self._taskbar_ready = False
            tb.bind("<Map>", self._taskbar_clicked)
            tb.update_idletasks()
            tb.iconify()  # on the taskbar, no window on screen
            # Only real taskbar clicks after startup open the
            # panel; the first map at birth must not.
            tb.after(600, lambda: setattr(self, "_taskbar_ready", True))
        except tk.TclError:
            self.taskbar = None

    def _taskbar_clicked(self, e=None):
        # Single click once on the taskbar Oe restored the button
        # window: bring the
        # panel to the front, then minimize the button again so
        # only the panel and the floating Oe show.
        if not getattr(self, "_taskbar_ready", False):
            return
        if getattr(self, "_taskbar_busy", False):
            return
        self._taskbar_busy = True
        try:
            self.open_panel()
        finally:
            def again():
                self._taskbar_busy = False
                try:
                    if self.taskbar and self.taskbar.winfo_exists():
                        self.taskbar.iconify()
                except tk.TclError:
                    pass
            self.root.after(60, again)

    def docs_dir(self):
        # Chosen save folder in Settings wins. Default on
        # Windows: C:\OliverCapture\Documents.
        return core.resolve_save_folder(self.settings, sys.platform, DOCS)

    def _icon_on_top(self):
        # Little Oe always on top of the panel (the user v2.11).
        # Never bring it back once Close Oliver started (v2.12).
        if getattr(self, "_closing", False):
            return
        try:
            self.root.attributes("-topmost", True)
            self.root.deiconify()
            if self.panel and self.panel.winfo_exists():
                self.root.lift(self.panel)
            else:
                self.root.lift()
        except tk.TclError:
            pass

    def _stay_top(self):
        if getattr(self, "_closing", False):
            return  # closing: do not resurrect, do not reschedule
        try:
            self.root.attributes("-topmost", True)
        except tk.TclError:
            return
        alive = [w for w in getattr(self, "_popups", [])
                 if w.winfo_exists()]
        self._popups = alive
        if self.panel and self.panel.winfo_exists():
            self.panel.attributes("-topmost", True)
            # A popup is never behind the panel: lift every popup
            # above the panel again, panel does not rise over it.
            for w in alive:
                w.attributes("-topmost", True)
                w.lift(self.panel)
        self._icon_on_top()  # little Oe above panel, popups above all
        for w in alive:
            try: w.lift()
            except tk.TclError: pass
        self.root.after(700, self._stay_top)

    def _popup_front(self, win, modal=True):
        """Popup modal, topmost, lifted and focused above panel."""
        if win not in self._popups:
            self._popups.append(win)
        win.deiconify()
        win.attributes("-topmost", True)
        if self.panel and self.panel.winfo_exists():
            win.lift(self.panel)
        else:
            win.lift()
        win.focus_force()
        if modal:
            try:
                win.grab_set()
            except tk.TclError:
                pass
        win.after(50, lambda: win.winfo_exists() and win.lift(
            self.panel if self.panel and self.panel.winfo_exists()
            else None))
        return win

    def _message(self, kind, title, text):
        """Message popup in front: panel topmost off while it shows."""
        panel = self.panel if self.panel and \
            self.panel.winfo_exists() else None
        if panel:
            panel.attributes("-topmost", False)
        try:
            fn = {"warning": messagebox.showwarning,
                  "error": messagebox.showerror,
                  "info": messagebox.showinfo}[kind]
            return fn(title, text, parent=panel or self.root)
        finally:
            if panel and panel.winfo_exists():
                panel.attributes("-topmost", True)
                panel.lift()

    def _dialog_front(self, fn, **kw):
        """File/folder picker in front of the panel, never behind."""
        panel = self.panel if self.panel and \
            self.panel.winfo_exists() else None
        if panel:
            panel.attributes("-topmost", False)
        try:
            return fn(parent=panel or self.root, **kw)
        finally:
            if panel and panel.winfo_exists():
                panel.attributes("-topmost", True)
                panel.lift()

    def _press(self, e):
        self._icon_tip_hide()
        self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())
        self._moved = False

    def _move(self, e):
        if self._drag:
            x, y = e.x_root - self._drag[0], e.y_root - self._drag[1]
            if abs(x - self.root.winfo_x()) + abs(y - self.root.winfo_y()) > 4:
                self._moved = True
            self.root.geometry(f"+{x}+{y}")

    def _icon_alpha(self, hover):
        # Idle dim look / hover solid, by swapping the icon image.
        # Never window -alpha: on Windows it breaks the colour-key
        # transparent corners and leaves a white square (v2.12).
        self._icon_hover = hover
        try:
            self.root.attributes("-alpha", 1.0)
        except tk.TclError:
            pass
        self._set_button_colour()

    def _release(self, e):
        if self._moved:
            # Icon floating movable, position remembered. A plain
            # click does not open; double-click opens the panel.
            self._remember_position("icon_x", "icon_y",
                                    self.root.winfo_x(), self.root.winfo_y())
        self._drag = None

    def _remember_position(self, x_key, y_key, x, y):
        try:
            self.settings = core.save_settings_verified(
                SETTINGS_PATH,
                core.position_settings(self.settings, x_key, y_key, x, y))
        except Exception:
            pass  # position memory never blocks Oliver

    def _pulse_step(self, bright):
        if not getattr(self, "_pulse_rim", None):
            return
        try:
            self.canvas.itemconfigure(
                self._pulse_rim,
                outline="#ffe9a3" if bright else core.ICON_GOLD,
                width=core.PULSE_RIM_WIDTH)
        except tk.TclError:
            return
        self._pulse_id = self.root.after(
            core.PULSE_MS, lambda: self._pulse_step(not bright))

    def _stop_pulse_saved(self):
        # First panel open ends the pulse forever, saved verified.
        if getattr(self, "_pulse_id", None):
            try:
                self.root.after_cancel(self._pulse_id)
            except tk.TclError:
                pass
            self._pulse_id = None
        if getattr(self, "_pulse_rim", None):
            try:
                self.canvas.delete(self._pulse_rim)
            except tk.TclError:
                pass
            self._pulse_rim = None
        if core.first_run_pulse(self.settings):
            try:
                self.settings["first_open_done"] = "1"
                self.settings = core.save_settings_verified(
                    SETTINGS_PATH, self.settings)
            except Exception:
                pass  # pulse stop never blocks opening Oliver

    def open_panel(self):
        self._icon_tip_hide()
        self._stop_pulse_saved()
        if self.panel and self.panel.winfo_exists():
            # Minimized panel comes back from the Oe/taskbar.
            self.panel.deiconify()
            self.panel.lift(); self.panel.focus_force(); self._icon_on_top(); return
        p = tk.Toplevel(self.root)
        self.panel = p
        p.title(core.PANEL_TITLE + " v" + core.VERSION)
        p.overrideredirect(True)
        p.attributes("-topmost", True)
        try:
            p.attributes("-transparentcolor", core.TRANSPARENT_COLOR)
            p.configure(bg=core.TRANSPARENT_COLOR)
        except tk.TclError:
            p.configure(bg=BLUE)
        # v2.7: short main panel, only Capture Pause Stop show.
        # The triangle unrolls the rest and the panel grows.
        W, H = core.PANEL_W, core.PANEL_COLLAPSED_H
        # Floating panel, position remembered, clamped on screen.
        panel_pos = core.parse_position(self.settings, "panel_x", "panel_y")
        if panel_pos:
            px, py = core.clamp_position(
                panel_pos[0], panel_pos[1], W, H,
                p.winfo_screenwidth(), p.winfo_screenheight())
        else:
            px = min(self.root.winfo_x() + 42, p.winfo_screenwidth() - W - 10)
            px, py = max(px, 0), self.root.winfo_y()
        p.geometry(f"{W}x{H}+{px}+{py}")
        bgc = tk.Canvas(p, width=W, height=H, bg="magenta",
                        highlightthickness=0, bd=0)
        bgc.place(x=0, y=0)
        inner = tk.Frame(p, bg=BLUE); inner.place(x=10, y=16, width=W-20, height=H-24)
        self.panel_bg, self.panel_inner = bgc, inner
        self._draw_panel_bg(W, H)
        p = inner  # all widgets pack into rounded inner frame
        head = tk.Frame(p, bg=BLUE, cursor="fleur")
        head.pack(fill="x", padx=(8, 0), pady=6)
        title = tk.Label(head, text=core.PANEL_TITLE, bg=BLUE,
                 fg=core.SPLASH_LABEL, cursor="fleur",
                 font=(core.FONT_FAMILY, core.OE_HEADER_PT))
        title.pack(side="left")
        self.head_frame, self.title_label = head, title
        # Top right, one row: version small, Close Oliver, gear
        # with thinner lines, then X last in the corner itself.
        # X closes the panel only, back to the corner Oe.
        right = tk.Frame(head, bg=BLUE); right.pack(side="right")
        self.version_label = tk.Label(
            right, text="v" + core.VERSION, bg=BLUE,
            fg=core.SPLASH_DIM, font=(core.FONT_FAMILY, 7))
        self.version_label.pack(side="left", padx=(0, 4))
        self.close_oliver_btn = self._rounded_button(
            right, "Close Oliver", self.close_oliver, w=96, h=26)
        self.close_oliver_btn.pack(side="left", padx=2)
        self.minimize_btn = self._rounded_button(
            right, core.MINIMIZE_LABEL, self._minimize_panel, w=34, h=26)
        self.minimize_btn.pack(side="left", padx=2)
        self.gear_btn = self._rounded_button(
            right, "", self._open_settings, w=34, h=26, gear=True)
        self.gear_btn.pack(side="left", padx=2)
        self.close_panel_btn = self._rounded_button(
            right, "X", self._close_panel, w=34, h=26)
        self.close_panel_btn.pack(side="left", padx=(2, 0))
        # Drag anywhere on the header: floating panel moves,
        # always on top, position remembered on release. Every
        # header widget except the buttons themselves is bound,
        # plus the silk band, panel border and inner background,
        # so no dead spot on the header (PC drag fix v2.6).
        self._pdrag = None
        self._bind_panel_drag(head)
        self._bind_panel_drag(self.panel_bg, force=True, recurse=False)
        self._bind_panel_drag(self.panel_inner, force=True, recurse=False)
        # v2.0 cards Walk / Content / Context, splash look, same
        # size row. Instead of Talk and Teach: Content and Context.
        self.vars = {k: tk.BooleanVar(value=(k == "patterns"))
                     for k in ("patterns", "context", "content")}
        self.consent = tk.BooleanVar(value=False)
        self.all_var = tk.BooleanVar(value=False)
        self.eyes = {"patterns": [], "context": [], "content": []}
        self._syncing = False
        for k in ("patterns", "context", "content"):
            self.vars[k].trace_add("write", lambda *a, k=k: self._sync_all(k))
        self.consent.trace_add("write", lambda *a: self._sync_consent())
        # v2.7 main panel: only Capture Pause Stop visible, plus
        # header and status. Capture acts like Continue: ticked
        # row plus consent, then launches (triangle opens if the
        # consent box still needs ticking).
        self.auto_var = tk.BooleanVar(value=self.auto_on)
        abtns = tk.Frame(p, bg=BLUE); abtns.pack(fill="x", padx=8, pady=2)
        self.auto_btn = self._rounded_button(
            abtns, "Capture", self._continue, w=126, hint="screen patterns", outline=core.CAPTURE_OUTLINE, outline_width=core.CAPTURE_OUTLINE_WIDTH)
        self.auto_btn.pack(side="left", padx=2)
        self.pause_btn = self._rounded_button(
            abtns, "Pause", self._auto_pause, w=126, hint="hold capture")
        self.pause_btn.pack(side="left", padx=2)
        self.stop_btn = self._rounded_button(
            abtns, "Stop", self._auto_stop, w=126, hint="turn off")
        self.stop_btn.pack(side="left", padx=2)
        # Circled ? beside Capture: size per hour, plain words.
        self.capture_help_btn = self._rounded_button(
            abtns, core.CAPTURE_HELP_LABEL,
            lambda: self.auto_status.configure(
                text=core.CAPTURE_HELP_TEXT), w=34)
        self.capture_help_btn.pack(side="left", padx=2)
        self._tooltip(self.capture_help_btn, core.CAPTURE_HELP_TEXT)
        # v2.10: tenth setting visible on main panel, not hidden in gear.
        self.tenth_var = tk.BooleanVar(value=self.settings.get("capture_mode") == "save_images")
        self.tenth_row = self._check_row(p, self.tenth_var, core.SAVE_IMAGES_LABEL, colour=core.SPLASH_SILK, on_toggle=self._tenth_toggle, sure=core.HOVER_SURE["tenth"])
        self.tenth_row.pack(fill="x", padx=8, pady=2)
        # v2.13: consent row on the MAIN panel, right under the tenth
        # row. It was hidden under the triangle and hard to find.
        # Text first, tenth image optional, consent always visible.
        self.consent_frame = self._check_row(
            p, self.consent, core.CONSENT_LABEL,
            colour=core.ROW_COLORS["content"],
            sure=core.HOVER_SURE["consent"])
        self.consent_frame.pack(fill="x", padx=8, pady=2)
        self.auto_status = tk.Label(p, text=core.auto_status_line(False, False, folder=self.docs_dir()),
                                    bg=BLUE, fg=INK, wraplength=430,
                                    justify="left",
                                    font=(core.FONT_FAMILY, 9))
        self.auto_status.pack(fill="x", padx=8, pady=2)
        # Capturing indicator, always on the main panel: flashing
        # red dot plus capture count, updates every capture, so
        # the person clearly sees capturing is happening.
        self._flash_on = False
        self.capture_indicator = tk.Label(
            p, text=core.capture_indicator_line(
                self.auto_on, self.auto_paused, self.auto_count,
                getattr(self, "frames_checked", 0)),
            bg=BLUE, fg=core.SPLASH_DIM, wraplength=430,
            justify="left", font=(core.FONT_FAMILY, 10))
        self.capture_indicator.pack(fill="x", padx=8, pady=(0, 2))
        self.root.after(core.CAPTURE_FLASH_MS, self._indicator_flash)
        # Triangle expand/collapse: Continue, Capture clipboard,
        # Load text file, Save verified and Talk: Ask Oliver are
        # rolled up under it, hidden by default.
        self.more_open = False
        self.more_btn = self._rounded_button(
            p, core.MORE_TRIANGLE_CLOSED + "  " + core.MORE_LABEL,
            self._toggle_more, w=434, h=34,
            hint="Continue, clipboard, load, save, Talk")
        self.more_btn.pack(fill="x", padx=8, pady=(2, 4))
        self.more_frame = tk.Frame(p, bg=BLUE)
        # Rolled up: more_frame is not packed, so nothing under
        # the triangle shows until the triangle is clicked.
        tabs = tk.Frame(self.more_frame, bg=BLUE); tabs.pack(fill="x", padx=8)
        self.walk_btn = self._rounded_button(
            tabs, "Walk", lambda: self._mode("walk"), w=140, hint=core.CARD_HINTS["walk"])
        self.walk_btn.pack(side="left", padx=2)
        self.content_btn = self._rounded_button(
            tabs, "Content", lambda: self._mode("content"), w=140, hint=core.CARD_HINTS["content"])
        self.content_btn.pack(side="left", padx=2)
        self.context_btn = self._rounded_button(
            tabs, "Context", lambda: self._mode("context"), w=140, hint=core.CARD_HINTS["context"])
        self.context_btn.pack(side="left", padx=2)
        self.status = tk.Label(self.more_frame, text="Walk: copy text in any app, press Capture clipboard.",
                               bg=BLUE, fg=INK, wraplength=430, justify="left",
                               font=(core.FONT_FAMILY, 9))
        self.status.pack(fill="x", padx=8, pady=4)
        # Unroll window under the cards, like the library: clicking
        # Walk unrolls All / Just your patterns / Continue downward.
        # Consent box sits above Continue and Capture, required.
        self.unroll_outer = tk.Frame(self.more_frame, bg=BLUE, height=224)
        self.unroll_outer.pack(fill="x", padx=8)
        self.unroll_outer.pack_propagate(False)
        self.unroll = tk.Frame(self.unroll_outer, bg=BLUE)
        self.unroll.place(x=0, y=0, width=434, height=224)
        # Everything below the status line unrolls downward.
        self.below_outer = tk.Frame(self.more_frame, bg=BLUE, height=core.BELOW_H)
        self.below_outer.pack(fill="x", padx=8)
        self.below_outer.pack_propagate(False)
        below = tk.Frame(self.below_outer, bg=BLUE)
        below.place(x=0, y=0, width=434, height=core.BELOW_H)
        self.below = below
        self.text = tk.Text(below, height=3, width=56, wrap="word")
        self.text.pack(fill="x", padx=2, pady=4)
        btns = tk.Frame(below, bg=BLUE); btns.pack(fill="x", padx=2, pady=4)
        self.clipboard_btn = self._rounded_button(btns, "Capture clipboard", self._capture, w=140)
        self.clipboard_btn.pack(side="left", padx=2)
        self.load_btn = self._rounded_button(btns, "Load text file", self._load, w=140)
        self.load_btn.pack(side="left", padx=2)
        self.save_btn = self._rounded_button(btns, "Save verified", self._save, w=140)
        self.save_btn.pack(side="left", padx=2)
        self.answer = tk.Label(below, text="", bg="white", fg=INK,
                               wraplength=430, justify="left", anchor="w",
                               font=(core.FONT_FAMILY, 9))
        self.answer.pack(fill="x", padx=2, pady=2)
        # Talk stays accessible, answer inside Talk (Ollama local).
        self.talk_btn = self._rounded_button(below, "Talk: Ask Oliver", self._ask_oliver, w=200)
        self.talk_btn.pack(padx=2, pady=2)
        # No settings on the main panel. Start with Windows and
        # every other setting live inside the settings gear only.
        # Bottom line, wrapped, what was discussed (the user 22:12).
        self.bottom = tk.Label(below, text=core.BOTTOM_LINE, bg=BLUE,
                               fg=core.SPLASH_DIM, wraplength=430,
                               justify="left",
                               font=(core.FONT_FAMILY, 8))
        self.bottom.pack(fill="x", padx=2, pady=(2, 4))
        self._build_unroll(self.mode, animate=True)
        self._refresh_eyes()
        self._refresh_auto_ui()
        self._set_button_colour()
        self._icon_on_top()


    def _check_row(self, parent, var, text, colour=None,
                   on_toggle=None, hint="", warn="", warn_colour=None, sure=""):
        """Whole row clickable: click anywhere on the row flips the
        box. Big hit area, not just the little square (v2.2 bug:
        consent, content and context boxes did not click/flip)."""
        frame = tk.Frame(parent, bg=core.ROW_WHITE, cursor="hand2")
        # Drawn tick box, always visible in any font.
        box = tk.Canvas(frame, width=20, height=20, bg=core.ROW_WHITE,
                        highlightthickness=0, bd=0, cursor="hand2")
        box.pack(side="left", padx=(2, 4))
        def draw_box():
            box.delete("all")
            # White by default; colour only when ticked.
            box.create_rectangle(
                3, 3, 17, 17, fill="white",
                outline=(colour or core.OSO_GREEN) if var.get() else core.ROW_BOX_OFF, width=2)
            if var.get():
                box.create_line(5, 10, 9, 14, 15, 6,
                                fill=colour or core.SPLASH_LABEL,
                                width=3, capstyle="round",
                                joinstyle="round")
        name = tk.Label(frame, text=text + ("\n" + hint if hint else ""),
                        bg=core.ROW_WHITE, fg=INK, justify="left", cursor="hand2",
                        font=(core.FONT_FAMILY, 9))
        name.pack(side="left")
        parts = [frame, box, name]
        if warn:
            wl = tk.Label(frame, text=warn, bg=core.ROW_WHITE, cursor="hand2",
                          fg=core.SPLASH_DIM, wraplength=200,
                          justify="left", font=(core.FONT_FAMILY, 7))
            wl.pack(side="left", padx=4)
            parts.append(wl)
            self._tooltip(wl, warn)
        sure_label = None
        if sure:
            sure_label = tk.Label(frame, text=sure, bg=core.ROW_HOVER,
                                  fg=core.EXT_BLUE, wraplength=190,
                                  justify="left", cursor="hand2",
                                  font=(core.FONT_FAMILY, 7))
            parts.append(sure_label)
        def refresh(*a):
            try:
                draw_box()
            except tk.TclError:
                pass
        draw_box()
        var.trace_add("write", refresh)
        def toggle(e=None):
            var.set(not var.get())
            refresh()
            if on_toggle:
                on_toggle()
            return "break"
        def enter(e, ps=parts, sl=sure_label):
            for p in ps: p.configure(bg=core.ROW_HOVER)
            if sl is not None and not sl.winfo_ismapped():
                sl.pack(side="left", padx=6)
        def leave(e, ps=parts, sl=sure_label):
            for p in ps: p.configure(bg=core.ROW_WHITE)
            if sl is not None: sl.pack_forget()
        for w in parts:
            w.bind("<Button-1>", toggle)
            w.bind("<Enter>", enter)
            w.bind("<Leave>", leave)
        frame.sure_label = sure_label
        frame.box, frame.name_label, frame.toggle = box, name, toggle
        return frame

    def _tooltip(self, widget, text):
        # Mouse-over tooltip with full text, nothing cut off.
        tip = {"win": None}
        def show(e):
            if tip["win"]: return
            w = tk.Toplevel(self.root)
            w.overrideredirect(True); w.attributes("-topmost", True)
            tk.Label(w, text=text, bg="#fff8d6", fg=INK, bd=1,
                     relief="solid", wraplength=300, justify="left",
                     font=(core.FONT_FAMILY, 8)).pack()
            w.geometry(f"+{e.x_root+12}+{e.y_root+12}")
            if self.panel and self.panel.winfo_exists():
                w.lift(self.panel)
            tip["win"] = w
        def hide(e):
            if tip["win"]:
                tip["win"].destroy(); tip["win"] = None
        widget.bind("<Enter>", show); widget.bind("<Leave>", hide)

    def _close_panel(self):
        self._icon_tip_hide()
        if self.panel and self.panel.winfo_exists():
            self.panel.winfo_toplevel().destroy()
        self.panel = None
        self.settings_win = None
        self._set_button_colour()

    def _draw_panel_bg(self, W, H):
        # Rounded splash background, redrawn when the triangle
        # grows or shrinks the panel. Gold rim, warm paper, red
        # silk band across the top with gold dots woven in.
        bgc = self.panel_bg
        bgc.configure(width=W, height=H)
        bgc.delete("all")
        r = 20  # splash .popup radius 20
        pts = [r,2, W-r,2, W-2,2, W-2,r, W-2,H-r, W-2,H-2, W-r,H-2,
               r,H-2, 2,H-2, 2,H-r, 2,r, 2,2]
        shadow = [x+3 if i % 2 == 0 else x+4 for i, x in enumerate(pts)]
        bgc.create_polygon(shadow, smooth=True, fill="#b8d4f0", outline="")
        bgc.create_polygon(pts, smooth=True, fill=BLUE, outline=core.BUTTON_BORDER, width=1)
        # Light blue to green OSO gradient band, award-clean.
        for i in range(28):
            t = i / 27
            r1,g1,b1 = 0x25,0x63,0xeb; r2,g2,b2 = 0x16,0xa3,0x4a
            col = "#%02x%02x%02x" % (int(r1+(r2-r1)*t), int(g1+(g2-g1)*t), int(b1+(b2-b1)*t))
            x0 = 14 + i * (W-28) // 28
            bgc.create_rectangle(x0, 3, x0 + (W-28)//28 + 1, 11, fill=col, outline="")

    def _toggle_more(self, force=None):
        # Triangle expand/collapse. Rolled up by default: only
        # Capture Pause Stop show on the main panel. Clicking
        # the triangle unrolls Continue, Capture clipboard, Load
        # text file, Save verified and Talk: Ask Oliver below.
        if not (self.panel and self.panel.winfo_exists()):
            return
        self.more_open = (not self.more_open) if force is None \
            else bool(force)
        if self.more_open:
            self.more_frame.pack(fill="x", padx=8, pady=(2, 4))
            self._pill_text(self.more_btn, core.MORE_TRIANGLE_OPEN +
                            "  " + core.MORE_LABEL)
        else:
            self.more_frame.pack_forget()
            self._pill_text(self.more_btn, core.MORE_TRIANGLE_CLOSED +
                            "  " + core.MORE_LABEL)
        self._resize_panel()

    def _resize_panel(self):
        # Short panel rolled up, full panel unrolled, kept on
        # screen and floating on top either way.
        W = core.PANEL_W
        H = core.PANEL_H if getattr(self, "more_open", False) \
            else core.PANEL_COLLAPSED_H
        x, y = self.panel.winfo_x(), self.panel.winfo_y()
        x, y = core.clamp_position(
            x, y, W, H, self.panel.winfo_screenwidth(),
            self.panel.winfo_screenheight())
        self.panel.geometry(f"{W}x{H}+{x}+{y}")
        self.panel_inner.place(x=10, y=16, width=W-20, height=H-24)
        self._draw_panel_bg(W, H)
        self.panel.attributes("-topmost", True)
        self.panel.lift(); self._icon_on_top()

    def _minimize_panel(self):
        # Minimize button: open panel/menu goes back to the
        # corner Oe and the taskbar. Capture keeps running,
        # ticks and text are kept; double-click the corner Oe
        # or single-click the taskbar Oe to bring it back.
        if self.settings_win and self.settings_win.winfo_exists():
            self.settings_win.withdraw()
        if self.panel and self.panel.winfo_exists():
            self.panel.withdraw()
        self._set_button_colour()

    def _refresh_indicator(self):
        # Count and status update at once; red while capturing.
        if not hasattr(self, "capture_indicator"):
            return
        try:
            if not self.capture_indicator.winfo_exists():
                return
        except tk.TclError:
            return
        capturing = self.auto_on and not self.auto_paused
        self.capture_indicator.configure(
            text=core.capture_indicator_line(
                self.auto_on, self.auto_paused, self.auto_count,
                getattr(self, "frames_checked", 0)),
            fg=core.SPLASH_SILK if capturing else
            ("#b45309" if self.auto_on else core.SPLASH_DIM))

    def _indicator_flash(self):
        # Dot flashes red while capturing, steady otherwise.
        if not (self.panel and self.panel.winfo_exists()):
            return  # panel closed; reopening starts a new flash
        if hasattr(self, "capture_indicator") and \
                self.capture_indicator.winfo_exists():
            if self.auto_on and not self.auto_paused:
                self._flash_on = not self._flash_on
                self.capture_indicator.configure(
                    fg=core.SPLASH_SILK if self._flash_on else "#f3c2c2")
            else:
                self._flash_on = False
                self._refresh_indicator()
        self.root.after(core.CAPTURE_FLASH_MS, self._indicator_flash)

    def _panel_press(self, e):
        if self.panel and self.panel.winfo_exists():
            self._pdrag = (e.x_root - self.panel.winfo_x(),
                           e.y_root - self.panel.winfo_y())

    def _panel_move(self, e):
        if getattr(self, "_pdrag", None) and self.panel \
                and self.panel.winfo_exists():
            self.panel.geometry(f"+{e.x_root-self._pdrag[0]}"
                                f"+{e.y_root-self._pdrag[1]}")
            self.panel.attributes("-topmost", True)

    def _panel_release(self, e):
        if getattr(self, "_pdrag", None) and self.panel \
                and self.panel.winfo_exists():
            self._remember_position("panel_x", "panel_y",
                                    self.panel.winfo_x(),
                                    self.panel.winfo_y())
        self._pdrag = None

    def _bind_panel_drag(self, widget, force=False, recurse=True):
        # Drag anywhere on the header. Buttons (Canvas) keep
        # their click; everything else on the header drags.
        if force or not isinstance(widget, tk.Canvas):
            widget.bind("<ButtonPress-1>", self._panel_press)
            widget.bind("<B1-Motion>", self._panel_move)
            widget.bind("<ButtonRelease-1>", self._panel_release)
            try:
                widget.configure(cursor="fleur")
            except tk.TclError:
                pass
        if recurse:
            for child in widget.winfo_children():
                self._bind_panel_drag(child)

    def _rounded_button(self, parent, text, command, w=92, h=None,
                        hint="", bg=None, fill=None, fg=None,
                        gear=False, outline=None, outline_width=2):
        # Nice rounded button like the Oeliver interface:
        # coloured inside with Oeliver colours, warm gold tint
        # fill, gold rim, olive label, dim hint under. Corners
        # rounded 10 percent more (v2.6). Mouse-over hover
        # changes the colour, mouse-out restores it.
        h = h or core.CARD_H
        r = min(core.BUTTON_RADIUS, (h - 4) / 2)
        c = tk.Canvas(parent, width=w, height=h, bg=bg or BLUE,
                      highlightthickness=0, bd=0, cursor="hand2")
        pts = [r,2, w-r,2, w-2,2, w-2,r, w-2,h-r, w-2,h-2, w-r,h-2,
               r,h-2, 2,h-2, 2,h-r, 2,r, 2,2]
        pill = c.create_polygon(pts, smooth=True,
                                fill=fill or core.BUTTON_FILL,
                                outline=outline or core.BUTTON_BORDER, width=outline_width)
        ly = h//2 - 6 if hint else h//2
        c.gear_items = []
        if gear:
            # Settings gear drawn with thinner lines, width 1:
            # outer ring, eight teeth, centre ring. No heavy glyph.
            cx, cy = w // 2, h // 2
            gear_fg = fg or core.SPLASH_LABEL
            c.gear_items.append(c.create_oval(
                cx - 6, cy - 6, cx + 6, cy + 6, outline=gear_fg,
                width=core.GEAR_LINE_WIDTH))
            for i in range(8):
                a = i * math.pi / 4
                c.gear_items.append(c.create_line(
                    cx + 6 * math.cos(a), cy + 6 * math.sin(a),
                    cx + 9 * math.cos(a), cy + 9 * math.sin(a),
                    fill=gear_fg, width=core.GEAR_LINE_WIDTH))
            c.gear_items.append(c.create_oval(
                cx - 2, cy - 2, cx + 2, cy + 2, outline=gear_fg,
                width=core.GEAR_LINE_WIDTH))
            label = c.gear_items[0]
        else:
            label = c.create_text(w//2, ly, text=text,
                          fill=fg or core.SPLASH_LABEL,
                          font=(core.FONT_FAMILY,
                                10 if len(text) > 13 else 11))
        c.hint = c.create_text(w//2, h//2 + 9, text=hint,
                               fill="white" if fill == core.SPLASH_SILK
                               else core.SPLASH_DIM,
                               font=(core.FONT_FAMILY, 7)) if hint else None
        c.pill, c.label = pill, label
        c._base = (fill or core.BUTTON_FILL, fg or core.SPLASH_LABEL,
                   outline or core.BUTTON_BORDER, outline_width)
        c._hovering = False
        c.bind("<Button-1>", lambda e: command())
        c.bind("<Enter>", lambda e: self._hover_on(c))
        c.bind("<Leave>", lambda e: self._hover_off(c))
        return c

    def _apply_pill(self, btn, fill, fg, outline, width):
        btn.itemconfigure(btn.pill, fill=fill, outline=outline,
                          width=width)
        if getattr(btn, "gear_items", None):
            for item in btn.gear_items:
                if btn.type(item) == "line":
                    btn.itemconfigure(item, fill=fg,
                                      width=core.GEAR_LINE_WIDTH)
                else:
                    btn.itemconfigure(item, outline=fg,
                                      width=core.GEAR_LINE_WIDTH)
        else:
            btn.itemconfigure(btn.label, fill=fg)
        if getattr(btn, "hint", None):
            btn.itemconfigure(btn.hint,
                fill="white" if fill in (core.SPLASH_SILK,
                                         core.SPLASH_SILK_DEEP)
                else core.SPLASH_DIM)

    def _hover_on(self, btn):
        # Mouse-over: colour changes, gold rim, red silk label.
        btn._hovering = True
        fill, fg, outline, width = btn._base
        self._apply_pill(btn, core.hover_fill(fill),
                         "white" if fill == core.SPLASH_SILK
                         else core.HOVER_LABEL,
                         outline if outline == core.CAPTURE_OUTLINE else core.HOVER_BORDER, max(width, 2))

    def _hover_off(self, btn):
        btn._hovering = False
        self._apply_pill(btn, *btn._base)

    def _pill_colour(self, btn, fill, fg=None, outline=None, width=2):
        btn._base = (fill, fg or core.SPLASH_LABEL,
                     outline or core.BUTTON_BORDER, width)
        if getattr(btn, "_hovering", False):
            self._hover_on(btn)
        else:
            self._apply_pill(btn, *btn._base)

    def _pill_text(self, btn, text):
        btn.itemconfigure(btn.label, text=text)

    def _set_button_colour(self):
        # Recording silk RED, not recording silk BLUE. Golden
        # Oe stays gold both, it is in the image.
        panel_open = bool(self.panel and self.panel.winfo_exists())
        state = core.icon_state(panel_open, self.auto_on,
                                self.auto_paused)
        self.canvas.itemconfigure(
            self.ring, fill=core.ICON_SILK if state == "red"
            else core.ICON_SILK_BLUE)
        hover = bool(getattr(self, "_icon_hover", False))
        recording = bool(getattr(self, "auto_on", False)
                         and not getattr(self, "auto_paused", False))
        key = state if (hover or recording) else state + "-dim"
        if self.ring_image is not None and key in self._icon_images:
            self.canvas.itemconfigure(self.ring_image,
                                      image=self._icon_images[key])

    def _red_warning(self, text):
        # RED warning window, plain text what auto capture captures,
        # OK/Cancel, shown before auto capture turns on.
        win = tk.Toplevel(self.root)
        win.title("Oliver Auto capture warning")
        win.attributes("-topmost", True)
        win.configure(bg=core.WARNING_RED)
        win.resizable(False, False)
        result = {"ok": False}
        tk.Label(win, text="Warning: Auto capture", bg=core.WARNING_RED,
                 fg="white", font=(core.FONT_FAMILY, 13)).pack(
                     padx=16, pady=(12, 4), anchor="w")
        tk.Label(win, text=text, bg=core.WARNING_RED, fg="white",
                 wraplength=420, justify="left",
                 font=(core.FONT_FAMILY, 10)).pack(padx=16, pady=4, anchor="w")
        btns = tk.Frame(win, bg=core.WARNING_RED)
        btns.pack(fill="x", padx=16, pady=12)
        def choose(ok):
            result["ok"] = ok
            win.destroy()
        self._rounded_button(btns, "OK", lambda: choose(True), w=90,
                             h=32, bg=core.WARNING_RED).pack(
                                 side="right", padx=4)
        self._rounded_button(btns, "Cancel", lambda: choose(False),
                             w=90, h=32, bg=core.WARNING_RED).pack(
                                 side="right", padx=4)
        win.protocol("WM_DELETE_WINDOW", lambda: choose(False))
        self._popup_front(win, modal=True)
        win.wait_window()
        return result["ok"]


    def _open_settings(self):
        # Settings: save folder plus capture text/images checkboxes.
        if self.settings_win and self.settings_win.winfo_exists():
            self._popup_front(self.settings_win, modal=False); return
        win = tk.Toplevel(self.root)
        self.settings_win = win
        win.title("Oliver Settings")
        win.attributes("-topmost", True)
        win.configure(bg=BLUE)
        win.geometry("470x700")
        head = tk.Frame(win, bg=BLUE); head.pack(fill="x", padx=(10, 2), pady=8)
        tk.Label(head, text="Settings", bg=BLUE, fg=core.SPLASH_LABEL,
                 font=(core.FONT_FAMILY, 14)).pack(side="left")
        sright = tk.Frame(head, bg=BLUE); sright.pack(side="right")
        tk.Label(sright, text="v" + core.VERSION, bg=BLUE,
                 fg=core.SPLASH_DIM,
                 font=(core.FONT_FAMILY, 7)).pack(side="left", padx=(0, 4))
        self.settings_close_btn = self._rounded_button(
            sright, "X", win.destroy, w=34, h=26)
        self.settings_close_btn.pack(side="left", padx=(2, 0))
        tk.Label(win, text="Save folder - saving to (full path)", bg=BLUE, fg=core.SPLASH_LABEL,
                 font=(core.FONT_FAMILY, 11)).pack(anchor="w", padx=10, pady=(10, 2))
        self._folder_label = tk.Label(
            win, text=self.docs_dir(), bg="white", fg=INK, anchor="w",
            wraplength=430, justify="left", font=(core.FONT_FAMILY, 9))
        self._folder_label.pack(fill="x", padx=10)
        self._rounded_button(win, "Choose save folder",
                             self._choose_folder, w=220).pack(padx=10, pady=6, anchor="w")
        self._text_only = tk.BooleanVar(
            value=self.settings.get("capture_mode") != "save_images")
        self._save_images = tk.BooleanVar(
            value=self.settings.get("capture_mode") == "save_images")
        self._check_row(
            win, self._text_only, core.CAPTURE_TEXT_ONLY_LABEL,
            on_toggle=lambda: self._capture_mode("text_only")).pack(
                anchor="w", padx=10, pady=(10, 2))
        self._check_row(
            win, self._save_images, core.SAVE_IMAGES_LABEL,
            on_toggle=lambda: self._capture_mode("save_images")).pack(
                anchor="w", padx=10, pady=(6, 0))
        tk.Label(win, text=core.SAVE_IMAGES_TINY, bg=BLUE, fg=INK,
                 wraplength=430, justify="left",
                 font=(core.FONT_FAMILY, 7)).pack(anchor="w", padx=34)
        # Capture every seconds choice (v2.2, the user 22:23).
        tk.Label(win, text=core.CAPTURE_EVERY_LABEL, bg=BLUE,
                 fg=core.SPLASH_LABEL,
                 font=(core.FONT_FAMILY, 11)).pack(
                     anchor="w", padx=10, pady=(12, 2))
        sec_row = tk.Frame(win, bg=BLUE); sec_row.pack(anchor="w", padx=10)
        self._capture_seconds = tk.IntVar(
            value=core.capture_seconds(self.settings))
        for n in core.CAPTURE_SECONDS_CHOICES:
            tk.Radiobutton(
                sec_row, text=str(n) + " sec", value=n,
                variable=self._capture_seconds, bg=BLUE, fg=INK, bd=0,
                relief="flat", activebackground=BLUE, highlightthickness=0,
                font=(core.FONT_FAMILY, 10),
                command=self._capture_seconds_choice).pack(side="left", padx=2)
        # Start with Windows lives here in Settings only, never silent.
        self._settings_autostart = tk.BooleanVar(value=core.autostart_on())
        self._check_row(
            win, self._settings_autostart,
            "Start Oliver with Windows",
            on_toggle=self._settings_autostart_toggle).pack(
                anchor="w", padx=10, pady=(12, 2))
        # Never capture these apps list, banking and passwords.
        tk.Label(win, text=core.NEVER_CAPTURE_LABEL, bg=BLUE,
                 fg=core.SPLASH_LABEL,
                 font=(core.FONT_FAMILY, 11)).pack(
                     anchor="w", padx=10, pady=(12, 2))
        self._never_text = tk.Text(win, height=3, width=56, wrap="word")
        self._never_text.pack(fill="x", padx=10)
        self._never_text.insert("1.0", self.settings.get("never_capture", ""))
        tk.Label(win, text=core.NEVER_CAPTURE_TINY, bg=BLUE, fg=INK,
                 wraplength=430, justify="left",
                 font=(core.FONT_FAMILY, 7)).pack(anchor="w", padx=10)
        self._rounded_button(win, "Save never-capture list",
                             self._save_never_list, w=240).pack(
                                 padx=10, pady=4, anchor="w")
        # Delete button: warning popup asks scope, cancel safe.
        self._rounded_button(
            win, core.DELETE_LABEL, self._delete_popup, w=280, h=34,
            fill=core.SPLASH_SILK, fg="white").pack(
                anchor="w", padx=10, pady=(12, 4))
        self._settings_status = tk.Label(
            win, text="Documents save verified into this folder.",
            bg=BLUE, fg=INK, wraplength=430, justify="left",
            font=(core.FONT_FAMILY, 9))
        self._settings_status.pack(fill="x", padx=10)
        self._popup_front(win, modal=False)

    def _tenth_toggle(self):
        self._capture_mode("save_images" if self.tenth_var.get() else "text_only")
    def _capture_mode(self, mode):
        # Two checkboxes, one choice. No warning popup, no mouseover.
        self.settings["capture_mode"] = mode
        if hasattr(self, "tenth_var"):
            self.tenth_var.set(mode == "save_images")
        self._text_only.set(mode == "text_only")
        self._save_images.set(mode == "save_images")
        self._save_settings()


    def _capture_seconds_choice(self):
        self.settings["capture_seconds"] = str(self._capture_seconds.get())
        self._save_settings()

    def _settings_autostart_toggle(self):
        try:
            core.set_autostart(self._settings_autostart.get(),
                               os.path.abspath(__file__))
            msg = "Start with Windows is " + (
                "ON. Untick the checkbox to turn it off."
                if self._settings_autostart.get() else "OFF.")
            self._settings_status.configure(text=msg)
        except Exception as e:
            self._settings_autostart.set(core.autostart_on())
            self._message("warning", "Oliver Settings", str(e))

    def _save_never_list(self):
        names = core.parse_never_list(self._never_text.get("1.0", "end"))
        self.settings["never_capture"] = "\n".join(names)
        self._save_settings()

    def _delete_popup(self):
        # Warning popup asks scope. Cancel safe, nothing deleted.
        win = tk.Toplevel(self.root)
        win.title("Delete Oliver documents")
        win.attributes("-topmost", True)
        win.configure(bg=core.WARNING_RED)
        win.geometry("470x420")
        scope = tk.StringVar(value="session")
        counts = {}
        for sc in core.DELETE_SCOPES:
            counts[sc] = len(core.delete_candidates(
                self.docs_dir(), sc, session_start=self.session_start))
        warn = tk.Label(win, text="", bg=core.WARNING_RED, fg="white",
                        wraplength=430, justify="left",
                        font=(core.FONT_FAMILY, 10))
        warn.pack(fill="x", padx=16, pady=12)
        def refresh():
            warn.configure(text=core.delete_warning(
                scope.get(), self.docs_dir(), counts[scope.get()]))
        for sc in core.DELETE_SCOPES:
            tk.Radiobutton(
                win, text=core.DELETE_SCOPE_LABELS[sc] +
                " (" + str(counts[sc]) + " files)",
                value=sc, variable=scope, bg=core.WARNING_RED, fg="white",
                selectcolor=core.WARNING_RED, bd=0, relief="flat",
                activebackground=core.WARNING_RED, highlightthickness=0,
                font=(core.FONT_FAMILY, 11),
                command=refresh).pack(anchor="w", padx=16, pady=2)
        refresh()
        btns = tk.Frame(win, bg=core.WARNING_RED)
        btns.pack(fill="x", padx=16, pady=14)
        def do_delete():
            deleted, failed = core.delete_saved(
                self.docs_dir(), scope.get(),
                session_start=self.session_start)
            self.saved = {k: v for k, v in self.saved.items()
                          if v not in deleted}
            self._refresh_eyes()
            msg = ("Deleted " + str(len(deleted)) + " files (" +
                   core.DELETE_SCOPE_LABELS[scope.get()].lower() + ") from " +
                   self.docs_dir() + "." +
                   (" " + str(len(failed)) + " could not be deleted."
                    if failed else ""))
            win.destroy()
            if hasattr(self, "_settings_status") and \
                    self._settings_status.winfo_exists():
                self._settings_status.configure(text=msg)
            if hasattr(self, "status"):
                self.status.configure(text=msg)
        self._rounded_button(btns, "Delete", do_delete, w=100, h=32,
                             bg=core.WARNING_RED,
                             fill=core.SPLASH_SILK, fg="white").pack(
                                 side="right", padx=4)
        self._rounded_button(btns, "Cancel", win.destroy, w=100,
                             h=32, bg=core.WARNING_RED).pack(
                                 side="right", padx=4)
        win.protocol("WM_DELETE_WINDOW", win.destroy)
        self._popup_front(win, modal=True)

    def _choose_folder(self):
        folder = self._dialog_front(
            filedialog.askdirectory,
            title="Choose save folder", initialdir=self.docs_dir())
        if not folder:
            return
        self.settings["save_folder"] = folder
        self._save_settings()

    def _save_settings(self):
        try:
            self.settings = core.save_settings_verified(
                SETTINGS_PATH, self.settings)
            msg = "Saved verified. Folder: " + self.docs_dir() + "."
            if hasattr(self, "_folder_label") and self._folder_label.winfo_exists():
                self._folder_label.configure(text=self.docs_dir())
            if hasattr(self, "_settings_status") and self._settings_status.winfo_exists():
                self._settings_status.configure(text=msg)
            if hasattr(self, "status"):
                self.status.configure(text=msg)
            self._refresh_eyes()
        except Exception as e:
            self._message("warning", "Oliver Settings", str(e))

    def _ring_menu(self, e):
        self._icon_tip_hide()
        try:
            self.ring_menu.tk_popup(e.x_root, e.y_root)
        finally:
            self.ring_menu.grab_release()

    def close_oliver(self, _exit=True):
        # X only hides panel back to ring. Close Oliver quits the
        # app, always (v2.12 PC bug: white square, did not close).
        # Closing flag first so the stay-on-top timer cannot bring
        # the little Oe back, hover name hidden, every window
        # destroyed, then the process ends even if a capture or
        # ask thread is still running.
        if getattr(self, "_closing", False):
            return
        self._closing = True
        self.auto_on = False; self.auto_paused = False
        self._icon_tip_hide()
        for attr in ("_pulse_id",):
            if getattr(self, attr, None):
                try: self.root.after_cancel(getattr(self, attr))
                except tk.TclError: pass
                setattr(self, attr, None)
        try:
            grab = self.root.grab_current()
            if grab is not None:
                grab.grab_release()
        except tk.TclError:
            pass
        for win in list(getattr(self, "_popups", [])) + [
                getattr(self, "settings_win", None),
                getattr(self, "panel", None),
                getattr(self, "taskbar", None)]:
            try:
                if win is not None and win.winfo_exists():
                    win.destroy()
            except tk.TclError:
                pass
        self.panel = None; self.settings_win = None
        self.taskbar = None; self._popups = []
        try:
            self.root.withdraw()
        except tk.TclError:
            pass
        try:
            self.root.quit()
        except tk.TclError:
            pass
        try:
            self.root.destroy()
        except tk.TclError:
            pass
        if _exit:
            os._exit(0)

    def _sync_all(self, changed=None):
        # Library Walk logic: All ticks everything below; unticking
        # Content unticks consent; All box mirrors the three rows.
        if self._syncing:
            return
        self._syncing = True
        try:
            if changed == "content" and not self.vars["content"].get():
                self.consent.set(False)
            self.all_var.set(core.all_ticked(
                self.vars["patterns"].get(), self.vars["context"].get(),
                self.vars["content"].get()))
        finally:
            self._syncing = False

    def _sync_consent(self):
        if self._syncing:
            return
        if self.consent.get() and not self.vars["content"].get():
            self._syncing = True
            try:
                self.vars["content"].set(True)
            finally:
                self._syncing = False
            self._sync_all()

    def _set_all(self):
        v = self.all_var.get()
        self._syncing = True
        try:
            for k in ("patterns", "context", "content"):
                self.vars[k].set(v)
            if not v:
                self.consent.set(False)
        finally:
            self._syncing = False
        self._sync_all()

    def _row_widget(self, parent, kind, row=0, label=None, hint="", col=0):
        # Whole row clickable flips the box. Eye alone opens the
        # document; grey closed eye means nothing saved yet, which
        # is correct when nothing is saved.
        frame = self._check_row(
            parent, self.vars[kind], label or core.ROW_LABELS[kind],
            colour=core.ROW_COLORS[kind], hint=hint,
            warn=core.ROW_WARNINGS[kind],
            warn_colour=core.ROW_COLORS[kind], sure=core.HOVER_SURE[kind])
        frame.pack(fill="x", pady=1)
        eye = tk.Label(frame, text=core.EYE_CLOSED, bg=core.ROW_WHITE, bd=0,
                       relief="flat", fg="#9aa5ad", cursor="hand2",
                       font=(core.FONT_FAMILY, 13))
        eye.bind("<Button-1>", lambda e, k=kind: self._open_doc(k))
        eye.pack(side="left", padx=4)
        self.eyes[kind].append(eye)
        self.row_frames[kind] = frame
        self._tooltip(eye, "Click to open the " + kind +
                      " document. Grey closed eye means nothing saved yet.")
        return frame

    def _build_unroll(self, mode, animate=True):
        # Unrolls downward below the cards, like the library.
        # All, patterns, context, content rows, whole row clickable.
        # Consent box above Continue, required to launch capture.
        for child in self.unroll.winfo_children():
            child.destroy()
        for kind in self.eyes:
            self.eyes[kind] = [e for e in self.eyes[kind]
                               if e.winfo_exists()]
        self.row_frames = {}
        self.all_frame = self._check_row(
            self.unroll, self.all_var, "All",
            colour=core.SPLASH_LEAF, hint="everything below",
            on_toggle=self._set_all, sure=core.HOVER_SURE["all"])
        self.all_frame.pack(fill="x", pady=1)
        self._row_widget(self.unroll, "patterns",
                         label="Just your patterns", hint="words discarded")
        self._row_widget(self.unroll, "context")
        self._row_widget(self.unroll, "content")
        self.continue_btn = self._rounded_button(
            self.unroll, core.CONTINUE_LABEL, self._continue,
            w=430, h=34, hint="tick, consent, then continue")
        self.continue_btn.pack(fill="x", pady=(4, 2))
        self._refresh_eyes()
        if animate:
            self._unroll_animate(0)
        else:
            self.unroll.place_configure(height=224)
            self.below.place_configure(height=core.BELOW_H)

    def _unroll_animate(self, step):
        # Unroll downward in small steps, library unroll-down feel.
        # Everything below the status line unrolls with it.
        h = min(224, step * 24)
        bh = min(core.BELOW_H, step * 32)
        try:
            self.unroll.place_configure(height=h)
            self.below.place_configure(height=bh)
        except tk.TclError:
            return
        if h < 224 or bh < core.BELOW_H:
            self.root.after(16, lambda: self._unroll_animate(step + 1))

    def _continue(self):
        # Continue and Capture are the same launch: a ticked row
        # plus the I consent box above are required, then capture
        # starts. Pressing again while capturing stops, paused
        # resumes.
        if self.auto_on:
            self._auto_start()
            return
        gate = core.capture_gate(
            self.vars["patterns"].get(), self.vars["context"].get(),
            self.vars["content"].get(), self.consent.get())
        if gate:
            # Consent is on the main panel now. Open the triangle
            # only when a patterns/context/content row is missing.
            if self.consent.get():
                self._toggle_more(True)
            self.status.configure(text=gate)
            self.auto_status.configure(text=gate)
            return
        self._auto_start()

    def _mode(self, mode):
        self.mode = mode
        self._build_unroll(mode)
        if mode == "walk":
            self.status.configure(text="Walk: All, or Just your patterns, then Continue. "
                                  "Copy text in any app, press Capture clipboard.")
        elif mode == "content":
            self.status.configure(text="Content exact words. Warning: saves your "
                                  "exact words. Needs I consent.")
        else:
            self.status.configure(text="Context: meaning, decisions and reason. "
                                  "Long-term memory.")
        self._refresh_auto_ui()

    def _ask_oliver(self):
        # Talk: note goes to local Ollama oliver-next, answer
        # shows inside Talk. Not running: plain line, note still saves.
        note = self.text.get("1.0", "end").strip()
        if not note:
            self.answer.configure(text="Type a note first, then press Ask Oliver.")
            return
        self.vars["context"].set(True)  # Talk note saves as context
        self.status.configure(text=core.TALK_LINE)
        self.answer.configure(text="Oliver thinking...")
        threading.Thread(target=self._ask_worker, args=(note,),
                         daemon=True).start()

    def _ask_worker(self, note):
        try:
            retrieved = engine_core.retrieve(self.docs_dir(), note)
            prompt = engine_core.talk_prompt(note, retrieved)
            reply = core.ask_local_oliver(prompt)
            text = "Oliver: " + reply
        except Exception as e:
            text = str(e)
        try:
            self.root.after(0, lambda: self.answer.configure(text=text))
        except tk.TclError:
            pass

    def _capture(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            self.status.configure(text="Clipboard is empty. Copy text first, then capture.")
            return
        self.text.delete("1.0", "end"); self.text.insert("1.0", text)
        self.status.configure(text=f"Captured {len(text.split())} words from clipboard. "
                              "Tick rows, then Save verified.")

    def _load(self):
        path = self._dialog_front(
            filedialog.askopenfilename,
            filetypes=[("Text", "*.txt *.md *.json"), ("All", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        self.text.delete("1.0", "end"); self.text.insert("1.0", text)
        self.status.configure(text=f"Loaded {len(text.split())} words from file. Save verified next.")

    def _save(self):
        text = self.text.get("1.0", "end").strip()
        try:
            docs = core.build_documents(
                text, self.vars["patterns"].get(),
                self.vars["context"].get(),
                self.vars["content"].get(), self.consent.get(), source="overlay")
            done = []
            for kind, doc in docs.items():
                path = core.save_verified(self.docs_dir(), kind, doc)
                self.saved[kind] = path
                self._refresh_eyes()
                done.append(kind)
            self.status.configure(text="Saved verified: " + ", ".join(done) +
                                  ". Eye opens the document.")
        except Exception as e:
            self._message("warning", "Oliver", str(e))
            self.status.configure(text="Not saved: " + str(e))

    def _refresh_eyes(self):
        # Grey closed eye until that row has a verified saved document,
        # then open eye. Works across restarts via latest_document.
        for kind, eyes in getattr(self, "eyes", {}).items():
            path = core.eye_open(self.docs_dir(), kind, self.saved)
            if path:
                self.saved[kind] = path
            alive = []
            for eye in eyes:
                if not eye.winfo_exists():
                    continue
                alive.append(eye)
                if path:
                    eye.configure(text=core.EYE_OPEN, fg=INK)
                else:
                    eye.configure(text=core.EYE_CLOSED, fg="#9aa5ad")
            self.eyes[kind] = alive

    def _open_doc(self, kind):
        # Eye opens exactly that row document text file: patterns eye
        # shows patterns captured, context eye context, content eye words.
        path = core.eye_open(self.docs_dir(), kind, self.saved)
        if path and os.path.exists(path):
            self.saved[kind] = path
            # v2.8: .md eye documents open in Notepad, not the
            # Windows .md default app (Antigravity on the user PC).
            command = core.document_open_command(path, sys.platform)
            opened_in = ""
            try:
                if command:
                    subprocess.Popen(
                        command, stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        **core.no_window_kwargs(sys.platform))
                    if command[0] == core.NOTEPAD_EXE:
                        opened_in = " in Notepad"
                elif hasattr(os, "startfile"):
                    os.startfile(path)
                else:
                    subprocess.Popen(
                        ["xdg-open", path], stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        **core.no_window_kwargs(sys.platform))
            except OSError:
                if hasattr(os, "startfile"):
                    os.startfile(path)
                    opened_in = ""
                else:
                    raise
            self.status.configure(
                text="Opened " + kind + " document" + opened_in +
                ": " + os.path.basename(path))
        else:
            self._refresh_eyes()
            self.status.configure(text="No " + kind + " document saved yet. "
                                  "Capture, tick the row, Save verified.")

    def _foreground_program(self):
        """Program name of the foreground window, in-process.
        No subprocess, no black window. Unknown: empty string."""
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            kernel32 = ctypes.windll.kernel32
            hwnd = user32.GetForegroundWindow()
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return ""
            handle = kernel32.OpenProcess(0x1000, False, pid.value)
            if not handle:
                return ""
            try:
                buf = ctypes.create_unicode_buffer(1024)
                size = wintypes.DWORD(1024)
                if kernel32.QueryFullProcessImageNameW(
                        handle, 0, buf, ctypes.byref(size)):
                    return os.path.basename(buf.value)
                return ""
            finally:
                kernel32.CloseHandle(handle)
        except Exception:
            return ""

    def _window_title(self):
        try:
            import ctypes
            hwnd = ctypes.windll.user32.GetForegroundWindow()
            buf = ctypes.create_unicode_buffer(256)
            ctypes.windll.user32.GetWindowTextW(hwnd, buf, 256)
            return buf.value
        except Exception:
            return ""

    def _refresh_auto_ui(self):
        # State clearly shown: Start button label/colour, Pause pressed
        # in when paused, full status text wrapped, never cut off.
        if not hasattr(self, "auto_btn"):
            return
        st = core.auto_state(self.auto_on, self.auto_paused)
        # Auto capture: same light blue off, red while capturing,
        # yellow paused. Walk/Talk stay light blue, active deeper.
        # Buttons coloured inside with Oeliver colours: warm gold
        # tint fill, gold rim, olive-deep label; active = red
        # silk border and label. Auto capture red silk fill while
        # capturing, yellow paused.
        self._pill_colour(self.auto_btn,
                          core.BUTTON_FILL if st == "OFF" else
                          ("#eab308" if st == "PAUSED" else core.SPLASH_SILK),
                          core.SPLASH_LABEL if st != "ON" else "white",
                          core.CAPTURE_OUTLINE, core.CAPTURE_OUTLINE_WIDTH)
        for btn, mode in ((self.walk_btn, "walk"),
                          (self.content_btn, "content"),
                          (self.context_btn, "context")):
            active = self.mode == mode
            self._pill_colour(btn, core.BUTTON_FILL,
                              core.SPLASH_SILK if active else core.SPLASH_LABEL,
                              core.SPLASH_SILK if active else core.BUTTON_BORDER,
                              3 if active else 2)
        self._pill_text(self.pause_btn,
                        "Resume" if self.auto_paused else "Pause")
        self._pill_colour(self.pause_btn,
                          "#eab308" if self.auto_paused
                          else core.BUTTON_FILL,
                          core.SPLASH_LABEL,
                          core.HOVER_BORDER if self.auto_paused
                          else core.BUTTON_BORDER,
                          3 if self.auto_paused else 2)
        self._pill_colour(self.stop_btn, core.BUTTON_FILL,
                          core.SPLASH_LABEL,
                          core.SPLASH_SILK if st != "OFF"
                          else core.BUTTON_BORDER,
                          3 if st != "OFF" else 2)
        self.auto_status.configure(
            text=core.auto_status_line(self.auto_on, self.auto_paused,
                                       self.auto_count,
                                       folder=self.docs_dir()))
        self._refresh_indicator()

    def _auto_start(self):
        # Auto capture button in the top row. Consent + red warning
        # gate before on. Press again while on: stops.
        if self.auto_on and not self.auto_paused:
            self._auto_stop(); return
        if self.auto_on and self.auto_paused:
            self._auto_pause(); return
        self.auto_var.set(True)
        self._auto_toggle()

    def _auto_toggle(self):
        if not self.auto_var.get():
            self._auto_stop(); return
        if not self.consent.get():
            self.auto_var.set(False)
            self._red_warning(core.AUTO_WARNING +
                "\n\nTick I consent first, then press Auto capture.")
            self._refresh_auto_ui()
            self.auto_status.configure(
                text="Auto capture OFF. Tick I consent above, then press Capture.")
            return
        if not self._red_warning(core.AUTO_WARNING):
            self.auto_var.set(False); self._refresh_auto_ui(); return
        self.auto_on = True; self.auto_paused = False
        self._last_hash = None; self._last_frame_hash = None
        self._set_button_colour()  # button turns red: auto capture on
        self._refresh_auto_ui()
        self.root.after(50, self._auto_poll)

    def _auto_pause(self):
        if not self.auto_on:
            self.auto_status.configure(
                text="Auto capture is OFF. Press Capture first.")
            return
        self.auto_paused = not self.auto_paused
        self._set_button_colour()  # paused blue silk, resumed red
        self._refresh_auto_ui()

    def _auto_stop(self):
        self.auto_on = False; self.auto_paused = False
        if hasattr(self, "auto_var"): self.auto_var.set(False)
        self._set_button_colour()  # back to blue silk when stopped/off
        self._refresh_auto_ui()
        if hasattr(self, "auto_status") and self.auto_count:
            self.auto_status.configure(
                text=f"Auto capture OFF. {self.auto_count} captures saved. "
                     + core.saving_to_line(self.docs_dir()) +
                     " Press Capture to turn it on again.")

    def _start_capture_worker(self):
        self._capture_busy = True
        threading.Thread(target=self._auto_capture_worker,
                         daemon=True).start()

    def _screen_frame_hash(self):
        """Tiny screen thumbnail hash, in-process Windows GDI.
        No subprocess, no black window, no picture saved. Oliver
        panel, corner icon and taskbar are masked out so the
        flashing indicator and clock never trigger a read.
        Returns None when the frame check is unavailable; the
        caller then falls back to the capture-every-seconds poll."""
        if sys.platform != "win32":
            return None
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32
            sw = user32.GetSystemMetrics(0)
            sh = user32.GetSystemMetrics(1)
            tw, th = core.FRAME_THUMB_W, core.FRAME_THUMB_H
            screen_dc = user32.GetDC(None)
            mem_dc = gdi32.CreateCompatibleDC(screen_dc)
            bmp = gdi32.CreateCompatibleBitmap(screen_dc, tw, th)
            old = gdi32.SelectObject(mem_dc, bmp)
            try:
                gdi32.SetStretchBltMode(mem_dc, 4)  # HALFTONE
                if not gdi32.StretchBlt(mem_dc, 0, 0, tw, th,
                                        screen_dc, 0, 0, sw, sh,
                                        0x00CC0020):  # SRCCOPY
                    return None
                class BITMAPINFOHEADER(ctypes.Structure):
                    _fields_ = [("biSize", wintypes.DWORD),
                                ("biWidth", wintypes.LONG),
                                ("biHeight", wintypes.LONG),
                                ("biPlanes", wintypes.WORD),
                                ("biBitCount", wintypes.WORD),
                                ("biCompression", wintypes.DWORD),
                                ("biSizeImage", wintypes.DWORD),
                                ("biXPelsPerMeter", wintypes.LONG),
                                ("biYPelsPerMeter", wintypes.LONG),
                                ("biClrUsed", wintypes.DWORD),
                                ("biClrImportant", wintypes.DWORD)]
                bmi = BITMAPINFOHEADER()
                bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bmi.biWidth = tw; bmi.biHeight = -th  # top-down
                bmi.biPlanes = 1; bmi.biBitCount = 32
                buf = ctypes.create_string_buffer(tw * th * 4)
                if not gdi32.GetDIBits(mem_dc, bmp, 0, th, buf,
                                       ctypes.byref(bmi), 0):
                    return None
                rects = []
                for win in (self.panel, self.root):
                    try:
                        if win is not None and win.winfo_exists() and \
                                win.winfo_viewable():
                            x0 = win.winfo_rootx() * tw // max(sw, 1)
                            y0 = win.winfo_rooty() * th // max(sh, 1)
                            x1 = (win.winfo_rootx() +
                                  win.winfo_width()) * tw // max(sw, 1)
                            y1 = (win.winfo_rooty() +
                                  win.winfo_height()) * th // max(sh, 1)
                            rects.append((x0, y0, x1 + 1, y1 + 1))
                    except tk.TclError:
                        pass
                masked = core.mask_frame_pixels(buf.raw, tw, th, rects)
                return core.frame_hash(masked)
            finally:
                gdi32.SelectObject(mem_dc, old)
                gdi32.DeleteObject(bmp)
                gdi32.DeleteDC(mem_dc)
                user32.ReleaseDC(None, screen_dc)
        except Exception:
            return None

    def _auto_poll(self):
        # Screen check up to 10 frames/sec. UIA/OCR runs only
        # when the screen changed; unchanged frames deduped.
        # Frames counted on the capturing indicator.
        if not self.auto_on:
            return
        consent = self.consent.get() if hasattr(self, "consent") else False
        if not consent:
            self._auto_stop()
            self.status.configure(text="Auto capture stopped. Consent unticked.")
            return
        never = core.never_capture_match(
            self._window_title(), self.settings.get("never_capture", ""))
        if never and not self.auto_paused:
            self.auto_status.configure(
                text="Never capture: " + never +
                " window skipped, nothing saved.")
            self._last_frame_hash = None
        elif not self.auto_paused:
            self.frames_checked += 1
            frame = self._screen_frame_hash()
            if frame is None:
                # Frame check unavailable: fall back to reading
                # every capture-seconds, still deduped by text.
                now = time.time()
                if not self._capture_busy and now - \
                        self._last_fallback_at >= \
                        core.capture_seconds(self.settings):
                    self._last_fallback_at = now
                    self.frames_changed += 1
                    self._start_capture_worker()
            elif core.screen_changed(self._last_frame_hash, frame):
                self._last_frame_hash = frame
                self.frames_changed += 1
                if not self._capture_busy:
                    self._start_capture_worker()
            else:
                self._last_frame_hash = frame  # dedupe: no read
            self._refresh_indicator()
        self.root.after(core.FRAME_CHECK_MS, self._auto_poll)

    def _run_reader(self, script_name, timeout, extra_args=()):
        script = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              script_name)
        try:
            # CREATE_NO_WINDOW: no black PowerShell console
            # flashing open/closed on every capture (PC bug).
            r = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
                 "-File", script] + list(extra_args),
                capture_output=True, text=True, timeout=timeout,
                **core.no_window_kwargs(sys.platform))
            return r.stdout, r.stderr, r.returncode
        except Exception as e:
            return "", "BLOCKED: PowerShell did not run: " + str(e), 3

    def _auto_capture_worker(self):
        # Fast path: UI Automation reads active window text directly,
        # no picture. OCR screen fallback only when UIA gives too
        # little text or is BLOCKED. Time the whole capture in ms.
        t0 = time.perf_counter()
        self._capture_seq += 1
        seq = self._capture_seq
        keep_jpg = (self.settings.get("capture_mode") == "save_images"
                    and core.keep_image_this_capture(seq))
        raw, uia_err, uia_code = self._run_reader("uia_read.ps1", 20)
        text = core.clean_screen_text(raw)
        if core.choose_capture_method(text) == "UIA" and not uia_code:
            method, note, blocked = "UIA", "", ""
            if keep_jpg:
                # Tenth capture: take the JPG even though UIA read
                # the text, so every tenth image is really kept.
                self._run_reader("screen_ocr.ps1", 60,
                    ("-SaveImageDir",
                     os.path.join(self.docs_dir(), "images")))
        else:
            if uia_code:
                note = core.uia_blocked_message(uia_err, uia_code) + " OCR fallback used."
            else:
                note = ("UIA gave too little text (" +
                        str(core.word_count(text)) + " words). OCR fallback used.")
            extra = ()
            if keep_jpg:
                extra = ("-SaveImageDir",
                         os.path.join(self.docs_dir(), "images"))
            raw2, ocr_err, ocr_code = self._run_reader(
                "screen_ocr.ps1", 60, extra)
            text, method, note2, blocked = core.resolve_capture(
                text, core.clean_screen_text(raw2), ocr_code, ocr_err)
            if note2:
                note = note + " " + note2
        ms = (time.perf_counter() - t0) * 1000.0
        self._capture_busy = False
        try:
            self.root.after(0, lambda: self._auto_capture_done(
                text, method, ms, note, blocked, keep_jpg))
        except tk.TclError:
            pass

    def _auto_capture_done(self, text, method, ms, note, blocked, keep_jpg=False):
        if not self.auto_on or self.auto_paused:
            return
        if blocked:
            self.auto_status.configure(text=blocked + " Capture keeps going.")
            self._refresh_indicator()
            return
        consent = self.consent.get() if hasattr(self, "consent") else False
        if not core.should_auto_capture(self._last_hash, text, self.auto_on,
                                       self.auto_paused, consent):
            if note:
                self.auto_status.configure(text="CAPTURING - " + str(self.auto_count) + " captures. " + note)
            self._refresh_indicator()
            return
        self._last_hash = core.text_hash(text)
        try:
            title = self._window_title()
            source = (title or "screen")
            program = self._foreground_program()
            marker = ""
            if core.window_changed(
                    getattr(self, "_last_window_key", None),
                    program, title):
                # Program/window changed: stamp the document.
                marker = core.program_marker(program, title)
                self._last_window_key = (program.strip(), title.strip())
            words = len(text.split())
            docs = core.auto_documents(
                text, self.vars["context"].get(), self.vars["content"].get(),
                consent, source + " (" + method + ")", marker=marker)
            for kind, doc in docs.items():
                self.saved[kind] = core.save_verified(self.docs_dir(), kind, doc)
                self._refresh_eyes()
            self.auto_count += 1
            kinds = ", ".join(docs)
            last = core.last_capture_line(self.auto_count, source, words,
                                          kinds, method, ms)
            tail = " Patterns only, words discarded." if kinds == "patterns" else ""
            if self.settings.get("capture_mode") == "save_images":
                if keep_jpg:
                    tail += " Tenth capture: JPG kept."
                else:
                    tail += " Scanned, image deleted. Every tenth JPG kept."
            elif method == "OCR":
                tail += (" Screenshot converted to text at capture, "
                         "image deleted. No screenshot folder.")
            if marker:
                tail += " " + marker
            if note:
                tail += " " + note
            self.auto_status.configure(
                text="Auto capturing. " + last + tail + " " +
                core.saving_to_line(self.docs_dir()))
            self._refresh_indicator()  # count updates every capture
        except Exception as e:
            self.auto_status.configure(text="Auto capture not saved: " + str(e))
        text = ""  # exact words discarded after extraction

if __name__ == "__main__":
    Oliver()
