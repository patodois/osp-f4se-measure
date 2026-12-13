#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Experiment harness for Fallout 4 1.10.163 with F4SE 0.6.23 and this plugin.

Runs SMOKE, E1, E2, M1, JUMP, AV1, IT1, C1, AL1, DM1, AM1, EF1, PK1, CF1, CF2, CF3, CF4, CF5, CF6, CF7, CF8, CF9, CF10, CF12 and CF13 (docs/harness.md) on native Windows,
and all but M1, CF3, CF5 part B and IT1 part B (key holds) on macOS under Wine (Highball) and on Linux under Proton (X11). --dry-run
performs no writes, launch, UI or signals. A person starts it; it never saves the game."""
import argparse
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time
import uuid

from experiment_core import (FileTransaction, atomic_bytes, latest_save, load_launch_profile,
                             muted_no_autosave, parse_sequence, patch_ini, save_inventory, write_json)
from experiment_core import save_metadata, validate_command, NOT_IN_TABLE
from snapshot_index import SnapshotIndex
from e1_design import make_design, sequence_text, burst_commands
from burst_validation import (context as validation_context, make_proof, require_proof,
                              ready_projection, initial_projection)
import windows_desktop as windows
import linux_desktop as linux
import test_profile

ROOT = Path(__file__).resolve().parents[1]
# Native Windows replaces the macOS desktop boundary (ps, AppKit, CGEvent,
# ioreg, screencapture) with windows_desktop; the experiment logic is shared.
WINDOWS = sys.platform == "win32"
WINDOWS_GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Fallout 4")
# Linux under Proton replaces it with linux_desktop (/proc, xdotool, XTEST,
# MIT-SCREEN-SAVER) and starts the game with `proton run` (load_proton_profile).
LINUX = sys.platform.startswith("linux")
LINUX_APP_ID = "377160"
LINUX_STEAM = Path.home()/".local/share/Steam"
LINUX_DOCUMENTS = (LINUX_STEAM/"steamapps/compatdata"/LINUX_APP_ID/
                   "pfx/drive_c/users/steamuser/Documents/My Games/Fallout4")
HANDLED_SIGNALS = tuple(getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGHUP", "SIGBREAK")
                        if hasattr(signal, name))
# macOS under Wine (Highball) is the boundary when neither of the above holds:
# ps, AppKit and System Events, held CGEvent virtual key codes, ioreg,
# screencapture. Space and Return of the ANSI layout; the menu keys are held as
# long as under Proton, where a held Space passed the title prompt and a held
# Return confirmed a menu dialog (2026-12-12).
MAC_SPACE = 49
MAC_RETURN = 36
MAC_MENU_HOLD = 0.35
CORE_GRAPHICS = "/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics"
CORE_FOUNDATION = "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"


def macos():
    """The macOS desktop boundary (the game under Wine in Highball): neither Windows nor Linux."""
    return not WINDOWS and not LINUX


UNQUOTED_SCOF = re.compile(r"scof osp_[0-9a-f]{32}_console\.txt")


def return_key():
    return windows.RETURN if WINDOWS else linux.RETURN if LINUX else MAC_RETURN


def key_codes():
    return windows.KEY_CODES if WINDOWS else linux.KEY_CODES if LINUX else KEY_CODES


def screen_capture(path, pid=None):
    """Harness-owned screenshot: the game's client area on Windows, the game window as JPEG
    (same name, .jpg) on Linux and on macOS."""
    if WINDOWS:
        windows.capture(str(path), pid)
        return
    if LINUX:
        linux.capture(str(path), pid)
        return
    mac_capture(path, pid)


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


def screen_capture_allowed():
    """macOS: whether this process may record the screen, asked without a prompt
    (CGPreflightScreenCaptureAccess). The harness never requests the permission."""
    try:
        graphics = ctypes.CDLL(CORE_GRAPHICS)
        query = graphics.CGPreflightScreenCaptureAccess
        query.argtypes = []; query.restype = ctypes.c_bool
        return bool(query())
    except (OSError, AttributeError):
        return False


def mac_window_bounds(pid):
    """macOS: (x, y, width, height) in points of the first window of the process
    `pid`, read through System Events; None when it cannot be read."""
    if pid is None:
        return None
    script = ('tell application "System Events" to tell (first application process whose unix id is %d) '
              'to get {position, size} of window 1' % int(pid))
    try:
        result = subprocess.run(["/usr/bin/osascript", "-e", script], text=True, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    numbers = re.findall(r"-?\d+", result.stdout) if result.returncode == 0 else []
    if len(numbers) != 4:
        return None
    x, y, width, height = (int(n) for n in numbers)
    return (x, y, width, height) if width > 0 and height > 0 else None


def mac_capture(path, pid=None):
    """macOS: a JPEG (same name, .jpg) of the game's window, or of the main display
    when the window's bounds cannot be read. Refused without the Screen Recording
    permission, so that no system prompt can open in front of the game."""
    path = Path(path).with_suffix(".jpg")
    if not screen_capture_allowed():
        raise RuntimeError("no Screen Recording permission for this process; no capture taken "
                           "(the harness never asks for it)")
    bounds = mac_window_bounds(pid)
    region = ["-R", "%d,%d,%d,%d" % bounds] if bounds else ["-m"]
    subprocess.run(["/usr/sbin/screencapture", "-x", "-t", "jpg", *region, str(path)],
                   check=True, capture_output=True, timeout=30)
    return path


def mac_pointer():
    """macOS: the pointer's position in global points, or None."""
    try:
        graphics = ctypes.CDLL(CORE_GRAPHICS); core = ctypes.CDLL(CORE_FOUNDATION)
        graphics.CGEventCreate.restype = ctypes.c_void_p; graphics.CGEventCreate.argtypes = [ctypes.c_void_p]
        graphics.CGEventGetLocation.restype = _Point; graphics.CGEventGetLocation.argtypes = [ctypes.c_void_p]
        core.CFRelease.argtypes = [ctypes.c_void_p]
        event = graphics.CGEventCreate(None)
        if not event:
            return None
        try:
            point = graphics.CGEventGetLocation(event)
        finally:
            core.CFRelease(event)
        return [round(point.x, 1), round(point.y, 1)]
    except (OSError, AttributeError):
        return None


def mac_park_pointer(pid):
    """macOS: move the pointer to a neutral point of the game's window (three
    quarters across and down: scenery to the right of and below the menu list)
    by one posted mouse-moved event. Returns the target and where the pointer
    ended up; the game may hold it elsewhere, which never stops a key."""
    bounds = mac_window_bounds(pid)
    if not bounds:
        raise RuntimeError("game window bounds unknown; pointer not moved")
    x, y, width, height = bounds
    target = [round(x + width * 0.75, 1), round(y + height * 0.75, 1)]
    graphics = ctypes.CDLL(CORE_GRAPHICS); core = ctypes.CDLL(CORE_FOUNDATION)
    graphics.CGEventCreateMouseEvent.restype = ctypes.c_void_p
    graphics.CGEventCreateMouseEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint32, _Point, ctypes.c_uint32]
    graphics.CGEventPost.argtypes = [ctypes.c_uint32, ctypes.c_void_p]
    core.CFRelease.argtypes = [ctypes.c_void_p]
    event = graphics.CGEventCreateMouseEvent(None, 5, _Point(*target), 0)  # kCGEventMouseMoved
    if not event:
        raise RuntimeError("cannot create a mouse-moved event")
    try:
        graphics.CGEventPost(0, event)
    finally:
        core.CFRelease(event)
    time.sleep(0.1)
    return target, mac_pointer()


# macOS: the harness's own keys and pointer moves are posted as HID events, so
# they reset HIDIdleTime like a person's. The ledger tells them apart without
# trusting anything but HIDIdleTime itself: right before each burst of its own
# input the harness reads HIDIdleTime; if it equals the time since the end of
# its previous burst, nothing came in between and the chain of own-only input
# goes on, else a new chain starts (a person, or input the harness does not
# count, came in between). After the burst it records the time. A person's
# idle time is then the time since the chain started plus the idle time read
# when it started, but only while HIDIdleTime still equals the time since the
# last own burst; otherwise it is HIDIdleTime itself. Input inside a burst
# (typing one console command, a menu key, a pointer park: at most a few
# seconds) is counted as the harness's own.
OWN_INPUT_LEDGER = ROOT/"build"/"own-input.json"  # None turns the ledger off (the test suite does)
OWN_INPUT_TOLERANCE = 1.5  # seconds

# Windows: the harness's keys go through SendInput and move GetLastInputInfo's
# dwTime like a person's; nothing in that call tells them apart (a low-level
# keyboard hook sees an injected flag, but only while it runs, for every key a
# person types too, which the harness does not do). The ledger works as on
# macOS, on the input tick itself: right after a burst (and a short settle) the
# harness reads dwTime, the tick of the burst's last event. While dwTime has not
# moved since (OWN_INPUT_TICK_SLACK_MS for an event of the burst still being
# processed then), no input of any kind came after the burst, so the time since
# the chain started plus the idle time read then is a person's idle time. Any
# later input, a tick that wrapped, a reboot (the tick and the wall clock
# disagree) or a broken ledger give dwTime's own idle time.
OWN_INPUT_TICK_SLACK_MS = 250
OWN_INPUT_SETTLE = 0.05  # seconds
WINDOWS_TICK_KEYS = ("chain_start_tick", "last_tick")


def read_own_input():
    if OWN_INPUT_LEDGER is None:
        return None
    try:
        data = json.loads(OWN_INPUT_LEDGER.read_text())
    except (OSError, ValueError):
        return None
    keys = ("chain_start", "idle_before_chain", "last_own")
    if not isinstance(data, dict) or not all(isinstance(data.get(k), (int, float)) and not isinstance(data.get(k), bool)
                                             for k in keys):
        return None
    return data


def windows_ledger_holds(ledger, last_input, now_tick, now):
    """Windows: the ledger accounts for every input up to now (see OWN_INPUT_TICK_SLACK_MS)."""
    if not ledger or ledger.get("platform") != "windows" or \
            not all(type(ledger.get(k)) is int for k in WINDOWS_TICK_KEYS):
        return False
    start, last = ledger["chain_start_tick"], ledger["last_tick"]
    if not (last <= last_input <= now_tick and start <= now_tick) or last_input - last > OWN_INPUT_TICK_SLACK_MS:
        return False
    return abs((now - ledger["last_own"]) - (now_tick - last) / 1000) <= OWN_INPUT_TOLERANCE


def windows_ticks():
    try:
        return windows.input_ticks()
    except (RuntimeError, OSError, AttributeError, ValueError):
        return None


def own_input_begin():
    """macOS and Windows, right before the harness sends its own input: the chain this burst belongs to."""
    if LINUX or OWN_INPUT_LEDGER is None:
        return None
    if WINDOWS:
        ticks = windows_ticks()
        if ticks is None:
            return None
        (last_input, now_tick), now, ledger = ticks, time.time(), read_own_input()
        if windows_ledger_holds(ledger, last_input, now_tick, now):
            return {k: ledger[k] for k in ("platform", "chain_start", "chain_start_tick", "idle_before_chain")}
        return dict(platform="windows", chain_start=now, chain_start_tick=now_tick,
                    idle_before_chain=((now_tick - last_input) & 0xffffffff) / 1000)
    idle, now, ledger = mac_idle_seconds(), time.time(), read_own_input()
    if idle is not None and ledger and now >= ledger["last_own"] and \
            abs(idle - (now - ledger["last_own"])) <= OWN_INPUT_TOLERANCE:
        return dict(chain_start=ledger["chain_start"], idle_before_chain=ledger["idle_before_chain"])
    return dict(chain_start=now, idle_before_chain=idle if idle is not None else 0.0)


def own_input_end(chain):
    """macOS and Windows, right after the burst: its end time (Windows: and the tick of its last event). A ledger that
    cannot be written only costs the next wait."""
    if chain is None or OWN_INPUT_LEDGER is None:
        return
    data = dict(chain, last_own=time.time())
    if chain.get("platform") == "windows":
        time.sleep(OWN_INPUT_SETTLE)
        ticks = windows_ticks()
        if ticks is None:
            return
        data = dict(chain, last_own=time.time(), last_tick=ticks[0])
    try:
        OWN_INPUT_LEDGER.parent.mkdir(parents=True, exist_ok=True)
        temporary = OWN_INPUT_LEDGER.with_name(OWN_INPUT_LEDGER.name + ".tmp")
        temporary.write_text(json.dumps(data))
        os.replace(temporary, OWN_INPUT_LEDGER)
    except OSError:
        pass


def windows_person_idle_seconds():
    """Windows: seconds without input from anyone but this harness, never more than the ledger proves; dwTime's
    own idle time when the ledger does not account for the last input. None when GetLastInputInfo fails."""
    ticks = windows_ticks()
    if ticks is None:
        return None
    (last_input, now_tick), now = ticks, time.time()
    idle = ((now_tick - last_input) & 0xffffffff) / 1000
    ledger = read_own_input()
    if windows_ledger_holds(ledger, last_input, now_tick, now):
        return round(max(idle, (now_tick - ledger["chain_start_tick"]) / 1000 + ledger["idle_before_chain"]), 1)
    return idle


def person_idle_seconds(idle=None):
    """macOS: seconds without input from anyone but this harness (see OWN_INPUT_LEDGER), never more than the
    ledger proves; HIDIdleTime itself when the ledger does not match it. None when HIDIdleTime is unknown.
    Windows: windows_person_idle_seconds."""
    if WINDOWS:
        return windows_person_idle_seconds()
    idle = mac_idle_seconds() if idle is None else idle
    if idle is None:
        return None
    ledger, now = read_own_input(), time.time()
    if ledger and now >= ledger["last_own"] and abs(idle - (now - ledger["last_own"])) <= OWN_INPUT_TOLERANCE:
        return round(max(idle, now - ledger["chain_start"] + ledger["idle_before_chain"]), 1)
    return idle


def mac_idle_seconds():
    """macOS: seconds since the last keyboard or mouse input (HIDIdleTime), or None."""
    try:
        raw = subprocess.check_output(["/usr/sbin/ioreg", "-c", "IOHIDSystem"], text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    values = re.findall(r'"HIDIdleTime"\s*=\s*(\d+)', raw)
    return round(min(int(n) / 1e9 for n in values), 1) if values else None


def process_list():
    if WINDOWS:
        return windows.process_list()
    if LINUX:
        return linux.process_list()
    text = subprocess.check_output(["/bin/ps", "-ww", "-axo", "pid=,command="], text=True)
    return {int(line.split(maxsplit=1)[0]): line.split(maxsplit=1)[1]
            for line in text.splitlines() if len(line.split(maxsplit=1)) == 2}


def process_identity(pid):
    if WINDOWS:
        return windows.process_identity(pid)
    if LINUX:
        return linux.process_identity(pid)
    values = []
    for field in ("command=", "lstart="):
        p = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", field], text=True, capture_output=True)
        if p.returncode or not p.stdout.strip():
            return None
        values.append(p.stdout.strip())
    return tuple(values)


def process_comm(pid):
    if WINDOWS:
        return windows.process_comm(pid)
    if LINUX:
        return linux.process_comm(pid)
    p = subprocess.run(["/bin/ps", "-ww", "-p", str(pid), "-o", "comm="], text=True, capture_output=True)
    return p.stdout.strip() if p.returncode == 0 else ""


def started_at(pid):
    """Process start as epoch seconds, from ps in the C locale; None if unknown."""
    if WINDOWS:
        return windows.started_at(pid)
    if LINUX:
        return linux.started_at(pid)
    p = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "lstart="], text=True, capture_output=True,
                       env={"LC_ALL": "C", "PATH": "/bin:/usr/bin"})
    try:
        return time.mktime(time.strptime(p.stdout.strip(), "%a %b %d %H:%M:%S %Y"))
    except ValueError:
        return None


def launch_token(pid, token):
    """Linux: whether the process carries this run's OSP_MEASURE_RUN (True),
    another run's (False) or none readable (None). Elsewhere None: Wine on
    macOS shows no environment, and Windows is not asked."""
    return linux.launch_token(pid, token) if LINUX else None


def in_bottle(pid, bottle):
    """Whether a process runs in the bottle, read only: its Unix path inside the
    bottle or a visible WINEPREFIX in ps; else (Highball's "Open Steam" starts
    Steam as a bare Windows path, no environment shown, observed 2026-12-12) its
    working directory or an open file inside the bottle, by lsof of that one PID."""
    p = subprocess.run(["/bin/ps", "eww", "-p", str(pid), "-o", "command="], text=True, capture_output=True)
    if p.returncode == 0 and (re.search(r"(?:^|\s)WINEPREFIX="+re.escape(str(bottle))+r"(?=\s|$)",p.stdout) is not None or
                              str(bottle) + "/drive_c/" in p.stdout):
        return True
    inside = "n" + str(bottle).rstrip("/") + "/"
    for command in (["/usr/sbin/lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], ["/usr/sbin/lsof", "-p", str(pid), "-Fn"]):
        try:
            q = subprocess.run(command, text=True, capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            return False
        # lsof exits 1 when one of several files is unreadable; the names it printed still count.
        if any(line.startswith(inside) for line in q.stdout.splitlines()):
            return True
    return False


def executable_name(command):
    first=re.search(r"([A-Za-z0-9_.-]+\.exe)(?=\s|\"|$)",command,re.I)
    return first[1].casefold() if first else None


def game_command(command):
    return executable_name(command)=="fallout4.exe"


def is_game(pid, command):
    """A real game process, not a shell or tool whose arguments mention the name.

    Wine rewrites argv[0] to the Windows image path, which ps reports as comm.
    """
    if not game_command(command):
        return False
    return re.split(r"[\\/]", process_comm(pid))[-1].casefold() == "fallout4.exe"


class ExperimentFailed(RuntimeError):
    """A run that ended without success; `run` is its folder (result.json written)."""
    def __init__(self,message,run):
        super().__init__(message);self.run=run


class OwnedGame:
    def __init__(self, token, bottle, before, log):
        self.token, self.bottle, self.before, self.log = token, bottle, before, log
        self.pid, self.identity = None, None
        self.launched = None

    def owned(self, pid):
        # Wine gives its processes no visible environment, parent or process group
        # that ties them to the launcher (each has ppid 1 and its own group). The
        # evidence used instead: execute() refuses to start while any game process
        # exists, the candidate must be the only new game process, and it must have
        # started after this run's own launch. ps reports whole seconds.
        if self.launched is None:
            return False
        started = started_at(pid)
        return (started is not None and started >= math.floor(self.launched) - 1
                and launch_token(pid, self.token) is not False)

    def discover(self):
        matches = [(pid, command) for pid, command in process_list().items()
                   if pid not in self.before and is_game(pid, command)]
        if len(matches) > 1:
            raise RuntimeError("multiple new game processes; refusing ambiguous PID")
        if matches and not self.owned(matches[0][0]):
            raise RuntimeError("new game process predates this launch; refusing to adopt it")
        if matches:
            self.pid = matches[0][0]
            self.identity = process_identity(self.pid)
            if self.identity:
                # Linux also records whether the run's token was seen in the game's environment.
                self.log("owned_game", pid=self.pid, command=self.identity[0], started=self.identity[1],
                         **(dict(launch_token=launch_token(self.pid, self.token)) if LINUX else {}))
                return True
        return False

    def alive(self):
        return self.pid is not None and process_identity(self.pid) == self.identity

    def stop(self):
        if not self.alive():
            return
        if WINDOWS:
            # WM_CLOSE to the owned window, then TerminateProcess of that PID
            # only; image path, creation time and launch evidence are rechecked
            # before each act. Nothing is ever ended by name.
            if not is_game(self.pid, self.identity[0]) or not self.owned(self.pid):
                raise RuntimeError("game ownership no longer provable; nothing sent")
            outcome = windows.terminate(self.pid, self.identity,
                                        lambda: is_game(self.pid, self.identity[0]) and self.owned(self.pid))
            self.log("stopped", pid=self.pid, outcome=outcome, command=self.identity[0])
            return
        # Every signal rechecks saved PID, command/start time and the launch-time
        # evidence. No name/pattern/process-group termination exists.
        for sig in (signal.SIGTERM, signal.SIGKILL):
            if not self.alive():
                return
            if not is_game(self.pid, self.identity[0]) or not self.owned(self.pid):
                raise RuntimeError("game ownership no longer provable; no signal sent")
            self.log("signal", pid=self.pid, signal=int(sig), command=self.identity[0])
            os.kill(self.pid, sig)
            end = time.monotonic() + 5
            while self.alive() and time.monotonic() < end:
                time.sleep(0.1)
        if self.alive():
            raise RuntimeError("owned game did not exit")


class Console:
    def __init__(self, game, keycode, log):
        self.game, self.keycode, self.log = game, keycode, log
        self.opened = False
        self.focused = False
        self.title_key = windows.SPACE if WINDOWS else linux.SPACE if LINUX else MAC_SPACE
        self.nudges = 0
        self.after_key = None
        self.text_actions = 0
        self.toggled_ns = None

    def action(self, command=None, toggle=False, keys=(), hold=None, pause=True):
        if not self.game.alive():
            raise RuntimeError("owned game is not alive")
        presses = [(int(code), False) for code in keys]
        if toggle:
            presses.append((self.keycode, False))
        if command:
            # Only generated ASCII batch names, qqq or a jump's own console
            # output file reach this code.
            if not re.fullmatch(r"(?:bat osp_[a-z0-9_]+|qqq|scof osp_[0-9a-f]{32}_console\.txt)", command):
                raise ValueError("unexpected UI command")
            presses += [key_codes()[character] for character in command] + [(return_key(), False)]
        self.bring_to_front()
        if not presses:
            return
        # Keys go to whatever application is in front. Observed live (2026-11-09):
        # activation can silently fail and the keys then land elsewhere. Never
        # type unless the game is verifiably in front, and recheck while typing.
        chain = own_input_begin()
        try:
            self._press(presses, keys, toggle, hold, pause)
        finally:
            own_input_end(chain)

    def _press(self, presses, keys, toggle, hold, pause):
        for index,(code, shift) in enumerate(presses):
            front = front_pid()
            if front != self.game.pid:
                # Which window took the front, and whether the game had ended
                # (its window gone): the failure says which it was.
                # Never a second failure: what cannot be read is recorded as None.
                try:
                    alive = bool(self.game.alive())
                except Exception:
                    alive = None
                try:
                    image = process_comm(front) or None if front else None
                except Exception:
                    image = None
                self.log("front_lost", front_pid=front, front_image=image, game_alive=alive, keys_sent=index)
                raise RuntimeError("game window is not in front; no further keys sent" +
                                   (" (the owned game had ended)" if alive is False else ""))
            if toggle and index==len(keys):
                self.toggled_ns=time.monotonic_ns()
            press_key(code, shift, hold if hold is not None and index < len(keys) else
                      0.15 if code == self.keycode else text_hold())
            if toggle and index==len(keys):
                self.opened = not self.opened
                # key_down_ns: when the toggle key went down; the world stops or
                # resumes on the game's next frame after it.
                self.log("console_open" if self.opened else "console_closed",key_down_ns=self.toggled_ns)
                if pause:
                    time.sleep(console_open_pause())  # the console needs a moment before it takes text

    def bring_to_front(self):
        """Activate the game through AppKit; verified by the caller before typing."""
        if WINDOWS:
            taps=windows.bring_to_front(self.game.pid)
            if isinstance(taps,int) and taps>0:
                # The game had lost the front and an Alt tap was sent to take it back: a key the game sees
                # (2026-12-13: a menu opened twice on the iMac without a cause in the logs; this says whether one came).
                self.log("front_regained",alt_taps=taps)
            return
        if LINUX:
            linux.bring_to_front(self.game.pid)
            return
        source=("ObjC.import('AppKit');var a=$.NSRunningApplication.runningApplicationWithProcessIdentifier(%d);"
                "a.isNil()?'none':String(a.activateWithOptions(3))" % self.game.pid)
        for _ in range(10):
            if front_pid() == self.game.pid:
                return
            result=subprocess.run(["/usr/bin/osascript","-l","JavaScript","-e",source],text=True,capture_output=True,timeout=15)
            if result.returncode or result.stdout.strip()=="none":
                raise RuntimeError("Owned game accessibility process unavailable")
            # AppKit activation can claim success without changing the front app.
            # System Events can raise that exact owned process (observed live on macOS).
            if front_pid()==self.game.pid:return
            subprocess.run(["/usr/bin/osascript","-e",
                'tell application "System Events" to set frontmost of (first application process whose unix id is '+str(self.game.pid)+') to true'],
                check=True,capture_output=True,timeout=15)
            time.sleep(0.3)
        raise RuntimeError("game window could not be brought to the front")

    def focus(self, required=True):
        # The game window opens behind the application that launched it. Wine
        # registers the process with the window server a little after it starts,
        # so early attempts may find nothing to bring forward (observed live,
        # 2026-11-09); those are retried by the caller unless required.
        try:
            self.action()
        except RuntimeError:
            if required:
                raise
            return False
        if not self.focused:
            self.focused = True
            self.log("focused")
        return True

    def nudge(self):
        # Return passes the title prompt and confirms CONTINUE in menu mode.
        # No text is sent until a successful load is observed.
        if LINUX:
            return self.linux_nudge()
        if not WINDOWS:
            return self.mac_menu_nudge()
        try:
            self.action(keys=(self.title_key,))
        except RuntimeError:
            return False
        self.nudges += 1
        return True

    def windows_menu_nudge(self):
        """One title or main menu key on Windows, held MENU_HOLD: Space first, then Return and Space alternating
        (Return passes the title and confirms CONTINUE and its dialog; Space passes the title). The pointer is first
        put on a neutral point of the game window, since Return acts on the menu item under the pointer (CF1 part
        B, 2026-12-12); where it ends up never stops the key. The guards are the owned game and its window in
        front. Each key is logged with the pointer before and after, the front window and the idle time."""
        try:
            self.action()
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        before = windows.pointer()
        chain = own_input_begin()
        try:
            target, after = windows.park_pointer(self.game.pid)
        except RuntimeError as error:
            target, after = None, repr(error)
        finally:
            own_input_end(chain)
        sent = self.nudges + 1
        key, name = (windows.SPACE, "space") if sent % 2 else (windows.RETURN, "return")
        try:
            self.action(keys=(key,), hold=windows.MENU_HOLD)
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        self.nudges = sent
        self.log("title_key", sent=True, count=sent, key=name, target=target, pointer_before=before,
                 pointer_after=after, front_pid=front_pid(), idle_s=round(windows.idle_seconds(), 1))
        return True

    def linux_nudge(self):
        """One title or main menu key under Proton, held 0.35 s: Space first,
        then Return and Space alternating (Space held passed the title prompt
        live, Return confirms the highlighted CONTINUE). The pointer is first
        moved towards a neutral point of the game window; the game confines
        it (live, 2026-12-12), so where it ends up never stops the key. The
        only guards are the owned game and its window in front. Each key is
        logged with the pointer, the front window and the idle time, and
        `after_key`, when set, is called after it."""
        try:
            self.action()
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        try:
            target, where = linux.park_pointer(self.game.pid)
        except RuntimeError as error:
            target, where = None, repr(error)
        sent = self.nudges + 1
        key, name = (linux.SPACE, "space") if sent % 2 else (self.title_key, "return")
        try:
            self.action(keys=(key,), hold=linux.MENU_HOLD)
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        self.nudges = sent
        self.log("title_key", sent=True, count=sent, key=name, target=target, pointer_before=where,
                 **linux.screen_state(self.game.pid))
        if self.after_key:
            self.after_key(sent)
        return True

    def mac_menu_nudge(self):
        """One title or main menu key under Wine on macOS, held MAC_MENU_HOLD: Space first, then Return and Space
        alternating, on the Windows and Linux schedule (15 s after the game process is found, every 5 s, at most
        eight). Until 2026-12-12 macOS pressed Return every 3 s with no limit; Return acts on the menu item under
        the pointer (CF1 part B on Windows), so the pointer is first moved to a neutral point of the game window,
        and where it ends up never stops the key. The guards are the owned game and its window in front. Each key
        is logged with the pointer before and after, the front process and the idle time; `after_key`, when set,
        is called after it."""
        try:
            self.action()
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        before = mac_pointer()
        chain = own_input_begin()
        try:
            target, after = mac_park_pointer(self.game.pid)
        except (RuntimeError, OSError, AttributeError, subprocess.SubprocessError) as error:
            target, after = None, repr(error)
        finally:
            own_input_end(chain)
        sent = self.nudges + 1
        key, name = (MAC_SPACE, "space") if sent % 2 else (self.title_key, "return")
        try:
            self.action(keys=(key,), hold=MAC_MENU_HOLD)
        except RuntimeError as error:
            self.log("title_key", sent=False, reason=str(error))
            return False
        self.nudges = sent
        self.log("title_key", sent=True, count=sent, key=name, target=target, pointer_before=before,
                 pointer_after=after, front_pid=front_pid(), idle_s=mac_idle_seconds())
        if self.after_key:
            self.after_key(sent)
        return True

    def hold(self, codes, seconds):
        """Hold physical keys together while the console is closed (Windows).

        The game window must stay in front for the whole hold; the keys are
        released in reverse order even when the check fails."""
        if not WINDOWS:
            raise RuntimeError("key holds use the native Windows boundary only")
        if not self.game.alive():
            raise RuntimeError("owned game is not alive")
        if self.opened:
            raise RuntimeError("console must be closed before a hold")
        self.bring_to_front()
        def in_front():
            if front_pid() != self.game.pid:
                raise RuntimeError("game window left the front during a hold")
        in_front()
        chain = own_input_begin()
        try:
            return windows.hold_keys(codes, seconds, in_front)
        finally:
            own_input_end(chain)

    def execute(self, command):
        self.action(command, toggle=not self.opened)
        self.text_actions += 1
        self.log("console_command", command=command)

    def close(self, pause=True):
        """Close the console. Without the pause (CF3's drops) the next step follows the console key at once: the
        world runs only from that key to the next console key, which nothing types into."""
        if self.opened:
            if pause:
                self.action(toggle=True)
            else:
                self.action(toggle=True, pause=False)


# Physical key codes of the ANSI layout for the characters the harness types.
# Letters, digits, space and underscore sit on the same keys on ABNT2.
KEY_CODES={character:(code,False) for character,code in zip(
    "asdfhgzxcvbqweryt123465", (0,1,2,3,4,5,6,7,8,9,11,12,13,14,15,16,17,18,19,20,21,22,23))}
KEY_CODES.update({character:(code,False) for character,code in
    (("9",25),("7",26),("8",28),("0",29),("o",31),("u",32),("i",34),("p",35),("l",37),("j",38),
     ("k",40),("n",45),("m",46),(" ",49),(".",47))})
KEY_CODES["_"]=(27,True)
def text_hold():
    """Held long enough for a slow machine sampling input once per ~17 ms frame."""
    return 0.08 if WINDOWS else 0.1 if LINUX else 0.06


def console_open_pause():
    return 0.6 if WINDOWS or LINUX else 0.4


def press_key(code, shift=False, hold=0.06, poll=None):
    """Post one held key press. The game samples the keyboard per frame, and the
    instantaneous presses System Events generates were not seen by it (observed
    live, 2026-11-09)."""
    if WINDOWS:
        return windows.press_key(code, shift, hold, poll)
    if LINUX:
        return linux.press_key(code, shift, hold, poll)
    graphics=ctypes.CDLL("/System/Library/Frameworks/CoreGraphics.framework/CoreGraphics")
    graphics.CGEventCreateKeyboardEvent.restype=ctypes.c_void_p
    graphics.CGEventCreateKeyboardEvent.argtypes=[ctypes.c_void_p,ctypes.c_uint16,ctypes.c_bool]
    graphics.CGEventSetFlags.argtypes=[ctypes.c_void_p,ctypes.c_uint64]
    graphics.CGEventPost.argtypes=[ctypes.c_uint32,ctypes.c_void_p]
    core=ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    core.CFRelease.argtypes=[ctypes.c_void_p]
    def post(key,down,flags):
        event=graphics.CGEventCreateKeyboardEvent(None,key,down)
        if not event:
            raise RuntimeError("cannot create keyboard event")
        graphics.CGEventSetFlags(event,flags)
        graphics.CGEventPost(0,event);core.CFRelease(event)
    flags=0x20000 if shift else 0
    if shift:post(56,True,flags)
    try:
        if shift:time.sleep(0.02)
        post(code,True,flags)
        try:
            if poll is None:time.sleep(hold)
            else:
                remaining=hold
                while remaining>0:
                    poll();interval=min(.05,remaining);time.sleep(interval);remaining-=interval
                poll()
        finally:post(code,False,flags)
        time.sleep(0.03)
    finally:
        if shift:post(56,False,0);time.sleep(0.02)


def _input_source_api():
    """Native binding boundary, replaced entirely by fakes in host tests."""
    carbon=ctypes.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")
    core=ctypes.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
    pointer=ctypes.c_void_p
    for name,result,arguments in (("TISCopyCurrentKeyboardInputSource",pointer,[]),
            ("TISGetInputSourceProperty",pointer,[pointer,pointer]),("TISCreateInputSourceList",pointer,[pointer,ctypes.c_bool]),
            ("TISSelectInputSource",ctypes.c_int32,[pointer])):
        getattr(carbon,name).restype=result;getattr(carbon,name).argtypes=arguments
    core.CFStringCreateWithCString.restype=pointer;core.CFStringCreateWithCString.argtypes=[pointer,ctypes.c_char_p,ctypes.c_uint32]
    core.CFStringGetCString.argtypes=[pointer,ctypes.c_char_p,ctypes.c_long,ctypes.c_uint32]
    core.CFDictionaryCreate.restype=pointer
    core.CFDictionaryCreate.argtypes=[pointer,ctypes.POINTER(pointer),ctypes.POINTER(pointer),ctypes.c_long,pointer,pointer]
    core.CFArrayGetCount.restype=ctypes.c_long;core.CFArrayGetCount.argtypes=[pointer]
    core.CFArrayGetValueAtIndex.restype=pointer;core.CFArrayGetValueAtIndex.argtypes=[pointer,ctypes.c_long]
    core.CFRelease.argtypes=[pointer]
    key=pointer.in_dll(carbon,"kTISPropertyInputSourceID")
    callbacks=tuple(ctypes.addressof(ctypes.c_char.in_dll(core,name)) for name in
                    ("kCFTypeDictionaryKeyCallBacks","kCFTypeDictionaryValueCallBacks"))
    return carbon,core,key,callbacks


def input_source(select=None):
    """Query/select an already enabled input source; never enable/install one."""
    if select is not None and not isinstance(select,str):
        raise TypeError("keyboard input source ID must be text")
    if select is not None and (not select or not select.isascii()):
        raise ValueError("keyboard input source ID must be nonempty ASCII")
    carbon,core,key,callbacks=_input_source_api()
    pointer=ctypes.c_void_p
    def identifier(source):
        buffer=ctypes.create_string_buffer(256)
        value=carbon.TISGetInputSourceProperty(source,key)
        return buffer.value.decode() if value and core.CFStringGetCString(value,buffer,256,0x08000100) else None
    owned=[]
    def keep(value):
        if not value:raise RuntimeError("cannot query keyboard input sources")
        owned.append(value);return value
    try:
        current=identifier(keep(carbon.TISCopyCurrentKeyboardInputSource()))
        if not current:raise RuntimeError("cannot identify original keyboard input source")
        if select and select!=current:
            wanted=keep(core.CFStringCreateWithCString(None,select.encode("ascii"),0x08000100))
            keys=(pointer*1)(key);values=(pointer*1)(wanted)
            query=keep(core.CFDictionaryCreate(None,keys,values,1,*callbacks))
            found=keep(carbon.TISCreateInputSourceList(query,False))
            if core.CFArrayGetCount(found)<1:
                raise RuntimeError("keyboard input source is not enabled on this Mac: "+select)
            if carbon.TISSelectInputSource(core.CFArrayGetValueAtIndex(found,0)):
                raise RuntimeError("cannot select keyboard input source: "+select)
        return current
    finally:
        for value in reversed(owned):core.CFRelease(value)


def front_pid():
    """Frontmost application PID for the key-delivery guard; None if unknown."""
    if WINDOWS:
        return windows.front_pid()
    if LINUX:
        return linux.front_pid()
    try:
        asn=subprocess.run(["/usr/bin/lsappinfo","front"],text=True,capture_output=True,timeout=5).stdout.strip()
        info=subprocess.run(["/usr/bin/lsappinfo","info","-only","pid",asn],text=True,capture_output=True,timeout=5).stdout
        return int(info.split("=")[-1].strip())
    except (OSError,ValueError,subprocess.SubprocessError):
        return None


def poll(predicate, seconds, description):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        value = predicate()
        if value:
            return value
        time.sleep(0.1)
    raise TimeoutError(description)


class InputDeviceWatch:
    """Linux: an input device plugged in or out while the game runs flags the
    run (`human_input_suspected` in result.json), since keys from a person reach
    the game like the harness's own. Seen live on 2026-12-12: two probe reads of
    a run were lost while a keyboard was plugged in and out. The run is never
    stopped for it; the summary builder refuses a flagged run unless told why."""
    INTERVAL_NS = 1_000_000_000

    def __init__(self, log):
        self.log, self.changes, self.devices, self.next_ns, self.failed = log, [], None, 0, False
        try:
            self.devices = linux.input_devices()
        except Exception as error:
            log("input_device_watch_unavailable", error=repr(error)); return
        log("input_devices", devices=sorted(self.devices.values(), key=lambda d: (str(d["name"]), str(d["sysfs"]))))

    @property
    def watched(self):
        return self.devices is not None

    def check(self, force=False):
        if self.devices is None or (not force and time.monotonic_ns() < self.next_ns):
            return
        self.next_ns = time.monotonic_ns() + self.INTERVAL_NS
        try:
            now = linux.input_devices()
        except Exception as error:
            if not self.failed:
                self.failed = True; self.log("input_device_read_failed", error=repr(error))
            return
        for change, keys, source in (("removed", sorted(set(self.devices) - set(now)), self.devices),
                                     ("added", sorted(set(now) - set(self.devices)), now)):
            for key in keys:
                device, stamp = source[key], time.time_ns()
                record = dict(change=change, name=device["name"], phys=device["phys"], sysfs=device["sysfs"],
                              handlers=device["handlers"], time_ns=stamp,
                              utc=time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(stamp / 1e9)) + "Z")
                self.changes.append(record)
                self.log("input_device_" + change, **{k: v for k, v in record.items() if k != "time_ns"})
        self.devices = now

    def result(self):
        return dict(input_devices_watched=self.watched, human_input_suspected=bool(self.changes),
                    input_device_changes=[{k: r[k] for k in ("change", "name", "utc")} for r in self.changes])


def wait_for_idle(seconds=120):
    """Used between the two live validation sessions; never sends input."""
    if WINDOWS:
        while True:
            idle=person_idle_seconds()
            if idle is None:raise RuntimeError("cannot establish input inactivity; no launch")
            if idle>=seconds:
                if windows.error_report_windows():
                    raise RuntimeError("Windows error reporting window blocks the next session; no launch")
                return idle
            time.sleep(min(5,seconds-idle))
    if LINUX:
        while True:
            idle=linux.idle_seconds()
            if idle>=seconds:
                if linux.error_report_windows():
                    raise RuntimeError("a Wine crash dialog blocks the next session; no launch")
                return idle
            time.sleep(min(5,seconds-idle))
    while True:
        result=subprocess.check_output(["/usr/sbin/ioreg","-c","IOHIDSystem"],text=True)
        values=re.findall(r'"HIDIdleTime"\s*=\s*(\d+)',result)
        if not values:raise RuntimeError("cannot establish HID inactivity; no launch")
        idle=person_idle_seconds(min(int(n)/1e9 for n in values))
        if idle>=seconds:
            front=subprocess.check_output(["/usr/bin/osascript","-e",
                'tell application "System Events"\nset targetProcess to first application process whose frontmost is true\nreturn {name of targetProcess, name of every window of targetProcess}\nend tell'],text=True)
            if "problem reporter" in front.casefold():
                raise RuntimeError("Problem Reporter blocks the next session; no launch")
            return idle
        time.sleep(min(5,seconds-idle))


def accessibility_status():
    """No prompting API: AXIsProcessTrusted has no options/dialogue."""
    if WINDOWS:
        return windows.interactive_status()
    if LINUX:
        return linux.interactive_status()
    try:
        api=ctypes.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
        query=api.AXIsProcessTrusted
        query.argtypes=[]; query.restype=ctypes.c_bool
        return dict(trusted=bool(query()), api="AXIsProcessTrusted")
    except (OSError, AttributeError) as error:
        return dict(trusted=False, api="AXIsProcessTrusted", error=str(error))


def require_accessibility():
    status=accessibility_status()
    if WINDOWS and not status["trusted"]:
        raise RuntimeError("No interactive desktop: run the harness in the logged-in session (for example a scheduled task with the interactive user's principal), not over SSH. No launch or file changes performed.")
    if LINUX and not status["trusted"]:
        raise RuntimeError("No X11 display with XTEST and xdotool: export DISPLAY and XAUTHORITY of the logged-in X11 session before the run. No launch or file changes performed.")
    if not status["trusted"]:
        raise RuntimeError("Accessibility permission denied for this terminal/runner; enable it in System Settings > Privacy & Security > Accessibility, then rerun --preflight. No launch or file changes performed.")
    return status


def launch_preflight(profile):
    """Refuse unsafe live entry, including callers that bypass a round wrapper.

    Read-only checks happen before temporary writes and again before Popen.
    No waiting, focus changes, login, or process termination occurs here.
    """
    if WINDOWS:
        return windows_preflight(profile)
    if LINUX:
        return linux_preflight(profile)
    permission=require_accessibility()
    if Path(profile['bottle']).name!='Games':
        raise RuntimeError('live execution requires the Games bottle')
    # Every picture is a JPEG of the game's window; without the permission a
    # capture would ask for it in front of the game, so the run never starts.
    if not screen_capture_allowed():
        raise RuntimeError('no Screen Recording permission for this process; no launch (the harness never asks for it)')
    processes=process_list()
    if any(is_game(pid,command) or executable_name(command)=='f4se_loader.exe' for pid,command in processes.items()):
        raise RuntimeError('game already running; no files changed or process closed')
    steam=[pid for pid,command in processes.items()
           if executable_name(command)=='steam.exe' and in_bottle(pid,profile['bottle'])]
    if not steam:raise RuntimeError('Windows Steam must already be running in the Games bottle')
    raw=subprocess.check_output(['/usr/sbin/ioreg','-c','IOHIDSystem'],text=True,timeout=15)
    values=re.findall(r'"HIDIdleTime"\s*=\s*(\d+)',raw)
    if not values:raise RuntimeError('cannot establish HID inactivity; no launch')
    idle=min(int(n)/1e9 for n in values)
    # The harness's own keys of an earlier run do not count (person_idle_seconds); a person's input does.
    person=person_idle_seconds(idle)
    if person<120:raise RuntimeError('HIDIdleTime below 120 seconds; no launch')
    front=subprocess.check_output(['/usr/bin/osascript','-e',
        'tell application "System Events"\nset p to first application process whose frontmost is true\nreturn {name of p, name of every window of p}\nend tell'],text=True,timeout=15).strip()
    if not front:raise RuntimeError('cannot establish front application; no launch')
    if 'problem reporter' in front.casefold():raise RuntimeError('Problem Reporter blocks launch')
    return dict(processes=processes,steam=steam,idle_seconds=idle,person_idle_seconds=person,front=front,accessibility=permission)


def windows_preflight(profile):
    """Native Windows launch guard: interactive desktop, no game, Steam already
    running, 120 s without input, no error-reporting window in the way."""
    permission=require_accessibility()
    processes=process_list()
    if any(is_game(pid,command) for pid,command in processes.items()):
        raise RuntimeError('game already running; no files changed or process closed')
    steam=[pid for pid,command in processes.items() if executable_name(command)=='steam.exe']
    if not steam:raise RuntimeError('Steam must already be running; no launch')
    idle=windows.idle_seconds()
    # The harness's own keys of an earlier run do not count (person_idle_seconds); a person's input does.
    person=person_idle_seconds()
    if person is None or person<120:raise RuntimeError('less than 120 seconds without keyboard/mouse input; no launch')
    if windows.error_report_windows():raise RuntimeError('Windows error reporting window open; no launch')
    return dict(processes=processes,steam=steam,idle_seconds=idle,person_idle_seconds=person,front_pid=windows.front_pid(),
                accessibility=permission)


def linux_preflight(profile):
    """Linux under Proton launch guard: an X11 display with XTEST, no game,
    no app manifest of the game (so Steam never updates it), the Linux Steam
    client already running, 120 s without input, no Wine crash dialog."""
    permission=require_accessibility()
    if Path(profile['appmanifest']).exists():
        raise RuntimeError('an app manifest of the game exists, so Steam may update it; no launch')
    processes=process_list()
    if any(is_game(pid,command) or executable_name(command)=='f4se_loader.exe' for pid,command in processes.items()):
        raise RuntimeError('game already running; no files changed or process closed')
    steam=linux.steam_processes(profile['steam_root'])
    if not steam:raise RuntimeError('the Linux Steam client must already be running; no launch')
    idle=linux.idle_seconds()
    if idle<120:raise RuntimeError('less than 120 seconds without keyboard/mouse input; no launch')
    if linux.error_report_windows():raise RuntimeError('a Wine crash dialog is open; no launch')
    return dict(processes=processes,steam=steam,idle_seconds=idle,front_pid=linux.front_pid(),
                pointer=linux.pointer(),accessibility=permission)


# Linux: the title prompt was up about 20 s after the start in the live
# sessions (2026-12-12), so the first title key goes at 15 s, then one every
# 5 s, at most eight: enough to pass the prompt and confirm CONTINUE, few
# enough that a wrong menu screen is pictured rather than pressed through.
LINUX_FIRST_KEY_SECONDS=15
LINUX_KEY_SPACING_SECONDS=5
LINUX_MAX_MENU_KEYS=8
# Windows keeps the same schedule (the constants above): until CF1 part B (2026-12-12) its keys were Return every
# 3 s with no limit, and Return opened the main menu item under the pointer (the credits).


def menu_key_due(elapsed, sent):
    """Windows: whether the next title or menu key is due `elapsed` seconds after the game process was found, with
    `sent` keys sent so far: the Linux schedule (15 s, then every 5 s, at most eight)."""
    return sent<LINUX_MAX_MENU_KEYS and elapsed>=LINUX_FIRST_KEY_SECONDS+LINUX_KEY_SPACING_SECONDS*sent
# Linux: seconds after the game process is found at which the game window is
# captured while the save has not loaded yet (JPEG, run folder only).
LOAD_CAPTURE_SECONDS=(10,20,30,45,60,75,90,120,150,180,240,300,360,420,480,540,600)


def desktop_capture(folder,name,pid,log,**fields):
    """Linux and macOS: a JPEG of the game window (run folder only), logged with
    what the desktop showed. A failed picture never ends a run."""
    if LINUX:
        return linux_capture(folder,name,pid,log,**fields)
    try:
        Path(folder).mkdir(exist_ok=True)
        path=mac_capture(Path(folder)/name,pid)
        log("screen_capture",path=str(path),**fields,front_pid=front_pid(),idle_s=mac_idle_seconds(),pointer=mac_pointer())
    except Exception as error:
        log("screen_capture_failed",name=name,error=repr(error))


def player_fingerprint(snapshot):
    """What tells the save a snapshot's game loaded: the player's level and the base of every actor value, as a
    SHA-256 with the level and the count. The same in every Windows and Linux run that loaded the same save
    (2026-12-05 to 2026-12-12); another save differs."""
    player=snapshot.get("player") if isinstance(snapshot,dict) else None
    rows=(player or {}).get("actor_values")
    if not isinstance(rows,list) or not rows:raise ValueError("a snapshot without the player's actor values")
    bases=sorted(([str(r.get("form_id")),r.get("base")] for r in rows),key=lambda r:(r[0],repr(r[1])))
    digest=hashlib.sha256(json.dumps(dict(level=player.get("level"),bases=bases),sort_keys=True).encode()).hexdigest()
    return dict(level=player.get("level"),actor_values=len(rows),sha256=digest)


def inventory_digest(inventory):
    """A save folder's inventory (names, sizes, times, SHA-256) as one SHA-256, so a run folder can prove a folder
    did not change without naming its files."""
    return hashlib.sha256(json.dumps(inventory,sort_keys=True).encode()).hexdigest()


def linux_capture(folder,name,pid,log,**fields):
    """Linux: a JPEG of the game window (or of the screen when it has none),
    logged with what the desktop showed. A failed picture never ends a run."""
    try:
        Path(folder).mkdir(exist_ok=True)
        path=linux.capture(Path(folder)/name,pid)
        log("screen_capture",path=str(path),**fields,**linux.screen_state(pid))
    except Exception as error:
        log("screen_capture_failed",name=name,error=repr(error))


def _given_path(args,name):
    value=getattr(args,name,None)
    return Path(value) if isinstance(value,(str,Path)) else None


def load_proton_profile(args):
    """Linux: `proton run f4se_loader.exe` from the game folder, with the
    environment of the two live sessions that reached the main menu with F4SE
    and this plugin loaded (2026-12-12). Proton's log, the DXVK logs and the
    shader caches go to one fixed folder under build/, never the game folder."""
    steam=(_given_path(args,"steam_root") or LINUX_STEAM).expanduser()
    game=_given_path(args,"game_dir") or steam/"steamapps/common/Fallout 4"
    proton=_given_path(args,"proton") or steam/"steamapps/common/Proton 7.0/proton"
    logs=_given_path(args,"proton_logs") or ROOT/"build/proton"
    data=steam/"steamapps/compatdata"/LINUX_APP_ID
    environment={"STEAM_COMPAT_CLIENT_INSTALL_PATH":str(steam),"STEAM_COMPAT_DATA_PATH":str(data),
                 "SteamAppId":LINUX_APP_ID,"SteamGameId":LINUX_APP_ID,"PROTON_LOG":"1","PROTON_LOG_DIR":str(logs),
                 "DXVK_LOG_PATH":str(logs),"DXVK_STATE_CACHE_PATH":str(logs),
                 "__GL_SHADER_DISK_CACHE_PATH":str(logs),"MESA_SHADER_CACHE_DIR":str(logs)}
    return dict(platform="linux-proton",steam_root=str(steam),proton=str(proton),
                loader=str(game/"f4se_loader.exe"),game=str(game/"Fallout4.exe"),prefix=str(data/"pfx"),
                appmanifest=str(steam/"steamapps"/("appmanifest_"+LINUX_APP_ID+".acf")),logs=str(logs),
                environment=environment,environment_unset=["PROTON_USE_WINED3D"])


def load_windows_profile(game_directory):
    """Native launch: f4se_loader.exe in the game folder, no environment changes."""
    game=Path(game_directory)
    return dict(platform="windows",loader=str(game/"f4se_loader.exe"),game=str(game/"Fallout4.exe"),environment={})


def saves_directory(documents, choice=None):
    """The folder CONTINUE loads from. The default follows the effective
    sLocalSavePath of Fallout4Custom.ini, so the harness never reads a save
    folder the game is not using. Linux refuses the Saves folder itself (Steam
    Cloud syncs it); so does macOS, where Saves holds the owner's own saves
    (a run there names its test folder with --local-save-path)."""
    if isinstance(choice,(str,Path)):
        name=str(choice)
    else:
        name="Saves"
        custom=Path(documents)/"Fallout4Custom.ini"
        if custom.is_file():
            section=""
            for line in custom.read_bytes().decode("latin-1").splitlines():
                stripped=line.strip()
                if stripped.startswith("["):section=stripped.strip("[]").casefold()
                key,_,value=stripped.partition("=")
                if section=="general" and key.strip().casefold()=="slocalsavepath" and value.strip():
                    name=value.strip()
    from pathlib import PureWindowsPath
    windows_form=PureWindowsPath(name)
    if windows_form.drive or windows_form.root or name.startswith("/"):
        raise ValueError("save folder must be a relative folder under Documents/My Games/Fallout4")
    name=name.replace("\\","/").strip("/")
    if not name or ".." in Path(name).parts:
        raise ValueError("save folder must be a relative folder under Documents/My Games/Fallout4")
    if LINUX and Path(name).parts[0].casefold()=="saves":
        raise ValueError("on Linux the save folder must not be Saves, which Steam Cloud syncs: set SLocalSavePath "
                         "of Fallout4Custom.ini to a test folder of its own")
    if not WINDOWS and not LINUX and Path(name).parts[0].casefold()=="saves":
        raise ValueError("on macOS the save folder must not be Saves, which holds the owner's own saves: pass "
                         "--local-save-path NAME (a test folder; the harness sets sLocalSavePath for the run only)")
    return Path(documents)/name


def prepare_plan(args, *, validation=False, mode=None, save=None):
    profile = load_windows_profile(getattr(args,"game_dir",None) or WINDOWS_GAME) if WINDOWS else load_proton_profile(args) if LINUX else load_launch_profile(args.highball)
    documents = args.documents
    local=getattr(args,"local_save_path",None)
    local=local if isinstance(local,str) else None
    test=getattr(args,"profile",None)=="test"
    if test!=(str(getattr(args,"experiment","")).casefold()=="tp"):
        raise ValueError("the test profile (--profile test) runs TP, and TP runs only in the test profile")
    measurement_saves=None
    if test:
        # The test profile's own save folder (docs/test-profile.md), set in the journaled INI for the run only on
        # every platform: never the owner's Saves, never the measurement profile's test save folder.
        if local is not None or isinstance(getattr(args,"saves_dir",None),str):
            raise ValueError("the test profile's save folder is fixed ("+test_profile.TEST_SAVE_FOLDER+"); pass neither --local-save-path nor --saves-dir")
        measurement_saves=saves_directory(documents) if (Path(documents)/"Fallout4Custom.ini").is_file() else None
        local=test_profile.TEST_SAVE_FOLDER
        if measurement_saves is not None and Path(measurement_saves).name.casefold()==local.casefold():
            raise ValueError("the measurement save folder is the test profile's; refusing")
    elif local is not None:
        if WINDOWS or LINUX:raise ValueError("--local-save-path is macOS-only; Windows and Linux follow sLocalSavePath as set")
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}",local) or local.casefold()=="saves":
            raise ValueError("--local-save-path must be a plain folder name (a letter, then letters, digits or underscores), not Saves")
        if isinstance(getattr(args,"saves_dir",None),str):raise ValueError("pass --local-save-path or --saves-dir, not both")
    saves = saves_directory(documents, local if local is not None else getattr(args,"saves_dir",None))
    if not test and saves.name.casefold()==test_profile.TEST_SAVE_FOLDER.casefold():
        raise ValueError("the measurement profile never loads from the test profile's save folder")
    if LINUX:
        if not Path(documents).resolve().is_relative_to(Path(profile["prefix"]).resolve()):
            raise ValueError("--documents must be the game's documents folder inside the Proton prefix")
        if saves.resolve().is_relative_to((Path(documents)/"Saves").resolve()):
            raise ValueError("on Linux the save folder must not be inside Saves, which Steam Cloud syncs")
    save = Path(save) if save else latest_save(saves)
    expected_player=None
    expect=getattr(args,"expect_player",None)
    if isinstance(expect,Path):
        # A ready snapshot of a run that loaded the intended save: the run stops at its own ready capture, before
        # any change, when the loaded save is another (an unexpected save load).
        if not expect.resolve().is_relative_to((ROOT/"build").resolve()) or not expect.is_file():
            raise ValueError("--expect-player FILE must be a ready snapshot under build/")
        expected_player=player_fingerprint(json.loads(expect.read_bytes()))
    name=args.experiment.casefold()
    selected_list=getattr(args,"settings_list",None)
    if isinstance(selected_list,Path) and (name!="e2" or not selected_list.resolve().is_relative_to((ROOT/"build").resolve()) or not selected_list.is_file()):
        raise ValueError("temporary settings list requires an E2 file under build/")
    provenance_file=args.prepared/"provenance.json"
    token=uuid.uuid4().hex
    plugins_txt=getattr(args,"plugins_txt",None)
    if not isinstance(plugins_txt,Path):
        plugins_txt=test_profile.find_plugins_txt(test_profile.plugins_folder()) if WINDOWS and os.environ.get("LOCALAPPDATA") else None
    if test and plugins_txt is None:raise ValueError("the test profile needs the plugin list's place (--plugins-txt off Windows)")
    test_plan=None
    if name=="smoke":
        experiment=dict(name=name, snapshot_count=1)
        sequence="qqq\n"; steps=parse_sequence(sequence)
    elif name=="e1":
        provenance=json.loads(provenance_file.read_text())
        design=make_design("validation" if validation else args.design)
        sequence=sequence_text(design,provenance["actor_values"])
        steps=parse_sequence(sequence)
        experiment=dict(name=name,design=design,snapshot_count=1+len(design["points"]))
    elif name=="m1":
        if not WINDOWS:raise ValueError("M1 holds movement keys through the native Windows boundary only")
        from m1_design import make_design as motion_design, steps as motion_steps
        design=motion_design(int(args.m1_design))
        steps=motion_steps(design)
        experiment=dict(name=name,design=design,snapshot_count=1,scene_count=sum("scene" in s for s in steps))
        sequence=json.dumps(design,sort_keys=True)
    elif name=="cf3":
        # Confirmation batch 3 (docs/cf3.md): M1's speeds and camera at rest
        # predicted at new points, the drop and the jump measured; the
        # pre-registration's SHA-256 is pinned in cf3_design.py and checked
        # here, before anything is launched. No private input: no record is named.
        if not WINDOWS:raise ValueError("CF3 holds movement keys through the native Windows boundary only")
        import cf3_design
        prereg=(ROOT/cf3_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf3_design.PREREGISTRATION_SHA256:
            raise ValueError("CF3: "+cf3_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        design=cf3_design.make_design()
        if design["sha256"]!=cf3_design.design_digest(design):raise ValueError("CF3: the design does not match its digest")
        steps=cf3_design.steps(design)
        for step in steps:
            for line in step.get("commands",()):validate_command(line)
        experiment=dict(name=name,design=design,design_version=cf3_design.VERSION,design_sha256=design["sha256"],
                        preregistration_sha256=cf3_design.PREREGISTRATION_SHA256,snapshot_count=1,
                        scene_count=sum("scene" in s for s in steps))
        sequence=json.dumps(design,sort_keys=True)
    elif name=="jump":
        # A situation file (tools/situation.py) as console batches: the cell
        # load alone, the forced changes, the read-outs; the console output
        # file named by this run's token, journaled and removed afterwards.
        import situation as situation_format
        source=getattr(args,"situation",None)
        if not isinstance(source,Path) or not source.is_file():raise ValueError("JUMP needs --situation FILE")
        directives,digest=situation_format.read_file(source)
        order_file=getattr(args,"load_order",None)
        order=json.loads(order_file.read_text()) if isinstance(order_file,Path) else None
        readout=getattr(args,"readout","probe")
        readout=readout if readout in ("probe","console") else "probe"
        position_order=getattr(args,"position_order",None)
        position_order=position_order if isinstance(position_order,str) else situation_format.POSITION_ORDER
        batch=situation_format.compile_batch(directives,order,readout,position_order)
        extra_file=getattr(args,"extra_changes",None)
        extra=[]
        if isinstance(extra_file,Path):
            # Commands of the closed list put before the situation's changes (a
            # test aid of the operator's, e.g. a move to a marker), in order.
            extra=[l.strip() for l in extra_file.read_text().splitlines() if l.strip() and not l.lstrip().startswith("#")]
            for line in extra:validate_command(line)
            batch["changes"]=extra+batch["changes"]
        console_file="osp_"+token+"_console.txt"
        probe_log="osp_"+token
        from_menu=getattr(args,"jump_from_menu",False) is True
        trace=getattr(args,"trace_changes",False) is True
        sequence=situation_format.sequence_text(batch,probe_log if readout=="probe" else console_file,from_menu,trace)
        steps=parse_sequence(sequence)
        probe=None
        if readout=="probe":
            pex=getattr(args,"probe",None)
            if not isinstance(pex,Path) or not pex.is_file():raise ValueError("JUMP with the probe needs --probe FILE (the compiled osp_probe.pex)")
            probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest(),
                       trace_changes=trace,changes=batch["changes"])
        # The player's position the existing way (a schema-1 node dump of the
        # player, as M1 reads it), right after the jumped snapshot: the console
        # output file gave no read-outs on the Windows machine (2026-12-05).
        at=next(k for k,s in enumerate(steps) if s.get("tag")=="jumped")
        steps.insert(at+1,dict(scene="jumped_player",kind="nodes",form_id="00000014",commands=["ospnodes"]))
        # And once before the changes (after the load and its wait), so a
        # position that did not move can be told from one moved back.
        if batch["changes"]:
            first=next(k for k,s in enumerate(steps) if batch["changes"][0] in s.get("commands",[]))
            steps.insert(first,dict(scene="loaded_player",kind="nodes",form_id="00000014",commands=["ospnodes"]))
        effective={"fallout4.esm":0};effective.update({str(k).casefold():int(v) for k,v in (order or {}).items()})
        experiment=dict(name=name,situation_sha256=digest,console_file=console_file if readout=="console" else None,
                        readout=readout,probe=probe,position_order=position_order,extra_changes=extra,load_order=effective,
                        reads=batch["reads"],applied=batch["applied"],not_applied=batch["not_applied"],
                        from_menu=from_menu,startup_lines=situation_format.startup_lines(batch,console_file) if from_menu else [],
                        snapshot_count=1+sum("tag" in step for step in steps),scene_count=sum("scene" in s for s in steps))
    elif name=="av1":
        # Level, XP and actor values (docs/av1.md): the design is fixed in
        # av1_design.py; the records it reads come from build/experiments/av1.json.
        import av1_design
        inputs_file=args.prepared/"av1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"av1_part","A")
        part=part if part in av1_design.PARTS else "A"
        probe_log="osp_"+token
        sequence,reads=av1_design.sequence(part,inputs,probe_log)
        steps=parse_sequence(sequence)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("AV1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=av1_design.VERSION,design_sha256=av1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="it1":
        # Items, inventories, leveled-list draws, the item natives and
        # encumbrance (docs/it1.md): the design is fixed in it1_design.py; the
        # records it reads come from build/experiments/it1.json.
        import it1_design
        inputs_file=args.prepared/"it1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"it1_part","P")
        part=part if part in it1_design.PARTS else "P"
        if part=="B" and not WINDOWS:raise ValueError("IT1 part B holds movement keys through the native Windows boundary only")
        probe_log="osp_"+token
        steps,reads=it1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("IT1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=it1_design.VERSION,design_sha256=it1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        movement=it1_design.movement_design() if part=="B" else None,
                        snapshot_count=1+sum("tag" in step for step in steps),scene_count=it1_design.scene_count(steps))
    elif name=="c1":
        # The condition functions the engine answers, two ways, and IT1's open
        # cases (docs/c1.md): the design is fixed in c1_design.py; the records
        # it reads come from build/experiments/c1.json.
        import c1_design
        inputs_file=args.prepared/"c1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"c1_part","P")
        part=part if part in c1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=c1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("C1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=c1_design.VERSION,design_sha256=c1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="al1":
        # Quest alias fills in a new game, and leveled lists with and without
        # the epic-chance global (docs/al1.md): the design is fixed in
        # al1_design.py; the records it reads come from build/experiments/al1.json.
        import al1_design
        inputs_file=args.prepared/"al1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"al1_part","P")
        part=part if part in al1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=al1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("AL1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        from_menu=part in al1_design.FROM_MENU
        experiment=dict(name=name,part=part,design_version=al1_design.VERSION,design_sha256=al1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        from_menu=from_menu,startup_lines=al1_design.startup_lines(inputs) if from_menu else [],
                        load_order={k.casefold():v for k,v in inputs["load_order"].items()},
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="dm1":
        # Hits counted by hit events, their losses, death, Kill, IsDead at start
        # and placed actors' derived values (docs/dm1.md): the design is fixed
        # in dm1_design.py; the records it reads come from build/experiments/dm1.json.
        # The hit counter, osp_hits.pex, is found next to the probe and installed with it.
        import dm1_design
        inputs_file=args.prepared/"dm1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"dm1_part","P")
        part=part if part in dm1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=dm1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("DM1 needs --probe FILE (the compiled osp_probe.pex)")
        hits=pex.parent/(HITS_SCRIPT+".pex")
        if not hits.is_file():raise ValueError("DM1 needs "+HITS_SCRIPT+".pex next to the probe")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest(),
                   extra=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())])
        experiment=dict(name=name,part=part,design_version=dm1_design.VERSION,design_sha256=dm1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="am1":
        # The ammunition that comes with a weapon, and leveled lists with a
        # maximum count and a list global that is not constant (docs/am1.md):
        # the design is fixed in am1_design.py; the records it reads come from
        # build/experiments/am1.json.
        import am1_design
        inputs_file=args.prepared/"am1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"am1_part","P")
        part=part if part in am1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=am1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("AM1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=am1_design.VERSION,design_sha256=am1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="ef1":
        # Effects of the game's own items and spells (docs/ef1.md): the design
        # is fixed in ef1_design.py; the records it reads come from
        # build/experiments/ef1.json. Like DM1 it uses our second script,
        # osp_hits.pex, found next to the probe and installed with it.
        import ef1_design
        inputs_file=args.prepared/"ef1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"ef1_part","P")
        part=part if part in ef1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=ef1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("EF1 needs --probe FILE (the compiled osp_probe.pex)")
        hits=pex.parent/(HITS_SCRIPT+".pex")
        if not hits.is_file():raise ValueError("EF1 needs "+HITS_SCRIPT+".pex next to the probe")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest(),
                   extra=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())])
        experiment=dict(name=name,part=part,design_version=ef1_design.VERSION,design_sha256=ef1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="pk1":
        # The game's own perks on the player and a placed actor (docs/pk1.md):
        # the design is fixed in pk1_design.py; the records it reads come from
        # build/experiments/pk1.json. Like DM1 it uses our second script,
        # osp_hits.pex, found next to the probe and installed with it.
        import pk1_design
        inputs_file=args.prepared/"pk1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        part=getattr(args,"pk1_part","P")
        part=part if part in pk1_design.PARTS else "P"
        probe_log="osp_"+token
        steps,reads=pk1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("PK1 needs --probe FILE (the compiled osp_probe.pex)")
        hits=pex.parent/(HITS_SCRIPT+".pex")
        if not hits.is_file():raise ValueError("PK1 needs "+HITS_SCRIPT+".pex next to the probe")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest(),
                   extra=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())])
        experiment=dict(name=name,part=part,design_version=pk1_design.VERSION,design_sha256=pk1_design.design_digest(),
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf1":
        # Confirmation batch 1 (docs/cf1.md): five rules written after C1's,
        # AV1's and DM1's data, predicted before this run in
        # docs/cf1-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf1.json) are pinned in cf1_design.py and checked
        # here, before anything is launched. Part B uses osp_hits.pex as DM1 did.
        import cf1_design
        prereg=(ROOT/cf1_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf1_design.PREREGISTRATION_SHA256:
            raise ValueError("CF1: "+cf1_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf1.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf1_design.INPUTS_SHA256:
            raise ValueError("CF1: cf1.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf1_part","A")
        part=part if part in cf1_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf1_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF1 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        if part=="B":
            hits=pex.parent/(HITS_SCRIPT+".pex")
            if not hits.is_file():raise ValueError("CF1 part B needs "+HITS_SCRIPT+".pex next to the probe")
            probe["extra"]=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())]
        experiment=dict(name=name,part=part,design_version=cf1_design.VERSION,design_sha256=cf1_design.design_digest(),
                        preregistration_sha256=cf1_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf2":
        # Confirmation batch 2 (docs/cf2.md): three rules written after IT1's
        # and AM1's data, predicted before this run in
        # docs/cf2-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf2.json) are pinned in cf2_design.py and checked
        # here, before anything is launched. The probe alone (no hits script).
        import cf2_design
        prereg=(ROOT/cf2_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf2_design.PREREGISTRATION_SHA256:
            raise ValueError("CF2: "+cf2_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf2.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf2_design.INPUTS_SHA256:
            raise ValueError("CF2: cf2.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf2_part","A")
        part=part if part in cf2_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf2_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF2 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf2_design.VERSION,design_sha256=cf2_design.design_digest(),
                        preregistration_sha256=cf2_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf4":
        # Confirmation batch 4 (docs/cf4.md): two rules written after DM1's
        # and EF1's data, predicted before this run, and two first
        # measurements with their criteria fixed beforehand, in
        # docs/cf4-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf4.json) are pinned in cf4_design.py and checked
        # here, before anything is launched. Part B uses osp_hits.pex as EF1 did.
        import cf4_design
        prereg=(ROOT/cf4_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf4_design.PREREGISTRATION_SHA256:
            raise ValueError("CF4: "+cf4_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf4.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf4_design.INPUTS_SHA256:
            raise ValueError("CF4: cf4.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf4_part","A")
        part=part if part in cf4_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf4_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF4 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        if part=="B":
            hits=pex.parent/(HITS_SCRIPT+".pex")
            if not hits.is_file():raise ValueError("CF4 part B needs "+HITS_SCRIPT+".pex next to the probe")
            probe["extra"]=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())]
        experiment=dict(name=name,part=part,design_version=cf4_design.VERSION,design_sha256=cf4_design.design_digest(),
                        preregistration_sha256=cf4_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf5":
        # Confirmation batch 5 (docs/cf5.md): five rules written after CF3's
        # and CF4's data, predicted before this run in
        # docs/cf5-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf5.json, part A) are pinned in cf5_design.py and
        # checked here, before anything is launched. Part A reads through the
        # probe (CF4's routes); part B moves the player (CF3's routes, no probe).
        import cf5_design
        prereg=(ROOT/cf5_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf5_design.PREREGISTRATION_SHA256:
            raise ValueError("CF5: "+cf5_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        part=getattr(args,"cf5_part","A")
        part=part if part in cf5_design.PARTS else "A"
        common=dict(name=name,part=part,design_version=cf5_design.VERSION,design_sha256=cf5_design.design_digest(),
                    preregistration_sha256=cf5_design.PREREGISTRATION_SHA256)
        if part=="A":
            inputs_file=args.prepared/"cf5.json"
            raw=inputs_file.read_bytes();inputs=json.loads(raw)
            if hashlib.sha256(raw).hexdigest()!=cf5_design.INPUTS_SHA256:
                raise ValueError("CF5: cf5.json is not the input fixed in the pre-registration (SHA-256 differs)")
            probe_log="osp_"+token
            steps,reads=cf5_design.steps(part,inputs,probe_log)
            sequence=json.dumps(dict(steps=steps),sort_keys=True)
            pex=getattr(args,"probe",None)
            if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF5 part A needs --probe FILE (the compiled osp_probe.pex)")
            probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
            experiment=dict(common,inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                            snapshot_count=1+sum("tag" in step for step in steps))
        else:
            if not WINDOWS:raise ValueError("CF5 part B holds movement keys through the native Windows boundary only")
            design=cf5_design.make_design()
            if design["sha256"]!=cf5_design.M.design_digest(design):raise ValueError("CF5: the design does not match its digest")
            steps,_=cf5_design.steps(part,None,None)
            for step in steps:
                for line in step.get("commands",()):validate_command(line)
            experiment=dict(common,design=design,snapshot_count=1,scene_count=sum("scene" in s for s in steps))
            sequence=json.dumps(design,sort_keys=True)
    elif name=="cf6":
        # Confirmation batch 6 (docs/cf6.md): the perk rank rule PK1 left
        # unjudged (part A, PK1's part C route, osp_hits.pex as PK1) and a
        # first measurement of what a never-opened container's record fixes
        # against what is drawn for it (part B), predicted before this run in
        # docs/cf6-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf6.json) are pinned in cf6_design.py and checked
        # here, before anything is launched.
        import cf6_design
        prereg=(ROOT/cf6_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf6_design.PREREGISTRATION_SHA256:
            raise ValueError("CF6: "+cf6_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf6.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf6_design.INPUTS_SHA256:
            raise ValueError("CF6: cf6.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf6_part","A")
        part=part if part in cf6_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf6_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF6 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        if part=="A":
            hits=pex.parent/(HITS_SCRIPT+".pex")
            if not hits.is_file():raise ValueError("CF6 part A needs "+HITS_SCRIPT+".pex next to the probe")
            probe["extra"]=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())]
        experiment=dict(name=name,part=part,design_version=cf6_design.VERSION,design_sha256=cf6_design.design_digest(),
                        preregistration_sha256=cf6_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="tp":
        # The test profile (docs/test-profile.md, docs/tp.md): our test plugin, its scripts and the plugin list for
        # this run only. The protocol's SHA-256 and the plugin's are pinned in tp_design.py and checked here, before
        # anything is launched; the inputs come from the plugin's side files under build/.
        import tp_design,tw_design,tt_design,tc_design
        part=getattr(args,"tp_part","0")
        part=part if part in tp_design.PARTS+tw_design.PARTS+tt_design.PARTS+tc_design.PARTS else "0"
        source=getattr(args,"test_plugin",None)
        if not isinstance(source,Path) or not source.resolve().is_relative_to((ROOT/"build").resolve()):
            raise ValueError("TP needs --test-plugin FILE under build/ (the test plugin and its side files)")
        info=test_profile.load_test_plugin(source,getattr(args,"test_plugin_sha256",None))
        index=getattr(args,"test_plugin_index",None)
        # One test plugin per run; the design is the plugin's: the walk gym's (tw_design.py), the talk stage's
        # (tt_design.py), the cell check plugin's (tc_design.py) or the quest lab's.
        other={tw_design.PLUGIN_FILE:tw_design,tt_design.PLUGIN_FILE:tt_design,tc_design.PLUGIN_FILE:tc_design}.get(info["file"])
        if (other.PARTS if other else tp_design.PARTS).count(part)!=1:
            raise ValueError("TP: part W runs the walk gym, part T the talk stage, part C the cell check plugin, parts 0 to 2 the quest lab")
        walk=other is not None   # a design of its own module (not the quest lab's)
        if walk:
            inputs=other.make_inputs(info,index if type(index) is int else -1)
            protocol_path,protocol_sha=other.protocol_of(part,inputs)
        else:
            inputs=tp_design.make_inputs(info,index if type(index) is int else -1)
            protocol_path,protocol_sha=tp_design.protocol_of(part,inputs["lab"])
        protocol=(ROOT/protocol_path).read_bytes()
        if hashlib.sha256(protocol).hexdigest()!=protocol_sha:
            raise ValueError("TP: "+protocol_path+" is not the file fixed before the run (SHA-256 differs)")
        probe_log="osp_"+token
        steps,reads=(other if walk else tp_design).steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("TP needs --probe FILE (the compiled osp_probe.pex)")
        hits=pex.parent/(HITS_SCRIPT+".pex")
        if not hits.is_file():raise ValueError("TP needs "+HITS_SCRIPT+".pex next to the probe")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest(),
                   extra=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())])
        scripts=[]
        # The test plugin's scripts, our log helper, and a design's own diagnostic scripts (the cell check's).
        for script in sorted(set(info["scripts"])|{TEST_LOG_SCRIPT}|set(inputs.get("extra_scripts",()) if walk else ())):
            if not test_profile.TEST_SCRIPT.fullmatch(script) or script in test_profile.PROBE_SCRIPTS:
                raise ValueError("a test script is ours, osp_NAME, and not the probe's")
            compiled=pex.parent/"test"/(script+".pex")
            if not compiled.is_file():raise ValueError("TP needs the compiled test script "+script+".pex in test/ next to the probe")
            scripts.append(dict(script=script,pex=str(compiled),pex_sha256=hashlib.sha256(compiled.read_bytes()).hexdigest()))
        test_plan=dict(plugins=[dict(file=info["file"],sha256=info["sha256"],bytes=info["bytes"],case_sha256=info["case_sha256"],
                                     writer_commit=inputs.get("writer_commit",other.WRITER_COMMIT) if walk else {1:tp_design.WRITER_COMMIT,2:tp_design.LAB2_WRITER_COMMIT,4:tp_design.LAB4_WRITER_COMMIT}[inputs["lab"]])],
                       plugin_path=info["path"],mod_index=inputs["mod_index"],scripts=scripts,plugins_txt=str(plugins_txt),
                       save_folder=test_profile.TEST_SAVE_FOLDER,
                       measurement_saves=None if measurement_saves is None else str(measurement_saves))
        experiment=dict(name=name,part=part,design_version=other.version_of(part,inputs) if walk else tp_design.version_of(part,inputs["lab"]),
                        design_sha256=other.digest_of(part,inputs) if walk else tp_design.digest_of(part,inputs["lab"]),
                        protocol_sha256=protocol_sha,inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf7":
        # Confirmation batch 7 (docs/cf7.md): EX1's B3R rules at new points
        # (part A, reads only) and three of CF6's container readings at new
        # bases (part B, placed copies), predicted before this run in
        # docs/cf7-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf7.json) are pinned in cf7_design.py and checked
        # here, before anything is launched.
        import cf7_design
        prereg=(ROOT/cf7_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf7_design.PREREGISTRATION_SHA256:
            raise ValueError("CF7: "+cf7_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf7.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf7_design.INPUTS_SHA256:
            raise ValueError("CF7: cf7.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf7_part","A")
        part=part if part in cf7_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf7_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF7 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf7_design.VERSION,design_sha256=cf7_design.design_digest(),
                        preregistration_sha256=cf7_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf8":
        # Confirmation batch 8 (docs/cf8.md): EX1's land readings at new
        # points (part A, cell loads and console positions) and CF7's two
        # observed container readings at new bases (part B, placed copies),
        # predicted before this run in docs/cf8-preregistration.md, whose
        # SHA-256 and the private input's (build/experiments/cf8.json) are
        # pinned in cf8_design.py and checked here, before anything is launched.
        import cf8_design
        prereg=(ROOT/cf8_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf8_design.PREREGISTRATION_SHA256:
            raise ValueError("CF8: "+cf8_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf8.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf8_design.INPUTS_SHA256:
            raise ValueError("CF8: cf8.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf8_part","AT")
        part=part if part in cf8_design.PARTS else "AT"
        probe_log="osp_"+token
        steps,reads=cf8_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF8 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf8_design.VERSION,design_sha256=cf8_design.design_digest(),
                        preregistration_sha256=cf8_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf9":
        # Confirmation batch 9 (docs/cf9.md): children whose own flag differs
        # from their enable chain (part O, cell loads and console toggles) and
        # three rules EX1's design 3 supported (part X: aliases, globals set
        # and read back, console toggles), predicted before this run in docs/cf9-preregistration.md, whose
        # SHA-256 and the private input's (build/experiments/cf9.json) are
        # pinned in cf9_design.py and checked here, before anything is launched.
        import cf9_design
        prereg=(ROOT/cf9_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf9_design.PREREGISTRATION_SHA256:
            raise ValueError("CF9: "+cf9_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf9.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf9_design.INPUTS_SHA256:
            raise ValueError("CF9: cf9.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf9_part","O")
        part=part if part in cf9_design.PARTS else "O"
        probe_log="osp_"+token
        steps,reads=cf9_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF9 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf9_design.VERSION,design_sha256=cf9_design.design_digest(),
                        preregistration_sha256=cf9_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf10":
        # Confirmation batch 10 (docs/cf10.md): EX1's B2L and B6M readings that
        # macOS and Linux supported alike (part A: placed actors read loaded after
        # a move; part B: one cell load per launch), predicted before this run in
        # docs/cf10-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf10.json) are pinned in cf10_design.py and checked here, before anything is launched.
        import cf10_design
        prereg=(ROOT/cf10_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf10_design.PREREGISTRATION_SHA256:
            raise ValueError("CF10: "+cf10_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf10.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf10_design.INPUTS_SHA256:
            raise ValueError("CF10: cf10.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf10_part","A")
        part=part if part in cf10_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf10_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF10 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf10_design.VERSION,design_sha256=cf10_design.design_digest(),
                        preregistration_sha256=cf10_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf12":
        # Confirmation batch 12 (docs/cf12.md): condition functions read by the
        # console into the scratch global (C1's route) and the records a
        # reference answers from, predicted before this run in docs/cf12-preregistration.md, whose SHA-256 and the
        # private input's (build/experiments/cf12.json) are pinned in cf12_design.py and checked here, before anything is launched.
        import cf12_design
        prereg=(ROOT/cf12_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf12_design.PREREGISTRATION_SHA256:
            raise ValueError("CF12: "+cf12_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf12.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf12_design.INPUTS_SHA256:
            raise ValueError("CF12: cf12.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf12_part","A")
        part=part if part in cf12_design.PARTS else "A"
        probe_log="osp_"+token
        steps,reads=cf12_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF12 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        experiment=dict(name=name,part=part,design_version=cf12_design.VERSION,design_sha256=cf12_design.design_digest(),
                        preregistration_sha256=cf12_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    elif name=="cf13":
        # Confirmation batch 13 (docs/cf13.md): AV1's, E1's and EF1's cases at new
        # bases, values and levels (part V: actor values; part E: effects, the
        # hit counter beside the probe), predicted before this run in
        # docs/cf13-preregistration.md, whose SHA-256 and the private input's
        # (build/experiments/cf13.json) are pinned in cf13_design.py and checked here, before anything is launched.
        import cf13_design
        prereg=(ROOT/cf13_design.PREREGISTRATION).read_bytes()
        if hashlib.sha256(prereg).hexdigest()!=cf13_design.PREREGISTRATION_SHA256:
            raise ValueError("CF13: "+cf13_design.PREREGISTRATION+" is not the file fixed before the run (SHA-256 differs)")
        inputs_file=args.prepared/"cf13.json"
        raw=inputs_file.read_bytes();inputs=json.loads(raw)
        if hashlib.sha256(raw).hexdigest()!=cf13_design.INPUTS_SHA256:
            raise ValueError("CF13: cf13.json is not the input fixed in the pre-registration (SHA-256 differs)")
        part=getattr(args,"cf13_part","V")
        part=part if part in cf13_design.PARTS else "V"
        probe_log="osp_"+token
        steps,reads=cf13_design.steps(part,inputs,probe_log)
        sequence=json.dumps(dict(steps=steps),sort_keys=True)
        pex=getattr(args,"probe",None)
        if not isinstance(pex,Path) or not pex.is_file():raise ValueError("CF13 needs --probe FILE (the compiled osp_probe.pex)")
        probe=dict(log=probe_log,pex=str(pex),pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
        if part=="E":
            hits=pex.parent/(HITS_SCRIPT+".pex")
            if not hits.is_file():raise ValueError("CF13 part E needs "+HITS_SCRIPT+".pex next to the probe")
            probe["extra"]=[dict(script=HITS_SCRIPT,pex=str(hits),pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())]
        experiment=dict(name=name,part=part,design_version=cf13_design.VERSION,design_sha256=cf13_design.design_digest(),
                        preregistration_sha256=cf13_design.PREREGISTRATION_SHA256,
                        inputs_sha256=hashlib.sha256(raw).hexdigest(),inputs=inputs,reads=reads,probe=probe,
                        snapshot_count=1+sum("tag" in step for step in steps))
    else:
        experiment=json.loads((args.prepared/(name+".json")).read_text())
        sequence=(args.prepared/experiment["sequence"]).read_text()
        steps=parse_sequence(sequence)
        if not any("tag" in step for step in steps):raise ValueError("experiment has no snapshots")
        experiment["snapshot_count"]=1+sum("tag" in step for step in steps)
    if any("hold" in s for s in steps) and name not in ("m1","it1","cf3","cf5"):raise ValueError("key holds are M1, IT1, CF3 and CF5 only")
    if any("scene" in s for s in steps) and name not in ("m1","jump","it1","cf3","cf5"):raise ValueError("scene dumps are M1, JUMP, IT1, CF3 and CF5 only")
    batch="osp_"+token
    if any(c in save.stem for c in '\r\n";'):
        raise ValueError("unsafe save filename for console load")
    # Startup batch must be strictly ASCII before any temporary write.
    save.stem.encode("ascii")
    native=profile.get("platform")=="windows"
    proton=profile.get("platform")=="linux-proton"
    for p in ((profile["loader"],profile["game"]) if native else (profile["proton"],profile["loader"],profile["game"]) if proton
              else (profile["wine"], profile["loader"])):
        if not Path(p).is_file():raise ValueError("launch component missing: "+p)
    for key in (() if native else ("prefix",) if proton else ("engine", "bottle")):
        if not Path(profile[key]).is_dir():raise ValueError("launch component missing: "+profile[key])
    built=ROOT/"build/osp_measure.dll"
    installed=Path(profile["loader"]).parent/"Data/F4SE/Plugins/osp_measure.dll"
    built_hash=hashlib.sha256(built.read_bytes()).hexdigest() if built.exists() else None
    installed_hash=hashlib.sha256(installed.read_bytes()).hexdigest() if installed.exists() else None
    return dict(token=token,name=name,profile=profile,save=str(save),experiment=experiment,
                execution_mode=mode or ("burst" if name=="e1" else "step"),validation=validation,
                console_timing="toggle_return",
                steps=steps,batch=batch,startup="bat "+batch+"_start",
                command=[profile["loader"]] if native else [profile["proton"],"run",Path(profile["loader"]).name] if proton
                        else [profile["wine"],profile["loader"]],
                game_directory=str(Path(profile["loader"]).parent),
                provenance_file=str(provenance_file),sequence_sha256=hashlib.sha256(sequence.encode()).hexdigest(),
                plugin_build_sha256=built_hash,plugin_installed_sha256=installed_hash,
                settings_override_sha256=hashlib.sha256(selected_list.read_bytes()).hexdigest() if isinstance(selected_list,Path) else None,
                plugin_matches=bool(built_hash and built_hash==installed_hash),
                documents=str(documents),saves_directory=str(saves),
                run_directory=str(args.output/(("T-" if test else "")+name+"-"+token)),
                plugins_txt=None if plugins_txt is None else str(plugins_txt),
                **({"test_profile":test_plan} if test else {}),
                **({"local_save_path":local} if local is not None else {}),
                **({"expected_player":expected_player} if expected_player else {}))


MAX_DIAGNOSTIC_CAPTURES=12


def diagnostic_tags(plan,text):
    """--diagnostic-captures: snapshot tags of the plan after which the screen
    is pictured; the plan's experiment, steps and waits stay as they are."""
    tags=[t.strip() for t in text.split(",") if t.strip()]
    known={s["tag"] for s in plan["steps"] if "tag" in s}
    unknown=[t for t in tags if t not in known]
    if unknown:raise ValueError("--diagnostic-captures names no snapshot of this plan: "+", ".join(unknown))
    if not tags or len(tags)>MAX_DIAGNOSTIC_CAPTURES or len(set(tags))!=len(tags):
        raise ValueError("--diagnostic-captures takes 1 to %d distinct snapshot tags"%MAX_DIAGNOSTIC_CAPTURES)
    return tags


def guard_combat_capture(provenance,tag,value,run):
    """Stop at the first crippled/paused endpoint; never count later windows."""
    if not provenance.get("time_probe"):return
    from analyze_e2 import ap_progress,window_evidence
    if tag=="ap_calibration_after":
        before=json.loads((run/"ap_calibration_before.json").read_text())
        if not ap_progress(before,value,provenance["time_probe"])["advanced"]:
            raise RuntimeError("AP calibration has no independent progression signal")
    if "_heal_" in tag or "_damage_" in tag:
        before=value if "_heal_" in tag else json.loads((run/(tag.replace("_damage_","_heal_")+".json")).read_text())
        evidence=window_evidence(provenance,before,value,0)
        if not evidence["body_conditions_known"] or not evidence["body_restored_before"] or evidence["crippled"]:
            raise RuntimeError("body-condition guard: stop from this pair onward")
        if "_damage_" in tag and not evidence["time_advanced"]:
            raise RuntimeError("AP witness absent: stop from this pair onward and inspect screenshot")


def console_places(plan):
    """Where the game may write the console output file the jump names: the
    game folder (its working folder) and the documents folder."""
    name=plan["experiment"]["console_file"]
    return [("game folder",Path(plan["game_directory"])/name),("documents folder",Path(plan["documents"])/name)]


def probe_places(plan):
    """The probe's install place (the game's loose script folder) and the
    game's script log folder under the documents folder."""
    return (Path(plan["game_directory"])/"Data"/"Scripts"/(PROBE_SCRIPT+".pex"),
            Path(plan["documents"])/"Logs"/"Script")


PROBE_SCRIPT="osp_probe"
# Experiments that read through the probe (installed and removed by the run).
PROBE_EXPERIMENTS=("jump","av1","it1","c1","al1","dm1","am1","ef1","pk1","cf1","cf2","cf4","cf5","cf6","cf7","cf8","cf9","cf10","cf12","cf13","tp")
# DM1's hit counter (docs/dm1.md), our second script, installed beside the probe.
HITS_SCRIPT="osp_hits"
# The test profile's log helper (papyrus/test/osp_tplog.psc), installed with our test plugin's scripts.
TEST_LOG_SCRIPT="osp_tplog"
# The test profile's cell gate (docs/tp.md): how long the harness waits for the check's lines in the user log.
GATE_SECONDS=20
# The probe's silence guard: a probe batch closes with Mark, whose line the probe writes at once. Before each batch,
# every Mark sent two or more probe batches earlier must be in the user log, waited for up to MARK_GRACE_SECONDS.
# A game menu over the world stops the script calls (CF13 part E, 2026-12-13: a menu opened, the run went on typing
# 16 minutes and timed out at its quit), and a console key the game missed sends the batch's text into the world
# instead; either way the marks stop, and the run stops at once with this status instead of timing out.
MARK_GRACE_SECONDS=30
MARK_CALL=re.compile(r'cgf "osp_probe\.Mark" "[^"]*" "([^"]+)"',re.I)
MARK_LINE=re.compile(r'\] osp (\S+) mark 1\b',re.I)


def batch_marks(commands):
    """The Mark tags a batch's commands send (the probe's closing call of a batch)."""
    return [m.group(1) for m in (MARK_CALL.match(c) for c in commands) if m]


def missing_marks(text,expected):
    """The expected Mark tags whose answer line the user log text does not hold (tags compared without case: the
    game's log may change it)."""
    seen={m.group(1).casefold() for m in MARK_LINE.finditer(text)}
    return [tag for tag in expected if tag.casefold() not in seen]


def marks_due(sent):
    """The marks to check before the next batch, from the marks of each probe batch sent so far, in order: all but
    the last batch's (its calls may still be running)."""
    return [tag for batch in sent[:-1] for tag in batch]


def await_marks(user_log,due,grace=None,clock=None,sleep=None):
    """Read the probe's user log until every due mark has answered or the grace has passed; the marks still missing.
    Only reads the file."""
    grace=MARK_GRACE_SECONDS if grace is None else grace
    clock=clock or time.monotonic;sleep=sleep or time.sleep
    ends=clock()+grace
    while True:
        text=Path(user_log).read_text(errors="replace") if Path(user_log).is_file() else ""
        missing=missing_marks(text,due)
        if not missing or clock()>=ends:return missing
        sleep(1)
# The game's own INI lists only the strings folder among the loose data
# folders it reads; with it the game did not open the probe's loose script,
# nor the script extender's own new classes (its script log said so, observed
# live 2026-12-05). The probe's runs add the scripts folder, in the journaled
# custom INI, for the run only.
PROBE_DATA_DIRS="STRINGS\\, SCRIPTS\\"


def folder_listing(folder):
    """Every file under a folder: relative path -> size and SHA-256 (sorted);
    {} when the folder does not exist. Directories are listed with None."""
    folder=Path(folder);out={}
    if not folder.is_dir():return out
    for path in sorted(folder.rglob("*")):
        key=path.relative_to(folder).as_posix()
        if path.is_symlink():out[key]="symlink"
        elif path.is_dir():out[key]=None
        else:out[key]=dict(size=path.stat().st_size,sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return out


def script_log_state(logs):
    """What the run may change in the script log folder: refused when it holds
    any file already (the game would rotate it); else which of its folders exist."""
    logs=Path(logs)
    found=[k for k,v in folder_listing(logs).items() if v is not None]
    if found:
        raise RuntimeError("the game's script log folder already holds files ("+str(len(found))+
                           "); the run would rotate them. Move them away first; nothing changed")
    return dict(logs=str(logs),existed=[str(p) for p in (logs.parent,logs,logs/"User") if p.is_dir()])


def clean_script_logs(state,removed=None):
    """Remove the files the game wrote under the script log folder during the
    run (each by its exact path, never recursively) and the folders it made,
    so the folder is as the run found it. Returns what was removed (added to
    `removed` when given, so an interrupted pass keeps its count)."""
    logs=Path(state["logs"]);removed=dict(files=0,folders=0) if removed is None else removed
    if not logs.is_dir():return removed
    for path in sorted(logs.rglob("*"),key=lambda p:len(p.parts),reverse=True):
        if path.is_symlink():raise RuntimeError("a link in the script log folder; left as is")
        if path.is_file():path.unlink();removed["files"]+=1
    for path in sorted([p for p in logs.rglob("*") if p.is_dir()]+[logs,logs.parent],key=lambda p:len(p.parts),reverse=True):
        if path.is_dir() and str(path) not in state["existed"] and not any(path.iterdir()):
            path.rmdir();removed["folders"]+=1
    return removed


def clean_script_logs_when_free(state,gone,timeout=60.0,pause=1.0):
    """clean_script_logs once the game is gone. A file still held is tried again
    until `timeout`: Windows reports a process ended while it still closes its
    files (observed 2026-12-13: the game ended by itself, the cleanup 43 ms
    later met PermissionError and left the script log folder). Bounded; the last
    error is raised. Returns what was removed and how many passes it took."""
    removed=dict(files=0,folders=0);end=time.monotonic()+timeout;passes=0
    while True:
        passes+=1
        try:
            if not gone():raise PermissionError("the game still runs")
            clean_script_logs(state,removed);removed["passes"]=passes
            return removed
        except PermissionError:
            if time.monotonic()>=end:raise
            time.sleep(pause)


def recover_run(run,game_running):
    """--recover RUN: the files from the run's journal, then its script log
    folder. A journal already restored (the run put its files back but its
    script log cleanup failed) still gets the script log folder put back; with
    no script log record it is refused as before."""
    if game_running():raise RuntimeError("recovery requires game closed; no process terminated")
    originals=run/"originals";state=originals/"script-logs.json"
    restored=json.loads((originals/"journal.json").read_text()).get("restored") is True
    if not restored or not state.is_file():FileTransaction.recover(originals)
    out=dict(journal="already restored" if restored else "restored")
    if state.is_file():
        out["script_logs"]=clean_script_logs_when_free(json.loads(state.read_text()),lambda:not game_running())
    return out


def collect_probe(plan,run,log):
    """Copies the probe's user log (probe.log) and the main script log
    (papyrus.log) into the run, raw and never published."""
    _,logs=probe_places(plan);name=plan["experiment"]["probe"]["log"]
    found={}
    for label,path in (("probe.log",logs/"User"/(name+".0.log")),("papyrus.log",logs/"Papyrus.0.log")):
        if path.is_file() and not path.is_symlink():
            data=path.read_bytes();atomic_bytes(run/label,data)
            found[label]=dict(bytes=len(data),sha256=hashlib.sha256(data).hexdigest())
    write_json(run/"probe-log.json",dict(found=found,listing=sorted(folder_listing(logs))))
    log("probe_log",found=sorted(found))


def collect_console(plan,run,log):
    """Copies the console output file into the run (console.txt, raw, never
    published) before the restoration removes it; says where it was found."""
    found=[(label,path) for label,path in console_places(plan) if path.is_file() and not path.is_symlink()]
    if not found:
        write_json(run/"console-file.json",dict(found_in=None,reason="no console output file in the game folder or the documents folder"))
        log("console_file",found_in=None);return
    label,path=found[0];data=path.read_bytes()
    atomic_bytes(run/"console.txt",data)
    write_json(run/"console-file.json",dict(found_in=label,bytes=len(data),sha256=hashlib.sha256(data).hexdigest(),
                                            also_in=[l for l,_ in found[1:]]))
    log("console_file",found_in=label,bytes=len(data))


def check_load_order(ready,expected):
    """The jump's form IDs hold only for the load order they were written for:
    every plugin it names must stand at that index in the ready snapshot."""
    plugins={str(p.get("name","")).casefold():p for p in ready.get("plugins",{}).get("items",[])}
    for name,index in expected.items():
        p=plugins.get(name)
        if p is None or p.get("kind")!="full" or p.get("mod_index")!=index:
            raise RuntimeError("load order differs from the jump's: "+name+"; no jump command sent")


def execute(plan,args):
    # Also enforce at this callable boundary: no journal, mkdir, INI or launch
    # may precede the non-prompting permission query.
    require_accessibility()
    if not plan["plugin_matches"]:
        raise RuntimeError("install the DLL whose copy is build/osp_measure.dll before execution (dry-run remains available)")
    proof=None
    if plan["name"]=="e1" and plan["execution_mode"]=="burst" and not plan["validation"]:
        proof=require_proof(args.prepared/"burst-validation.json",validation_context(plan,ROOT))
    preflight=launch_preflight(plan['profile'])
    before_processes=preflight['processes']
    run=Path(plan["run_directory"]);run.mkdir(parents=True,exist_ok=False)
    journal=run/"originals";journal.mkdir()
    events=(run/"harness.jsonl").open("x",encoding="utf-8")
    def log(event,**values):
        events.write(json.dumps(dict(event=event,monotonic_ns=time.monotonic_ns(),time_ns=time.time_ns(),**values))+"\n")
        events.flush()
    log('preflight',**preflight)
    write_json(run/"plan.json",plan)
    provenance={} if plan["name"] in ("smoke","m1","jump","av1","it1","c1","al1","dm1","am1","ef1","pk1","cf1","cf2","cf3","cf4","cf5","cf6","cf7","cf8","cf9","cf10","cf12","cf13","tp") else json.loads(Path(plan["provenance_file"]).read_text())
    write_json(run/"provenance.json",provenance)
    transaction=FileTransaction(journal)
    saves=Path(plan.get("saves_directory") or Path(plan["documents"])/"Saves")
    before_saves=save_inventory(saves)
    before_metadata={n:{k:r[k] for k in ("size","mtime_ns")} for n,r in before_saves.items()}
    write_json(run/"saves-before.json",before_saves)
    wine_mac=plan["profile"].get("platform")=="macos-wine"
    if LINUX or wine_mac:
        # Nothing of the run may stay in the game folder (Proton and DXVK write
        # logs and caches next to the game unless told otherwise; Wine on macOS
        # is checked the same way).
        write_json(run/"game-folder-before.json",linux.tree_listing(plan["game_directory"]))
    # macOS: the owner's own saves (the documents folder's Saves, never loaded
    # from) are hashed before and after the run and their sizes and times are
    # checked at every capture; the run folder gets only a count and a digest.
    owner_saves=Path(plan["documents"])/"Saves"
    guard_owner=wine_mac and owner_saves.is_dir() and owner_saves.resolve()!=saves.resolve()
    owner_before=save_inventory(owner_saves) if guard_owner else {}
    owner_metadata={n:{k:r[k] for k in ("size","mtime_ns")} for n,r in owner_before.items()}
    if guard_owner:
        write_json(run/"owner-saves-before.json",dict(count=len(owner_before),inventory_sha256=inventory_digest(owner_before)))
    test=plan.get("test_profile")
    # Windows and the test profile: the owner's Saves (and, in the test profile, the measurement profile's save
    # folder) by names, sizes and times only, never their bytes; a change fails the run, nothing is touched.
    watched_folders={}
    if (WINDOWS or test) and not guard_owner and owner_saves.resolve()!=saves.resolve():
        watched_folders["owner_saves"]=owner_saves
    if test and test.get("measurement_saves"):watched_folders["measurement_saves"]=Path(test["measurement_saves"])
    watched_before={k:test_profile.save_folder_metadata(v) for k,v in watched_folders.items()}
    write_json(run/"save-folders-before.json",{k:None if v is None else len(v) for k,v in watched_before.items()})
    plugins_txt=Path(plan["plugins_txt"]) if plan.get("plugins_txt") else None
    manifest_before=test_profile.data_manifest(plan["game_directory"],plugins_txt)
    write_json(run/"data-manifest-before.json",manifest_before)
    plugins_folder_before=test_profile.folder_files(plugins_txt.parent) if plugins_txt is not None else None
    if plugins_folder_before is not None:write_json(run/"plugins-folder-before.json",plugins_folder_before)
    def owner_check():
        if guard_owner and save_metadata(owner_saves)!=owner_metadata:
            raise RuntimeError("the owner's save folder changed; aborting without touching saves")
        for k,v in watched_folders.items():
            if test_profile.save_folder_metadata(v)!=watched_before[k]:
                raise RuntimeError("a save folder the run never uses changed ("+k+"); aborting without touching saves")
    snapshots=Path(plan["documents"])/"F4SE/osp-measure"
    snapshots.mkdir(parents=True,exist_ok=True)
    index=SnapshotIndex(snapshots,{p.name for p in snapshots.glob("*.json")})
    game=OwnedGame(plan["token"],plan["profile"].get("bottle"),set(before_processes),log)
    console=Console(game,args.console_keycode,log)
    environment=os.environ.copy()
    environment.update(plan["profile"]["environment"],OSP_MEASURE_RUN=plan["token"])
    for key in plan["profile"].get("environment_unset",()):environment.pop(key,None)
    if "wine" in plan["profile"]:
        environment["PATH"]=str(Path(plan["profile"]["wine"]).parent)+os.pathsep+environment.get("PATH","")
    captures=[]; failure=None;cleanup_errors=[]; deadline=time.monotonic()+args.run_timeout
    incoming_handlers={sig:signal.getsignal(sig) for sig in HANDLED_SIGNALS}
    # Read only; a change flags the run and is logged, the game is never stopped for it.
    devices=InputDeviceWatch(log) if LINUX else None
    def bounded_poll(predicate,timeout,description):
        remaining=deadline-time.monotonic()
        if remaining<=0:raise TimeoutError("overall experiment time limit exceeded")
        if devices is None:return poll(predicate,min(timeout,remaining),description)
        def watched():
            devices.check();return predicate()
        return poll(watched,min(timeout,remaining),description)
    def record(capture,tag):
        value=capture.value
        if value.get("session_id")!=index.session:raise RuntimeError("snapshot belongs to another session")
        expected_mode="full" if tag=="ready" else "light"
        if value.get("schema_version")!=4 or value.get("capture_mode")!=expected_mode:
            raise RuntimeError("unexpected capture schema/mode")
        destination=run/(tag+".json")
        atomic_bytes(destination,capture.raw)
        captures.append(dict(tag=tag,path=destination.name,source=str(capture.path),sequence=value["sequence"]))
        log("snapshot",tag=tag,sequence=value["sequence"],path=str(capture.path))
        if tag in plan["experiment"].get("screen_capture_tags",[]):
            screen_capture(run/(tag+".png"),game.pid)
        elif tag in plan.get("diagnostic_capture_tags",()):
            # Asked on the command line, outside the experiment's design: a
            # picture right after the snapshot (the console is open, the world
            # paused), so the measured windows are not touched.
            screen_capture(run/(tag+".png"),game.pid);log("diagnostic_capture",tag=tag)
        if save_metadata(saves)!=before_metadata:raise RuntimeError("save inventory changed; aborting without touching saves")
        owner_check()
        if plan["name"]=="e2":
            try:guard_combat_capture(provenance,tag,value,run)
            except RuntimeError as error:
                log("combat_blocked",tag=tag,reason=str(error))
                screen_capture(run/(tag+"_blocked.png"),game.pid)
                raise
        if plan["name"]=="e2" and "_heal_" in tag:
            health_id=provenance["actor_values"]["health"]["form_id"]
            health=next((r for r in value["player"]["actor_values"] if r.get("form_id")==health_id),{})
            current,maximum=health.get("current"),health.get("maximum")
            if (type(current) not in (int,float) or type(maximum) not in (int,float) or
                not math.isfinite(current) or not math.isfinite(maximum) or
                current<10*provenance["weapon_base_damage"] or abs(current-maximum)>0.001):
                raise RuntimeError("healing/survival check failed; no further combat window opened")
        return value
    def record_scene(capture,name,kind):
        value=capture.value
        if value.get("session_id")!=index.session or value.get("node_dump_schema")!=(2 if kind=="scene" else 1):
            raise RuntimeError("unexpected node dump identity or schema")
        destination=run/(name+"."+kind+".json")
        atomic_bytes(destination,capture.raw)
        captures.append(dict(tag=name,path=destination.name,source=str(capture.path),scene_counter=value.get("dump_counter")))
        log("scene",tag=name,counter=value.get("dump_counter"),complete=value.get("complete"),path=str(capture.path))
        if save_metadata(saves)!=before_metadata:raise RuntimeError("save inventory changed; aborting without touching saves")
        owner_check()
        return value
    previous_source=None
    caps_before=None
    launched=[]
    ready_value={}
    try:
        # The measurement install stays byte-identical (docs/test-profile.md): no test file of ours in the game, the
        # plugin list as recorded, no test-profile run left unrestored. The test profile also needs the baseline.
        problems=test_profile.measurement_guard(plan["game_directory"],plugins_txt,ROOT,Path(plan["run_directory"]).parent)
        if test and test_profile.read_baseline(ROOT) is None:
            problems.append("no baseline of the plugin list (run --test-profile-baseline first)")
        if problems:raise RuntimeError("the game is not in its measurement state: "+"; ".join(problems)+"; nothing changed")
        if WINDOWS and plan["name"] in ("m1","cf3","cf5") and (plan["experiment"].get("design") or {}).get("toggle"):
            # M1 v2, CF3 and CF5's part B tap Caps Lock in the game; the lock is put back after the run.
            caps_before=windows.caps_lock_on();log("caps_lock_before",on=caps_before)
        if isinstance(getattr(args,"input_source",None),str) and args.input_source:
            # The console key did not open under the Brazilian input source in any
            # of twelve symbol keys (observed live, 2026-11-09). Select an already
            # enabled source for the run; the previous one is restored in cleanup.
            previous_source=input_source(args.input_source)
            log("input_source",selected=args.input_source,previous=previous_source)
        prefs,custom=Path(plan["documents"])/"Fallout4Prefs.ini",Path(plan["documents"])/"Fallout4Custom.ini"
        difficulty=getattr(args,"difficulty",None)
        if difficulty is not None and (plan["name"]!="e2" or type(difficulty) is not int or not 0<=difficulty<=5):
            raise ValueError("temporary difficulty override is restricted to E2 and values zero to five")
        transaction.stage_edit(prefs,lambda raw:patch_ini(muted_no_autosave(raw),{("GamePlay","iDifficulty"):str(difficulty)}) if difficulty is not None else muted_no_autosave(raw))
        if difficulty is not None:log("temporary_difficulty_ini",section="GamePlay",value=difficulty,loaded_save_override_unknown=True)
        # A load in sStartingConsoleCommand left the game on its loading card for
        # good (observed live, 2026-11-09). By default the save is loaded through
        # the main menu instead: Return passes the title prompt and then confirms
        # the highlighted CONTINUE, which loads the most recent save. Nothing is
        # typed into a menu, where letters are shortcuts (delete, new game).
        by_menu=getattr(args,"load_by_startup_command",False) is not True
        # A jump from the menu: the startup console command loads the jump's
        # cell from the main menu and no save is loaded, and no key is pressed
        # before it. The game wrote no load or new-game capture in 300 s, with
        # or without Space at the title (observed live, 2026-12-05), so the run
        # waits --menu-load-seconds and goes on to the ready capture; a save's
        # load capture stops it.
        from_menu=plan["name"] in ("jump","al1") and plan["experiment"].get("from_menu") is True
        if from_menu:
            by_menu=False;console.title_key=None
            for line in plan["experiment"]["startup_lines"]:validate_command(line)
        if by_menu:console.title_key=return_key()
        startup={("General","sStartingConsoleCommand"):"" if by_menu else plan["startup"]}
        if plan.get("local_save_path"):
            # macOS: the test save folder, for this run only (the journal puts the INI back).
            startup[("General","sLocalSavePath")]=plan["local_save_path"]+"\\"
            log("local_save_path",folder=plan["local_save_path"])
        transaction.stage_edit(custom,lambda original:patch_ini(original,{**startup,
            ("General","bSaveGameOnQuit"):"0",("SaveGame","bSaveGameOnQuit"):"0",
            ("General","bAlwaysActive"):"1",("SaveGame","bDisableAutoSave"):"1",("SaveGame","bAllowScriptedAutosave"):"0",
            ("SaveGame","bAllowScriptedForceSave"):"0"}))
        control=snapshots/"control.tag";transaction.stage(control,b"")
        game_dir=Path(plan["game_directory"])
        settings_list=getattr(args,"settings_list",None)
        if isinstance(settings_list,Path):
            if plan["name"]!="e2" or not settings_list.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError("temporary settings list is E2-only and must be under build/")
            transaction.stage(game_dir/"Data/F4SE/Plugins/osp_measure_settings.txt",settings_list.read_bytes())
            log("temporary_settings_list",source=str(settings_list),sha256=hashlib.sha256(settings_list.read_bytes()).hexdigest())
        probe=plan["experiment"].get("probe") if plan["name"] in PROBE_EXPERIMENTS else None
        if probe:
            # The probe: our compiled script, loose in the game's script folder
            # for this run only (journaled as absent, so the restoration removes
            # it), and the script log switched on in the custom INI (restored).
            installed,logs=probe_places(plan)
            if installed.exists() or installed.is_symlink():
                raise RuntimeError("a script of the probe's name is already in the game's script folder; nothing changed")
            data=Path(probe["pex"]).read_bytes()
            if hashlib.sha256(data).hexdigest()!=probe["pex_sha256"]:raise RuntimeError("the probe changed since the plan")
            log_state=script_log_state(logs)
            write_json(journal/"script-logs.json",log_state)
            write_json(run/"scripts-before.json",folder_listing(installed.parent))
            transaction.stage(installed,data)
            for extra in probe.get("extra",[]):
                # A second script of ours (DM1's hit counter), journaled as absent like the probe.
                if not re.fullmatch(r"osp_[a-z]{1,16}",extra["script"]):raise RuntimeError("an extra script is ours only")
                place=installed.parent/(extra["script"]+".pex")
                if place.exists() or place.is_symlink():
                    raise RuntimeError("a script of the name "+extra["script"]+" is already in the game's script folder; nothing changed")
                extra_data=Path(extra["pex"]).read_bytes()
                if hashlib.sha256(extra_data).hexdigest()!=extra["pex_sha256"]:raise RuntimeError("the extra script changed since the plan")
                transaction.stage(place,extra_data)
            transaction.rewrite(custom,patch_ini(custom.read_bytes(),{("Papyrus","bEnableLogging"):"1",("Papyrus","bEnableTrace"):"1",
                                                                  ("Archive","sResourceDataDirsFinal"):PROBE_DATA_DIRS}))
            log("probe_installed",sha256=probe["pex_sha256"])
        if test:
            # The test profile: our test plugin in Data, its scripts beside the probe (each journaled as absent, so the
            # restoration removes it), the plugin list as found plus our plugin last and active (journaled, its
            # original put back byte for byte even when the game rewrote it), the launcher's file selection on.
            for entry in test["plugins"]:
                place=game_dir/"Data"/entry["file"]
                if not test_profile.TEST_PLUGIN.fullmatch(entry["file"]) or place.exists() or place.is_symlink():
                    raise RuntimeError("a test plugin of that name is already in Data; nothing more changed")
                data=Path(test["plugin_path"]).read_bytes()
                if hashlib.sha256(data).hexdigest()!=entry["sha256"]:raise RuntimeError("the test plugin changed since the plan")
                transaction.stage(place,data)
            for entry in test["scripts"]:
                if not test_profile.TEST_SCRIPT.fullmatch(entry["script"]) or entry["script"] in test_profile.PROBE_SCRIPTS:
                    raise RuntimeError("a test script is ours only")
                place=game_dir/"Data"/"Scripts"/(entry["script"]+".pex")
                if place.exists() or place.is_symlink():
                    raise RuntimeError("a script of the name "+entry["script"]+" is already in the game's script folder; nothing more changed")
                data=Path(entry["pex"]).read_bytes()
                if hashlib.sha256(data).hexdigest()!=entry["pex_sha256"]:raise RuntimeError("a test script changed since the plan")
                transaction.stage(place,data)
            original=plugins_txt.read_bytes() if plugins_txt.is_file() else b""
            transaction.stage(plugins_txt,test_profile.with_test_plugin(original,test["plugins"][-1]["file"]))
            transaction.force(plugins_txt)
            transaction.rewrite(prefs,patch_ini(prefs.read_bytes(),{("Launcher","bEnableFileSelection"):"1"}))
            log("test_profile_installed",plugins=[e["file"] for e in test["plugins"]],scripts=len(test["scripts"]),
                plugins_txt_sha256=hashlib.sha256(original).hexdigest())
        if from_menu:
            transaction.stage(game_dir/(plan["batch"]+"_start.txt"),("\r\n".join(plan["experiment"]["startup_lines"])+"\r\n").encode("ascii"))
        elif not by_menu:
            transaction.stage(game_dir/(plan["batch"]+"_start.txt"),('load "'+Path(plan["save"]).stem+'"\r\n').encode("ascii"))
        steps=[{"commands":["ospsnap"],"tag":"ready"}]+plan["steps"]
        burst=plan["name"]=="e1" and plan["execution_mode"]=="burst"
        if burst:
            commands=burst_commands(plan["experiment"]["design"],provenance["actor_values"])
            steps=[steps[0],dict(commands=commands,burst=True)]
        def batch_lines(s):
            # An unquoted console output file command is typed, not batched.
            return [c for c in s["commands"] if not (plan["name"]=="jump" and UNQUOTED_SCOF.fullmatch(c))]
        batches=[(game_dir/(plan["batch"]+"_s"+str(i)+".txt"),("\r\n".join(batch_lines(s))+"\r\n").encode("ascii"))
                 for i,s in enumerate(steps) if "commands" in s and batch_lines(s)]
        transaction.stage_many(batches)
        if plan["name"]=="jump" and plan["experiment"].get("readout")=="console":
            # Where the game may write the console output file: journaled as
            # absent, so the run's restoration removes it (console.txt keeps a copy).
            for place in console_places(plan):transaction.watch(place[1])
        log('prelaunch_recheck',**launch_preflight(plan['profile']))
        if plan["profile"].get("logs"):Path(plan["profile"]["logs"]).mkdir(parents=True,exist_ok=True)
        with (run/"launch.log").open("xb") as launch_log:
            game.launched=time.time()
            detach=dict(creationflags=getattr(subprocess,"CREATE_NEW_PROCESS_GROUP",0x200)) if WINDOWS else dict(start_new_session=True)
            launcher=subprocess.Popen(plan["command"],cwd=plan["game_directory"],env=environment,
                                      stdout=launch_log,stderr=subprocess.STDOUT,**detach)
            launched.append(launcher)
            log("launcher",pid=launcher.pid,command=plan["command"])
            bounded_poll(game.discover,args.start_timeout,"cannot prove ownership of a new Fallout4.exe process")
            write_json(run/"owned-game.json",dict(pid=game.pid,command=game.identity[0],started=game.identity[1]))
            refocused=[0.0]
            owned_at=time.monotonic();pending=list(LOAD_CAPTURE_SECONDS) if LINUX or macos() else []
            if LINUX or macos():
                # What each of the first thirty menu keys did, 1.5 s after it.
                def after_key(count):
                    if count<=30:
                        time.sleep(1.5)
                        desktop_capture(run/"captures","key-%02d"%count,game.pid,log,after_owned_s=round(time.monotonic()-owned_at,1))
                console.after_key=after_key
            def loaded_while_in_front():
                capture=index.find(loaded=("post_load_game","new_game") if from_menu else True)
                if capture is None and pending and time.monotonic()-owned_at>=pending[0]:
                    elapsed=time.monotonic()-owned_at
                    while pending and elapsed>=pending[0]:at=pending.pop(0)
                    desktop_capture(run/"captures","load-%03ds"%at,game.pid,log,after_owned_s=round(elapsed,1))
                if capture is not None and from_menu and capture.value.get("event")!="new_game":
                    raise RuntimeError("a save was loaded, not the jump's cell from the menu; no jump command sent")
                if capture is None and time.monotonic()-refocused[0]>=1:
                    refocused[0]=time.monotonic()
                    if WINDOWS:
                        if (console.focus(required=False) and console.title_key is not None
                                and menu_key_due(time.monotonic()-owned_at,console.nudges)):
                            console.windows_menu_nudge()
                            if console.nudges==LINUX_MAX_MENU_KEYS:log("menu_keys_done",count=console.nudges)
                    elif not LINUX:
                        # macOS under Wine: the Windows and Linux schedule (15 s, then every 5 s, at most eight).
                        if (console.focus(required=False) and console.title_key is not None
                                and menu_key_due(time.monotonic()-owned_at,console.nudges)):
                            console.nudge()
                            if console.nudges==LINUX_MAX_MENU_KEYS:log("menu_keys_done",count=console.nudges)
                    elif (console.focus(required=False) and console.title_key is not None
                          and console.nudges<LINUX_MAX_MENU_KEYS
                          and time.monotonic()-owned_at>=LINUX_FIRST_KEY_SECONDS+LINUX_KEY_SPACING_SECONDS*console.nudges):
                        console.nudge()
                        if console.nudges==LINUX_MAX_MENU_KEYS:log("menu_keys_done",count=console.nudges)
                return capture
            if from_menu:
                # No capture marks a cell loaded from the menu: wait a fixed time.
                waited=time.monotonic()+getattr(args,"menu_load_seconds",150)
                loaded=None
                while loaded is None and time.monotonic()<waited:
                    if devices:devices.check()
                    loaded=loaded_while_in_front();time.sleep(1)
                log("menu_load",capture=None if loaded is None else loaded.value.get("event"))
            else:
                loaded=bounded_poll(loaded_while_in_front,args.start_timeout,"no successful autoload snapshot")
            console.focus()
            if WINDOWS:
                # Scancodes are physical keys; the layout is recorded only. The
                # first live run (2026-12-05) typed correctly under a Brazilian
                # ABNT2 layout, and the game ignored a per-window layout request.
                log("keyboard_layout",game_window=windows.keyboard_layout(game.pid))
            log("title_keys",count=console.nudges)
            settle=getattr(args,"settle_seconds",None)
            if isinstance(settle,(int,float)) and settle>0:
                # The load routine returns before the world accepts input.
                time.sleep(settle);console.focus()
            def schema_check(value):
                if value.get("schema_version",0)<4 or not value.get("capabilities",{}).get("light_capture"):
                    raise RuntimeError("install a plugin with light capture (snapshot schema 4) before running experiments")
            if loaded is not None:
                schema_check(loaded.value)
                log("loaded",snapshot=str(loaded.path),session=index.session)
            # An unquoted console output file command is typed, not batched (a
            # first try: through a batch file the game wrote no file, observed
            # live 2026-12-05; typed, neither). A quoted one goes in the batch.
            typed={}
            if plan["name"]=="jump":
                for k,s in enumerate(steps):
                    if s.get("commands") and UNQUOTED_SCOF.fullmatch(s["commands"][0]):
                        typed[k]=s["commands"][0]
            probe_log_name=(plan.get("experiment") or {}).get("probe",{}).get("log") if isinstance((plan.get("experiment") or {}).get("probe"),dict) else None
            probe_user_log=(Path(plan["documents"])/"Logs"/"Script"/"User"/(probe_log_name+".0.log")
                            if probe_log_name and plan.get("documents") else None)
            sent_marks,marks_seen=[],set()
            for i,step in enumerate(steps):
                if devices:devices.check()
                if time.monotonic()>deadline:raise TimeoutError("overall experiment time limit exceeded")
                if not game.alive():raise RuntimeError("owned game exited before experiment completed")
                if step.get("quit"):break
                if "gate" in step:
                    # The test profile's cell check (docs/tp.md): read the user log; a definite mismatch stops the
                    # run before any measured part, lines not yet in the log let it go on (the analysis judges them).
                    import tp_design
                    user_log=Path(plan["documents"])/"Logs"/"Script"/"User"/(plan["experiment"]["probe"]["log"]+".0.log")
                    found=([],False);ends=time.monotonic()+GATE_SECONDS
                    while not found[1] and time.monotonic()<ends:
                        text=user_log.read_text(errors="replace") if user_log.is_file() else ""
                        found=tp_design.cell_gate(text,plan["experiment"]["inputs"],plan["experiment"]["reads"])
                        if not found[1]:time.sleep(1)
                    log("gate",name=step["gate"],complete=found[1],mismatches=found[0])
                    if found[0]:raise RuntimeError("the cell check failed: "+"; ".join(found[0])+"; nothing measured")
                    continue
                if "screenshot" in step:
                    console.close()
                    screen_capture(run/(step["screenshot"]+".png"),game.pid)
                    log("screenshot",name=step["screenshot"]);continue
                if (plan["name"] in PROBE_EXPERIMENTS and plan["name"]!="jump" or plan["name"]=="cf3"
                        or macos() and plan["name"]!="jump") and not step.get("wait_ms"):
                    # A save loaded again mid-run (the player died and the game reloaded it, as in PK1's first pilot):
                    # the probe's script instance and log are gone, so every later read is lost. Stop at once and say so.
                    # On macOS every experiment but JUMP stops so (E2's windows would go on from a reloaded game).
                    extra=index.unexpected()
                    if extra:raise RuntimeError("the game loaded a save during the run (the player died and the game reloaded, or a load): "+extra.name+"; stopped before step "+str(i)+", nothing more sent")
                if "wait_ms" in step:
                    quick=step.get("quick_close") is True and plan["name"]=="cf3"
                    console.close(pause=not quick);began=time.monotonic_ns();time.sleep(step["wait_ms"]/1000)
                    log("wait",step=i,requested_ms=step["wait_ms"],actual_ms=(time.monotonic_ns()-began)/1e6,
                        **({"quick_close":True} if quick else {}))
                    continue
                if "hold" in step:
                    # The world runs only while the console is closed; the keys
                    # are held between two measured pauses (docs/harness.md, M1).
                    console.close();time.sleep(step["before_ms"]/1000)
                    held=console.hold(step["hold"],step["seconds"])
                    time.sleep(step["after_ms"]/1000)
                    log("hold",step=i,name=step["name"],keys=step["hold"],requested_s=step["seconds"],**held)
                    continue
                if "scene" in step:
                    # schema 1 (nodes=) or 2 (nodes2=) dump of one reference, typed
                    # as ospnodes after its request is in control.tag (docs/node-dump.md).
                    name=step["scene"];tag=plan["token"]+":"+name;kind=step["kind"]
                    transaction.rewrite(control,(tag+"\n"+("nodes2=" if kind=="scene" else "nodes=")+step["form_id"]+"\n").encode("ascii"))
                    console.execute("bat "+plan["batch"]+"_s"+str(i))
                    log("batch",step=i,commands=step["commands"],tag=tag)
                    capture=bounded_poll(lambda:index.find_dump(kind,tag),args.snapshot_timeout,"node dump not confirmed: "+tag)
                    record_scene(capture,name,kind)
                    continue
                if i in typed:
                    console.execute(typed[i])
                    if len(step["commands"])==1:continue
                if probe_user_log is not None:
                    # The probe's silence guard (MARK_GRACE_SECONDS): every mark due must have answered.
                    due=[x for x in marks_due(sent_marks) if x not in marks_seen]
                    if due:
                        missing=await_marks(probe_user_log,due)
                        marks_seen.update(x for x in due if x not in missing)
                        if missing:
                            log("probe_silent",step=i,missing=missing,waited_s=MARK_GRACE_SECONDS)
                            raise RuntimeError("probe silent: mark "+", ".join(missing)+" did not answer within "+
                                               str(MARK_GRACE_SECONDS)+" s before step "+str(i)+" (a game menu over "
                                               "the world, or the console out of step); nothing more sent")
                    marks=batch_marks(step["commands"])
                    if marks:sent_marks.append(marks)
                name="burst" if step.get("burst") else step.get("tag")
                tag=plan["token"]+":"+name if name else None
                if tag:transaction.rewrite(control,(tag+"\nmode="+("full" if name=="ready" else "light")+"\n").encode("ascii"))
                if name=="ready" and isinstance(getattr(args,"console_keycode_scan",None),list):
                    # The console key depends on keyboard and input source. In game,
                    # after the load, try each candidate until ready is captured; a
                    # wrong key only moves the character in a session never saved.
                    found=None
                    for candidate in args.console_keycode_scan:
                        console.keycode=candidate;console.opened=False
                        console.execute("bat "+plan["batch"]+"_s"+str(i))
                        try:
                            found=bounded_poll(lambda:index.find(tag=tag),4,"candidate")
                        except TimeoutError:
                            log("console_key_rejected",keycode=candidate);continue
                        log("console_key_found",keycode=candidate);break
                    if found is None:raise TimeoutError("No ready capture with any candidate console key; no further commands sent")
                    index.pending[found.path.name]=found;index.seen.add(found.path.name)
                    index.next_sequence-=1
                else:
                    console.execute("bat "+plan["batch"]+"_s"+str(i))
                log("batch",step=i,commands=step["commands"],tag=tag)
                if any(c.split()[0].casefold()=="coc" for c in step["commands"]):
                    # A cell transition closes the console itself. Toggling it
                    # again before the settling wait instead opened it during
                    # loading and inverted subsequent delivery (observed live on macOS).
                    console.opened=False
                    log("console_transition",step=i,state="closed_by_cell_load")
                names=[p["id"] for p in plan["experiment"]["design"]["points"]] if step.get("burst") else ([name] if name else [])
                for point_name in names:
                    message="snapshot not confirmed: "+str(tag)
                    if point_name=="ready":
                        message="No ready capture: console may not have opened. Check --console-keycode (ABNT2), Accessibility/Automation permission and osp_measure.log; no further commands sent"
                    retries=0 if (point_name=="ready" or step.get("burst")) else 2
                    while True:
                        try:
                            capture=bounded_poll(lambda:index.find(tag=tag),8 if retries else args.snapshot_timeout,message)
                            break
                        except TimeoutError:
                            if not retries:raise
                            # A missed console key leaves the harness and the game out
                            # of step; toggle once more and repeat the capture command.
                            retries-=1;console.opened=False
                            log("capture_retry",step=i,remaining=retries)
                            console.execute("bat "+plan["batch"]+"_s"+str(i))
                    value=record(capture,point_name)
                    if point_name=="ready":
                        expected=plan.get("expected_player")
                        if expected:
                            seen=player_fingerprint(value)
                            log("expected_player",same=seen["sha256"]==expected["sha256"],level=seen["level"],
                                actor_values=seen["actor_values"])
                            if seen["sha256"]!=expected["sha256"]:
                                raise RuntimeError("the loaded save is not the expected one: the player's level or base "
                                                   "actor values differ from --expect-player; no change sent")
                        if loaded is None:schema_check(value)
                        catalog={c.casefold() for c in value.get("console_commands",[])}
                        required={c.split()[0].casefold().rsplit(".",1)[-1] for s in steps for c in s.get("commands",[])}|{"qqq"}
                        # ospnodes is the documented alias of ospsnap's slot, which the
                        # catalogue lists under ospsnap only (docs/node-dump.md).
                        if "ospnodes" in required:required=(required-{"ospnodes"})|{"ospsnap"}
                        required-=NOT_IN_TABLE
                        if plan["name"] in ("jump","al1"):check_load_order(value,plan["experiment"]["load_order"])
                        ready_value=value
                        if test:
                            wrong=test_profile.ready_problems(value,test["plugins"][-1]["file"],test["mod_index"])
                            if wrong:raise RuntimeError("the test profile's load order is not the expected one: "+"; ".join(wrong)+"; no change sent")
                        if required-catalog:raise RuntimeError("required commands absent from SDK table: "+repr(sorted(required-catalog)))
                        if proof and ready_projection(value)!=proof["ready_settings"]:
                            raise RuntimeError("ready settings differ from burst validation; revalidate")
                        if plan["name"] in ("av1","it1","c1","al1","dm1","am1","ef1","pk1","cf1","cf2","cf4","cf5","cf6","cf7","cf8","cf9","cf10","cf12","cf13") and value.get("player",{}).get("level")!=1:
                            raise RuntimeError(plan["name"].upper()+" starts from a level-one save (setlevel cannot lower the level); no change sent")
                        if plan["name"]=="e1":
                            level=value.get("player",{}).get("level")
                            if type(level) is not int or level>plan["experiment"]["design"]["points"][0]["level"]:
                                raise RuntimeError("E1 requires a level-one save; setlevel cannot lower level. Make that existing save the most recent before validation/E1")
                            if proof and initial_projection(value,provenance["actor_values"])!=proof["ready_player"]:
                                raise RuntimeError("initial player observations differ from burst validation; revalidate")
            console.execute("qqq")
            # Wine takes the game's processes down after the window closes: 30 s on Linux.
            bounded_poll(lambda:not game.alive(),30 if LINUX or macos() else 10,"qqq did not exit the owned game")
            index.assert_no_extra()
    except BaseException as error:
        failure=repr(error);log("failure",error=failure)
        if LINUX or macos():
            # What the window showed at the failure, before the game is stopped; never a second failure.
            try:
                if game.alive():desktop_capture(run/"captures","failure",game.pid,log)
            except Exception as capture_error:log("screen_capture_failed",name="failure",error=repr(capture_error))
    finally:
        for sig in HANDLED_SIGNALS:signal.signal(sig,signal.SIG_IGN)
        try:
            if devices:devices.check(force=True)
            try:game.stop()
            except BaseException as error:cleanup_errors.append("process cleanup: "+repr(error))
            if LINUX and launched:
                # `proton run` ends after the game's Wine processes; it is waited
                # for, never signalled, so the files are put back after Wine is done.
                end=time.monotonic()+30
                while launched[0].poll() is None and time.monotonic()<end:time.sleep(0.5)
                code=launched[0].poll();log("launcher_exit",pid=launched[0].pid,returncode=code if isinstance(code,int) else None)
            probe=plan["experiment"].get("probe") if plan["name"] in PROBE_EXPERIMENTS else None
            if plan["name"]=="jump" and not probe:
                try:collect_console(plan,run,log)
                except BaseException as error:cleanup_errors.append("console output file: "+repr(error))
            if probe and (journal/"script-logs.json").is_file():
                try:
                    collect_probe(plan,run,log)
                    removed=clean_script_logs_when_free(json.loads((journal/"script-logs.json").read_text()),
                                                        lambda:not game.alive())
                    log("script_logs_removed",**removed)
                    if folder_listing(probe_places(plan)[1]):cleanup_errors.append("script log folder not back as found")
                except BaseException as error:cleanup_errors.append("script logs: "+repr(error))
            if test and plugins_txt is not None:
                # What the game left in the plugin list before the restoration (its hash only).
                left=plugins_txt.read_bytes() if plugins_txt.is_file() else None
                log("plugins_txt_at_end",sha256=None if left is None else hashlib.sha256(left).hexdigest())
            try:transaction.restore()
            except BaseException as error:cleanup_errors.append("file restoration: "+repr(error))
            try:
                manifest_after=test_profile.data_manifest(plan["game_directory"],plugins_txt)
                write_json(run/"data-manifest-after.json",manifest_after)
                changed=test_profile.manifest_changes(manifest_before,manifest_after)
                if changed:
                    log("data_manifest_changed",names=changed)
                    if test:cleanup_errors.append("the game folder, Data or the plugin list differs from before the run: "+", ".join(changed))
                if plugins_folder_before is not None:
                    plugins_folder_after=test_profile.folder_files(plugins_txt.parent)
                    write_json(run/"plugins-folder-after.json",plugins_folder_after)
                    if plugins_folder_after!=plugins_folder_before:
                        log("plugins_folder_changed")
                        if test:cleanup_errors.append("the plugin list's folder differs from before the run")
                for k,v in watched_folders.items():
                    if test_profile.save_folder_metadata(v)!=watched_before[k]:
                        cleanup_errors.append("a save folder the run never uses changed ("+k+"); nothing restored or removed")
            except BaseException as error:cleanup_errors.append("measurement-state check: "+repr(error))
            if (LINUX or wine_mac) and (run/"game-folder-before.json").is_file():
                after=linux.tree_listing(plan["game_directory"]);write_json(run/"game-folder-after.json",after)
                if after!=json.loads((run/"game-folder-before.json").read_text()):
                    cleanup_errors.append("the game folder differs from before the run")
            if probe and (run/"scripts-before.json").is_file():
                # The proof the probe left nothing: the script folder as it was.
                after=folder_listing(probe_places(plan)[0].parent);write_json(run/"scripts-after.json",after)
                if after!=json.loads((run/"scripts-before.json").read_text()):
                    cleanup_errors.append("the game's script folder differs from before the run")
            if caps_before is not None:
                try:
                    if windows.caps_lock_on()!=caps_before:
                        chain=own_input_begin()
                        try:windows.tap_caps_lock()
                        finally:own_input_end(chain)
                        log("caps_lock_restored")
                    if windows.caps_lock_on()!=caps_before:cleanup_errors.append("Caps Lock state differs from the start")
                except BaseException as error:cleanup_errors.append("Caps Lock restoration: "+repr(error))
            if previous_source:
                try:input_source(previous_source)
                except BaseException as error:cleanup_errors.append("keyboard input source restoration: "+repr(error))
            after_saves=save_inventory(saves)
            if after_saves!=before_saves:cleanup_errors.append("save inventory differs; no saves restored/removed")
            write_json(run/"saves-after.json",after_saves)
            if guard_owner:
                owner_after=save_inventory(owner_saves)
                write_json(run/"owner-saves-after.json",dict(count=len(owner_after),inventory_sha256=inventory_digest(owner_after)))
                if owner_after!=owner_before:cleanup_errors.append("the owner's save folder differs from before the run; nothing restored or removed")
            write_json(run/"result.json",dict(success=failure is None and not cleanup_errors,failure=failure,
                       cleanup_errors=cleanup_errors,captures=captures,execution_mode=plan["execution_mode"],
                       console_text_actions=console.text_actions,burst_validated=bool(proof),
                       measurement_accepted=bool(failure is None and not cleanup_errors and not plan["validation"]),
                       **({"profile":"test","test_plugins":test["plugins"],"test_save_folder":test["save_folder"],
                           "load_order":test_profile.load_order(ready_value)} if test else {}),
                       **(devices.result() if devices else {})))
            events.close()
        finally:
            for sig,handler in incoming_handlers.items():signal.signal(sig,handler)

    if failure or cleanup_errors:raise ExperimentFailed(f"experiment failed: {failure}; see {run/'result.json'}",run)
    return run


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment",nargs="?",type=str.upper,choices=("AL1","AM1","AV1","C1","CF1","CF2","CF3","CF4","CF5","CF6","CF7","CF8","CF9","CF10","CF12","CF13","DM1","E1","E2","EF1","IT1","JUMP","M1","PK1","SMOKE","TP"))
    parser.add_argument("--dry-run",action="store_true")
    parser.add_argument("--preflight",action="store_true")
    parser.add_argument("--validate-burst",action="store_true")
    parser.add_argument("--design",choices=("minimal","full"),default="minimal")
    parser.add_argument("--m1-design",type=int,choices=(1,2),default=2,help="M1 design version (docs/m1.md)")
    parser.add_argument("--highball",type=Path,default=Path.home()/"Library/Application Support/Highball")
    parser.add_argument("--documents",type=Path,default=LINUX_DOCUMENTS if LINUX else Path.home()/"Documents/My Games/Fallout4")
    parser.add_argument("--prepared",type=Path,default=ROOT/"build/experiments")
    parser.add_argument("--output",type=Path,default=ROOT/"build/experiment-runs")
    parser.add_argument("--console-keycode",type=int,default=windows.CONSOLE if WINDOWS else linux.CONSOLE if LINUX else 50,
                        help="macOS virtual key code (default 50), on Windows set-1 scancode (default 41, the key left of 1), on Linux X key code (default 49, the same key)")
    parser.add_argument("--game-dir",type=Path,default=None if LINUX else WINDOWS_GAME,help="Windows and Linux: game folder holding f4se_loader.exe")
    parser.add_argument("--steam-root",type=Path,help="Linux only: the Steam folder (default ~/.local/share/Steam)")
    parser.add_argument("--proton",type=Path,help="Linux only: the proton script (default Proton 7.0 in the Steam folder)")
    parser.add_argument("--proton-logs",type=Path,help="Linux only: folder under build/ for Proton's log, DXVK logs and shader caches (default build/proton)")
    parser.add_argument("--saves-dir",help="save folder under --documents that CONTINUE loads; the default follows sLocalSavePath of Fallout4Custom.ini (Saves itself is refused on Linux and macOS)")
    parser.add_argument("--local-save-path",help="macOS only: a test save folder under --documents; the harness sets sLocalSavePath to it in the journaled Fallout4Custom.ini for the run only")
    parser.add_argument("--expect-player",type=Path,help="a ready snapshot under build/ from a run that loaded the intended save: stop at the ready capture, before any change, when the player's level or base actor values differ")
    parser.add_argument("--diagnostic-captures",help="comma-separated snapshot tags of the plan (at most 12) after which the screen is pictured; a diagnostic outside the design")
    parser.add_argument("--start-timeout",type=float)
    parser.add_argument("--snapshot-timeout",type=float)
    parser.add_argument("--run-timeout",type=float)
    parser.add_argument("--settle-seconds",type=float,default=12,help="wait after the load before the first console command")
    parser.add_argument("--input-source",help="already enabled keyboard input source ID to use during the run, e.g. com.apple.keylayout.US")
    parser.add_argument("--settings-list",type=Path,help="E2 temporary private name list under build/; journal and restore installed list")
    parser.add_argument("--console-keycode-scan",type=lambda s:[int(x) for x in s.split(",")],
                        help="comma-separated key codes to try, in game, until the ready capture arrives")
    parser.add_argument("--load-by-startup-command",action="store_true",
                        help="load through sStartingConsoleCommand (hung the game on Highball) instead of the menu")
    parser.add_argument("--difficulty",type=int,choices=range(6),help="E2-only temporary GamePlay iDifficulty INI stimulus; exact restoration, save precedence unproven")
    parser.add_argument("--situation",type=Path,help="JUMP: a situation file under build/ (tools/situation.py)")
    parser.add_argument("--load-order",type=Path,help="JUMP: JSON object of plugin file name to load-order index (Fallout4.esm is 0)")
    parser.add_argument("--jump-from-menu",action="store_true",help="JUMP: load the cell from the main menu (startup console command), no save loaded")
    parser.add_argument("--menu-load-seconds",type=float,default=150,help="JUMP from the menu: seconds after the game starts before the ready capture")
    parser.add_argument("--readout",choices=("probe","console"),default="probe",help="JUMP: read through the probe (default) or the console output file (unused: 1.10.163 writes none)")
    parser.add_argument("--probe",type=Path,help="JUMP with the probe: the compiled osp_probe.pex under build/")
    parser.add_argument("--trace-changes",action="store_true",help="JUMP with the probe: read the player after each change")
    parser.add_argument("--position-order",default="xyza",help="JUMP: order of the start's setpos x, y, z and angle (a), e.g. zxya")
    parser.add_argument("--extra-changes",type=Path,help="JUMP: a file under build/ of closed-list commands put before the situation's changes")
    parser.add_argument("--av1-part",choices=("A","B"),default="A",help="AV1: part A (XP curve, base values, XP given, value changes) or B (setlevel and relative levels); docs/av1.md")
    parser.add_argument("--it1-part",choices=("P","A","B"),default="P",help="IT1: part P (pilot), A (start inventories and draws) or B (natives, encumbrance, draws at higher levels); docs/it1.md")
    parser.add_argument("--c1-part",choices=("P","Q","A","B","C"),default="P",help="C1: part P (pilot), Q (second pilot: where the record actors are), A (condition functions), B (IT1's open cases) or C (LVLM with chances of nothing); docs/c1.md")
    parser.add_argument("--al1-part",choices=("P","A","B","C"),default="P",help="AL1: part P (pilot), A (alias fills in a new game), B (leveled lists with and without the epic-chance global) or C (the several-candidate alias at two positions in a cluster); docs/al1.md")
    parser.add_argument("--dm1-part",choices=("P","A","B"),default="P",help="DM1: part P (pilot), A (hits: weapons, resistances, damage types, armour) or B (actors: the player's shots, death, Kill, derived values, IsDead at start); docs/dm1.md")
    parser.add_argument("--am1-part",choices=("P","A","B"),default="P",help="AM1: part P (pilot), A (the ammunition that comes with a weapon) or B (LVLM lists with chances, a list global that is not constant); docs/am1.md")
    parser.add_argument("--ef1-part",choices=("P","A","B","C"),default="P",help="EF1: part P (pilot), A (shapes: rates, instants, layers, signs, durations, stacking, conditions, AddSpell, rads, condition functions), B (start spells, addiction) or C (design 3: the sign and AddSpell cases with the attributes raised); docs/ef1.md")
    parser.add_argument("--cf1-part",choices=("A","B"),default="A",help="CF1: part A (functions 359, 73 and 560, relative levels) or B (the player's energy shots); docs/cf1.md")
    parser.add_argument("--cf5-part",choices=("A","B"),default="A",help="CF5: part A (the cell tour: current location, containers) or B (the diagonal and sneaking); docs/cf5.md")
    parser.add_argument("--cf6-part",choices=("A","B"),default="A",help="CF6: part A (the player's shots: the perk rank rule, one removal) or B (never-opened containers: reads and placed copies); docs/cf6.md")
    parser.add_argument("--cf8-part",choices=("AT","AU","B"),default="AT",help="CF8: part AT or AU (cell loads and console positions: land heights and cell borders, the tour in the input order or reversed) or B (placed copies of new container bases); docs/cf8.md")
    parser.add_argument("--cf9-part",choices=("O","X"),default="O",help="CF9: part O (cell loads and console toggles: children whose own flag differs from their enable chain) or X (aliases, globals set and read back, console toggles of enable parents); docs/cf9.md")
    parser.add_argument("--cf10-part",choices=("A","B"),default="A",help="CF10: part A (placed actors read loaded after a move: attributes, level, derived values, default outfit worn) or B (one cell load per launch: leveled actors' level and outfit chance lists); docs/cf10.md")
    parser.add_argument("--cf12-part",choices=("A",),default="A",help="CF12: part A (one launch: condition functions read by the console into the scratch global, and the records a reference answers from); docs/cf12.md")
    parser.add_argument("--cf13-part",choices=("V","E"),default="V",help="CF13: part V (actor values: unlisted defaults, relative levels, Change and RewardXP, derived values above level 50 and attribute 10) or E (effects: layers, an ability, two items of one effect, another actor, addiction cycles); docs/cf13.md")
    parser.add_argument("--cf7-part",choices=("A","B"),default="A",help="CF7: part A (reads only: initial flags, enable parents, globals, placed positions) or B (placed copies of new container bases); docs/cf7.md")
    parser.add_argument("--cf4-part",choices=("A","B"),default="A",help="CF4: part A (the cell tour: dead-at-start flag, current location, containers) or B (addiction odds); docs/cf4.md")
    parser.add_argument("--cf2-part",choices=("A","B"),default="A",help="CF2: part A (containers never opened) or B (weapons given directly, use-all lists with a maximum count); docs/cf2.md")
    parser.add_argument("--pk1-part",choices=("P","A","B","C"),default="P",help="PK1: part P (pilot), A (the player: requirements, abilities, function 277, the XP reward, an item's magnitude and duration, order, tabs, function 14), B (hits: damage taken, the placed attacker's perk) or C (shots: damage dealt, rank); docs/pk1.md")
    parser.add_argument("--profile",choices=("measure","test"),default="measure",help="measure (default): the game as installed; test: our test plugin, its scripts and the plugin list for the run only (docs/test-profile.md), TP only")
    parser.add_argument("--test-plugin",type=Path,help="test profile: our test plugin under build/, its side files beside it (.sha256, .ids.json, .scripts.json, the case file)")
    parser.add_argument("--test-plugin-sha256",help="test profile: the test plugin's SHA-256, checked before anything is written")
    parser.add_argument("--test-plugin-index",type=int,help="test profile: the plugin's expected load-order index (the count of the game's own full plugins)")
    parser.add_argument("--plugins-txt",type=Path,help="the user's plugin list (default on Windows: plugins.txt in %%LOCALAPPDATA%%\\Fallout4)")
    parser.add_argument("--test-profile-baseline",action="store_true",help="record the plugin list's SHA-256 as the measurement state (build/test-profile/baseline.json); refused when a test file of ours is present")
    parser.add_argument("--tp-part",choices=("0","1","2","W","T","C"),default="0",help="TP: part 0 (the smoke cell), 1 (the quest lab, first measurement), 2 (TP2: aliases, objectives, properties, functions 56, 72 and 47), W (the walk gym: placements and rest heights), T (the talk stage: a smoke of its actor, hello, scenes and greeting) or C (the cell check plugin: why the player does not rest); docs/tp.md")
    parser.add_argument("--recover",type=Path,help="restore originals journal; no launch/signals")
    args=parser.parse_args(argv)
    try:
        if args.preflight:
            status=accessibility_status()
            if macos():
                # Both permissions a macOS run needs, read without a prompt.
                status["screen_capture"]=screen_capture_allowed()
                status["idle_seconds"]=mac_idle_seconds()
                # Without this harness's own keys of earlier runs (what the launch guard uses).
                status["person_idle_seconds"]=person_idle_seconds(status["idle_seconds"]) if status["idle_seconds"] is not None else None
            elif WINDOWS:
                status["idle_seconds"]=windows.idle_seconds()
                status["person_idle_seconds"]=person_idle_seconds()
            print(json.dumps(status,indent=2))
            return 0 if status["trusted"] and status.get("screen_capture",True) else 1
        if args.test_profile_baseline:
            plugins_txt=args.plugins_txt if args.plugins_txt is not None else test_profile.find_plugins_txt(test_profile.plugins_folder())
            game_dir=args.game_dir if args.game_dir is not None else WINDOWS_GAME
            if args.dry_run:print("Would record the plugin list's SHA-256 from",plugins_txt)
            else:print(json.dumps(test_profile.record_baseline(ROOT,game_dir,plugins_txt),indent=2))
            return 0
        if args.recover:
            if args.dry_run:print("Would restore exact files from",args.recover/"originals/journal.json")
            else:
                # Files the game wrote in its script log folder during the run
                # (the folder held none before it) go even when the journal is
                # already restored.
                print(json.dumps(recover_run(args.recover,lambda:any(is_game(pid,c) for pid,c in process_list().items()))))
                plan_file=args.recover/"plan.json"
                test=json.loads(plan_file.read_text()).get("test_profile") if plan_file.is_file() else None
                if test:
                    # The test profile: the proof the install is back (no test file of ours, the plugin list as
                    # recorded); a difference is reported and nothing more is touched.
                    plan=json.loads(plan_file.read_text())
                    left=test_profile.measurement_guard(plan["game_directory"],Path(test["plugins_txt"]),ROOT,args.recover.parent)
                    print(json.dumps(dict(test_profile_recovered=not left,problems=left)))
                    if left:raise RuntimeError("the test profile's files are not all back: "+"; ".join(left))
                lock=args.prepared/".run.lock"
                if lock.exists() and process_identity(int(lock.read_text())) is None:lock.unlink()
            return 0
        if args.validate_burst:
            if args.experiment not in (None,"E1"):raise ValueError("--validate-burst is only for E1")
            args.experiment="E1"
        if not args.experiment:parser.error("choose SMOKE, E1, E2, M1, JUMP, AV1, IT1, C1, AL1, DM1, AM1, EF1, PK1, CF1, CF2, CF3, CF4, CF5, CF6, TP or --preflight")
        if args.experiment=="JUMP":
            if args.situation is None or not args.situation.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError("JUMP needs --situation FILE under build/ (a situation file names records)")
            if args.load_order is not None and not args.load_order.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError("--load-order FILE stays under build/")
            for given in (args.probe,args.extra_changes):
                if given is not None and not given.resolve().is_relative_to((ROOT/"build").resolve()):
                    raise ValueError("--probe and --extra-changes files stay under build/")
            if args.readout=="console" and (args.probe is not None or args.trace_changes):
                raise ValueError("--probe and --trace-changes go with the probe's read-out")
        elif (args.situation is not None or args.load_order is not None or args.jump_from_menu
              or args.trace_changes or args.extra_changes is not None or args.position_order!="xyza" or args.readout!="probe"):
            raise ValueError("--situation, --load-order, --jump-from-menu, --readout, --trace-changes, --position-order and --extra-changes are JUMP-only")
        if args.experiment in ("AV1","IT1","C1","AL1","DM1","AM1","EF1","PK1","CF1","CF2","CF4","CF6","CF7","CF8","CF9","CF10","CF12","CF13") or (
                args.experiment=="CF5" and args.cf5_part=="A"):
            if args.probe is None or not args.probe.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError(args.experiment+" needs --probe FILE under build/ (the compiled osp_probe.pex)")
        elif args.experiment not in ("JUMP","TP") and args.probe is not None:
            raise ValueError("--probe is for JUMP, AV1, IT1, C1, AL1, DM1, AM1, EF1, PK1, CF1, CF2, CF4, CF5's part A, CF6, CF7, CF8, CF9, CF10, CF12, CF13 and TP")
        if args.experiment!="IT1" and args.it1_part!="P":
            raise ValueError("--it1-part is IT1-only")
        if args.experiment!="C1" and args.c1_part!="P":
            raise ValueError("--c1-part is C1-only")
        if args.experiment!="AL1" and args.al1_part!="P":
            raise ValueError("--al1-part is AL1-only")
        if args.experiment!="DM1" and args.dm1_part!="P":
            raise ValueError("--dm1-part is DM1-only")
        if args.experiment!="AM1" and args.am1_part!="P":
            raise ValueError("--am1-part is AM1-only")
        if args.experiment!="EF1" and args.ef1_part!="P":
            raise ValueError("--ef1-part is EF1-only")
        if args.experiment!="PK1" and args.pk1_part!="P":
            raise ValueError("--pk1-part is PK1-only")
        if args.experiment!="CF1" and args.cf1_part!="A":
            raise ValueError("--cf1-part is CF1-only")
        if args.experiment!="CF2" and args.cf2_part!="A":
            raise ValueError("--cf2-part is CF2-only")
        if args.experiment!="CF4" and args.cf4_part!="A":
            raise ValueError("--cf4-part is CF4-only")
        if args.experiment!="CF5" and args.cf5_part!="A":
            raise ValueError("--cf5-part is CF5-only")
        if args.experiment!="CF6" and args.cf6_part!="A":
            raise ValueError("--cf6-part is CF6-only")
        if (args.experiment=="TP")!=(args.profile=="test"):
            raise ValueError("TP runs in the test profile (--profile test), and the test profile runs TP only")
        if args.experiment!="TP" and (args.tp_part!="0" or args.test_plugin is not None or args.test_plugin_sha256 is not None
                                      or args.test_plugin_index is not None):
            raise ValueError("--tp-part, --test-plugin, --test-plugin-sha256 and --test-plugin-index are TP-only")
        if args.experiment=="TP":
            if args.probe is None or not args.probe.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError("TP needs --probe FILE under build/ (the compiled osp_probe.pex)")
            if args.test_plugin is None or not args.test_plugin.resolve().is_relative_to((ROOT/"build").resolve()):
                raise ValueError("TP needs --test-plugin FILE under build/")
            if args.test_plugin_index is None or args.test_plugin_sha256 is None:
                raise ValueError("TP needs --test-plugin-sha256 and --test-plugin-index")
            if not WINDOWS and args.plugins_txt is None:
                raise ValueError("the test profile off Windows needs --plugins-txt")
        if args.experiment!="CF7" and args.cf7_part!="A":
            raise ValueError("--cf7-part is CF7-only")
        if args.experiment!="CF8" and args.cf8_part!="AT":
            raise ValueError("--cf8-part is CF8-only")
        if args.experiment!="CF9" and args.cf9_part!="O":
            raise ValueError("--cf9-part is CF9-only")
        if args.experiment!="CF10" and args.cf10_part!="A":
            raise ValueError("--cf10-part is CF10-only")
        if args.experiment!="CF12" and args.cf12_part!="A":
            raise ValueError("--cf12-part is CF12-only")
        if args.experiment!="CF13" and args.cf13_part!="V":
            raise ValueError("--cf13-part is CF13-only")
        if args.experiment!="AV1" and args.av1_part!="A":
            raise ValueError("--av1-part is AV1-only")
        if args.jump_from_menu and args.load_by_startup_command:
            raise ValueError("--jump-from-menu already loads by the startup command")
        if args.difficulty is not None and args.experiment!="E2":raise ValueError("temporary difficulty is E2-only")
        if args.settings_list is not None and args.experiment!="E2":raise ValueError("temporary settings list is E2-only")
        if WINDOWS and args.input_source:raise ValueError("--input-source is macOS-only; Windows sends physical scancodes")
        if LINUX and args.input_source:raise ValueError("--input-source is macOS-only; Linux sends physical X key codes")
        if not LINUX and (args.steam_root is not None or args.proton is not None or args.proton_logs is not None):
            raise ValueError("--steam-root, --proton and --proton-logs are Linux-only")
        smoke=args.experiment=="SMOKE"
        # Defaults for the slower native Windows machine (2 cores, integrated GPU), also on Linux (Proton, 1 GB GPU).
        # macOS too since its menu keys follow the same schedule (the first one 15 s after the game process is found).
        start,snapshot,work=(120,20,300) if smoke else (300,60,14400)
        args.start_timeout=args.start_timeout if args.start_timeout is not None else start
        args.snapshot_timeout=args.snapshot_timeout if args.snapshot_timeout is not None else snapshot
        args.run_timeout=args.run_timeout if args.run_timeout is not None else work
        if any(not math.isfinite(v) or not 0<v<=86400 for v in (args.start_timeout,args.snapshot_timeout,args.run_timeout)):
            raise ValueError("timeouts must be finite positive values up to one day")
        if not 0<=args.console_keycode<=127:raise ValueError("invalid console key code")
        if not math.isfinite(args.settle_seconds) or not 0<=args.settle_seconds<=60:
            raise ValueError("settle seconds must be finite and between zero and 60")
        if args.console_keycode_scan is not None and (not args.console_keycode_scan or
                any(not 0<=code<=127 for code in args.console_keycode_scan)):
            raise ValueError("invalid console key scan")
        if not args.dry_run:require_accessibility()
        plan=prepare_plan(args,validation=args.validate_burst,mode="step" if args.validate_burst else None)
        if args.diagnostic_captures:
            plan["diagnostic_capture_tags"]=diagnostic_tags(plan,args.diagnostic_captures)
        if args.dry_run:
            display={k:v for k,v in plan.items() if k!="steps"}
            display.update(step_count=3 if plan["execution_mode"]=="burst" else len(plan["steps"])+1,
                           snapshot_count=plan["experiment"].get("snapshot_count"),
                           wait_ms=0 if plan["execution_mode"]=="burst" else sum(s.get("wait_ms",0) for s in plan["steps"]),
                           console_text_actions=3 if plan["execution_mode"]=="burst" else None,
                           validation_sessions=2 if args.validate_burst else 0,
                           validation_total_snapshots=18 if args.validate_burst else 0,
                           first_steps=plan["steps"][:4],dry_run=True,
                           accessibility="required before live writes/launch; use --preflight",
                           validation="two fresh sessions, eight ascending points each" if args.validate_burst else "matching --validate-burst proof required for E1 burst",
                           ini_actions="journal exact bytes/mode/timestamps; mute; disable autosaves; restore on exit",
                           shutdown="qqq then only owned PID with ps command/start/environment recheck")
            print(json.dumps(display,indent=2));return 0
        if not args.output.resolve().is_relative_to((ROOT/"build").resolve()):raise ValueError("game-data output must stay under ignored build/")
        if not args.prepared.resolve().is_relative_to((ROOT/"build").resolve()):raise ValueError("prepared data and burst proof must stay under ignored build/")
        if LINUX and not Path(plan["profile"]["logs"]).resolve().is_relative_to((ROOT/"build").resolve()):
            raise ValueError("--proton-logs must stay under ignored build/")
        proof_inputs=validation_context(plan,ROOT) if args.validate_burst else None
        if plan["name"]=="e1" and not args.validate_burst:
            require_proof(args.prepared/"burst-validation.json",validation_context(plan,ROOT))
        lock=args.prepared/".run.lock"
        # SMOKE does not require generated E1/E2 files, but uses this common lock.
        args.prepared.mkdir(parents=True,exist_ok=True)
        with lock.open("x") as stream:stream.write(str(os.getpid()))
        try:
            handlers={sig:signal.getsignal(sig) for sig in HANDLED_SIGNALS}
            def interrupt(signum,frame):raise KeyboardInterrupt("signal "+str(signum))
            for sig in handlers:signal.signal(sig,interrupt)
            try:
                if args.validate_burst:
                    write_json(args.prepared/"burst-validation.json",dict(passed=False,status="pending_or_failed",context=proof_inputs))
                try:
                    run=execute(plan,args);print(run)
                except ExperimentFailed as failed:
                    # PK1 (design 2): a failed run's probe log is still analysed and reported (never judged), so a
                    # death or reload is named with the last read answered; the run stays failed (exit 2).
                    # CF1, CF2, CF4, CF5's part A, CF6, CF7, CF8, CF9, CF10, CF12, CF13 and TP likewise: their verdicts stand only for a run that ended well.
                    if plan["name"] in ("pk1","cf1","cf2","cf4","cf5","cf6","cf7","cf8","cf9","cf10","cf12","cf13","tp") and (failed.run/"probe.log").is_file():
                        subprocess.run([sys.executable,str(ROOT/"tools"/("analyze_"+plan["name"]+".py")),str(failed.run)],check=False)
                    # CF3: a run that stops after the judged blocks keeps their dumps (docs/cf3-preregistration.md).
                    if plan["name"]=="cf3" and (failed.run/"plan.json").is_file():
                        subprocess.run([sys.executable,str(ROOT/"tools"/"analyze_cf3.py"),str(failed.run)],check=False)
                    # CF5's part B: a failed run's dumps are analysed and reported, never judged (docs/cf5-preregistration.md).
                    if plan["name"]=="cf5" and plan["experiment"].get("part")=="B" and (failed.run/"plan.json").is_file():
                        subprocess.run([sys.executable,str(ROOT/"tools"/"analyze_cf5.py"),str(failed.run)],check=False)
                    raise
                if args.validate_burst:
                    print("Waiting for 120 seconds HID inactivity before the fresh burst session",flush=True)
                    wait_for_idle()
                    second=prepare_plan(args,validation=True,mode="burst",save=plan["save"])
                    if validation_context(second,ROOT)!=proof_inputs:raise RuntimeError("validation context changed between sessions")
                    burst=execute(second,args);print(burst)
                    if validation_context(second,ROOT)!=proof_inputs:raise RuntimeError("validation context changed during sessions")
                    proof=make_proof(run,burst,proof_inputs)
                    write_json(args.prepared/"burst-validation.json",proof)
                    print("Eight step/burst observations match; proof recorded")
                elif plan["name"]!="smoke":
                    subprocess.run([sys.executable,str(ROOT/"tools"/("analyze_"+plan["name"]+".py")),str(run)],check=True)
            finally:
                for sig,handler in handlers.items():signal.signal(sig,handler)
        finally:lock.unlink()
    except (OSError,ValueError,RuntimeError,subprocess.SubprocessError) as error:
        parser.exit(2,str(error)+"\n")
    return 0


if __name__=="__main__":raise SystemExit(main())
