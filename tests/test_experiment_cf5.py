# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF5 (docs/cf5.md): the design's commands and closed patterns, the predictions, the input checks, the plan's pins,
the analysis of synthetic probe logs (part A) and whole simulated movement runs (part B). Synthetic records only."""
import hashlib
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import cf3_design
import cf4_design as P4
import cf5_design as D
import analyze_cf5
import harness_result
import run_experiment as harness
import windows_desktop as win
from test_experiment_cf3 import SimulatedGame, scalar, transform, node_dump
from test_experiment_windows import Fake

LOG = "osp_" + "0123456789abcdef" * 2
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1}
ROOT_LOC = 0x2CF0


def cell(n, why, chain, lcsr=False, radius=False):
    return dict(role=f"c{n:02d}", coc=f"Cell{n}", cell=0x1000 + n, why=why, location=chain[0] if chain else None,
                chain=list(chain), features=dict(xlcn=bool(chain), lcsr=lcsr if chain else False, depth=len(chain),
                                                 parent_radius=radius))


TOUR = [cell(1, "lcsr", [0x2001, 0x2101, ROOT_LOC]), cell(2, "none", []), cell(3, "lcsr", [0x2003, ROOT_LOC]),
        cell(4, "none", []), cell(5, "radius", [0x2005, 0x2105, ROOT_LOC], lcsr=True, radius=True),
        cell(6, "none", [])] + [cell(n, "lcsr", [0x2000 + n, ROOT_LOC]) for n in range(7, 11)]


def container(role, loaded, units, entries, fixed=(), cell_role=None, n=0):
    c = dict(role=role, ref=0x4000 + n, base=0x5000 + n, loaded=loaded, cell=cell_role, persistent=not loaded,
             vendor=role[0] == "v",
             fixed=[dict(id=i, count=k, weight=w, value=v, type="MISC", zero=z) for i, k, w, v, z in fixed],
             list_units=units, list_entries=entries,
             leaves={str(0x601): [1.0, 5, False], str(0x602): [0.5, 3, True]})
    if loaded:
        c["pos"] = [n, 2 * n, -3]
    return c


CONTAINERS = [container(f"u{n:02d}", False, 4 if n < 3 else 3, 3, n=n) for n in range(1, 9)] + \
             [container(f"v{n:02d}", False, 5 + n, 2 + n % 3, n=10 + n,
                        fixed=[(0x701, 2, 1.5, 4, False), (0x702, 3, 0.5, 1, True)] if n < 4 else ()) for n in range(1, 9)] + \
             [container(f"l{n:02d}", True, 3, 3, cell_role=f"c{(n + 1) // 2:02d}", n=30 + n,
                        fixed=[(0x703, 1, 2.0, 7, False)] if n == 1 else ()) for n in range(1, 21)]
INPUTS = dict(plugin="Fallout4.esm", plugins=PLUGINS, root_location=ROOT_LOC, health="HealthAv", tour=TOUR,
              containers=CONTAINERS)


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        for s in steps:
            for c in s.get("commands", []):
                core.validate_command(c)
                if c.startswith("cgf "):
                    self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
        tags = [r["tag"] for r in reads]
        self.assertEqual(len(tags), len(set(tags)))
        self.assertEqual(D.safety(steps, INPUTS), [])
        b, _ = D.steps("B", None, None)
        for s in b:
            for c in s.get("commands", []):
                core.validate_command(c)

    def test_part_a(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        text = json.dumps(steps)
        first_coc = text.index("coc Cell1")
        self.assertLess(text.index("player.setav HealthAv 5000"), first_coc)
        self.assertEqual(re.findall(r"coc (Cell[0-9]+)", text), [f"Cell{n}" for n in range(1, 11)])
        q = [r["question"] for r in reads]
        self.assertEqual((q.count("cell"), q.count("location"), q.count("container")), (10, 10, 36))
        self.assertNotIn("deadref", text.casefold())
        # Ordinary containers first, then vendor chests, both before the first load.
        cont = [r for r in reads if r["question"] == "container"]
        self.assertEqual([r["group"] for r in cont[:16]], ["u"] * 8 + ["v"] * 8)
        self.assertLess(text.index('\\"' + cont[15]["tag"] + '\\"'), first_coc)
        # The prediction a container read where it stands carries: fixed sums (zero class weighed 0) less the units.
        v1 = next(r for r in cont if r["container"] == "v01")
        self.assertEqual((v1["predicted_weight"], v1["predicted_value"]), (3.0 - 6, 11 - 6))
        self.assertEqual(v1["rule"], D.RULES["unloaded"])
        loc = [r for r in reads if r["question"] == "location"]
        self.assertEqual(loc[4]["predicted"]["radius_parent"], 0x2105)
        self.assertEqual(loc[4]["predicted"]["own"], 0x2005)
        self.assertEqual(loc[0]["predicted"]["lcsr_or_parent"], 0x2101)
        self.assertEqual(loc[1]["predicted"]["own_or_previous"], 0x2001)
        for s in steps:
            self.assertLessEqual(len([c for c in s.get("commands", []) if "Inventory" in c]), 1)

    def test_part_b_design(self):
        d = D.make_design()
        self.assertEqual(d["sha256"], cf3_design.design_digest(d))
        names = [b["name"] for b in d["blocks"]]
        self.assertEqual(names, ["diagonal_run", "diagonal_walk", "sneak_run", "sneak_walk"])
        segs = [s for b in d["blocks"] for s in b["segments"]]
        self.assertEqual(len(segs), 112)
        # New points: no diagonal pair CF3 held, no hold time an earlier run used for that key set.
        self.assertNotIn("forward_right", {s["keys_name"] for s in segs})
        old = set(cf3_design.DIAGONAL_HOLDS) | set(cf3_design.SNEAK_HOLDS)
        self.assertFalse({s["seconds"] for s in segs} & old)
        # Every segment moves along bearing 180 or 270 out, the opposite back.
        for s in segs:
            self.assertEqual((s["heading_deg"] + D.OFFSET[s["keys_name"]]) % 360, s["bearing_deg"])
            self.assertIn(s["bearing_deg"], (0, 90, 180, 270))
        st = D.movement_steps(d)
        holds = [s for s in st if "hold" in s]
        self.assertEqual(len(holds), 112 + 6)
        taps = [s["name"] for s in holds if s["seconds"] == D.TAP["press_s"]]
        self.assertEqual(taps, ["caps_on", "caps_off", "sneak_on", "sneak_caps_on", "sneak_caps_off", "sneak_off"])
        self.assertEqual(st[-1], dict(quit=True))
        self.assertEqual(D.describe(INPUTS)["B"]["segments"], 112)

    def test_tolerances_hold_against_frame_quantisation(self):
        for name, r in D.speed_tolerance_simulation(trials=300, frame=0.033, hitch=0.0).items():
            self.assertLessEqual(r["refuted"] + r["inconclusive"], 0.02, name)
        # A two percent offset refutes nearly always.
        for name, r in D.speed_tolerance_simulation(trials=200, truth=1.02).items():
            self.assertGreater(r["refuted"], 0.85, name)

    def test_refusals(self):
        def bad(change):
            d = json.loads(json.dumps(INPUTS))
            change(d)
            with self.assertRaises(ValueError):
                D.steps("A", d, LOG)

        bad(lambda d: d["tour"][4].update(why="lcsr"))                      # a radius cell named an lcsr cell
        bad(lambda d: d["tour"][4]["features"].update(parent_radius=False))
        bad(lambda d: d["tour"][0].update(why="radius"))                    # its parent holds no radius
        bad(lambda d: d["tour"][2]["features"].update(lcsr=True))           # an lcsr cell must lack LCSR
        bad(lambda d: d["tour"][2].update(chain=[0x2003], location=0x2003, features=dict(
            xlcn=True, lcsr=False, depth=1, parent_radius=False)))         # and have a parent
        bad(lambda d: d["tour"][1].update(why="lcsr"))
        bad(lambda d: d["tour"][0].update(flagged=[0x3001]))
        bad(lambda d: [t.update(why="lcsr") for t in d["tour"] if t["why"] == "radius"])
        bad(lambda d: d.update(tour=d["tour"][:7]))
        bad(lambda d: d["containers"][0].update(vendor=True))
        bad(lambda d: d["containers"][0].update(role="x01"))
        bad(lambda d: d["containers"][0].update(persistent=False))
        bad(lambda d: d["containers"][20].update(cell="c99"))
        bad(lambda d: d.update(containers=[c for c in d["containers"] if c["role"] not in ("v07", "v08", "v06")]))
        bad(lambda d: [c.update(fixed=[]) for c in d["containers"]])         # no fixed part above 0
        with self.assertRaises(ValueError):
            D.steps("C", INPUTS, LOG)

    def test_safety_refuses_what_cf4_allowed_and_cf5_does_not(self):
        self.assertTrue(D.safety([dict(commands=["player.aps osp_hits"])], INPUTS))
        self.assertTrue(D.safety([dict(commands=['cgf "osp_probe.DeadRef" "x" "t" "Fallout4.esm" 1'])], INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc OtherCell"])], INPUTS))
        self.assertEqual(D.safety([dict(commands=["ospsnap", "coc Cell3"])], INPUTS), [])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None, windows=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf5.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf5", prepared=prepared, cf5_part=part, probe=pex if part == "A" else None,
                             documents=tmp, output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None,
                             highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", windows), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PREREGISTRATION_SHA256", prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        a = self.plan("A")["experiment"]
        self.assertEqual((a["name"], a["part"], a["design_sha256"]), ("cf5", "A", D.design_digest()))
        self.assertIn("probe", a)
        b = self.plan("B")["experiment"]
        self.assertEqual((b["part"], b["design"]["sha256"]), ("B", D.movement_digest()))
        self.assertNotIn("probe", b)
        self.assertIn("cf5", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "Windows"):
            self.plan("B", windows=False)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("A", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("B", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        self.assertIn(D.movement_digest(), prereg.decode())

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--cf5-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["CF5", "--dry-run"])  # part A needs --probe


def write_run(folder, lines, inputs=INPUTS, success=True):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf5", plugin_installed_sha256="1" * 64,
                experiment=dict(name="cf5", part="A", design_version=D.VERSION, design_sha256=D.design_digest(),
                                inputs=inputs, inputs_sha256="2" * 64, preregistration_sha256="3" * 64, reads=reads,
                                probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(success=success, captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/13/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def part_a_lines(reads, location="radius_parent", standing="units_off", loaded="drawn", off_cell=(), vendor=None):
    out, previous = [], 0
    tour = {t["role"]: t for t in TOUR}
    cs = {c["role"]: c for c in CONTAINERS}
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "where":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "cell":
            ok = r["cell"] not in off_cell
            out.append(f"{t} ask 20 {int(ok)} {r['expect_cell'] if ok else 7}")
        elif q == "location":
            read = P4.predicted_location(location, dict(tour[r["cell"]], chain=r["chain"]), previous)
            out.append(f"{t} ask 20 {int(bool(read))} {read}")
            previous = read
        elif q == "container":
            c = cs[r["container"]]
            reading = loaded if r["loaded"] else (vendor if vendor and r["group"] == "v" else standing)
            listing = [(e["id"], e["count"]) for e in c["fixed"]]
            if reading == "units_off":
                w, v = r["w_fixed_nonzero"] - r["units"], r["v_fixed"] - r["units"]
                listing = []
            elif reading == "entries_off":
                w, v = r["w_fixed_nonzero"] - r["entries"], r["v_fixed"] - r["entries"]
                listing = []
            elif reading == "empty":
                w = sum(e["count"] * e["weight"] for e in c["fixed"] if not e["zero"])
                v = r["v_fixed"]
            else:  # drawn: two of the first leaf and one of the second (weight 0.5, zero class); "all" weighs it
                listing += [(0x601, 2), (0x602, 1)]
                w = r["w_fixed_nonzero"] + 2.0 + (0.5 if reading == "all" else 0.0)
                v = r["v_fixed"] + 13
            if r["loaded"]:
                out.append(f"{t} found {r['expect_ref']} 1.0 2.0 3.0")
            text = f"{len(listing)} " + " ".join(f"{i} {k}" for i, k in listing) if listing else "-1"
            out.append(f"{t} inventory 0 {w:.6f} {v}.000000 {text}")
    return out


class AnalysisATests(unittest.TestCase):
    def analyse(self, lines):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), lines)
            a = analyze_cf5.analyse(tmp)
            self.assertTrue((Path(tmp)/"analysis-cf5.json").is_file())
            return a["verdicts"]

    def test_a_game_that_follows_the_rules_confirms_all_three(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = self.analyse(part_a_lines(reads))
        self.assertEqual(a["current_location"]["verdict"], "confirmed")
        self.assertEqual(a["current_location"]["fails"]["own"], ["c05"])
        self.assertEqual(a["current_location"]["fails"]["own_or_previous"], ["c02", "c04", "c05", "c06"])
        self.assertEqual(len(a["current_location"]["fails"]["lcsr_or_parent"]), 7)
        self.assertEqual(a["containers_standing"]["verdict"], "confirmed")
        self.assertEqual(a["containers_standing"]["judged_by_group"], dict(u=8, v=8))
        self.assertEqual(a["containers_loaded"]["verdict"], "confirmed")
        # Empty listings read 0 and 0 (or the fixed part) and still agree.
        b = self.analyse(part_a_lines(reads, loaded="empty"))
        self.assertEqual(b["containers_loaded"]["verdict"], "inconclusive")  # nothing listed: not told apart
        self.assertEqual(b["containers_loaded"]["disagree"], [])

    def test_refutations(self):
        _, reads = D.steps("A", INPUTS, LOG)
        self.assertEqual(self.analyse(part_a_lines(reads, location="own"))["current_location"]["verdict"], "refuted")
        self.assertEqual(self.analyse(part_a_lines(reads, location="own_or_previous"))["current_location"]["verdict"],
                         "refuted")
        a = self.analyse(part_a_lines(reads, vendor="entries_off"))["containers_standing"]
        self.assertEqual(a["verdict"], "refuted")
        self.assertEqual(a["disagree"]["u"], [])
        self.assertEqual(self.analyse(part_a_lines(reads, standing="drawn"))["containers_standing"]["verdict"], "refuted")
        self.assertEqual(self.analyse(part_a_lines(reads, loaded="all"))["containers_loaded"]["verdict"], "refuted")
        self.assertEqual(self.analyse(part_a_lines(reads, loaded="units_off"))["containers_loaded"]["verdict"], "refuted")

    def test_the_radius_cell_is_needed(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = self.analyse(part_a_lines(reads, off_cell=["c05"]))["current_location"]
        self.assertEqual((a["judged"], a["radius_cells_judged"], a["verdict"]), (9, 0, "inconclusive"))
        a = self.analyse(part_a_lines(reads, off_cell=["c01", "c03", "c07"]))["current_location"]
        self.assertEqual(a["verdict"], "inconclusive")
        self.assertEqual(self.analyse([])["current_location"]["verdict"], "inconclusive")


class SneakingGame(SimulatedGame):
    """CF3's simulated game with every key pair CF5 holds and the camera 40 units lower while sneaking."""
    OFFSETS = dict(SimulatedGame.OFFSETS)
    OFFSETS.update({(D.W, D.A): 315, (D.S, D.D): 135, (D.S, D.A): 225})

    def __init__(self, sneak_eye=80.48597, sneak_takes=True, **kw):
        super().__init__(**kw)
        self.sneak_eye, self.sneak_takes = sneak_eye, sneak_takes

    def hold(self, codes, seconds):
        if codes == [D.LEFT_CTRL] and not self.sneak_takes:
            self.sleep(seconds)
            return dict(down_ns=self.now, up_ns=self.now, held_s=seconds)
        return super().hold(codes, seconds)

    @property
    def eye(self):
        return self.sneak_eye if self.sneaking else 120.48594

    @eye.setter
    def eye(self, value):
        pass


class SimulatedRunTests(Fake):
    def run_cf5(self, root, model):
        game_dir = root/"game"; game_dir.mkdir()
        (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
        docs = root/"Documents"; (docs/"TestSaves").mkdir(parents=True)
        (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        args = mock.Mock(game_dir=game_dir, documents=docs, experiment="CF5", cf5_part="B", probe=None,
                         prepared=root/"prepared", output=root/"runs", console_keycode=win.CONSOLE, start_timeout=1,
                         snapshot_timeout=1, run_timeout=300, saves_dir=None, input_source=None, difficulty=None,
                         settings_list=None, load_by_startup_command=False, settle_seconds=0,
                         console_keycode_scan=None)
        prereg = hashlib.sha256((harness.ROOT/D.PREREGISTRATION).read_bytes()).hexdigest()
        with mock.patch.object(D, "PREREGISTRATION_SHA256", prereg):
            plan = harness.prepare_plan(args)
        plan["plugin_matches"] = True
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
                    model.paused_at = model.now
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
            if "ospsnap" in batch:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")
            if "ospnodes" in batch:
                kind = "scene" if control[1].startswith("nodes2=") else "nodes"
                counters[kind] += 1
                point = (model.x, model.y, 0.0)
                cam = dict(complete=True, state_id=0, world_fov_raw=scalar(80), first_person_fov_raw=scalar(80),
                           camera=dict(world=transform(point[0], point[1], point[2] + model.eye),
                                       frustum_left_right_top_bottom_near_far=[scalar(v) for v in
                                                                               (-1, 1, 1, -1, 15, 12000)]))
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
        self.assertFalse(model.caps_os)
        self.last_run = run
        return analyze_cf5.analyse(run)

    def test_a_game_that_follows_the_rules_confirms_both(self):
        with tempfile.TemporaryDirectory() as directory:
            a = self.run_cf5(Path(directory), SneakingGame())
            v = a["verdicts"]
            self.assertEqual(v["diagonal"]["verdict"], "confirmed", v["diagonal"])
            self.assertEqual(v["sneak"]["verdict"], "confirmed", v["sneak"])
            self.assertEqual(v["sneak"]["eye"]["judged"], 3)
            self.assertAlmostEqual(v["sneak"]["run"]["pooled_speed"], 205.0, places=6)
            self.assertAlmostEqual(v["diagonal"]["walk"]["pooled_speed"], cf3_design.PREDICTED["walk"], places=6)

    def test_added_diagonal_and_wrong_sneak_words_refute(self):
        with tempfile.TemporaryDirectory() as directory:
            v = self.run_cf5(Path(directory), SneakingGame(diagonal=math.sqrt(2.0)))["verdicts"]
            self.assertEqual(v["diagonal"]["verdict"], "refuted")
        with tempfile.TemporaryDirectory() as directory:
            v = self.run_cf5(Path(directory), SneakingGame(sneak=(205.0, 92.55)))["verdicts"]
            self.assertEqual(v["sneak"]["walk"]["verdict"], "refuted")
            self.assertEqual(v["sneak"]["verdict"], "refuted")
        with tempfile.TemporaryDirectory() as directory:
            v = self.run_cf5(Path(directory), SneakingGame(sneak_eye=81.0))["verdicts"]
            self.assertEqual(v["sneak"]["eye"]["verdict"], "refuted")

    def test_a_sneak_tap_that_does_not_take_leaves_sneaking_inconclusive(self):
        with tempfile.TemporaryDirectory() as directory:
            v = self.run_cf5(Path(directory), SneakingGame(sneak_takes=False))["verdicts"]
            self.assertEqual(v["sneak"]["verdict"], "inconclusive")
            self.assertEqual(v["diagonal"]["verdict"], "confirmed")

    def test_the_summary_of_both_parts_passes_the_check(self):
        with tempfile.TemporaryDirectory() as directory, tempfile.TemporaryDirectory() as a:
            self.run_cf5(Path(directory), SneakingGame())
            _, reads = D.steps("A", INPUTS, LOG)
            write_run(Path(a), part_a_lines(reads, location="own"))
            analyze_cf5.analyse(a)
            s = harness_result.build_cf5([Path(a), self.last_run], "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(s["verdicts"][D.RULES["location"]], "refuted")
            self.assertEqual(s["verdicts"][D.RULES["sneak"]], "confirmed")
            self.assertEqual(s["models"]["A"]["rules"]["current_location"]["fails"]["radius_parent"], ["c05"])
            self.assertEqual(s["models"]["B"]["segments_accepted"], 112)
            with self.assertRaises(ValueError):
                harness_result.build_cf5([Path(a), Path(a)], "windows", "0123abc", "2026-12-13")


if __name__ == "__main__":
    unittest.main()
