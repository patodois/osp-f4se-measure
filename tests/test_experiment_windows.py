# SPDX-License-Identifier: MIT OR Apache-2.0
"""Native Windows boundary of the harness, against a fake Win32 layer.

Runs on any host: windows_desktop.api() is replaced by FakeWin32, and the
harness's WINDOWS switch is patched on, so no native call is made.
"""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import run_experiment as harness
import windows_desktop as win
from e1_design import ROLES

GAME = "C:\\Steam\\steamapps\\common\\Fallout 4\\Fallout4.exe"


class FakeWin32:
    def __init__(self):
        self.events = []
        self.table = {4: "System", 10: "steam.exe", 20: "Fallout4.exe"}
        self.paths = {10: "C:\\Steam\\steam.exe", 20: GAME}
        self.created = {10: 100, 20: win.EPOCH_AS_FILETIME + 1002 * 10**7}
        self.live = {10, 20}
        self.foreground = 10
        self.focus_after = 0
        self.window_table = {20: [0x2000], 10: [0x1000]}
        self.layouts = {0x2000: "04160409"}
        self.closes_exit = True
        self.idle = 200000
        self.tick = 10_000_000  # GetTickCount; the last input is idle milliseconds before it
        self.cursor_at = (5, 5)
        self.confine = None  # (x0, y0, x1, y1): the game holding the pointer within a box

    def processes(self): return dict(self.table)
    def image_path(self, pid): return self.paths.get(pid) if pid in self.live else None
    def creation_time(self, pid): return self.created.get(pid) if pid in self.live else None
    def alive(self, pid): return pid in self.live
    def windows(self, pid): return list(self.window_table.get(pid, [])) if pid in self.live else []
    def foreground_pid(self): return self.foreground

    def activate(self, window, alt_tap=False):
        self.events.append(("activate", window, alt_tap))
        if self.focus_after <= 0:
            self.foreground = next(pid for pid, windows in self.window_table.items() if window in windows)
        self.focus_after -= 1

    def scancode(self, code, down): self.events.append(("key", code, down))
    def close_window(self, window):
        self.events.append(("close", window))
        if self.closes_exit: self.live.discard(20)
    def terminate(self, pid):
        self.events.append(("terminate", pid)); self.live.discard(pid)
    def layout(self, window): return self.layouts.get(window)
    def idle_milliseconds(self): return self.idle
    def input_ticks(self): return (self.tick - self.idle) & 0xffffffff, self.tick & 0xffffffff
    def session_id(self): return 1
    def input_desktop(self): return True
    def client_rect(self, window): return (0, 0, 2, 1) if window != 0x2000 else (100, 50, 1600, 900)
    def cursor(self): return self.cursor_at

    def set_cursor(self, x, y):
        self.events.append(("cursor", x, y))
        if self.confine:
            x0, y0, x1, y1 = self.confine
            x, y = min(max(x, x0), x1), min(max(y, y0), y1)
        self.cursor_at = (x, y)
    def capture(self, rect): return 2, 1, bytes([1, 2, 3, 255, 4, 5, 6, 255])


class Fake(unittest.TestCase):
    def setUp(self):
        self.api = FakeWin32()
        patches = [mock.patch.object(win, "api", return_value=self.api), mock.patch.object(win.time, "sleep"),
                   mock.patch.object(harness, "WINDOWS", True)]
        for patch in patches:
            patch.start(); self.addCleanup(patch.stop)


class PureTests(unittest.TestCase):
    def test_every_typed_character_has_a_physical_scancode(self):
        text = "bat osp_" + "0123456789abcdef" + "_s12 qqq"
        strokes = win.keystrokes(text)
        self.assertEqual(len(strokes), len(text))
        self.assertEqual(win.KEY_CODES["_"], (0x0C, True))
        self.assertEqual(win.KEY_CODES["q"], (0x10, False))
        self.assertEqual(win.KEY_CODES["a"], (0x1E, False))
        self.assertEqual(win.KEY_CODES["1"], (0x02, False))
        self.assertEqual(win.KEY_CODES["0"], (0x0B, False))
        self.assertEqual(win.KEY_CODES[" "], (0x39, False))
        self.assertEqual(len({code for code, _ in win.KEY_CODES.values()}), len(win.SCANCODES))
        with self.assertRaises(ValueError): win.keystrokes("bat;")

    def test_png_is_rgb_from_bgra_rows(self):
        data = win.png_bytes(2, 1, bytes([1, 2, 3, 255, 4, 5, 6, 255]))
        self.assertTrue(data.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(data[16:24], (2).to_bytes(4, "big") + (1).to_bytes(4, "big"))
        start = data.index(b"IDAT") + 4
        length = int.from_bytes(data[start-8:start-4], "big")
        self.assertEqual(zlib.decompress(data[start:start+length]), bytes([0, 3, 2, 1, 6, 5, 4]))
        with self.assertRaises(ValueError): win.png_bytes(2, 2, b"\x00" * 8)

    def test_filetime_and_basename(self):
        self.assertEqual(win.filetime_to_epoch(win.EPOCH_AS_FILETIME + 25 * 10**7), 25)
        self.assertEqual(win.basename("C:\\a b\\Fallout4.exe"), "Fallout4.exe")


class DesktopTests(Fake):
    def test_process_identity_and_game_detection(self):
        self.assertEqual(harness.process_list()[20], GAME)
        self.assertEqual(harness.process_identity(20), (GAME, str(self.api.created[20])))
        self.assertTrue(harness.is_game(20, GAME))
        self.assertFalse(harness.is_game(10, "C:\\Steam\\steam.exe"))
        self.assertEqual(harness.started_at(20), 1002)
        self.api.live.discard(20)
        self.assertIsNone(harness.process_identity(20))

    def test_bring_to_front_retries_with_alt_and_gives_up(self):
        self.api.focus_after = 1
        self.assertEqual(win.bring_to_front(20), 1)
        self.assertEqual(self.api.events, [("activate", 0x2000, False), ("activate", 0x2000, True)])
        self.assertEqual(win.bring_to_front(20), 0)
        self.api.foreground, self.api.focus_after, self.api.events = 10, 0, []
        self.assertEqual(win.bring_to_front(20), 0)
        self.assertEqual(self.api.events, [("activate", 0x2000, False)])
        self.api.foreground, self.api.focus_after, self.api.events = 10, 100, []
        with self.assertRaises(RuntimeError): win.bring_to_front(20, attempts=3)
        self.assertEqual(len(self.api.events), 3)
        self.api.window_table[20] = []
        with self.assertRaises(RuntimeError): win.bring_to_front(20)

    def test_held_key_releases_key_and_shift_even_on_interruption(self):
        win.press_key(0x0C, True, 0.1)
        self.assertEqual(self.api.events, [("key", 0x2A, True), ("key", 0x0C, True), ("key", 0x0C, False), ("key", 0x2A, False)])
        self.api.events = []
        def poll(): raise RuntimeError("synthetic focus loss")
        with self.assertRaises(RuntimeError): win.press_key(0x10, True, 0.1, poll)
        self.assertEqual(self.api.events[-2:], [("key", 0x10, False), ("key", 0x2A, False)])

    def test_console_types_scancodes_only_while_the_game_is_in_front(self):
        game = harness.OwnedGame("synthetic", None, set(), lambda *a, **k: None)
        game.pid, game.identity = 20, harness.process_identity(20)
        console = harness.Console(game, win.CONSOLE, lambda *a, **k: None)
        console.execute("bat osp_a1")
        keys = [code for kind, code, down in (e for e in self.api.events if e[0] == "key") if down]
        self.assertEqual(keys[0], win.CONSOLE)
        self.assertEqual(keys[-1], win.RETURN)
        self.assertIn(win.LEFT_SHIFT, keys)
        self.assertTrue(console.opened)
        self.api.events, self.api.focus_after = [], 100
        self.api.foreground = 10
        with mock.patch.object(win, "bring_to_front"):
            with self.assertRaises(RuntimeError): console.execute("qqq")
        self.assertFalse([e for e in self.api.events if e[0] == "key"])

    def test_menu_keys_park_the_pointer_and_alternate_space_and_return(self):
        """CF1 part B (2026-12-12): Return opened the main menu item under the pointer. Each title or menu key now
        goes with the pointer put on scenery first, Space first, then Return and Space alternating."""
        game = harness.OwnedGame("synthetic", None, set(), lambda *a, **k: None)
        game.pid, game.identity = 20, harness.process_identity(20)
        logged = []
        console = harness.Console(game, win.CONSOLE, lambda event, **k: logged.append((event, k)))
        self.api.foreground = 20
        for _ in range(4):
            self.assertTrue(console.windows_menu_nudge())
        keys = [code for kind, code, down in (e for e in self.api.events if e[0] == "key") if down]
        self.assertEqual(keys, [win.SPACE, win.RETURN, win.SPACE, win.RETURN])
        # The pointer goes to three quarters across and down the client area before every key.
        target = (100 + 1200, 50 + 675)
        cursors = [e for e in self.api.events if e[0] == "cursor"]
        self.assertEqual(cursors, [("cursor",) + target] * 4)
        order = [e[0] for e in self.api.events if e[0] in ("cursor", "key")]
        self.assertEqual(order[:3], ["cursor", "key", "key"])
        first = logged[0][1]
        self.assertEqual((first["key"], first["count"], first["target"], first["pointer_before"], first["pointer_after"]),
                         ("space", 1, target, (5, 5), target))
        self.assertEqual(console.nudges, 4)
        # A game that holds the pointer elsewhere does not stop the key; where it is goes to the log.
        self.api.confine, self.api.events = (0, 0, 800, 400), []
        self.assertTrue(console.windows_menu_nudge())
        self.assertEqual(logged[-1][1]["pointer_after"], (800, 400))
        self.assertEqual([e[1] for e in self.api.events if e[0] == "key" and e[2]], [win.SPACE])
        # Not in front: no key, and the attempt is logged.
        self.api.foreground, self.api.focus_after, self.api.events = 10, 100, []
        self.assertFalse(console.windows_menu_nudge())
        self.assertFalse([e for e in self.api.events if e[0] == "key"])
        self.assertEqual(logged[-1][1]["sent"], False)

    def test_menu_keys_start_at_15_s_every_5_s_and_stop_after_eight(self):
        sent, times = 0, []
        for t in range(0, 120):
            if harness.menu_key_due(t, sent):
                sent += 1; times.append(t)
        self.assertEqual(times, [15, 20, 25, 30, 35, 40, 45, 50])
        self.assertFalse(harness.menu_key_due(1000, 8))
        self.assertFalse(harness.menu_key_due(14.9, 0))

    def test_owned_game_close_then_terminate_with_identity_checks(self):
        game = harness.OwnedGame("synthetic", None, set(), lambda *a, **k: None)
        game.pid, game.identity, game.launched = 20, harness.process_identity(20), 1001.5
        game.stop()
        self.assertEqual(self.api.events, [("close", 0x2000)])
        self.api.live.add(20); self.api.closes_exit = False; self.api.events = []
        clock = iter(range(0, 1000, 5))
        with mock.patch.object(win.time, "monotonic", side_effect=lambda: next(clock)):
            game.stop()
        self.assertEqual(self.api.events, [("close", 0x2000), ("terminate", 20)])
        # Started before this run's launch: never closed or terminated.
        self.api.live.add(20); self.api.events = []; game.launched = 5000
        with self.assertRaises(RuntimeError): game.stop()
        self.assertEqual(self.api.events, [])

    def test_capture_writes_png_of_the_client_area(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"shot.png"
            harness.screen_capture(path, 20)
            self.assertTrue(path.read_bytes().startswith(b"\x89PNG"))

    def test_preflight_requires_steam_idle_no_game_and_no_error_report(self):
        self.api.live.discard(20); self.api.table.pop(20)
        self.assertEqual(harness.launch_preflight({})["steam"], [10])
        self.api.idle = 5000
        with self.assertRaisesRegex(RuntimeError, "120 seconds"): harness.launch_preflight({})
        self.api.idle = 200000; self.api.table[30] = "WerFault.exe"; self.api.window_table[30] = [0x3000]; self.api.live.add(30)
        with self.assertRaisesRegex(RuntimeError, "error reporting"): harness.launch_preflight({})
        self.api.table.pop(30); self.api.table.pop(10)
        with self.assertRaisesRegex(RuntimeError, "Steam"): harness.launch_preflight({})
        self.api.table[10] = "steam.exe"; self.api.table[20] = "Fallout4.exe"; self.api.live.add(20)
        with self.assertRaisesRegex(RuntimeError, "already running"): harness.launch_preflight({})

    def test_no_interactive_desktop_refuses_before_anything(self):
        with mock.patch.object(self.api, "input_desktop", return_value=False):
            with self.assertRaisesRegex(RuntimeError, "interactive desktop"): harness.require_accessibility()


class PlanTests(Fake):
    def fixture(self, root, custom=b"[General]\r\nSLocalSavePath=TestSaves\\\r\n"):
        game = root/"game"; game.mkdir()
        (game/"f4se_loader.exe").write_bytes(b"synthetic"); (game/"Fallout4.exe").write_bytes(b"synthetic")
        docs = root/"Documents"; (docs/"Saves").mkdir(parents=True); (docs/"TestSaves").mkdir()
        (docs/"Saves/owner.fos").write_bytes(b"owner")
        (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        (docs/"Fallout4Custom.ini").write_bytes(custom)
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        prepared = root/"prepared"; prepared.mkdir()
        (prepared/"provenance.json").write_text(json.dumps(dict(actor_values={r: dict(editor_id="synthetic_"+r, form_id="synthetic_"+r) for r in ROLES})))
        return game, docs, prepared

    def test_save_folder_follows_the_custom_ini_and_never_the_owner_folder(self):
        with tempfile.TemporaryDirectory() as directory:
            game, docs, prepared = self.fixture(Path(directory))
            self.assertEqual(harness.saves_directory(docs), docs/"TestSaves")
            self.assertEqual(harness.saves_directory(docs, "Other"), docs/"Other")
            for bad in ("..\\x", "C:\\abs", "/abs"):
                with self.assertRaises(ValueError): harness.saves_directory(docs, bad)
            args = mock.Mock(game_dir=game, documents=docs, experiment="E1", design="minimal", prepared=prepared,
                             output=Path(directory)/"runs", saves_dir=None)
            plan = harness.prepare_plan(args, validation=True)
            self.assertEqual(Path(plan["save"]).name, "synthetic.fos")
            self.assertEqual(plan["command"], [str(game/"f4se_loader.exe")])
            self.assertEqual(plan["profile"]["platform"], "windows")
            self.assertEqual(Path(plan["saves_directory"]), docs/"TestSaves")

    def test_launch_failure_restores_files_and_reads_only_the_test_saves(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); game, docs, prepared = self.fixture(root)
            args = mock.Mock(game_dir=game, documents=docs, experiment="E1", design="minimal", prepared=prepared,
                             output=root/"runs", console_keycode=win.CONSOLE, start_timeout=.1, snapshot_timeout=.1,
                             run_timeout=1, saves_dir=None, input_source=None, difficulty=None,
                             settings_list=None, load_by_startup_command=False)
            plan = harness.prepare_plan(args, validation=True); plan["plugin_matches"] = True
            custom = (docs/"Fallout4Custom.ini").read_bytes()
            read = []
            original = core.save_inventory
            def inventory(path):
                read.append(Path(path)); return original(path)
            with mock.patch.object(harness, "launch_preflight", return_value=dict(processes={10: "steam.exe"})), \
                 mock.patch.object(harness, "save_inventory", side_effect=inventory), \
                 mock.patch.object(harness.subprocess, "Popen", side_effect=RuntimeError("synthetic launch failure")) as popen, \
                 mock.patch.object(harness.signal, "signal"):
                with self.assertRaises(RuntimeError): harness.execute(plan, args)
            self.assertIn("creationflags", popen.call_args.kwargs)
            self.assertNotIn("start_new_session", popen.call_args.kwargs)
            self.assertEqual(set(read), {docs/"TestSaves"})
            self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), custom)
            self.assertEqual(sorted(p.name for p in game.iterdir()), ["Fallout4.exe", "f4se_loader.exe"])

    def test_macos_input_source_is_refused_on_windows(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(SystemExit):
                harness.main(["SMOKE", "--dry-run", "--input-source", "com.apple.keylayout.US", "--documents", directory])


if __name__ == "__main__":
    unittest.main()


class WindowsOwnInputTests(Fake):
    """SendInput moves GetLastInputInfo's dwTime like a person's keys; the ledger counts the harness's own bursts
    out only while dwTime has not moved since the last one, so a person at the machine still holds a launch back."""
    def setUp(self):
        super().setUp()
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        for patch in (mock.patch.object(harness, "OWN_INPUT_LEDGER", Path(self.directory.name)/"build"/"own-input.json"),
                      mock.patch.object(harness.time, "sleep")):
            patch.start(); self.addCleanup(patch.stop)

    def burst(self, wall, tick, idle_before, length=2.0):
        """A burst starting at `wall` (s) and `tick` (ms) after idle_before seconds without input; its last event
        is its end."""
        self.api.tick, self.api.idle = tick, int(idle_before * 1000)
        with mock.patch.object(harness.time, "time", return_value=wall):
            chain = harness.own_input_begin()
        self.api.tick, self.api.idle = tick + int(length * 1000), 0
        with mock.patch.object(harness.time, "time", return_value=wall + length):
            harness.own_input_end(chain)
        return chain

    def person(self, wall, tick, idle):
        self.api.tick, self.api.idle = tick, int(idle * 1000)
        with mock.patch.object(harness.time, "time", return_value=wall):
            return harness.person_idle_seconds()

    def test_own_keys_do_not_count_and_a_person_does(self):
        self.burst(1000, 5_000_000, 300.0)               # 300 s without input before the first burst
        self.burst(1010, 5_010_000, 8.0)                 # dwTime unchanged since: the same chain
        ledger = json.loads(harness.OWN_INPUT_LEDGER.read_text())
        self.assertEqual((ledger["platform"], ledger["chain_start_tick"], ledger["last_tick"]),
                         ("windows", 5_000_000, 5_012_000))
        self.assertEqual(self.person(1100, 5_100_000, 88.0), 400.0)
        self.assertEqual(self.person(1100, 5_100_000, 20.0), 20.0)      # someone after the last burst
        self.burst(1200, 5_200_000, 3.0)                 # someone 3 s before this burst: a new chain
        self.assertEqual(self.person(1300, 5_300_000, 98.0), 103.0)

    def test_an_event_of_the_burst_still_in_flight_is_its_own_and_later_input_is_not(self):
        self.burst(1000, 5_000_000, 300.0)
        # dwTime 0.2 s after the tick read at the burst's end: still the burst's (OWN_INPUT_TICK_SLACK_MS)
        self.assertEqual(self.person(1100, 5_100_000, 97.8), 400.0)
        self.assertEqual(self.person(1100, 5_100_000, 97.7), 97.7)

    def test_a_reboot_a_wrapped_tick_a_clock_jump_or_a_broken_ledger_give_dwtime(self):
        self.assertEqual(self.person(1100, 5_100_000, 30.0), 30.0)     # no ledger
        self.burst(1000, 5_000_000, 300.0)
        self.assertEqual(self.person(1100, 4_000, 4.0), 4.0)           # the tick restarted
        self.assertEqual(self.person(1500, 5_100_000, 98.0), 98.0)     # wall clock and tick disagree
        for text in ("{", "[]", json.dumps(dict(platform="windows", chain_start=1, idle_before_chain=1, last_own=2,
                                                chain_start_tick=1.5, last_tick=2))):
            harness.OWN_INPUT_LEDGER.write_text(text)
            self.assertEqual(self.person(1100, 5_100_000, 30.0), 30.0)
        with mock.patch.object(self.api, "input_ticks", side_effect=RuntimeError("cannot establish input inactivity")):
            self.assertIsNone(harness.person_idle_seconds())
            self.assertIsNone(harness.own_input_begin())

    def test_the_launch_guard_counts_only_a_person(self):
        self.api.live.discard(20); self.api.table.pop(20)
        self.burst(1000, 5_000_000, 300.0)
        self.api.tick, self.api.idle = 5_032_000, 30_000                # 30 s after the harness's last key
        with mock.patch.object(harness.time, "time", return_value=1032):
            got = harness.launch_preflight({})
        self.assertEqual((got["idle_seconds"], got["person_idle_seconds"]), (30.0, 332.0))
        self.api.tick, self.api.idle = 5_032_000, 5_000                 # a person 5 s ago
        with mock.patch.object(harness.time, "time", return_value=1032), \
                self.assertRaisesRegex(RuntimeError, "120 seconds"):
            harness.launch_preflight({})

    def test_holds_the_pointer_park_and_console_keys_are_bursts(self):
        console = harness.Console(mock.Mock(pid=20, alive=mock.Mock(return_value=True)), 50, mock.Mock())
        self.api.foreground = 20
        clock = iter(range(1000, 1100))
        with mock.patch.object(harness.time, "time", side_effect=lambda: next(clock)):
            console.hold((0x11,), 0.1)
        ledger = json.loads(harness.OWN_INPUT_LEDGER.read_text())
        self.assertEqual(ledger["platform"], "windows")
        self.assertEqual(ledger["idle_before_chain"], 200.0)

