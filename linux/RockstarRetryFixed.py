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

No third-party Python modules are required. X11 is accessed through ctypes
(libX11 / libXtst), which is present on virtually every X11 Linux system.
Screen capture falls back to ffmpeg's x11grab when XGetImage is unavailable.
"""

import argparse
import ctypes
import ctypes.util
import datetime
import math
import os
import shutil
import subprocess
import sys
import time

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
_XK_F9 = 0xFFC8
_SUCCESS = 0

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


class X11:
    """Minimal X11/XTest wrapper using only the standard library."""

    def __init__(self):
        lib = ctypes.util.find_library("X11") or "libX11.so.6"
        self.x = ctypes.CDLL(lib)
        self.dpy = None
        self.root = 0
        self.f9_code = 0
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
        self.f9_code = self.x.XKeysymToKeycode(self.dpy, _XK_F9) or 0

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

    def f9_pressed(self):
        if not self.f9_code:
            return False
        keymap = ctypes.create_string_buffer(32)
        self.x.XQueryKeymap(self.dpy, keymap)
        return bool(keymap.raw[self.f9_code // 8] & (1 << (self.f9_code % 8)))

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

    def is_launcher(self, window):
        return "rockstar games launcher" in self.window_title(window).lower()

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
                 on_change=None):
        self.x11 = x11
        self.interval = interval
        self.cooldown = datetime.timedelta(seconds=cooldown_seconds)
        self.cooldown_seconds = cooldown_seconds
        self.threshold = threshold
        self.on_change = on_change or (lambda: None)

        self.enabled = True
        self.f9_was_down = False
        self.next = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)
        self.status = ""
        self.detail = "Hover over Rockstar RETRY"
        self.refresh()

    # ---- UI state --------------------------------------------------------- #

    def _set_detail(self, text):
        if text != self.detail:
            self.detail = text
            self.on_change()

    def refresh(self):
        self.status = "ON - Monitoring" if self.enabled else "OFF - Paused"
        if not self.enabled:
            self.detail = "Clicking stopped"
        elif self.detail in ("Clicking stopped", ""):
            self.detail = "Hover over Rockstar RETRY"
        self.on_change()

    def toggle(self):
        self.enabled = not self.enabled
        self.refresh()

    # ---- monitoring ------------------------------------------------------- #

    def tick(self):
        pressed = self.x11.f9_pressed()
        if pressed and not self.f9_was_down:
            self.toggle()
        self.f9_was_down = pressed

        if not self.enabled:
            return

        try:
            self._monitor()
        except Exception as exc:  # keep the helper alive on transient errors
            self._set_detail("Screen error: " + type(exc).__name__)

    def _monitor(self):
        px, py, window = self.x11.pointer()
        top = self.x11.top_level(window)
        if not self.x11.is_launcher(top):
            self._set_detail("Hover over Rockstar RETRY")
            return

        ratio = self.x11.sample_yellow(px, py)
        now = utcnow()
        if now < self.next:
            secs = math.ceil((self.next - now).total_seconds())
            self._set_detail("Next click in %d s" % secs)
            return

        if ratio < self.threshold:
            self._set_detail("Yellow: %d%% - waiting" % int(ratio * 100))
            return

        # Safety: only click if the pointer stayed put on the same window.
        px2, py2, window2 = self.x11.pointer()
        if (px2, py2) != (px, py) or self.x11.top_level(window2) != top:
            return

        self.x11.click()
        self.next = utcnow() + self.cooldown
        self._set_detail("Clicked - %d s cooldown" % self.cooldown_seconds)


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
        print("Rockstar Retry (headless). Press F9 to toggle. Ctrl+C to quit.",
              flush=True)
        self.changed()
        try:
            while True:
                self.app.tick()
                time.sleep(self.app.interval / 1000.0)
        except KeyboardInterrupt:
            pass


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
    def __init__(self, title="Rockstar Games Launcher", ratio=0.0, move=False):
        self.title = title
        self.ratio = ratio
        self.move = move
        self.f9 = False
        self.clicks = 0

    def f9_pressed(self):
        return self.f9

    def pointer(self):
        return (100, 100, 9)

    def top_level(self, w):
        return 9

    def is_launcher(self, w):
        return "rockstar games launcher" in self.title.lower()

    def sample_yellow(self, x, y):
        return self.ratio

    def click(self):
        self.clicks += 1

    def _is_yellow(self, r, g, b):
        return (r >= 185 and 105 <= g <= 240 and b <= 110 and r > g)


def selftest():
    fake = _FakeX11(title="Rockstar Games Launcher", ratio=0.0)
    app = RetryApp(fake, cooldown_seconds=180)
    assert app.enabled and app.detail == "Hover over Rockstar RETRY"

    fake.ratio = 0.60
    app.tick()
    assert fake.clicks == 1, "should click when enough yellow is present"
    assert app.detail == "Clicked - 180 s cooldown"

    fake.ratio = 0.60
    app.tick()
    assert fake.clicks == 1, "cooldown must prevent a second click"
    assert app.detail.startswith("Next click in ")

    fake.f9 = True
    app.tick()
    assert not app.enabled and app.detail == "Clicking stopped"
    fake.f9 = False
    app.tick()
    fake.f9 = True
    app.tick()
    assert app.enabled, "F9 should toggle back on"

    fake.title = "Some Other Window"
    app.tick()
    assert app.detail == "Hover over Rockstar RETRY"

    assert fake._is_yellow(220, 150, 40)
    assert not fake._is_yellow(100, 100, 40)
    assert not fake._is_yellow(220, 250, 40)
    print("selftest: OK")


# --------------------------------------------------------------------------- #
# Entry point                                                                  #
# --------------------------------------------------------------------------- #

def main(argv=None):
    parser = argparse.ArgumentParser(description="Rockstar Retry helper for Linux")
    parser.add_argument("--headless", action="store_true",
                        help="no GUI; log state changes to stdout")
    parser.add_argument("--interval", type=int, default=1000,
                        help="monitor interval in ms (default: 1000)")
    parser.add_argument("--cooldown", type=int, default=180,
                        help="cooldown after a click in seconds (default: 180)")
    parser.add_argument("--threshold", type=float, default=0.55,
                        help="yellow fraction needed to click (default: 0.55)")
    parser.add_argument("--selftest", action="store_true",
                        help="run internal checks and exit")
    args = parser.parse_args(argv)

    if args.selftest:
        selftest()
        return 0

    try:
        x11 = X11()
    except Exception as exc:
        print("error: %s" % exc, file=sys.stderr)
        print("An X11 (or XWayland) session with libX11 is required.", file=sys.stderr)
        return 1

    app = RetryApp(x11, interval=args.interval,
                   cooldown_seconds=args.cooldown,
                   threshold=args.threshold)

    use_tk = not args.headless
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
