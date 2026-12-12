# SPDX-License-Identifier: MIT OR Apache-2.0
"""Linux boundary of the harness (the game under Proton on X11), against a fake
/proc and X11 layer.

Runs on any host: linux_desktop.api() is replaced by FakeLinux, and the
harness's LINUX switch is patched on, so no native call, process or signal is
made. The simulated session drives the real console, key and ownership code
through the fake, which plays the game: it loads on Return, opens its console
on the key left of 1, runs the batch files typed into it and writes snapshots.
"""
import contextlib
import io
import json
import os
import re
from pathlib import Path
import signal
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import run_experiment as harness
import linux_desktop as lin
import windows_desktop as win
from e1_design import ROLES
from burst_validation import make_proof, context as validation_context
import analyze_e1
import harness_result

GAME_COMMAND = "Z:\\synthetic\\Fallout 4\\Fallout4.exe"
OUTCOMES = ("health", "action_points", "carry_weight")


def stat_text(pid, comm, state, start):
    # 52 fields as the kernel writes them; field 22 is the start time.
    fields = [str(pid), "(" + comm + ")", state] + ["0"] * 18 + [str(start)] + ["0"] * 30
    return " ".join(fields)


DEVICE = 'I: Bus=0019 Vendor=0000 Product=0001 Version=0000\nN: Name="%s"\nP: Phys=%s\nS: Sysfs=%s\nH: Handlers=%s \n\n'
DEVICES = (DEVICE % ("Power Button", "PNP0C0C/button/input0", "/devices/synthetic/input/input0", "kbd event0")
           + DEVICE % ("Video Bus", "LNXVIDEO/video/input0", "/devices/synthetic/input/input3", "kbd event3"))
KEYBOARD = DEVICE % ("Synthetic USB Keyboard", "usb-0000:00:14.0-1/input0", "/devices/synthetic/usb1/input/input30",
                     "sysrq kbd leds event20")


class FakeLinux:
    def __init__(self, steam_root):
        self.table = {1: ("systemd", "/sbin/init"),
                      100: ("steam", str(Path(steam_root)/"steamrt64/steam") + " -srt-logger-opened"),
                      101: ("steam.exe", "C:\\windows\\system32\\steam.exe f4se_loader.exe")}
        self.starts = {1: 1, 100: 500, 101: 600}
        self.envs, self.zombies = {}, set()
        self.window_of, self.active, self.focus_ok = {}, None, True
        self.idle, self.events, self.on_key, self.on_stat = 200000, [], None, None
        self.status = dict(display=":1", xtest=True, xdotool="/synthetic/xdotool")
        # The pointer parked in the screen's far corner; the game window where Proton opened it live.
        self.mouse, self.box, self.move_ok = (2550, 1430), (66, 32, 960, 540), True
        # A game that confines the pointer to a screen rectangle (x0, y0, x1, y1),
        # as the game did live under Proton (2026-12-12), or None.
        self.confine = None
        # /proc/bus/input/devices: the machine's own buttons only, as on the test machine.
        self.input_text = DEVICES

    def input_devices_text(self): return self.input_text

    def spawn(self, pid, comm, command, start, env=None, window=None):
        self.table[pid] = (comm, command); self.starts[pid] = start
        if env is not None: self.envs[pid] = env
        if window is not None: self.window_of[window] = pid

    def end(self, pid):
        self.table.pop(pid, None)
        for window in [w for w, p in self.window_of.items() if p == pid]:
            del self.window_of[window]
            if self.active == window: self.active = None

    def pids(self): return sorted(self.table)
    def cmdline(self, pid): return self.table[pid][1] if pid in self.table and pid not in self.zombies else None
    def comm(self, pid): return self.table[pid][0] if pid in self.table else None
    def stat(self, pid):
        if self.on_stat: self.on_stat(pid)
        return ("Z" if pid in self.zombies else "S", self.starts[pid]) if pid in self.table else None
    def environ(self, pid): return self.envs.get(pid) if pid in self.table else None
    def boot_time(self): return 0
    def ticks_per_second(self): return 100
    def active_window_pid(self): return self.window_of.get(self.active)
    def windows(self, pid): return [w for w, p in self.window_of.items() if p == pid]

    def pointer(self): return self.mouse
    def move(self, x, y):
        self.events.append(("move", x, y))
        if self.move_ok: self.mouse = self.clamp((x, y))

    def clamp(self, point):
        if self.confine is None: return point
        x0, y0, x1, y1 = self.confine
        return (min(max(point[0], x0), x1), min(max(point[1], y0), y1))
    def geometry(self, window): return self.box if window in self.window_of else None

    def activate(self, window):
        self.events.append(("activate", window))
        if self.focus_ok: self.active = window

    def key(self, code, down):
        self.events.append(("key", code, down))
        if self.on_key: self.on_key(code, down)

    def idle_milliseconds(self): return self.idle
    def display_status(self): return dict(self.status)
    def capture(self, window, path):
        self.events.append(("capture", window)); Path(path).write_bytes(b"\xff\xd8synthetic")


class Fake(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)
        self.steam = self.root/"Steam"
        self.api = FakeLinux(self.steam)
        for patch in (mock.patch.object(lin, "api", return_value=self.api), mock.patch.object(lin.time, "sleep"),
                      mock.patch.object(harness, "LINUX", True), mock.patch.object(harness, "WINDOWS", False)):
            patch.start(); self.addCleanup(patch.stop)

    def game(self, pid=20, start=100200, env=None):
        self.api.spawn(pid, "Fallout4.exe", GAME_COMMAND, start, env, window=0x500 + pid)


class PureTests(unittest.TestCase):
    def test_x_key_codes_are_the_physical_keys_of_the_windows_map(self):
        for character, (code, shift) in win.KEY_CODES.items():
            self.assertEqual(lin.KEY_CODES[character], (code + 8, shift))
        self.assertEqual((lin.RETURN, lin.SPACE, lin.CONSOLE, lin.LEFT_SHIFT), (36, 65, 49, 50))
        self.assertEqual(lin.KEY_CODES["_"], (20, True))
        self.assertEqual(lin.KEY_CODES["q"], (24, False))
        self.assertEqual(lin.KEY_CODES["a"], (38, False))
        self.assertEqual(lin.KEY_CODES["1"], (10, False))
        self.assertEqual(lin.KEY_CODES["."], (60, False))
        self.assertEqual(len(lin.keystrokes("bat osp_0123456789abcdef_s12")), 28)
        with self.assertRaises(ValueError): lin.keystrokes("bat;")

    def test_shell_parser(self):
        self.assertEqual(lin.parse_shell("X=315\nY=423\nSCREEN=0\nWINDOW=4194311\n"),
                         dict(X="315", Y="423", SCREEN="0", WINDOW="4194311"))
        self.assertEqual(lin.parse_shell("junk\n"), {})
        self.assertEqual(lin.MENU_HOLD, 0.35)

    def test_proc_parsers(self):
        self.assertEqual(lin.parse_stat(stat_text(7, "Fallout4.exe", "S", 123456)), ("S", 123456))
        self.assertEqual(lin.parse_stat(stat_text(7, "a b) c", "Z", 9)), ("Z", 9))
        self.assertEqual(lin.parse_cmdline(b"C:\\a b\\Fallout4.exe\0-x\0"), "C:\\a b\\Fallout4.exe -x")
        self.assertIsNone(lin.parse_cmdline(b""))
        self.assertEqual(lin.parse_environ(b"A=1\0OSP_MEASURE_RUN=ab=c\0junk\0"), {"A": "1", "OSP_MEASURE_RUN": "ab=c"})
        self.assertEqual(lin.parse_boot_time("cpu 1 2\nbtime 1797027918\nprocesses 5\n"), 1797027918)
        with self.assertRaises(RuntimeError): lin.parse_boot_time("cpu 1\n")

    def test_input_device_parser_and_identity(self):
        devices = lin.parse_input_devices(DEVICES + KEYBOARD)
        self.assertEqual([d["name"] for d in devices], ["Power Button", "Video Bus", "Synthetic USB Keyboard"])
        self.assertEqual(devices[2], dict(name="Synthetic USB Keyboard", phys="usb-0000:00:14.0-1/input0",
                                          sysfs="/devices/synthetic/usb1/input/input30",
                                          handlers=["sysrq", "kbd", "leds", "event20"]))
        fake = mock.Mock(input_devices_text=mock.Mock(return_value=DEVICES + KEYBOARD))
        with mock.patch.object(lin, "api", return_value=fake):
            listed = lin.input_devices()
        self.assertEqual(sorted(listed), ["/devices/synthetic/input/input0", "/devices/synthetic/input/input3",
                                                       "/devices/synthetic/usb1/input/input30"])

    def test_tree_listing_is_metadata_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); (root/"Data/F4SE").mkdir(parents=True); (root/"Data/F4SE/x.dll").write_bytes(b"12345")
            listing = lin.tree_listing(root)
            self.assertIsNone(listing["Data"])
            self.assertEqual(listing["Data/F4SE/x.dll"][0], 5)
            self.assertEqual(listing, json.loads(json.dumps(listing)))


class DesktopTests(Fake):
    def test_wine_process_identity_and_game_detection(self):
        self.game()
        self.assertEqual(harness.process_list()[20], GAME_COMMAND)
        self.assertEqual(harness.process_identity(20), (GAME_COMMAND, "100200"))
        self.assertTrue(harness.is_game(20, GAME_COMMAND))
        self.assertFalse(harness.is_game(101, self.api.table[101][1]))
        self.assertEqual(harness.started_at(20), 1002)
        self.api.zombies.add(20)
        self.assertIsNone(harness.process_identity(20))
        self.api.end(20)
        self.assertIsNone(harness.process_identity(20))

    def test_discovery_needs_this_runs_token_when_the_environment_shows_one(self):
        log = lambda *a, **k: None
        for env, adopted in (({"OSP_MEASURE_RUN": "tok"}, True), (None, True), ({"OSP_MEASURE_RUN": "other"}, False)):
            with self.subTest(env=env):
                self.api.end(20); self.api.envs.clear(); self.game(env=env)
                game = harness.OwnedGame("tok", None, {1, 100, 101}, log); game.launched = 1001.5
                if adopted:
                    self.assertTrue(game.discover()); self.assertEqual(game.pid, 20)
                else:
                    with self.assertRaises(RuntimeError): game.discover()
        # Started before this run's launch: never adopted, whatever the token says.
        self.api.end(20); self.game(start=90000, env={"OSP_MEASURE_RUN": "tok"})
        game = harness.OwnedGame("tok", None, {1, 100, 101}, log); game.launched = 1001.5
        with self.assertRaises(RuntimeError): game.discover()

    def test_stop_signals_only_the_owned_pid_after_rechecking_it(self):
        self.game()
        game = harness.OwnedGame("tok", None, set(), lambda *a, **k: None)
        game.pid, game.identity, game.launched = 20, harness.process_identity(20), 1001.5
        with mock.patch.object(harness.os, "kill", side_effect=lambda pid, sig: self.api.end(pid)) as kill:
            game.stop()
        kill.assert_called_once_with(20, signal.SIGTERM)
        self.game(); game.identity = harness.process_identity(20); game.launched = 5000
        with mock.patch.object(harness.os, "kill") as kill:
            with self.assertRaises(RuntimeError): game.stop()
            kill.assert_not_called()

    def test_console_types_x_key_codes_only_while_the_game_is_in_front(self):
        self.game()
        game = harness.OwnedGame("tok", None, set(), lambda *a, **k: None)
        game.pid, game.identity = 20, harness.process_identity(20)
        console = harness.Console(game, lin.CONSOLE, lambda *a, **k: None)
        with mock.patch.object(harness.time, "sleep"):
            console.execute("bat osp_a1")
        self.assertEqual(self.api.events[0], ("activate", 0x514))
        downs = [e[1] for e in self.api.events if e[0] == "key" and e[2]]
        self.assertEqual(downs[0], lin.CONSOLE)
        self.assertEqual(downs[-1], lin.RETURN)
        self.assertIn(lin.LEFT_SHIFT, downs)
        ups = [e[1] for e in self.api.events if e[0] == "key" and not e[2]]
        self.assertEqual(sorted(downs), sorted(ups))
        self.assertTrue(console.opened)
        self.api.events, self.api.focus_ok, self.api.active = [], False, None
        with mock.patch.object(harness.time, "sleep"), self.assertRaises(RuntimeError): console.execute("qqq")
        self.assertFalse([e for e in self.api.events if e[0] == "key"])
        self.assertEqual(len(self.api.events), 10)  # ten activation attempts, then it gives up
        self.api.end(20); self.api.spawn(20, "Fallout4.exe", GAME_COMMAND, 100200)
        with self.assertRaisesRegex(RuntimeError, "no visible window"): lin.bring_to_front(20)

    def test_held_key_releases_key_and_shift_even_on_interruption(self):
        def poll(): raise RuntimeError("synthetic focus loss")
        with self.assertRaises(RuntimeError): lin.press_key(24, True, 0.1, poll)
        self.assertEqual(self.api.events, [("key", 50, True), ("key", 24, True), ("key", 24, False), ("key", 50, False)])

    def test_preflight_needs_steam_idle_no_game_no_crash_dialog_and_no_app_manifest(self):
        profile = harness.load_proton_profile(types.SimpleNamespace(steam_root=self.steam))
        self.assertEqual(harness.launch_preflight(profile)["steam"], [100])
        self.api.idle = 5000
        with self.assertRaisesRegex(RuntimeError, "120 seconds"): harness.launch_preflight(profile)
        self.api.idle = 200000; self.api.spawn(30, "winedbg", "winedbg --auto 20", 700)
        with self.assertRaisesRegex(RuntimeError, "crash dialog"): harness.launch_preflight(profile)
        self.api.end(30); self.api.end(100)
        with self.assertRaisesRegex(RuntimeError, "Steam"): harness.launch_preflight(profile)
        self.api.spawn(100, "steam", "/elsewhere/steam", 500)
        with self.assertRaisesRegex(RuntimeError, "Steam"): harness.launch_preflight(profile)
        self.api.spawn(100, "steam", str(self.steam/"steamrt64/steam"), 500); self.game()
        with self.assertRaisesRegex(RuntimeError, "already running"): harness.launch_preflight(profile)
        self.api.end(20); self.api.spawn(21, "f4se_loader.exe", "Z:\\synthetic\\Fallout 4\\f4se_loader.exe", 800)
        with self.assertRaisesRegex(RuntimeError, "already running"): harness.launch_preflight(profile)
        self.api.end(21); (self.steam/"steamapps").mkdir(parents=True)
        Path(profile["appmanifest"]).write_text("synthetic")
        with self.assertRaisesRegex(RuntimeError, "app manifest"): harness.launch_preflight(profile)

    def test_no_x_display_refuses_before_anything(self):
        self.api.status = dict(display=None, xtest=False, xdotool="/synthetic/xdotool")
        with self.assertRaisesRegex(RuntimeError, "X11"): harness.require_accessibility()
        self.api.status = dict(display=":1", xtest=True, xdotool=None)
        self.assertFalse(harness.accessibility_status()["trusted"])

    def test_pointer_over_the_game_window(self):
        self.game()
        self.assertIs(lin.pointer_over_game(20), False)
        for mouse, over in (((315, 423), True), ((66, 32), True), ((1026, 300), False), ((300, 572), False)):
            with self.subTest(mouse=mouse):
                self.api.mouse = mouse
                self.assertIs(lin.pointer_over_game(20), over)
        self.api.mouse = None
        self.assertIsNone(lin.pointer_over_game(20))
        self.api.mouse = (315, 423)
        state = lin.screen_state(20)
        self.assertEqual(state, dict(front_pid=None, idle_seconds=200.0, pointer=[315, 423], pointer_over_game=True, windows=1))

    def test_menu_key_is_sent_wherever_the_game_holds_the_pointer(self):
        self.game()
        self.assertEqual(lin.neutral_point(20), [66 + 720, 32 + 405])
        game = harness.OwnedGame("tok", None, set(), lambda *a, **k: None)
        game.pid, game.identity = 20, harness.process_identity(20)
        logged, after = [], []
        console = harness.Console(game, lin.CONSOLE, lambda event, **values: logged.append((event, values)))
        console.title_key, console.after_key = harness.return_key(), after.append
        # The live confinement: not right of screen x 785, not above y 167.
        self.api.confine, self.api.mouse = (66, 167, 785, 571), (785, 167)
        with mock.patch.object(harness.time, "sleep"), mock.patch.object(harness, "press_key") as press:
            self.assertTrue(console.nudge()); self.assertTrue(console.nudge())
            self.assertEqual(press.call_args_list, [mock.call(lin.SPACE, False, 0.35), mock.call(lin.RETURN, False, 0.35)])
            # A pointer that does not move at all, even over the menu list: the key still goes.
            self.api.move_ok, self.api.mouse = False, (315, 423)
            self.assertTrue(console.nudge())
            self.assertEqual(press.call_count, 3)
            # The game not in front: nothing is sent.
            self.api.focus_ok, self.api.active = False, None
            self.assertFalse(console.nudge())
            self.assertEqual(press.call_count, 3)
        self.assertEqual((console.nudges, after), (3, [1, 2, 3]))
        keys = [v for e, v in logged if e == "title_key"]
        self.assertEqual([(v["sent"], v.get("key")) for v in keys], [(True, "space"), (True, "return"), (True, "space"), (False, None)])
        self.assertEqual((keys[0]["target"], keys[0]["pointer_before"]), ([786, 437], [785, 437]))
        self.assertEqual(keys[2]["pointer_before"], [315, 423])
        self.assertEqual({k for k in keys[0]}, {"sent", "count", "key", "target", "pointer_before", "front_pid",
                                                 "idle_seconds", "pointer", "pointer_over_game", "windows"})
        self.assertIn("front", keys[3]["reason"])
        # The console key and its text keep their own holds.
        self.api.focus_ok = True
        with mock.patch.object(harness.time, "sleep"), mock.patch.object(harness, "press_key") as press:
            console.execute("qqq")
        self.assertEqual(press.call_args_list[0], mock.call(lin.CONSOLE, False, 0.15))
        self.assertEqual(press.call_args_list[1], mock.call(lin.KEY_CODES["q"][0], False, 0.1))

    def test_capture_writes_a_jpeg_of_the_game_window(self):
        self.game()
        harness.screen_capture(self.root/"shot.png", 20)
        self.assertTrue((self.root/"shot.jpg").read_bytes().startswith(b"\xff\xd8"))
        self.assertFalse((self.root/"shot.png").exists())
        self.assertEqual(self.api.events, [("capture", 0x514)])


def install(root, custom=b"[General]\r\nSLocalSavePath=SavesTesteOSP\\\r\n[SaveGame]\r\nbSaveOnTravel=0\r\n"):
    """A synthetic Steam folder, game folder, Proton prefix and prepared inputs."""
    steam = root/"Steam"
    game = steam/"steamapps/common/Fallout 4"; (game/"Data/F4SE/Plugins").mkdir(parents=True)
    for name in ("f4se_loader.exe", "Fallout4.exe"): (game/name).write_bytes(b"synthetic")
    (game/"Data/F4SE/Plugins/osp_measure.dll").write_bytes(b"synthetic dll")
    (game/"Data/F4SE/Plugins/osp_measure_settings.txt").write_bytes(b"fsynthetic\n")
    proton = steam/"steamapps/common/Proton 7.0/proton"; proton.parent.mkdir(parents=True); proton.write_bytes(b"synthetic")
    docs = steam/"steamapps/compatdata/377160/pfx/drive_c/users/steamuser/Documents/My Games/Fallout4"
    (docs/"Saves").mkdir(parents=True); (docs/"SavesTesteOSP").mkdir()
    (docs/"Saves/owner.fos").write_bytes(b"owner save"); (docs/"Saves/owner.f4se").write_bytes(b"owner cosave")
    (docs/"SavesTesteOSP/level1.fos").write_bytes(b"test save")
    (docs/"Fallout4Custom.ini").write_bytes(custom)
    (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
    (docs/"Fallout4.INI").write_bytes(b"[General]\r\n")
    prepared = root/"prepared"; prepared.mkdir()
    roles = ROLES + OUTCOMES
    (prepared/"provenance.json").write_text(json.dumps(dict(
        actor_values={r: dict(editor_id="synthetic_" + r, form_id="synthetic_" + r) for r in roles},
        base_health=80, health_sources=[])))
    args = types.SimpleNamespace(
        steam_root=steam, game_dir=None, proton=None, proton_logs=root/"proton-logs", documents=docs,
        prepared=prepared, output=root/"runs", experiment="E1", design="minimal", console_keycode=lin.CONSOLE,
        start_timeout=5, snapshot_timeout=5, run_timeout=120, saves_dir=None, input_source=None, difficulty=None,
        settings_list=None, load_by_startup_command=False, settle_seconds=0, console_keycode_scan=None)
    return steam, game, docs, prepared, args


class PlanTests(Fake):
    def test_proton_profile_command_environment_and_test_save_folder(self):
        steam, game, docs, prepared, args = install(self.root)
        plan = harness.prepare_plan(args, validation=True)
        self.assertEqual(plan["command"], [str(steam/"steamapps/common/Proton 7.0/proton"), "run", "f4se_loader.exe"])
        self.assertEqual(Path(plan["game_directory"]), game)
        profile = plan["profile"]
        self.assertEqual(profile["platform"], "linux-proton")
        self.assertEqual(profile["environment"]["STEAM_COMPAT_DATA_PATH"], str(steam/"steamapps/compatdata/377160"))
        self.assertEqual(profile["environment"]["SteamAppId"], "377160")
        self.assertEqual(profile["environment"]["DXVK_STATE_CACHE_PATH"], str(self.root/"proton-logs"))
        self.assertEqual(profile["environment_unset"], ["PROTON_USE_WINED3D"])
        self.assertEqual(Path(plan["saves_directory"]), docs/"SavesTesteOSP")
        self.assertEqual(Path(plan["save"]).name, "level1.fos")

    def test_the_cloud_save_folder_is_refused(self):
        for custom in (b"[General]\r\n", b"[General]\r\nSLocalSavePath=Saves\\\r\n", b"[General]\r\nSLocalSavePath=saves\\sub\\\r\n"):
            with self.subTest(custom=custom), tempfile.TemporaryDirectory() as directory:
                *_, args = install(Path(directory), custom)
                with self.assertRaisesRegex(ValueError, "Steam Cloud"): harness.prepare_plan(args, validation=True)
        *_, args = install(self.root)
        args.saves_dir = "Saves"
        with self.assertRaisesRegex(ValueError, "Steam Cloud"): harness.prepare_plan(args, validation=True)

    def test_documents_outside_the_prefix_are_refused(self):
        steam, game, docs, prepared, args = install(self.root)
        other = self.root/"elsewhere"; (other/"SavesTesteOSP").mkdir(parents=True)
        (other/"SavesTesteOSP/x.fos").write_bytes(b"x"); (other/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=SavesTesteOSP\\\r\n")
        args.documents = other
        with self.assertRaisesRegex(ValueError, "prefix"): harness.prepare_plan(args, validation=True)

    def test_dry_run_on_linux_reads_only_and_prints_the_proton_command(self):
        steam, game, docs, prepared, args = install(self.root)
        before = {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        with contextlib.redirect_stdout(io.StringIO()) as stdout, \
             mock.patch.object(harness.subprocess, "Popen", side_effect=AssertionError("launch in dry-run")):
            self.assertEqual(harness.main(["E1", "--dry-run", "--steam-root", str(steam), "--documents", str(docs),
                                           "--prepared", str(prepared)]), 0)
        display = json.loads(stdout.getvalue())
        self.assertEqual(display["command"][1:], ["run", "f4se_loader.exe"])
        self.assertEqual(display["snapshot_count"], 45)
        self.assertEqual(before, {str(p): p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_linux_options_are_refused_elsewhere(self):
        with mock.patch.object(harness, "LINUX", False), contextlib.redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit):
                harness.main(["SMOKE", "--dry-run", "--steam-root", str(self.root)])


class SimulatedGame:
    """Plays the game behind the fake X11 layer: health, action points and
    carry weight follow the formulas published from the Windows bench."""
    def __init__(self, test, game_dir, docs):
        self.test, self.game_dir, self.out = test, game_dir, docs/"F4SE/osp-measure"
        self.inverse = {value: key for key, value in lin.KEY_CODES.items()}
        self.sessions, self.launches, self.exit_reads, self.title_keys = 0, [], 0, ()

    def start(self, pid):
        self.pid, self.session, self.sequence = pid, "session%d" % self.sessions, 0
        self.sessions += 1
        self.loaded = self.console = self.shift = False; self.hovered = 0
        self.title, self.title_presses = (set(self.title_keys) if self.title_keys else None), []
        self.buffer, self.level, self.attributes = "", 1, dict.fromkeys(ROLES, 1)

    def key(self, code, down):
        if code == lin.LEFT_SHIFT:
            self.shift = down; return
        if not down: return
        if code == lin.CONSOLE:
            self.console = not self.console; self.buffer = ""; return
        if code == lin.RETURN:
            if self.console:
                self.run(self.buffer); self.buffer = ""
            elif self.title is not None:
                self.press_title(code)
            elif not self.loaded:
                (x, y), (left, top, width, height) = self.api.mouse, self.api.box
                if left <= x < left + width * 0.4 and top <= y < top + height:
                    self.hovered += 1  # the menu item under the pointer, never CONTINUE
                else:
                    self.loaded = True; self.snapshot("", "full", "post_load_game")
            return
        if code == lin.SPACE and not self.console:
            if self.title is not None: self.press_title(code)
            return  # Space does nothing on the menu, a loading card or in the world
        self.test.assertTrue(self.console, "text typed while the console is closed")
        self.buffer += self.inverse[(code, self.shift)]

    def press_title(self, code):
        # The title prompt, when modelled, passes on the keys it accepts.
        self.title_presses.append(code)
        if code in self.title: self.title = None

    def run(self, text):
        if text == "qqq":
            if not self.exit_reads:
                self.api.end(self.pid); return
            def exiting(pid, left=[self.exit_reads]):
                # Wine takes a while to take the process down after the window closes.
                left[0] -= 1
                if left[0] <= 0: self.api.on_stat = None; self.api.end(self.pid)
            self.api.on_stat = exiting; return
        verb, name = text.split()
        self.test.assertEqual(verb, "bat")
        for line in (self.game_dir/(name + ".txt")).read_bytes().decode("ascii").split("\r\n"):
            words = line.split()
            if words[:1] == ["player.setlevel"]: self.level = int(words[1])
            elif words[:1] == ["player.setav"]: self.attributes[words[1][len("synthetic_"):]] = int(words[2])
            elif words == ["ospsnap"]:
                control = (self.out/"control.tag").read_text().splitlines()
                self.snapshot(control[0], control[1].split("=")[1])
            elif words: raise AssertionError(line)

    def snapshot(self, tag, mode, event="console_snapshot"):
        self.sequence += 1
        a, l = self.attributes, self.level
        values = dict(health=80 + 5*a["endurance"] + (l-1)*(2.5 + .5*a["endurance"]),
                      action_points=60 + 10*a["agility"], carry_weight=200 + 10*a["strength"])
        rows = [dict(form_id="synthetic_" + r, base=v, current=v, maximum=v) for r, v in {**a, **values}.items()]
        settings = (dict(complete=True, values_complete=True, items=[dict(name="fsynthetic", lookup_completed=True, found=True,
                                                                         type="float", value=1.0)])
                    if mode == "full" else dict(status="omitted_by_request"))
        value = dict(session_id=self.session, sequence=self.sequence, tag=tag, event=event, schema_version=4,
                     capture_mode=mode, capabilities=dict(light_capture=True), game_settings=settings,
                     game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"),
                     player=dict(level=l, actor_values=rows), console_commands=["setlevel", "setav", "ospsnap", "qqq"])
        (self.out/(self.session + "-%d.json" % self.sequence)).write_text(json.dumps(value))


class SimulatedSessionTests(Fake):
    def test_burst_validation_then_e1_on_linux_and_its_summary(self):
        for name in ("LINUX_FIRST_KEY_SECONDS", "LINUX_KEY_SPACING_SECONDS"):
            patch = mock.patch.object(harness, name, 0); patch.start(); self.addCleanup(patch.stop)
        steam, game_dir, docs, prepared, args = install(self.root)
        model = SimulatedGame(self, game_dir, docs); model.api = self.api; self.api.on_key = model.key
        owner = {p.name: p.read_bytes() for p in (docs/"Saves").iterdir()}
        inis = {name: (docs/name).read_bytes() for name in ("Fallout4Custom.ini", "Fallout4Prefs.ini", "Fallout4.INI")}
        listing = lin.tree_listing(game_dir)
        read = []
        original_inventory = core.save_inventory
        def inventory(path):
            read.append(Path(path)); return original_inventory(path)
        def launch(command, cwd, env, stdout, stderr, **kw):
            self.assertEqual(kw, dict(start_new_session=True))
            self.assertEqual(Path(cwd), game_dir)
            self.assertNotIn("PROTON_USE_WINED3D", env)
            self.assertEqual(env["STEAM_COMPAT_DATA_PATH"], str(steam/"steamapps/compatdata/377160"))
            custom = (docs/"Fallout4Custom.ini").read_text()
            for line in ("SLocalSavePath=SavesTesteOSP", "bAlwaysActive=1", "bDisableAutoSave=1"): self.assertIn(line, custom)
            pid = 20 + len(model.launches); model.launches.append(env["OSP_MEASURE_RUN"])
            self.api.spawn(pid, "Fallout4.exe", GAME_COMMAND, int((harness.time.time() + 1) * 100),
                           {"OSP_MEASURE_RUN": env["OSP_MEASURE_RUN"]}, window=0x500 + pid)
            model.start(pid)
            return mock.Mock(pid=pid + 100, poll=mock.Mock(return_value=0))
        runs = []
        with mock.patch.dict(os.environ, {"PROTON_USE_WINED3D": "1"}), \
             mock.patch.object(harness, "save_inventory", side_effect=inventory), \
             mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"), mock.patch.object(harness.time, "sleep"), \
             mock.patch.object(harness.os, "kill", side_effect=AssertionError("signal to a game that quit")):
            step = harness.prepare_plan(args, validation=True, mode="step"); step["plugin_matches"] = True
            inputs = validation_context(step, harness.ROOT)
            runs.append(harness.execute(step, args))
            burst = harness.prepare_plan(args, validation=True, mode="burst", save=step["save"]); burst["plugin_matches"] = True
            self.assertEqual(validation_context(burst, harness.ROOT), inputs)
            runs.append(harness.execute(burst, args))
            core.write_json(prepared/"burst-validation.json", make_proof(runs[0], runs[1], inputs))
            e1 = harness.prepare_plan(args); e1["plugin_matches"] = True
            self.assertEqual(e1["execution_mode"], "burst")
            runs.append(harness.execute(e1, args))
        self.assertEqual(model.launches, [step["token"], burst["token"], e1["token"]])
        for run in runs:
            result = json.loads((run/"result.json").read_text())
            self.assertTrue(result["success"], result)
            events = [json.loads(line) for line in (run/"harness.jsonl").read_text().splitlines()]
            self.assertTrue(next(e for e in events if e["event"] == "owned_game")["launch_token"])
            self.assertEqual(next(e for e in events if e["event"] == "launcher_exit")["returncode"], 0)
            self.assertEqual(json.loads((run/"game-folder-after.json").read_text()), listing)
        self.assertTrue(json.loads((runs[2]/"result.json").read_text())["burst_validated"])
        # Nothing of the runs stays: INIs, game folder, owner saves; only the test save folder was read.
        self.assertEqual({name: (docs/name).read_bytes() for name in inis}, inis)
        self.assertEqual(lin.tree_listing(game_dir), listing)
        self.assertEqual({p.name: p.read_bytes() for p in (docs/"Saves").iterdir()}, owner)
        self.assertEqual(set(read), {docs/"SavesTesteOSP"})
        self.assertTrue((self.root/"proton-logs").is_dir())
        # The analysis and the public summary, which must say Linux and Proton.
        with mock.patch.object(sys, "argv", ["analyze_e1", str(runs[2])]), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(analyze_e1.main(), 0)
        summary = harness_result.build(runs[2], "Ubuntu 24.04 (Linux), Proton 7.0", "abc1234", "2026-12-12")
        self.assertEqual(harness_result.check(summary), [])
        self.assertTrue(summary["accepted_measurement"])
        self.assertEqual({r: m["formula"] for r, m in summary["models"].items()},
                         dict(health="80 + 5E + (L-1)(2.5 + 0.5E)", action_points="60 + 10A", carry_weight="200 + 10S"))
        with self.assertRaisesRegex(ValueError, "Proton"):
            harness_result.build(runs[2], "Windows 10 (native)", "abc1234", "2026-12-12")
        with self.assertRaisesRegex(SystemExit, "linux-proton"):
            harness_result.main(["build", str(runs[2]), "--platform", "Ubuntu 24.04 (Linux), Proton 7.0",
                                 "--harness-commit", "abc1234", "--date", "2026-12-12",
                                 "--out", str(self.root/"e1-windows-2026-12-12.json")])



class LoadWaitTests(Fake):
    """The wait for the save's load under Proton: timed title and menu keys
    sent wherever the game holds the pointer, pictures after each key, at
    fixed times and at a failure."""
    def run_step(self, mouse, exit_reads=0, title_keys=(), on_key=None):
        steam, game_dir, docs, prepared, args = install(self.root)
        args.start_timeout = 70
        model = SimulatedGame(self, game_dir, docs); model.api = self.api; self.api.on_key = model.key
        if on_key:
            def key(code, down):
                on_key(code, down); model.key(code, down)
            self.api.on_key = key
        self.api.mouse, model.exit_reads, model.title_keys = mouse, exit_reads, title_keys
        def launch(command, cwd, env, stdout, stderr, **kw):
            self.api.spawn(20, "Fallout4.exe", GAME_COMMAND, int((harness.time.time() + 1) * 100),
                           {"OSP_MEASURE_RUN": env["OSP_MEASURE_RUN"]}, window=0x514)
            self.api.mouse = self.api.clamp(self.api.mouse)  # the game takes the pointer into its region
            model.start(20)
            return mock.Mock(pid=120, poll=mock.Mock(return_value=0))
        clock = [1000.0]
        def monotonic():
            clock[0] += 0.25; return clock[0]
        signals = []
        def kill(pid, sig):
            signals.append(sig); self.api.end(pid)
        run = None
        with mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"), mock.patch.object(harness.time, "sleep"), \
             mock.patch.object(harness.time, "monotonic", side_effect=monotonic), \
             mock.patch.object(harness.os, "kill", side_effect=kill):
            plan = harness.prepare_plan(args, validation=True, mode="step"); plan["plugin_matches"] = True
            try:
                run = harness.execute(plan, args)
            except harness.ExperimentFailed as failed:
                run = failed.run
        events = [json.loads(line) for line in (run/"harness.jsonl").read_text().splitlines()]
        return run, events, signals, model

    def key_times(self, events):
        return [next(e["after_owned_s"] for e in events if e["event"] == "screen_capture"
                     and Path(e["path"]).name == "key-%02d.jpg" % n)
                for n in range(1, 1 + sum(1 for e in events if e["event"] == "title_key" and e["sent"]))]

    def test_confined_pointer_over_scenery_title_takes_return(self):
        # The live confinement; the pointer ends over scenery right of the menu list.
        self.api.confine = (66, 167, 785, 571)
        run, events, signals, model = self.run_step((2500, 1400), title_keys=(lin.RETURN,))
        self.assertTrue(json.loads((run/"result.json").read_text())["success"])
        self.assertEqual((signals, model.hovered), ([], 0))
        self.assertEqual(model.title_presses, [lin.SPACE, lin.RETURN])
        keys = [e for e in events if e["event"] == "title_key"]
        self.assertEqual([(e["sent"], e["key"]) for e in keys], [(True, "space"), (True, "return"), (True, "space"), (True, "return")])
        self.assertTrue(all(e["pointer"] == [785, 437] for e in keys))
        times = self.key_times(events)
        # Nothing before the prompt can be there (15 s), then one key every 5 s at most.
        self.assertTrue(all(t >= 15 + 5 * i for i, t in enumerate(times)), times)

    def test_title_that_takes_only_space_then_return_loads(self):
        self.api.confine = (66, 167, 785, 571)
        run, events, signals, model = self.run_step((785, 436), title_keys=(lin.SPACE,))
        self.assertTrue(json.loads((run/"result.json").read_text())["success"])
        self.assertEqual([e["key"] for e in events if e["event"] == "title_key"], ["space", "return"])

    def test_a_pointer_that_cannot_move_is_no_reason_to_hold_keys_back(self):
        # The bug of the second and third diagnostics: keys withheld over the pointer.
        self.api.move_ok = False
        run, events, signals, model = self.run_step((785, 436), title_keys=(lin.RETURN, lin.SPACE))
        self.assertTrue(json.loads((run/"result.json").read_text())["success"])
        self.assertFalse([e for e in events if e["event"] == "title_key" and not e["sent"]])

    def test_pointer_held_over_the_menu_list_stops_after_eight_keys_and_is_pictured(self):
        # Confined over the list: Return opens the hovered entry, never CONTINUE.
        self.api.confine = (66, 167, 366, 571)
        run, events, signals, model = self.run_step((2500, 1400), title_keys=(lin.RETURN, lin.SPACE))
        result = json.loads((run/"result.json").read_text())
        self.assertEqual(result["failure"], "TimeoutError('no successful autoload snapshot')")
        self.assertEqual(signals, [signal.SIGTERM])
        self.assertGreater(model.hovered, 0)
        sent = [e for e in events if e["event"] == "title_key" and e["sent"]]
        self.assertEqual(len(sent), 8)
        self.assertEqual(sum(1 for e in events if e["event"] == "menu_keys_done"), 1)
        self.assertEqual(len([e for e in self.api.events if e[0] == "key" and e[2]]), 8)
        names = [Path(e["path"]).name for e in events if e["event"] == "screen_capture"]
        self.assertTrue({"key-%02d.jpg" % n for n in range(1, 9)} <= set(names))
        self.assertIn("load-060s.jpg", names)
        self.assertEqual(names[-1], "failure.jpg")
        self.assertEqual(sorted(p.name for p in (run/"captures").iterdir()), sorted(names))
        self.assertTrue(all((run/"captures"/n).read_bytes().startswith(b"\xff\xd8") for n in names))
        self.assertLess(next(i for i, e in enumerate(events) if e["event"] == "screen_capture" and e["path"].endswith("failure.jpg")),
                        next(i for i, e in enumerate(events) if e["event"] == "signal"))
        self.assertEqual(next(e for e in events if e["event"] == "preflight")["pointer"], [2500, 1400])

    def test_a_slow_exit_after_qqq_is_awaited_30_seconds(self):
        # About 15 s of the fake clock between qqq and the process's end.
        run, events, signals, model = self.run_step((2550, 1430), exit_reads=60)
        self.assertTrue(json.loads((run/"result.json").read_text())["success"])
        self.assertEqual(signals, [])

    def test_no_input_device_change_leaves_the_run_unflagged(self):
        run, events, signals, model = self.run_step((2550, 1430))
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"])
        self.assertEqual((result["input_devices_watched"], result["human_input_suspected"], result["input_device_changes"]),
                         (True, False, []))
        self.assertEqual([d["name"] for d in next(e for e in events if e["event"] == "input_devices")["devices"]],
                         ["Power Button", "Video Bus"])

    def test_a_keyboard_plugged_in_and_out_mid_run_flags_it_and_never_stops_the_game(self):
        # The keyboard comes with the first title key and goes with the console's
        # first key, as on 2026-12-12 (a person at the machine during AV1 part A).
        plugged = []
        def plug(code, down):
            if not down: return
            if code == lin.SPACE and not plugged: self.api.input_text = DEVICES + KEYBOARD; plugged.append(1)
            elif code == lin.CONSOLE: self.api.input_text = DEVICES
        with mock.patch.object(harness.InputDeviceWatch, "INTERVAL_NS", 0):
            run, events, signals, model = self.run_step((2550, 1430), title_keys=(lin.SPACE,), on_key=plug)
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"], result)
        self.assertEqual(signals, [])  # left to quit on qqq; nothing signalled
        self.assertTrue(result["human_input_suspected"])
        self.assertEqual([(c["change"], c["name"]) for c in result["input_device_changes"]],
                         [("added", "Synthetic USB Keyboard"), ("removed", "Synthetic USB Keyboard")])
        self.assertTrue(all(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", c["utc"]) for c in result["input_device_changes"]))
        changes = [e for e in events if e["event"] in ("input_device_added", "input_device_removed")]
        self.assertEqual([(e["event"], e["name"], e["sysfs"]) for e in changes],
                         [("input_device_added", "Synthetic USB Keyboard", "/devices/synthetic/usb1/input/input30"),
                          ("input_device_removed", "Synthetic USB Keyboard", "/devices/synthetic/usb1/input/input30")])
        self.assertTrue(all(e["time_ns"] and e["utc"] for e in changes))
        # The change is logged while the game runs, before the console's batches end.
        index = {e["event"]: i for i, e in reversed(list(enumerate(events)))}
        self.assertLess(index["input_device_added"], index["loaded"])

    def test_a_device_change_seen_only_at_the_end_still_flags_the_run(self):
        def plug(code, down):
            if down and code == lin.CONSOLE: self.api.input_text = DEVICES + KEYBOARD
        run, events, signals, model = self.run_step((2550, 1430), on_key=plug)
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"] and result["human_input_suspected"])
        self.assertEqual(signals, [])

    def test_an_unreadable_device_list_is_logged_and_not_flagged(self):
        self.api.input_devices_text = mock.Mock(side_effect=OSError("synthetic"))
        run, events, signals, model = self.run_step((2550, 1430))
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"])
        self.assertEqual((result["input_devices_watched"], result["human_input_suspected"]), (False, False))
        self.assertEqual(sum(1 for e in events if e["event"] == "input_device_watch_unavailable"), 1)


class HumanInputSummaryTests(unittest.TestCase):
    """harness_result refuses a run flagged for possible human input unless an
    override names the reason, which the summary then carries."""
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        self.root = Path(self.directory.name)

    def run_dir(self, name, flagged):
        run = self.root/name; run.mkdir()
        result = dict(success=True, failure=None)
        if flagged is not None:
            result.update(human_input_suspected=flagged, input_devices_watched=True)
        (run/"result.json").write_text(json.dumps(result))
        (run/"plan.json").write_text(json.dumps(dict(name="c1", profile=dict(platform="linux-proton"))))
        return run

    def test_flagged_runs_are_refused_without_a_reason(self):
        clean, flagged, old = self.run_dir("a", False), self.run_dir("b", True), self.run_dir("c", None)
        made = dict(result_format=1, kind="synthetic")
        with mock.patch.object(harness_result, "_build", return_value=made) as inner:
            for run, also in ((flagged, None), (clean, [flagged]), (clean, flagged)):
                for reason in (None, "", "   "):
                    with self.assertRaisesRegex(ValueError, "human_input_suspected"):
                        harness_result.build(run, "Linux, Proton", "abc1234", "2026-12-12", also, reason)
            inner.assert_not_called()
            # Runs without the field (made before the watch existed) and clean runs pass unchanged.
            self.assertNotIn("human_input_override", harness_result.build(clean, "Linux, Proton", "abc1234", "2026-12-12", [old]))
            data = harness_result.build(clean, "Linux, Proton", "abc1234", "2026-12-12", [flagged, old],
                                        "keyboard plugged in after the last read")
        self.assertEqual(data["human_input_override"],
                         dict(reason="keyboard plugged in after the last read", flagged_runs=1, runs=3))

    def test_command_line_refuses_then_accepts_with_the_reason(self):
        flagged = self.run_dir("b", True)
        out = self.root/"c1-linux-proton-2026-12-12.json"
        argv = ["build", str(flagged), "--platform", "Ubuntu (Linux), Proton 7.0", "--harness-commit", "abc1234",
                "--date", "2026-12-12", "--out", str(out)]
        made = dict(result_format=1, kind="synthetic", experiment="c1", game={}, platform="Linux, Proton",
                    harness={}, models={}, accepted_measurement=True, evidence_sha256={})
        with mock.patch.object(harness_result, "_build", side_effect=lambda *a: dict(made)):
            with self.assertRaisesRegex(SystemExit, "override"):
                harness_result.main(argv)
            self.assertFalse(out.exists())
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(harness_result.main(argv + ["--accept-human-input", "the owner confirmed nobody typed"]), 0)
        self.assertEqual(json.loads(out.read_text())["human_input_override"]["reason"], "the owner confirmed nobody typed")


if __name__ == "__main__":
    unittest.main()
