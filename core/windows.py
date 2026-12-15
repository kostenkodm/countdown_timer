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
    if hasattr(window, 'handle'):
        window.move(x, y)
        return
    if AVAILABLE:
        window.update_idletasks()
        if user32.SetWindowPos(hwnd(window), None, int(x), int(y), 0, 0, 0x0015):
            return
    window.geometry(f"+{int(x)}+{int(y)}")


def click_through(window, enabled):
    if hasattr(window, 'set_locked'):
        window.set_locked(enabled)
        return True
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


def monitors():
    """List work-area rectangles in virtual desktop coordinates."""
    if not AVAILABLE:
        return []
    class MonitorInfo(ctypes.Structure):
        _fields_ = [("cbSize", wintypes.DWORD), ("rcMonitor", wintypes.RECT),
                    ("rcWork", wintypes.RECT), ("dwFlags", wintypes.DWORD)]
    result = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HMONITOR,
                                      wintypes.HDC, ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)
    user32.GetMonitorInfoW.argtypes = (wintypes.HMONITOR, ctypes.POINTER(MonitorInfo))
    user32.GetMonitorInfoW.restype = wintypes.BOOL
    user32.EnumDisplayMonitors.argtypes = (wintypes.HDC, ctypes.POINTER(wintypes.RECT), callback_type, wintypes.LPARAM)
    user32.EnumDisplayMonitors.restype = wintypes.BOOL
    @callback_type
    def callback(monitor, dc, rect, data):
        info = MonitorInfo()
        info.cbSize = ctypes.sizeof(info)
        if user32.GetMonitorInfoW(monitor, ctypes.byref(info)):
            work = info.rcWork
            result.append((work.left, work.top, work.right, work.bottom, bool(info.dwFlags & 1)))
        return True
    user32.EnumDisplayMonitors(None, None, callback, 0)
    return sorted(result, key=lambda m: (not m[4], m[0], m[1]))


def fit_position(x, y, width, height, areas):
    """Keep at least part of the overlay visible; recover after disconnecting a screen."""
    if not areas:
        return x, y
    for left, top, right, bottom, _ in areas:
        if min(x + width, right) - max(x, left) >= min(20, width) and min(y + height, bottom) - max(y, top) >= min(8, height):
            return x, y
    left, top, right, bottom, _ = areas[0]
    return left + max(0, (right - left - width) // 2), top + max(0, (bottom - top - height) // 2)


def dpi_for(window):
    if AVAILABLE:
        fn = getattr(user32, "GetDpiForWindow", None)
        if fn:
            fn.argtypes = (wintypes.HWND,)
            fn.restype = wintypes.UINT
            return fn(window.handle if hasattr(window, "handle") else hwnd(window)) or 96
    return 96


def enable_dpi_awareness():
    if AVAILABLE:
        fn = getattr(user32, "SetProcessDpiAwarenessContext", None)
        if fn:
            fn.argtypes = (ctypes.c_void_p,)
            fn.restype = wintypes.BOOL
            fn(ctypes.c_void_p(-4))  # Per-monitor v2; before creating any HWND.


def monitor_index(x, y, width, height, areas):
    """Prefer the work area with the largest overlap with an overlay."""
    if not areas:
        return 0
    def overlap(area):
        l,t,r,b,_ = area
        return max(0, min(x+width,r)-max(x,l))*max(0,min(y+height,b)-max(y,t))
    return max(range(len(areas)), key=lambda i: overlap(areas[i]))
