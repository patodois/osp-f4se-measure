# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF16 (docs/cf16.md): the design's commands and safety, the input checks, the plan's pins, the declaration, and the
analysis of synthetic probe logs answering as the engine's model predicts or not. Synthetic records only."""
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
import cf16_design as D
import analyze_cf16
import batch_registry
import experiment_core
import run_experiment as harness

LOG = "osp_" + "1" * 32
F, R, C, N = "Fallout4.esm", "DLCRobot.esm", "DLCCoast.esm", "DLCNukaWorld.esm"
PLUGINS = {F: 0, R: 1, C: 3, N: 6}


def ref(role, n, plugin=F, pos=(0.0, 0.0, 0.0), **more):
    return dict(role=role, plugin=plugin, ref=0x2000 + n, pos=list(pos), cell=f"{plugin}:1", persistent=True, **more)


def quest(role, n, stages, start_game, plugin=F, startup=(), **more):
    return dict(role=role, plugin=plugin, id=0x3000 + n, stages=list(stages), startup=list(startup),
                start_game=start_game, **more)


def inputs():
    parents = [ref("p0", 1, N, start=1, rule="agree"), ref("p1", 2, start=1, rule="agree"),
               ref("p2", 3, start=1, rule="bit1"), ref("p3", 4, C, start=0, rule="bit1")]
    children = [ref(f"c{k}", 10 + k, N, parent="p0", bits=0, own=1, start=1, rule="agree") for k in range(4)]
    children += [ref("c4", 20, parent="p1", bits=0, own=1, start=1, rule="agree")]
    children += [ref("c5", 21, parent="p2", bits=2, own=0, start=1, rule="bit1"),
                 ref("c6", 22, parent="p2", bits=0, own=0, start=1, rule="bit1"),
                 ref("c7", 23, C, parent="p3", bits=3, own=1, start=1, rule="bit1"),
                 ref("c8", 24, C, parent="p3", bits=2, own=0, start=0, rule="bit1")]
    quests = [quest("qh0", 1, [10, 20, 30], 1, kind="highest", high=30, low=20),
              quest("qh1", 2, [0, 10, 20], 1, kind="highest", high=20, low=10),
              quest("qh2", 3, [10, 20, 30, 40], 1, kind="highest", high=40, low=30),
              quest("qs0", 4, [0, 10, 50], 0, startup=[0], kind="start", stage=10),
              quest("qs1", 5, [10], 0, startup=[10], kind="start", stage=10),
              quest("qs2", 6, [10, 255], 0, startup=[10], kind="start", stage=10,
                    objectives=dict(before=[[10, 0, 0]], after=[[10, 1, 0]])),
              quest("qa0", 7, [0], 0, kind="absent", stage=5, expect_running=0),
              quest("qa1", 8, [10, 255], 0, startup=[10], kind="absent", stage=50, expect_running=0),
              quest("qa2", 9, [0, 100], 1, kind="absent", stage=50, expect_running=1),
              quest("qa3", 10, [10, 100], 1, kind="absent", stage=50, expect_running=1),
              quest("qo0", 11, [100, 200, 300], 1, kind="objectives",
                    sets=[dict(stage=100, after=[[100, 1, 0], [200, 0, 0]]),
                          dict(stage=200, after=[[100, 1, 1], [200, 1, 0]])],
                    before=[[100, 0, 0], [200, 0, 0]], unset=300)]
    trig = [ref(f"t{k}", 40 + k, C, pos=(1000.0 * k, 500.0, 100.0), rot_z=0.5, half=[128.0, 256.0, 100.0],
                quest=quest(f"qt{k}", 40 + k, [100, 200], 0, C, stage=100)) for k in range(3)]
    return dict(plugins=PLUGINS, scratch=dict(plugin=F, id=0x900, edid="gScratch"), health="Health", health_av=0x2D4,
                start=dict(cell=0x77),
                known=dict(quest=quest("kq", 0, [0, 10], 1, stage=10), a=ref("ka", 50, pos=(0, 0, 0)),
                           b=ref("kb", 51, R, pos=(300, 400, 0))),
                partial=[quest("pa", 20, [80], 1, winner=R, stage=80), quest("pb", 21, [], 1, winner=N, stage=0)],
                dlc=[ref("da", 60, R), ref("db", 61, N)],
                xesp=dict(parents=parents, children=children),
                hide=[ref("h0", 70), ref("h1", 71), ref("h2", 72)],
                quests=quests,
                distance=dict(refs=[ref("r0", 80, pos=(10, 0, 0)), ref("r1", 81, pos=(0, 20, 256)),
                                    ref("r2", 82, R, pos=(-300, 0, 0))],
                              pick=ref("ra", 83, R, pos=(100, 100, 0)), pick_to=["r1", "player"], pick_quests=["qh1"]),
                far=dict(target=ref("ft", 90, C), cell=[C, 0x91], location=[C, 0x92], parent=ref("fp", 93, C),
                         triggers=trig, inside=["t0", "t1"],
                         quest=quest("fl", 94, [10, 20], 1, C, startup=[10], prereq=10, stage=20)),
                den=dict(target=ref("dt", 95), cell=[F, 0x96], location=[F, 0x97], hidden=ref("dh", 98)))


INPUTS = inputs()


def copy():
    return json.loads(json.dumps(INPUTS))


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf16", experiment=dict(name="cf16", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines, inputs=INPUTS):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines, inputs)
        return analyze_cf16.analyse(tmp)


def model_lines(flip=(), fail_gate=(), absent_change=(), sentinel=(), away=(), inputs=INPUTS):
    """The engine's model on the synthetic records: every gate holds and every judged item has its predicted value.
    flip: cases whose judged items read otherwise; fail_gate: cases whose gate items read otherwise; absent_change:
    absent cases whose quest starts; sentinel: console reads left at the sentinel; away: triggers the player is read
    outside of when the design placed it inside."""
    _, reads = D.steps("A", inputs, LOG)
    i = inputs
    trig = {t["role"]: t for t in i["far"]["triggers"]}
    natives, out = {}, []
    cells = dict(start=i["start"]["cell"], far=D.load_order_id(i, *i["far"]["cell"]),
                 den=D.load_order_id(i, *i["den"]["cell"]))
    for r in reads:
        t, f = r["tag"], r["function"]
        v = dict(running=1, stage=0, done=0, value=0, disabled=0, loaded=1, **{"in": 1})
        for g in r.get("gate", []):
            if g["op"] == "eq" and g["value"] != "expect":
                v[g["item"]] = g["value"]
            elif g["op"] == "lt":
                v["stage"] = 0
        for g in r.get("gate", []):
            if g["case"] in fail_gate and g["op"] == "eq" and g["value"] != "expect":
                v[g["item"]] = 1 - g["value"]
            elif g["case"] in fail_gate and g["op"] == "lt":
                v["stage"] = g["value"]
        for j in r.get("judge", []):
            v[j["item"]] = j["value"] if j["case"] not in flip else j["value"] + 1
        if r.get("absent") and r["side"] == "after" and r["absent"] in absent_change:
            v.update(running=1, stage=r["stage"], done=1)
        if r.get("absent"):
            q = next(q for q in i["quests"] if q["role"] == r["quest"])
            v["running"] = q["start_game"] if not (r["side"] == "after" and r["absent"] in absent_change) else 1
        if f == "QuestState":
            out.append(f"{t} queststate {v['running']} {v['stage']} {v['done']}")
            if r.get("pair"):
                natives[(r["pair"], r["side"])] = v
        elif f in ("Running", "Stage", "StageDone"):
            k = dict(Running="running", Stage="stage", StageDone="done")[f]
            out.append(f"{t} {f.lower()} {v[k]}")
        elif f in ("ObjectiveDisplayed", "ObjectiveCompleted"):
            out.append(f"{t} {'objective' if f == 'ObjectiveDisplayed' else 'objectivedone'} {v['value']}")
        elif f == "RefInfo":
            if r["question"] == "pref":
                out.append(f"{t} ref 20 7 {cells.get(r['phase'], 0)} 0 1 0.0 0.0 0.0")
            else:
                gform = [g["value"] for g in r.get("gate", []) if g["item"] == "form"]
                form = r["expect_ref"] if not gform or gform[0] in [r["expect_ref"]] else r["expect_ref"]
                if any(g["item"] == "form" and g["case"] in fail_gate for g in r.get("gate", [])):
                    form += 1
                out.append(f"{t} ref {signed(form)} 7 0 {v['disabled']} {v['loaded']} 0.0 0.0 0.0")
        elif f == "Ask":
            loc = r["expect"] if not any(g["case"] in fail_gate for g in r.get("gate", [])) else r["expect"] + 1
            out.append(f"{t} ask 20 {v['in']} {loc}")
        elif f == "Player":
            ins = [g["value"] for g in r.get("gate", []) if g["op"] == "inside"]
            if ins and ins[0] not in away:
                p = trig[ins[0]]["pos"]
                out.append(f"{t} player {p[0]} {p[1]} {p[2] - 150} 0 0 0 1")
            else:
                out.append(f"{t} player -5000.0 -5000.0 0.0 0 0 0 1")
        elif f == "Distance":
            d = r.get("offline") if r.get("offline") is not None else 500.25
            if r.get("pair") and (r["pair"], "before") in natives:
                d = natives[(r["pair"], "before")]["distance"]
            out.append(f"{t} distance {d} 1 1")
            if r.get("pair"):
                natives[(r["pair"], r["side"])] = dict(distance=d)
        elif f == "GlobalValue" and r["question"] == "cond":
            if r["case"] in sentinel:
                out.append(f"{t} global {D.SENTINEL}.0"); continue
            nat = natives.get((r["pair"], "before"), {})
            val = nat.get(D.COND_ITEM[r["rule"]], 0)
            if r["case"] in flip:
                val += 3
            out.append(f"{t} global {float(round(val))}")
        elif f == "Open":
            out.append(f"{t} open 1")
    return out


def verdicts(a):
    return {k: v["verdict"] for k, v in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(steps[-1], {"quit": True})
        self.assertFalse(D.safety(steps, "A", INPUTS))
        fns = {r["function"] for r in reads}
        self.assertEqual(fns, {"Player", "RefInfo", "Running", "Stage", "StageDone", "QuestState", "Distance",
                               "GlobalValue", "ObjectiveDisplayed", "ObjectiveCompleted", "Ask"})
        for c in commands:
            if c != "ospsnap":
                experiment_core.validate_command(c)        # raises on a command off the closed list
        self.assertEqual(sum(c.startswith("player.moveto") for c in commands), 2)
        self.assertEqual(sum(1 for s in steps if s.get("tag", "").startswith("load-")), 2)
        sets = [c for c in commands if c.startswith("setstage")]
        kinds = {"highest": 2, "start": 1, "absent": 1, "objectives": 2}
        self.assertEqual(len(sets), sum(kinds[q["kind"]] for q in INPUTS["quests"]) + 1)   # + the trigger control
        # every console read of a condition function sits alone in its batch, after the sentinel
        for s in steps:
            cs = s.get("commands", [])
            if any(c.startswith("set ") and "-7" not in c for c in cs):
                self.assertEqual(len([c for c in cs if c.startswith("set ")]), 2)
                self.assertTrue(cs[0].endswith(f"to {D.SENTINEL}"))
                self.assertEqual(sum("osp_probe.GlobalValue" in c for c in cs), 1)

    def test_revision_two_reads_come_first_on_a_known_case(self):
        _, reads = D.steps("A", INPUTS, LOG)
        first_qs = next(n for n, r in enumerate(reads) if r["function"] == "QuestState")
        first_d = next(n for n, r in enumerate(reads) if r["function"] == "Distance")
        self.assertTrue(reads[first_qs].get("known") and reads[first_d].get("known"))
        self.assertLess(max(first_qs, first_d), min(n for n, r in enumerate(reads) if r.get("judge")))

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        for line in ("setstage 00003001 99", "player.moveto 00001234", "00002099.disable", "prid 00002050",
                     "set gscratch to 5", "set gother to -7", "set gscratch to getstage 00009999",
                     "set gscratch to getstagedone 00003001 99", "player.setpos x 1.00",
                     'cgf "osp_probe.Ask" "%s" "k1" "player" "Fallout4.esm" 0 "kill" 0' % LOG,
                     'cgf "osp_probe.SetGlobal" "%s" "k1" "Fallout4.esm" 1 2' % LOG):
            bad = json.loads(json.dumps(steps))
            bad[0]["commands"] = [line]
            self.assertTrue(D.safety(bad, "A", INPUTS), line)

    def test_input_checks(self):
        for change in (lambda i: i["quests"][0].update(low=40),
                       lambda i: i["quests"][3].update(start_game=1),
                       lambda i: i["quests"][6].update(stage=0),
                       lambda i: i["xesp"]["children"][0].update(own=0),
                       lambda i: i["xesp"]["children"][5].update(start=0),
                       lambda i: i["xesp"]["children"][0].update(parent="p9"),
                       lambda i: i["far"].update(inside=["t1", "t0"]),
                       lambda i: i["partial"][0].update(winner=F),
                       lambda i: i["dlc"][0].update(plugin=F),
                       lambda i: i["hide"][1].update(role="h0"),
                       lambda i: i["plugins"].update({F: 1}),
                       lambda i: i.update(quests=i["quests"][:3])):
            i = copy()
            change(i)
            with self.assertRaises(ValueError):
                D.check_inputs(i)
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertLessEqual(d["expected_minutes"], 56)
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["timeout_seconds"], 60 * (d["budget_minutes"] + 4))
        for k in D.RULES:
            self.assertGreaterEqual(d["cases"].get(k, 0), D.MIN.get(k, 1), k)


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf16.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf16", prepared=prepared, part="A", probe=pex, documents=tmp,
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
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf16", "A", D.design_digest()))
        self.assertIn("cf16", harness.PROBE_EXPERIMENTS)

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
        b = batch_registry.batches()["cf16"]
        self.assertEqual((b.label, b.parts, b.design), ("CF16", ("A",), "cf16_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(model_lines())
        v = verdicts(a)
        want = {r: "confirmed" for r in D.RULES.values()}
        want[D.RULES["absent"]] = "refuted"            # every absent set leaves the quest as it was: a refusal
        self.assertEqual(v, want)
        rep = a["reported"]
        self.assertTrue(rep["queststate_known"]["agrees"])
        self.assertTrue(rep["distance_known"]["agrees"])
        self.assertEqual(rep["cells_as_planned"], dict(start=True, far=True, den=True))
        self.assertEqual(a["verdicts"][D.RULES["trigger"]]["judged"], 7)
        self.assertEqual(a["verdicts"][D.RULES["agree"]]["judged"], 15)
        self.assertFalse(set(D.DROPPED) & set(a["verdicts"]))

    def test_disagreements_refute(self):
        cases = {"highest:qh0", "highest:qh1", "agree:c0:flip", "agree:c1:flip", "bit1:c5:flip", "bit1:c7:flip",
                 "hide:h0:disable", "hide:h1:disable", "trigger:t0:enter", "trigger:t1:enter",
                 "set_stage:qs0:10", "set_stage:qs1:10", "objectives:qs2", "objectives:qo0:100",
                 "location:fl", "fn56:pa", "fn56:pb", "fn58:qh0", "fn58:qh1",
                 "fn59:qh0", "fn59:qh1", "fn1:r0", "fn1:r1"}
        v = verdicts(analyse(model_lines(flip=cases)))
        for k in ("highest", "agree", "bit1", "hide", "trigger", "set_stage", "objectives", "location", "fn56",
                  "fn58", "fn59", "fn1"):
            self.assertEqual(v[D.RULES[k]], "refuted", k)
        v = verdicts(analyse(model_lines(flip={"partial:pa", "partial:pb"})))
        self.assertEqual(v[D.RULES["partial"]], "refuted")

    def test_one_disagreement_is_inconclusive(self):
        v = verdicts(analyse(model_lines(flip={"highest:qh2", "fn58:qh2"})))
        self.assertEqual((v[D.RULES["highest"]], v[D.RULES["fn58"]]), ("inconclusive", "inconclusive"))

    def test_gates(self):
        a = analyse(model_lines(fail_gate={"highest:qh0", "highest:qh1", "partial:pa", "location:fl"},
                                flip={"highest:qh0", "highest:qh1"}, away={"t0"}))
        v = a["verdicts"]
        self.assertEqual((v[D.RULES["highest"]]["judged"], v[D.RULES["highest"]]["verdict"]), (1, "inconclusive"))
        self.assertEqual(v[D.RULES["trigger"]]["judged"], 5)
        self.assertEqual(v[D.RULES["partial"]]["judged"], 0)   # an add-on reference unanswered gates out both
        self.assertEqual(v[D.RULES["location"]]["verdict"], "inconclusive")

    def test_absent_stage_outcomes(self):
        v = analyse(model_lines(absent_change={"absent:qa0"}))["verdicts"][D.RULES["absent"]]
        self.assertEqual((v["verdict"], v["changed"]), ("confirmed", 1))       # the two stopped quests differ
        v = analyse(model_lines(absent_change={"absent:qa0", "absent:qa1"}))["verdicts"][D.RULES["absent"]]
        self.assertEqual((v["verdict"], v["changed"]), ("refuted", 2))         # a stopped quest starts, always

    def test_a_failed_known_case_judges_no_revision_2_read(self):
        lines = model_lines()
        _, reads = D.steps("A", INPUTS, LOG)
        known = next(r["tag"] for r in reads if r["function"] == "QuestState" and r.get("known"))
        lines = [l if not l.startswith(known + " ") else f"{known} queststate 0 99 1" for l in lines]
        a = analyse(lines)
        self.assertEqual(a["reported"]["trusted_revision_2"], ["Distance"])
        v = a["verdicts"]
        for k in ("set_stage", "highest", "trigger", "location", "fn56", "fn58", "fn59"):
            self.assertEqual(v[D.RULES[k]]["judged"], 0, k)
        self.assertEqual(v[D.RULES["agree"]]["verdict"], "confirmed")       # RefInfo reads stay judged
        self.assertEqual(v[D.RULES["fn1"]]["verdict"], "confirmed")

    def test_sentinel_is_not_judged(self):
        v = analyse(model_lines(sentinel={"fn1:r0", "fn1:r1", "fn1:r2"}))["verdicts"][D.RULES["fn1"]]
        self.assertEqual((v["judged"], v["sentinel_left"], v["verdict"]), (3, 3, "inconclusive"))

    def test_inside_box(self):
        t = INPUTS["far"]["triggers"][0]
        x, y, z = t["pos"]
        c, s = math.cos(t["rot_z"]), math.sin(t["rot_z"])
        self.assertTrue(analyze_cf16.inside(INPUTS, "t0", dict(x=x, y=y, z=z - 200)))
        self.assertTrue(analyze_cf16.inside(INPUTS, "t0", dict(x=x + 250 * -s, y=y + 250 * c, z=z)))
        self.assertFalse(analyze_cf16.inside(INPUTS, "t0", dict(x=x + 250 * c, y=y + 250 * s, z=z)))
        self.assertFalse(analyze_cf16.inside(INPUTS, "t0", dict(x=x, y=y, z=z - 400)))

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf16.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
