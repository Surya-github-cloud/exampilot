"""One optional system-wide hotkey that brings the window to the front (RegisterHotKey)."""
import ctypes
import logging
import sys
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter

log = logging.getLogger(__name__)

HOTKEY_ID = 0xE9A1
WM_HOTKEY = 0x0312
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x4000


def parse(sequence: str) -> tuple[int, int] | None:
    """'Ctrl+Alt+E' -> (modifiers, virtual key). Requires Ctrl or Alt plus A-Z, 0-9 or F1-F12."""
    *modifiers, key = [part.strip().upper() for part in sequence.split("+")]
    flags = {"CTRL": MOD_CONTROL, "ALT": MOD_ALT, "SHIFT": MOD_SHIFT}
    if any(m not in flags for m in modifiers):
        return None
    mask = 0
    for modifier in modifiers:
        mask |= flags[modifier]
    if not mask & (MOD_CONTROL | MOD_ALT):
        return None
    if len(key) == 1 and key.isascii() and key.isalnum():
        return mask, ord(key)
    if key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        return mask, 0x6F + int(key[1:])
    return None


class GlobalHotkey(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.registered = False

    def register(self, sequence: str) -> bool:
        self.unregister()
        parsed = parse(sequence) if sequence else None
        if sys.platform != "win32" or not parsed:
            return False
        modifiers, key = parsed
        self.registered = bool(
            ctypes.windll.user32.RegisterHotKey(None, HOTKEY_ID, modifiers | MOD_NOREPEAT, key)
        )
        if not self.registered:
            log.warning("Hotkey %s is already used by another program", sequence)
        return self.registered

    def unregister(self):
        if self.registered:
            ctypes.windll.user32.UnregisterHotKey(None, HOTKEY_ID)
            self.registered = False

    def nativeEventFilter(self, event_type, message):
        if self.registered and bytes(event_type) in (b"windows_generic_MSG",
                                                     b"windows_dispatcher_MSG"):
            msg = wintypes.MSG.from_address(int(message))
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                self.callback()
                return True, 0
        return False, 0
