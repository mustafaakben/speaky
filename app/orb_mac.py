"""The macOS side of the Speaky orb: screen corner, Spaces, first click and hotkey.

orb.py uses corner_position(), window_and_screen() and setup(); orb_windows.py
has the same three for Windows.
"""

import json
import threading
import time

import AppKit
import objc
import webview
from PyObjCTools import AppHelper
from quickmachotkey import mask, quickHotKey
from quickmachotkey.constants import controlKey, kVK_ANSI_R, kVK_ANSI_S, shiftKey
from webview.platforms.cocoa import BrowserView

from selection_mac import selected_text

ICON = None   # the Dock icon comes from Speaky.app
SHOW_HOTKEY = {"virtualKey": kVK_ANSI_S, "modifierMask": mask(controlKey, shiftKey)}
SPEAK_HOTKEY = {"virtualKey": kVK_ANSI_R, "modifierMask": mask(controlKey, shiftKey)}


def corner_position(width: int, height: int, gap: int) -> tuple[int, int]:
    """Top-left point that puts a window in the bottom-right corner, above the Dock."""
    screen = AppKit.NSScreen.mainScreen()
    full, usable = screen.frame(), screen.visibleFrame()
    x = usable.origin.x + usable.size.width - width - gap
    y = full.size.height - usable.origin.y - height - gap
    return int(x), int(y)


def window_and_screen(window: webview.Window) -> tuple[float, float, float, float]:
    """Left edge and width of the window, then of the screen it is on."""
    frame = window.native.frame()
    screen = (window.native.screen() or AppKit.NSScreen.mainScreen()).frame()
    return frame.origin.x, frame.size.width, screen.origin.x, screen.size.width


def accept_first_click():
    """Let a click on the orb act at once while another app is in front.

    macOS normally spends that first click on bringing the app forward, so
    every button would need two clicks.
    """
    def acceptsFirstMouse_(self, event):
        return True

    objc.classAddMethods(BrowserView.WebKitHost, [acceptsFirstMouse_])


def follow_all_spaces(window: webview.Window):
    """Stay visible on every desktop Space and over full-screen apps."""
    AppHelper.callAfter(
        window.native.setCollectionBehavior_,
        AppKit.NSWindowCollectionBehaviorCanJoinAllSpaces
        | AppKit.NSWindowCollectionBehaviorFullScreenAuxiliary,
    )


def add_hotkeys(window: webview.Window):
    """Global hotkeys: one shows or hides the line, one speaks the text selected in any app."""
    workspace = AppKit.NSWorkspace.sharedWorkspace()
    came_from = None   # the app that was in front when the line was shown
    speaking = threading.Lock()   # one selection at a time

    def show_or_hide():
        nonlocal came_from
        if window.evaluate_js("toggle()") == "shown":
            came_from = workspace.frontmostApplication()
            AppHelper.callAfter(AppKit.NSApp.activateIgnoringOtherApps_, True)
            AppHelper.callAfter(window.native.makeKeyAndOrderFront_, None)
        elif came_from:
            AppHelper.callAfter(came_from.activateWithOptions_, 0)

    def speak_selection():
        if not speaking.acquire(blocking=False):
            return
        try:
            window.evaluate_js("warm()")   # open the connection to Gemini while the text is fetched
            started = time.monotonic()
            text = selected_text(SPEAK_HOTKEY["virtualKey"])
            took = round((time.monotonic() - started) * 1000)
            print(time.strftime("%Y-%m-%d %H:%M:%S"),
                  f"Control+Shift+R: {len(text)} characters read in {took} ms", flush=True)
            if text:   # it joins the queue like any other text, in the expressive voice
                message = json.dumps({"text": text, "mode": "expressive", "from": "Selection"})
                window.evaluate_js(f"void request('/speak', {message})")
        finally:
            speaking.release()

    @quickHotKey(**SHOW_HOTKEY)
    def on_show_hotkey():
        # The hotkey arrives on the main thread, where evaluate_js would wait forever.
        threading.Thread(target=show_or_hide, daemon=True).start()

    @quickHotKey(**SPEAK_HOTKEY)
    def on_speak_hotkey():
        threading.Thread(target=speak_selection, daemon=True).start()


def setup(window: webview.Window):
    """Everything macOS needs once the window is described, before it is shown."""
    accept_first_click()
    window.events.shown += lambda: follow_all_spaces(window)
    add_hotkeys(window)
