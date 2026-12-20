"""Reads the text that is selected in the app in front, on Windows.

Windows has no call for "the selected text". Like other tools, this presses
the copy keys for the user, reads what arrived on the clipboard, and then puts
back what was on the clipboard before.

Some apps keep the selection to themselves and ignore the copy keys. Claude
Code in its fullscreen mode is one: it draws its own selection and copies it
to the clipboard when the mouse is let go. So when the copy keys bring
nothing, the text already on the clipboard is used.

orb_windows.py uses selected_text().
"""

import ctypes
import time
from ctypes import wintypes

user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE
user32.EnumClipboardFormats.argtypes = [wintypes.UINT]
user32.keybd_event.argtypes = [wintypes.BYTE, wintypes.BYTE, wintypes.DWORD, ctypes.c_void_p]
kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HANDLE
kernel32.GlobalFree.argtypes = [wintypes.HANDLE]
kernel32.GlobalLock.argtypes = [wintypes.HANDLE]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HANDLE]
kernel32.GlobalSize.argtypes = [wintypes.HANDLE]
kernel32.GlobalSize.restype = ctypes.c_size_t

CONTROL, INSERT = 0x11, 0x2D
MODIFIERS = (0x10, 0x11, 0x12, 0x5B, 0x5C)   # Shift, Control, Alt and both Windows keys
KEY_UP, EXTENDED_KEY = 0x0002, 0x0001
TEXT = 13                                    # the clipboard format for text
# Formats that are drawing objects, not blocks of memory: they cannot be copied
# byte for byte. Windows makes the bitmap again from the picture data that is kept.
NOT_MEMORY = {2, 3, 9, 14, 0x80, 0x82, 0x83, 0x8E}
MOST_KEPT = 64 * 1024 * 1024                 # bytes; a larger clipboard is left alone
RELEASE_WAIT = 2.0                           # seconds to let go of the hotkey
COPY_WAIT = 0.4                              # seconds for the app to answer the copy keys


def keys_released(key: int) -> bool:
    """Wait until the hotkey is let go. Held keys would turn the copy keys into another shortcut."""
    end = time.monotonic() + RELEASE_WAIT
    while any(user32.GetAsyncKeyState(held) & 0x8000 for held in (*MODIFIERS, key)):
        if time.monotonic() > end:
            return False
        time.sleep(0.01)
    return True


def open_clipboard() -> bool:
    for _ in range(30):   # another app may hold it for a moment
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.01)
    return False


def keep() -> list[tuple[int, bytes]] | None:
    """Everything on the clipboard, one entry per format. None if it cannot all be kept."""
    if not open_clipboard():
        return None
    try:
        kept, total, kind = [], 0, user32.EnumClipboardFormats(0)
        while kind:
            if kind not in NOT_MEMORY and not 0x300 <= kind <= 0x3FF:   # 0x300-0x3FF: more drawing objects
                block = user32.GetClipboardData(kind)
                size = kernel32.GlobalSize(block) if block else 0
                address = kernel32.GlobalLock(block) if size else None
                if address:
                    kept.append((kind, ctypes.string_at(address, size)))
                    kernel32.GlobalUnlock(block)
                    total += size
                    if total > MOST_KEPT:
                        return None
            kind = user32.EnumClipboardFormats(kind)
        return kept
    finally:
        user32.CloseClipboard()


def put_back(kept: list[tuple[int, bytes]]):
    """Make the clipboard hold what keep() found."""
    if not open_clipboard():
        return
    try:
        user32.EmptyClipboard()
        for kind, data in kept:
            block = kernel32.GlobalAlloc(0x0002, len(data))   # movable memory, as the clipboard asks
            address = kernel32.GlobalLock(block) if block else None
            if not address:
                continue
            ctypes.memmove(address, data, len(data))
            kernel32.GlobalUnlock(block)
            if not user32.SetClipboardData(kind, block):      # on success the clipboard owns the memory
                kernel32.GlobalFree(block)
    finally:
        user32.CloseClipboard()


def text_on_clipboard() -> str:
    if not open_clipboard():
        return ""
    try:
        block = user32.GetClipboardData(TEXT)
        address = kernel32.GlobalLock(block) if block else None
        if not address:
            return ""
        try:
            return ctypes.wstring_at(address)
        finally:
            kernel32.GlobalUnlock(block)
    finally:
        user32.CloseClipboard()


def press_copy():
    """Control+Insert, not Control+C. Both copy in nearly every app, but in a
    terminal with nothing selected Control+C stops the program that is running."""
    user32.keybd_event(CONTROL, 0, 0, None)
    user32.keybd_event(INSERT, 0, EXTENDED_KEY, None)
    user32.keybd_event(INSERT, 0, EXTENDED_KEY | KEY_UP, None)
    user32.keybd_event(CONTROL, 0, KEY_UP, None)


def selected_text(hotkey_key: int) -> str:
    """The text selected in the app in front. Without one, the text on the clipboard.

    `hotkey_key` is the letter of the hotkey that asked for it. The clipboard
    ends as it began. If it cannot be kept first, nothing is copied at all.
    """
    if not keys_released(hotkey_key):
        return ""
    kept = keep()
    if kept is None:
        return ""
    before = user32.GetClipboardSequenceNumber()   # goes up each time the clipboard changes
    press_copy()
    end = time.monotonic() + COPY_WAIT
    while user32.GetClipboardSequenceNumber() == before:
        if time.monotonic() > end:
            return text_on_clipboard().strip()     # the app copied nothing: see the top of this file
        time.sleep(0.01)
    time.sleep(0.05)                               # the app may still be adding formats
    text = text_on_clipboard()
    put_back(kept)
    return text.strip()
