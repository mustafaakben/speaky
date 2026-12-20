"""Reads the text that is selected in the app in front, on macOS.

Like selection_windows.py, this presses Command+C for the user, reads what
arrived on the clipboard, and then puts back what was on the clipboard before.

If the frontmost app ignores Command+C (or nothing is selected), the text
already on the clipboard is used instead.

orb_mac.py uses selected_text().
"""

import time

import AppKit
import Quartz

KEY_C = 8
# Left/Right Shift, Control, Option, Command
MODIFIERS = (56, 60, 59, 62, 58, 61, 55, 54)
MOST_KEPT = 64 * 1024 * 1024   # bytes; a larger clipboard is left alone
RELEASE_WAIT = 2.0             # seconds to let go of the hotkey
COPY_WAIT = 0.4                # seconds for the app to answer Command+C


def keys_released(key: int) -> bool:
    """Wait until the hotkey is let go. Held keys would turn Command+C into another shortcut."""
    source = Quartz.kCGEventSourceStateCombinedSessionState
    end = time.monotonic() + RELEASE_WAIT
    while any(Quartz.CGEventSourceKeyState(source, held) for held in (*MODIFIERS, key)):
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def keep(pasteboard) -> list[dict[str, bytes]] | None:
    """Everything on the clipboard, one dict of {type: bytes} per item. None if too large."""
    items = pasteboard.pasteboardItems() or []
    kept, total = [], 0
    for item in items:
        saved = {}
        for kind in item.types() or []:
            data = item.dataForType_(kind)
            if data is not None:
                raw = bytes(data)
                total += len(raw)
                if total > MOST_KEPT:
                    return None
                saved[str(kind)] = raw
        if saved:
            kept.append(saved)
    return kept


def put_back(pasteboard, kept: list[dict[str, bytes]]):
    """Make the clipboard hold what keep() found."""
    pasteboard.clearContents()
    if not kept:
        return
    restored = []
    for saved in kept:
        item = AppKit.NSPasteboardItem.alloc().init()
        for kind, raw in saved.items():
            data = AppKit.NSData.dataWithBytes_length_(raw, len(raw))
            item.setData_forType_(data, kind)
        restored.append(item)
    pasteboard.writeObjects_(restored)


def text_on_clipboard(pasteboard) -> str:
    value = pasteboard.stringForType_(AppKit.NSPasteboardTypeString)
    return str(value) if value else ""


def press_copy():
    """Post Command+C to the frontmost app."""
    source = Quartz.CGEventSourceCreate(Quartz.kCGEventSourceStateHIDSystemState)
    down = Quartz.CGEventCreateKeyboardEvent(source, KEY_C, True)
    up = Quartz.CGEventCreateKeyboardEvent(source, KEY_C, False)
    Quartz.CGEventSetFlags(down, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventSetFlags(up, Quartz.kCGEventFlagMaskCommand)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, down)
    Quartz.CGEventPost(Quartz.kCGHIDEventTap, up)


def selected_text(hotkey_key: int) -> str:
    """The text selected in the app in front. Without one, the text on the clipboard.

    `hotkey_key` is the virtual key code of the hotkey that asked for it. The
    clipboard ends as it began. If it cannot be kept first, nothing is copied.
    """
    if not keys_released(hotkey_key):
        return ""
    pasteboard = AppKit.NSPasteboard.generalPasteboard()
    kept = keep(pasteboard)
    if kept is None:
        return ""
    before = pasteboard.changeCount()
    press_copy()
    end = time.monotonic() + COPY_WAIT
    while pasteboard.changeCount() == before:
        if time.monotonic() > end:
            return text_on_clipboard(pasteboard).strip()
        time.sleep(0.01)
    time.sleep(0.05)   # the app may still be adding formats
    text = text_on_clipboard(pasteboard)
    put_back(pasteboard, kept)
    return text.strip()
