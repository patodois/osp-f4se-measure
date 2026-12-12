# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF1 (docs/cf1.md): the design's commands and closed patterns, the predictions, the input checks, the plan's pins
and the analysis of synthetic logs. Synthetic records only."""
import hashlib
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
import cf1_design
import analyze_cf1
import dm1_design
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2
RACE = [0x901, 0x902]


def subject(base, own, snam=None):
    return dict(base=base, own_keyword=own, templated=False, snam={str(k): v for k, v in (snam or {}).items()},
                crif=None, kwda=[own, 0x950], race_kwda=RACE)


SETTINGS = {k: dict(energy=v, physical=v) for k, v in cf1_design.ENERGY_SETTINGS.items()}
INPUTS = dict(
    plugin="Fallout4.esm",
    scratch=dict(id=0x501, edid="TestScratch"),
    factions=dict(u1=0x201, u2=0x202),
    keywords=dict(race_only=0x902, none=0x903),
    subjects=dict(s1=subject(0x601, 0x911, {0x203: 0}), s2=subject(0x602, 0x912), s3=subject(0x603, 0x913)),
    places=[dict(role="p1", id=0x101, edid="TestPlaceOne", subjects=["s1", "s2"],
                 locations=dict(own=0x111, parent=0x112, grandparent=0x113, unrelated=0x121)),
            dict(role="p2", id=0x102, edid="TestPlaceTwo", subjects=["s3"],
                 locations=dict(own=0x121, parent=0x122, grandparent=0x113, unrelated=0x111))],
    relative=[dict(role=f"r{i}", base=0x700 + i, relative=True, templated=False, word=750, min=0, max=0)
              for i in range(1, 4)],
    b=dict(start_cell="TestStart", victim=dict(base=0x801),
           avs={k: dict(id=0x300 + v, edid="Av" + k.title()) for k, v in dm1_design.AV_INDEX.items()},
           typed=[dict(role="energy", type="energy", id=0x811, ammo=0x821, typed_damage=24, base_damage=0),
                  dict(role="energy_alt", type="energy", id=0x812, ammo=0x821, typed_damage=21, base_damage=0)],
           settings=SETTINGS))


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in cf1_design.PARTS:
            steps, reads = cf1_design.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
                    if c.startswith("cgf "):
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))

    def test_part_a(self):
        steps, reads = cf1_design.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        # One console read, one batch: each sentinel set is followed by its read's mark before the next set.
        sets = [i for i, c in enumerate(commands) if c == "set TestScratch to -7"]
        self.assertEqual(len(sets), sum(r.get("route") == "console" for r in reads))
        for a, b in zip(sets, sets[1:]):
            self.assertGreaterEqual(sum('"osp_probe.Mark"' in c for c in commands[a:b]), 1)
        self.assertIn("set TestScratch to player.getincurrentlocation 00000112", commands)
        self.assertIn("set TestScratch to getfactionrank 00000201", commands)
        self.assertIn("set TestScratch to haskeyword 00000911", commands)
        self.assertIn("player.placeatme 00000601 1", commands)
        self.assertEqual([c for c in commands if c.startswith(("coc ", "player.setlevel"))],
                         ["coc TestPlaceOne", "coc TestPlaceTwo", "player.setlevel 13", "player.setlevel 17",
                          "player.setlevel 26"])
        self.assertFalse([c for c in commands if re.match(r"set \S+ to [0-9a-f]{8}\.", c)])
        p = {(r["row"], r["subject"], r["case"], r["route"]): r["expect"] for r in reads if r.get("row") in (359, 73)}
        self.assertEqual(p[(359, "s1", "parent", "console")], 1)
        self.assertEqual(p[(359, "s3", "grandparent", "papyrus")], 1)
        self.assertEqual(p[(359, "player", "unrelated", "papyrus")], 0)
        self.assertEqual(p[(73, "s2", "u2", "console")], -2)
        self.assertFalse([r for r in reads if r.get("row") == 73 and r["subject"] == "player"])
        k = {(r["subject"], r["case"]): (r["expect"], r["expect_base"]) for r in reads
             if r.get("row") == 560 and r["route"] == "papyrus"}
        self.assertEqual(k[("s1", "own")], (1, 1))
        self.assertEqual(k[("s1", "race_only")], (1, 0))
        self.assertEqual(k[("s3", "none")], (0, 0))
        rel = [(r["base"], r["level"], r["expect"], r["rule"]) for r in reads if r["question"] == "relative"]
        self.assertEqual(len(rel), 3 * len(cf1_design.LEVELS))
        self.assertIn(("r1", 1, 0, cf1_design.RULES["relative"]), rel)
        self.assertIn(("r2", 26, 19, cf1_design.RULES["relative_floor"]), rel)
        # Per place the player's 67 and four 359 reads; per placed subject its pick, 67, four 359, two 73, three 560.
        self.assertEqual(cf1_design.describe(INPUTS)["A"]["console"], 2 * 5 + 3 * 11)

    def test_predictions(self):
        # The numbers of docs/cf1-preregistration.md (the engine's own tests in osp-fo4 give the same).
        self.assertEqual([cf1_design.relative_level(l, 750, 0, 0) for l in cf1_design.LEVELS], [0, 9, 12, 19])
        self.assertEqual(cf1_design.relative_level(7, 1100, 20, 35), 20)
        self.assertEqual(cf1_design.relative_level(40, 1100, 20, 35), 35)
        m = {(t, r): round(cf1_design.energy_multiplier(t, r), 6) for t, r in
             [(24, 2), (24, 25), (24, 75), (24, 300), (24, 20000), (21, 5), (21, 40), (21, 150), (24, 0)]}
        self.assertEqual(m, {(24, 2): 0.99, (24, 25): 0.492949, (24, 75): 0.330106, (24, 300): 0.199022,
                             (24, 20000): 0.05, (21, 5): 0.844811, (21, 40): 0.395486, (21, 150): 0.244124,
                             (24, 0): 1.0})
        # DM1's points (seen before the rule was written) come out of the same function.
        self.assertAlmostEqual(48 * cf1_design.energy_multiplier(24, 10), 33.0591, places=3)
        self.assertAlmostEqual(48 * cf1_design.energy_multiplier(24, 100), 14.2657, places=3)

    def test_part_b(self):
        steps, reads = cf1_design.steps("B", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(commands[0], "coc TestStart")
        self.assertIn("player.aps osp_hits", commands)
        shots = [(r["weapon"], r["resist"], r["er"], r["shots"]) for r in reads if r["question"] == "shots"]
        self.assertEqual(shots, [(w, dr, er, cf1_design.SHOTS) for w, dr, er in cf1_design.SHOT_POINTS])
        x = next(r for r in reads if r["question"] == "shots" and r["er"] == 25 and r["resist"] == 0)
        self.assertEqual((x["multiplier"], x["factor_two_loss"]), (0.492949, 23.6616))
        self.assertEqual(len(cf1_design.design_digest()), 64)

    def test_refusals(self):
        def bad(change, part="A"):
            d = json.loads(json.dumps(INPUTS))
            change(d)
            with self.assertRaises(ValueError):
                cf1_design.steps(part, d, LOG)
        bad(lambda d: d.update(plugin="other.esm"))
        bad(lambda d: d["subjects"]["s1"]["snam"].update({str(0x201): 0}))  # lists u1
        bad(lambda d: d["subjects"]["s1"].update(crif=0x202))
        bad(lambda d: d["subjects"]["s2"].update(templated=True))
        bad(lambda d: d["subjects"]["s2"]["kwda"].append(0x902))  # the race-only keyword in its own list
        bad(lambda d: d["subjects"]["s2"].update(own_keyword=0x999))
        bad(lambda d: d["places"][1].update(subjects=["s3", "s1"]))
        bad(lambda d: d["places"][0]["locations"].update(unrelated=0x111))
        bad(lambda d: d["relative"][0].update(relative=False))
        bad(lambda d: d["b"]["typed"].pop(), "B")
        bad(lambda d: d["b"]["settings"]["exponent"].update(energy=0.5), "B")
        with self.assertRaises(ValueError):
            cf1_design.steps("P", INPUTS, LOG)


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/cf1_design.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf1.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf1", prepared=prepared, cf1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(cf1_design, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(cf1_design, "PREREGISTRATION_SHA256",
                                   prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        e = self.plan("A")["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf1", "A", cf1_design.design_digest()))
        self.assertNotIn("extra", e["probe"])
        self.assertIn("cf1", harness.PROBE_EXPERIMENTS)
        e = self.plan("B")["experiment"]
        self.assertEqual(e["probe"]["extra"][0]["script"], "osp_hits")

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("A", inputs_sha="0" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("A", prereg_sha="0" * 64)
        with self.assertRaisesRegex(ValueError, "osp_hits"):
            self.plan("B", hits=False)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/cf1_design.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), cf1_design.PREREGISTRATION_SHA256)
        self.assertIn(cf1_design.INPUTS_SHA256, prereg.decode())
        self.assertIn(cf1_design.design_digest(), prereg.decode())

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--cf1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["CF1", "--dry-run"])  # no --probe


def write_run(folder, part, lines):
    steps, reads = cf1_design.steps(part, INPUTS, LOG)
    plan = dict(name="cf1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="cf1", part=part, design_version=cf1_design.VERSION,
                                design_sha256=cf1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                preregistration_sha256="3" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(success=True, captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/12/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def answers(reads, wrong=(), level_off=None, own_location=True):
    """The probe's lines of part A as a game that agrees with every prediction would write them."""
    out = []
    places = {p["role"]: p for p in INPUTS["places"]}
    for r in reads:
        t, f = r["tag"], r["function"]
        flip = t in wrong
        if f == "Player":
            level = r.get("level", 1)
            out.append(f"{t} player 1 2 3 0 0 0 {level + 1 if level == level_off else level}")
        elif f == "Placed":
            out.append(f"{t} placed {r['expect'] + flip}")
        elif f == "GlobalValue":
            v = r["expect"] if r["row"] != 73 else -2
            out.append(f"{t} global {(1 - v if r['row'] != 73 else -1) if flip else v}.000000")
        elif f == "Ask":
            sid = 20 if r["subject"] == "player" else 4278192128
            own = places[r["place"]]["locations"]["own"]
            if r["what"] == "cell":
                out.append(f"{t} ask {sid} 1 {r['place'] and places[r['place']]['id']}")
            elif r["what"] == "location":
                out.append(f"{t} ask {sid} {1 - r['expect'] if flip else r['expect']} {own if own_location else 7}")
            elif r["what"] == "faction":
                out.append(f"{t} ask {sid} 0 {-1 if flip else -2}")
            elif r["what"] == "keyword":
                out.append(f"{t} ask {sid} {r['expect']} {1 - r['expect_base'] if flip else r['expect_base']}")
    return out


class AnalysisTests(unittest.TestCase):
    def analyse(self, part, lines):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), part, lines)
            a = analyze_cf1.analyse(tmp)
            if part == "A":
                a["summary"] = harness_result.build_cf1([Path(tmp)], "windows", "0123abc", "2026-12-12")
            self.assertTrue((Path(tmp)/"analysis-cf1.json").is_file())
            return a

    def test_part_a_agrees(self):
        _, reads = cf1_design.steps("A", INPUTS, LOG)
        a = self.analyse("A", answers(reads))
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
        v = a["verdicts"]
        # The synthetic input is small: rule 682 has 20 parent and grandparent cases judged (5 subjects, 2 routes; 12
        # needed), 683 has 12 (of 15), the relative points 3 and 9 (of 9 and 27), the keyword rule 3 base-own reads
        # (of 4).
        self.assertEqual(v[cf1_design.RULES[359]]["judged_parent_grandparent"], 5 * 2 * 2)
        self.assertEqual(v[cf1_design.RULES[359]]["verdict"], "confirmed")
        self.assertEqual(v[cf1_design.RULES[73]]["verdict"], "inconclusive")
        self.assertEqual(v[cf1_design.RULES[560]]["verdict"], "inconclusive")
        self.assertEqual(v[cf1_design.RULES["relative"]]["verdict"], "inconclusive")
        self.assertFalse(any(x["disagree"] for k, x in v.items() if isinstance(x, dict) and "disagree" in x))
        with mock.patch.object(analyze_cf1, "MIN_73", 12), mock.patch.object(analyze_cf1, "MIN_560_BASE_OWN", 3), \
             mock.patch.object(analyze_cf1, "MIN_ZERO", 3), mock.patch.object(analyze_cf1, "MIN_FLOOR", 9):
            v = self.analyse("A", answers(reads))["verdicts"]
        for rule in (73, 560, "relative", "relative_floor"):
            self.assertEqual(v[cf1_design.RULES[rule]]["verdict"], "confirmed", rule)

    def test_summary(self):
        _, reads = cf1_design.steps("A", INPUTS, LOG)
        a = self.analyse("A", answers(reads, own_location=False))
        data = a["summary"]
        self.assertEqual(harness_result.check(data), [])
        self.assertEqual(data["verdicts"][cf1_design.RULES[359]], "inconclusive")
        self.assertEqual(data["models"]["A"]["current_locations_reported"]["p1"]["s1"], ["another"])
        self.assertIn("place_reads", data["models"]["A"]["rules"])
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "A", answers(reads))
            (Path(tmp)/"result.json").write_text(json.dumps(dict(success=False, captures=[])))
            analyze_cf1.analyse(tmp)
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result.build_cf1([Path(tmp)], "windows", "0123abc", "2026-12-12")

    def test_part_a_refutes_and_leaves_out(self):
        _, reads = cf1_design.steps("A", INPUTS, LOG)
        tag = lambda **k: next(r["tag"] for r in reads if all(r.get(x) == y for x, y in k.items()))
        wrong = {tag(row=359, subject="s2", case="grandparent", route="console"),
                 tag(row=73, subject="s1", case="u1", route="papyrus"),
                 tag(row=560, subject="s3", case="own", route="papyrus"),
                 tag(question="relative", base="r1", level=1)}
        v = self.analyse("A", answers(reads, wrong))["verdicts"]
        for rule in (359, 73, 560, "relative"):
            self.assertEqual(v[cf1_design.RULES[rule]]["verdict"], "refuted", rule)
        self.assertEqual(v[cf1_design.RULES[560]]["disagree"][0]["on"], "base")
        # A level the setlevel did not give, a subject not in its own location, a wrong pick: not judged.
        v = self.analyse("A", answers(reads, level_off=17))["verdicts"]
        self.assertEqual(v[cf1_design.RULES["relative_floor"]]["judged"], 6)
        v = self.analyse("A", answers(reads, own_location=False))["verdicts"]
        self.assertEqual(v[cf1_design.RULES[359]]["judged"], 0)
        lines = [l.replace(" global 1.000000", " global 0.000000") if l.split()[0] == tag(row=0, subject="s1")
                 else l for l in answers(reads)]
        v = self.analyse("A", lines)["verdicts"]
        self.assertFalse(v["pick"]["s1"])
        self.assertTrue(all(not c["judged"] for c in v[cf1_design.RULES[73]]["cases"]
                            if c["subject"] == "s1" and c["route"] == "console"))

    def shot_lines(self, reads, l0=None, off=None):
        l0 = l0 or {"energy": 48.0, "energy_alt": 42.0}
        out = ["k0 hitsarm 1"]
        for r in reads:
            if r["question"] != "shots":
                continue
            for tag in r["setv"]:
                asked = next(x for x in reads if x["tag"] == tag)["value"]
                out.append(f"{tag} setv 0.0 {asked} {asked} 2")
            t = INPUTS["b"]["typed"][0 if r["weapon"] == "energy" else 1]["typed_damage"]
            loss = l0[r["weapon"]] * cf1_design.energy_multiplier(t, r["er"])
            if off == (r["weapon"], r["resist"], r["er"]):
                loss *= 1.02
            for i in range(r["shots"]):
                d = 0.0 if i == 3 else loss  # one miss a point
                out.append(f"{r['tag']} shot {i} {50.0 + i} 1000.0 {1000.0 - d}")
        return out

    def test_part_b(self):
        _, reads = cf1_design.steps("B", INPUTS, LOG)
        a = self.analyse("B", self.shot_lines(reads))
        v = a["verdicts"][cf1_design.RULES["energy"]]
        self.assertEqual((v["verdict"], v["judged"]), ("confirmed", 10))
        two = a["verdicts"][cf1_design.RULES["factor_two"] + " (reported)"]
        self.assertTrue(two["energy"]["agrees"] and two["energy_alt"]["agrees"])
        v = self.analyse("B", self.shot_lines(reads, off=("energy_alt", 0, 40)))["verdicts"][cf1_design.RULES["energy"]]
        self.assertEqual(v["verdict"], "refuted")
        self.assertEqual([(d["weapon"], d["er"]) for d in v["disagree"]], [("energy_alt", 40)])
        # The physical-resistance controls: a loss that moved with it refutes the rule too.
        v = self.analyse("B", self.shot_lines(reads, off=("energy", 200, 0)))["verdicts"][cf1_design.RULES["energy"]]
        self.assertEqual(v["verdict"], "refuted")
        # Parts A and B in one summary; a second run of a part is refused.
        with tempfile.TemporaryDirectory() as a_dir, tempfile.TemporaryDirectory() as b_dir:
            reads_a = cf1_design.steps("A", INPUTS, LOG)[1]
            write_run(Path(a_dir), "A", answers(reads_a)); analyze_cf1.analyse(a_dir)
            write_run(Path(b_dir), "B", self.shot_lines(reads)); analyze_cf1.analyse(b_dir)
            data = harness_result.build_cf1([Path(a_dir), Path(b_dir)], "windows", "0123abc", "2026-12-12")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["method"]["parts"], ["A", "B"])
            self.assertEqual(data["verdicts"][cf1_design.RULES["energy"]], "confirmed")
            self.assertTrue(any(k.startswith("part_B/") for k in data["evidence_sha256"]))
            with self.assertRaisesRegex(ValueError, "same CF1 part"):
                harness_result.build_cf1([Path(b_dir), Path(b_dir)], "windows", "0123abc", "2026-12-12")
        a = self.analyse("B", self.shot_lines(reads, l0={"energy": 40.0, "energy_alt": 42.0}))
        self.assertEqual(a["verdicts"][cf1_design.RULES["energy"]]["verdict"], "confirmed")
        self.assertFalse(a["verdicts"][cf1_design.RULES["factor_two"] + " (reported)"]["energy"]["agrees"])


if __name__ == "__main__":
    unittest.main()
