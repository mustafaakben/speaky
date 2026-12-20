"""Speaky orb: a small floating window to type text and hear it.

It starts the Speaky server, then shows the orb in the bottom-right corner,
above every other window. The page it shows is orb.html.
A hotkey shows or hides the text line from any app: Control+Shift+S on
macOS, Control+Alt+S on Windows. Control+Shift+R on macOS (Control+Alt+R on
Windows) speaks the text that is selected in any app.

What differs between the two systems is in orb_mac.py and orb_windows.py.

Run:
    python app/orb.py
"""

import sys
import threading
import time

# First, because on Windows it also sends what the app prints to the log file.
if sys.platform == "darwin":
    import orb_mac as system
else:
    import orb_windows as system

import webview
from webview.window import FixPoint

from server import HOST, PORT, make_server

START_SIZE = (420, 84)   # the open line plus the orb; the page refits it right away
CORNER_GAP = 8           # space between the window and the screen corner
ORB_INSET = 42           # from the window's side edge to the orb's centre: 16 padding + half of 52


def create_window() -> webview.Window:
    width, height = START_SIZE
    x, y = system.corner_position(width, height, CORNER_GAP)
    window = webview.create_window(
        "Speaky",
        f"http://{HOST}:{PORT}/",
        width=width, height=height, x=x, y=y, min_size=(40, 40),
        frameless=True, transparent=True, on_top=True,
        resizable=False, easy_drag=False,   # only the orb drags the window
    )

    def fit(width, height, side):
        """Resize the window to the widget, keeping the orb's bottom corner still.

        `side` is "right" or "left": the end of the window the orb sits at.
        """
        orb_edge = FixPoint.EAST if side == "right" else FixPoint.WEST
        window.resize(int(width), int(height), fix_point=orb_edge | FixPoint.SOUTH)

    def orb_half(side):
        """Tell which half of its screen the orb is in now: "left" or "right"."""
        left, window_width, screen_left, screen_width = system.window_and_screen(window)
        from_left_edge = window_width - ORB_INSET if side == "right" else ORB_INSET
        orb_x = left + from_left_edge
        return "left" if orb_x < screen_left + screen_width / 2 else "right"

    window.expose(fit, orb_half)
    system.setup(window)
    return window


def note(event: str):
    """One dated line in the log, so it shows when Speaky started and how it ended."""
    print(time.strftime("%Y-%m-%d %H:%M:%S"), event, flush=True)


def main():
    server = make_server()   # bound before the window asks for its page
    threading.Thread(target=server.serve_forever, daemon=True).start()
    create_window()
    note("Speaky started")
    webview.start(icon=system.ICON)
    server.RequestHandlerClass.speaker.close()     # no sound is left half played when Python exits
    note("Speaky closed: its window was closed")   # missing after a crash or a kill


if __name__ == "__main__":
    main()
