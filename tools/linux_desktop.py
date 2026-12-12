# SPDX-License-Identifier: MIT OR Apache-2.0
"""Linux desktop boundary of the harness, for the game under Proton on an X11
session: processes (/proc), the owned window and focus (xdotool), held keys
(the XTEST extension), input idle time (the MIT-SCREEN-SAVER extension) and
screen capture (ImageMagick `import`, JPEG).

Everything native goes through `api()`, which host tests replace with a fake.
Nothing here runs on import. The pure helpers (key map, /proc parsers, folder
listing) are tested on any host.
"""
import os
from pathlib import Path
import shutil
import subprocess
import time

from windows_desktop import SCANCODES

# An X server with evdev key codes numbers each key as the kernel's key code
# plus 8, and the kernel's codes for the main block are the set-1 scancodes.
# So these are the same physical keys as the Windows map, whatever layout the
# X server uses; Wine turns them back into scancodes for the game. Letters,
# digits, space, Return, minus (shift+minus is underscore) and period sit on
# the same physical keys on the U.S. and Brazilian ABNT2 layouts.
EVDEV_OFFSET = 8
KEY_CODES = {character: (code + EVDEV_OFFSET, False) for character, code in SCANCODES.items()}
KEY_CODES["_"] = (0x0C + EVDEV_OFFSET, True)
RETURN = 0x1C + EVDEV_OFFSET
SPACE = 0x39 + EVDEV_OFFSET
CONSOLE = 0x29 + EVDEV_OFFSET
LEFT_SHIFT = 0x2A + EVDEV_OFFSET
# Wine's crash dialog runs as its own process.
CRASH_DIALOGS = ("winedbg", "winedbg.exe")
# How long a title or main menu key is held. Live under Proton (2026-12-12) an
# instantaneous Return left the title prompt on screen, while Space held for
# 0.35 s passed it and Return held for 0.35 s confirmed a menu dialog.
MENU_HOLD = 0.35
# Where the pointer is put, as fractions of the game window, before each title
# or main menu key: over scenery, to the right of the menu list (live
# pictures, 960x540, 2026-12-12). The game confines the pointer to part of its
# window (live: it could not pass screen x 785 nor go above y 167), so this is
# only an attempt: where the pointer ends up is logged, and the key is sent
# whatever it is.
NEUTRAL_POINT = (0.75, 0.75)

_API = None


def api():
    """Native binding boundary, replaced entirely by fakes in host tests."""
    global _API
    if _API is None:
        _API = _Native()
    return _API


def keystrokes(text):
    """(X key code, shift) for every character; refuses anything unmapped."""
    try:
        return [KEY_CODES[character] for character in text]
    except KeyError as error:
        raise ValueError("character has no key code in the harness map: " + repr(error.args[0])) from None


def parse_stat(text):
    """(state, start time in clock ticks after boot) from /proc/PID/stat. The
    command name is in parentheses and may hold spaces or parentheses itself."""
    fields = text.rsplit(")", 1)[1].split()
    return fields[0], int(fields[19])


def parse_cmdline(raw):
    """The NUL-separated argument list as one line, or None when empty (a kernel thread or a zombie)."""
    parts = [part.decode("utf-8", "replace") for part in raw.split(b"\0")]
    while parts and not parts[-1]:
        parts.pop()
    return " ".join(parts) if parts else None


def parse_environ(raw):
    result = {}
    for entry in raw.split(b"\0"):
        key, sep, value = entry.partition(b"=")
        if sep and key:
            result[key.decode("utf-8", "replace")] = value.decode("utf-8", "replace")
    return result


def parse_shell(text):
    """KEY=VALUE lines, as xdotool prints them with --shell."""
    values = {}
    for line in text.splitlines():
        key, equals, value = line.partition("=")
        if equals:
            values[key.strip()] = value.strip()
    return values


def parse_boot_time(text):
    for line in text.splitlines():
        if line.startswith("btime "):
            return int(line.split()[1])
    raise RuntimeError("no boot time in /proc/stat")


def tree_listing(folder):
    """Every file under a folder: relative path -> [size, mtime_ns]; folders map
    to None. Metadata only (the game folder holds tens of gigabytes)."""
    folder = Path(folder)
    out = {}
    for path in sorted(folder.rglob("*")):
        key = path.relative_to(folder).as_posix()
        if path.is_symlink():
            out[key] = "symlink"
        elif path.is_dir():
            out[key] = None
        else:
            metadata = path.stat()
            out[key] = [metadata.st_size, metadata.st_mtime_ns]
    return out


def parse_input_devices(text):
    """/proc/bus/input/devices: one record per kernel input device, with its
    name, physical path, sysfs path (which names the device instance, so a
    device plugged out and in again comes back under another one) and handlers."""
    devices, current = [], {}
    for line in text.splitlines() + [""]:
        if not line.strip():
            if current:
                devices.append(current)
            current = {}
            continue
        kind, _, value = line.partition(": ")
        field = dict(N="Name=", P="Phys=", S="Sysfs=", H="Handlers=").get(kind.strip())
        if not field or not value.startswith(field):
            continue
        value = value[len(field):].strip()
        if kind.strip() == "N":
            current["name"] = value.strip('"')
        elif kind.strip() == "P":
            current["phys"] = value
        elif kind.strip() == "S":
            current["sysfs"] = value
        else:
            current["handlers"] = value.split()
    return devices


def input_devices():
    """{identity: record} of the kernel's input devices now: keyboards, mice,
    pads and the machine's own buttons. Read only."""
    out = {}
    for device in parse_input_devices(api().input_devices_text()):
        key = device.get("sysfs") or "%s|%s" % (device.get("name"), device.get("phys"))
        out[key] = dict(name=device.get("name"), phys=device.get("phys"), sysfs=device.get("sysfs"),
                        handlers=device.get("handlers", []))
    return out


def process_list():
    """{pid: command line, or the bracketed name when it has none}."""
    native = api()
    result = {}
    for pid in native.pids():
        command = native.cmdline(pid)
        if command is None:
            name = native.comm(pid)
            if name is None:
                continue
            command = "[" + name + "]"
        result[pid] = command
    return result


def process_identity(pid):
    """(command line, start time in ticks as text) of a live process, else None."""
    native = api()
    stat, command = native.stat(pid), native.cmdline(pid)
    if stat is None or stat[0] in ("Z", "X") or not command:
        return None
    return (command, str(stat[1]))


def process_comm(pid):
    return api().comm(pid) or ""


def started_at(pid):
    native = api()
    stat = native.stat(pid)
    return None if stat is None else native.boot_time() + stat[1] / native.ticks_per_second()


def launch_token(pid, token):
    """True when the process carries this run's OSP_MEASURE_RUN in its
    environment, False when it carries another run's, None when it carries none
    or cannot be read (then only the start-time evidence applies)."""
    environment = api().environ(pid)
    if not environment or "OSP_MEASURE_RUN" not in environment:
        return None
    return environment["OSP_MEASURE_RUN"] == token


def steam_processes(steam_root):
    """The running Linux Steam client: a process whose program is a file named
    `steam` inside the Steam folder (not Proton's Windows-side steam.exe)."""
    root = Path(steam_root).resolve()
    found = []
    for pid, command in process_list().items():
        program = command.split(" ", 1)[0]
        if not program.startswith("/") or Path(program).name != "steam":
            continue
        try:
            if Path(program).resolve().is_relative_to(root):
                found.append(pid)
        except OSError:
            continue
    return found


def error_report_windows():
    """Wine crash dialogs (their own process), which can sit over the game."""
    native = api()
    return [pid for pid in native.pids() if (native.comm(pid) or "").casefold() in CRASH_DIALOGS]


def front_pid():
    return api().active_window_pid()


def bring_to_front(pid, attempts=10, delay=0.3):
    """Activate a visible window of exactly this PID (_NET_WM_PID, which Wine
    sets to the Unix PID of the process); verified by front_pid."""
    native = api()
    for _ in range(attempts):
        if native.active_window_pid() == pid:
            return
        windows = native.windows(pid)
        if not windows:
            raise RuntimeError("owned game has no visible window yet")
        native.activate(windows[0])
        time.sleep(delay)
        if native.active_window_pid() == pid:
            return
    raise RuntimeError("game window could not be brought to the front")


def press_key(code, shift=False, hold=0.1, poll=None):
    """One held key press through XTEST. The game samples the keyboard per
    frame, so instantaneous presses can be missed (observed live under Proton,
    2026-12-12: a brief Return left the title prompt on screen)."""
    native = api()
    if shift:
        native.key(LEFT_SHIFT, True)
    try:
        if shift:
            time.sleep(0.03)
        native.key(code, True)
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
            native.key(code, False)
        time.sleep(0.04)
    finally:
        if shift:
            native.key(LEFT_SHIFT, False)
            time.sleep(0.03)


def idle_seconds():
    return api().idle_milliseconds() / 1000


def pointer():
    """[x, y] of the X pointer on the screen, or None."""
    position = api().pointer()
    return list(position) if position else None


def pointer_over_game(pid):
    """Whether the X pointer lies over a visible window of this PID (logged
    with each picture)."""
    native = api()
    position = native.pointer()
    if position is None:
        return None
    x, y = position
    for window in native.windows(pid):
        box = native.geometry(window)
        if box is None:
            return None
        left, top, width, height = box
        if left <= x < left + width and top <= y < top + height:
            return True
    return False


def neutral_point(pid):
    """[x, y] on the screen of NEUTRAL_POINT in the game's window, or None."""
    native = api()
    windows = native.windows(pid)
    box = native.geometry(windows[0]) if windows else None
    if box is None:
        return None
    left, top, width, height = box
    return [left + int(width * NEUTRAL_POINT[0]), top + int(height * NEUTRAL_POINT[1])]


def park_pointer(pid):
    """Try to move the pointer to the neutral point of the game window.
    Returns (target, where the pointer is afterwards); the game may hold it
    elsewhere."""
    target = neutral_point(pid)
    if target is None:
        return None, pointer()
    native = api()
    if pointer() != target:
        native.move(*target)
        time.sleep(0.1)
    return target, pointer()


def screen_state(pid):
    """What the desktop shows the game: front PID, input idle time, pointer and
    whether it is over the game. Recorded with each capture under Proton."""
    native = api()
    try:
        idle = round(native.idle_milliseconds() / 1000, 1)
    except RuntimeError:
        idle = None
    return dict(front_pid=native.active_window_pid(), idle_seconds=idle, pointer=pointer(),
                pointer_over_game=pointer_over_game(pid), windows=len(native.windows(pid)))


def interactive_status():
    """Keys reach the game only on the logged-in X11 display: DISPLAY (and its
    XAUTHORITY) of that session, the XTEST extension, and xdotool."""
    status = api().display_status()
    return dict(trusted=bool(status.get("display") and status.get("xtest") and status.get("xdotool")),
                api="XOpenDisplay+XTestQueryExtension+xdotool", **status)


def capture(path, pid=None):
    """A JPEG (quality 80) of the game window, or of the whole screen; written
    next to `path` with the .jpg suffix. Returns the path written."""
    native = api()
    windows = native.windows(pid) if pid else []
    target = Path(path).with_suffix(".jpg")
    native.capture(windows[0] if windows else None, str(target))
    return str(target)


class _Native:
    """/proc, ctypes bindings to libX11, libXtst and libXss, and xdotool.
    Constructed only on Linux."""

    def __init__(self):
        import ctypes
        self.ctypes = ctypes
        self.xdotool = shutil.which("xdotool")
        self.importer = shutil.which("import")
        self._hz = os.sysconf("SC_CLK_TCK")
        self._boot = None
        self.display = None
        try:
            self.x11 = ctypes.CDLL("libX11.so.6")
            self.xtst = ctypes.CDLL("libXtst.so.6")
            self.xss = ctypes.CDLL("libXss.so.1")
        except OSError:
            self.x11 = self.xtst = self.xss = None
            return
        pointer, ulong = ctypes.c_void_p, ctypes.c_ulong
        self.x11.XOpenDisplay.restype = pointer
        self.x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.x11.XDefaultRootWindow.restype = ulong
        self.x11.XDefaultRootWindow.argtypes = [pointer]
        self.x11.XSync.argtypes = [pointer, ctypes.c_int]
        self.x11.XFree.argtypes = [pointer]
        self.xtst.XTestQueryExtension.restype = ctypes.c_int
        self.xtst.XTestQueryExtension.argtypes = [pointer] + [ctypes.POINTER(ctypes.c_int)] * 4
        self.xtst.XTestFakeKeyEvent.restype = ctypes.c_int
        self.xtst.XTestFakeKeyEvent.argtypes = [pointer, ctypes.c_uint, ctypes.c_int, ulong]

        class Info(ctypes.Structure):
            _fields_ = [("window", ulong), ("state", ctypes.c_int), ("kind", ctypes.c_int),
                        ("til_or_since", ulong), ("idle", ulong), ("eventMask", ulong)]
        self.Info = Info
        self.xss.XScreenSaverAllocInfo.restype = ctypes.POINTER(Info)
        self.xss.XScreenSaverAllocInfo.argtypes = []
        self.xss.XScreenSaverQueryInfo.restype = ctypes.c_int
        self.xss.XScreenSaverQueryInfo.argtypes = [pointer, ulong, ctypes.POINTER(Info)]
        if os.environ.get("DISPLAY"):
            self.display = self.x11.XOpenDisplay(None) or None

    # /proc
    def pids(self):
        return sorted(int(name) for name in os.listdir("/proc") if name.isdigit())

    def _read(self, pid, name):
        try:
            return Path("/proc", str(pid), name).read_bytes()
        except OSError:
            return None

    def cmdline(self, pid):
        raw = self._read(pid, "cmdline")
        return None if raw is None else parse_cmdline(raw)

    def comm(self, pid):
        raw = self._read(pid, "comm")
        return None if raw is None else raw.decode("utf-8", "replace").strip()

    def stat(self, pid):
        raw = self._read(pid, "stat")
        return None if raw is None else parse_stat(raw.decode("utf-8", "replace"))

    def environ(self, pid):
        raw = self._read(pid, "environ")
        return None if raw is None else parse_environ(raw)

    def boot_time(self):
        if self._boot is None:
            self._boot = parse_boot_time(Path("/proc/stat").read_text())
        return self._boot

    def ticks_per_second(self):
        return self._hz

    def input_devices_text(self):
        return Path("/proc/bus/input/devices").read_text(errors="replace")

    # X11
    def _xdotool(self, *arguments):
        if not self.xdotool:
            raise RuntimeError("xdotool is not installed")
        return subprocess.run([self.xdotool] + [str(a) for a in arguments], text=True, capture_output=True, timeout=10)

    def active_window_pid(self):
        try:
            result = self._xdotool("getactivewindow", "getwindowpid")
            return int(result.stdout.split()[0]) if result.returncode == 0 and result.stdout.split() else None
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError):
            return None

    def windows(self, pid):
        result = self._xdotool("search", "--onlyvisible", "--pid", pid)
        return [int(line) for line in result.stdout.split() if line.isdigit()] if result.returncode == 0 else []

    def activate(self, window):
        self._xdotool("windowactivate", window)

    def pointer(self):
        try:
            result = self._xdotool("getmouselocation", "--shell")
            values = parse_shell(result.stdout) if result.returncode == 0 else {}
            return int(values["X"]), int(values["Y"])
        except (RuntimeError, KeyError, ValueError, OSError, subprocess.SubprocessError):
            return None

    def move(self, x, y):
        self._xdotool("mousemove", x, y)

    def geometry(self, window):
        """(left, top, width, height) of a window on the screen, or None."""
        try:
            result = self._xdotool("getwindowgeometry", "--shell", window)
            values = parse_shell(result.stdout) if result.returncode == 0 else {}
            return tuple(int(values[k]) for k in ("X", "Y", "WIDTH", "HEIGHT"))
        except (RuntimeError, KeyError, ValueError, OSError, subprocess.SubprocessError):
            return None

    def key(self, code, down):
        if self.display is None:
            raise RuntimeError("no X display for key events")
        if not self.xtst.XTestFakeKeyEvent(self.display, code, 1 if down else 0, 0):
            raise RuntimeError("XTestFakeKeyEvent refused a key event")
        self.x11.XSync(self.display, 0)

    def idle_milliseconds(self):
        if self.display is None:
            raise RuntimeError("cannot establish input inactivity: no X display")
        info = self.xss.XScreenSaverAllocInfo()
        if not info:
            raise RuntimeError("cannot establish input inactivity")
        try:
            if not self.xss.XScreenSaverQueryInfo(self.display, self.x11.XDefaultRootWindow(self.display), info):
                raise RuntimeError("cannot establish input inactivity: no screen saver extension")
            return int(info.contents.idle)
        finally:
            self.x11.XFree(info)

    def display_status(self):
        xtest = False
        if self.display is not None:
            values = [self.ctypes.c_int() for _ in range(4)]
            xtest = bool(self.xtst.XTestQueryExtension(self.display, *(self.ctypes.byref(v) for v in values)))
        try:
            # Shown by --preflight: the desktop may blank its screen after a few minutes without input.
            idle = round(self.idle_milliseconds() / 1000, 1)
        except RuntimeError:
            idle = None
        return dict(display=os.environ.get("DISPLAY") if self.display is not None else None,
                    xtest=xtest, xdotool=self.xdotool, idle_seconds=idle, pointer=self.pointer())

    def capture(self, window, path):
        if not self.importer:
            raise RuntimeError("ImageMagick import is not installed")
        subprocess.run([self.importer, "-silent", "-window", str(window) if window else "root", "-quality", "80", path],
                       check=True, capture_output=True, timeout=30)
