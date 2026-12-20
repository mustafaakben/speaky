"""The Windows side of the Speaky orb: screen corner, log file, icon and hotkeys.

orb.py uses corner_position(), window_and_screen() and setup(); orb_mac.py has
the same three for macOS.
"""

import ctypes
import faulthandler
import json
import os
import sys
import threading
import time
from ctypes import wintypes
from pathlib import Path

LOG = Path(os.environ["LOCALAPPDATA"]) / "Speaky" / "Speaky.log"

# Started from the shortcut there is no console: what the app prints goes to the log.
# This comes before pywebview is imported, which would send it nowhere instead.
if sys.stderr is None:
    LOG.parent.mkdir(exist_ok=True)
    sys.stdout = sys.stderr = open(LOG, "a", buffering=1, encoding="utf-8")
    faulthandler.enable(sys.stderr)   # a crash inside a sound or window library leaves its trace too

import webview  # noqa: E402

from selection_windows import selected_text  # noqa: E402

ICON = str(Path(__file__).with_name("Speaky.ico"))
CONTROL_ALT = 0x0002 | 0x0001 | 0x4000                                     # no repeat while held
SHOW_HOTKEY = {"number": 1, "key": ord("S"), "name": "Control+Alt+S"}      # show or hide the line
SPEAK_HOTKEY = {"number": 2, "key": ord("R"), "name": "Control+Alt+R"}     # speak the selected text
WM_HOTKEY = 0x0312

# Our own copies of the Windows libraries: the argument types set below must not
# change ctypes.windll, which pywebview calls in its own way to move the window.
user32, gdi32, dwmapi = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.WinDLL("dwmapi")
user32.GetForegroundWindow.restype = wintypes.HWND
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]
user32.MonitorFromWindow.restype = wintypes.HANDLE
user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
user32.GetDpiForWindow.argtypes = [wintypes.HWND]
gdi32.CreateRectRgn.restype = wintypes.HANDLE
dwmapi.DwmEnableBlurBehindWindow.argtypes = [wintypes.HWND, ctypes.c_void_p]

# Windows then shows Speaky on the taskbar as its own app, not as Python.
ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Speaky")
# Without this, Windows reports blurred, scaled-down sizes on a scaled display.
user32.SetProcessDPIAware()


class MonitorInfo(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("full", wintypes.RECT),
                ("usable", wintypes.RECT), ("flags", wintypes.DWORD)]


class BlurBehind(ctypes.Structure):
    _fields_ = [("flags", wintypes.DWORD), ("enable", wintypes.BOOL),
                ("region", wintypes.HANDLE), ("on_maximize", wintypes.BOOL)]


def corner_position(width: int, height: int, gap: int) -> tuple[int, int]:
    """Top-left point that puts a window in the bottom-right corner, above the taskbar."""
    usable = wintypes.RECT()
    user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(usable), 0)   # the main screen's work area
    scale = user32.GetDpiForSystem() / 96                               # Windows pixels per page pixel
    return int(usable.right / scale - width - gap), int(usable.bottom / scale - height - gap)


def handle(window: webview.Window) -> int:
    return window.native.Handle.ToInt64()


def window_and_screen(window: webview.Window) -> tuple[float, float, float, float]:
    """Left edge and width of the window, then of the screen it is on, in page pixels."""
    frame, screen = wintypes.RECT(), MonitorInfo(size=ctypes.sizeof(MonitorInfo))
    user32.GetWindowRect(handle(window), ctypes.byref(frame))
    user32.GetMonitorInfoW(user32.MonitorFromWindow(handle(window), 2), ctypes.byref(screen))   # 2: nearest
    scale = user32.GetDpiForWindow(handle(window)) / 96
    return (frame.left / scale, (frame.right - frame.left) / scale,
            screen.full.left / scale, (screen.full.right - screen.full.left) / scale)


def see_through(window: webview.Window):
    """Make the window clear wherever the page paints nothing, soft shadows included.

    pywebview makes only the page transparent on Windows; the window behind it
    stays grey. Windows blends a window with the desktop once it is told to
    blur an empty part of it, and it reads black as clear.
    """
    from System.Drawing import Color   # loaded by pywebview, which is running by now

    window.native.BackColor = Color.Black
    blur = BlurBehind(flags=0x1 | 0x2, enable=True, region=gdi32.CreateRectRgn(0, 0, -1, -1))
    dwmapi.DwmEnableBlurBehindWindow(handle(window), ctypes.byref(blur))


def keep_corner(window: webview.Window):
    """Put the window's bottom-right corner back where orb.py asked for it.

    pywebview shrinks a frameless window after placing it, which leaves it a
    little above and left of the corner.
    """
    scale = user32.GetDpiForWindow(handle(window)) / 96
    right = (window.initial_x + window.initial_width) * scale
    bottom = (window.initial_y + window.initial_height) * scale
    frame = wintypes.RECT()
    user32.GetWindowRect(handle(window), ctypes.byref(frame))
    user32.SetWindowPos(handle(window), None, int(frame.left + right - frame.right),
                        int(frame.top + bottom - frame.bottom), 0, 0, 0x0001 | 0x0004 | 0x0010)   # move only


def add_hotkeys(window: webview.Window):
    """Global hotkeys: one shows or hides the line, one speaks the text selected in any app."""
    speaking = threading.Lock()   # one selection at a time

    def speak_selection():
        if not speaking.acquire(blocking=False):
            return
        try:
            window.evaluate_js("warm()")   # open the connection to Gemini while the text is fetched
            started = time.monotonic()
            text = selected_text(SPEAK_HOTKEY["key"])
            took = round((time.monotonic() - started) * 1000)
            print(time.strftime("%Y-%m-%d %H:%M:%S"),
                  f"Control+Alt+R: {len(text)} characters read in {took} ms", flush=True)
            if text:   # it joins the queue like any other text, in the expressive voice
                message = json.dumps({"text": text, "mode": "expressive", "from": "Selection"})
                window.evaluate_js(f"void request('/speak', {message})")
        finally:
            speaking.release()

    def listen():
        # Windows sends a hotkey to the thread that registered it.
        for hotkey in (SHOW_HOTKEY, SPEAK_HOTKEY):
            if not user32.RegisterHotKey(None, hotkey["number"], CONTROL_ALT, hotkey["key"]):
                print(f"{hotkey['name']} is used by another app, so that Speaky hotkey is off.", file=sys.stderr)
        came_from = None   # the window that was in front when the line was shown
        message = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message != WM_HOTKEY:
                continue
            if message.wParam == SPEAK_HOTKEY["number"]:
                # On its own thread: it waits for keys and for the other app.
                threading.Thread(target=speak_selection, daemon=True).start()
            elif window.evaluate_js("toggle()") == "shown":
                came_from = user32.GetForegroundWindow()
                user32.SetForegroundWindow(handle(window))
            elif came_from:
                user32.SetForegroundWindow(came_from)

    threading.Thread(target=listen, daemon=True).start()


def setup(window: webview.Window):
    """Everything Windows needs once the window is described, before it is shown."""
    window.events.before_show += lambda: (see_through(window), keep_corner(window))
    add_hotkeys(window)
