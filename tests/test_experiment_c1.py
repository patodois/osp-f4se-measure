# SPDX-License-Identifier: MIT OR Apache-2.0
"""C1 (docs/c1.md): the design's commands and their closed patterns, the
private input's checks, the plan and the analysis of a synthetic log.
Synthetic records only."""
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
import c1_design
import analyze_c1
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def actor(base, sex, snam, prkr=(), kwda=(), ref=None):
    out = dict(base=base, sex_bit=sex, acbs_flags=0, snam={str(k): v for k, v in snam.items()}, prkr=list(prkr),
               kwda=list(kwda), race_kwda=[0x901, 0x902])
    if ref:
        out["ref"] = ref
    return out


FACTIONS = dict(player_listed=0x201, dc_listed=0x202, npc_listed=0x203, neg=0x204, unlisted=0x205)


def lst(i, entries, **more):
    out = dict(id=0x400 + i, lvld=0, lvlm=0, lvlf=0, lvlg=None, llkc=0, lvsg=[], onam=0, entries=entries)
    out.update(more)
    return out


INPUTS = dict(
    plugin="Fallout4.esm",
    place=dict(id=0x101, other_id=0x102, edid="TestPlace"),
    locations=dict(own=0x111, parent=0x112, grandparent=0x113, unrelated=0x114),
    factions=FACTIONS,
    perks=dict(player_listed=0x301, g_listed=0x302, other=0x303),
    keywords=dict(race_only=0x902, none=0x903),
    globals=dict(scratch=dict(id=0x501, edid="TestScratch"), set=dict(id=0x502, edid="TestSet", record_value=0.0)),
    player=actor(7, 0, {0x201: 0}, prkr=[0x301]),
    records=dict(rec_m=actor(0x601, 0, {0x202: 0}, ref=0x611), rec_f=actor(0x602, 1, {0x202: 0}, ref=0x612)),
    placed=dict(placed_f=actor(0x701, 1, {0x203: 0, 0x204: -1}), placed_g=actor(0x702, 0, {0x202: 0}, prkr=[0x302]),
                placed_k=actor(0x703, 0, {0x203: 0, 0x204: -1})),
    b=dict(
        holder=0x801,
        items=dict(w1=dict(id=0x811, type="WEAP", ammo="a1"), w2=dict(id=0x812, type="WEAP", ammo="a2"),
                   w3=dict(id=0x813, type="WEAP", ammo=None), a1=dict(id=0x821, type="AMMO"),
                   a2=dict(id=0x822, type="AMMO"), m1=dict(id=0x831, type="MISC"), m2=dict(id=0x832, type="MISC"),
                   m3=dict(id=0x833, type="MISC")),
        lists=dict(lw1=lst(1, [dict(level=1, count=1, b10=0, item="w1")], lvlf=3),
                   lw2=lst(2, [dict(level=1, count=1, b10=0, item="w2")], lvlf=3),
                   lw3=lst(3, [dict(level=1, count=1, b10=0, item="w3")], lvlf=3),
                   lin=lst(4, [dict(level=1, count=1, b10=0, item=m) for m in ("m1", "m2", "m3")], lvlf=4, lvlm=1),
                   lg=lst(5, [dict(level=1, count=1, b10=0, list="lin")], lvlf=4, lvlm=3, lvld=80,
                          lvlg=dict(id=0x841, record_value=95.0))),
        weapon_lists=[dict(role="w1_list", list="lw1"), dict(role="w2_list", list="lw2"),
                      dict(role="w3_list", list="lw3")],
        direct=[dict(role="w1_direct", item="w1"), dict(role="w2_direct", item="w2")],
        global_cases=[dict(role="global_case", list="lg", global_=0, **{"global": 0x841})],
        templated=[dict(role="t1", base=0x851, template_flags=0x1ff, own_only=[0x861], template_only=[0x862],
                        both=[0x863])],
        lvlm_cases=[dict(role="lvlm_case_1", list="lc")]))
INPUTS["b"]["lists"]["lc"] = lst(6, [dict(level=1, count=1, b10=50, item=m) for m in ("m1", "m2", "m3")], lvlf=4, lvlm=2)
for c in INPUTS["b"]["global_cases"]:
    c.pop("global_")
INPUTS.update(hour=dict(id=0x503, edid="TestHour", value=23),
              candidates=[dict(role="q1", id=0x121, edid="TestPlaceOne",
                               refs=[dict(role="q1_m", ref=0x631, base=0x621, pos=[10.0, 20.0, 30.0]),
                                     dict(role="q1_f", ref=0x632, base=0x622, pos=[40.0, 50.0, 60.0])]),
                          dict(role="q2", id=0x122, edid="TestPlaceTwo",
                               refs=[dict(role="q2_f", ref=0x633, base=0x623)])])


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in c1_design.PARTS:
            steps, reads = c1_design.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            # A call that changes the game is alone in its batch (with its mark).
            for s in steps:
                changers = [c for c in s.get("commands", [])
                            if re.search(r'"osp_probe\.(Draws|SetGlobal|InventoryPlaced)"', c)
                            or re.search(r'"osp_probe\.Ask" .* "(kill|setrank)" ', c)]
                if changers and any('"osp_probe.Draws"' in c or '"osp_probe.SetGlobal"' in c or "kill" in c
                                    for c in changers):
                    self.assertEqual(len([c for c in s["commands"] if '"osp_probe.Mark"' not in c]), 1, s)
            # No probe call has more than 8 arguments after the log name (IT1: 10 never ran).
            for s in steps:
                for c in s.get("commands", []):
                    if c.startswith("cgf "):
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)

    def test_console_route(self):
        steps, reads = c1_design.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        # Every console read sets the sentinel first, then the function's value.
        sets = [c for c in commands if c.startswith("set TestScratch to ")]
        self.assertEqual(len(sets), 2 * sum(r.get("route") == "console" for r in reads))
        self.assertTrue(all(sets[i] == "set TestScratch to -7" for i in range(0, len(sets), 2)))
        self.assertIn("set TestScratch to player.getinfaction 00000201", commands)
        self.assertIn("prid 00000611", commands)
        self.assertIn("set TestScratch to getincell 00000101", commands)
        self.assertFalse([c for c in commands if re.match(r"set \S+ to [0-9a-f]{8}\.", c)])  # no prefix (v3)
        self.assertLess(commands.index("set TestHour to 23"), commands.index("coc TestPlace"))
        self.assertEqual(commands.count("prid 00000611"), 3)
        self.assertIn("set TestScratch to getissex female", commands)
        self.assertIn("set TestScratch to player.getincurrentlocation 00000112", commands)
        self.assertIn("player.placeatme 00000701 1", commands)
        self.assertEqual(commands.count("picklastref"), 3)
        self.assertIn("player.setfactionrank 00000205 2", commands)
        rows = {r["row"] for r in reads if r["question"] == "cond"}
        self.assertEqual(rows, {0, 46, 67, 70, 71, 73, 74, 359, 448, 560})
        # The rank -1 faction is read only where the record lists it.
        neg = [r["subject"] for r in reads if r.get("case") == "neg" and r.get("route") == "papyrus"]
        self.assertEqual(neg, ["placed_f", "placed_k"])
        expect = {(r["row"], r["subject"], r["case"]): r["expect"] for r in reads if r.get("route") == "papyrus"}
        self.assertEqual(expect[(71, "placed_f", "neg")], 0)
        self.assertEqual(expect[(71, "rec_m", "dc_listed")], 1)
        self.assertEqual(expect[(70, "rec_f", "sex")], 1)
        self.assertEqual(expect[(560, "rec_m", "race_only")], 1)
        self.assertEqual(expect[(560, "rec_m", "none")], 0)
        self.assertEqual(expect[(448, "placed_g", "g_listed")], 1)
        self.assertIsNone(expect[(359, "player", "parent")])
        self.assertEqual(expect[(71, "player", "unlisted")], 0)
        self.assertIsNone([r for r in reads if r.get("route") == "console" and r["row"] == 73
                           and r["subject"] == "player" and r["case"] == "unlisted"][0]["expect"])

    def test_parts(self):
        steps, reads = c1_design.steps("B", INPUTS, LOG)
        ammo = [(r["case"], r["level"], r["draws"]) for r in reads if r["question"] == "ammo"]
        self.assertEqual(ammo, [("w1_list", 1, 200), ("w2_list", 1, 200), ("w3_list", 1, 200),
                                ("w1_direct", 1, 20), ("w2_direct", 1, 20),
                                ("w1_list", 20, 200), ("w2_list", 20, 200), ("w3_list", 20, 200)])
        self.assertEqual([r["global_value"] for r in reads if r["question"] == "global_draws"], [0, 50])
        self.assertEqual([r["actor"] for r in reads if r["question"] == "templated"], ["t1"])
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertNotIn(f"coc TestPlace", commands)
        self.assertIn("player.setlevel 20", commands)
        steps, reads = c1_design.steps("P", INPUTS, LOG)
        self.assertTrue(all(r["draws"] == c1_design.PILOT_DRAWS for r in reads if r["question"] == "ammo"))
        self.assertIn("set TestScratch to 3", [c for s in steps for c in s.get("commands", [])])
        d = c1_design.describe(INPUTS)
        self.assertEqual(set(d), {"P", "Q", "A", "B", "C"})
        steps, reads = c1_design.steps("C", INPUTS, LOG)
        self.assertEqual([(r["question"], r["case"], r["draws"]) for r in reads if r["question"] == "lvlm_draws"],
                         [("lvlm_draws", "lvlm_case_1", 200)])
        bad = json.loads(json.dumps(INPUTS)); del bad["b"]["lvlm_cases"]
        with self.assertRaisesRegex(ValueError, "part C"):
            c1_design.steps("C", bad, LOG)
        steps, reads = c1_design.steps("Q", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertIn("set TestHour to 23", commands)
        self.assertEqual([c for c in commands if c.startswith(("coc ", "prid "))],
                         ["coc TestPlaceOne", "prid 00000631", "prid 00000632", "coc TestPlaceTwo", "prid 00000633"])
        self.assertIn("set TestScratch to 00000631.getisid 00000621", commands)
        self.assertIn("set TestScratch to getisid 00000623", commands)
        self.assertNotIn("coc TestPlace", commands)
        self.assertEqual(len(c1_design.design_digest()), 64)

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS)); bad["plugin"] = "other.esm"
        with self.assertRaisesRegex(ValueError, "first master"):
            c1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["place"]["edid"] = "bad name"
        with self.assertRaisesRegex(ValueError, "place"):
            c1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["factions"]["neg"]
        with self.assertRaisesRegex(ValueError, "neg"):
            c1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["b"]["direct"][0]["item"] = "nothing"
        with self.assertRaisesRegex(ValueError, "direct"):
            c1_design.steps("B", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["b"]
        with self.assertRaisesRegex(ValueError, "part B"):
            c1_design.steps("B", bad, LOG)
        with self.assertRaises(ValueError):
            c1_design.steps("D", INPUTS, LOG)
        # The closed patterns: set takes a number or one of the listed functions only.
        for good in ("set TestScratch to -7", "set TestScratch to player.getinfaction 00000201",
                     "set TestScratch to getdead", "set TestScratch to 00000611.haskeyword 00000902",
                     f'cgf "osp_probe.Ask" "{LOG}" "k1" "near" "Fallout4.esm" 1 "faction" 2',
                     f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "Fallout4.esm" 1 5'):
            core.validate_command(good)
        for bad_command in ("set TestScratch to player.kill", "set TestScratch to player.additem 0000000f 1",
                            "set TestScratch to getissex both", "set TestScratch to player.getav health",
                            f'cgf "osp_probe.Ask" "{LOG}" "k1" "near" "Fallout4.esm" 1 "faction"',
                            f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "Fallout4.esm" 1'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class PlanTests(unittest.TestCase):
    def plan(self, part):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"c1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="c1", prepared=prepared, c1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("A")
        e = plan["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("c1", "A", c1_design.design_digest()))
        self.assertEqual(e["probe"]["log"], "osp_" + plan["token"])
        self.assertIn("c1", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--c1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["C1", "--dry-run"])  # no --probe


def write_run(folder, part, lines):
    steps, reads = c1_design.steps(part, INPUTS, LOG)
    plan = dict(name="c1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="c1", part=part, design_version=c1_design.VERSION,
                                design_sha256=c1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/05/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def subject_id(r):
    if r["subject"] == "player":
        return 0x14
    if r["subject"] in INPUTS["records"]:
        return INPUTS["records"][r["subject"]]["ref"]
    return 0xff000800


def answer(r, wrong=()):
    """The probe's line for a read, as a game that agrees with every expectation would write it; a noted case
    writes 0 (rank -1 for an unlisted faction, the location's own ID for the parent)."""
    t = r["tag"]
    if r["question"] == "where" or r["question"] == "level":
        return [f"{t} player 1 2 3 0 0 0 {r.get('level') or 1}"]
    if r["question"] == "change":
        if r["change"] == "setvalue 5" or r["change"] == "list global":
            return [f"{t} setglobal 0 {r.get('value', 5)}"]
        if r["change"] == "kill":
            return [f"{t} ask {subject_id(r)} 0 1"]
        return [f"{t} ask {subject_id(r)} 1 2"]
    if r["question"] != "cond":
        return []
    want = r.get("expect")
    if want == "parent":  # a record actor in the place, in its own location
        want = int(r["case"].startswith(("place", "own")))
    if t in wrong:
        want = 1 - (want or 0)
    if r["route"] == "console":
        if r["row"] == 0:
            return [f"{t} global {r['expect']}.000000"]
        v = want if want is not None else (-1 if r["row"] == 73 else 0)
        return [f"{t} global {v}.000000"]
    if r.get("what") == "global":
        return [f"{t} global {want if want is not None else 0}.000000"]
    head = f"{t} ask {subject_id(r)}"
    w = r["what"]
    if w == "faction":
        rank = r.get("expect_rank") if r.get("expect_rank") is not None else (
            r["listed_rank"] if r.get("listed_rank") is not None else -1)
        return [f"{head} {want if want is not None else 0} {rank}"]
    if w in ("sex", "perk", "dead"):
        return [f"{head} {want if want is not None else 0}"]
    if w == "keyword":
        return [f"{head} {want} 0"]
    if w == "cell":
        return [f"{head} {want} {INPUTS['place']['id']}"]
    if w == "location":
        return [f"{head} {want if want is not None else 0} {INPUTS['locations']['own']}"]
    raise AssertionError(w)


class AnalysisTests(unittest.TestCase):
    def test_part_q(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = c1_design.steps("Q", INPUTS, LOG)
            lines = []
            for r in reads:
                t = r["tag"]
                if r["question"] == "hour":
                    lines.append(f"{t} global {'11.5' if r['phase'] != 'set' else '23.0'}")
                elif r["question"] == "scan":
                    if r["place"] == "q1":
                        lines += [f"{t} seen 1585 {0x621} {0x121} 0 0 10 20 30", f"{t} seen 20 7 {0x121} 0 0 1 1 1",
                                  f"{t} scan 2"]
                    else:
                        lines.append(f"{t} scan 0")
                elif r["question"] == "find":
                    if r["actor"] == "q1_m":
                        lines.append(f"{t} ask 1585 {0x121} 13.0 24.0 30.0 0 0")
                    else:
                        lines.append(f"{t} ask none")
                elif r["question"] == "pick":
                    ok = r["actor"] == "q1_m" and r["route"] == "prid"
                    lines.append(f"{t} global {'1.0' if ok else '-7.0'}")
                else:
                    lines += answer(r)
            write_run(tmp, "Q", lines)
            a = analyze_c1.analyse(tmp)
            q = a["q"]
            self.assertEqual([h["value"] for h in q["hour"]], [11.5, 23])
            self.assertEqual(q["places"]["q1"]["candidates_seen"], ["q1_m"])
            self.assertEqual(q["places"]["q1"]["seen_in_place"], 2)
            m = q["places"]["q1"]["actors"]["q1_m"]
            self.assertEqual(m["ref"], dict(found=True, is_the_record=True, in_place=True, distance_from_record=5.0,
                                            dead=0, disabled=0))
            self.assertEqual(m["console_prid"], 1)
            self.assertTrue(m["console_prefix"].startswith("the console's set left"))
            self.assertEqual(q["places"]["q1"]["actors"]["q1_f"]["near"], dict(found=False))
            self.assertTrue(a["reported_only"])

    def test_part_a_agrees(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = c1_design.steps("A", INPUTS, LOG)
            wrong = {next(r["tag"] for r in reads if r.get("route") == "console" and r["row"] == 448)}
            lines = [l for r in reads for l in answer(r, wrong)]
            write_run(tmp, "A", lines)
            a = analyze_c1.analyse(tmp)
            self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
            v = {k: x["verdict"] for k, x in a["verdicts"].items()}
            self.assertEqual(v["448"], "corrected")
            for row in ("46", "67", "70", "71", "73", "74", "560", "359"):
                self.assertEqual(v[row], "confirmed", row)
            self.assertEqual(a["console_pick"], dict(rec_m=1, rec_f=1, placed_f=1, placed_g=1, placed_k=1))
            rec = [c for c in a["cases"] if c["subject"] == "rec_m" and c["row"] == 67]
            self.assertEqual([(c["case"], c["expect"], c["outcome"]) for c in rec],
                             [("other place", 0, "agrees"), ("other place at the end", 0, "agrees"),
                              ("place", 1, "agrees"), ("place at the end", 1, "agrees")])
            noted = a["verdicts"]["359"]["noted"]
            self.assertTrue(any(n["case"] == "parent" for n in noted))
            self.assertTrue(any(n["case"] == "unlisted" and n["papyrus"] == [-1]
                                for n in a["verdicts"]["73"]["noted"]))
            self.assertTrue((tmp/"analysis-c1.json").is_file())
            dis = [c for c in a["cases"] if c["routes_agree"] is False]
            self.assertEqual([(c["row"], c["subject"]) for c in dis], [(448, "player")])

    def test_sentinel_and_wrong_pick(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = c1_design.steps("A", INPUTS, LOG)
            lines = []
            pick = next(r["tag"] for r in reads if r.get("row") == 0 and r.get("placed") == "placed_g")
            checks = sum(r.get("row") == 0 for r in reads)
            for r in reads:
                if r.get("route") == "console" and r["row"] != 0:
                    lines.append(f"{r['tag']} global -7.000000")  # the set never took
                elif r["tag"] == pick:
                    lines.append(f"{r['tag']} global 0.000000")
                else:
                    lines += answer(r)
            write_run(tmp, "A", lines)
            a = analyze_c1.analyse(tmp)
            self.assertEqual(a["console_route"]["answered"], checks)  # the pick checks
            self.assertEqual(a["console_route"]["sentinel_left"], a["console_route"]["reads"] - checks)
            # The Papyrus route judges every row alone.
            self.assertTrue(all(x["routes"] in ([], ["papyrus"]) for x in a["verdicts"].values()))
            self.assertEqual(a["verdicts"]["71"]["verdict"], "confirmed")
            unpicked = [c for c in a["cases"] if c["subject"] == "unpicked"]
            self.assertTrue(unpicked)
            self.assertTrue(all(c["outcome"].startswith("not judged") for c in unpicked))

    def test_part_c(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = c1_design.steps("C", INPUTS, LOG)
            lines = []
            for r in reads:
                t = r["tag"]
                if r["question"] == "lvlm_draws":
                    # Cap after: each of three entries gives with 1/2, at most two kept, in record order.
                    lines.append(f"{t} drawstart 1 1.0 -1")
                    for k in range(r["draws"]):
                        given = [0x831 + j for j in range(3) if (k >> j) & 1][:2]
                        lines.append(f"{t} draw {k} -1 1 {len(given)} " + " ".join(f"{f} 1" for f in given))
                    lines.append(f"{t} drawend {r['draws']} 1 50.0 -1")
                else:
                    lines += answer(r)
            write_run(tmp, "C", lines)
            a = analyze_c1.analyse(tmp)
            m = a["lvlm_draws"][0]
            self.assertEqual(m["valid"], 200)
            self.assertEqual(set(m["lvlm_under_it1_rules"]), {"ignored", "pick_first", "cap_after", "first"})
            self.assertTrue(m["lvlm_under_it1_rules"]["cap_after"]["consistent"])
            self.assertFalse(m["lvlm_under_it1_rules"]["pick_first"]["consistent"])
            self.assertEqual(sum(m["items_per_draw"].values()), 200)
            self.assertTrue(m["added_after_the_run"]["consistent"])  # the first M givers in record order

    def test_part_b(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = c1_design.steps("B", INPUTS, LOG)
            lines = []
            for r in reads:
                t = r["tag"]
                if r["question"] == "ammo":
                    lines.append(f"{t} drawstart {r['level']} 1.0 -1")
                    w = INPUTS["b"]["items"][r.get("item") or r["case"].split("_")[0]]
                    for k in range(r["draws"]):
                        if r.get("item") or w["ammo"] is None:
                            lines.append(f"{t} draw {k} -1 10 1 {w['id']} 1")
                        else:
                            a = INPUTS["b"]["items"][w["ammo"]]["id"]
                            lines.append(f"{t} draw {k} -1 10 2 {w['id']} 1 {a} {10 * (6 + k % 8)}")
                    lines.append(f"{t} drawend {r['draws']} {r['level']} 50.0 -1")
                elif r["question"] == "global_draws":
                    lines.append(f"{t} drawstart 1 1.0 -1")
                    for k in range(r["draws"]):
                        # As "the first M in record order" with the global as the chance of nothing gives them.
                        if r["global_value"] == 0 or k % 2:
                            lines.append(f"{t} draw {k} -1 1 1 {0x831} 1")
                        else:
                            lines.append(f"{t} draw {k} -1 0 -1")
                    lines.append(f"{t} drawend {r['draws']} 1 50.0 -1")
                elif r["question"] == "templated":
                    lines += [f"{t} found 4278190080 0 0 0", f"{t} inventory 1 2 3 2 {0x862} 1 0 {0x863} 1 1"]
                else:
                    lines += answer(r)
            write_run(tmp, "B", lines)
            a = analyze_c1.analyse(tmp)
            rows = {(x["case"], x["level_planned"]): x for x in a["ammo"]["rows"]}
            self.assertEqual(rows[("w1_list", 1)]["with_ammo"], 200)
            self.assertEqual((rows[("w1_list", 1)]["ammo_min"], rows[("w1_list", 1)]["ammo_max"],
                              rows[("w1_list", 1)]["ammo_step"]), (60, 130, 10))
            self.assertEqual(rows[("w1_direct", 1)]["with_ammo"], 0)
            self.assertFalse(rows[("w3_list", 1)]["weapon_has_ammo_record"])
            self.assertTrue(any(c["same"] for c in a["ammo"]["comparisons"]))
            self.assertEqual(a["templated"][0]["verdict"], "from the template")
            g = {x["global_value"]: x for x in a["global_draws"]}
            self.assertEqual(g[0]["valid"], 200)
            self.assertIn("pick_first", g[0]["lvlm_under_it1_rules"])
            self.assertTrue(g[0]["lvlm_under_it1_rules"]["first"]["consistent"])
            self.assertFalse(g[0]["lvlm_under_it1_rules"]["pick_first"]["consistent"])
            self.assertTrue(g[50]["lvlm_under_it1_rules"]["first"]["consistent"])
            # The summary of parts A and B passes the results checker.
            a_run = tmp/"a"; a_run.mkdir()
            steps, reads = c1_design.steps("A", INPUTS, LOG)
            write_run(a_run, "A", [l for r in reads for l in answer(r)])
            analyze_c1.analyse(a_run)
            data = harness_result.build_c1([a_run, tmp], "windows", "0123abc", "2026-12-05")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["verdicts"]["condition_71"], "confirmed")
            self.assertEqual(data["verdicts"]["template_inventory_templated_1"], "from the template")
            self.assertEqual([r["case"] for r in data["models"]["B"]["ammo"]["rows"]][:5],
                             ["weapon_list_1", "weapon_list_2", "weapon_list_3", "weapon_direct_1", "weapon_direct_2"])
            self.assertTrue(data["accepted_measurement"])
            self.assertNotIn(str(0xff000800), json.dumps(data))


if __name__ == "__main__":
    unittest.main()
