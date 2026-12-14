# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF20 design version 1 (docs/cf20.md): part K's commands and safety, the input checks, the plan's pins, the
declaration, and the analysis of synthetic probe logs answering as the known cases require or not. Synthetic records
only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_am2
import analyze_cf20
import batch_registry
import cf20_design as D
import experiment_core as core
import run_experiment as harness

LOG = "osp_" + "2" * 32
INPUTS = dict(plugin="Fallout4.esm", plugins={"Fallout4.esm": 0}, k=dict(
    cell=dict(id=0xA000, coc="OspTestCell01"),
    locked=dict(id=0xA001, base=0xB001, kind="CONT", pos=[10.0, 20.0, 0.0], rot=[0.0, 0.0, 145.0], lock=25),
    unlocked=dict(id=0xA002, base=0xB002, kind="CONT", pos=[30.0, 20.0, 0.0], rot=[0.0, 0.0, 180.0], lock=None),
    moved=dict(id=0xA003, base=0xB003, kind="MISC", pos=[50.0, 20.0, 5.0], rot=[0.0, 0.0, 0.0], lock=None),
    target=dict(id=0xA004, base=0xB004, kind="STAT", pos=[80.0, 60.0, 0.0], rot=[0.0, 0.0, 270.0], lock=None),
    effects=[dict(role="e00", mgef=0xC001, console=0), dict(role="e01", mgef=0xC002, console=0)],
    scratch=dict(edid="ospgscratch", id=0xD001), sentinel=-7,
    quests=[dict(role="q0", quest=0xE001, script="SomeQuestScript"), dict(role="q1", quest=0xE002, script="A:B:Name")],
    weathers=[0xF001, 0xF002, 0xF003], misc=0xF100,
    fall=[dict(height=128, samples=40, ms=50), dict(height=32, samples=20, ms=50)]))


# Part W's sections: AM2's synthetic records (tests/test_experiment_am2.py) in part W's groups, and removeitem rows.
from test_experiment_am2 import DLC, ITEMS as AM_ITEMS, LISTS as AM_LISTS, actor as am_actor, give, inv, rid
AM = dict(plugins={"Fallout4.esm": 0, DLC: 1}, holders={"Fallout4.esm": 0x801, DLC: 0x802}, items=AM_ITEMS,
          lists=AM_LISTS, actors=dict(act1=am_actor(1), act2=am_actor(2, plugin=DLC)),
          ammo_cases=[dict(role="listed_0", kind="listed", weapon="wl", list="lw3", count=1, group="two_draws_listed",
                           part="A", expect="k=2"),
                      dict(role="direct_0", kind="direct", weapon="wl", group="two_draws_direct", part="A",
                           expect="k=1"),
                      dict(role="own_1", kind="start_actor", weapon="w3", actor="act1", group="actor_own", part="A"),
                      dict(role="own_2", kind="start_actor", weapon="wl", actor="act2", group="actor_own", part="A")],
          lvlm_cases=[dict(role="lvlm_1", list="lf", part="B", scope=False),
                      dict(role="lvlm_2", list="ls", part="B", scope=True),
                      dict(role="lvlm_3", list="lsh", part="B", scope=False)])
INPUTS["am"] = AM
INPUTS["r"] = dict(rows=[dict(role=f"r{n:02d}", item=0xF200 + n, kind="MISC") for n in range(9)])
TRUTH = dict(two_draws_listed="k=2", two_draws_direct="k=1", actor_own="larger of two", lvlm="first_forms")


def w_lines(wrong=(), truth=TRUTH, seed=5):
    """Part W: part K's answers (lines), the removeitem rows by the rule, and AM2's synthetic draws under `truth`."""
    import random
    rng = random.Random(seed)
    _, reads = D.steps("W", INPUTS, LOG)
    out = [l for l in lines(wrong=wrong, part="W") if not l.startswith("ev ")]
    held = {r["role"]: (0 if n % 2 else 4) for n, r in enumerate(INPUTS["r"]["rows"])}
    changes = [D.R_ADD] + [-x for x in D.R_REMOVE] + [D.R_READD, -D.R_OVER]
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "r_holds":
            if r["step"]:
                c = changes[r["step"] - 1]
                held[r["role"]] = held[r["role"]] + c if c > 0 else max(0, held[r["role"]] + c)
                if "r" in wrong and r["role"] == "r03" and r["step"] == 5:
                    held[r["role"]] = 1
            out.append(f"{t} holds {held[r['role']]} 0")
        elif q == "lvlm":
            d = give(AM, r["list"], truth["lvlm"])
            out.append(f"{t} drawstart 1 1.0 -1")
            for k, o in enumerate(analyze_am2._sample(d, r["draws"], rng).elements()):
                out.append(f"{t} draw {k} -1 1 {inv([(rid(AM, x), c) for x, c in o])}")
            out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
        elif q == "ammo":
            case = next(c for c in AM["ammo_cases"] if c["role"] == r["case"])
            models = analyze_am2.ammo_models(AM, case)
            label = next(x for x in models if truth[case["group"]] in x.split(" = "))
            sample = list(analyze_am2._sample(models[label], r["draws"], rng).elements())
            w = (rid(AM, case["weapon"]), 1)
            if case["kind"] == "start_actor":
                out.append(f"{t} pstart 1 1.0")
                for k, o in enumerate(sample):
                    h = [w] + [(rid(AM, x), c) for x, c in o]
                    out.append(f"{t} pnow {k} {inv(h)}")
                    out.append(f"{t} pdraw {k} 2 {inv(h)}")
                out.append(f"{t} pend {r['draws']} 1 52.0")
            else:
                out.append(f"{t} drawstart 1 1.0 -1")
                for k, o in enumerate(sample):
                    out.append(f"{t} draw {k} 0 10 {inv([w] + [(rid(AM, x), c) for x, c in o])}")
                out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
    return out + ["ev lock 1 12.5 40961 1 25"]


def copy():
    return json.loads(json.dumps(INPUTS))


def pose(ref_id, pos, rot):
    return f"{ref_id} 3000 {pos[0]} {pos[1]} {pos[2]} {rot[0]} {rot[1]} {rot[2]} 1.0"


def lines(wrong=(), silent=(), part="K"):
    """The known cases' answers; wrong: check names to break; silent: questions with no answer."""
    _, reads = D.steps(part, INPUTS, LOG)
    k = INPUTS["k"]
    out, count = [], 4
    moved_rot = list(k["moved"]["rot"])
    for r in reads:
        t, q = r["tag"], r["question"]
        if q in silent:
            continue
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "angle":
            if r["role"] == "player":
                out.append(f"{t} angle {pose(20, [1, 2, 3], [0, 0, 90])}")
            else:
                ref = k[r["role"]]
                rot = [0, 0, 10] if "angle" in wrong else ref["rot"]
                out.append(f"{t} angle {pose(ref['id'], ref['pos'], rot)}")
        elif q == "haseffect":
            out.append(f"{t} haseffect none" if r["role"] == "not_effect" else
                       f"{t} haseffect 20 {1 if 'haseffect' in wrong else 0} 0 1")
        elif q == "console_effect":
            out.append(f"{t} global 0.000000")
        elif q == "sstate":
            out.append(f"{t} sstate 1 Waiting" if r["attached"] else f"{t} sstate 0")
        elif q == "running":
            out.append(f"{t} running 1")
        elif q == "weather":
            out.append(f"{t} global {1.0 if r['role'] == 'w1' or 'weather' in wrong else 0.0}")
        elif q == "holds":
            n = dict(start=4, added=7, removed2=5, removed1=4)[r["at"]]
            if "removeitem" in wrong and r["at"] == "removed1":
                n = 5
            out.append(f"{t} holds {n} 0")
        elif q == "lockstate":
            locked = r["role"] == "locked"
            out.append(f"{t} lockstate {k[r['role']]['id']} {int(locked)} {k['locked']['lock'] if locked else 0} 0 1")
        elif q == "arm":
            out.append(f"{t} hitsarm 1")
        elif q == "lockwatch":
            out.append(f"{t} lockwatch {k[r['role']]['id']} 0 0 0 1 1")
        elif q == "lockset":
            after = r["lock"] if "lockset" not in wrong else 1 - r["lock"]
            out.append(f"{t} lockset {k[r['role']]['id']} {1 - r['lock']} 0 0 1 {k[r['role']]['id']} {after} 0 0 1")
        elif q == "moveref":
            tg = k["target"]
            new = list(tg["rot"]) if r["match"] and "moveref" not in wrong else moved_rot
            before = pose(k["moved"]["id"], k["moved"]["pos"], moved_rot)
            after = pose(k["moved"]["id"], tg["pos"], new)
            out.append(f"{t} moveref {before} {after} {after} {r['match']}")
            moved_rot = new
        elif part == "W" and q in ("r_holds", "ammo", "lvlm"):
            continue
        else:
            raise AssertionError(q)
    return out + ["ev lock 1 12.5 40961 1 25"]


def analyse(text_lines, part="K"):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        st, reads = D.steps(part, INPUTS, LOG)
        plan = dict(name="cf20", experiment=dict(name="cf20", part=part, design_version=D.VERSION,
                    design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                    inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
        (tmp/"plan.json").write_text(json.dumps(plan))
        (tmp/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in text_lines) + "\n")
        return analyze_cf20.analyse(tmp)


class DesignTests(unittest.TestCase):
    def test_commands_pass_the_closed_list_and_the_safety(self):
        st, reads = D.steps("K", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "K", INPUTS), [])
        self.assertEqual(len({r["tag"] for r in reads}), len(reads))
        self.assertIn("player.removeitem 0000f100 2", cmds)
        self.assertIn("set ospgscratch to getiscurrentweather 0000f002", cmds)
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), 1)
        # every function revision 3 adds is called
        called = {c.split('"')[1].split(".")[1] for c in cmds if c.startswith("cgf ")}
        for f in ("HasEffect", "LockState", "Angle", "ScriptState", "LockWatch", "LockSet", "MoveRef"):
            self.assertIn(f, called)
        # the first changes come after the reads at the save
        first_change = next(n for n, c in enumerate(cmds) if c.startswith(("player.additem", "set ")))
        self.assertTrue(all("LockSet" not in c and "MoveRef" not in c for c in cmds[:first_change]))
        self.assertFalse([c for c in cmds if "osp_probe.Fall" in c])

    def test_safety_refuses_other_changes(self):
        st, _ = D.steps("K", INPUTS, LOG)
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if any("LockSet" in c for c in s.get("commands", [])))
        for c in (f'cgf "osp_probe.LockSet" "{LOG}" "x" "Fallout4.esm" {0xA003} 1',
                  f'cgf "osp_probe.MoveRef" "{LOG}" "x" "Fallout4.esm" {0xA004} "Fallout4.esm" {0xA003} 1',
                  "player.removeitem 0000f100 3",
                  "player.removeitem 0000a001 1", "coc OtherCell01", "set ospgscratch to getiscurrentweather 0000f009"):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "K", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda k: k["locked"].update(lock=None), lambda k: k["unlocked"].update(lock=25),
                       lambda k: k["moved"].update(id=0xA004), lambda k: k["cell"].update(coc="a b"),
                       lambda k: k["quests"][0].update(script="A:B:C:D"),
                       lambda k: k.update(weathers=[])):
            bad = copy()
            change(bad["k"])
            with self.assertRaises(ValueError):
                D.steps("K", bad, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["K"]
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertLessEqual(d["expected_minutes"], 25)

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf20.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf20", prepared=prepared, part="K", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), mock.patch.object(harness, "LINUX", False), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PREREGISTRATION_SHA256", prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan_and_pins(self):
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf20", "K", D.design_digest()))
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
        self.assertNotIn(chr(0x2014), text)
        self.assertNotIn(chr(0x2013), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf20"]
        self.assertEqual((b.label, b.parts, b.hits_parts, b.design), ("CF20", ("K", "W"), ("K", "W"), "cf20_design"))


class PartWTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("W", INPUTS, LOG)
        cmds = [c for x in st for c in x.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "W", INPUTS), [])
        self.assertEqual(sum("osp_probe.PlacedMany" in c for c in cmds), 2)
        self.assertEqual(sum("osp_probe.Draws" in c for c in cmds), 2 + 3)
        self.assertEqual(sum(c.startswith("player.removeitem 0000f2") for c in cmds), 9 * 3)
        k_st, _ = D.steps("K", INPUTS, LOG)
        self.assertEqual(cmds.index(next(c for c in cmds if c.startswith("coc "))) > cmds.index(
            next(c for c in cmds if "PlacedMany" in c)), True)            # the cell load comes after part W's groups
        bad = json.loads(json.dumps(st))
        k = next(n for n, x in enumerate(bad) if any("PlacedMany" in c for c in x.get("commands", [])))
        for c in (bad[k]["commands"][0].replace(" 100", " 101"),
                  bad[k]["commands"][0].replace(str(AM["actors"]["act1"]["id"]), "4095"),
                  "player.removeitem 0000f200 7", "player.additem 0000f999 5",
                  next(c for c in cmds if "Draws" in c).replace(" 1 200", " 2 200"),
                  next(c for c in cmds if "Draws" in c).replace(" 2049 ", " 2050 ")):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "W", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda i: i["r"].update(rows=i["r"]["rows"][:7]), lambda i: i["am"]["ammo_cases"].pop(1),
                       lambda i: i["am"]["ammo_cases"][0].update(expect="k=1"),
                       lambda i: i["am"]["actors"]["act1"].update(aggression=1), lambda i: i["am"].pop("lvlm_cases")):
            bad = copy()
            change(bad)
            with self.assertRaises(ValueError):
                D.steps("W", bad, LOG)

    def test_outcomes(self):
        a = analyse(w_lines(), "W")
        self.assertEqual(a["revision_3"], "pass")
        self.assertEqual(a["verdicts"]["inventory_set_by_caller_v1"], "supports")
        self.assertEqual(a["verdicts"]["inventory_weapon_ammo_two_draws_v1"], "supports")
        self.assertEqual(a["verdicts"]["inventory_weapon_ammo_actor_own_v1"], "supports")
        self.assertIn(a["verdicts"]["inventory_leveled_max_count_first_forms_v1"], ("supports", "open"))
        self.assertEqual(analyse(w_lines(wrong=("r",)), "W")["verdicts"]["inventory_set_by_caller_v1"], "contradicts")
        a = analyse(w_lines(truth=dict(TRUTH, two_draws_listed="k=1")), "W")
        self.assertEqual(a["verdicts"]["inventory_weapon_ammo_two_draws_v1"], "contradicts")
        a = analyse(w_lines(truth=dict(TRUTH, lvlm="ignored")), "W")
        self.assertEqual(a["verdicts"]["inventory_leveled_max_count_first_forms_v1"], "contradicts")


class AnalysisTests(unittest.TestCase):
    def test_the_known_cases_pass(self):
        a = analyse(lines())
        bad = {k: x for k, x in a["checks"].items() if x["result"] != "pass"}
        self.assertEqual(bad, {})
        self.assertEqual(a["revision_3"], "pass")
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
        self.assertEqual(len(a["reported"]["lock_events"]), 1)
        self.assertEqual(a["verdicts"], {})

    def test_each_break_fails_its_own_check(self):
        for wrong, check in (("haseffect", "haseffect:e00"), ("weather", "set_getiscurrentweather"),
                             ("removeitem", "removeitem"), ("angle", "angle:target:cell"),
                             ("lockset", "lockset:locked:0"), ("moveref", "moveref:1")):
            a = analyse(lines(wrong=(wrong,)))
            self.assertEqual(a["checks"][check]["result"], "fail", wrong)
            self.assertEqual(a["revision_3"], "fail", wrong)

    def test_silence_is_unread(self):
        a = analyse(lines(silent=("sstate", "lockwatch")))
        self.assertEqual(a["checks"]["sstate:q0"]["result"], "unread")
        self.assertEqual(a["checks"]["lockwatch:locked"]["result"], "unread")
        self.assertEqual(a["revision_3"], "unread")


if __name__ == "__main__":
    unittest.main()
