# SPDX-License-Identifier: MIT OR Apache-2.0
"""macOS under Wine (Highball): the test save folder, the owner's saves, the
title and menu keys on the Windows and Linux schedule, JPEG captures, the
idle refusal, an unexpected save load and the result's platform name. Every
native library, subprocess and signal is faked."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import harness_result
import run_experiment as h
import test_experiment_harness as fixtures

TEST_SAVES = fixtures.TEST_SAVES
JPEG = b"\xff\xd8synthetic"


def player(level=1, bases=(1.0, 2.0, 3.0)):
    return dict(level=level, actor_values=[dict(form_id="%08x" % (n + 1), editor_id="synthetic%d" % n, base=b,
                                                 current=b, maximum=b, array_index=n) for n, b in enumerate(bases)])


class SaveFolderTests(unittest.TestCase):
    def test_saves_is_refused_and_the_ini_or_a_named_folder_is_followed(self):
        with tempfile.TemporaryDirectory() as d:
            docs = Path(d)
            with self.assertRaisesRegex(ValueError, "owner's own saves"):
                h.saves_directory(docs)
            for bad in ("Saves", "saves", "Saves/Sub", "Saves\\Sub"):
                with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "owner's own saves"):
                    h.saves_directory(docs, bad)
            self.assertEqual(h.saves_directory(docs, TEST_SAVES), docs/TEST_SAVES)
            (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nsLocalSavePath=" + TEST_SAVES.encode() + b"\\\r\n")
            self.assertEqual(h.saves_directory(docs), docs/TEST_SAVES)
            (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nsLocalSavePath=Saves\\\r\n")
            with self.assertRaisesRegex(ValueError, "owner's own saves"):
                h.saves_directory(docs)

    def args(self, root, **extra):
        if not (root/"Highball").exists():
            fixtures.HarnessTests().fixture(root)
        highball, docs, prepared = root/"Highball", root/"Documents", root/"prepared"
        values = dict(highball=highball, documents=docs, prepared=prepared, experiment="SMOKE", design="minimal",
                      output=root/"runs", local_save_path=TEST_SAVES)
        values.update(extra)
        return types.SimpleNamespace(**values)

    def test_local_save_path_is_a_plain_name_alone_and_macos_only(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            plan = h.prepare_plan(self.args(root))
            self.assertEqual((plan["local_save_path"], Path(plan["save"]).parent.name), (TEST_SAVES, TEST_SAVES))
            self.assertEqual(plan["profile"]["platform"], "macos-wine")
            for bad in ("Saves", "", "../x", "a b", "C:\\x", "x/y", "1abc", "a" * 33):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    h.prepare_plan(self.args(root, local_save_path=bad))
            with self.assertRaisesRegex(ValueError, "not both"):
                h.prepare_plan(self.args(root, saves_dir=TEST_SAVES))
            with self.assertRaisesRegex(ValueError, "owner's own saves"):
                h.prepare_plan(self.args(root, local_save_path=None))
            for flag in ("WINDOWS", "LINUX"):
                with self.subTest(flag=flag), mock.patch.object(h, flag, True), \
                     self.assertRaisesRegex(ValueError, "macOS-only"):
                    h.prepare_plan(self.args(root))

    def test_expect_player_file_stays_under_build(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); outside = root/"ready.json"
            outside.write_text(json.dumps(dict(player=player())))
            with self.assertRaisesRegex(ValueError, "under build/"):
                h.prepare_plan(self.args(root, expect_player=outside))

    def test_player_fingerprint_tells_saves_apart_and_ignores_current_values(self):
        first = h.player_fingerprint(dict(player=player()))
        self.assertEqual((first["level"], first["actor_values"]), (1, 3))
        moved = dict(player=player()); moved["player"]["actor_values"][0]["current"] = 0.5
        moved["player"]["actor_values"].reverse()
        self.assertEqual(h.player_fingerprint(moved), first)
        self.assertNotEqual(h.player_fingerprint(dict(player=player(level=2)))["sha256"], first["sha256"])
        self.assertNotEqual(h.player_fingerprint(dict(player=player(bases=(1.0, 2.0, 4.0))))["sha256"], first["sha256"])
        for bad in ({}, dict(player={}), dict(player=dict(level=1, actor_values=[]))):
            with self.assertRaises(ValueError):
                h.player_fingerprint(bad)


class CaptureTests(unittest.TestCase):
    def test_no_permission_no_capture_and_never_a_prompt(self):
        with mock.patch.object(h, "screen_capture_allowed", return_value=False), \
             mock.patch.object(h.subprocess, "run", side_effect=AssertionError("capture without permission")):
            with self.assertRaisesRegex(RuntimeError, "Screen Recording"):
                h.mac_capture(Path("/synthetic/shot.png"), 7)

    def test_window_region_or_main_display_as_jpeg(self):
        for bounds, region in (((10, 20, 960, 540), ["-R", "10,20,960,540"]), (None, ["-m"])):
            with self.subTest(bounds=bounds), mock.patch.object(h, "screen_capture_allowed", return_value=True), \
                 mock.patch.object(h, "mac_window_bounds", return_value=bounds), \
                 mock.patch.object(h.subprocess, "run") as run:
                self.assertEqual(h.mac_capture(Path("/synthetic/shot.png"), 7), Path("/synthetic/shot.jpg"))
                self.assertEqual(run.call_args.args[0],
                                 ["/usr/sbin/screencapture", "-x", "-t", "jpg", *region, "/synthetic/shot.jpg"])

    def test_window_bounds_from_system_events(self):
        for stdout, code, expected in (("10, 20, 960, 540\n", 0, (10, 20, 960, 540)), ("", 1, None),
                                       ("10, 20, 0, 540", 0, None), ("missing value", 0, None)):
            with self.subTest(stdout=stdout), mock.patch.object(
                    h.subprocess, "run", return_value=types.SimpleNamespace(returncode=code, stdout=stdout)) as run:
                self.assertEqual(h.mac_window_bounds(77), expected)
                self.assertIn("unix id is 77", run.call_args.args[0][-1])
        self.assertIsNone(h.mac_window_bounds(None))

    def test_idle_seconds_from_ioreg(self):
        with mock.patch.object(h.subprocess, "check_output", return_value='"HIDIdleTime" = 125000000000\n"HIDIdleTime" = 130000000000'):
            self.assertEqual(h.mac_idle_seconds(), 125.0)
        with mock.patch.object(h.subprocess, "check_output", return_value="nothing"):
            self.assertIsNone(h.mac_idle_seconds())


class PreflightTests(unittest.TestCase):
    def check(self, processes, idle, capture=True):
        profile = dict(bottle="/b/Games")
        outputs = {"ioreg": '"HIDIdleTime" = %d' % int(idle * 1e9), "osascript": "synthetic, window"}
        def check_output(command, **kw):
            return outputs["ioreg" if "ioreg" in command[0] else "osascript"]
        with mock.patch.object(h, "require_accessibility", return_value=dict(trusted=True)), \
             mock.patch.object(h, "screen_capture_allowed", return_value=capture), \
             mock.patch.object(h, "process_list", return_value=processes), \
             mock.patch.object(h, "in_bottle", return_value=True), \
             mock.patch.object(h, "process_comm", side_effect=lambda pid: processes[pid]), \
             mock.patch.object(h.subprocess, "check_output", side_effect=check_output):
            return h.launch_preflight(profile)

    def test_refused_under_120_s_of_idle_without_steam_or_with_a_loader(self):
        steam = {1: "/b/Games/drive_c/Steam/steam.exe"}
        self.assertEqual(self.check(steam, 121)["idle_seconds"], 121)
        with self.assertRaisesRegex(RuntimeError, "below 120"):
            self.check(steam, 119.9)
        with self.assertRaisesRegex(RuntimeError, "Steam must already be running"):
            self.check({}, 500)
        with self.assertRaisesRegex(RuntimeError, "already running"):
            self.check({**steam, 5: 'C:\\game\\f4se_loader.exe'}, 500)
        with self.assertRaisesRegex(RuntimeError, "Screen Recording"):
            self.check(steam, 500, capture=False)

    def test_preflight_reports_both_permissions_and_fails_without_either(self):
        for trusted, capture, code in ((True, True, 0), (True, False, 1), (False, True, 1)):
            with self.subTest(trusted=trusted, capture=capture), \
                 mock.patch.object(h, "accessibility_status", return_value=dict(trusted=trusted, api="AXIsProcessTrusted")), \
                 mock.patch.object(h, "screen_capture_allowed", return_value=capture), \
                 mock.patch.object(h, "mac_idle_seconds", return_value=200.0), \
                 contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(h.main(["--preflight"]), code)
                self.assertEqual(json.loads(out.getvalue()),
                                 dict(trusted=trusted, api="AXIsProcessTrusted", screen_capture=capture, idle_seconds=200.0,
                                      person_idle_seconds=200.0))


class LaunchTests(unittest.TestCase):
    """The way into the game under Wine, against a fake game: the title passes on
    Space, Return on CONTINUE opens the confirmation, Return confirms it."""
    def run_smoke(self, root, *, loads=True, unexpected=False, owner_change=False, expected_player=None,
                  park=None):
        highball, docs, prepared = fixtures.HarnessTests().fixture(root)
        args = types.SimpleNamespace(highball=highball, documents=docs, prepared=prepared, experiment="SMOKE",
                                     design="minimal", output=root/"runs", console_keycode=50, start_timeout=80,
                                     snapshot_timeout=5, run_timeout=600, settle_seconds=12, input_source=None,
                                     load_by_startup_command=False, console_keycode_scan=None,
                                     local_save_path=TEST_SAVES)
        plan = h.prepare_plan(args); plan["plugin_matches"] = True
        if unexpected:
            plan["steps"] = [dict(commands=["ospsnap"], tag="synthetic"), dict(quit=True)]
        if expected_player:
            plan["expected_player"] = expected_player
        out = docs/"F4SE/osp-measure"; session = "synthetic-session"
        state = dict(screen="title", sequence=0, keys=[], stopped=[], ini=None)

        class Game:
            def __init__(self, *a):
                self.pid, self.identity, self.running = 777, ("synthetic", "time"), True
            def alive(self):
                return self.running
            def discover(self):
                return True
            def stop(self):
                state["stopped"].append(self.running); self.running = False

        def capture(tag, mode="light", event="console_snapshot"):
            state["sequence"] += 1
            value = dict(schema_version=4, session_id=session, sequence=state["sequence"], event=event, tag=tag,
                         capture_mode=mode, capabilities=dict(light_capture=True), player=player(),
                         console_commands=["ospsnap", "qqq"])
            (out/("%s-%d.json" % (session, state["sequence"]))).write_text(json.dumps(value))

        def launch(*a, **kw):
            state["ini"] = (docs/"Fallout4Custom.ini").read_text()
            return mock.Mock(pid=778)

        def action(console, command=None, toggle=False, keys=(), hold=None, pause=True):
            for key in keys:
                state["keys"].append((key, hold))
                if state["screen"] == "title" and key == h.MAC_SPACE:
                    state["screen"] = "menu"
                elif state["screen"] == "menu" and key == h.MAC_RETURN and loads:
                    state["screen"] = "confirm"
                elif state["screen"] == "confirm" and key == h.MAC_RETURN:
                    state["screen"] = "world"; capture("", "full", "post_load_game")
            if command == "qqq":
                console.game.running = False
            elif command:
                self.assertEqual(state["screen"], "world", "console text before the load")
                tag = (out/"control.tag").read_text().splitlines()[0]
                capture(tag, "full" if tag.endswith(":ready") else "light")
                if unexpected and tag.endswith(":ready"):
                    capture("", "full", "post_load_game")  # the game loaded a save again by itself
                if owner_change and tag.endswith(":ready"):
                    (docs/"Saves/owner.fos").write_bytes(b"changed by someone else")
            if toggle:
                console.opened = not console.opened

        clock = [1000.0]
        def monotonic():
            clock[0] += 0.25; return clock[0]
        shots = []
        def screencapture(command, **kw):
            self.assertEqual(command[:4], ["/usr/sbin/screencapture", "-x", "-t", "jpg"])
            Path(command[-1]).write_bytes(JPEG); shots.append(Path(command[-1]).name)
            return types.SimpleNamespace(returncode=0)
        with mock.patch.object(h, "launch_preflight", return_value=dict(processes={1: "steam.exe"})), \
             mock.patch.object(h, "require_accessibility"), mock.patch.object(h, "OwnedGame", Game), \
             mock.patch.object(h.Console, "action", action), mock.patch.object(h.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(h.subprocess, "run", side_effect=screencapture), \
             mock.patch.object(h, "screen_capture_allowed", return_value=True), \
             mock.patch.object(h, "mac_window_bounds", return_value=(10, 20, 960, 540)), \
             mock.patch.object(h, "mac_pointer", return_value=[1.0, 2.0]), \
             mock.patch.object(h, "mac_park_pointer", side_effect=park or (lambda pid: ([730.0, 425.0], [730.0, 425.0]))), \
             mock.patch.object(h, "front_pid", return_value=777), mock.patch.object(h, "mac_idle_seconds", return_value=0.3), \
             mock.patch.object(h.time, "sleep"), mock.patch.object(h.time, "monotonic", side_effect=monotonic), \
             mock.patch.object(h.signal, "signal"), mock.patch.object(h.os, "kill", side_effect=AssertionError("signal")):
            try:
                run = h.execute(plan, args)
            except h.ExperimentFailed as failed:
                run = failed.run
        events = [json.loads(line) for line in (run/"harness.jsonl").read_text().splitlines()]
        return run, events, state, shots, docs

    def key_times(self, events):
        return [next(e["after_owned_s"] for e in events if e["event"] == "screen_capture"
                     and Path(e["path"]).name == "key-%02d.jpg" % n)
                for n in range(1, 1 + sum(1 for e in events if e["event"] == "title_key" and e["sent"]))]

    def test_title_menu_and_confirmation_on_the_schedule_then_load(self):
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(Path(d))
            result = json.loads((run/"result.json").read_text())
            self.assertTrue(result["success"], result)
            self.assertEqual(state["keys"], [(h.MAC_SPACE, .35), (h.MAC_RETURN, .35), (h.MAC_SPACE, .35), (h.MAC_RETURN, .35)])
            self.assertEqual([e["key"] for e in events if e["event"] == "title_key"], ["space", "return", "space", "return"])
            times = self.key_times(events)
            self.assertTrue(all(t >= 15 + 5 * i for i, t in enumerate(times)), times)
            self.assertIn("sLocalSavePath=" + TEST_SAVES + "\\", state["ini"])
            self.assertFalse((docs/"Fallout4Custom.ini").exists())
            self.assertTrue({"key-01.jpg", "key-04.jpg", "load-010s.jpg"} <= set(shots), shots)
            self.assertTrue(all((run/"captures"/n).read_bytes() == JPEG for n in shots))
            self.assertFalse(list(run.rglob("*.png")))
            owner = json.loads((run/"owner-saves-before.json").read_text())
            self.assertEqual(sorted(owner), ["count", "inventory_sha256"])
            self.assertEqual(owner, json.loads((run/"owner-saves-after.json").read_text()))
            self.assertNotIn("owner.fos", (run/"owner-saves-before.json").read_text())
            self.assertEqual(json.loads((run/"game-folder-before.json").read_text()),
                             json.loads((run/"game-folder-after.json").read_text()))

    def test_a_pointer_that_cannot_be_parked_never_holds_a_key_back(self):
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(
                Path(d), park=mock.Mock(side_effect=RuntimeError("game window bounds unknown; pointer not moved")))
            self.assertTrue(json.loads((run/"result.json").read_text())["success"])
            self.assertEqual(len(state["keys"]), 4)
            self.assertFalse([e for e in events if e["event"] == "title_key" and not e["sent"]])

    def test_no_load_stops_after_eight_keys_pictured_and_only_the_owned_game_is_stopped(self):
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(Path(d), loads=False)
            result = json.loads((run/"result.json").read_text())
            self.assertEqual(result["failure"], "TimeoutError('no successful autoload snapshot')")
            self.assertEqual(len(state["keys"]), 8)
            self.assertEqual(sum(1 for e in events if e["event"] == "menu_keys_done"), 1)
            self.assertTrue({"key-%02d.jpg" % n for n in range(1, 9)} | {"load-060s.jpg"} <= set(shots), shots)
            self.assertEqual(shots[-1], "failure.jpg")
            self.assertEqual(state["stopped"], [True])
            self.assertFalse((docs/"Fallout4Custom.ini").exists())

    def test_a_save_loaded_again_mid_run_stops_before_the_next_command(self):
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(Path(d), unexpected=True)
            result = json.loads((run/"result.json").read_text())
            self.assertFalse(result["success"])
            self.assertIn("loaded a save during the run", result["failure"])
            self.assertEqual(result["console_text_actions"], 1)

    def test_another_save_than_the_expected_one_stops_at_ready(self):
        with tempfile.TemporaryDirectory() as d:
            expected = h.player_fingerprint(dict(player=player(level=7)))
            run, events, state, shots, docs = self.run_smoke(Path(d), expected_player=expected)
            result = json.loads((run/"result.json").read_text())
            self.assertIn("not the expected one", result["failure"])
            self.assertEqual(result["console_text_actions"], 1)
            self.assertEqual(next(e for e in events if e["event"] == "expected_player")["same"], False)
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(
                Path(d), expected_player=h.player_fingerprint(dict(player=player())))
            self.assertTrue(json.loads((run/"result.json").read_text())["success"])
            self.assertEqual(next(e for e in events if e["event"] == "expected_player")["same"], True)

    def test_a_change_to_the_owner_saves_fails_the_run_and_touches_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            run, events, state, shots, docs = self.run_smoke(Path(d), owner_change=True)
            result = json.loads((run/"result.json").read_text())
            self.assertIn("owner's save folder changed", result["failure"])
            self.assertIn("the owner's save folder differs from before the run; nothing restored or removed",
                          result["cleanup_errors"])
            self.assertEqual((docs/"Saves/owner.fos").read_bytes(), b"changed by someone else")
            self.assertEqual(core.save_inventory(docs/TEST_SAVES)["synthetic.fos"]["size"], 9)


class BottleTests(unittest.TestCase):
    """Highball's "Open Steam" shows Steam in ps as a bare Windows path with no environment: the bottle is
    proved by lsof (working directory or an open file), read only, for that one PID."""
    def check(self, ps, cwd, files):
        calls = []
        def run(command, **kw):
            calls.append(command)
            if command[0] == "/bin/ps":
                return types.SimpleNamespace(returncode=0, stdout=ps)
            out = cwd if "cwd" in command else files
            if isinstance(out, Exception):
                raise out
            return types.SimpleNamespace(returncode=0 if out else 1, stdout=out)
        with mock.patch.object(h.subprocess, "run", side_effect=run):
            return h.in_bottle(52307, "/b/Games"), calls

    def test_bare_windows_path_is_proved_by_lsof_of_that_pid(self):
        bare = "C:\\Program Files (x86)\\Steam\\steam.exe\n"
        found, calls = self.check(bare, "p52307\nfcwd\nn/b/Games/drive_c/Program Files (x86)/Steam\n", "")
        self.assertTrue(found)
        self.assertEqual(calls[1], ["/usr/sbin/lsof", "-a", "-p", "52307", "-d", "cwd", "-Fn"])
        self.assertTrue(self.check(bare, "p52307\nfcwd\nn/\n", "p52307\nn/b/Games/drive_c/windows/system32/x.dll\n")[0])
        for cwd, files in (("p52307\nfcwd\nn/\n", "p52307\nn/b/GamesOther/drive_c/x\nn/engine/wine\n"),
                           ("", ""), (subprocess.TimeoutExpired("lsof", 20), "")):
            with self.subTest(cwd=cwd):
                self.assertFalse(self.check(bare, cwd, files)[0])

    def test_ps_evidence_needs_no_lsof(self):
        found, calls = self.check("/b/Games/drive_c/Steam/steam.exe\n", AssertionError("lsof"), AssertionError("lsof"))
        self.assertTrue(found); self.assertEqual(len(calls), 1)


class OwnInputTests(unittest.TestCase):
    """The harness's own keys reset HIDIdleTime as a person's do; the ledger counts them out only while
    HIDIdleTime proves nothing else came, so a person at the machine still holds the launch back."""
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(); self.addCleanup(self.directory.cleanup)
        patcher = mock.patch.object(h, "OWN_INPUT_LEDGER", Path(self.directory.name)/"build"/"own-input.json")
        patcher.start(); self.addCleanup(patcher.stop)

    def burst(self, at, idle, length=2.0):
        with mock.patch.object(h, "mac_idle_seconds", return_value=idle), mock.patch.object(h.time, "time", return_value=at):
            chain = h.own_input_begin()
        with mock.patch.object(h.time, "time", return_value=at + length):
            h.own_input_end(chain)

    def person(self, at, idle):
        with mock.patch.object(h.time, "time", return_value=at):
            return h.person_idle_seconds(idle)

    def test_own_keys_do_not_count_and_a_person_does(self):
        self.burst(1000, 300.0)                   # the first burst: 300 s without input before it
        self.burst(1010, 8.0)                     # 8 s since the last burst ended: only the harness's input
        self.assertEqual(self.person(1100, 88.0), 400.0)
        self.assertEqual(self.person(1100, 20.0), 20.0)       # someone touched the Mac after the last burst
        self.burst(1200, 3.0)                     # someone 3 s before this burst: a new chain
        self.assertEqual(self.person(1300, 98.0), 103.0)
        self.assertEqual(self.person(1300, 97.0), 103.0)      # within the tolerance
        self.assertEqual(self.person(1300, 96.0), 96.0)       # outside it: HIDIdleTime itself

    def test_no_ledger_a_broken_one_or_a_clock_behind_give_hid_idle_time(self):
        self.assertEqual(self.person(1100, 30.0), 30.0)
        h.OWN_INPUT_LEDGER.parent.mkdir(parents=True)
        for text in ("{", "[]", json.dumps(dict(chain_start=1, idle_before_chain=True, last_own=2))):
            h.OWN_INPUT_LEDGER.write_text(text)
            self.assertEqual(self.person(1100, 30.0), 30.0)
        self.burst(1000, 300.0)
        self.assertEqual(self.person(990, 0.0), 0.0)
        with mock.patch.object(h, "mac_idle_seconds", return_value=None):
            self.assertIsNone(h.person_idle_seconds())

    def test_unknown_idle_at_a_burst_starts_a_chain_that_proves_nothing_before_it(self):
        self.burst(1000, None)
        self.assertEqual(self.person(1100, 98.0), 100.0)

    def test_off_and_on_linux_nothing_is_written(self):
        with mock.patch.object(h, "OWN_INPUT_LEDGER", None):
            self.assertIsNone(h.own_input_begin()); h.own_input_end(dict(chain_start=1, idle_before_chain=1))
            self.assertEqual(h.person_idle_seconds(5.0), 5.0)
        # Linux keeps no ledger; Windows keeps its own on the input tick (test_experiment_windows.py).
        with mock.patch.object(h, "LINUX", True):
            self.assertIsNone(h.own_input_begin())
        self.assertFalse(h.OWN_INPUT_LEDGER.exists())

    def test_console_keys_and_the_pointer_park_are_bursts(self):
        console = h.Console(mock.Mock(pid=7, alive=mock.Mock(return_value=True)), 50, mock.Mock())
        console.title_key = h.MAC_RETURN
        clock = iter(range(1000, 1100))
        with mock.patch.object(h, "mac_idle_seconds", return_value=500.0), \
             mock.patch.object(h.time, "time", side_effect=lambda: next(clock)), \
             mock.patch.object(h.Console, "bring_to_front"), mock.patch.object(h, "front_pid", return_value=7), \
             mock.patch.object(h, "press_key"), mock.patch.object(h, "mac_pointer", return_value=None), \
             mock.patch.object(h, "mac_park_pointer", return_value=([1.0, 2.0], [1.0, 2.0])), \
             mock.patch.object(h.time, "sleep"):
            self.assertTrue(console.nudge())
        ledger = json.loads(h.OWN_INPUT_LEDGER.read_text())
        self.assertEqual(sorted(ledger), ["chain_start", "idle_before_chain", "last_own"])
        self.assertEqual(ledger["idle_before_chain"], 500.0)

    def test_the_launch_guard_counts_only_a_person(self):
        self.burst(1000, 300.0)
        profile = dict(bottle="/b/Games"); steam = {1: "/b/Games/drive_c/Steam/steam.exe"}
        def check(at, idle):
            outputs = {"ioreg": '"HIDIdleTime" = %d' % int(idle * 1e9), "osascript": "synthetic, window"}
            with mock.patch.object(h, "require_accessibility", return_value=dict(trusted=True)), \
                 mock.patch.object(h, "screen_capture_allowed", return_value=True), \
                 mock.patch.object(h, "process_list", return_value=steam), mock.patch.object(h, "in_bottle", return_value=True), \
                 mock.patch.object(h, "process_comm", side_effect=lambda pid: steam[pid]), \
                 mock.patch.object(h.time, "time", return_value=at), \
                 mock.patch.object(h.subprocess, "check_output",
                                   side_effect=lambda c, **kw: outputs["ioreg" if "ioreg" in c[0] else "osascript"]):
                return h.launch_preflight(profile)
        self.assertEqual(check(1032, 30.0)["person_idle_seconds"], 332.0)   # 30 s after the harness's last key
        with self.assertRaisesRegex(RuntimeError, "below 120"):
            check(1032, 5.0)                                                # a person 5 s ago


class ResultPlatformTests(unittest.TestCase):
    def run_dir(self, root, profile):
        run = root/"run"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(name="e2", profile=profile)))
        (run/"result.json").write_text(json.dumps(dict(success=True, failure=None)))
        return run

    def test_a_wine_run_names_macos_and_wine_in_platform_and_file(self):
        for profile in (dict(platform="macos-wine", wine="/w", bottle="/b"), dict(wine="/w", bottle="/b")):
            with self.subTest(profile=profile), tempfile.TemporaryDirectory() as d:
                run = self.run_dir(Path(d), profile)
                self.assertTrue(harness_result.wine_mac_run(json.loads((run/"plan.json").read_text())))
                with self.assertRaisesRegex(ValueError, "macOS under Wine"):
                    harness_result._build(run, "Windows 10 (native, no Wine)", "abc1234", "2026-12-13")
                argv = ["build", str(run), "--platform", "macOS 26 under Wine (Highball)", "--harness-commit", "abc1234",
                        "--date", "2026-12-13", "--out", str(Path(d)/"e2-windows-2026-12-13.json")]
                with self.assertRaisesRegex(SystemExit, "macos-wine"):
                    harness_result.main(argv)
        self.assertFalse(harness_result.wine_mac_run(dict(profile=dict(platform="windows"))))
        self.assertFalse(harness_result.wine_mac_run(dict(profile=dict(platform="linux-proton"))))


if __name__ == "__main__":
    unittest.main()
