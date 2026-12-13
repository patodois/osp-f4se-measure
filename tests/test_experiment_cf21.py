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
INPUTS = dict(plugin="Fallout4.esm", plugins={"Fallout4.esm": 0}, health="Health", e=dict(rows=ROWS))


def copy():
    return json.loads(json.dumps(INPUTS))


def lines(flip=(), dead=(), astray=(), silent=()):
    _, reads = D.steps("E", INPUTS, LOG)
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "level":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "landed":
            cell = 0x9999 if r["cell"] in astray else r["cell"]
            out.append(f"{t} angle 20 {cell} 1 2 3 0 0 90 1")
        elif r["role"] in silent:
            continue
        else:
            has = r["expect"] ^ (r["role"] in flip)
            actor = 20 if r["at"] == "save" else 0xB000
            out.append(f"{t} haseffect {actor} {has} {int(r['role'] in dead)} 1")
    return out


def analyse(text_lines):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        st, reads = D.steps("E", INPUTS, LOG)
        plan = dict(name="cf21", experiment=dict(name="cf21", part="E", design_version=D.VERSION,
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
        self.assertEqual((b.label, b.parts, b.hits_parts, b.design), ("CF21", ("E",), (), "cf21_design"))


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
