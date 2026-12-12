"""Windows display affinity, as documented for SetWindowDisplayAffinity.

Used only by the lab, only on the lab's own harmless demo window.
"""
import ctypes
import sys
from ctypes import wintypes

WDA_NONE = 0x00
WDA_MONITOR = 0x01
WDA_EXCLUDEFROMCAPTURE = 0x11
MIN_EXCLUDE_BUILD = 19041  # Windows 10 version 2004

MODES = {
    WDA_NONE: ("WDA_NONE", "Normal. Capture APIs see the window."),
    WDA_MONITOR: ("WDA_MONITOR", "Content shows on the monitor; captures typically get black."),
    WDA_EXCLUDEFROMCAPTURE: ("WDA_EXCLUDEFROMCAPTURE",
                             "Windows 10 2004+: captures typically omit the window."),
}


def is_windows() -> bool:
    return sys.platform == "win32"


def windows_build() -> int:
    return sys.getwindowsversion().build if is_windows() else 0


def _user32():
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.SetWindowDisplayAffinity.argtypes = [wintypes.HWND, wintypes.DWORD]
    user32.SetWindowDisplayAffinity.restype = wintypes.BOOL
    user32.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowDisplayAffinity.restype = wintypes.BOOL
    return user32


def set_affinity(hwnd: int, mode: int) -> tuple[bool, str]:
    """Apply a mode and return (success, message) with the real Windows error on failure."""
    if mode not in MODES:
        raise ValueError(f"Unknown affinity mode: {mode}")
    if not is_windows():
        return False, "Display affinity exists only on Windows."
    if mode == WDA_EXCLUDEFROMCAPTURE and windows_build() < MIN_EXCLUDE_BUILD:
        return False, f"Needs Windows build {MIN_EXCLUDE_BUILD}+, this is {windows_build()}."
    if _user32().SetWindowDisplayAffinity(hwnd, mode):
        return True, "Windows accepted the request."
    error = ctypes.get_last_error()
    return False, f"Windows refused (error {error}: {ctypes.FormatError(error).strip()})."


def get_affinity(hwnd: int) -> int | None:
    if not is_windows():
        return None
    value = wintypes.DWORD()
    return value.value if _user32().GetWindowDisplayAffinity(hwnd, ctypes.byref(value)) else None
