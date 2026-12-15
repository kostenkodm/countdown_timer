"""True per-pixel alpha Win32 popup; all calls on the Tk GUI thread."""
import ctypes as C
from ctypes import wintypes as W
import logging
import os

log = logging.getLogger("TransparentTimer")
AVAILABLE = os.name == "nt"

if AVAILABLE:
    u = C.WinDLL("user32", use_last_error=True)
    g = C.WinDLL("gdi32", use_last_error=True)
    k = C.WinDLL("kernel32", use_last_error=True)
    def api(dll, name, result, *args):
        fn = getattr(dll, name)
        fn.restype, fn.argtypes = result, args
        return fn
    H = C.c_void_p
    I, U = C.c_int, C.c_uint
    PROC = C.WINFUNCTYPE(C.c_ssize_t, H, U, W.WPARAM, W.LPARAM)

    class WNDCLASS(C.Structure):
        _fields_ = [("style", U), ("lpfnWndProc", PROC), ("cbClsExtra", I),
                    ("cbWndExtra", I), ("hInstance", H), ("hIcon", H),
                    ("hCursor", H), ("hbrBackground", H),
                    ("lpszMenuName", W.LPCWSTR), ("lpszClassName", W.LPCWSTR)]

    class BITMAPINFO(C.Structure):
        _fields_ = [("size", W.DWORD), ("width", W.LONG), ("height", W.LONG),
                    ("planes", W.WORD), ("bits", W.WORD), ("compression", W.DWORD),
                    ("image_size", W.DWORD), ("xppm", W.LONG), ("yppm", W.LONG),
                    ("used", W.DWORD), ("important", W.DWORD)]

    class BLEND(C.Structure):
        _fields_ = [("op", C.c_ubyte), ("flags", C.c_ubyte),
                    ("alpha", C.c_ubyte), ("format", C.c_ubyte)]

    P = W.POINT
    S = W.SIZE
    default_proc = api(u, "DefWindowProcW", C.c_ssize_t, H, U, W.WPARAM, W.LPARAM)
    register = api(u, "RegisterClassW", W.ATOM, C.POINTER(WNDCLASS))
    module = api(k, "GetModuleHandleW", H, W.LPCWSTR)
    create = api(u, "CreateWindowExW", H, W.DWORD, W.LPCWSTR, W.LPCWSTR, W.DWORD,
                 I, I, I, I, H, H, H, H)
    destroy = api(u, "DestroyWindow", W.BOOL, H)
    show = api(u, "ShowWindow", W.BOOL, H, I)
    position = api(u, "SetWindowPos", W.BOOL, H, H, I, I, I, I, U)
    get_cursor = api(u, "GetCursorPos", W.BOOL, C.POINTER(P))
    capture = api(u, "SetCapture", H, H)
    release = api(u, "ReleaseCapture", W.BOOL)
    get_style = api(u, "GetWindowLongPtrW" if C.sizeof(H)==8 else "GetWindowLongW", C.c_ssize_t, H, I)
    set_style = api(u, "SetWindowLongPtrW" if C.sizeof(H)==8 else "SetWindowLongW", C.c_ssize_t, H, I, C.c_ssize_t)
    get_dc = api(u, "GetDC", H, H)
    release_dc = api(u, "ReleaseDC", I, H, H)
    mem_dc = api(g, "CreateCompatibleDC", H, H)
    delete_dc = api(g, "DeleteDC", W.BOOL, H)
    dib = api(g, "CreateDIBSection", H, H, C.POINTER(BITMAPINFO), U, C.POINTER(H), H, W.DWORD)
    select = api(g, "SelectObject", H, H, H)
    delete = api(g, "DeleteObject", W.BOOL, H)
    update = api(u, "UpdateLayeredWindow", W.BOOL, H, H, C.POINTER(P), C.POINTER(S),
                 H, C.POINTER(P), W.DWORD, C.POINTER(BLEND), W.DWORD)
    _windows = {}
    _registered = False
    _name = "TransparentTimerAlphaOverlay"

    @PROC
    def wndproc(hwnd, msg, wp, lp):
        win = _windows.get(hwnd)
        if win:
            try:
                if msg == 0x21:  # WM_MOUSEACTIVATE
                    return 3  # MA_NOACTIVATE
                if msg == 0x201 and not win.locked:
                    p = P()
                    get_cursor(C.byref(p))
                    win.drag = (p.x-win.x, p.y-win.y)
                    capture(hwnd)
                    return 0
                if msg == 0x200 and win.drag is not None:
                    p = P()
                    get_cursor(C.byref(p))
                    win.move(p.x-win.drag[0], p.y-win.drag[1])
                    return 0
                if msg in (0x202, 0x215) and win.drag is not None:
                    win.drag = None
                    if msg == 0x202:
                        release()
                    win.on_moved()
                    return 0
            except Exception:
                log.exception("Overlay input failed")
        return default_proc(hwnd, msg, wp, lp)

    def register_class():
        global _registered
        if not _registered:
            wc = WNDCLASS()
            wc.lpfnWndProc = wndproc
            wc.hInstance = module(None)
            wc.lpszClassName = _name
            if not register(C.byref(wc)):
                raise C.WinError(C.get_last_error())
            _registered = True


def premultiplied_bgra(image):
    """Windows expects BGRA with RGB multiplied by alpha, not straight RGBA."""
    r, g, b, a = image.convert("RGBa").split()
    from PIL import Image
    return Image.merge("RGBA", (b, g, r, a)).tobytes()


class LayeredWindow:
    def __init__(self, x, y, on_moved):
        if not AVAILABLE:
            raise RuntimeError("Windows is required")
        register_class()
        self.x, self.y = int(x), int(y)
        self.width = self.height = 1
        self.visible = self.locked = False
        self.drag = None
        self.on_moved = on_moved
        # Unowned popup, tool window, topmost, no activation, per-pixel alpha.
        self.handle = create(0x80000 | 0x80 | 0x8 | 0x08000000, _name, "", 0x80000000,
                             self.x, self.y, 1, 1, None, None, module(None), None)
        if not self.handle:
            raise C.WinError(C.get_last_error())
        _windows[self.handle] = self
        self.dc = self.bitmap = self.bits = self.old = None
        self._size = None

    def _free_buffer(self):
        if self.dc and self.old:
            select(self.dc, self.old)
        if self.bitmap:
            delete(self.bitmap)
        if self.dc:
            delete_dc(self.dc)
        self.dc = self.bitmap = self.bits = self.old = None
        self._size = None

    def _buffer(self, w, h):
        if self._size == (w, h):
            return
        self._free_buffer()
        self.dc = mem_dc(None)
        if not self.dc:
            raise C.WinError(C.get_last_error())
        info = BITMAPINFO(size=C.sizeof(BITMAPINFO), width=w, height=-h, planes=1, bits=32)
        ptr = H()
        self.bitmap = dib(self.dc, C.byref(info), 0, C.byref(ptr), None, 0)
        if not self.bitmap or not ptr:
            self._free_buffer()
            raise C.WinError(C.get_last_error())
        self.bits = ptr
        self.old = select(self.dc, self.bitmap)
        if not self.old or self.old == H(-1).value:
            self.old = None
            self._free_buffer()
            raise C.WinError(C.get_last_error())
        self._size = (w, h)

    def render(self, image, opacity=1.0):
        w, h = image.size
        self._buffer(w, h)
        raw = premultiplied_bgra(image)
        C.memmove(self.bits, raw, len(raw))
        dest, src, size = P(self.x, self.y), P(0, 0), S(w, h)
        blend = BLEND(0, 0, round(max(0, min(1, opacity))*255), 1)
        dc = get_dc(None)
        try:
            if not update(self.handle, dc, C.byref(dest), C.byref(size), self.dc,
                          C.byref(src), 0, C.byref(blend), 2):
                raise C.WinError(C.get_last_error())
        finally:
            if dc:
                release_dc(None, dc)
        self.width, self.height = w, h

    def move(self, x, y):
        if position(self.handle, None, int(x), int(y), 0, 0, 0x15):
            self.x, self.y = int(x), int(y)

    def set_locked(self, locked):
        self.locked = bool(locked)
        if self.locked and self.drag is not None:
            self.drag = None
            release()
        style = get_style(self.handle, -20)
        C.set_last_error(0)
        if not set_style(self.handle, -20, style | 0x20 if locked else style & ~0x20) and C.get_last_error():
            raise C.WinError(C.get_last_error())

    def show(self):
        if not self.visible:
            show(self.handle, 4)  # SW_SHOWNOACTIVATE
            self.visible = True

    def hide(self):
        if self.visible:
            show(self.handle, 0)
            self.visible = False

    def close(self):
        if self.handle:
            self._free_buffer()
            _windows.pop(self.handle, None)
            destroy(self.handle)
            self.handle = None

    # Small compatibility surface for the existing monitor/position dialogs.
    def winfo_x(self):
        return self.x
    def winfo_y(self):
        return self.y
    def winfo_ismapped(self):
        return self.visible
    def winfo_reqwidth(self):
        return self.width
    def winfo_reqheight(self):
        return self.height
