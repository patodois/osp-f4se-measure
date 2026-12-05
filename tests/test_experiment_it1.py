# SPDX-License-Identifier: MIT OR Apache-2.0
"""IT1 (docs/it1.md): the design's commands and their closed patterns, the
private input's checks and the plan. Synthetic records only."""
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
import it1_design
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def item(i, weight=1.0, value=1, **more):
    return dict(id=0x300 + i, type="MISC", weight=weight, value=value, **more)


def entry(level, role, count=1, b10=0, kind="item"):
    return {"level": level, "count": count, "b10": b10, kind: role}


def lst(i, entries, lvld=0, lvlm=0, lvlf=0, lvlg=None, lvsg=(), llkc=0, onam=0):
    return dict(id=0x400 + i, lvld=lvld, lvlm=lvlm, lvlf=lvlf, lvlg=lvlg, llkc=llkc, lvsg=list(lvsg), onam=onam,
                entries=entries)


INPUTS = dict(
    plugin="test.esm",
    items={f"i{n:02d}": item(n) for n in range(12)},
    lists=dict(
        l00=lst(0, [entry(1, "i00")]),
        l01=lst(1, [entry(1, "i01"), entry(1, "i02"), entry(1, "i03")]),
        l02=lst(2, [entry(1, "i01"), entry(4, "i02"), entry(9, "i03")], lvlf=0),
        l03=lst(3, [entry(1, "i04", b10=60), entry(1, "i05", count=2)], lvlf=4, lvld=20,
                lvlg=dict(id=0x501, record_value=50.0)),
        l04=lst(4, [entry(1, "l01", kind="list"), entry(1, "i06")], lvlf=4, lvlm=1, lvsg=[dict(id=0x502, record_value=10.0)]),
    ),
    cases=[dict(role="single", list="l00", count=1, tests="one"), dict(role="choice", list="l01", count=3, tests="c"),
           dict(role="levels", list="l02", count=1, tests="lv"), dict(role="chance", list="l03", count=1, tests="ch"),
           dict(role="nested", list="l04", count=1, tests="n")],
    spawns=[dict(case="choice", container=0x601)],
    holder=0x602,
    start=dict(player=dict(cnto=[], outfit=[dict(item="i07")], templated=False),
               holders=dict(actor_untemplated=dict(id=0x701, base=0x801, pos=[100, -10, 0], kind="actor", templated=False, cnto=[dict(item="i08", count=2)],
                                                   outfit=[dict(item="i07")], template_flags=0, template=None),
                            actor_templated_a=dict(id=0x702, base=0x802, pos=[200, -20, 0], kind="actor", templated=True, cnto=[], outfit=[dict(item="i07")],
                                                   template_flags=129, template=dict(cnto=[], outfit=[dict(item="i09")])),
                            actor_templated_b=dict(id=0, base=0x803, pos=None, placed=True, kind="actor", templated=True, cnto=[], outfit=[dict(item="i07")],
                                                   template_flags=129, template=dict(cnto=[], outfit=[dict(item="i10")])),
                            container_fixed_a=dict(id=0x704, base=0x804, pos=[400, -40, 0], kind="container", templated=False,
                                                   cnto=[dict(item="i08", count=5)], outfit=[]),
                            container_fixed_b=dict(id=0x705, base=0x805, pos=[500, -50, 0], kind="container", templated=False,
                                                   cnto=[dict(item="i09", count=1)], outfit=[]),
                            container_lists=dict(id=0x706, base=0x806, pos=[600, -60, 0], kind="container", templated=False,
                                                 cnto=[dict(list="l01", count=1), dict(item="i10", count=1)], outfit=[]))),
    natives=dict(holder=0x602, misc="i00", armour_a="i01", armour_b="i02", armour_unheld="i03", weapon_a="i04",
                 weapon_b="i05"),
    encumbrance=dict(fill="i11"),
    actor_values=dict(carry_weight=dict(id=0x123)),
    save_place=dict(zone_min_level=1, zone_max_level=5))


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in it1_design.PARTS:
            steps, reads = it1_design.steps(part, INPUTS, LOG)
            for s in steps:  # parse_sequence validated them; the scene steps' commands too
                for c in s.get("commands", []):
                    core.validate_command(c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            calls = [c for s in steps for c in s.get("commands", []) if c.startswith("cgf ")]
            marks = sum(c.split('"')[1].endswith("Mark") for c in calls)
            self.assertEqual(len(calls), len(reads) + 1 + marks)
            snaps = [s["tag"] for s in steps if "tag" in s]
            self.assertEqual(len(snaps), len(set(snaps)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            # A call that changes the game is alone in its batch (with its mark).
            for s in steps:
                changers = [c for c in s.get("commands", [])
                            if re.search(r'"osp_probe\.(Draws|Spawns|NativesItems|NativesEquip|FillTo)"', c)]
                if changers:
                    self.assertEqual(len([c for c in s["commands"] if '"osp_probe.Mark"' not in c]), 1)

    def test_parts(self):
        steps, reads = it1_design.steps("A", INPUTS, LOG)
        draws = [r for r in reads if r["question"] == "draws"]
        self.assertEqual([r["case"] for r in draws], [c["role"] for c in INPUTS["cases"]])
        self.assertTrue(all(r["draws"] == it1_design.DRAWS for r in draws))
        self.assertEqual([r["holder"] for r in reads if r["question"] == "start" and "holder" in r],
                         ["player"] + list(it1_design.HOLDERS))
        self.assertEqual(sorted(r["id"] for r in reads if r["question"] == "globals"), [0x501, 0x502])
        self.assertEqual(sum(r["question"] == "spawns" for r in reads), 1)
        self.assertFalse(any("hold" in s or "scene" in s for s in steps))
        # 200 draws wait 55 s: one wait step.
        steps, reads = it1_design.steps("B", INPUTS, LOG)
        self.assertEqual(it1_design.level_cases(INPUTS), ["levels"])
        self.assertEqual([r["level"] for r in reads if r["question"] == "level"], list(it1_design.LEVELS_B))
        self.assertEqual([c for s in steps for c in s.get("commands", []) if "setlevel" in c],
                         [f"player.setlevel {n}" for n in it1_design.LEVELS_B])
        self.assertEqual(it1_design.scene_count(steps), 3 * (12 + 1))
        holds = [s for s in steps if "hold" in s]
        self.assertEqual(len(holds), 36)
        self.assertEqual({h["seconds"] for h in holds}, set(it1_design.DURATIONS))
        self.assertEqual([r["offset"] for r in reads if r["question"] == "encumbrance"], [-1, 0, 1])
        calls = [c for s in steps for c in s.get("commands", []) if '"osp_probe.Natives' in c]
        first = len([r for r in reads if r["question"] in ("start", "globals")])
        self.assertEqual(calls, [f'cgf "osp_probe.NativesItems" "{LOG}" "k{first}" "test.esm" {0x602} {0x300}',
                                 f'cgf "osp_probe.NativesEquip" "{LOG}" "k{first + 1}" "test.esm" {0x301} {0x302} {0x303} '
                                 f'{0x304} {0x305}'])
        steps, reads = it1_design.steps("A", INPUTS, LOG)
        near = [c for s in steps for c in s.get("commands", []) if '"osp_probe.InventoryNear"' in c]
        self.assertEqual(near[0], f'cgf "osp_probe.InventoryNear" "{LOG}" "k1" "test.esm" {0x801} 100 -10 0')
        placed = [c for s in steps for c in s.get("commands", []) if '"osp_probe.InventoryPlaced"' in c]
        self.assertEqual(placed, [f'cgf "osp_probe.InventoryPlaced" "{LOG}" "k3" "test.esm" {0x803}'])
        steps, reads = it1_design.steps("B", INPUTS, LOG)
        # Every segment is before-dumped, held, and the state ends with a dump.
        names = [s.get("scene") or s.get("name") for s in steps if "scene" in s or "hold" in s]
        self.assertEqual(names[:3], ["e0s00_before", "e0s00", "e0s01_before"])
        self.assertIn("e2_end", names)
        self.assertEqual(len(it1_design.movement_design()["segments"]), 36)
        steps, reads = it1_design.steps("P", INPUTS, LOG)
        self.assertTrue(all(r["draws"] == it1_design.PILOT_DRAWS for r in reads if r["question"] in ("draws", "spawns")))
        self.assertEqual([r["offset"] for r in reads if r["question"] == "encumbrance"], [1])
        self.assertEqual(len(it1_design.design_digest()), 64)

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS)); bad["natives"]["misc"] = "nothing"
        with self.assertRaisesRegex(ValueError, "natives misc"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["lists"]["l01"]["entries"][0]["item"] = "i99"
        with self.assertRaisesRegex(ValueError, "neither"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["cases"][0]["count"] = 0
        with self.assertRaisesRegex(ValueError, "count"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["start"]["holders"]["container_lists"]
        with self.assertRaisesRegex(ValueError, "container_lists"):
            it1_design.steps("P", bad, LOG)
        with self.assertRaises(ValueError):
            it1_design.steps("C", INPUTS, LOG)
        # The closed pattern takes the new functions and their argument counts only.
        core.validate_command(f'cgf "osp_probe.Draws" "{LOG}" "k1" "test.esm" 1 2 3 200')
        core.validate_command(f'cgf "osp_probe.FillTo" "{LOG}" "k1" "test.esm" 1 291 -1')
        core.validate_command(f'cgf "osp_probe.NativesEquip" "{LOG}" "k1" "test.esm" 1 2 3 4 5')
        core.validate_command(f'cgf "osp_probe.InventoryNear" "{LOG}" "k1" "test.esm" 1 -2 3 -4')
        for bad_call in (f'cgf "osp_probe.Draws" "{LOG}" "k1" "test.esm" 1 2 3',
                         f'cgf "osp_probe.Natives" "{LOG}" "k1" "test.esm" 1 2 3 4 5 6 7',
                         f'cgf "osp_probe.NativesItems" "{LOG}" "k1" "test.esm" 1 2 3',
                         f'cgf "osp_probe.Inventory" "{LOG}" "k1" "player"',
                         f'cgf "osp_probe.Drop" "{LOG}" "k1" "player" 0'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_call)


class PlanTests(unittest.TestCase):
    def plan(self, part, windows):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"it1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="it1", prepared=prepared, it1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", windows), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("A", True)
        e = plan["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("it1", "A", it1_design.design_digest()))
        self.assertEqual(e["probe"]["log"], "osp_" + plan["token"])
        self.assertIsNone(e["movement"])
        plan = self.plan("B", True)
        self.assertEqual(plan["experiment"]["scene_count"], 39)
        self.assertEqual(len(plan["experiment"]["movement"]["segments"]), 36)
        with self.assertRaisesRegex(ValueError, "native Windows"):
            self.plan("B", False)
        self.assertIn("it1", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--it1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["IT1", "--dry-run"])  # no --probe



import analyze_it1 as an
from collections import Counter
from fractions import Fraction


def give(case_list, times=1, at=1, **variant):
    return an.Evaluator(INPUTS, variant, at).give(case_list, times)


class EvaluatorTests(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(give("l00"), {(("i00", 1),): 1})
        d = give("l01")
        self.assertEqual(d, {(("i01", 1),): Fraction(1, 3), (("i02", 1),): Fraction(1, 3), (("i03", 1),): Fraction(1, 3)})
        # Count 3 without flag 2: one round times 3; with rounds: 10 outcomes.
        self.assertEqual(len(give("l01", 3)), 3)
        self.assertEqual(give("l01", 3)[(("i02", 3),)], Fraction(1, 3))
        rounds = give("l01", 3, count="rounds")
        self.assertEqual(len(rounds), 10)
        self.assertEqual(rounds[(("i01", 1), ("i02", 1), ("i03", 1))], Fraction(6, 27))
        # Levels: highest eligible level only (flag 0), the zone clamps at 5.
        self.assertEqual(give("l02", at=1), {(("i01", 1),): 1})
        self.assertEqual(give("l02", at=10), {(("i03", 1),): 1})
        self.assertEqual(give("l02", at=10, level="zone"), {(("i02", 1),): 1})
        # Use all with LVLD 20; byte 10 as a chance of nothing (60 %), LVLG replacing LVLD (record value 50).
        d = give("l03")
        self.assertEqual(d[()], Fraction(1, 5))
        self.assertEqual(d[(("i04", 1), ("i05", 2))], Fraction(4, 5))
        d = give("l03", b10="chance_none")
        self.assertEqual(d[(("i05", 2),)], Fraction(4, 5) * Fraction(3, 5))
        d = give("l03", lvlg="replaces")
        self.assertEqual(d[()], Fraction(1, 2))
        d = an.Evaluator(INPUTS, dict(lvlg="replaces"), 1, {0x501: 0.0}).give("l03", 1)
        self.assertEqual(d, {(("i04", 1), ("i05", 2)): 1})
        # LVLM 1 over two use-all entries.
        self.assertEqual(len(give("l04")), 3)
        d = give("l04", lvlm="pick_first")
        self.assertEqual(d[(("i06", 1),)], Fraction(1, 2))
        self.assertEqual(sum(d.values()), 1)
        self.assertEqual(len(give("l04", lvlm="first")), 3)  # only the nested list (the first entry)
        self.assertNotIn((("i06", 1),), give("l04", lvlm="first"))
        self.assertEqual(an.inventory_words(["-1"], False), [])  # no array: holds nothing
        self.assertIsNone(an.inventory_words(["2", "5", "1"], False))
        d = give("l04", lvlm="cap_after")
        self.assertEqual(sum(d.values()), 1)
        self.assertTrue(all(len(o) == 1 for o in d))

    def test_variants(self):
        cases = {c["role"]: c for c in INPUTS["cases"]}
        self.assertEqual(an.variants(INPUTS, cases["single"], 1), [{}])
        self.assertEqual(len(an.variants(INPUTS, cases["choice"], 1)), 3)
        self.assertEqual(an.variants(INPUTS, cases["levels"], 10), [dict(level="player"), dict(level="zone")])
        self.assertEqual(len(an.variants(INPUTS, cases["chance"], 1)), 6)
        self.assertEqual(an.variant_name(dict(level="player", b10="chance_none")), "b10=chance_none")

    def test_statistics(self):
        self.assertAlmostEqual(an.chi_square_p(3.841458820694124, 1), 0.05, places=6)
        self.assertAlmostEqual(an.chi_square_p(18.307038053275146, 10), 0.05, places=6)
        self.assertAlmostEqual(an.chi_square_p(0.5, 3), 0.9188914, places=6)
        dist = give("l01")
        ok, p, _ = an.goodness(Counter({(("i01", 1),): 70, (("i02", 1),): 65, (("i03", 1),): 65}), dist)
        self.assertTrue(ok)
        ok, p, _ = an.goodness(Counter({(("i01", 1),): 150, (("i02", 1),): 25, (("i03", 1),): 25}), dist)
        self.assertFalse(ok)
        ok, p, reason = an.goodness(Counter({(("i09", 1),): 1, (("i01", 1),): 199}), dist)
        self.assertFalse(ok); self.assertIn("probability 0", reason)
        self.assertTrue(an.goodness(Counter({(("i00", 1),): 200}), give("l00"))[0])
        same, p = an.homogeneity(Counter(a=100, b=100), Counter(a=95, b=105))
        self.assertTrue(same)
        same, p = an.homogeneity(Counter(a=180, b=20), Counter(a=20, b=180))
        self.assertFalse(same)


def write_run(folder, part, lines, snapshots=None):
    steps, reads = it1_design.steps(part, INPUTS, LOG)
    plan = dict(name="it1", experiment=dict(name="it1", part=part, design_version=1,
                                            design_sha256=it1_design.design_digest(), inputs=INPUTS, reads=reads,
                                            probe=dict(log=LOG, pex_sha256="0" * 64),
                                            movement=it1_design.movement_design() if part == "B" else None))
    (folder/"plan.json").write_text(json.dumps(plan))
    captures = []
    for tag, value in (snapshots or {}).items():
        (folder/f"{tag}.json").write_text(json.dumps(value)); captures.append(dict(tag=tag, path=f"{tag}.json"))
    (folder/"result.json").write_text(json.dumps(dict(captures=captures)))
    (folder/"provenance.json").write_text("{}")
    (folder/"harness.jsonl").write_text("")
    (folder/"probe.log").write_text("\n".join(f"[12/05/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def inv(pairs, worn=False):
    words = [str(len(pairs))]
    for p in pairs:
        words += [str(x) for x in p]
    return " ".join(words)


class AnalysisTests(unittest.TestCase):
    def test_part_a_synthetic(self):
        import random
        rng = random.Random(7)
        _, reads = it1_design.steps("A", INPUTS, LOG)
        it = INPUTS["items"]
        lines = []
        for r in reads:
            if r["question"] == "start":
                if r.get("holder") not in (None, "player"):
                    ident = INPUTS["start"]["holders"][r["holder"]]["id"] + (1 if r["holder"] == "container_fixed_b" else 0)
                    lines.append(f"{r['tag']} found {ident} 1.0 2.0 3.0")
                if r.get("holder") == "player":
                    lines.append(f"{r['tag']} inventory 1 1.0 5 " + inv([(it["i07"]["id"], 1, 1)]))
                elif r.get("holder") == "actor_untemplated":
                    lines.append(f"{r['tag']} inventory 1 3.0 5 " + inv([(it["i08"]["id"], 2, 0), (it["i07"]["id"], 1, 1)]))
                elif r.get("holder") == "actor_templated_a":  # the template's outfit
                    lines.append(f"{r['tag']} inventory 1 1.0 5 " + inv([(it["i09"]["id"], 1, 1)]))
                elif r.get("holder") == "actor_templated_b":  # its own
                    lines.append(f"{r['tag']} inventory 1 1.0 5 " + inv([(it["i07"]["id"], 1, 1)]))
                elif r.get("holder") == "container_fixed_a":  # one short
                    lines.append(f"{r['tag']} inventory 0 4.0 5 " + inv([(it["i08"]["id"], 4)]))
                elif r.get("holder") == "container_fixed_b":
                    lines.append(f"{r['tag']} inventory 0 1.0 5 " + inv([(it["i09"]["id"], 1)]))
                elif r.get("holder") == "container_lists":
                    lines.append(f"{r['tag']} inventory 0 2.0 5 " + inv([(it["i02"]["id"], 1), (it["i10"]["id"], 1)]))
                else:
                    lines.append(f"{r['tag']} player 0 0 0 0 0 0 1")
            elif r["question"] == "end":
                lines.append(f"{r['tag']} player 0 0 0 0 0 0 1")
            elif r["question"] == "globals":
                lines.append(f"{r['tag']} global {50.0 if r['id'] == 0x501 else 10.0}")
            elif r["question"] in ("draws", "spawns"):
                lines.append(f"{r['tag']} drawstart 1 10.0 0")
                for i in range(r["draws"]):
                    if r["case"] == "single":
                        out = [(it["i00"]["id"], 1)]
                    elif r["case"] == "choice":  # one round times 3, uniform
                        out = [(it[rng.choice(["i01", "i02", "i03"])]["id"], 3)]
                        if r["question"] == "spawns":
                            out = [(it[rng.choice(["i01", "i02", "i03"])]["id"], 3)]
                    elif r["case"] == "levels":
                        out = [(it["i01"]["id"], 1)]
                    elif r["case"] == "chance":  # byte 10 as a chance of nothing: not H0
                        out = [] if rng.random() < 0.2 else ([(it["i05"]["id"], 2)] if rng.random() < 0.6 else
                                                            [(it["i04"]["id"], 1), (it["i05"]["id"], 2)])
                    else:
                        out = [(it[rng.choice(["i01", "i02", "i03"])]["id"], 1), (it["i06"]["id"], 1)]
                    lines.append(f"{r['tag']} draw {i} {-1 if i % 2 else 0} 7 " + inv(out))
                lines.append(f"{r['tag']} drawend {r['draws']} 1 60.0 0")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "A", lines)
            a = an.analyse(tmp)
            # The public summary keeps roles and numbers only, and passes the checker.
            import harness_result
            plan = json.loads((Path(tmp)/"plan.json").read_text())
            plan.update(plugin_installed_sha256="1" * 64); plan["experiment"]["inputs_sha256"] = "2" * 64
            (Path(tmp)/"plan.json").write_text(json.dumps(plan))
            (Path(tmp)/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            summary = harness_result.build_it1([Path(tmp)], "Windows 10", "abc1234", "2026-12-05")
            self.assertEqual(harness_result.check(summary), [])
            self.assertEqual(summary["verdicts"]["draws_draws_single_level_1"], "confirmed")
            self.assertFalse(summary["accepted_measurement"])
        v = {(d["question"], d["case"]): d for d in a["draws"]}
        self.assertEqual(v["draws", "single"]["verdict"], "confirmed")
        self.assertEqual(v["draws", "choice"]["verdict"], "confirmed")
        self.assertEqual(v["draws", "levels"]["verdict"], "confirmed")
        self.assertEqual(v["draws", "chance"]["verdict"], "corrected")
        self.assertIn("b10=chance_none", v["draws", "chance"]["consistent"])
        self.assertEqual(v["draws", "nested"]["verdict"], "confirmed")  # H0 gives these too
        self.assertTrue(v["spawns", "choice"]["same_as_draws"]["same"])
        self.assertAlmostEqual(v["draws", "single"]["seconds_per_draw"], 0.25)
        self.assertEqual(a["fields"]["lvlo_byte10"]["effect"], "changes the draw")
        s = a["start"]["verdicts"]
        self.assertEqual(s["player"], "agrees")
        self.assertEqual(s["actor_untemplated"], "agrees")
        self.assertEqual(s["actor_templated_a"], "template")
        self.assertEqual(s["actor_templated_b"], "own record")
        self.assertEqual(s["container_fixed_a"], "differs")
        self.assertEqual(s["container_fixed_b"], "not read")  # another reference was found
        self.assertEqual(s["container_lists"], "agrees")
        self.assertEqual(a["start"]["holders"]["player"]["engine_weight"], 1.0)
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])

    def test_blind_listing_and_record_sums(self):
        # Added after part B's run: a container listing no form while its weight or value is not zero is "not
        # listed", and its weight and value are set against its record's fixed entries (reported, not judged).
        _, reads = it1_design.steps("B", INPUTS, LOG)
        lines = []
        for r in reads:
            if r["question"] == "start" and r.get("holder") in ("container_fixed_a", "container_fixed_b"):
                h = INPUTS["start"]["holders"][r["holder"]]
                lines.append(f"{r['tag']} found {h['id']} 1.0 2.0 3.0")
                weight = "5.0 5" if r["holder"] == "container_fixed_a" else "2.0 1"  # b: one weight unit off
                lines.append(f"{r['tag']} inventory 0 {weight} -1")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "B", lines)
            a = an.analyse(tmp)
        h = a["start"]["holders"]
        self.assertEqual(a["start"]["verdicts"]["container_fixed_a"], "not listed")
        self.assertTrue(h["container_fixed_a"]["listing_blind"])
        self.assertEqual(h["container_fixed_a"]["records_sum"],
                         dict(weight=5.0, value=5, weight_agrees=True, value_agrees=True, only_fixed_entries=True))
        self.assertFalse(h["container_fixed_b"]["records_sum"]["weight_agrees"])
        self.assertTrue(h["container_fixed_b"]["records_sum"]["value_agrees"])

    def test_too_few_and_a_level_change(self):
        _, reads = it1_design.steps("P", INPUTS, LOG)
        it = INPUTS["items"]
        lines = []
        for r in reads:
            if r["question"] == "draws" and r["case"] == "single":
                lines.append(f"{r['tag']} drawstart 1 1.0 0")
                lines += [f"{r['tag']} draw {i} 0 7 " + inv([(it["i00"]["id"], 1)]) for i in range(10)]
                lines.append(f"{r['tag']} draw 10 1 7 " + inv([(it["i00"]["id"], 1)]))  # left not empty
                lines.append(f"{r['tag']} draw 11 0 7 3 1")  # malformed
                lines.append(f"{r['tag']} drawend 10 1 3.5 0")
            if r["question"] == "draws" and r["case"] == "choice":
                lines.append(f"{r['tag']} drawstart 1 1.0 0")
                lines.append(f"{r['tag']} drawend 10 2 3.5 0")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "P", lines)
            a = an.analyse(tmp)
        v = {(d["question"], d["case"]): d for d in a["draws"]}
        self.assertEqual((v["draws", "single"]["verdict"], v["draws", "single"]["valid"]), ("inconclusive", 10))
        self.assertEqual((v["draws", "single"]["left_not_empty"], v["draws", "single"]["invalid"]), (1, 1))
        self.assertEqual(v["draws", "choice"]["verdict"], "not judged")
        self.assertTrue(a["reported_only"])

    def test_natives_and_encumbrance(self):
        _, reads = it1_design.steps("B", INPUTS, LOG)
        tags = {r["call"]: r["tag"] for r in reads if r["question"] == "natives"}
        # The engine's expectations, step by step, with one disagreement at step 16 (B stays worn).
        code = {"none": 0, "player": 20, "C": -16777000, "untracked": -2}
        lines = []
        def line(tag, step, sym):
            values = [code[sym[k]] if k == "container" else sym[k] for k in an.FIELDS]
            return f"{tag} native {step} " + " ".join(str(x) for x in values + values)
        sym = dict.fromkeys(an.FIELDS, 0); sym["container"] = "untracked"
        lines.append(line(tags["items"], 0, sym))
        for step in sorted(an.STEPS):
            if step == 12:
                sym = dict(sym, player_misc=-1, holder_misc=-1, container="untracked")
                lines.append(line(tags["equip"], 100, sym))
            sym = an.STEPS[step][2](sym)
            if step == 16:
                sym["b_worn"] = 1
            lines.append(line(tags["items"] if step <= 11 else tags["equip"], step, sym))
        for r in reads:
            if r["question"] == "encumbrance":
                over = 1 if r["offset"] > 0 else 0
                lines.append(f"{r['tag']} fill 1.0 {209 + r['offset']} 1.0 210.0 0 {210 + r['offset']}.0 210.0 {over} "
                             f"{210 + r['offset']}.0 210.0 {over}")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "B", lines)
            a = an.analyse(tmp)
        n = a["natives"]
        self.assertEqual(n["verdicts"]["UnequipItem"], "corrected")
        self.assertEqual(n["verdicts"]["AddItem"], "confirmed")
        self.assertEqual(n["verdicts"]["Drop"], "confirmed")
        self.assertEqual(n["verdicts"]["EquipItem"], "confirmed")
        self.assertEqual(next(r for r in n["steps"] if r["step"] == 16)["differ"], {"b_worn": dict(expected=0, read=1)})
        e = a["encumbrance"]
        self.assertEqual([x["weight_minus_carry"] for x in e["states"]], [-1.0, 0.0, 1.0])
        self.assertEqual(e["verdict"]["offset_1"]["over_encumbered"], (1, 1))
        self.assertIsNone(e["verdict"]["offset_1"]["slows"])  # no dumps: speed not measured
        # The summary takes part B's start inventories (design version 3) and names the encumbrance states.
        import harness_result
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "B", lines + [
                f"{r['tag']} inventory 1 1.0 5 " + inv([(INPUTS['items']['i07']['id'], 1, 1)])
                for r in it1_design.steps("B", INPUTS, LOG)[1] if r["question"] == "start" and r.get("holder") == "player"])
            an.analyse(tmp)
            plan = json.loads((Path(tmp)/"plan.json").read_text())
            plan.update(plugin_installed_sha256="1" * 64); plan["experiment"]["inputs_sha256"] = "2" * 64
            (Path(tmp)/"plan.json").write_text(json.dumps(plan))
            (Path(tmp)/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            summary = harness_result.build_it1([Path(tmp)], "Windows 10", "abc1234", "2026-12-05")
        self.assertEqual(harness_result.check(summary), [])
        self.assertEqual(summary["verdicts"]["start_player"], "agrees")
        self.assertEqual(summary["verdicts"]["encumbrance_offset_1"], "over-encumbered, speed not measured")
        self.assertEqual(summary["verdicts"]["encumbrance_offset_0"], "not over-encumbered, speed not measured")
        self.assertNotIn("encumbrance_offset_-1", summary["verdicts"])


if __name__ == "__main__":
    unittest.main()
