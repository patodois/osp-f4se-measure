# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF10 (docs/cf10.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs: part A on synthetic placed actors read loaded, part B on synthetic leveled actors over several
loads. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf10_design as D
import analyze_cf10
import harness_result
import run_experiment as harness

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0}
AVS = list(D.ATTRIBUTES) + [D.HEALTH_AV, D.ACTION_POINTS]


def actor_a(n):
    listed = {av: float(n % 3) if av in D.ATTRIBUTES else (140.0 if av == D.HEALTH_AV else 50.0) for av in AVS}
    return dict(role=f"a{n:02d}", plugin="Fallout4.esm", ref=0x6000 + n, base=0x7000 + n, level=6, acbs_flags=0x30,
                pos=[10.0 * n, 0.0, 1.0], interior=True,
                values=[dict(av=av, attribute=int(av in D.ATTRIBUTES), listed=listed[av]) for av in AVS],
                outfit=[0x8000 + n, 0x8100 + n][: 1 + n % 2])


def actor_b(n):
    entries = [dict(level=lv, id=0x9000 + lv, npc_level=lv, pc_mult=0) for lv in (1, 7, 13)]
    return dict(role=f"b{n:02d}", plugin="Fallout4.esm", ref=0x6500 + n, base=0x7500 + n, list=0x9500,
                entries=entries, pos=[0.0, 5.0 * n, 0.0],
                chance=[dict(id=0x9600 + n, lvld=25, leaves=[0xA000 + 2 * n, 0xA001 + 2 * n], certain=1)])


INPUTS = dict(plugins=PLUGINS, health="Health", health_av=D.HEALTH_AV,
              a=dict(actors=[actor_a(n) for n in range(1, 9)]),
              b=dict(coc="PlaceThree", cell=0x4444, actors=[actor_b(n) for n in range(1, 9)]))


def copy(**change):
    return dict(json.loads(json.dumps(INPUTS)), **change)


def write_run(folder, part, lines, inputs=INPUTS):
    steps, reads = D.steps(part, inputs, LOG)
    plan = dict(name="cf10", experiment=dict(name="cf10", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return analyze_cf10.analyse(tmp)


def lines_a(plus=4, unworn=(), level_off=(), ap_off=(), health_off=(), unloaded=()):
    """The predictions on the synthetic actors: attributes listed + plus, level as stored, action points listed + 60
    + 10 x agility, health listed + 60 for every actor (one level, one endurance)."""
    _, reads = D.steps("A", INPUTS, LOG)
    acts = {a["role"]: a for a in INPUTS["a"]["actors"]}
    out = []
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if q == "health":
            out.append(f"{t} values 4900 5000 0.98"); continue
        a = acts[role]
        if q == "ref":
            out.append(f"{t} ref {r['expect_ref']} 4096 0 0 {0 if role in unloaded else 1} 1.0 2.0 3.0")
        elif q == "level":
            out.append(f"{t} level {a['level'] + (1 if role in level_off else 0)}")
        elif q == "value":
            listed = {v["av"]: v["listed"] for v in a["values"]}
            if r["attribute"]:
                base = r["listed"] + plus
            elif r["av"] == D.ACTION_POINTS:
                base = r["listed"] + 60 + 10 * (listed[D.AGILITY] + plus) + (5 if role in ap_off else 0)
            else:
                base = r["listed"] + 60 + (10 if role in health_off else 0)
            out.append(f"{t} values {base:.6f} {base:.6f} 1.000000")
        elif q == "outfit":
            out.append(f"{t} holds 1 {0 if role in unworn else 1}")
    return out


def lines_b(levels=None, present=(), silent=(), cell=1):
    """One load: each actor at the level levels gives (default the first entry's) and holding its first leaf when
    its role is in present."""
    _, reads = D.steps("B", INPUTS, LOG)
    acts = {a["role"]: a for a in INPUTS["b"]["actors"]}
    out = []
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if q == "health":
            out.append(f"{t} values 4900 5000 0.98"); continue
        if q == "cell":
            out.append(f"{t} ask cell {cell} {r['expect_cell']}"); continue
        if role in silent:
            continue
        a = acts[role]
        if q == "ref":
            out.append(f"{t} ref {r['expect_ref']} 4096 0 0 1 1.0 2.0 3.0")
        elif q == "level":
            out.append(f"{t} level {(levels or {}).get(role, 1)}")
        elif q == "inventory":
            items = [(0xB000, 1, 1)] + ([(a["chance"][0]["leaves"][0], 1, 1)] if role in present else [])
            out.append(f"{t} inventory 1 12.0 30 {len(items)} " + " ".join(f"{f} {c} {e}" for f, c, e in items))
    return out


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("A", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        moves = [c for c in cmds if c.startswith("player.moveto ")]
        self.assertEqual(moves, [f"player.moveto {0x6000 + n:08x}" for n in range(1, 9)])
        self.assertFalse(any(c.startswith("coc ") for c in cmds))
        # after each move: the load's wait, then a confirmed snapshot, before any probe call
        for k, step in enumerate(st):
            if any(c.startswith("player.moveto") for c in step.get("commands", [])):
                j = k + 1
                while "wait_ms" in st[j]:
                    j += 1
                self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), D.WAIT_AFTER_LOAD)
                self.assertEqual((st[j]["commands"], st[j]["tag"][:6]), (["ospsnap"], "load-a"))
                self.assertTrue(all(c.startswith("cgf") for c in st[j + 1]["commands"]))
        self.assertEqual(sum(1 for r in reads if r["question"] == "value"), 8 * 9)
        self.assertEqual(sum(1 for r in reads if r["question"] == "outfit"), 12)
        st, reads = D.steps("B", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertEqual([c for c in cmds if c.startswith("coc ")], ["coc PlaceThree"])
        self.assertFalse(any("moveto" in c for c in cmds))
        self.assertEqual([x["tag"] for x in st if "tag" in x], ["start", "load-b"])
        self.assertEqual(sum(1 for r in reads if r["question"] == "inventory"), 8)
        for part in D.PARTS:
            st, _ = D.steps(part, INPUTS, LOG)
            self.assertEqual(D.safety(st, part, INPUTS), [])
            self.assertTrue(st[-1].get("quit"))

    def test_safety_refuses(self):
        self.assertTrue(D.safety([dict(commands=["player.moveto 00006999"])], "A", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.moveto 00006001"])], "B", INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc PlaceThree"])], "A", INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc Elsewhere"])], "B", INPUTS))
        self.assertTrue(D.safety([dict(commands=["00006001.moveto player"])], "A", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.setav Health 1"])], "A", INPUTS))
        call = f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "Fallout4.esm" 2304 1'
        self.assertTrue(D.safety([dict(commands=[call])], "A", INPUTS))
        call = f'cgf "osp_probe.Ask" "{LOG}" "k1" "ref" "Fallout4.esm" 24577 "sex" 0'
        self.assertTrue(D.safety([dict(commands=[call])], "B", INPUTS))
        call = f'cgf "osp_probe.Holds" "{LOG}" "k1" "Fallout4.esm" 24577 "Fallout4.esm" 32769'
        self.assertEqual(D.safety([dict(commands=[call])], "A", INPUTS), [])
        self.assertTrue(D.safety([dict(commands=[call])], "B", INPUTS))

    def test_input_checks(self):
        def bad(part, inputs):
            with self.assertRaises(ValueError):
                D.steps(part, inputs, LOG)
        a = json.loads(json.dumps(INPUTS["a"])); a["actors"][0]["acbs_flags"] = 0x20
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["actors"][0]["acbs_flags"] = 0x90
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["actors"][0]["values"] = a["actors"][0]["values"][:8]
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["actors"][0]["outfit"] = []
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["actors"] = a["actors"][:3]
        bad("A", copy(a=a))
        b = json.loads(json.dumps(INPUTS["b"])); b["actors"][0]["chance"][0]["lvld"] = 0
        bad("B", copy(b=b))
        b = json.loads(json.dumps(INPUTS["b"])); b["actors"][1]["chance"][0]["leaves"] = [0xA002, 0xA002]
        bad("B", copy(b=b))
        b = json.loads(json.dumps(INPUTS["b"])); b["coc"] = "two words"
        bad("B", copy(b=b))
        bad("A", copy(health_av=1))
        bad("B", copy(plugins={"Fallout4.esm": 0, "Other.esp": 9}))

    def test_describe_uses_the_per_batch_cost(self):
        d = D.describe(INPUTS)
        self.assertEqual(set(d), set(D.PARTS))
        for p in D.PARTS:
            st, _ = D.steps(p, INPUTS, LOG)
            batches = sum(1 for s in st if "commands" in s)
            self.assertEqual(d[p]["batches"], batches)
            self.assertEqual(d[p]["expected_seconds"], int(-(-(D.wait_seconds(st) + 7 * batches + 300) // 1)))
        self.assertGreater(D.describe(INPUTS, batch_cost=8)["A"]["expected_seconds"], d["A"]["expected_seconds"])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf10.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf10", prepared=prepared, cf10_part=part, probe=pex, documents=tmp,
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
        for part in D.PARTS:
            e = self.plan(part)["experiment"]
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf10", part, D.design_digest()))
        self.assertIn("cf10", harness.PROBE_EXPERIMENTS)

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
        rules = [r for r in D.RULES_A.values() if isinstance(r, str)] + list(D.RULES_A["outfit"]) + list(D.RULES_B.values())
        for rule in rules:
            self.assertIn(rule, prereg.decode())

    def test_the_command_line_takes_cf10(self):
        """The parser takes CF10 and its parts: no "invalid choice" (a refusal after parsing also exits 2)."""
        import contextlib, io
        def said(argv):
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                try:
                    harness.main(argv)
                except SystemExit:
                    pass
            return err.getvalue() + out.getvalue()
        self.assertNotIn("invalid choice", said(["CF10", "--cf10-part", "B", "--dry-run"]))
        self.assertIn("CF10-only", said(["CF9", "--cf10-part", "B", "--dry-run", "--probe", "build/x.pex"]))
        self.assertIn("invalid choice", said(["CF10", "--cf10-part", "C"]))

class PartATests(unittest.TestCase):
    def test_all_confirm(self):
        a = analyse("A", lines_a())
        self.assertEqual({k: v["verdict"] for k, v in a["verdicts"].items()},
                         {k: "confirmed" for k in a["verdicts"]})
        v = a["verdicts"]
        self.assertEqual((v[D.RULES_A["plus_four"]]["judged"], v[D.RULES_A["plus_four"]]["actors"]), (56, 8))
        self.assertEqual(v[D.RULES_A["outfit"][0]]["armours"], 12)
        self.assertEqual(v[D.RULES_A["health"]]["compared_groups"], 3)   # three endurance values among the eight
        self.assertEqual(a["reported"]["health_minus_listed"], [60.0])

    def test_listed_only_refutes_plus_four(self):
        v = analyse("A", lines_a(plus=0))["verdicts"]
        self.assertEqual((v[D.RULES_A["plus_four"]]["listed_only"], v[D.RULES_A["plus_four"]]["verdict"]),
                         (56, "refuted"))

    def test_disagreements(self):
        v = analyse("A", lines_a(unworn=("a01", "a02"), level_off=("a03",), ap_off=("a04", "a05"),
                                 health_off=("a01", "a02")))["verdicts"]   # health: one off in each of two groups
        self.assertEqual(v[D.RULES_A["outfit"][0]]["verdict"], "refuted")
        self.assertEqual(v[D.RULES_A["outfit"][1]]["verdict"], "refuted")
        self.assertEqual(v[D.RULES_A["level"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES_A["action_points"]]["verdict"], "refuted")
        self.assertEqual((v[D.RULES_A["health"]]["disagree"], v[D.RULES_A["health"]]["verdict"]), (2, "refuted"))

    def test_an_actor_not_loaded_is_not_judged(self):
        unloaded = tuple(f"a{n:02d}" for n in range(1, 6))
        v = analyse("A", lines_a(unloaded=unloaded))["verdicts"]
        self.assertEqual((v[D.RULES_A["plus_four"]]["judged"], v[D.RULES_A["plus_four"]]["verdict"]), (21, "inconclusive"))
        self.assertEqual(v[D.RULES_A["outfit"][0]]["judged"], 3)


class PartBTests(unittest.TestCase):
    def across(self, loads):
        out = []
        for kw in loads:
            out.append(analyse("B", lines_b(**kw)))
        return analyze_cf10.across(out)

    def test_eight_loads_confirm(self):
        roles = [f"b{n:02d}" for n in range(1, 9)]
        # 48 of 64 present (0.75), levels on the list's entries
        loads = [dict(present=roles[:6], levels={"b01": 7, "b02": 13}) for _ in range(8)]
        a = self.across(loads)
        v = a["verdicts"]
        self.assertEqual(a["loads"], 8)
        self.assertEqual((v[D.RULES_B["entry"]]["judged"], v[D.RULES_B["entry"]]["verdict"]), (64, "confirmed"))
        self.assertEqual(v[D.RULES_B["entry"]]["entries_seen"], [0, 1, 2])
        g = v[D.RULES_B["chance"]]["groups"]["25"]
        self.assertEqual((g["trials"], g["present"], g["inside"]), (64, 48, True))
        self.assertEqual(v[D.RULES_B["chance"]]["verdict"], "confirmed")

    def test_always_present_refutes_the_chance(self):
        roles = [f"b{n:02d}" for n in range(1, 9)]
        v = self.across([dict(present=roles) for _ in range(8)])["verdicts"]
        self.assertEqual(v[D.RULES_B["chance"]]["verdict"], "refuted")

    def test_levels_off_the_list_refute_the_pick(self):
        v = self.across([dict(present=["b01"] * 1, levels={"b01": 2, "b02": 3}) for _ in range(5)])["verdicts"]
        self.assertEqual((v[D.RULES_B["entry"]]["no_entry"], v[D.RULES_B["entry"]]["verdict"]), (10, "refuted"))

    def test_a_load_not_reached_and_too_few_loads(self):
        roles = [f"b{n:02d}" for n in range(1, 9)]
        a = self.across([dict(present=roles[:6])] * 4 + [dict(present=roles[:6], cell=0)])
        self.assertEqual(a["loads"], 4)
        self.assertEqual({k: x["verdict"] for k, x in a["verdicts"].items()},
                         {r: "inconclusive" for r in D.RULES_B.values()})

    def test_the_command_line_across(self):
        roles = [f"b{n:02d}" for n in range(1, 9)]
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            for k in range(5):
                run = Path(tmp)/f"r{k}"; run.mkdir(); write_run(run, "B", lines_b(present=roles[:6])); runs.append(str(run))
                self.assertEqual(analyze_cf10.main([str(run)]), 0)
            out = Path(tmp)/"across.json"
            self.assertEqual(analyze_cf10.main(["across", str(out)] + runs), 0)
            self.assertEqual(json.loads(out.read_text())["loads"], 5)


class SummaryTests(unittest.TestCase):
    def run_of(self, folder, part, lines):
        folder.mkdir()
        write_run(folder, part, lines)
        plan = json.loads((folder / "plan.json").read_text())
        plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
        (folder / "plan.json").write_text(json.dumps(plan))
        (folder / "result.json").write_text(json.dumps(dict(success=True)))
        (folder / "ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"),
                                                           f4se=dict(version="0.6.23"))))
        analyze_cf10.analyse(folder)
        return folder

    def test_part_a_by_itself_and_part_b_across_its_launches(self):
        roles = [f"b{n:02d}" for n in range(1, 9)]
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            a = self.run_of(d / "A", "A", lines_a())
            b = [self.run_of(d / f"B{k}", "B", lines_b(present=roles[:6])) for k in range(5)]
            s = harness_result.build_cf10([a] + b, "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(s["verdicts"], dict({r: "confirmed" for r in D.RULES_A.values() if isinstance(r, str)},
                                                 **{r: "confirmed" for r in D.RULES_A["outfit"]},
                                                 **{r: "confirmed" for r in D.RULES_B.values()}))
            self.assertEqual((s["models"]["B"]["launches"], len(s["models"]["B"]["loads"])), (5, 5))
            self.assertEqual(len(s["evidence_sha256"]), 6 * 5)  # no harness.jsonl in a synthetic run
            # Too few launches leave part B open; part A stands by itself.
            s = harness_result.build_cf10([a] + b[:4], "windows", "0123abc", "2026-12-13")
            self.assertEqual({s["verdicts"][r] for r in D.RULES_B.values()}, {"inconclusive"})
            with self.assertRaisesRegex(ValueError, "two runs"):
                harness_result.build_cf10([a, a], "windows", "0123abc", "2026-12-13")
            (b[0] / "result.json").write_text(json.dumps(dict(success=False)))
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result.build_cf10([a] + b, "windows", "0123abc", "2026-12-13")


if __name__ == "__main__":
    unittest.main()
