# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF3 (confirmation batch 3, the player's movement): the design and its pinned pre-registration, the harness's
refusals, and whole simulated runs against a fake game exercising each verdict."""
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_cf3
import cf3_design
import experiment_core as core
import run_experiment as harness
import windows_desktop as win
from test_experiment_m1 import node_dump, scalar, transform
from test_experiment_windows import Fake

ROOT = Path(__file__).resolve().parents[1]
WALK, RUN = cf3_design.PREDICTED["walk"], cf3_design.PREDICTED["run"]


class DesignTests(unittest.TestCase):
    def test_the_pinned_preregistration_is_the_file(self):
        raw = (ROOT/cf3_design.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), cf3_design.PREREGISTRATION_SHA256)
        self.assertTrue(cf3_design.design_digest().encode() in raw, "the design digest is not in the file")

    def test_design_is_fixed_and_names_no_game_record(self):
        design = cf3_design.make_design()
        self.assertEqual(design, cf3_design.make_design())
        self.assertEqual(design["sha256"], cf3_design.design_digest(design))
        d = cf3_design.describe(design)
        self.assertEqual((d["segments"], d["jumps"], d["drops"]), (88, 18, 27))
        self.assertLessEqual(d["minutes"], 30)
        text = json.dumps(design)
        self.assertNotRegex(text, r"(?i)editor|coc |cell|\.esm|\.ba2")

    def test_the_points_are_new_to_m1(self):
        import m1_design
        m1_holds = {s["seconds"] for v in (1, 2) for s in m1_design.make_design(v)["segments"]}
        for gait in ("run", "walk"):
            self.assertFalse(set(cf3_design.HOLDS[gait]) & m1_holds)
        for b in cf3_design.make_design()["blocks"]:
            for out, back in zip(b["segments"][0::2], b["segments"][1::2]):
                self.assertEqual((out["leg"], back["leg"]), ("out", "back"))
                self.assertEqual((out["bearing_deg"] + 180) % 360, back["bearing_deg"])
                self.assertIn(out["bearing_deg"], cf3_design.OUT_BEARINGS)
                self.assertEqual(out["keys"], back["keys"])
                self.assertEqual(out["seconds"], back["seconds"])

    def test_every_hold_lies_between_two_dumps_and_commands_are_allowed(self):
        design = cf3_design.make_design()
        steps = cf3_design.steps(design)
        self.assertTrue(steps[-1]["quit"])
        self.assertEqual(steps[-2]["scene"], "rest_end")
        movement = {s["id"] for s in cf3_design.segments(design)}
        for i, step in enumerate(steps):
            for command in step.get("commands", []):
                core.validate_command(command)
            if step.get("name") in movement:
                self.assertIn("scene", steps[i - 1])
                self.assertIn("scene", steps[i + 1])
            if "scene" in step:
                self.assertEqual(step["commands"][-1], "ospnodes")
        names = [s.get("scene") for s in steps]
        # the judged part comes first: every speed segment and the judged camera dumps up to rest_b precede the jumps
        first_jump = next(i for i, s in enumerate(steps) if s.get("name") == "j00")
        for name in ("rest_start", "rest_a", "rest_b", "run_end", "walk_end"):
            self.assertLess(names.index(name), first_jump)
        quick = [s for s in steps if s.get("quick_close")]
        self.assertEqual(len(quick), 27)
        for i, s in enumerate(steps):
            if s.get("quick_close"):
                self.assertEqual(steps[i - 1]["commands"], ["player.setpos z 80"])
                self.assertTrue(steps[i + 1]["scene"].startswith("d"))

    @unittest.skipUnless(importlib.util.find_spec("numpy"), "the simulations need numpy (the Mac's)")
    def test_tolerances_hold_against_frame_quantisation(self):
        r = cf3_design.speed_tolerance_simulation(trials=400, seed=3, frame=0.033, hitch=0.0)
        for gait in ("walk", "run"):
            self.assertLess(r[gait]["false_refutation"], 0.02)
        spread = cf3_design.drop_spread_simulation(900.0, trials=300, seed=2, frame=0.033)
        self.assertLess(spread["relative_sd"], 0.15)

    def test_pooled_slope_takes_one_intercept_per_key_set(self):
        xs = [[1, 2, 3], [1, 2, 3]]
        ys = [[10 * x + 1 for x in xs[0]], [10 * x - 7 for x in xs[1]]]
        self.assertAlmostEqual(cf3_design.pooled_slope(xs, ys), 10.0)

    def test_the_plain_least_squares_gives_the_slope_and_its_standard_error(self):
        xs, ys = [1.0, 2.0, 3.0, 4.0], [2.1, 3.9, 6.2, 7.8]
        (c, v), res, se = analyze_cf3._lsq([[1.0, x] for x in xs], ys)
        self.assertAlmostEqual(v, 1.94, places=10)
        self.assertAlmostEqual(c, 0.15, places=10)
        s2 = sum(e * e for e in res) / 2
        self.assertAlmostEqual(se[1], math.sqrt(s2 / 5.0), places=10)
        self.assertEqual(cf3_design.least_squares([[1.0, 1.0], [1.0, 1.0]], [1.0, 2.0]), (None, None))


class RefusalTests(Fake):
    def args(self):
        return mock.Mock(highball=Path("/nonexistent"), documents=Path("/nonexistent"), experiment="CF3",
                         prepared=Path("/nonexistent"), settings_list=None)

    def patched(self):
        return (mock.patch.multiple(harness, load_windows_profile=mock.Mock(return_value={}),
                                    load_launch_profile=mock.Mock(return_value={})),
                mock.patch.object(harness, "saves_directory", return_value=Path("/nonexistent")),
                mock.patch.object(harness, "latest_save", return_value=Path("/nonexistent/a.fos")))

    def test_cf3_is_refused_on_macos(self):
        a, b, c = self.patched()
        with mock.patch.object(harness, "WINDOWS", False), a, b, c:
            with self.assertRaisesRegex(ValueError, "Windows"):
                harness.prepare_plan(self.args())

    def test_a_changed_preregistration_is_refused(self):
        a, b, c = self.patched()
        with mock.patch.object(cf3_design, "PREREGISTRATION_SHA256", "1" * 64), a, b, c:
            with self.assertRaisesRegex(ValueError, "SHA-256 differs"):
                harness.prepare_plan(self.args())


class SimulatedGame:
    """A point that moves like the rule says unless told otherwise: per-key speeds, a Caps Lock walk, a left Ctrl
    sneak, a parabola after the jump key and a fall from rest after setpos."""
    OFFSETS = {(cf3_design.W,): 0, (cf3_design.S,): 180, (cf3_design.A,): 270, (cf3_design.D,): 90,
               (cf3_design.W, cf3_design.D): 45}

    def __init__(self, walk=WALK, run=RUN, eye=120.48594, near=15.0, gravity=900.0, launch=400.0, key_scale=None,
                 blocked=(), caps_walks=True, diagonal=1.0, sneak=(205.0, 90.0), die_after=None):
        self.walk, self.run, self.eye, self.near = walk, run, eye, near
        self.gravity, self.launch, self.diagonal, self.sneak_speeds = gravity, launch, diagonal, sneak
        self.key_scale, self.blocked, self.caps_walks, self.die_after = key_scale or {}, set(blocked), caps_walks, die_after
        self.walking = self.sneaking = self.caps_os = False
        self.x = self.y = 0.0
        self.heading = 0.0
        self.now = 10**12
        self.paused_at = self.now
        self.vertical = None        # (world start ns, z0, v0)
        self.pending_drop = False
        self.holds = 0

    def sleep(self, seconds):
        self.now += int(seconds * 1e9)

    def hold(self, codes, seconds):
        down = self.now
        self.sleep(seconds)
        if codes == [cf3_design.CAPS_LOCK]:
            self.caps_os = not self.caps_os
            self.walking = self.caps_walks and not self.walking
        elif codes == [cf3_design.LEFT_CTRL]:
            self.sneaking = not self.sneaking
        elif codes == [cf3_design.SPACE]:
            self.vertical = (down + int(0.03e9), 0.0, self.launch)
        else:
            self.holds += 1
            key = tuple(codes)
            if self.sneaking:
                speed = self.sneak_speeds[1] if self.walking else self.sneak_speeds[0]
            else:
                speed = self.walk if self.walking else self.run
            speed *= self.key_scale.get(key, 1.0) * (self.diagonal if len(key) == 2 else 1.0)
            distance = max(0.0, speed * seconds - 30.0)
            if self.holds in self.blocked:
                distance /= 2
            bearing = math.radians(self.heading + self.OFFSETS[key])
            self.x += distance * math.sin(bearing)
            self.y += distance * math.cos(bearing)
        return dict(down_ns=down, up_ns=self.now, held_s=seconds)

    def resume(self):
        if self.pending_drop:
            self.vertical = (self.now + int(0.02e9), 80.0, 0.0)
            self.pending_drop = False

    def height(self):
        if self.vertical is None:
            return 0.0
        t0, z0, v0 = self.vertical
        t = (self.paused_at - t0) / 1e9
        if t <= 0:
            return z0
        return max(0.0, z0 + v0 * t - self.gravity * t * t / 2)


class SimulatedRunTests(Fake):
    def run_cf3(self, root, model):
        game_dir = root/"game"; game_dir.mkdir()
        (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
        docs = root/"Documents"; (docs/"TestSaves").mkdir(parents=True)
        (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        args = mock.Mock(game_dir=game_dir, documents=docs, experiment="CF3", prepared=root/"prepared",
                         output=root/"runs", console_keycode=win.CONSOLE, start_timeout=1, snapshot_timeout=1,
                         run_timeout=300, saves_dir=None, input_source=None, difficulty=None, settings_list=None,
                         load_by_startup_command=False, settle_seconds=0, console_keycode_scan=None)
        plan = harness.prepare_plan(args); plan["plugin_matches"] = True
        out = docs/"F4SE/osp-measure"
        counters = dict(snap=1, nodes=0, scene=0)

        class Game:
            alive_now = True
            def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
            def discover(self): return True
            def alive(self): return self.alive_now
            def stop(self): self.alive_now = False

        def snapshot(sequence, tag, mode, event="console_snapshot"):
            value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4,
                         capture_mode=mode, player=dict(level=1), capabilities=dict(light_capture=True),
                         console_commands=["setangle", "setpos", "ospsnap", "qqq"])
            (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

        def launch(*a, **k):
            snapshot(1, "", "full", "post_load_game")
            return mock.Mock(pid=21)

        def action(console, command=None, toggle=False, keys=(), hold=None, pause=True):
            if toggle:
                console.opened = not console.opened
                console.log("console_open" if console.opened else "console_closed", key_down_ns=model.now)
                if console.opened:
                    model.paused_at = model.now  # the world stops at the console key
                else:
                    model.resume()
                model.sleep(0.15)
                if pause:
                    model.sleep(0.6)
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
                if line.startswith("player.setpos z "):
                    model.pending_drop = True
            if "ospsnap" in batch:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")
            if "ospnodes" in batch:
                kind = "scene" if control[1].startswith("nodes2=") else "nodes"
                counters[kind] += 1
                point = (model.x, model.y, model.height())
                cam = dict(complete=True, state_id=0, world_fov_raw=scalar(80), first_person_fov_raw=scalar(80),
                           camera=dict(world=transform(point[0], point[1], point[2] + model.eye),
                                       frustum_left_right_top_bottom_near_far=[scalar(v) for v in
                                                                               (-1, 1, 1, -1, model.near, 12000)]))
                value = node_dump("synthetic", counters[kind], control[0], point, 2 if kind == "scene" else 1, cam)
                (out/f"synthetic-{kind}-{counters[kind]}.json").write_text(json.dumps(value))
                if model.die_after and control[0].endswith(":" + model.die_after):
                    console.game.alive_now = False

        failed = None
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
            try:
                run = harness.execute(plan, args)
            except harness.ExperimentFailed as error:
                failed = run = error.run
        self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
        self.assertEqual(sorted(p.name for p in game_dir.iterdir()), ["Fallout4.exe", "f4se_loader.exe"])
        self.assertFalse(model.caps_os)  # Caps Lock put back as found
        return run, analyze_cf3.analyse(run), failed

    def rules(self):
        return cf3_design.RULES

    def test_a_game_that_follows_the_rules_confirms_all_four_and_measures_the_rest(self):
        with tempfile.TemporaryDirectory() as directory:
            run, a, failed = self.run_cf3(Path(directory), SimulatedGame())
            self.assertIsNone(failed)
            self.assertTrue(json.loads((run/"result.json").read_text())["success"])
            self.assertEqual(set(a["verdicts"].values()), {"confirmed"})
            for gait, v in (("walk", WALK), ("run", RUN)):
                self.assertEqual(a["speeds"][gait]["judged_directions"], 4)
                self.assertAlmostEqual(a["speeds"][gait]["pooled_speed"], v, places=6)
                for key in cf3_design.DIRECTIONS:
                    offsets = a["speeds"][gait]["directions"][key]["bearing_minus_heading_deg"]
                    self.assertTrue(all(abs(((o - cf3_design.OFFSET[key]) + 180) % 360 - 180) < 1e-6 for o in offsets))
            m = a["measured"]
            self.assertTrue(m["drop"]["identified"])
            self.assertAlmostEqual(m["drop"]["fit"]["gravity"], 900.0, places=3)
            self.assertEqual(m["drop"]["fits"], [])
            self.assertTrue(m["jump"]["identified"])
            self.assertAlmostEqual(m["jump"]["free_fit"]["gravity"], 900.0, places=3)
            self.assertAlmostEqual(m["jump"]["with_drop_gravity"]["apex"], 400.0 ** 2 / 1800, places=3)
            self.assertEqual(m["run_diagonal"]["fits"], ["normalised (the gait's speed)"])
            self.assertEqual(m["walk_diagonal"]["fits"], ["normalised (the gait's speed)"])
            self.assertEqual(m["sneak_run"]["fits"], ["sneaking movement type, run word"])
            # 90 and 92.55 lie 2.8 % apart: within 3 % both fit (the pre-registration says so)
            self.assertEqual(m["sneak_walk"]["fits"], ["sneaking movement type, walk word", "not sneaking (walk)"])
            self.assertEqual(m["sneak_walk"]["nearest"], "sneaking movement type, walk word")
            for r in m["run_short"]["segments"]:
                self.assertAlmostEqual(r["residual_from_forward_line"], 0.0, places=6)
            # the drops' world time: the closing console key held 0.15 s, then the delay, no pause in between
            taus = [s["tau_s"] for s in m["drop"]["samples"]]
            self.assertAlmostEqual(min(taus), 0.21, places=6)
            self.assertAlmostEqual(max(taus), 0.37, places=6)
            events = [json.loads(line) for line in (run/"harness.jsonl").read_text().splitlines()]
            self.assertEqual(sum(1 for e in events if e.get("event") == "wait" and e.get("quick_close")), 27)
            self.assertIn("caps_lock_before", [e["event"] for e in events])

    def test_the_public_summary_passes_the_checker(self):
        import harness_result
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame())
            summary = harness_result.build(run, "synthetic", "abc1234", "2026-12-13")
            self.assertEqual(harness_result.check(summary), [])
            self.assertEqual(summary["experiment"], "CF3")
            self.assertEqual(set(summary["verdicts"].values()), {"confirmed"})
            self.assertAlmostEqual(summary["models"]["speeds"]["run"]["pooled_speed"], RUN, places=3)
            after = summary["models"]["reported_after_the_run"]
            self.assertAlmostEqual(after["drop_with_a_starting_velocity"]["gravity"], 900.0, places=2)
            self.assertIn("rest_end.scene.json", summary["evidence_sha256"])
            self.assertNotIn("00000014", json.dumps(summary))

    def test_the_engine_placeholders_are_refuted(self):
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame(walk=100.0, run=350.0, eye=120.0, gravity=686.6))
            r = self.rules()
            self.assertEqual(a["verdicts"][r["walk"]], "refuted")
            self.assertEqual(a["verdicts"][r["run"]], "refuted")
            self.assertEqual(a["verdicts"][r["eye"]], "refuted")
            self.assertEqual(a["verdicts"][r["frustum"]], "confirmed")
            self.assertIn("engine placeholder (9.81 x 69.99125)", a["measured"]["drop"]["fits"])

    def test_one_slower_key_refutes_its_gait_and_a_two_percent_offset_refutes_the_pool(self):
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame(key_scale={(cf3_design.S,): 0.9}))
            self.assertEqual(a["verdicts"][self.rules()["run"]], "refuted")
            self.assertIn("back", a["speeds"]["run"]["refuted_by"])
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame(run=RUN * 1.02))
            self.assertEqual(a["speeds"]["run"]["refuted_by"], ["pooled"])

    def test_blocked_pairs_leave_a_gait_inconclusive(self):
        # run holds 9 to 24 are the left and right keys (the run block's third and fourth key sets); halving one leg
        # of every pair rejects them all, so only two key sets are judged
        blocked = [9, 11, 13, 15, 17, 19, 21, 23]
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame(blocked=blocked))
            self.assertEqual(a["speeds"]["run"]["judged_directions"], 2)
            self.assertEqual(a["verdicts"][self.rules()["run"]], "inconclusive")
            self.assertEqual(a["verdicts"][self.rules()["walk"]], "confirmed")
            rejected = [s for s in a["segments"] if s["block"] == "run" and not s["accepted"]]
            self.assertEqual(len(rejected), 16)
            self.assertTrue(all("blocked" in s["reason"] for s in rejected))

    def test_a_caps_lock_tap_that_does_not_take_leaves_the_walk_inconclusive(self):
        with tempfile.TemporaryDirectory() as directory:
            run, a, _ = self.run_cf3(Path(directory), SimulatedGame(caps_walks=False))
            self.assertEqual(a["verdicts"][self.rules()["walk"]], "inconclusive")
            self.assertIn("Caps Lock", a["speeds"]["walk"]["reason"])
            self.assertEqual(a["verdicts"][self.rules()["run"]], "confirmed")

    def test_a_run_that_stops_in_the_drops_is_judged_and_one_that_stops_earlier_is_not(self):
        with tempfile.TemporaryDirectory() as directory:
            run, a, failed = self.run_cf3(Path(directory), SimulatedGame(die_after="d03_air"))
            self.assertIsNotNone(failed)
            self.assertTrue(a["stopped_early"] is False and a["run_succeeded"] is False)
            self.assertEqual(set(a["verdicts"].values()), {"confirmed"})  # 4 of 5 camera dumps
            self.assertEqual(a["camera"]["eye"]["judged"], 4)
            self.assertFalse(a["measured"]["drop"]["identified"])
        with tempfile.TemporaryDirectory() as directory:
            run, a, failed = self.run_cf3(Path(directory), SimulatedGame(die_after="walk_end"))
            self.assertIsNotNone(failed)
            self.assertTrue(a["stopped_early"])
            self.assertEqual(set(a["verdicts"].values()), {"not judged"})


if __name__ == "__main__":
    unittest.main()
