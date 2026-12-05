# SPDX-License-Identifier: MIT OR Apache-2.0
"""M1 (player motion and camera at rest): design, key holds, node-dump index,
a whole simulated run against a fake game, and the analysis's decision rules."""
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_m1
import experiment_core as core
import m1_design
import run_experiment as harness
from snapshot_index import SnapshotIndex
import windows_desktop as win
from test_experiment_windows import Fake


def scalar(value):
    return dict(bits="0", decimal=value)


def transform(x, y, z):
    return dict(rotation=[[scalar(1), scalar(0), scalar(0)]]*3, translation=[scalar(x), scalar(y), scalar(z)],
                scale=scalar(1), rotation_padding=[scalar(0)]*3)


def node_dump(session, counter, tag, point, schema=1, camera=None):
    roots = [dict(view=view, getter_slot=0, tree=dict(complete=True, nodes=[
        dict(index=0, parent_index=None, world=transform(*point), local=transform(*point))]))
        for view in ("third_person", "first_person")]
    value = dict(node_dump_schema=schema, session_id=session, tag=tag, dump_counter=counter,
                 requested_form_id="synthetic", complete=True, roots=roots, errors=[])
    if schema == 2:
        value["camera"] = camera
    return value


class DesignTests(unittest.TestCase):
    def test_version_one_is_unchanged_and_version_two_taps_caps_lock_twice(self):
        self.assertTrue(m1_design.make_design(1)["sha256"].startswith("33953e64e564"))
        steps = m1_design.steps(m1_design.make_design(2))
        taps = [i for i, s in enumerate(steps) if s.get("hold") == [m1_design.CAPS_LOCK]]
        self.assertEqual([steps[i]["name"] for i in taps], ["toggle_on", "toggle_off"])
        for i in taps:  # each tap follows a dump, so no segment is timed across it
            self.assertIn("scene", steps[i - 1])
        segments = m1_design.make_design(2)["segments"]
        self.assertEqual([s["heading_deg"] for s in segments[:2]], [180, 0])
        with self.assertRaises(ValueError):
            m1_design.make_design(3)

    def test_design_is_fixed_and_names_no_game_record(self):
        design = m1_design.make_design()
        self.assertEqual(design, m1_design.make_design())
        self.assertEqual(len(design["segments"]), 32)
        self.assertEqual(len(design["jumps"]), 12)
        text = json.dumps(design)
        self.assertNotRegex(text.replace(design["sha256"], ""), r"(?i)editor|coc |cell")

    def test_every_hold_lies_between_two_dumps_and_commands_are_allowed(self):
        steps = m1_design.steps(m1_design.make_design())
        self.assertEqual(steps[0]["scene"], "rest_start")
        self.assertEqual(steps[-2]["scene"], "rest_end")
        self.assertTrue(steps[-1]["quit"])
        for before, hold, after in zip(steps, steps[1:], steps[2:]):
            if "hold" in hold and hold["hold"] != [m1_design.CAPS_LOCK] and "hold" not in before:
                self.assertIn("scene", before)
                self.assertIn("scene", after)
        for step in steps:
            for command in step.get("commands", []):
                core.validate_command(command)
            if "scene" in step:
                self.assertEqual(step["commands"][-1], "ospnodes")
        for bad in ("ospnodes 14", "save x", "tgm", "bat other"):
            with self.assertRaises(ValueError):
                core.validate_command(bad)


class HoldTests(Fake):
    def test_hold_presses_in_order_releases_in_reverse_even_when_cut(self):
        timing = win.hold_keys([win.LEFT_SHIFT, 0x11], 0.05)
        self.assertEqual(self.api.events, [("key", 0x2A, True), ("key", 0x11, True), ("key", 0x11, False),
                                           ("key", 0x2A, False)])
        self.assertGreaterEqual(timing["up_ns"], timing["down_ns"])
        self.api.events = []
        def lost(): raise RuntimeError("synthetic focus loss")
        with self.assertRaises(RuntimeError):
            win.hold_keys([0x11], 1.0, lost)
        self.assertEqual(self.api.events, [("key", 0x11, True), ("key", 0x11, False)])
        for bad in ([], [0], [0x100], ["w"]):
            with self.assertRaises(ValueError):
                win.hold_keys(bad, 1.0)
        with self.assertRaises(ValueError):
            win.hold_keys([0x11], 31)

    def test_console_hold_needs_the_console_closed_and_the_game_in_front(self):
        game = harness.OwnedGame("synthetic", None, set(), lambda *a, **k: None)
        game.pid, game.identity = 20, harness.process_identity(20)
        console = harness.Console(game, win.CONSOLE, lambda *a, **k: None)
        console.opened = True
        with self.assertRaises(RuntimeError):
            console.hold([0x11], 0.05)
        console.opened = False
        self.assertIn("held_s", console.hold([0x11], 0.05))
        self.api.events, self.api.focus_after, self.api.foreground = [], 100, 10
        with mock.patch.object(win, "bring_to_front"):
            with self.assertRaises(RuntimeError):
                console.hold([0x11], 0.05)
        self.assertFalse([e for e in self.api.events if e[0] == "key"])

    def test_m1_is_refused_on_macos(self):
        with mock.patch.object(harness, "WINDOWS", False):
            args = mock.Mock(highball=Path("/nonexistent"), documents=Path("/nonexistent"), experiment="M1",
                             prepared=Path("/nonexistent"), settings_list=None)
            with mock.patch.object(harness, "load_launch_profile", return_value={}), \
                 mock.patch.object(harness, "saves_directory", return_value=Path("/nonexistent")), \
                 mock.patch.object(harness, "latest_save", return_value=Path("/nonexistent/a.fos")):
                with self.assertRaisesRegex(ValueError, "Windows"):
                    harness.prepare_plan(args)


class IndexTests(unittest.TestCase):
    def test_node_dumps_follow_their_own_counter_and_tag(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            index = SnapshotIndex(root, set())
            self.assertIsNone(index.find_dump("nodes", "t:a"))
            index.session = "synthetic"
            (root/"synthetic-nodes-1.json").write_text(json.dumps(node_dump("synthetic", 1, "t:a", (0, 0, 0))))
            self.assertIsNone(index.find_dump("scene", "t:a"))
            self.assertEqual(index.find_dump("nodes", "t:a").value["tag"], "t:a")
            self.assertIsNone(index.find_dump("nodes", "t:b"))
            (root/"synthetic-nodes-2.json").write_text(json.dumps(node_dump("synthetic", 2, "t:x", (0, 0, 0))))
            with self.assertRaises(ValueError):
                index.find_dump("nodes", "t:b")
            (root/"synthetic-scene-1.json").write_text(json.dumps(node_dump("synthetic", 7, "t:c", (0, 0, 0), 2)))
            with self.assertRaises(ValueError):
                index.find_dump("scene", "t:c")


class SimulatedGame:
    """Moves a point like a character: speeds per key set, a parabola after the jump key."""
    def __init__(self, walk=120.0, run=380.0, gravity=700.0, launch=300.0, block=None, caps_walks=True,
                 caps_taps_seen=99):
        self.walk, self.run, self.gravity, self.launch, self.block = walk, run, gravity, launch, block
        self.caps_walks, self.caps_taps_seen = caps_walks, caps_taps_seen
        self.walking = self.caps_os = False
        self.x = self.y = 0.0
        self.heading = 0.0
        self.now = 10**12
        self.jump_down = None
        self.paused_at = self.now
        self.holds = 0

    def sleep(self, seconds):
        self.now += int(seconds * 1e9)

    def hold(self, codes, seconds):
        down = self.now
        self.sleep(seconds)
        self.holds += 1
        if codes == [m1_design.CAPS_LOCK]:
            if self.caps_taps_seen > 0:  # a tap the system drops changes nothing
                self.caps_taps_seen -= 1
                self.caps_os = not self.caps_os
                self.walking = self.caps_walks and not self.walking
            self.holds -= 1
        elif codes == [m1_design.SPACE]:
            self.jump_down = down
        else:
            speed = self.walk if (m1_design.LEFT_SHIFT in codes or self.walking) else self.run
            distance = max(0.0, speed * seconds - 40.0)  # a fixed start/stop loss
            if self.block and self.holds == self.block:
                distance /= 2
            self.x += distance * math.sin(math.radians(self.heading))
            self.y += distance * math.cos(math.radians(self.heading))
        return dict(down_ns=down, up_ns=self.now, held_s=seconds)

    def height(self):
        if self.jump_down is None:
            return 0.0
        t = (self.paused_at - self.jump_down) / 1e9 - 0.03
        return max(0.0, self.launch * t - self.gravity * t * t / 2)


class SimulatedRunTests(Fake):
    def run_m1(self, root, model, version=1):
        game_dir = root/"game"; game_dir.mkdir()
        (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
        docs = root/"Documents"; (docs/"TestSaves").mkdir(parents=True)
        (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        args = mock.Mock(game_dir=game_dir, documents=docs, experiment="M1", design="minimal", prepared=root/"prepared",
                         output=root/"runs", console_keycode=win.CONSOLE, start_timeout=1, snapshot_timeout=1,
                         run_timeout=100, saves_dir=None, input_source=None, difficulty=None, settings_list=None,
                         load_by_startup_command=False, settle_seconds=0, console_keycode_scan=None,
                         m1_design=version)
        plan = harness.prepare_plan(args); plan["plugin_matches"] = True
        out = docs/"F4SE/osp-measure"
        counters = dict(snap=1, nodes=0, scene=0)
        camera = dict(complete=True, state_id=0, world_fov_raw=scalar(70), first_person_fov_raw=scalar(80),
                      camera=dict(world=None, frustum_left_right_top_bottom_near_far=[scalar(v) for v in (-1, 1, 1, -1, 10, 1000)]))

        class Game:
            alive_now = True
            def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
            def discover(self): return True
            def alive(self): return self.alive_now
            def stop(self): self.alive_now = False

        def snapshot(sequence, tag, mode, event="console_snapshot"):
            value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4,
                         capture_mode=mode, player=dict(level=1), capabilities=dict(light_capture=True),
                         console_commands=["setangle", "ospsnap", "qqq"])
            (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

        def launch(*a, **k):
            snapshot(1, "", "full", "post_load_game")
            return mock.Mock(pid=21)

        def action(console, command=None, toggle=False, keys=()):
            if toggle:
                console.opened = not console.opened
                console.log("console_open" if console.opened else "console_closed", key_down_ns=model.now)
                model.paused_at = model.now  # the world stops at the console key
                model.sleep(0.75)
            if command is None:
                return
            if command == "qqq":
                console.game.alive_now = False
                return
            batch = (game_dir/(command.split()[1]+".txt")).read_bytes().decode("ascii").split("\r\n")
            control = (out/"control.tag").read_text().splitlines()
            for line in batch:
                if line.startswith("player.setangle z "):
                    model.heading = float(line.split()[-1])
            if "ospsnap" in batch:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")
            if "ospnodes" in batch:
                kind = "scene" if control[1].startswith("nodes2=") else "nodes"
                counters[kind] += 1
                point = (model.x, model.y, model.height())
                cam = dict(camera, camera=dict(camera["camera"], world=transform(point[0], point[1] + 5, point[2] + 121)))
                value = node_dump("synthetic", counters[kind], control[0], point, 2 if kind == "scene" else 1, cam)
                (out/f"synthetic-{kind}-{counters[kind]}.json").write_text(json.dumps(value))

        with mock.patch.object(harness, "launch_preflight", return_value=dict(processes={10: "steam.exe"})), \
             mock.patch.object(harness, "require_accessibility"), \
             mock.patch.object(harness, "OwnedGame", Game), \
             mock.patch.object(harness.Console, "action", action), \
             mock.patch.object(harness.Console, "hold", lambda console, codes, seconds: model.hold(codes, seconds)), \
             mock.patch.object(harness.time, "sleep", side_effect=model.sleep), \
             mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"), \
             mock.patch.object(harness.windows, "caps_lock_on", lambda: model.caps_os), \
             mock.patch.object(harness.windows, "tap_caps_lock", lambda: setattr(model, "caps_os", not model.caps_os)):
            run = harness.execute(plan, args)
        self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
        self.assertEqual(sorted(p.name for p in game_dir.iterdir()), ["Fallout4.exe", "f4se_loader.exe"])
        return run, analyze_m1.analyse(run)

    def test_simulated_run_measures_both_speeds_gravity_and_the_camera(self):
        with tempfile.TemporaryDirectory() as directory:
            run, analysis = self.run_m1(Path(directory), SimulatedGame())
            result = json.loads((run/"result.json").read_text())
            self.assertTrue(result["success"], result)
            self.assertEqual(len(list(run.glob("*.nodes.json"))), 33 + 12)
            self.assertEqual(len(list(run.glob("*.scene.json"))), 2)
            self.assertEqual(analysis["gait_labels"], dict(walk="forward_shift", run="forward"))
            self.assertAlmostEqual(analysis["gaits"]["forward"]["speed_units_per_s"], 380, places=6)
            self.assertAlmostEqual(analysis["gaits"]["forward_shift"]["speed_units_per_s"], 120, places=6)
            self.assertAlmostEqual(analysis["gaits"]["forward"]["intercept_units"], -40, places=6)
            self.assertEqual(analysis["verdicts"]["run"]["outcome"], "corrects")
            self.assertAlmostEqual(analysis["jump"]["gravity_units_per_s2"], 700, places=3)
            self.assertAlmostEqual(analysis["jump"]["apex_height"], 300**2/1400, places=3)
            self.assertEqual(analysis["verdicts"]["gravity"]["outcome"], "confirms")
            self.assertAlmostEqual(analysis["verdicts"]["eye"]["measured"], 121)
            self.assertEqual(analysis["verdicts"]["eye"]["outcome"], "confirms")
            self.assertEqual(analysis["near_clip"]["values"], [10])
            self.assertEqual(analysis["verdicts"]["near"]["outcome"], "corrects")
            # The public summary of the same run passes the checker and names keys, not gait ids.
            import harness_result
            summary = harness_result.build(run, "synthetic", "abc1234", "2026-12-05")
            self.assertEqual(harness_result.check(summary), [])
            self.assertTrue(summary["accepted_measurement"])
            self.assertEqual(summary["verdicts"]["walk"]["keys"], "left Shift + W")
            self.assertAlmostEqual(summary["models"]["ground_speed"]["per_keys"]["forward"]["speed_units_per_s"], 380, places=6)
            self.assertIn("rest_end.scene.json", summary["evidence_sha256"])
            self.assertNotIn("00000014", json.dumps(summary))
            schema = json.loads((Path(__file__).resolve().parents[1]/"schemas/harness-result.schema.json").read_text())
            self.assertFalse(set(schema["required"]) - set(summary))
            self.assertIn(summary["experiment"], schema["properties"]["experiment"]["enum"])
            self.assertTrue(all("identified" in m for m in summary["models"].values()))

    def test_a_blocked_segment_rejects_its_pair_only(self):
        with tempfile.TemporaryDirectory() as directory:
            run, analysis = self.run_m1(Path(directory), SimulatedGame(block=3))
            rejected = [r for r in analysis["segments"] if not r["accepted"]]
            self.assertEqual([r["id"] for r in rejected], ["s002", "s003"])
            self.assertIn("blocked", rejected[0]["reason"])
            self.assertTrue(analysis["gaits"]["forward"]["measured"])
            self.assertAlmostEqual(analysis["gaits"]["forward"]["speed_units_per_s"], 380, places=6)
            import harness_result
            summary = harness_result.build(run, "synthetic", "abc1234", "2026-12-05")
            self.assertEqual(summary["method"]["rejection_reasons"], ["out and back distances disagree (blocked)"])
            self.assertEqual(summary["method"]["accepted_segments"], 30)

    def test_version_two_reads_walking_after_caps_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            run, analysis = self.run_m1(Path(directory), SimulatedGame(), version=2)
            self.assertEqual(analysis["design_version"], 2)
            self.assertFalse(analysis["same_gait"])
            self.assertEqual(analysis["gait_labels"], dict(walk="forward_after_caps_lock", run="forward"))
            self.assertAlmostEqual(analysis["verdicts"]["walk"]["measured"], 120, places=6)
            events = [json.loads(line)["event"] for line in (run/"harness.jsonl").read_text().splitlines()]
            self.assertIn("caps_lock_before", events)
            self.assertNotIn("caps_lock_restored", events)

    def test_version_two_same_speeds_label_no_rule_and_a_dropped_tap_is_put_back(self):
        with tempfile.TemporaryDirectory() as directory:
            model = SimulatedGame(caps_walks=False, caps_taps_seen=1)
            run, analysis = self.run_m1(Path(directory), model, version=2)
            self.assertTrue(analysis["same_gait"])
            self.assertEqual(analysis["gait_labels"], {})
            self.assertNotIn("walk", analysis["verdicts"])
            self.assertNotIn("run", analysis["verdicts"])
            self.assertFalse(model.caps_os)
            events = [json.loads(line)["event"] for line in (run/"harness.jsonl").read_text().splitlines()]
            self.assertIn("caps_lock_restored", events)
            import harness_result
            summary = harness_result.build(run, "synthetic", "abc1234", "2026-12-05")
            self.assertEqual(harness_result.check(summary), [])
            self.assertFalse(summary["accepted_measurement"])
            self.assertIn("walk", summary["status"])


if __name__ == "__main__":
    unittest.main()
