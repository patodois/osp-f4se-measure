# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF19 (docs/cf19.md): the design's commands and safety, the box geometry, the early checks, the input checks, the
plan's pins, the declaration, and the analysis of synthetic probe logs answering as the engine's model predicts or not.
Synthetic records only."""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf19_design as D
import analyze_cf19
import batch_registry
import experiment_core
import run_experiment as harness

LOG = "osp_" + "1" * 32
F, C, N = "Fallout4.esm", "DLCCoast.esm", "DLCNukaWorld.esm"
PLUGINS = {F: 0, C: 3, N: 6}


def quest(role, n, stages, start_game, plugin=F, startup=(), **more):
    return dict(role=role, plugin=plugin, id=0x700 + n, stages=list(stages), startup=list(startup),
                start_game=start_game, **more)


def ref(role, n, plugin=F, pos=(0.0, 0.0, 0.0), **more):
    return dict(role=role, plugin=plugin, ref=0x1000 + n, pos=list(pos), persistent=True, **more)


def alias(role, n, start, fnam=0, grp="sg", plugin=C):
    return dict(role=role, plugin=plugin, quest=0x800 + n, alias=n % 9, fnam=fnam, grp=grp,
                predict=[plugin, 0x2000 + n], start=start)


def find(box, kind, others=(), slack=D.CAPSULE + D.POS_TOL):
    """A point of the kind with the most room (a grid about the box)."""
    best = None
    for a in range(-1500, 1501, 25):
        for b in range(-1500, 1501, 25):
            p = [box["pos"][0] + a, box["pos"][1] + b, box["pos"][2]]
            if not D.point_holds(box, kind, p, slack):
                continue
            room = min(min(abs(D.margin(box, k, p[:2])) for k in ("rule", "unrot", "neg")),
                       *[-max(D.margin(o, k, p[:2]) for k in ("rule", "unrot", "neg")) for o in others] or [1e9])
            if room > slack and (best is None or room > best[0]):
                best = (room, p)
    return best[1]


def boxes():
    b0 = dict(role="b0", plugin=F, ref=0x3000, pos=[0.0, 0.0, 100.0], rot=[0.0, 0.0, 0.5], half=[800.0, 600.0, 300.0],
              scale=1.0, quest="qa", stage=2, turnoff=20, persistent=True)
    b1 = dict(role="b1", plugin=F, ref=0x3001, pos=[4000.0, 0.0, 100.0], rot=[0.0, 0.0, 3.5], half=[400.0, 350.0, 70.0],
              scale=1.0, quest="qa", stage=3, turnoff=20, persistent=True)
    b2 = dict(role="b2", plugin=C, ref=0x3002, pos=[30000.0, 30000.0, 900.0], rot=[0.0, 0.0, 5.1],
              half=[1000.0, 850.0, 500.0], scale=1.0, quest="qb", stage=10, turnoff=255, persistent=True)
    return b0, b1, b2


def inputs():
    b0, b1, b2 = boxes()
    pts0 = [dict(box="b0", kind=k, xyz=find(b0, k, [b1]), order="xyz") for k in ("no-unrot", "no-neg", "fire")]
    pts0.append(dict(box="b1", kind="center", xyz=list(b1["pos"]), order="xyz"))
    pts1 = [dict(box="b2", kind=k, xyz=find(b2, k), order="xyz") for k in ("no-unrot", "no-neg", "fire")]
    L = [[F, 0x90], [C, 0x91], [C, 0x92], [F, 0x93], [F, 0x94]]
    moves = [dict(role=f"m{n}", target=ref(f"t{n}", 90 + n, pos=(5000.0 * n, 0.0, 0.0)), location=L[n],
                  points=[pts0, pts1, [], [], []][n]) for n in range(5)]
    recv = [quest("r0", 10, [100, 200], 1, stage=200, setup=100, move=3, edge="enter", location=L[3],
                  receiver="quest", alias=None),
            quest("r1", 11, [10, 20], 1, stage=20, setup=10, move=3, edge="enter", location=L[3], receiver="quest",
                  alias=None),
            quest("r2", 12, [150, 200], 1, C, stage=200, setup=150, move=2, edge="leave", location=L[1],
                  receiver="alias", alias=8),
            quest("r3", 13, [150, 220], 1, C, stage=220, setup=150, move=2, edge="leave", location=L[1],
                  receiver="alias", alias=3),
            quest("r4", 14, [500, 600], 1, C, stage=600, setup=500, move=3, edge="leave", location=L[2],
                  receiver="quest", alias=None),
            quest("r5", 15, [400, 450], 1, C, stage=450, setup=400, move=3, edge="leave", location=L[2],
                  receiver="quest", alias=None)]
    absent = []
    for n in range(12):
        running = n >= 8
        q = quest(f"a{n}", 20 + n, [0, 10], int(running), startup=[10] if n in (4, 5) else [], kind=
                  "running" if running else "stopped", stage=5, via="script" if n % 2 else "console",
                  event=int(n in (2, 3, 6, 7)))
        absent.append(q)
    parents = [ref("p0", 40, C, start=1), ref("p1", 41, C, start=1)]
    children = [ref(f"c{n}", 50 + n, C, parent=f"p{n % 2}", bits=0, own=1, start=1) for n in range(7)]
    acsr = [alias(f"x{n}", n, ["on", "on-chain", "off-own"][n % 3], fnam=0x80 if n % 3 == 2 else 0)
            for n in range(13)]
    one = [alias(f"o{n}", 20 + n, ["on", "on-chain", "off-own"][n % 3], fnam=0x80 if n % 3 == 2 else 0,
                 grp="safe" if n >= 13 else "sg", plugin=F) for n in range(15)]
    sep = [alias("s0", 40, "off-chain", plugin=F), alias("s1", 41, "off-chain", 0x80, plugin=F)]
    coll = [dict(role="k0", plugin=N, quest=0x900, alias=0, fnam=0, grp="sg",
                 predict_members=[[N, 0x2100], [N, 0x2101]])]
    starts = [dict(role=f"st{n}", plugin=F, quest=0x800 + 20 + n, first=(20 + n) % 9, count=1) for n in (13, 14)]
    return dict(plugins=PLUGINS, health="Health", health_av=0x2D4,
                known=dict(quest=quest("kq", 0, [0, 10], 1, stage=10)), absent=absent,
                xesp=dict(parents=parents, children=children),
                aliases=dict(acsr=acsr, one_row=one, separation=sep, collection=coll), starts=starts,
                receivers=recv, trigger_quests=[quest("qa", 60, [0, 2, 3, 20], 0), quest("qb", 61, [3, 10], 1, C)],
                boxes=[b0, b1, b2], moves=moves)


INPUTS = inputs()


def copy():
    return json.loads(json.dumps(INPUTS))


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf19", experiment=dict(name="cf19", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines, inputs=INPUTS):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines, inputs)
        return analyze_cf19.analyse(tmp)


def reftext(form, disabled=0):
    return f"{form} 7 0 {disabled} 1 0.0 0.0 0.0"


def model_lines(flip=(), fail_gate=(), absent_off=(), stray=0.0, inputs=INPUTS, drop=()):
    """The engine's model on the synthetic records: every gate holds and every judged item has its predicted value.
    flip: cases whose judged items read otherwise; fail_gate: cases whose gate items read otherwise; absent_off:
    absent cases whose quest reads not running after the set; stray: how far the player's read xy lies from each
    point; drop: tags left unanswered."""
    _, reads = D.steps("A", inputs, LOG)
    out = []
    for r in reads:
        t, f = r["tag"], r["function"]
        if t in drop:
            continue
        v = dict(running=1, stage=0, done=0, disabled=0, form=0)
        for g in r.get("gate", []):
            bad = g["case"] in fail_gate
            if g["op"] == "eq":
                v[g["item"]] = g["value"] if not bad else (1 - g["value"] if g["item"] in ("done", "running", "disabled")
                                                         else g["value"] + 1)
            elif g["op"] == "ne":
                v[g["item"]] = g["value"] + 1 if not bad else g["value"]
            elif g["op"] == "lt":
                v[g["item"]] = 0 if not bad else g["value"]
        for j in r.get("judge", []):
            v[j["item"]] = j["value"] if j["case"] not in flip else (1 - j["value"] if j["item"] in ("done", "disabled")
                                                                    else j["value"] + 1)
        if r.get("absent") and r.get("side") == "after":
            v.update(running=0 if r["absent"] in absent_off else 1, done=0)
        if r.get("known") or r.get("question") == "known":
            v.update(running=1, stage=10, done=1)
        if f == "QuestState":
            out.append(f"{t} queststate {v['running']} {v['stage']} {v['done']}")
        elif f == "Running":
            out.append(f"{t} running 1")
        elif f == "Stage":
            out.append(f"{t} stage 10")
        elif f == "StageDone":
            out.append(f"{t} stagedone 1")
        elif f == "RefInfo":
            out.append(f"{t} ref {reftext(r['expect_ref'], v['disabled'])}")
        elif f == "AliasRef":
            form = v["form"] or r.get("expect") or 0
            out.append(f"{t} aliasref {v['running']} 0 {reftext(form)}")
        elif f == "AliasCollection":
            out.append(f"{t} collection 1 0 {len(r['expect'])}")
            out += [f"{t} member {n} {reftext(m)}" for n, m in enumerate(r["expect"])]
            out.append(f"{t} collectionend")
        elif f == "Ask":
            out.append(f"{t} ask 20 1 {r['expect']}")
        elif f == "Player":
            x, y, z = r.get("point") or [0.0, 0.0, 0.0]
            if r["phase"] != "start" and not r.get("point"):
                x = 9000.0
            away = 100.0 if f"box:{r.get('box')}:{r.get('kind')}" in fail_gate else 0.0
            out.append(f"{t} player {x + stray + away} {y} {z} 0 0 0 1")
        elif f == "StageSet":
            out.append(f"{t} stagecall 5")
            out.append(f"{t} stageset 0 0 0 1 0 0 1 12.5")
        elif f == "StartQuest":
            out.append(f"{t} start 0 -1 1 1 0")
        elif f == "Values":
            out.append(f"{t} values 100000 100000 1")
        else:
            raise AssertionError(f)
    return out


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(steps[-1], {"quit": True})
        self.assertFalse(D.safety(steps, "A", INPUTS))
        self.assertEqual({r["function"] for r in reads},
                         {"Player", "Running", "Stage", "StageDone", "QuestState", "StartQuest", "AliasRef",
                          "AliasCollection", "StageSet", "RefInfo", "Ask", "Values"})
        self.assertEqual(sum(c.startswith("player.moveto") for c in commands), 5)
        self.assertIn(f"player.setav Health {D.CELL_HEALTH}", commands)
        for c in commands:
            experiment_core.validate_command(c)
        harness.check_early_steps(steps)
        script = [r for r in reads if r["function"] == "StageSet"]
        console = [c for c in commands if c.startswith("setstage")]
        self.assertEqual(len(script), 6)
        self.assertEqual(len(console), 6 + len(INPUTS["receivers"]))

    def test_the_early_checks(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        tag = {r["tag"]: r for r in reads}
        answered = [s["assert_answered"] for s in steps if "assert_answered" in s]
        moved = [s["assert_moved"] for s in steps if "assert_moved" in s]
        # version 2: the known case, then the player's position after each move but the first (a reloaded save
        # loses the probe's log, so it goes unanswered and the run stops)
        self.assertEqual(len(answered), 1 + D.MOVES - 1)
        self.assertEqual({tag[t]["function"] for t in answered[0]["tags"]},
                         {"Player", "Running", "Stage", "StageDone", "QuestState"})
        self.assertEqual([[tag[t]["phase"] for t in a["tags"]] for a in answered[1:]],
                         [[f"m{n}"] for n in range(1, D.MOVES)])
        vitals = [r for r in reads if r["function"] == "Values"]
        self.assertEqual({r["phase"] for r in vitals}, {f"m{n}" for n in range(D.MOVES)} | {"end"})
        self.assertEqual(len(moved), 1)
        self.assertEqual(tag[moved[0]["start"]]["phase"], "start")
        self.assertEqual(tag[moved[0]["tag"]]["phase"], "m0")
        k = next(n for n, s in enumerate(steps) if "assert_moved" in s)
        self.assertTrue(any(s.get("tag") == "load-m0" for s in steps[:k]))

    def test_geometry(self):
        b0 = INPUTS["boxes"][0]
        # the engine's turn: the box's local x axis lies along (cos t, -sin t)
        t = b0["rot"][2]
        along = [b0["pos"][0] + 790 * math.cos(t), b0["pos"][1] - 790 * math.sin(t)]
        self.assertGreater(D.margin(b0, "rule", along), 0)
        self.assertLess(D.margin(b0, "neg", along), 0)
        for m in INPUTS["moves"]:
            for p in m["points"]:
                box = next(b for b in INPUTS["boxes"] if b["role"] == p["box"])
                self.assertTrue(D.point_holds(box, p["kind"], p["xyz"], D.CAPSULE + D.POS_TOL))

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        for c in ('cgf "osp_probe.StageSet" "%s" "k1" "Fallout4.esm" 1824 10' % LOG,
                  'cgf "osp_probe.StartQuest" "%s" "k1" "Fallout4.esm" 2069 1 6 1' % LOG,
                  'cgf "osp_probe.Kill" "%s" "k1" "Fallout4.esm" 9999' % LOG,
                  'cgf "osp_probe.Ask" "%s" "k1" "player" "Fallout4.esm" 0 "faction" 5' % LOG,
                  'cgf "osp_probe.Values" "%s" "k1" "player" 0 "Fallout4.esm" 1000' % LOG,
                  "player.moveto 00001234", "setstage 00000714 10", "player.setpos x 1.00", "00001040.kill",
                  "player.setav Health 5000"):
            bad = json.loads(json.dumps(steps))
            bad[0]["commands"] = [c]
            self.assertTrue(D.safety(bad, "A", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda i: i["absent"][0].update(stage=10),
                       lambda i: i["absent"][0].update(kind="running"),
                       lambda i: i.update(absent=i["absent"][8:]),
                       lambda i: i["xesp"]["children"][0].update(bits=1),
                       lambda i: i["aliases"]["acsr"][0].update(start="off-chain"),
                       lambda i: i["aliases"]["one_row"][0].update(start="off-own", fnam=0),
                       lambda i: i.update(starts=i["starts"][:1]),
                       lambda i: i["receivers"][0].update(move=2),
                       lambda i: i["receivers"][2].update(edge="enter"),
                       lambda i: i["receivers"][0].update(setup=300),
                       lambda i: i.update(receivers=i["receivers"][:5]),
                       lambda i: i["boxes"][0].update(rot=[0.1, 0.0, 0.5]),
                       lambda i: i["moves"][0]["points"][0].update(kind="fire"),
                       lambda i: i["moves"][0]["points"][2].update(xyz=[i["moves"][0]["points"][2]["xyz"][0],
                                                                        i["moves"][0]["points"][2]["xyz"][1], 900.0]),
                       lambda i: i["moves"][0]["points"][3].update(xyz=[4000.0, -2200.0, 100.0]),
                       lambda i: i["moves"][0]["points"][0].update(order="xxz"),
                       lambda i: i.update(moves=i["moves"][:4]),
                       lambda i: i["absent"][0].update(event=2),
                       lambda i: [q.update(event=0) for q in i["absent"]],
                       lambda i: i["xesp"]["children"][1].update(role="c0"),
                       lambda i: i["plugins"].update({F: 1}),
                       lambda i: i.update(health_av=1)):
            i = copy()
            change(i)
            with self.assertRaises(ValueError):
                D.check_inputs(i)
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_a_point_near_another_unfired_box_is_refused(self):
        i = copy()
        b1 = i["boxes"][1]
        i["boxes"][0]["pos"] = [b1["pos"][0] - 900.0, b1["pos"][1], 100.0]
        with self.assertRaises(ValueError):
            D.check_inputs(i)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertLessEqual(d["expected_minutes"], 35)
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["timeout_seconds"], 60 * (d["budget_minutes"] + 4))
        self.assertEqual(d["cases"], dict(absent=12, added=13, agree=21, box=6, location=6, one_row=15))


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None, experiment="cf19"):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf19.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment=experiment, prepared=prepared, part="A", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PREREGISTRATION_SHA256", prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        p = self.plan()
        e = p["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf19", "A", D.design_digest()))
        self.assertIn("cf19", harness.PROBE_EXPERIMENTS)
        self.assertIn("cf19", harness.LEVEL_ONE_EXPERIMENTS)
        self.assertTrue(any("assert_moved" in s for s in p["steps"]))

    def test_pins(self):
        with self.assertRaises(ValueError):
            self.plan(inputs_sha="1" * 64)
        with self.assertRaises(ValueError):
            self.plan(prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        text = prereg.decode()
        self.assertIn(D.INPUTS_SHA256, text)
        self.assertIn(D.design_digest(), text)
        for rule in list(D.RULES.values()) + list(D.DROPPED):
            self.assertIn(rule, text)
        self.assertNotIn(chr(0x2014), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf19"]
        self.assertEqual((b.label, b.parts, b.design), ("CF19", ("A",), "cf19_design"))
        self.assertIn("--part A", b.run_line)

    def test_a_reloaded_run_is_published_failed(self):
        import batches.cf19 as decl
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            write_run(run, model_lines())
            analyze_cf19.analyse(run)
            plan = json.loads((run/"plan.json").read_text())
            plan["experiment"].update(design_sha256=D.design_digest(), probe=dict(log=LOG, pex_sha256="0" * 64))
            plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
            (run/"plan.json").write_text(json.dumps(plan))
            (run/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            (run/"result.json").write_text(json.dumps(dict(success=False, failure="the game loaded a save during the "
                                                                                  "run (index 3)")))
            out = decl.build_result([run], "windows", "0" * 7, "2026-12-13")
            self.assertFalse(out["accepted_measurement"])
            self.assertEqual(set(out["verdicts"].values()), {"not judged (a failed run)"})
            self.assertIn("rules_if_judged", out["models"]["A"])
            self.assertTrue(out["status"].startswith("a failed run, not judged"))
            (run/"result.json").write_text(json.dumps(dict(success=False, failure="timeout")))
            with self.assertRaises(ValueError):
                decl.build_result([run], "windows", "0" * 7, "2026-12-13")


class AnalysisTests(unittest.TestCase):
    def verdicts(self, a):
        return {k: v["verdict"] for k, v in a["verdicts"].items()}

    def test_the_model_confirms(self):
        a = analyse(model_lines())
        self.assertEqual(set(self.verdicts(a).values()), {"confirmed"}, a["verdicts"])
        v = a["verdicts"]
        self.assertEqual({k: v[r]["judged"] for k, r in D.RULES.items()},
                         dict(box=6, absent=12, location=6, agree=21, added=13, one_row=15))
        rep = a["reported"]
        self.assertTrue(rep["queststate_known"]["agrees"])
        self.assertEqual(rep["stageset_answer"], {"stopped set 1": 4, "running set 1": 2})
        self.assertEqual(len(rep["separation"]), 2)
        self.assertTrue(rep["collection"]["equal"])
        self.assertEqual(rep["box_control"]["done"], 1)
        self.assertEqual(len(rep["starts"]), 2)
        # version 2: the stopped quests by event and route; the player's health and radiation at every place
        self.assertEqual(rep["absent_event_route"],
                         {f"event {e} {v}": dict(judged=2, agree=2, running_after=2)
                          for e in (0, 1) for v in ("console", "script")})
        self.assertEqual(set(rep["vitals"]), {f"m{n}" for n in range(D.MOVES)} | {"end"})
        self.assertEqual(rep["vitals"]["m3"]["health"], dict(value=100000.0, base=100000.0, pct=1.0))

    def test_an_event_cell_is_reported_apart(self):
        a = analyse(model_lines(absent_off={"absent:a2"}))
        cells = a["reported"]["absent_event_route"]
        self.assertEqual(cells["event 1 console"], dict(judged=2, agree=1, running_after=1))
        self.assertEqual(cells["event 0 console"]["agree"], 2)

    def test_disagreements_refute(self):
        a = analyse(model_lines(flip=("box:b0:fire", "box:b2:no-neg", "location:r0", "location:r4",
                                      "agree:c0:enable", "agree:c3:back", "added:x0", "added:x5",
                                      "one_row:o1", "one_row:o2"), absent_off=("absent:a0", "absent:a9")))
        self.assertEqual(set(self.verdicts(a).values()), {"refuted"})

    def test_one_disagreement_is_inconclusive(self):
        a = analyse(model_lines(flip=("box:b2:fire",)))
        self.assertEqual(a["verdicts"][D.RULES["box"]]["verdict"], "inconclusive")

    def test_a_control_that_did_not_fire_judges_no_box(self):
        a = analyse(model_lines(fail_gate=("box:b0:no-unrot",)))
        self.assertEqual(a["verdicts"][D.RULES["box"]]["judged"], 5)
        _, reads = D.steps("A", INPUTS, LOG)
        ctl = next(r["tag"] for r in reads if r.get("control"))
        a = analyse([l.replace(" queststate 1 0 1", " queststate 1 0 0") if l.startswith(ctl + " ") else l
                     for l in model_lines()])
        self.assertEqual(a["verdicts"][D.RULES["box"]]["judged"], 0)

    def test_a_player_away_from_the_point_is_not_judged(self):
        a = analyse(model_lines(stray=2 * D.POS_TOL))
        self.assertEqual(a["verdicts"][D.RULES["box"]]["judged"], 0)

    def test_a_receiver_not_set_up_is_not_judged(self):
        a = analyse(model_lines(fail_gate=("location:r2", "location:r3")))
        self.assertEqual(a["verdicts"][D.RULES["location"]]["judged"], 4)
        self.assertEqual(a["verdicts"][D.RULES["location"]]["verdict"], "inconclusive")

    def test_an_alias_of_a_stopped_quest_is_not_judged(self):
        a = analyse(model_lines(fail_gate=("one_row:o13", "one_row:o14")))
        self.assertEqual(a["verdicts"][D.RULES["one_row"]]["judged"], 13)

    def test_without_the_known_case_no_quest_state_is_judged(self):
        _, reads = D.steps("A", INPUTS, LOG)
        k = next(r["tag"] for r in reads if r.get("known"))
        a = analyse(model_lines(drop=(k,)))
        self.assertFalse(a["reported"]["trusted_queststate"])
        for key in ("box", "absent", "location"):
            self.assertEqual(a["verdicts"][D.RULES[key]]["judged"], 0)
        self.assertEqual(a["verdicts"][D.RULES["agree"]]["judged"], 21)

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            a = analyze_cf19.analyse(tmp)
        self.assertIsNone(a["probe_log"])


if __name__ == "__main__":
    unittest.main()
