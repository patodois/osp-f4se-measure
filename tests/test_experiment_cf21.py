# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21 design version 1 (docs/cf21.md): part E's commands and safety, the early stop, the input checks, the plan's
pins, the declaration, and the analysis of synthetic probe logs. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_cf21
import batch_registry
import cf21_design as D
import experiment_core as core
import run_experiment as harness

LOG = "osp_" + "3" * 32
ROWS = [dict(role="e00", at="save", ref="player", mgef=0xC001, expect=0),
        dict(role="e01", at="save", ref="player", mgef=0xC002, expect=0)]
for n in range(9):
    for j, (m, x) in enumerate(((0xC001, 1), (0xC002, 0))):
        ROWS.append(dict(role=f"e{2 + 2 * n + j:02d}", at="cell", cell=0xA000 + n, coc=f"OspCell{n:02d}", ref=0xB000 + n,
                         mgef=m, expect=x))
LREFS = ([dict(role=f"c{n:02d}", id=0xD000 + n, kind="CONT", lock=25 * (n % 4), pos=[0, 0, 0]) for n in range(9)]
         + [dict(role=f"o{n:02d}", id=0xD100 + n, kind="CONT", lock=None, pos=[0, 0, 0]) for n in range(8)]
         + [dict(role="d00", id=0xD200, kind="DOOR", lock=50, pos=[0, 0, 0])])
LCELLS = [dict(cell=0xE000, coc="OspLockCell00", refs=LREFS,
               sets=[dict(role="c00", seq=[0, 1]), dict(role="c01", seq=[0, 1]), dict(role="o00", seq=[1, 0]),
                     dict(role="o01", seq=[1, 0])])]
LCELLS += [dict(cell=0xE001 + n, coc=f"OspLockCell{n + 1:02d}", sets=[],
                refs=[dict(role=f"d{n + 1}0", id=0xD300 + n, kind="DOOR", lock=100, pos=[0, 0, 0]),
                      dict(role=f"p{n + 1}0", id=0xD400 + n, kind="DOOR", lock=None, pos=[0, 0, 0])]) for n in range(3)]
SROWS = ([dict(role=f"q{n:02d}", form=0xF000 + n, kind="inherited", script="CounterQuestA", expect="AllowCounting",
               quest=True) for n in range(8)]
         + [dict(role=f"r{n:02d}", form=0xF100 + n, kind="inherited", script="Mod:DoorScript", expect="waiting",
                 quest=False) for n in range(2)]
         + [dict(role=f"w{n:02d}", form=0xF200 + n, kind="own", script="TwoState", expect="Active", quest=False)
            for n in range(4)]
         + [dict(role=f"n{n:02d}", form=0xF300 + n, kind="none", script="PlainQuest", expect="", quest=True)
            for n in range(4)])
def _pl(i, rot):
    return dict(id=i, pos=[float(i % 7), 2.0, 3.0], rot=rot)


MROWS = [dict(role=f"m{n:02d}", kind="STAT", match=1 - n % 2, target=_pl(0xD100 + n, [0.0, 0.0, 90.0]),
              **_pl(0xD000 + n, [0.0, 0.0, 10.0])) for n in range(16)]
MACTORS = [dict(role=f"a{n:02d}", cell=0xC000 + n, coc=f"OspCell{n:02d}", **_pl(0xA000 + n, [0.0, 0.0, 200.0]),
                moves=[dict(match=0, target=_pl(0xD200 + n, [0.0, 0.0, 30.0])),
                       dict(match=1, target=_pl(0xD300 + n, [0.0, 0.0, 300.0]))]) for n in range(7)]
MINPUT = dict(cell=0xE100, coc="OspMoveCell", rows=MROWS, actors=MACTORS)
INPUTS = dict(plugin="Fallout4.esm", plugins={"Fallout4.esm": 0}, health="Health", e=dict(rows=ROWS), l=dict(cells=LCELLS),
              s=dict(rows=SROWS), m=MINPUT)
WROWS = ROWS[:2] + [dict(r, role=f"e{2 + n:02d}") for n, r in enumerate(
    [dict(x, cell=x["cell"] + 0x100 * k, coc=x["coc"] + f"w{k}") for k in range(2) for x in ROWS[2:14]])]
INPUTS["ew"] = dict(rows=WROWS)


def copy():
    return json.loads(json.dumps(INPUTS))


def lines(flip=(), dead=(), astray=(), silent=(), part="E", health=99000.0):
    _, reads = D.steps(part, INPUTS, LOG)
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "landed":
            cell = 0x9999 if r["cell"] in astray else r["cell"]
            out.append(f"{t} angle 20 {cell} 1 2 3 0 0 90 1")
        elif q == "health":
            out.append(f"{t} values {health} 100000.0 {health / 100000.0}")
        elif r["role"] in silent:
            continue
        else:
            has = r["expect"] ^ (r["role"] in flip)
            actor = 20 if r["at"] == "save" else 0xB000
            out.append(f"{t} haseffect {actor} {has} {int(r['role'] in dead)} 1")
    return out


def l_lines(wrong=(), no_event=(), astray=(), part="L"):
    _, reads = D.steps(part, INPUTS, LOG)
    out, state = [], {}
    for r in reads:
        t, q = r["tag"], r["question"]
        if q in ("sstate", "running"):
            continue
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "landed":
            out.append(f"{t} angle 20 {0x9999 if r['cell'] in astray else r['cell']} 1 2 3 0 0 90 1")
        elif q == "lockstate":
            locked = (r["record_lock"] is not None) ^ (r["role"] in wrong)
            state[r["role"]] = locked
            out.append(f"{t} lockstate 1 {int(locked)} {r['record_lock'] or 0} 0 1")
        elif q == "arm":
            out.append(f"{t} hitsarm 1")
        elif q == "lockwatch":
            out.append(f"{t} lockwatch 1 0 0 0 1 1")
        elif q == "lockset":
            before = state[r["role"]]
            after = bool(r["lock"]) ^ (f"{r['role']}:{r['step']}" in wrong)
            state[r["role"]] = after
            out.append(f"{t} lockset 1 {int(before)} 0 0 1 1 {int(after)} 0 0 1")
            if f"{r['role']}:{r['step']}" not in no_event:
                out.append(f"ev lock {len(out)} 12.5 {r['ref']} {int(after)} 0")
    return out


def s_lines(wrong=(), missing=(), part="S"):
    _, reads = D.steps(part, INPUTS, LOG)
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q not in ("level", "running", "sstate"):
            continue
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "running":
            out.append(f"{t} running 0")
        elif r["role"] in missing:
            out.append(f"{t} sstate 0")
        else:
            state = "" if r["role"] in wrong else r["expect"].lower()
            out.append(f"{t} sstate 1 {state}".rstrip())
    return out


def pose(i, cell, rot, pos=(1.0, 2.0, 3.0)):
    return f"{i} {cell} {pos[0]} {pos[1]} {pos[2]} {rot[0]} {rot[1]} {rot[2]} 1.0"


def m_lines(rotate=True, actor_turns=False, unanswered=(), stuck=()):
    """MoveRef as the probe would write it: with match 1 the target's rotation, with 0 the reference's own."""
    _, reads = D.steps("M", INPUTS, LOG)
    rot = {r["role"]: (r["rot"], r["target"]["rot"]) for r in MROWS}
    rot.update({f"{a['role']}.{n}": (a["rot"], x["target"]["rot"]) for a in MACTORS for n, x in enumerate(a["moves"])})
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "landed":
            out.append(f"{t} angle {pose(20, r['cell'], (0, 0, 0))}")
        elif q == "angle":
            own, tgt = rot[r["role"] if r["what"] == "target" else next(k for k in rot if k.split('.')[0] == r["role"])]
            out.append(f"{t} angle {pose(5, r['cell'], tgt if r['what'] == 'target' else own)}")
        elif q == "health":
            out.append(f"{t} values 99000.0 100000.0 0.99")
        elif q == "moveref" and r["role"] not in unanswered:
            own, tgt = rot[r["role"]]
            after = tgt if (r["match"] and rotate) else own
            if actor_turns and r["actor"] and not r["match"]:
                after = (own[0], own[1], own[2] + 45.0)
            if r["role"] in stuck:
                b = a = pose(5, r["cell"], own, pos=(400.0, 2.0, 3.0))
            else:
                b, a = pose(5, r["cell"], own, pos=(400.0, 2.0, 3.0)), pose(5, r["cell"], after)
            out.append(f"{t} moveref {b} {a} {a} {r['match']}")
    return out


def analyse(text_lines, part="E"):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        st, reads = D.steps(part, INPUTS, LOG)
        plan = dict(name="cf21", experiment=dict(name="cf21", part=part, design_version=D.VERSION,
                    design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                    inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
        (tmp/"plan.json").write_text(json.dumps(plan))
        (tmp/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in text_lines) + "\n")
        return analyze_cf21.analyse(tmp)


class DesignTests(unittest.TestCase):
    def test_commands_pass_the_closed_list_and_the_safety(self):
        st, reads = D.steps("E", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "E", INPUTS), [])
        self.assertEqual(len({r["tag"] for r in reads}), len(reads))
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), 9)
        self.assertEqual(sum(r["question"] == "effect" for r in reads), len(ROWS))
        self.assertIn("player.setav Health 5000", cmds)
        # the early stop names the first player row, before the health raise and any load
        stops = [n for n, s in enumerate(st) if "assert_answered" in s]
        self.assertEqual(len(stops), 1)
        first = next(r["tag"] for r in reads if r["question"] == "effect")
        self.assertEqual(st[stops[0]]["assert_answered"]["tags"], [first])
        first_change = next(n for n, s in enumerate(st) if any(c.startswith("player.setav") for c in s.get("commands", [])))
        self.assertLess(stops[0], first_change)
        harness.check_early_steps(st)

    def test_safety_refuses_other_commands(self):
        st, _ = D.steps("E", INPUTS, LOG)
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if s.get("commands"))
        for c in ("coc OtherCell01", "player.setav health 9999", "player.additem 0000f100 1",
                  f'cgf "osp_probe.LockSet" "{LOG}" "x" "Fallout4.esm" 1 1'):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "E", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda i: i["e"]["rows"][0].update(expect=2), lambda i: i["e"]["rows"][1].update(role="e00"),
                       lambda i: i["e"]["rows"][2].update(coc="a b"), lambda i: i["e"]["rows"][0].update(ref=5),
                       lambda i: i["e"]["rows"].insert(0, i["e"]["rows"].pop(2)), lambda i: i.update(health="a b")):
            bad = copy()
            change(bad)
            with self.assertRaises(ValueError):
                D.steps("E", bad, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["E"]
        self.assertEqual((d["loads"], d["budget_minutes"]), (9, d["expected_minutes"] + 4))

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf21.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf21", prepared=prepared, part="E", probe=pex, documents=tmp,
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
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf21", "E", D.design_digest()))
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
        b = batch_registry.batches()["cf21"]
        self.assertEqual((b.label, b.parts, b.hits_parts, b.design), ("CF21", ("E", "L", "S", "M", "T", "W"), ("L", "T"), "cf21_design"))


class PartLTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("L", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "L", INPUTS), [])
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), 4)
        sets = [c for c in cmds if "osp_probe.LockSet" in c]
        self.assertEqual(len(sets), 8)
        # every LockState read of the first cell comes before our script is attached and before any LockSet
        first_set = next(n for n, c in enumerate(cmds) if "LockSet" in c or c == "player.aps osp_hits")
        self.assertEqual(sum("osp_probe.LockState" in c for c in cmds[:first_set]), len(LREFS))
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if s.get("commands"))
        for c in (f'cgf "osp_probe.LockSet" "{LOG}" "x" "Fallout4.esm" {0xD002} 1',
                  f'cgf "osp_probe.LockSet" "{LOG}" "x" "Fallout4.esm" {0xD200} 0', "coc OspCell00"):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "L", INPUTS), c)
        e_steps, _ = D.steps("E", INPUTS, LOG)
        e_steps[1]["commands"] = [f'cgf "osp_probe.LockState" "{LOG}" "x" "Fallout4.esm" 1']
        self.assertTrue(D.safety(e_steps, "E", INPUTS))

    def test_input_checks(self):
        for change in (lambda l: l["cells"][0]["sets"].append(dict(role="d00", seq=[0, 1])),
                       lambda l: l["cells"][0]["sets"].append(dict(role="c02", seq=[1, 0])),
                       lambda l: l["cells"][1]["sets"].append(dict(role="o00", seq=[1, 0])),
                       lambda l: l["cells"][0]["refs"][1].update(role="c00"),
                       lambda l: l["cells"][0]["refs"][0].update(lock=300)):
            bad = copy()
            change(bad["l"])
            with self.assertRaises(ValueError):
                D.steps("L", bad, LOG)

    def test_known_answers_support(self):
        a = analyse(l_lines(), "L")
        self.assertEqual(a["verdicts"], {"vm_lock_state_v1": "supports", "walk_door_lock_record_closed_v1": "supports",
                                         "vm_lock_state_event_v1": "supports"})
        self.assertEqual((a["l"]["judged_with_lock"], a["l"]["judged_without_lock"]), (13, 11))

    def test_breaks(self):
        a = analyse(l_lines(wrong=("o03",)), "L")
        self.assertEqual(a["verdicts"]["vm_lock_state_v1"], "contradicts")
        a = analyse(l_lines(wrong=("d10",)), "L")
        self.assertEqual(a["verdicts"]["walk_door_lock_record_closed_v1"], "contradicts")
        a = analyse(l_lines(wrong=("c00:0",)), "L")
        self.assertEqual(a["verdicts"]["vm_lock_state_v1"], "contradicts")
        a = analyse(l_lines(no_event=("o01:1",)), "L")
        self.assertEqual(a["verdicts"]["vm_lock_state_event_v1"], "contradicts")
        a = analyse(l_lines(astray=(0xE001, 0xE002)), "L")
        self.assertEqual(a["verdicts"]["walk_door_lock_record_closed_v1"], "open")   # 2 locked doors judged, under 3


class PartSTests(unittest.TestCase):
    def test_reads_only(self):
        st, reads = D.steps("S", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "S", INPUTS), [])
        self.assertFalse([c for c in cmds if not c.startswith(("cgf ", "ospsnap", "qqq"))])
        self.assertEqual(sum(r["question"] == "sstate" for r in reads), len(SROWS))
        self.assertEqual(sum(r["question"] == "running" for r in reads), sum(r["quest"] for r in SROWS))
        self.assertIn(f'cgf "osp_probe.ScriptState" "{LOG}" "k3" "Fallout4.esm" {0xF100} -1 "-" "Mod" "DoorScript"'
                      .replace('"k3"', f'"{next(r["tag"] for r in reads if r.get("role") == "r00")}"'), cmds)
        self.assertEqual([s for s in st if "assert_answered" in s][0]["assert_answered"]["tags"],
                         [next(r["tag"] for r in reads if r["question"] == "sstate")])
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if s.get("commands"))
        for c in ("coc OspCell00", f'cgf "osp_probe.LockState" "{LOG}" "x" "Fallout4.esm" 1'):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "S", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda s: s["rows"][0].update(kind="none"), lambda s: s["rows"][1].update(form=0xF000),
                       lambda s: s["rows"][0].update(script="A:B:C:D"), lambda s: s["rows"][-1].update(expect="x")):
            bad = copy()
            change(bad["s"])
            with self.assertRaises(ValueError):
                D.steps("S", bad, LOG)

    def test_outcomes(self):
        a = analyse(s_lines(), "S")
        self.assertEqual(a["verdicts"], {"pex_auto_state_inherited_v1": "supports"})
        self.assertEqual((a["s"]["judged_inherited"], a["s"]["judged_controls"]), (10, 8))
        a = analyse(s_lines(wrong=("q03",)), "S")
        self.assertEqual((a["verdicts"]["pex_auto_state_inherited_v1"], a["s"]["disagreeing"]), ("contradicts", ["q03"]))
        a = analyse(s_lines(missing=("q00", "q01", "q02")), "S")
        self.assertEqual(a["verdicts"]["pex_auto_state_inherited_v1"], "open")         # 7 inherited judged


class PartMTests(unittest.TestCase):
    def test_moves_only_the_listed_pairs(self):
        st, reads = D.steps("M", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            core.validate_command(c)
        self.assertEqual(D.safety(st, "M", INPUTS), [])
        moves = [c for c in cmds if "osp_probe.MoveRef" in c]
        self.assertEqual(len(moves), 16 + 2 * 7)
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), 1 + 7)
        self.assertIn(f"player.setav Health {D.CELL_HEALTH_W}", cmds)
        self.assertEqual(sum(r["question"] == "health" for r in reads), 1 + 7)
        a = MACTORS[0]
        mine = [c for c in moves if f'"Fallout4.esm" {a["id"]} ' in c]
        self.assertEqual([c.split(" ")[-1] for c in mine], ["0", "1"])
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if any("MoveRef" in c for c in s.get("commands", [])))
        for c in (f'cgf "osp_probe.MoveRef" "{LOG}" "x" "Fallout4.esm" {MROWS[0]["id"]} "Fallout4.esm" '
                  f'{MROWS[1]["target"]["id"]} 1',
                  f'cgf "osp_probe.MoveRef" "{LOG}" "x" "Fallout4.esm" {MROWS[0]["id"]} "Fallout4.esm" '
                  f'{MROWS[0]["target"]["id"]} {1 - MROWS[0]["match"]}',
                  f'cgf "osp_probe.LockSet" "{LOG}" "x" "Fallout4.esm" 1 0', "coc OspLockCell00"):
            bad[k]["commands"] = [c]
            self.assertTrue(D.safety(bad, "M", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda m: m["rows"][0].update(match=2), lambda m: m["rows"][1]["target"].update(id=MROWS[0]["id"]),
                       lambda m: m["actors"][0]["moves"].reverse(), lambda m: m["actors"][0].update(rot=[0.0]),
                       lambda m: m.update(coc="bad name")):
            bad = copy()
            change(bad["m"])
            with self.assertRaises(ValueError):
                D.steps("M", bad, LOG)

    def test_outcomes(self):
        a = analyse(m_lines(), "M")
        self.assertEqual(a["verdicts"], {"timeline_move_stored_rotation_v1": "contradicts",
                                         "timeline_actor_stored_rotation_v1": "contradicts",
                                         "timeline_actor_target_rotation_v1": "contradicts",
                                         "timeline_move_match_rotation_v1": "supports"})
        self.assertEqual(a["m"]["judged"], {"references:0": 8, "references:1": 8, "actors:0": 7, "actors:1": 7})
        self.assertEqual(a["m"]["health"]["lowest"], 99000.0)
        self.assertEqual(a["m"]["by_match"]["timeline_move_stored_rotation_v1"], {"0": "supports", "1": "contradicts"})
        self.assertEqual(a["m"]["by_match"]["timeline_actor_target_rotation_v1"], {"0": "contradicts", "1": "supports"})
        self.assertEqual(a["m"]["summary"]["references:1"], dict(judged=8, kept=0, took=8))
        a = analyse(m_lines(rotate=False), "M")
        self.assertEqual(a["verdicts"]["timeline_move_stored_rotation_v1"], "supports")
        self.assertEqual(a["verdicts"]["timeline_actor_stored_rotation_v1"], "supports")
        a = analyse(m_lines(rotate=False, actor_turns=True), "M")
        self.assertEqual(a["m"]["disagreeing"]["timeline_actor_stored_rotation_v1"], [f"a{n:02d}.0" for n in range(7)])
        a = analyse(m_lines(rotate=False, unanswered=("a00.0", "a01.0")), "M")
        self.assertEqual(a["verdicts"]["timeline_actor_stored_rotation_v1"], "open")          # 5 judged with match 0
        self.assertEqual(a["verdicts"]["timeline_move_match_rotation_v1"], "contradicts")    # match 1 kept its own

    def test_the_target_gate(self):
        a = analyse(m_lines(stuck=("m00", "m02")), "M")
        miss = {x["role"]: x for x in a["m"]["not_at_target"]}
        self.assertEqual(sorted(miss), ["m00", "m02"])
        self.assertEqual(miss["m00"]["reading"], "not moved by the call (the same position right after and one second later)")
        self.assertEqual(a["m"]["judged"]["references:1"], 6)
        self.assertEqual(a["verdicts"]["timeline_move_match_rotation_v1"], "supports")      # 6 still judged
        a = analyse(m_lines(stuck=("m00", "m02", "m04")), "M")
        self.assertEqual(a["verdicts"]["timeline_move_match_rotation_v1"], "open")


class WindowsPartsTests(unittest.TestCase):
    def test_t_is_l_then_s(self):
        st, reads = D.steps("T", INPUTS, LOG)
        self.assertEqual(D.safety(st, "T", INPUTS), [])
        qs = [r["question"] for r in reads]
        self.assertLess(max(i for i, q in enumerate(qs) if q == "lockset"), qs.index("sstate"))
        self.assertEqual(len(reads), len(D.steps("L", INPUTS, LOG)[1]) + len(D.steps("S", INPUTS, LOG)[1]))
        level = [l for l in l_lines(part="T") if " player " in l]
        a = analyse(l_lines(part="T") + [l for l in s_lines(part="T") if l not in level], "T")
        self.assertEqual(set(a["verdicts"]), set(analyze_cf21.RULES_L) | {analyze_cf21.RULE_S})
        self.assertEqual(set(a["verdicts"].values()), {"supports"})
        b = analyse(l_lines(part="T") + [l for l in s_lines(wrong=("q00",), part="T") if l not in level], "T")
        self.assertEqual(b["verdicts"][analyze_cf21.RULE_S], "contradicts")

    def test_w(self):
        st, reads = D.steps("W", INPUTS, LOG)
        cmds = [c for x in st for c in x.get("commands", [])]
        self.assertIn(f"player.setav Health {D.CELL_HEALTH_W}", cmds)
        self.assertEqual(sum(r["question"] == "health" for r in reads), 1 + 12)
        self.assertEqual(sum(c.startswith("coc ") for c in cmds), 12)
        for c in (f"player.setav Health {D.CELL_HEALTH}", next(c for c in cmds if "Values" in c).replace(" 724", " 725")):
            bad = [dict(commands=[c])]
            self.assertTrue(D.safety(bad, "W", INPUTS), c)
        self.assertTrue(D.safety([dict(commands=[next(c for c in cmds if "Values" in c)])], "E", INPUTS))
        a = analyse(lines(part="W"), "W")
        self.assertEqual(a["verdicts"], {analyze_cf21.RULE_E: "supports"})
        self.assertEqual(a["e"]["health"]["lowest"], 99000.0)
        self.assertEqual(a["e"]["judged_effects"], 12)
        self.assertEqual(analyse(lines(part="W", flip=("e05",)), "W")["verdicts"][analyze_cf21.RULE_E], "contradicts")
        bad = copy()
        bad.pop("ew")
        with self.assertRaises(ValueError):
            D.steps("W", bad, LOG)


class AnalysisTests(unittest.TestCase):
    def test_every_row_agrees(self):
        a = analyse(lines())
        self.assertEqual(a["verdicts"], {"effect_start_effects_v1": "supports"})
        self.assertEqual((a["e"]["judged_effects"], a["e"]["judged_controls"], a["e"]["cells_landed"]), (9, 11, 9))

    def test_a_disagreeing_row_contradicts(self):
        for role in ("e02", "e03", "e00"):
            a = analyse(lines(flip=(role,)))
            self.assertEqual(a["verdicts"]["effect_start_effects_v1"], "contradicts", role)
            self.assertEqual(a["e"]["disagreeing"], [role])

    def test_rows_not_judged(self):
        # a dead holder and a cell that did not land are not judged: their flipped reads do not contradict
        a = analyse(lines(flip=("e02", "e05"), dead=("e02",), astray=(0xA001,)))
        rows = {r["role"]: r for r in a["e"]["rows"]}
        self.assertEqual((rows["e02"]["why"], rows["e04"]["why"], rows["e05"]["why"]),
                         ("holder dead", "cell not landed", "cell not landed"))
        self.assertEqual(a["verdicts"]["effect_start_effects_v1"], "open")       # 7 effects judged, under 8
        a = analyse(lines(dead=("e02",)))
        self.assertEqual(a["verdicts"]["effect_start_effects_v1"], "supports")   # 8 effects, 11 controls
        a = analyse(lines(dead=("e02", "e04")))
        self.assertEqual(a["verdicts"]["effect_start_effects_v1"], "open")       # 7 effects judged, under 8
        a = analyse(lines(silent=("e03",)))
        self.assertEqual({r["role"]: r["why"] for r in a["e"]["rows"] if not r["judged"]}, {"e03": "no answer"})


if __name__ == "__main__":
    unittest.main()
