# SPDX-License-Identifier: MIT OR Apache-2.0
"""Windows desktop boundary of the harness: processes, focus, scancode keys,
input idle time and screen capture, through documented Win32 calls only.

Everything native goes through `api()`, which host tests replace with a fake.
Nothing here runs on import. The pure helpers (key map, PNG writer, time
conversion) are tested on any host.
"""
import struct
import time
import zlib

# Set-1 scancodes of the physical keys the harness types. Letters, digits,
# space, Return and minus (shift+minus is underscore) sit on the same physical
# keys on the U.S. and Brazilian ABNT2 layouts; the console key is the key left
# of 1 (scancode 0x29), which only the U.S. layout reports as a grave accent.
SCANCODES = dict(zip("1234567890", range(0x02, 0x0C)))
SCANCODES.update(zip("qwertyuiop", range(0x10, 0x1A)))
SCANCODES.update(zip("asdfghjkl", range(0x1E, 0x27)))
SCANCODES.update(zip("zxcvbnm", range(0x2C, 0x33)))
SCANCODES.update({" ": 0x39, "-": 0x0C, ".": 0x34})
KEY_CODES = {character: (code, False) for character, code in SCANCODES.items()}
KEY_CODES["_"] = (0x0C, True)
RETURN = 0x1C
SPACE = 0x39
CONSOLE = 0x29
LEFT_SHIFT = 0x2A
LEFT_ALT = 0x38
CAPS_LOCK = 0x3A
STILL_ACTIVE = 259
# Where the pointer is put, as fractions of the game window's client area, before each title or main menu key: over
# scenery, to the right of and below the menu list. Return acts on the menu item under the pointer when the pointer
# rests on one (CF1 part B, 2026-12-12: a run started with the pointer where the previous run's game had left it, the
# main menu came up with another item highlighted and Return opened it instead of CONTINUE; the same seen under
# Proton). The game may hold the pointer elsewhere: where it ends up is logged, and the key is sent whatever it is.
NEUTRAL_POINT = (0.75, 0.75)
# Title and main menu keys are held this long (the console key's hold, which the game has always taken).
MENU_HOLD = 0.15
EPOCH_AS_FILETIME = 116444736000000000

_API = None


def api():
    """Native binding boundary, replaced entirely by fakes in host tests."""
    global _API
    if _API is None:
        _API = _Native()
    return _API


def filetime_to_epoch(value):
    return (value - EPOCH_AS_FILETIME) / 1e7


def keystrokes(text):
    """(scancode, shift) for every character; refuses anything unmapped."""
    try:
        return [KEY_CODES[character] for character in text]
    except KeyError as error:
        raise ValueError("character has no scancode in the harness map: " + repr(error.args[0])) from None


def basename(path):
    return str(path).replace("/", "\\").rsplit("\\", 1)[-1]


def process_list():
    """{pid: full image path, or the bare image name when the path is unreadable}."""
    native = api()
    result = {}
    for pid, name in native.processes().items():
        result[pid] = native.image_path(pid) or name
    return result


def process_identity(pid):
    """(image path, creation FILETIME as text) of a live process, else None."""
    native = api()
    path, created, alive = native.image_path(pid), native.creation_time(pid), native.alive(pid)
    if not alive or not path or created is None:
        return None
    return (path, str(created))


def process_comm(pid):
    return basename(api().image_path(pid) or "")


def started_at(pid):
    created = api().creation_time(pid)
    return None if created is None else filetime_to_epoch(created)


def front_pid():
    return api().foreground_pid()


def game_windows(pid):
    return api().windows(pid)


def bring_to_front(pid, attempts=10, delay=0.3):
    """Raise a visible top-level window of exactly this PID; verified by front_pid. Returns how many Alt taps it
    took (0 when the game was in front or a plain request raised it)."""
    native = api()
    for attempt in range(attempts):
        if native.foreground_pid() == pid:
            return max(0, attempt - 1)
        windows = native.windows(pid)
        if not windows:
            raise RuntimeError("owned game has no visible window yet")
        # The documented foreground rules let a process that received the last
        # input event take the foreground; a lone Alt tap gives our process
        # that event when a plain request is refused.
        native.activate(windows[0], alt_tap=attempt > 0)
        time.sleep(delay)
        if native.foreground_pid() == pid:
            return attempt
    raise RuntimeError("game window could not be brought to the front")


def pointer():
    """The pointer's screen position (x, y), or None when it cannot be read."""
    return api().cursor()


def park_pointer(pid):
    """Try to put the pointer on the neutral point of the game window's client area. Returns (target, where the
    pointer is afterwards); target is None when the game has no window or no client area to aim at."""
    native = api()
    windows = native.windows(pid)
    rect = native.client_rect(windows[0]) if windows else None
    if not rect or rect[2] <= 0 or rect[3] <= 0:
        return None, native.cursor()
    x, y, width, height = rect
    target = (x + int(width * NEUTRAL_POINT[0]), y + int(height * NEUTRAL_POINT[1]))
    native.set_cursor(*target)
    return target, native.cursor()


def press_key(code, shift=False, hold=0.08, poll=None):
    """One held scancode press (SendInput with KEYEVENTF_SCANCODE). The game
    samples the keyboard per frame, so instantaneous presses can be missed."""
    native = api()
    if shift:
        native.scancode(LEFT_SHIFT, True)
    try:
        if shift:
            time.sleep(0.03)
        native.scancode(code, True)
        try:
            if poll is None:
                time.sleep(hold)
            else:
                remaining = hold
                while remaining > 0:
                    poll()
                    interval = min(.05, remaining)
                    time.sleep(interval)
                    remaining -= interval
                poll()
        finally:
            native.scancode(code, False)
        time.sleep(0.04)
    finally:
        if shift:
            native.scancode(LEFT_SHIFT, False)
            time.sleep(0.03)


def caps_lock_on():
    """Windows' Caps Lock toggle state (GetKeyState, VK_CAPITAL low bit)."""
    return api().caps_lock_on()


def tap_caps_lock():
    """One Caps Lock press and release, sent to whatever has the keyboard: used
    only after the game is gone, to put the lock back as the run found it."""
    native = api()
    native.scancode(CAPS_LOCK, True)
    time.sleep(0.05)
    native.scancode(CAPS_LOCK, False)


def hold_keys(codes, seconds, poll=None, gap=0.03):
    """Hold several scancodes together for `seconds` (SendInput, KEYEVENTF_SCANCODE).

    Keys go down in the given order (a modifier first), `gap` apart, and come up
    in reverse order; `poll` runs about every 20 ms and may raise to cut the hold
    short. Returns monotonic times (ns) of the last key down and the first key up."""
    if not codes or not all(isinstance(code, int) and 0 < code < 0x80 for code in codes):
        raise ValueError("hold needs set-1 scancodes")
    if not 0 < seconds <= 30:
        raise ValueError("hold seconds must be in (0, 30]")
    native = api()
    pressed, down = [], None
    try:
        for position, code in enumerate(codes):
            if position:
                time.sleep(gap)
            native.scancode(code, True)
            pressed.append(code)
        down = time.monotonic_ns()
        end = down + int(seconds * 1e9)
        while True:
            now = time.monotonic_ns()
            if now >= end:
                break
            if poll is not None:
                poll()
            time.sleep(min(0.02, (end - now) / 1e9))
    finally:
        up = time.monotonic_ns()
        for code in reversed(pressed):
            native.scancode(code, False)
    return dict(down_ns=down, up_ns=up, held_s=(up - down) / 1e9)


def idle_seconds():
    return api().idle_milliseconds() / 1000


def input_ticks():
    """(the tick of the last input event in this session, the tick now), GetLastInputInfo's dwTime and
    GetTickCount, both milliseconds since boot modulo 2**32. Input sent with SendInput moves dwTime like a
    person's; the call tells nobody apart."""
    return api().input_ticks()


def interactive_status():
    """Input reaches a window only from the logged-in desktop session (a
    scheduled task with the interactive user's principal), never from SSH."""
    native = api()
    session, desktop = native.session_id(), native.input_desktop()
    return dict(trusted=bool(session and desktop), api="ProcessIdToSessionId+OpenInputDesktop",
                session=session, input_desktop=desktop)


def error_report_windows():
    """Visible windows of the Windows error reporter, which can sit over the game."""
    native = api()
    return [pid for pid, name in native.processes().items()
            if name.casefold() == "werfault.exe" and native.windows(pid)]


def keyboard_layout(pid):
    native = api()
    windows = native.windows(pid)
    return native.layout(windows[0]) if windows else None


def terminate(pid, identity, check):
    """Close then terminate one process whose identity is rechecked before each act."""
    native = api()
    if process_identity(pid) != identity or not check():
        raise RuntimeError("game ownership no longer provable; nothing sent")
    for window in native.windows(pid):
        native.close_window(window)
    end = time.monotonic() + 10
    while time.monotonic() < end and process_identity(pid) == identity:
        time.sleep(0.2)
    if process_identity(pid) != identity:
        return "closed"
    if not check():
        raise RuntimeError("game ownership no longer provable; no termination")
    native.terminate(pid)
    end = time.monotonic() + 10
    while time.monotonic() < end and process_identity(pid) == identity:
        time.sleep(0.2)
    if process_identity(pid) == identity:
        raise RuntimeError("owned game did not exit")
    return "terminated"


def png_bytes(width, height, bgra):
    """Encode top-down 32-bit BGRA rows as an 8-bit RGB PNG (no dependency)."""
    if len(bgra) != width * height * 4:
        raise ValueError("pixel buffer size does not match the image size")
    rows = bytearray()
    stride = width * 4
    for y in range(height):
        row = bgra[y*stride:(y+1)*stride]
        rgb = bytearray(width * 3)
        rgb[0::3], rgb[1::3], rgb[2::3] = row[2::4], row[1::4], row[0::4]
        rows += b"\x00" + rgb

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(rows), 6)) + chunk(b"IEND", b""))


def capture(path, pid=None):
    """Write a PNG of the game window's client area (or the whole screen)."""
    native = api()
    windows = native.windows(pid) if pid else []
    rect = native.client_rect(windows[0]) if windows else None
    width, height, pixels = native.capture(rect)
    data = png_bytes(width, height, pixels)
    with open(path, "wb") as stream:
        stream.write(data)


class _Native:
    """ctypes bindings to kernel32/user32/gdi32. Constructed only on Windows."""

    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes = ctypes, wintypes
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.u = ctypes.WinDLL("user32", use_last_error=True)
        self.g = ctypes.WinDLL("gdi32", use_last_error=True)
        H, D, B = wintypes.HANDLE, wintypes.DWORD, wintypes.BOOL
        HWND = wintypes.HWND
        for name, restype, argtypes in (
                ("CreateToolhelp32Snapshot", H, [D, D]), ("CloseHandle", B, [H]),
                ("OpenProcess", H, [D, B, D]), ("GetExitCodeProcess", B, [H, ctypes.POINTER(D)]),
                ("QueryFullProcessImageNameW", B, [H, D, wintypes.LPWSTR, ctypes.POINTER(D)]),
                ("GetProcessTimes", B, [H] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4),
                ("TerminateProcess", B, [H, wintypes.UINT]), ("GetCurrentProcessId", D, []),
                ("GetCurrentThreadId", D, []), ("ProcessIdToSessionId", B, [D, ctypes.POINTER(D)]),
                ("GetTickCount", D, [])):
            function = getattr(self.k, name)
            function.restype, function.argtypes = restype, argtypes
        self.u.GetForegroundWindow.restype = HWND
        self.u.GetWindowThreadProcessId.restype = D
        self.u.GetWindowThreadProcessId.argtypes = [HWND, ctypes.POINTER(D)]
        self.u.IsWindowVisible.argtypes = [HWND]
        self.u.GetWindow.restype = HWND
        self.u.GetWindow.argtypes = [HWND, wintypes.UINT]
        self.u.SetForegroundWindow.argtypes = [HWND]
        self.u.BringWindowToTop.argtypes = [HWND]
        self.u.ShowWindow.argtypes = [HWND, ctypes.c_int]
        self.u.IsIconic.argtypes = [HWND]
        self.u.AttachThreadInput.argtypes = [D, D, B]
        self.u.PostMessageW.argtypes = [HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
        self.u.GetKeyboardLayout.restype = ctypes.c_void_p
        self.u.GetKeyboardLayout.argtypes = [D]
        self.u.OpenInputDesktop.restype = H
        self.u.OpenInputDesktop.argtypes = [D, B, D]
        self.u.CloseDesktop.argtypes = [H]
        self.u.GetClientRect.argtypes = [HWND, ctypes.POINTER(wintypes.RECT)]
        self.u.ClientToScreen.argtypes = [HWND, ctypes.POINTER(wintypes.POINT)]
        self.u.GetDC.restype = H
        self.u.GetDC.argtypes = [HWND]
        self.u.ReleaseDC.argtypes = [HWND, H]
        self.g.CreateCompatibleDC.restype = H
        self.g.CreateCompatibleDC.argtypes = [H]
        self.g.CreateCompatibleBitmap.restype = H
        self.g.CreateCompatibleBitmap.argtypes = [H, ctypes.c_int, ctypes.c_int]
        self.g.SelectObject.restype = H
        self.g.SelectObject.argtypes = [H, H]
        self.g.BitBlt.argtypes = [H] + [ctypes.c_int] * 4 + [H, ctypes.c_int, ctypes.c_int, D]
        self.g.GetDIBits.argtypes = [H, H, wintypes.UINT, wintypes.UINT, ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT]
        self.g.DeleteObject.argtypes = [H]
        self.g.DeleteDC.argtypes = [H]

        class KEYBDINPUT(ctypes.Structure):
            _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD), ("dwFlags", D),
                        ("time", D), ("dwExtraInfo", ctypes.c_size_t)]

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG), ("mouseData", D), ("dwFlags", D),
                        ("time", D), ("dwExtraInfo", ctypes.c_size_t)]

        class UNION(ctypes.Union):
            _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]

        class INPUT(ctypes.Structure):
            _fields_ = [("type", D), ("u", UNION)]

        class LASTINPUTINFO(ctypes.Structure):
            _fields_ = [("cbSize", wintypes.UINT), ("dwTime", D)]

        class PROCESSENTRY32W(ctypes.Structure):
            _fields_ = [("dwSize", D), ("cntUsage", D), ("th32ProcessID", D),
                        ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", D), ("cntThreads", D),
                        ("th32ParentProcessID", D), ("pcPriClassBase", wintypes.LONG), ("dwFlags", D),
                        ("szExeFile", ctypes.c_wchar * 260)]
        self.INPUT, self.KEYBDINPUT, self.LASTINPUTINFO, self.ENTRY = INPUT, KEYBDINPUT, LASTINPUTINFO, PROCESSENTRY32W
        self.u.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
        self.u.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
        self.u.SendInput.restype = wintypes.UINT
        self.u.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
        self.u.GetLastInputInfo.argtypes = [ctypes.POINTER(LASTINPUTINFO)]
        self.k.Process32FirstW.argtypes = [H, ctypes.POINTER(PROCESSENTRY32W)]
        self.k.Process32NextW.argtypes = [H, ctypes.POINTER(PROCESSENTRY32W)]
        # Physical pixels for capture rectangles on a scaled display; this
        # changes only this process's own DPI view.
        self.u.SetProcessDPIAware()

    def _open(self, pid, access):
        handle = self.k.OpenProcess(access, False, pid)
        return handle or None

    def processes(self):
        snapshot = self.k.CreateToolhelp32Snapshot(0x2, 0)
        if not snapshot or snapshot == self.wintypes.HANDLE(-1).value:
            raise RuntimeError("cannot list processes")
        result = {}
        try:
            entry = self.ENTRY()
            entry.dwSize = self.ctypes.sizeof(entry)
            ok = self.k.Process32FirstW(snapshot, self.ctypes.byref(entry))
            while ok:
                result[int(entry.th32ProcessID)] = entry.szExeFile
                ok = self.k.Process32NextW(snapshot, self.ctypes.byref(entry))
        finally:
            self.k.CloseHandle(snapshot)
        return result

    def image_path(self, pid):
        handle = self._open(pid, 0x1000)
        if handle is None:
            return None
        try:
            size = self.wintypes.DWORD(32768)
            buffer = self.ctypes.create_unicode_buffer(size.value)
            if not self.k.QueryFullProcessImageNameW(handle, 0, buffer, self.ctypes.byref(size)):
                return None
            return buffer.value
        finally:
            self.k.CloseHandle(handle)

    def creation_time(self, pid):
        handle = self._open(pid, 0x1000)
        if handle is None:
            return None
        try:
            times = [self.ctypes.c_ulonglong() for _ in range(4)]
            if not self.k.GetProcessTimes(handle, *(self.ctypes.byref(t) for t in times)):
                return None
            return int(times[0].value)
        finally:
            self.k.CloseHandle(handle)

    def alive(self, pid):
        handle = self._open(pid, 0x1000)
        if handle is None:
            return False
        try:
            code = self.wintypes.DWORD()
            return bool(self.k.GetExitCodeProcess(handle, self.ctypes.byref(code))) and code.value == STILL_ACTIVE
        finally:
            self.k.CloseHandle(handle)

    def terminate(self, pid):
        handle = self._open(pid, 0x0001 | 0x1000)
        if handle is None:
            raise RuntimeError("cannot open owned game for termination")
        try:
            if not self.k.TerminateProcess(handle, 1):
                raise RuntimeError("TerminateProcess failed")
        finally:
            self.k.CloseHandle(handle)

    def window_pid(self, window):
        pid = self.wintypes.DWORD()
        thread = self.u.GetWindowThreadProcessId(window, self.ctypes.byref(pid))
        return int(pid.value), int(thread)

    def windows(self, pid):
        found = []
        callback_type = self.ctypes.WINFUNCTYPE(self.wintypes.BOOL, self.wintypes.HWND, self.wintypes.LPARAM)

        def visit(window, _):
            # Visible, unowned top-level windows only (GW_OWNER = 4).
            if self.window_pid(window)[0] == pid and self.u.IsWindowVisible(window) and not self.u.GetWindow(window, 4):
                found.append(window)
            return True
        self.u.EnumWindows(callback_type(visit), 0)
        return found

    def foreground_pid(self):
        window = self.u.GetForegroundWindow()
        return self.window_pid(window)[0] if window else None

    def caps_lock_on(self):
        return bool(self.u.GetKeyState(0x14) & 1)

    def scancode(self, code, down, extended=False):
        flags = 0x0008 | (0 if down else 0x0002) | (0x0001 if extended else 0)
        event = self.INPUT(type=1)
        event.u.ki = self.KEYBDINPUT(0, code, flags, 0, 0)
        if self.u.SendInput(1, self.ctypes.byref(event), self.ctypes.sizeof(event)) != 1:
            raise RuntimeError("SendInput refused a key event (error %d)" % self.ctypes.get_last_error())

    def cursor(self):
        point = self.wintypes.POINT()
        if not self.u.GetCursorPos(self.ctypes.byref(point)):
            return None
        return (int(point.x), int(point.y))

    def set_cursor(self, x, y):
        if not self.u.SetCursorPos(int(x), int(y)):
            raise RuntimeError("SetCursorPos refused (error %d)" % self.ctypes.get_last_error())

    def activate(self, window, alt_tap=False):
        if self.u.IsIconic(window):
            self.u.ShowWindow(window, 9)
        if alt_tap:
            self.scancode(LEFT_ALT, True)
            self.scancode(LEFT_ALT, False)
        foreground = self.u.GetForegroundWindow()
        mine = self.k.GetCurrentThreadId()
        theirs = self.window_pid(foreground)[1] if foreground else 0
        attached = bool(theirs and theirs != mine and self.u.AttachThreadInput(mine, theirs, True))
        try:
            self.u.BringWindowToTop(window)
            self.u.SetForegroundWindow(window)
        finally:
            if attached:
                self.u.AttachThreadInput(mine, theirs, False)

    def close_window(self, window):
        self.u.PostMessageW(window, 0x0010, 0, 0)

    def layout(self, window):
        thread = self.window_pid(window)[1]
        value = self.u.GetKeyboardLayout(thread)
        return None if not value else "%08x" % (value & 0xffffffff)

    def input_ticks(self):
        info = self.LASTINPUTINFO()
        info.cbSize = self.ctypes.sizeof(info)
        if not self.u.GetLastInputInfo(self.ctypes.byref(info)):
            raise RuntimeError("cannot establish input inactivity")
        return int(info.dwTime) & 0xffffffff, int(self.k.GetTickCount()) & 0xffffffff

    def idle_milliseconds(self):
        info = self.LASTINPUTINFO()
        info.cbSize = self.ctypes.sizeof(info)
        if not self.u.GetLastInputInfo(self.ctypes.byref(info)):
            raise RuntimeError("cannot establish input inactivity")
        return (self.k.GetTickCount() - info.dwTime) & 0xffffffff

    def session_id(self):
        session = self.wintypes.DWORD()
        if not self.k.ProcessIdToSessionId(self.k.GetCurrentProcessId(), self.ctypes.byref(session)):
            return None
        return int(session.value)

    def input_desktop(self):
        desktop = self.u.OpenInputDesktop(0, False, 0x0100)
        if not desktop:
            return False
        self.u.CloseDesktop(desktop)
        return True

    def client_rect(self, window):
        rect = self.wintypes.RECT()
        origin = self.wintypes.POINT(0, 0)
        if not self.u.GetClientRect(window, self.ctypes.byref(rect)) or not self.u.ClientToScreen(window, self.ctypes.byref(origin)):
            return None
        return (origin.x, origin.y, rect.right - rect.left, rect.bottom - rect.top)

    def capture(self, rect=None):
        if rect is None or rect[2] <= 0 or rect[3] <= 0:
            rect = (0, 0, self.u.GetSystemMetrics(0), self.u.GetSystemMetrics(1))
        x, y, width, height = rect
        screen = self.u.GetDC(None)
        memory = self.g.CreateCompatibleDC(screen)
        bitmap = self.g.CreateCompatibleBitmap(screen, width, height)
        previous = self.g.SelectObject(memory, bitmap)
        try:
            if not self.g.BitBlt(memory, 0, 0, width, height, screen, x, y, 0x00CC0020 | 0x40000000):
                raise RuntimeError("BitBlt failed")
            header = struct.pack("<IiiHHIIiiII", 40, width, -height, 1, 32, 0, 0, 0, 0, 0, 0)
            info = self.ctypes.create_string_buffer(header + b"\x00" * 16)
            pixels = self.ctypes.create_string_buffer(width * height * 4)
            if self.g.GetDIBits(memory, bitmap, 0, height, pixels, info, 0) != height:
                raise RuntimeError("GetDIBits failed")
            return width, height, pixels.raw
        finally:
            self.g.SelectObject(memory, previous)
            self.g.DeleteObject(bitmap)
            self.g.DeleteDC(memory)
            self.u.ReleaseDC(None, screen)
