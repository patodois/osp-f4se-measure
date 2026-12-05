# SPDX-License-Identifier: MIT OR Apache-2.0
"""AL1 (docs/al1.md): the design's commands and their closed patterns, the private input's checks, the plan and the
analysis of a synthetic log. Synthetic records only."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import al1_design
import analyze_al1
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2
ORDER = {"Fallout4.esm": 0, "Test.esm": 1}


def cand(ref, seq, x, y, world=0x3C, interior=False):
    return dict(ref=ref, seq=seq, pos=[x, y, 0.0], cell=0x50, interior=interior, world=world)


def target(role, row, kind, quest, alias, status, refs=(), plugin="Fallout4.esm", candidates=None, **more):
    t = dict(role=role, row=row, kind=kind, plugin=plugin, quest=quest, alias=alias,
             engine=dict(status=status, refs=list(refs)), quest_start_game_enabled=True, alias_flags=0, **more)
    if candidates is not None:
        t["candidates"] = candidates
    return t


PARENT = [0x301, 0x303, 0x302, 0x1000304]
SEVERAL = [cand(0x401, 2, 100000.0, 100000.0), cand(0x402, 0, 5000.0, 5000.0), cand(0x403, 1, 1000.0, 1000.0),
           cand(0x404, 3, 0.0, 0.0, interior=True, world=0)]
INPUTS = dict(
    plugin_files=list(ORDER), load_order=ORDER, start_cell="TestStart",
    targets=[
        target("parent_collection", 1, "collection", 0x101, 62, "several", PARENT, fill="search",
               candidates=[cand(r, s, 0.0, 0.0) for r, s in zip(PARENT, (3, 0, 2, 1))]),
        target("addon_a_collection", 2, "collection", 0x102, 0, "one", [0x1000305], plugin="Test.esm",
               fill="search", candidates=[cand(0x1000305, 9, 0.0, 0.0)]),
        target("addon_open_collection", 2, "collection", 0x103, 84, "open", [0x1000304], plugin="Test.esm",
               fill="search", open_candidates=1),
        target("several_a", 3, "ref", 0x104, 3, "several", [c["ref"] for c in SEVERAL], fill="search",
               candidates=SEVERAL),
        target("one_a", 4, "ref", 0x105, 0, "one", [0x501], fill="search", candidates=[cand(0x501, 5, 0.0, 0.0)]),
        target("unique", 5, "ref", 0x106, 1, "one", [0x601], fill="unique actor"),
        target("created", 5, "ref", 0x107, 18, "created", [], fill="created", created_base=0x701, created_at=0x702),
        target("external", 5, "ref", 0x108, 16, "one", [0x801], fill="external", source="external_source"),
        target("external_source", 5, "ref", 0x109, 0, "one", [0x801], fill="unique actor"),
    ],
    loaded=[dict(role="at_one_a", row=4, move=dict(moveto=0x501), start=[dict(target="one_a", restart=0)],
                 reads=["one_a"], at=dict(world=0, interior=True, pos=[0.0, 0.0, 0.0])),
            dict(role="outside_a", row=3, move=dict(moveto=0x403), start=[dict(target="several_a", restart=1)],
                 reads=["several_a"], at=dict(world=0x3C, interior=False, pos=[1000.0, 1000.0, 0.0]))],
    cluster=[dict(role="cluster_1", row=3, move=dict(moveto=0x402, setpos=[1000.0, 1000.0, 64.0]),
                  start=[dict(target="several_a", restart=1)], reads=["several_a"],
                  at=dict(world=0x3C, interior=False, pos=[1000.0, 1000.0, 0.0])),
             dict(role="cluster_2", row=3, move=dict(setpos=[5000.0, 5000.0, 64.0]),
                  start=[dict(target="several_a", restart=1)], reads=["several_a"],
                  at=dict(world=0x3C, interior=False, pos=[5000.0, 5000.0, 0.0]))],
    b=dict(holder=0x901,
           globals=dict(global_a=dict(id=0x911, edid="TestEpicA", record_value=10.0, constant=True, second_value=100),
                        global_b=dict(id=0x912, edid="TestEpicB", record_value=100.0, constant=True, second_value=0)),
           set_test=dict(global_role="global_a", native_value=50),
           pairs=[dict(role="pair_1", kind="weapon", global_role="global_b", draws=200,
                       with_lvsg=dict(plugin="Fallout4.esm", id=0x921), without=dict(plugin="Fallout4.esm", id=0x922)),
                  dict(role="pair_2", kind="armour", global_role="global_a", draws=200,
                       with_lvsg=dict(plugin="Fallout4.esm", id=0x923), without=dict(plugin="Test.esm", id=0x924))]))


def commands(part):
    steps, reads = al1_design.steps(part, INPUTS, LOG)
    return steps, reads, [c for s in steps for c in s.get("commands", [])]


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in al1_design.PARTS:
            steps, reads, cmds = commands(part)
            for c in cmds:
                core.validate_command(c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            for c in cmds:  # at most 8 arguments after the function's name (10 never ran)
                if c.startswith("cgf "):
                    self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 2, 8, c)
            # A call that changes the game is alone in its batch (with its mark).
            for s in steps:
                changers = [c for c in s.get("commands", []) if re.search(r'"osp_probe\.(DrawsValue|SetGlobal)"', c)]
                if changers:
                    self.assertEqual(len([c for c in s["commands"] if '"osp_probe.Mark"' not in c]), 1, s)

    def test_part_a(self):
        steps, reads, cmds = commands("A")
        phases = [r["phase"] for r in reads if r["question"] == "alias"]
        self.assertEqual(phases.count("t0"), len(INPUTS["targets"]))
        self.assertEqual(phases.count("t300"), len(INPUTS["targets"]))
        self.assertIn("player.moveto 00000501", cmds)
        self.assertIn("player.moveto 00000403", cmds)
        self.assertIn(f'cgf "osp_probe.RefInfo" "{LOG}" "k36" "Fallout4.esm" {0x501}', cmds)
        self.assertIn(f'cgf "osp_probe.StartQuest" "{LOG}" "k44" "Fallout4.esm" {0x104} 1 3 1', cmds)
        self.assertEqual([r["aliases"] for r in reads if r["question"] == "start"], [{"0": "one_a"}, {"3": "several_a"}])
        self.assertFalse([c for c in cmds if re.match(r"[0-9a-f]{8}\.", c)])  # no reference prefix
        starts = [(r["target"], r["restart"]) for r in reads if r["question"] == "start"]
        self.assertEqual(starts, [("one_a", 0), ("several_a", 1)])
        self.assertIn(f'cgf "osp_probe.AliasCollection" "{LOG}" "k2" "Fallout4.esm" {0x101} 62', cmds)
        self.assertIn(f'cgf "osp_probe.AliasRef" "{LOG}" "k5" "Fallout4.esm" {0x104} 3', cmds)
        self.assertFalse([r for r in reads if r["question"] == "draws"])
        # t0 to t300: at least 300 s of waits between the first and the last read of the phase.
        self.assertEqual(al1_design.startup_lines(INPUTS), ["coc TestStart"])
        self.assertGreaterEqual(al1_design.wait_seconds(steps), 300)

    def test_part_b_and_pilot(self):
        steps, reads, cmds = commands("B")
        d = [(r["pair"], r["side"], r["draws"], r["phase"]) for r in reads if r["question"] == "draws"]
        self.assertEqual(d, [("pair_1", "with_lvsg", 200, "record value"), ("pair_1", "without", 200, "record value"),
                             ("pair_2", "with_lvsg", 200, "record value"), ("pair_2", "without", 200, "record value"),
                             ("pair_1", "with_lvsg", 200, "second value"), ("pair_2", "with_lvsg", 200, "second value")])
        self.assertIn("set TestEpicA to 100", cmds)
        self.assertIn("set TestEpicB to 0", cmds)
        self.assertIn(f'cgf "osp_probe.SetGlobal" "{LOG}" "k8" "Fallout4.esm" {0x911} 50', cmds)
        self.assertLess(cmds.index(f'cgf "osp_probe.SetGlobal" "{LOG}" "k8" "Fallout4.esm" {0x911} 50'),
                        cmds.index("set TestEpicA to 100"))
        self.assertIn(f'cgf "osp_probe.DrawsValue" "{LOG}" "k7" "Fallout4.esm" {0x901} "Test.esm" {0x924} 200', cmds)
        self.assertFalse([r for r in reads if r["question"] == "alias"])
        steps, reads, cmds = commands("P")
        self.assertTrue(all(r["draws"] == al1_design.PILOT_DRAWS for r in reads if r["question"] == "draws"))
        self.assertEqual([r["target"] for r in reads if r["question"] == "start"], ["one_a"])
        self.assertEqual(set(al1_design.describe(INPUTS)), {"P", "A", "B", "C"})
        self.assertEqual(len(al1_design.design_digest()), 64)

    def test_part_c(self):
        steps, reads, cmds = commands("C")
        moves = [c for c in cmds if c.startswith("player.")]
        self.assertEqual(moves, ["player.moveto 00000402", "player.setpos x 1000.0", "player.setpos y 1000.0",
                                 "player.setpos z 64.0", "player.setpos x 5000.0", "player.setpos y 5000.0",
                                 "player.setpos z 64.0"])
        self.assertEqual([(r["case"], r["restart"]) for r in reads if r["question"] == "start"],
                         [("cluster_1", 1), ("cluster_2", 1)])
        self.assertEqual(al1_design.startup_lines(INPUTS), ["coc TestStart"])
        bad = json.loads(json.dumps(INPUTS)); bad["cluster"][0]["move"]["setpos"] = [1.0, 2.0]
        with self.assertRaises(ValueError):
            al1_design.steps("C", bad, LOG)

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS)); bad["b"]["pairs"][0]["draws"] = 199
        with self.assertRaisesRegex(ValueError, "200"):
            al1_design.steps("B", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["targets"][0]["plugin"] = "Other.esm"
        with self.assertRaises(ValueError):
            al1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["loaded"][0]["move"] = dict(coc="bad name")
        with self.assertRaises(ValueError):
            al1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["b"]["globals"]["global_b"]["second_value"]
        with self.assertRaisesRegex(ValueError, "second value"):
            al1_design.steps("B", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["loaded"][0]["move"] = dict(moveto=0)
        with self.assertRaises(ValueError):
            al1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["b"]
        with self.assertRaises(ValueError):
            al1_design.steps("B", bad, LOG)
        with self.assertRaises(ValueError):
            al1_design.steps("D", INPUTS, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["cluster"]
        with self.assertRaisesRegex(ValueError, "cluster"):
            al1_design.steps("C", bad, LOG)
        for bad_command in (f'cgf "osp_probe.AliasRef" "{LOG}" "k1" "Fallout4.esm" 1',
                            f'cgf "osp_probe.DrawsValue" "{LOG}" "k1" "Fallout4.esm" 1 "Fallout4.esm" 2',
                            f'cgf "osp_probe.StartQuest" "{LOG}" "k1" "Fallout4.esm" 1'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class PlanTests(unittest.TestCase):
    def plan(self, part):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"al1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="al1", prepared=prepared, al1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        e = self.plan("A")["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("al1", "A", al1_design.design_digest()))
        self.assertTrue(e["from_menu"])
        self.assertEqual(e["startup_lines"], ["coc TestStart"])
        self.assertEqual(e["load_order"], {"fallout4.esm": 0, "test.esm": 1})
        e = self.plan("B")["experiment"]
        self.assertFalse(e["from_menu"])
        self.assertEqual(e["startup_lines"], [])
        self.assertIn("al1", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["C1", "--al1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["AL1", "--dry-run"])  # no --probe


def write_run(folder, part, lines):
    steps, reads = al1_design.steps(part, INPUTS, LOG)
    plan = dict(name="al1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="al1", part=part, design_version=al1_design.VERSION,
                                design_sha256=al1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64),
                                from_menu=part in al1_design.FROM_MENU))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/05/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def ref_text(ref, base=7, loaded=1):
    signed = ref - (1 << 32) if ref >= 1 << 31 else ref
    return f"{signed} {base} 80 0 {loaded} 1.0 2.0 3.0"


def alias_answer(r, t, phase_order):
    """A game that agrees with the engine (the parent collection in placement order; several_a the closest)."""
    tag = r["tag"]
    if t["kind"] == "collection":
        refs = t["engine"]["refs"]
        if t["role"] == "parent_collection":
            seq = {c["ref"]: c["seq"] for c in t["candidates"]}
            refs = sorted(refs, key=seq.get)
        return ([f"{tag} collection 1 20 {len(refs)}"] + [f"{tag} member {i} {ref_text(x)}" for i, x in enumerate(refs)]
                + [f"{tag} collectionend {len(refs)}"])
    if t["fill"] == "created":
        return [f"{tag} aliasref 1 10 {ref_text(0xFF000123, base=t['created_base'])}"]
    if t["row"] in (3, 4) and not r["phase"].startswith("after"):
        return [f"{tag} aliasref 0 0 0"]
    if t["row"] == 3:
        return [f"{tag} aliasref 1 0 {ref_text(0x403)}"]
    return [f"{tag} aliasref 1 0 {ref_text(t['engine']['refs'][0])}"]


def draw_answer(r, k):
    """pair_1: with LVSG at its record value worth more half the time; pair_2: the same everywhere."""
    if r["kind"] == "weapon":
        value = 100 + (50 if r["side"] == "with_lvsg" and r["phase"] == "record value" and k % 2 else 0)
        return f"{r['tag']} vdraw {k} {value + 30} 5.5 30 60 1 {0x931} 2 {0x941} 1 {0x931} 60"
    item = 0x951 + k % 3
    return f"{r['tag']} vdraw {k} {20 + k % 3} 3.0 0 0 0 1 {item} 1"


def lines_for(part):
    steps, reads = al1_design.steps(part, INPUTS, LOG)
    targets = {t["role"]: t for t in INPUTS["targets"]}
    lines = []
    for r in reads:
        t = r["tag"]
        q = r["question"]
        if q == "alias":
            lines += alias_answer(r, targets[r["target"]], None)
        elif q == "clock":
            lines.append(f"{t} clock 100.5 0.42")
        elif q == "where":
            lines.append(f"{t} player 1000.0 1000.0 0.0 0 0 0 1")
        elif q == "start":
            lines.append(f"{t} start {r['restart']} {1 if r['restart'] else -1} 1 1 0")
            for alias, role in r["aliases"].items():
                ref = 0x403 if role == "several_a" else targets[role]["engine"]["refs"][0]
                lines.append(f"{t} startref {alias} {ref_text(ref)}")
        elif q == "global":
            # SetValue leaves the constant global; the console's set changes it.
            v = r["asked"] if r["phase"] == "after console set" else (
                100.0 if r["phase"] == "after the set test" and r["global_role"] == "global_a" else
                0.0 if r["phase"] == "after the set test" else 10.0 if r["global_role"] == "global_a" else 100.0)
            lines.append(f"{t} global {v}")
        elif q == "setglobal":
            lines.append(f"{t} setglobal 10.0 10.0")
        elif q == "candidate":
            lines.append(f"{t} ref {ref_text(0x501)}")
        elif q == "draws":
            lines.append(f"{t} vdrawstart 1 5.0 0")
            lines += [draw_answer(r, k) for k in range(r["draws"])]
            lines.append(f"{t} vdrawend {r['draws']} 1 9.0")
    return lines


def cluster_lines():
    steps, reads = al1_design.steps("C", INPUTS, LOG)
    lines = []
    for r in reads:
        t = r["tag"]
        if r["question"] == "where":
            p = (1000.0, 1000.0) if r["phase"].endswith("cluster_1") else (5000.0, 5000.0)
            lines.append(f"{t} player {p[0]} {p[1]} 0.0 0 0 0 1")
        elif r["question"] == "start":
            ref = 0x403 if r["case"] == "cluster_1" else 0x402
            lines += [f"{t} start 1 1 1 1 10", f"{t} startref 3 {ref_text(ref)}"]
        elif r["question"] == "alias":
            lines.append(f"{t} aliasref 1 10 0")
        elif r["question"] == "clock":
            lines.append(f"{t} clock 1.0 0.5")
    return lines


class AnalysisTests(unittest.TestCase):
    def test_part_c(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, "C", cluster_lines())
            a = analyze_al1.analyse(tmp)
            v = a["verdicts"]
            self.assertEqual(set(v), {"several_a at cluster_1", "several_a at cluster_2"})
            self.assertIn("closest to the player", v["several_a at cluster_1"]["labels"])
            self.assertIn("closest to the player", v["several_a at cluster_2"]["labels"])
            self.assertIn("engine first among the loaded", v["several_a at cluster_2"]["labels"])

    def test_part_a(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, "A", lines_for("A"))
            a = analyze_al1.analyse(tmp)
            self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
            v = {k: x["verdict"] for k, x in a["verdicts"].items()}
            self.assertEqual(v["parent_collection"], "confirmed, other order")
            row = next(r for r in a["alias_rows"] if r["target"] == "parent_collection" and r["phase"] == "t300")
            self.assertEqual(row["order"], ["placement order"])
            self.assertEqual(v["addon_a_collection"], "confirmed")
            self.assertEqual(v["addon_open_collection"], "reported")
            self.assertEqual(v["one_a"], "confirmed")
            self.assertEqual(v["unique"], "confirmed")
            self.assertEqual(v["created"], "confirmed")
            self.assertEqual(v["external"], "confirmed")
            # 0x402 and 0x403 are within two cells of the player (0x402 first by the engine and by placement),
            # 0x401 is far, 0x404 an interior: the game's 0x403 is only the closest.
            self.assertEqual(a["verdicts"]["several_a"]["labels"], ["closest to the player"])
            self.assertEqual(a["verdicts"]["several_a"]["verdict"], "fits closest to the player")
            self.assertEqual(a["verdicts"]["several_a"]["phase"], "start outside_a")
            self.assertEqual(a["verdicts"]["one_a"], dict(row=4, phase="start at_one_a", verdict="confirmed"))
            before = next(r for r in a["alias_rows"] if r["target"] == "one_a" and r["phase"] == "before at_one_a")
            self.assertEqual(before["candidate"], dict(found=True, loaded=1, disabled=0, moved_from_record=3.7,
                                                       player_distance=1412.1))
            t0 = next(r for r in a["alias_rows"] if r["target"] == "one_a" and r["phase"] == "t0")
            self.assertEqual(t0["verdict"], "open: empty, quest not running")

    def test_part_b_and_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            b_run = tmp/"b"; b_run.mkdir()
            write_run(b_run, "B", lines_for("B"))
            b = analyze_al1.analyse(b_run)
            rows = {(x["pair"], x["phase"]): x for x in b["draws"]}
            self.assertEqual(rows[("pair_1", "record value")]["verdict"], "differs")
            self.assertLess(rows[("pair_1", "record value")]["measures"]["value_without_ammo"]["p"], 0.001)
            self.assertTrue(rows[("pair_1", "record value")]["measures"]["items"]["same"])
            self.assertEqual(rows[("pair_1", "record value")]["with_lvsg"]["mean_ammo_count"], 60)
            self.assertEqual(rows[("pair_2", "record value")]["verdict"], "no difference seen")
            self.assertEqual(rows[("pair_2", "second value")]["against_record_value"]["verdict"], "no difference seen")
            self.assertEqual(rows[("pair_1", "second value")]["against_record_value"]["verdict"], "differs")
            self.assertEqual(rows[("pair_1", "second value")]["global_read_back"], 0.0)
            self.assertEqual(rows[("pair_1", "record value")]["value_sees_instances"], 2)
            self.assertEqual(b["set_test"]["verdict"], dict(setvalue="unchanged", console="changed"))
            a_run = tmp/"a"; a_run.mkdir()
            write_run(a_run, "A", lines_for("A"))
            analyze_al1.analyse(a_run)
            data = harness_result.build_al1([a_run, b_run], "windows", "0123abc", "2026-12-05")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["verdicts"]["row_1_parent_collection"], "confirmed, other order")
            self.assertEqual(data["verdicts"]["lvsg_pair_1_global_100.0"], "differs")
            self.assertEqual(data["verdicts"]["constant_global_setvalue"], "unchanged")
            self.assertEqual(data["verdicts"]["constant_global_console_set"], "changed")
            self.assertEqual(data["verdicts"]["lvsg_pair_1_global_0_against_100.0"], "differs")
            text = json.dumps({k: v for k, v in data.items() if k not in ("evidence_sha256", "plugin_dll_sha256")})
            text = re.sub(r"[0-9a-f]{64}", "", text)
            for ident in (0x403, 0x301, 0xFF000123, 0x931):
                self.assertNotIn(str(ident), text)


if __name__ == "__main__":
    unittest.main()
