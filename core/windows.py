"""Win32 helpers; import-safe outside Windows."""
import ctypes
import os
from ctypes import wintypes

AVAILABLE = os.name == "nt"
if AVAILABLE:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetAncestor.argtypes = (wintypes.HWND, wintypes.UINT)
    user32.GetAncestor.restype = wintypes.HWND
    user32.SetWindowPos.argtypes = (wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT)
    user32.SetWindowPos.restype = wintypes.BOOL
    get_long = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
    set_long = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
    get_long.argtypes = (wintypes.HWND, ctypes.c_int)
    get_long.restype = ctypes.c_ssize_t
    set_long.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
    set_long.restype = ctypes.c_ssize_t


def hwnd(window):
    return user32.GetAncestor(window.winfo_id(), 2) or window.winfo_id()


def move(window, x, y):
    if AVAILABLE and window.winfo_ismapped():
        if user32.SetWindowPos(hwnd(window), None, int(x), int(y), 0, 0, 0x0015):
            return
    window.geometry(f"+{int(x)}+{int(y)}")


def click_through(window, enabled):
    if not AVAILABLE:
        return False
    handle = hwnd(window)
    style = get_long(handle, -20)
    mask = 0x20
    new_style = style | mask if enabled else style & ~mask
    ctypes.set_last_error(0)
    result = set_long(handle, -20, new_style)
    if result == 0 and ctypes.get_last_error():
        raise ctypes.WinError(ctypes.get_last_error())
    user32.SetWindowPos(handle, None, 0, 0, 0, 0, 0x0027)
    return True
