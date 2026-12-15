"""Register global hotkeys on a dedicated Win32 message-pump thread."""
import ctypes
import os
import threading
from ctypes import wintypes

DEFAULTS = {
    "toggle": "Ctrl+Alt+Space",
    "stop": "Ctrl+Alt+S",
    "add": "Ctrl+Alt+Up",
    "subtract": "Ctrl+Alt+Down",
    "visibility": "Ctrl+Alt+H",
    "unlock": "Ctrl+Alt+L",
}


def parse_hotkey(value):
    tokens = [token.strip().upper() for token in value.split("+")]
    if len(tokens) < 2:
        raise ValueError("A modifier is required")
    modifiers = {"ALT": 1, "CTRL": 2, "SHIFT": 4, "WIN": 8}
    mask = 0
    for token in tokens[:-1]:
        if token not in modifiers:
            raise ValueError("Unknown modifier: " + token)
        mask |= modifiers[token]
    key = tokens[-1]
    special = {"SPACE": 0x20, "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27}
    if key in special:
        vk = special[key]
    elif len(key) == 1 and key in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789":
        vk = ord(key)
    elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 12:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError("Unsupported key: " + key)
    return mask, vk


class Hotkeys:
    def __init__(self, bindings, events):
        self.bindings = bindings.copy()
        self.events = events
        self.stop_event = threading.Event()
        self.thread = None
        self.thread_id = None
        self.queue_ready = threading.Event()

    def start(self):
        if os.name != "nt":
            return
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def close(self):
        self.stop_event.set()
        if self.thread and self.thread.is_alive():
            if self.queue_ready.wait(0.5) and self.thread_id is not None:
                user32 = ctypes.WinDLL("user32", use_last_error=True)
                user32.PostThreadMessageW.argtypes = (wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
                user32.PostThreadMessageW.restype = wintypes.BOOL
                user32.PostThreadMessageW(self.thread_id, 0x0012, 0, 0)
            self.thread.join(0.5)

    def _run(self):
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        registered = {}
        msg = wintypes.MSG()
        # Ensure this thread has a message queue before accepting WM_QUIT.
        user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, 0)
        self.thread_id = ctypes.WinDLL("kernel32").GetCurrentThreadId() & 0xffffffff
        self.queue_ready.set()
        try:
            for identifier, (action, value) in enumerate(self.bindings.items(), 1):
                try:
                    mask, key = parse_hotkey(value)
                    if user32.RegisterHotKey(None, identifier, mask | 0x4000, key):
                        registered[identifier] = action
                    else:
                        self.events.put(("error", "Hotkey unavailable: " + value))
                except ValueError as exc:
                    self.events.put(("error", str(exc)))
            while not self.stop_event.is_set():
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result <= 0:
                    break
                if msg.message == 0x0312 and msg.wParam in registered:
                    self.events.put(("action", registered[msg.wParam]))
        finally:
            for identifier in registered:
                user32.UnregisterHotKey(None, identifier)
