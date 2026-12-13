# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF22 (docs/cf22.md): the design's commands and safety, the early check, the input checks, the plan's pins, the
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
import cf22_design as D
import analyze_cf22
import batch_registry
import experiment_core as core
import run_experiment as harness

LOG = "osp_" + "1" * 32
F, N = "Fallout4.esm", "DLCNukaWorld.esm"
CTRL = 0xE000
QUESTS = ([dict(role=f"q{n:03d}", plugin=F if n % 3 else N, quest=0xA00 + n, flagged=True, kind="judged",
                stage=10 if n % 5 == 0 else 0, startup=n % 5 == 0) for n in range(40)]
          + [dict(role=f"s{n}", plugin=F, quest=0xB00 + n, flagged=True, kind="self", stage=5, startup=True)
             for n in range(4)]
          + [dict(role=f"k{n:02d}", plugin=N, quest=0xC00 + n, flagged=False, kind="control", stage=0, startup=False)
             for n in range(10)])
CONTAINERS = [dict(role=f"c{n:02d}", ref=0xD000 + n, lists=n % 2,
                   fixed=[dict(item=0xD800 + n * 4 + k, count=k + 1) for k in range(1 + n % 3)]) for n in range(14)]
ACTORS = [dict(role=f"a{n:02d}", ref=0xF000 + n, pos=[100.0 * n, -50.5 * n, 12.25], templated=True)
          for n in range(24)]
INPUTS = dict(plugin=F, plugins={p: n for n, p in enumerate(D.MASTERS)}, quests=QUESTS, containers=CONTAINERS,
              control_item=CTRL, actors=ACTORS)


def copy():
    return json.loads(json.dumps(INPUTS))


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf22", experiment=dict(name="cf22", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf22.analyse(tmp)


def lines(moved=(), nudged=(), short=(), stray=(), listed=(), stopped=(), silent=()):
    """The engine's model on the synthetic records. moved: actors read 30 units off; nudged: actors read 0.8 off;
    short: containers whose first entry reads one short; stray: containers holding one control item; listed:
    containers whose listing shows their fixed entries; stopped: judged quests read not running; silent: tags that
    never answer."""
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
            c = r["container"]
            n = r["count"]
            if r.get("control") and c in stray:
                n = 1
            elif not r.get("control") and c in short and r["item"] == min(x["item"] for x in r_fixed(c)):
                n -= 1
            out.append(f"{t} holds {n} -1")
        elif q == "listing":
            body = " ".join(f"{f} 1" for f in r["fixed"]) if r["container"] in listed else ""
            n = len(r["fixed"]) if r["container"] in listed else 0
            out.append(f"{t} inventory 0 0.0 0 {n} {body}".rstrip() if n else f"{t} inventory 0 0.0 0 -1")
        elif q == "quest":
            run = 0 if r["role"] in stopped or r["kind"] == "control" else 1
            out.append(f"{t} queststate {run} 0 {int(r['startup'])}")
        else:
            raise AssertionError(q)
    return out


def r_fixed(role):
    c = next(x for x in CONTAINERS if x["role"] == role)
    return [dict(item=e["item"]) for e in c["fixed"]]


def verdicts(a):
    return {k: x["verdict"] for k, x in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(steps[-1], {"quit": True})
        self.assertFalse(D.safety(steps, "A", INPUTS))
        self.assertEqual({r["function"] for r in reads}, {"RefInfo", "Holds", "Inventory", "QuestState"})
        for c in commands:
            core.validate_command(c)
        harness.check_early_steps(steps)
        order = [r["question"] for r in reads]
        self.assertEqual(order[:len(ACTORS)], ["actor"] * len(ACTORS))
        self.assertEqual(order[-len(QUESTS):], ["quest"] * len(QUESTS))
        self.assertFalse([c for c in commands if not c.startswith('cgf "osp_probe.') and c not in ("ospsnap", "qqq")])

    def test_the_early_check(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        tag = {r["tag"]: r for r in reads}
        early = [s["assert_answered"] for s in steps if "assert_answered" in s]
        self.assertEqual(len(early), 1)
        self.assertEqual([tag[t]["role"] for t in early[0]["tags"]], [a["role"] for a in ACTORS[:D.BLOCK]])
        k = next(n for n, s in enumerate(steps) if "assert_answered" in s)
        first_holds = next(n for n, s in enumerate(steps) if any("osp_probe.Holds" in c for c in s.get("commands", [])))
        self.assertLess(k, first_holds)

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        for c in ('cgf "osp_probe.StageSet" "%s" "k1" "Fallout4.esm" 1824 10' % LOG,
                  'cgf "osp_probe.InventoryPlaced" "%s" "k1" "Fallout4.esm" 1824' % LOG,
                  "player.moveto 00001234", "setstage 00000714 10", "player.additem 0000000f 1"):
            bad = json.loads(json.dumps(steps))
            bad[3]["commands"] = [c]
            self.assertTrue(D.safety(bad, "A", INPUTS), c)

    def test_input_checks(self):
        for change in (lambda i: i["quests"][0].update(kind="other"),
                       lambda i: i["quests"][0].update(flagged=False),
                       lambda i: i["quests"][-1].update(flagged=True),
                       lambda i: i["quests"][1].update(stage=5),
                       lambda i: i["quests"][1].update(quest=i["quests"][2]["quest"], plugin=i["quests"][2]["plugin"]),
                       lambda i: i.update(quests=i["quests"][15:]),
                       lambda i: i["containers"][0]["fixed"].append(dict(item=CTRL, count=1)),
                       lambda i: i["containers"][0]["fixed"][0].update(count=0),
                       lambda i: i["containers"][1].update(ref=i["containers"][0]["ref"]),
                       lambda i: i.update(containers=i["containers"][:5]),
                       lambda i: i["actors"][0].update(pos=[0.0, 1.0]),
                       lambda i: i.update(actors=i["actors"][:10]),
                       lambda i: i["actors"][0].update(ref=i["containers"][0]["ref"]),
                       lambda i: i["actors"][1].update(role="a00"),
                       lambda i: i["plugins"].update({F: 1}),
                       lambda i: i.update(control_item=0)):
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
        self.assertEqual(d["cases"], dict(start=40, records=sum(len(c["fixed"]) + 1 for c in CONTAINERS),
                                          unopened=14, position=24, self=4, controls=10))

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf22.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf22", prepared=prepared, part="A", probe=pex, documents=tmp,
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
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf22", "A", D.design_digest()))
        self.assertIn("cf22", harness.PROBE_EXPERIMENTS)
        self.assertIn("cf22", harness.LEVEL_ONE_EXPERIMENTS)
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
        b = batch_registry.batches()["cf22"]
        self.assertEqual((b.label, b.parts, b.design), ("CF22", ("A",), "cf22_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(lines())
        self.assertEqual(set(verdicts(a).values()), {"confirmed"}, verdicts(a))
        v = a["verdicts"]
        self.assertEqual(v["quest_start_game_enabled_v1"]["judged"], 40)
        self.assertEqual(v["quest_start_game_enabled_v1"]["startup_done"], 8)
        self.assertEqual(v["inventory_start_records_v1"]["controls_zero"], 14)
        self.assertEqual(v["inventory_unopened_container_counts_v1"]["listing_empty"], 14)
        self.assertEqual(v["world_actor_placed_position_v1"]["largest_axis"], 0.25)
        self.assertEqual(a["reported"]["self_stopping"]["running"], 4)
        self.assertEqual(a["reported"]["controls"]["running"], 0)
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])

    def test_disagreements_refute(self):
        a = verdicts(analyse(lines(short=("c01",), stray=("c02",), listed=("c03", "c04"))))
        self.assertEqual(a["inventory_start_records_v1"], "refuted")
        self.assertEqual(a["inventory_unopened_container_counts_v1"], "refuted")
        self.assertEqual(a["world_actor_placed_position_v1"], "confirmed")

    def test_one_disagreement_is_inconclusive(self):
        a = analyse(lines(short=("c01",)))
        self.assertEqual(verdicts(a)["inventory_start_records_v1"], "inconclusive")
        self.assertEqual(a["verdicts"]["inventory_start_records_v1"]["disagreeing"],
                         [dict(container="c01", control=False, want=1, got=0)])

    def test_moved_actors_and_stopped_quests_are_never_refuted(self):
        a = analyse(lines(moved=("a01", "a02", "a03"), nudged=("a04",), stopped=("q003", "q004")))
        v = a["verdicts"]
        self.assertEqual(v["world_actor_placed_position_v1"]["verdict"], "inconclusive")
        self.assertEqual((v["world_actor_placed_position_v1"]["disagree"], v["world_actor_placed_position_v1"]["within_1"]),
                         (4, 1))
        self.assertEqual(v["quest_start_game_enabled_v1"]["verdict"], "inconclusive")
        self.assertEqual(v["quest_start_game_enabled_v1"]["not_running"], 2)

    def test_silence_is_inconclusive(self):
        _, reads = D.steps("A", INPUTS, LOG)
        quiet = {r["tag"] for r in reads if r["question"] in ("listing", "actor")}
        a = analyse(lines(silent=quiet))
        self.assertEqual(verdicts(a)["inventory_unopened_container_counts_v1"], "inconclusive")
        self.assertEqual(verdicts(a)["world_actor_placed_position_v1"], "inconclusive")
        self.assertEqual(a["verdicts"]["world_actor_placed_position_v1"]["unanswered"], 24)

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf22.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
