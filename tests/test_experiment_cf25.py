# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF25 (docs/cf25.md): the design's commands and safety, the early check, the input checks, the plan's pins, the
declaration, and the analysis of synthetic probe logs answering as the engine's model predicts or not. Synthetic
records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf25_design as D
import analyze_cf25
import batch_registry
import experiment_core as core
import run_experiment as harness

LOG = "osp_" + "1" * 32
F, R, N = "Fallout4.esm", "DLCRobot.esm", "DLCNukaWorld.esm"
CTRL = dict(plugin=F, item=0xE000)
ACTORS = ([dict(role=f"a{n:02d}", plugin=R if n % 2 else N, ref=0xF000 + n, pos=[100.0 * n, -50.5 * n, 12.25],
                package="none" if n < 4 else "travel", judged=True) for n in range(8)]
          + [dict(role=f"m{n:02d}", plugin=N, ref=0xF100 + n, pos=[3.0 * n, 7.5, -2.0], package="master", judged=False)
             for n in range(12)])
HOLDERS = [dict(role=f"h{n:02d}", plugin=F if n % 2 else R, ref=0xD000 + n, template_inventory_bit=True, shared=1,
                fixed=[dict(plugin=F, item=0xD800 + n * 4 + k, count=1) for k in range(1 + n % 2)]) for n in range(5)]
INPUTS = dict(plugins={p: n for n, p in enumerate(D.MASTERS)}, actors=ACTORS, holders=HOLDERS, control_item=CTRL)


def copy():
    return json.loads(json.dumps(INPUTS))


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf25", experiment=dict(name="cf25", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf25.analyse(tmp)


def lines(moved=(), nudged=(), short=(), stray=(), silent=()):
    """The engine's model on the synthetic records. moved: actors read 30 units off; nudged: actors read 0.8 off;
    short: holders whose entries read 0; stray: holders holding one control item; silent: tags that never answer."""
    _, reads = D.steps("A", INPUTS, LOG)
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if t in silent:
            continue
        if q == "actor":
            d = 30.0 if r["role"] in moved else 0.8 if r["role"] in nudged else 0.25
            x, y, z = r["pos"]
            out.append(f"{t} ref {r['expect_ref']} 77 99 0 0 {x + d} {y} {z}")
        elif q == "holds":
            n = r["count"]
            if r.get("control") and r["holder"] in stray:
                n = 1
            elif not r.get("control") and r["holder"] in short:
                n = 0
            out.append(f"{t} holds {n} -1")
        else:
            raise AssertionError(q)
    return out


def verdicts(a):
    return {k: x["verdict"] for k, x in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(steps[-1], {"quit": True})
        self.assertFalse(D.safety(steps, "A", INPUTS))
        self.assertEqual({r["function"] for r in reads}, {"RefInfo", "Holds"})
        for c in commands:
            core.validate_command(c)
        harness.check_early_steps(steps)
        order = [r["question"] for r in reads]
        self.assertEqual(order[:len(ACTORS)], ["actor"] * len(ACTORS))
        self.assertEqual([r["judged"] for r in reads[:8]], [True] * 8)
        self.assertFalse([c for c in commands if not c.startswith('cgf "osp_probe.') and c not in ("ospsnap", "qqq")])
        # every form by its own plugin
        self.assertIn('"DLCRobot.esm" %d' % 0xF001, " ".join(commands))

    def test_the_early_check(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        tag = {r["tag"]: r for r in reads}
        early = [s["assert_answered"] for s in steps if "assert_answered" in s]
        self.assertEqual(len(early), 1)
        self.assertEqual([tag[t]["role"] for t in early[0]["tags"]], [a["role"] for a in ACTORS[:D.BLOCK]])

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        for c in ('cgf "osp_probe.Inventory" "%s" "k1" "Fallout4.esm" 1824' % LOG,
                  'cgf "osp_probe.QuestState" "%s" "k1" "Fallout4.esm" 1824 0' % LOG,
                  "player.moveto 00001234", "setstage 00000714 10", "player.additem 0000000f 1"):
            bad = json.loads(json.dumps(steps))
            bad[3]["commands"] = [c]
            self.assertTrue(D.safety(bad, "A", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda i: i["actors"][0].update(package="other"),
                       lambda i: i["actors"][0].update(judged=False),
                       lambda i: i["actors"][-1].update(judged=True),
                       lambda i: i.update(actors=i["actors"][1:]),
                       lambda i: i.update(actors=i["actors"][8:] + i["actors"][:8]),
                       lambda i: i["actors"][0].update(pos=[0.0, 1.0]),
                       lambda i: i["actors"][0].update(plugin="Other.esp"),
                       lambda i: i["actors"][1].update(ref=i["actors"][0]["ref"], plugin=i["actors"][0]["plugin"]),
                       lambda i: i["actors"][1].update(role="a00"),
                       lambda i: i["holders"][0]["fixed"].append(dict(CTRL, count=1)),
                       lambda i: i["holders"][0]["fixed"][0].update(count=0),
                       lambda i: i["holders"][0].pop("shared"),
                       lambda i: i["holders"][1].update(ref=i["holders"][0]["ref"], plugin=i["holders"][0]["plugin"]),
                       lambda i: i["plugins"].update({F: 1}),
                       lambda i: i.update(control_item=dict(plugin=F, item=0))):
            i = copy()
            change(i)
            with self.assertRaises(ValueError):
                D.check_inputs(i)
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["timeout_seconds"], 60 * (d["budget_minutes"] + 4))
        self.assertEqual(d["cases"], dict(position=8, reported_actors=12, holders=5,
                                          entries=sum(len(h["fixed"]) + 1 for h in HOLDERS)))

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf25.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf25", prepared=prepared, part="A", probe=pex, documents=tmp,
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
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf25", "A", D.design_digest()))
        self.assertIn("cf25", harness.PROBE_EXPERIMENTS)
        self.assertIn("cf25", harness.LEVEL_ONE_EXPERIMENTS)
        self.assertTrue(any("assert_answered" in s for s in p["steps"]))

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
        for rule in D.RULES.values():
            self.assertIn(rule, text)
        self.assertNotIn(chr(0x2014), text)
        self.assertNotIn(chr(0x2013), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf25"]
        self.assertEqual((b.label, b.parts, b.design), ("CF25", ("A",), "cf25_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(lines())
        self.assertEqual(verdicts(a), {"world_actor_placed_position_v2": "confirmed"})
        v = a["verdicts"]["world_actor_placed_position_v2"]
        self.assertEqual((v["judged"], v["largest_axis"]), (8, 0.25))
        r = a["reported"]
        self.assertEqual((r["master_package_template"]["judged"], r["master_package_template"]["disagree"]), (12, 0))
        self.assertEqual(r["by_package"], {"master at its position": 12, "none at its position": 4,
                                           "travel at its position": 4})
        self.assertEqual((r["holders"]["equal"], r["holders"]["controls_zero"]), (r["holders"]["cases"], 5))
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])

    def test_the_master_kind_is_reported_never_judged(self):
        a = analyse(lines(moved=("m01", "m02", "m03"), short=("h01",), stray=("h02",)))
        self.assertEqual(verdicts(a)["world_actor_placed_position_v2"], "confirmed")
        r = a["reported"]
        self.assertEqual(r["master_package_template"]["disagree"], 3)
        self.assertEqual(r["by_package"]["master elsewhere"], 3)
        self.assertEqual(len(r["holders"]["differing"]), 2 + 1)

    def test_disagreements(self):
        a = analyse(lines(moved=("a01", "a05")))
        self.assertEqual(verdicts(a)["world_actor_placed_position_v2"], "refuted")
        a = analyse(lines(nudged=("a02",)))
        v = a["verdicts"]["world_actor_placed_position_v2"]
        self.assertEqual((v["verdict"], v["disagree"], v["within_1"]), ("inconclusive", 1, 1))
        self.assertEqual(v["disagreeing"][0]["package"], "none")

    def test_silence_is_inconclusive(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = analyse(lines(silent={reads[0]["tag"]}))
        self.assertEqual(verdicts(a)["world_actor_placed_position_v2"], "inconclusive")
        self.assertEqual(a["verdicts"]["world_actor_placed_position_v2"]["unanswered"], 1)

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf25.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
