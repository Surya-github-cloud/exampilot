"""Read-only check of how the assistant's own window is presented to screen capture."""
import ctypes
import sys
from ctypes import wintypes


def window_capture_status(hwnd: int) -> str:
    if sys.platform != "win32":
        return "Not applicable (Windows only)"
    user32 = ctypes.WinDLL("user32")
    user32.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    value = wintypes.DWORD()
    if not user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(value)):
        return "Could not be read"
    if value.value == 0:
        return "Normal: visible to screenshots, recordings and screen sharing"
    return f"Restricted (affinity {value.value:#x}), which ExamPilot does not set"
