#!/usr/bin/env python3
"""
RockstarRetryFixed - Linux port

A small always-on-top helper that watches the cursor, detects the yellow
"RETRY" button of the Rockstar Games Launcher and clicks it automatically,
with a 180 second cooldown between clicks.

Behaviour mirrors the original Windows .NET application:
  * F9 toggles monitoring ON / OFF
  * Only acts while the cursor hovers over the Rockstar Games Launcher
  * Samples a 24x16 region around the cursor (step 2) for "yellow" pixels
  * Clicks when >= 55% of the sampled pixels are yellow
  * Verifies the mouse did not move / change window before clicking
  * 180 s (3 minute) cooldown after a click

Extras: JSON config file, --dry-run, configurable hotkeys, an emergency stop
key, hover confirmation, a click limit and detailed logging.

No third-party Python modules are required. X11 is accessed through ctypes
(libX11 / libXtst), which is present on virtually every X11 Linux system.
Screen capture falls back to ffmpeg's x11grab when XGetImage is unavailable.
"""

import argparse
import ctypes
import ctypes.util
import datetime
import json
import logging
import math
import os
import shutil
import subprocess
import sys
import time

__version__ = "1.2.0"
logger = logging.getLogger("rockstar_retry")

# --------------------------------------------------------------------------- #
# X11 bindings (ctypes)                                                        #
# --------------------------------------------------------------------------- #

class _XImage(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_int),
        ("height", ctypes.c_int),
        ("xoffset", ctypes.c_int),
        ("format", ctypes.c_int),
        ("data", ctypes.c_void_p),
        ("byte_order", ctypes.c_int),
        ("bitmap_unit", ctypes.c_int),
        ("bitmap_bit_order", ctypes.c_int),
        ("bitmap_pad", ctypes.c_int),
        ("depth", ctypes.c_int),
        ("bytes_per_line", ctypes.c_int),
        ("bits_per_pixel", ctypes.c_int),
        ("red_mask", ctypes.c_ulong),
        ("green_mask", ctypes.c_ulong),
        ("blue_mask", ctypes.c_ulong),
        ("obdata", ctypes.c_void_p),
        ("f", ctypes.c_void_p),
    ]


_ZPIXMAP = 2
_ALL_PLANES = 0xFFFFFFFF
_SUCCESS = 0

# Keysyms for the configurable hotkeys.
KEYSYMS = {
    "F8": 0xFFC7, "F9": 0xFFC8, "F10": 0xFFC9,
    "F11": 0xFFCA, "F12": 0xFFCB,
    "Esc": 0xFF1B, "Escape": 0xFF1B,
    "Pause": 0xFF13, "Scroll_Lock": 0xFF14,
}

DEFAULT_CONFIG = {
    "interval": 1000,          # ms between ticks
    "cooldown_seconds": 180,   # wait after each click
    "threshold": 0.55,         # fraction of yellow pixels needed
    "hotkey": "F9",            # toggle monitoring
    "kill_key": "Esc",         # emergency stop
    "launcher_title": "Rockstar Games Launcher",
    "hover_ticks": 1,          # consecutive detections before a click
    "max_clicks": 0,           # 0 = unlimited
    "dry_run": False,          # log decisions without clicking
    "headless": False,         # no GUI
    "verbose": False,          # debug logging
}

CONFIG_FILE = "config.json"

# The exact pixel test used by the Windows build.
_YELLOW_MIN_R = 185
_YELLOW_MIN_G = 105
_YELLOW_MAX_G = 240
_YELLOW_MAX_B = 110

_SAMPLE_W = 24
_SAMPLE_H = 16
_SAMPLE_STEP = 2


def _mask_shift(mask):
    """Return (shift, max_value) for an X11 colour mask."""
    shift = 0
    while mask and not (mask & 1):
        mask >>= 1
        shift += 1
    return shift, mask if mask else 1


def validate_config(cfg):
    """Validate a full settings dict, including values supplied on the CLI."""
    unknown = sorted(set(cfg) - set(DEFAULT_CONFIG))
    if unknown:
        raise ValueError("unknown config key(s): %s" % ", ".join(unknown))
    for key, value in cfg.items():
        expected = type(DEFAULT_CONFIG[key])
        if expected is bool:
            if not isinstance(value, bool):
                raise ValueError("config key %r must be bool" % key)
        elif expected is int:
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError("config key %r must be int" % key)
        elif expected is float:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError("config key %r must be float" % key)
            cfg[key] = float(value)
        elif not isinstance(value, expected):
            raise ValueError("config key %r must be %s" % (key, expected.__name__))
    if cfg["hotkey"] not in KEYSYMS:
        raise ValueError("unsupported hotkey %r (see KEYSYMS)" % cfg["hotkey"])
    if cfg["kill_key"] not in KEYSYMS:
        raise ValueError("unsupported kill_key %r (see KEYSYMS)" % cfg["kill_key"])
    if not 0 <= cfg["threshold"] <= 1:
        raise ValueError("threshold must be between 0 and 1")
    for key in ("interval", "cooldown_seconds", "hover_ticks", "max_clicks"):
        if cfg[key] < 0:
            raise ValueError("%s must be >= 0" % key)
    return cfg


def load_config(path=None, required=False):
    """Load JSON settings, merged over DEFAULT_CONFIG.

    CLI arguments override these values later in main(). A missing default
    config.json is fine; an explicitly requested missing file is an error.
    """
    cfg = dict(DEFAULT_CONFIG)
    if path is None:
        path = CONFIG_FILE
        if not required and not os.path.isfile(path):
            return cfg
    if not os.path.isfile(path):
        raise FileNotFoundError("config file not found: %s" % path)
    with open(path, "r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError("config must be a JSON object")
    cfg.update(data)
    return validate_config(cfg)


class X11:
    """Minimal X11/XTest wrapper using only the standard library."""

    def __init__(self, hotkey="F9", kill_key="Esc"):
        lib = ctypes.util.find_library("X11") or "libX11.so.6"
        self.x = ctypes.CDLL(lib)
        self.dpy = None
        self.root = 0
        self.hotkey = hotkey
        self.kill_key = kill_key
        self._keycodes = {}
        self.xtst = None
        self.ffmpeg = shutil.which("ffmpeg")
        self._setup_prototypes()

        display = os.environ.get("DISPLAY")
        if not display:
            raise RuntimeError("DISPLAY is not set (an X11/XWayland session is required)")
        self.display = display
        self.dpy = self.x.XOpenDisplay(display.encode())
        if not self.dpy:
            raise RuntimeError("could not open X display %s" % display)
        self.root = self.x.XRootWindow(self.dpy, self.x.XDefaultScreen(self.dpy))
        self.screen_w = self.x.XDisplayWidth(self.dpy, self.x.XDefaultScreen(self.dpy))
        self.screen_h = self.x.XDisplayHeight(self.dpy, self.x.XDefaultScreen(self.dpy))

        # Do not let harmless X errors (e.g. a capture outside the root window)
        # terminate the process. XSync below delivers them to this handler.
        self._on_x_error = ctypes.CFUNCTYPE(
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p
        )(lambda display, event: 0)
        self.x.XSetErrorHandler(self._on_x_error)

        xtlib = ctypes.util.find_library("Xtst")
        if xtlib:
            self.xtst = ctypes.CDLL(xtlib)
            self.xtst.XTestFakeButtonEvent.argtypes = [
                ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong
            ]
            self.xtst.XTestFakeButtonEvent.restype = ctypes.c_int

    def _setup_prototypes(self):
        x = self.x
        c = ctypes
        x.XOpenDisplay.argtypes = [c.c_char_p]
        x.XOpenDisplay.restype = c.c_void_p
        x.XCloseDisplay.argtypes = [c.c_void_p]
        x.XCloseDisplay.restype = c.c_int
        x.XDefaultScreen.argtypes = [c.c_void_p]
        x.XDefaultScreen.restype = c.c_int
        x.XRootWindow.argtypes = [c.c_void_p, c.c_int]
        x.XRootWindow.restype = c.c_ulong
        x.XDisplayWidth.argtypes = [c.c_void_p, c.c_int]
        x.XDisplayWidth.restype = c.c_int
        x.XDisplayHeight.argtypes = [c.c_void_p, c.c_int]
        x.XDisplayHeight.restype = c.c_int
        x.XSetErrorHandler.argtypes = [c.c_void_p]
        x.XSetErrorHandler.restype = c.c_void_p
        x.XSync.argtypes = [c.c_void_p, c.c_int]
        x.XSync.restype = c.c_int
        x.XQueryPointer.argtypes = [
            c.c_void_p, c.c_ulong,
            c.POINTER(c.c_ulong), c.POINTER(c.c_ulong),
            c.POINTER(c.c_int), c.POINTER(c.c_int),
            c.POINTER(c.c_int), c.POINTER(c.c_int), c.POINTER(c.c_uint),
        ]
        x.XQueryPointer.restype = c.c_int
        x.XQueryTree.argtypes = [
            c.c_void_p, c.c_ulong,
            c.POINTER(c.c_ulong), c.POINTER(c.c_ulong),
            c.POINTER(c.POINTER(c.c_ulong)), c.POINTER(c.c_uint),
        ]
        x.XQueryTree.restype = c.c_int
        x.XFree.argtypes = [c.c_void_p]
        x.XFree.restype = c.c_int
        x.XFetchName.argtypes = [c.c_void_p, c.c_ulong, c.POINTER(c.c_char_p)]
        x.XFetchName.restype = c.c_int
        x.XGetImage.argtypes = [
            c.c_void_p, c.c_ulong, c.c_int, c.c_int,
            c.c_uint, c.c_uint, c.c_ulong, c.c_int,
        ]
        x.XGetImage.restype = c.POINTER(_XImage)
        x.XDestroyImage.argtypes = [c.POINTER(_XImage)]
        x.XDestroyImage.restype = c.c_int
        x.XFlush.argtypes = [c.c_void_p]
        x.XFlush.restype = c.c_int
        x.XQueryKeymap.argtypes = [c.c_void_p, c.c_char_p]
        x.XQueryKeymap.restype = c.c_int
        x.XKeysymToKeycode.argtypes = [c.c_void_p, c.c_ulong]
        x.XKeysymToKeycode.restype = c.c_ubyte

    def close(self):
        if self.dpy:
            self.x.XCloseDisplay(self.dpy)
            self.dpy = None

    # ---- input state ------------------------------------------------------ #

    def pointer(self):
        root = ctypes.c_ulong()
        child = ctypes.c_ulong()
        rx = ctypes.c_int()
        ry = ctypes.c_int()
        wx = ctypes.c_int()
        wy = ctypes.c_int()
        mask = ctypes.c_uint()
        self.x.XQueryPointer(
            self.dpy, self.root, ctypes.byref(root), ctypes.byref(child),
            ctypes.byref(rx), ctypes.byref(ry), ctypes.byref(wx),
            ctypes.byref(wy), ctypes.byref(mask),
        )
        return rx.value, ry.value, child.value

    def key_pressed(self, name):
        """Return True while the named key is held down."""
        keysym = KEYSYMS.get(name)
        if not keysym:
            return False
        code = self._keycodes.get(name)
        if code is None:
            code = self.x.XKeysymToKeycode(self.dpy, keysym) or 0
            self._keycodes[name] = code
        if not code:
            return False
        keymap = ctypes.create_string_buffer(32)
        self.x.XQueryKeymap(self.dpy, keymap)
        return bool(keymap.raw[code // 8] & (1 << (code % 8)))

    def f9_pressed(self):
        return self.key_pressed("F9")

    def click(self):
        """Left click at the current pointer position."""
        if self.xtst:
            self.xtst.XTestFakeButtonEvent(self.dpy, 1, 1, 0)
            self.xtst.XTestFakeButtonEvent(self.dpy, 1, 0, 0)
            self.x.XFlush(self.dpy)
        else:
            subprocess.run(["xdotool", "click", "1"], check=False,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # ---- window helpers --------------------------------------------------- #

    def top_level(self, window):
        """Walk up to the top-level window, like GetAncestor(root) on Windows."""
        if not window:
            return 0
        current = window
        for _ in range(64):
            root = ctypes.c_ulong()
            parent = ctypes.c_ulong()
            children = ctypes.POINTER(ctypes.c_ulong)()
            count = ctypes.c_uint()
            if not self.x.XQueryTree(self.dpy, current, ctypes.byref(root),
                                     ctypes.byref(parent), ctypes.byref(children),
                                     ctypes.byref(count)):
                break
            if children:
                self.x.XFree(children)
            if not parent.value or parent.value == root.value:
                return current
            current = parent.value
        return current

    def window_title(self, window):
        if not window:
            return ""
        name = ctypes.c_char_p()
        if self.x.XFetchName(self.dpy, window, ctypes.byref(name)) and name.value:
            try:
                title = name.value.decode("utf-8", "replace")
            finally:
                self.x.XFree(name)
            return title
        return ""

    def is_launcher(self, window, title="Rockstar Games Launcher"):
        return title.lower() in self.window_title(window).lower()

    # ---- screen sampling -------------------------------------------------- #

    def _is_yellow(self, r, g, b):
        return (r >= _YELLOW_MIN_R and _YELLOW_MIN_G <= g <= _YELLOW_MAX_G
                and b <= _YELLOW_MAX_B and r > g)

    def _source_rect(self, x, y):
        """Clamp the sampling box so it always lies inside the root window."""
        sx = max(0, min(x - _SAMPLE_W // 2, self.screen_w - _SAMPLE_W))
        sy = max(0, min(y - _SAMPLE_H // 2, self.screen_h - _SAMPLE_H))
        return sx, sy

    def sample_yellow(self, x, y):
        """Return the fraction of yellow pixels in the 24x16 box around (x, y)."""
        try:
            return self._sample_x11(x, y)
        except Exception:
            if self.ffmpeg:
                return self._sample_ffmpeg(x, y)
            raise

    def _sample_x11(self, x, y):
        sx, sy = self._source_rect(x, y)
        img = self.x.XGetImage(
            self.dpy, self.root, sx, sy, _SAMPLE_W, _SAMPLE_H,
            _ALL_PLANES, _ZPIXMAP,
        )
        self.x.XSync(self.dpy, 0)
        if not img:
            raise OSError("XGetImage failed")
        try:
            i = img.contents
            if i.bits_per_pixel < 8 or not i.data:
                raise OSError("unsupported XImage format")
            bpp_bytes = i.bits_per_pixel // 8
            raw = ctypes.string_at(i.data, i.bytes_per_line * i.height)
            rsh, rmax = _mask_shift(i.red_mask)
            gsh, gmax = _mask_shift(i.green_mask)
            bsh, bmax = _mask_shift(i.blue_mask)
            little = (i.byte_order == 0)  # LSBFirst
            total = 0
            yellow = 0
            for py in range(0, i.height, _SAMPLE_STEP):
                row = py * i.bytes_per_line
                for px in range(0, i.width, _SAMPLE_STEP):
                    off = row + px * bpp_bytes
                    value = int.from_bytes(raw[off:off + bpp_bytes],
                                           "little" if little else "big")
                    r = ((value & i.red_mask) >> rsh) * 255 // rmax
                    g = ((value & i.green_mask) >> gsh) * 255 // gmax
                    b = ((value & i.blue_mask) >> bsh) * 255 // bmax
                    total += 1
                    if self._is_yellow(r, g, b):
                        yellow += 1
            if not total:
                return 0.0
            return yellow / total
        finally:
            self.x.XDestroyImage(img)

    def _sample_ffmpeg(self, x, y):
        sx, sy = self._source_rect(x, y)
        display = self.display
        if display.startswith(":"):
            src = display + ".0"
        else:
            src = display
        src = "%s+%d,%d" % (src, sx, sy)
        proc = subprocess.run(
            [self.ffmpeg, "-loglevel", "error", "-f", "x11grab",
             "-framerate", "1", "-video_size", "%dx%d" % (_SAMPLE_W, _SAMPLE_H),
             "-i", src, "-frames:v", "1", "-pix_fmt", "rgb24",
             "-f", "rawvideo", "-"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False,
        )
        raw = proc.stdout
        need = _SAMPLE_W * _SAMPLE_H * 3
        if len(raw) < need:
            raise OSError("ffmpeg capture failed: %s" %
                          proc.stderr.decode("utf-8", "replace").strip())
        total = 0
        yellow = 0
        for py in range(0, _SAMPLE_H, _SAMPLE_STEP):
            for px in range(0, _SAMPLE_W, _SAMPLE_STEP):
                off = (py * _SAMPLE_W + px) * 3
                r, g, b = raw[off], raw[off + 1], raw[off + 2]
                total += 1
                if self._is_yellow(r, g, b):
                    yellow += 1
        return yellow / total if total else 0.0


# --------------------------------------------------------------------------- #
# Application state machine                                                    #
# --------------------------------------------------------------------------- #

def utcnow():
    return datetime.datetime.now(datetime.timezone.utc)


class RetryApp:
    def __init__(self, x11, interval=1000, cooldown_seconds=180, threshold=0.55,
                 hotkey="F9", kill_key="Esc", launcher_title="Rockstar Games Launcher",
                 hover_ticks=1, max_clicks=0, dry_run=False, on_change=None):
        self.x11 = x11
        self.interval = interval
        self.cooldown = datetime.timedelta(seconds=cooldown_seconds)
        self.cooldown_seconds = cooldown_seconds
        self.threshold = threshold
        self.hotkey = hotkey
        self.kill_key = kill_key
        self.launcher_title = launcher_title
        self.hover_ticks = max(1, hover_ticks)
        self.max_clicks = max_clicks
        self.dry_run = dry_run
        self.on_change = on_change or (lambda: None)

        self.enabled = True
        self.hotkey_was_down = False
        self.kill_was_down = False
        self.clicks = 0
        self._hover_streak = 0
        self.next = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
        self.status = ""
        self.detail = self._idle_detail()
        self.refresh()

    # ---- UI state --------------------------------------------------------- #

    def _idle_detail(self):
        if self.dry_run:
            return "Dry run - hover over RETRY"
        return "Hover over Rockstar RETRY"

    def _set_detail(self, text):
        if text != self.detail:
            self.detail = text
            self.on_change()

    def refresh(self):
        self.status = "ON - Monitoring" if self.enabled else "OFF - Paused"
        if not self.enabled:
            self.detail = "Clicking stopped"
        elif self.detail in ("Clicking stopped", "", "Hover over Rockstar RETRY",
                             "Dry run - hover over RETRY",
                             "Stopped by %s" % self.kill_key,
                             "Limit reached - %d clicks" % self.clicks):
            self.detail = self._idle_detail()
        self.on_change()

    def toggle(self):
        self.enabled = not self.enabled
        logger.info("monitoring %s", "enabled" if self.enabled else "disabled")
        self.refresh()

    def stop(self, reason):
        self.enabled = False
        self._set_detail(reason)
        logger.warning("stopped: %s", reason)

    # ---- monitoring ------------------------------------------------------- #

    def tick(self):
        pressed = self.x11.key_pressed(self.hotkey)
        if pressed and not self.hotkey_was_down:
            self.toggle()
        self.hotkey_was_down = pressed

        kill = self.x11.key_pressed(self.kill_key)
        if kill and not self.kill_was_down and self.enabled:
            self.stop("Stopped by %s" % self.kill_key)
        self.kill_was_down = kill

        if not self.enabled:
            return

        try:
            self._monitor()
        except Exception as exc:  # keep the helper alive on transient errors
            logger.warning("monitor error: %s: %s", type(exc).__name__, exc)
            self._set_detail("Screen error: " + type(exc).__name__)

    def _monitor(self):
        px, py, window = self.x11.pointer()
        top = self.x11.top_level(window)
        if not self.x11.is_launcher(top, self.launcher_title):
            self._hover_streak = 0
            self._set_detail(self._idle_detail())
            return

        ratio = self.x11.sample_yellow(px, py)
        logger.debug("yellow %.0f%% (threshold %.0f%%)", ratio * 100,
                     self.threshold * 100)
        now = utcnow()
        if now < self.next:
            secs = math.ceil((self.next - now).total_seconds())
            self._hover_streak = 0
            self._set_detail("Next click in %d s" % secs)
            return

        if ratio < self.threshold:
            self._hover_streak = 0
            self._set_detail("Yellow: %d%% - waiting" % int(ratio * 100))
            return

        # Require N consecutive detections to avoid acting on a flicker.
        self._hover_streak += 1
        if self._hover_streak < self.hover_ticks:
            self._set_detail("Yellow: %d%% - confirming %d/%d" % (
                int(ratio * 100), self._hover_streak, self.hover_ticks))
            return

        # Safety: only click if the pointer stayed put on the same window.
        px2, py2, window2 = self.x11.pointer()
        if (px2, py2) != (px, py) or self.x11.top_level(window2) != top:
            logger.debug("pointer moved or window changed; skipping click")
            self._hover_streak = 0
            return

        if self.max_clicks and self.clicks >= self.max_clicks:
            self.stop("Limit reached - %d clicks" % self.clicks)
            return

        self.clicks += 1
        self.next = utcnow() + self.cooldown
        if self.dry_run:
            logger.info("[DRY RUN] would click #%d (yellow %.0f%%)",
                        self.clicks, ratio * 100)
            self._set_detail("Dry run - would click (%d)" % self.clicks)
        else:
            self.x11.click()
            logger.info("clicked #%d (yellow %.0f%%)", self.clicks, ratio * 100)
            self._set_detail("Clicked - %d s cooldown" % self.cooldown_seconds)
        self._hover_streak = 0


# --------------------------------------------------------------------------- #
# User interfaces                                                              #
# --------------------------------------------------------------------------- #

class HeadlessUI:
    """Console interface, used when tkinter is unavailable or --headless is set."""

    def __init__(self, app):
        self.app = app
        self._shown = None
        self.app.on_change = self.changed

    def changed(self):
        line = "[%s] %s" % (self.app.status, self.app.detail)
        if line != self._shown:
            print(line, flush=True)
            self._shown = line

    def run(self):
        app = self.app
        mode = " [DRY RUN]" if app.dry_run else ""
        print("Rockstar Retry v%s%s (headless). %s toggles, %s stops. Ctrl+C to quit." %
              (__version__, mode, app.hotkey, app.kill_key), flush=True)
        self.changed()
        try:
            while True:
                app.tick()
                time.sleep(app.interval / 1000.0)
        except KeyboardInterrupt:
            pass
        finally:
            print("Clicks this session: %d" % app.clicks, flush=True)


class TkUI:
    """Tkinter GUI matching the original Windows window."""

    def __init__(self, app):
        import tkinter as tk
        self.tk = tk
        self.app = app
        self.root = tk.Tk()
        self.root.title("Rockstar Retry")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        try:
            self.root.iconbitmap(default="")  # avoid a missing-icon warning
        except Exception:
            pass

        width, height = 310, 155
        screen_w = self.root.winfo_screenwidth()
        self.root.geometry("%dx%d+%d+15" % (width, height, max(0, screen_w - 325)))

        self.status = tk.Label(self.root, text="", anchor="center")
        self.status.place(x=10, y=8, width=275, height=27)
        self.detail = tk.Label(self.root, text="", anchor="center")
        self.detail.place(x=10, y=38, width=275, height=28)
        self.button = tk.Button(self.root, text="", command=app.toggle)
        self.button.place(x=88, y=72, width=120, height=26)
        self.info = tk.Label(self.root, text="", anchor="center",
                             font=("Segoe UI", 8))
        self.info.place(x=10, y=108, width=275, height=20)

        try:
            self.font = ("Segoe UI", 11, "bold")
            self.status.configure(font=self.font)
        except Exception:
            pass

        self.app.on_change = self.changed
        self.changed()
        self.root.protocol("WM_DELETE_WINDOW", self.stop)
        self._running = True
        self._schedule()

    def changed(self):
        app = self.app
        self.status.configure(text=app.status)
        self.status.configure(bg="#228B22" if app.enabled else "#B22222")
        self.status.configure(fg="white")
        self.detail.configure(text=app.detail)
        self.button.configure(text="Turn OFF" if app.enabled else "Turn ON")
        extra = "  |  DRY RUN" if app.dry_run else ""
        self.info.configure(text="Clicks: %d%s" % (app.clicks, extra))

    def _schedule(self):
        if not self._running:
            return
        self.app.tick()
        self.root.after(self.app.interval, self._schedule)

    def stop(self):
        self._running = False
        self.root.destroy()

    def run(self):
        self.root.mainloop()


# --------------------------------------------------------------------------- #
# Self test                                                                    #
# --------------------------------------------------------------------------- #

class _FakeX11:
    def __init__(self, title="Rockstar Games Launcher", ratio=0.0):
        self.title = title
        self.ratio = ratio
        self.keys = set()
        self.clicks = 0

    def key_pressed(self, name):
        return name in self.keys

    def pointer(self):
        return (100, 100, 9)

    def top_level(self, w):
        return 9

    def is_launcher(self, w, title="Rockstar Games Launcher"):
        return title.lower() in self.title.lower()

    def sample_yellow(self, x, y):
        return self.ratio

    def click(self):
        self.clicks += 1

    def _is_yellow(self, r, g, b):
        return (r >= 185 and 105 <= g <= 240 and b <= 110 and r > g)


def selftest():
    logging.disable(logging.CRITICAL)  # expected warnings should not clutter output
    # Basic click, cooldown, hotkey toggle and kill switch.
    fake = _FakeX11(ratio=0.60)
    app = RetryApp(fake, cooldown_seconds=180)
    assert app.enabled and app.detail == "Hover over Rockstar RETRY"

    app.tick()
    assert fake.clicks == 1 and app.clicks == 1
    assert app.detail == "Clicked - 180 s cooldown"

    app.tick()
    assert fake.clicks == 1, "cooldown must prevent a second click"
    assert app.detail.startswith("Next click in ")

    fake.keys.add("F9")
    app.tick()
    assert not app.enabled and app.detail == "Clicking stopped"
    fake.keys.discard("F9")
    app.tick()
    fake.keys.add("F9")
    app.tick()
    assert app.enabled, "hotkey should toggle back on"
    fake.keys.discard("F9")

    fake.keys.add("Esc")
    app.tick()
    assert not app.enabled and app.detail == "Stopped by Esc"
    fake.keys.discard("Esc")

    fake.title = "Some Other Window"
    app.tick()
    assert not app.enabled  # kill switch stays engaged until re-enabled

    # Dry run must never call click().
    fake2 = _FakeX11(ratio=0.60)
    dry = RetryApp(fake2, dry_run=True)
    dry.tick()
    assert fake2.clicks == 0 and dry.clicks == 1
    assert dry.detail == "Dry run - would click (1)"

    # Hover confirmation requires two consecutive detections.
    fake3 = _FakeX11(ratio=0.60)
    hover = RetryApp(fake3, hover_ticks=2)
    hover.tick()
    assert fake3.clicks == 0 and "confirming 1/2" in hover.detail
    hover.tick()
    assert fake3.clicks == 1

    # Click limit stops the helper.
    fake4 = _FakeX11(ratio=0.60)
    limited = RetryApp(fake4, max_clicks=1)
    limited.tick()
    limited.next = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
    limited.tick()
    assert not limited.enabled and limited.detail == "Limit reached - 1 clicks"

    # Colour test from the original Windows build.
    assert fake._is_yellow(220, 150, 40)
    assert not fake._is_yellow(100, 100, 40)
    assert not fake._is_yellow(220, 250, 40)

    # Config loading and CLI-style overrides.
    import tempfile
    cfg_dir = tempfile.mkdtemp(prefix="rr-cfg-")
    cfg_path = os.path.join(cfg_dir, "config.json")
    with open(cfg_path, "w", encoding="utf-8") as handle:
        json.dump({"cooldown_seconds": 30, "dry_run": True, "hotkey": "F8"},
                  handle)
    cfg = load_config(cfg_path)
    assert cfg["cooldown_seconds"] == 30 and cfg["dry_run"] is True
    assert cfg["hotkey"] == "F8" and cfg["threshold"] == 0.55
    os.remove(cfg_path)
    os.rmdir(cfg_dir)

    logging.disable(logging.NOTSET)
    print("selftest: OK")


# --------------------------------------------------------------------------- #
# Entry point                                                                  #
# --------------------------------------------------------------------------- #

def main(argv=None):
    parser = argparse.ArgumentParser(description="Rockstar Retry helper for Linux")
    parser.add_argument("--config", help="JSON config file (default: ./config.json if present)")
    parser.add_argument("--headless", action="store_true", default=None,
                        help="no GUI; log state changes to stdout")
    parser.add_argument("--interval", type=int, help="monitor interval in ms")
    parser.add_argument("--cooldown", type=int, help="cooldown after a click in seconds")
    parser.add_argument("--threshold", type=float, help="yellow fraction needed to click")
    parser.add_argument("--hotkey", help="toggle key (F8-F12, Esc, Pause, Scroll_Lock)")
    parser.add_argument("--kill-key", help="emergency stop key")
    parser.add_argument("--launcher-title", help="window title to watch")
    parser.add_argument("--hover-ticks", type=int, help="consecutive detections before clicking")
    parser.add_argument("--max-clicks", type=int, help="stop after N clicks (0 = unlimited)")
    parser.add_argument("--dry-run", action="store_true", default=None,
                        help="log decisions without clicking")
    parser.add_argument("--verbose", action="store_true", default=None,
                        help="show debug decisions")
    parser.add_argument("--version", action="store_true", help="print version and exit")
    parser.add_argument("--selftest", action="store_true",
                        help="run internal checks and exit")
    args = parser.parse_args(argv)

    if args.version:
        print(__version__)
        return 0
    if args.selftest:
        selftest()
        return 0

    try:
        cfg = load_config(args.config, required=bool(args.config))
    except Exception as exc:
        print("config error: %s" % exc, file=sys.stderr)
        return 2

    overrides = {
        "interval": args.interval,
        "cooldown_seconds": args.cooldown,
        "threshold": args.threshold,
        "hotkey": args.hotkey,
        "kill_key": args.kill_key,
        "launcher_title": args.launcher_title,
        "hover_ticks": args.hover_ticks,
        "max_clicks": args.max_clicks,
        "dry_run": args.dry_run,
        "verbose": args.verbose,
        "headless": args.headless,
    }
    cfg.update({key: value for key, value in overrides.items() if value is not None})
    try:
        validate_config(cfg)
    except Exception as exc:
        print("config error: %s" % exc, file=sys.stderr)
        return 2

    logging.basicConfig(
        level=logging.DEBUG if cfg["verbose"] else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )

    try:
        x11 = X11(hotkey=cfg["hotkey"], kill_key=cfg["kill_key"])
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        print("An X11 (or XWayland) session with libX11 is required.", file=sys.stderr)
        return 1

    app = RetryApp(x11, interval=cfg["interval"],
                   cooldown_seconds=cfg["cooldown_seconds"],
                   threshold=cfg["threshold"],
                   hotkey=cfg["hotkey"], kill_key=cfg["kill_key"],
                   launcher_title=cfg["launcher_title"],
                   hover_ticks=cfg["hover_ticks"], max_clicks=cfg["max_clicks"],
                   dry_run=cfg["dry_run"])

    use_tk = not cfg["headless"]
    if use_tk:
        try:
            import tkinter  # noqa: F401
        except ImportError:
            print("tkinter not found - falling back to headless mode", file=sys.stderr)
            use_tk = False

    try:
        if use_tk:
            TkUI(app).run()
        else:
            HeadlessUI(app).run()
    finally:
        x11.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
