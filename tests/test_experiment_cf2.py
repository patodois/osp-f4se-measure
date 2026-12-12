# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF2 (docs/cf2.md): the design's commands and closed patterns, the predictions, the input checks, the plan's pins
and the analysis of synthetic logs. Synthetic records only."""
from collections import Counter
from fractions import Fraction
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
import cf2_design
import analyze_cf2
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1}


def item(i, t, w, v):
    return dict(id=i, type=t, weight=w, value=v)


def entry(item_role=None, list_role=None, count=1, b10=0):
    e = dict(level=1, count=count, b10=b10)
    e.update({"item": item_role} if item_role else {"list": list_role})
    return e


def lst(i, entries, lvlf=3, lvld=0, lvlm=0):
    return dict(id=i, lvlf=lvlf, lvld=lvld, lvlm=lvlm, lvlg=None, llkc=0, lvsg=[], onam=0, entries=entries)


ITEMS = dict(
    a000=item(0x301, "AMMO", 0.0, 1), a001=item(0x302, "AMMO", 0.0, 2),
    w000=dict(id=0x401, type="WEAP", lnam="l000", dnam_ammo="a000", templated=True),
    w001=dict(id=0x402, type="WEAP", lnam="l001", dnam_ammo="a001", templated=True),
    i000=item(0x501, "MISC", 1.0, 5), i001=item(0x502, "MISC", 0.5, 7), i002=item(0x503, "ARMO", 2.0, 11),
    i003=item(0x504, "ALCH", 0.25, 3))
LISTS = dict(
    l000=lst(0x601, [entry("a000", count=c) for c in (3, 4, 5, 6, 7)]),
    l001=lst(0x602, [entry("a001", count=c) for c in (2, 3)]),
    # A use-all list with a maximum count of 1: a list giving i000 half the time, then i001, then i002.
    l002=lst(0x603, [entry(list_role="l003"), entry("i001"), entry("i002")], lvlf=5, lvlm=1),
    l003=lst(0x604, [entry("i000")], lvlf=0, lvld=50),
    # The container's list: every draw gives one item (never nothing).
    l004=lst(0x605, [entry("i000"), entry("i003")], lvlf=1))


def near(n, fixed):
    w = sum(c * ITEMS[r]["weight"] for r, c in fixed)
    v = sum(c * ITEMS[r]["value"] for r, c in fixed)
    return dict(role=f"near_{n}", route="near", plugin="Fallout4.esm", base=0x700 + n, ref=0x800 + n,
                pos=[n, 2 * n, -3], fixed=[dict(id=ITEMS[r]["id"], count=c, weight=ITEMS[r]["weight"],
                                                value=ITEMS[r]["value"]) for r, c in fixed], w_fixed=w, v_fixed=v)


def ref(n, fixed, lists):
    c = near(n, fixed)
    c.update(role=f"ref_{n}", route="ref", persistent=True, lists=[dict(list=r, count=k) for r, k in lists],
             p_lists_empty=0.0)
    del c["pos"]
    return c


INPUTS = dict(
    plugin="Fallout4.esm", plugins=PLUGINS, holder=0x999, items=ITEMS, lists=LISTS,
    containers=[near(1, [("i000", 2), ("i001", 1)]), near(2, [("i002", 3)]), near(3, [("i003", 4), ("i000", 1)]),
                ref(4, [("i001", 1)], [("l004", 1)]), ref(5, [("i002", 1)], [("l004", 2)])],
    ammo_cases=[dict(role="w1_c1", weapon="w000", count=1), dict(role="w1_c3", weapon="w000", count=3),
                dict(role="w2_c1", weapon="w001", count=1), dict(role="w2_c3", weapon="w001", count=3)],
    lvlm_cases=[dict(role="lvlm_1", list="l002", scope=True), dict(role="lvlm_2", list="l002", scope=True)])
INPUTS["containers"][1]["plugin"] = "DLCRobot.esm"


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in cf2_design.PARTS:
            steps, reads = cf2_design.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
                    if c.startswith("cgf "):
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertEqual(cf2_design.safety(steps), [])

    def test_part_a(self):
        steps, reads = cf2_design.steps("A", INPUTS, LOG)
        cs = [r for r in reads if r["question"] == "container"]
        self.assertEqual([r["container"] for r in cs], ["near_1", "near_2", "near_3", "ref_4", "ref_5"])
        self.assertEqual([r["function"] for r in cs], ["InventoryNear"] * 3 + ["Inventory"] * 2)
        self.assertEqual(cs[1]["expect_ref"], (1 << 24) | 0x802)
        self.assertEqual((cs[0]["w_fixed"], cs[0]["v_fixed"]), (2.5, 17))
        text = json.dumps(steps)
        self.assertIn('osp_probe.InventoryNear\\" \\"' + LOG + '\\" \\"k2\\" \\"DLCRobot.esm\\" 1794 2 4 -3', text)
        self.assertIn('osp_probe.Inventory\\" \\"' + LOG + '\\" \\"k4\\" \\"Fallout4.esm\\" 2052', text)
        self.assertEqual(cf2_design.fixed_sums(INPUTS, INPUTS["containers"][2]), (2.0, 17))

    def test_part_b(self):
        steps, reads = cf2_design.steps("B", INPUTS, LOG)
        ammo = [r for r in reads if r["question"] == "ammo"]
        self.assertEqual([(r["case"], r["count"], r["expect"]) for r in ammo],
                         [("w1_c1", 1, "k=1"), ("w1_c3", 3, "k=3"), ("w2_c1", 1, "k=1"), ("w2_c3", 3, "k=3")])
        text = json.dumps(steps)
        self.assertIn('osp_probe.Draws\\" \\"' + LOG + '\\" \\"k2\\" \\"Fallout4.esm\\" 2457 1025 3 200', text)
        self.assertEqual([r["expect"] for r in reads if r["question"] == "lvlm"], ["first_gave"] * 2)
        waits = [s["wait_ms"] for s in steps if "wait_ms" in s]
        self.assertGreaterEqual(sum(waits), 6 * (200 * cf2_design.MS_PER_DRAW + cf2_design.DRAW_MARGIN_MS))

    def test_predictions_by_the_models(self):
        m = analyze_cf2.ammo_models(INPUTS, INPUTS["ammo_cases"][1])
        totals = Counter()
        for o, p in m["k=3"].items():
            totals[sum(c for _, c in o)] += p
        self.assertEqual(min(totals), 9)
        self.assertEqual(max(totals), 21)
        self.assertEqual(totals[15], Fraction(19, 125))
        self.assertEqual(set(sum(c for _, c in o) for o in m["k=1 times 3"]), {9, 12, 15, 18, 21})
        lm = analyze_cf2.list_models(INPUTS, "l002")
        self.assertEqual(lm["first_gave"], {(("i000", 1),): Fraction(1, 2), (("i001", 1),): Fraction(1, 2)})
        self.assertEqual(lm["first"], {(("i000", 1),): Fraction(1, 2), (): Fraction(1, 2)})
        self.assertEqual(lm["ignored"][(("i000", 1), ("i001", 1), ("i002", 1))], Fraction(1, 2))
        self.assertEqual(analyze_cf2.most_given(INPUTS, "l004", "value"), 5)
        self.assertEqual(analyze_cf2.most_given(INPUTS, "l002", "value"), 23)

    def test_refusals(self):
        def bad(change, part="A"):
            d = json.loads(json.dumps(INPUTS))
            change(d)
            with self.assertRaises(ValueError):
                cf2_design.steps(part, d, LOG)

        bad(lambda d: d["containers"][0].update(w_fixed=9.0))
        bad(lambda d: d["containers"][0].update(lists=[dict(list="l004", count=1)]))
        bad(lambda d: d["containers"][3].update(p_lists_empty=0.02))
        bad(lambda d: d["containers"][3].update(plugin="DLCRobot.esm"))
        bad(lambda d: d["containers"][3].update(persistent=False))
        bad(lambda d: d["items"]["i003"].update(value=0))
        bad(lambda d: d["containers"].__setitem__(1, dict(d["containers"][1], role="near_1")))
        bad(lambda d: d["plugins"].update({"Other.esp": 2}))
        bad(lambda d: d["ammo_cases"][0].update(count=2), "B")
        bad(lambda d: d["items"]["w000"].update(templated=False), "B")
        bad(lambda d: d["lists"]["l000"].update(lvlf=1), "B")
        bad(lambda d: d["lists"]["l000"].update(lvlm=2), "B")
        bad(lambda d: d["lists"]["l002"].update(lvlm=0), "B")
        bad(lambda d: d["lvlm_cases"][0].update(scope=False), "B")
        bad(lambda d: d.update(lvlm_cases=d["lvlm_cases"][:1]), "B")
        with self.assertRaises(ValueError):
            cf2_design.steps("C", INPUTS, LOG)

    def test_safety_refuses_other_commands(self):
        steps, _ = cf2_design.steps("A", INPUTS, LOG)
        self.assertTrue(cf2_design.safety(steps + [dict(commands=['cgf "osp_probe.Setv" "x" "t" 1'])]))
        self.assertTrue(cf2_design.safety([dict(commands=["player.additem f 1"])]))
        self.assertEqual(cf2_design.safety([dict(commands=["ospsnap"])]), [])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/cf2_design.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf2.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf2", prepared=prepared, cf2_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(cf2_design, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(cf2_design, "PREREGISTRATION_SHA256",
                                   prereg_sha or hashlib.sha256(prereg).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        for part in cf2_design.PARTS:
            e = self.plan(part)["experiment"]
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf2", part, cf2_design.design_digest()))
            self.assertNotIn("extra", e["probe"])
        self.assertIn("cf2", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("A", inputs_sha="0" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("A", prereg_sha="0" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/cf2_design.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), cf2_design.PREREGISTRATION_SHA256)
        self.assertIn(cf2_design.INPUTS_SHA256, prereg.decode())
        self.assertIn(cf2_design.design_digest(), prereg.decode())

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--cf2-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["CF2", "--dry-run"])  # no --probe


def write_run(folder, part, lines, inputs=INPUTS):
    steps, reads = cf2_design.steps(part, inputs, LOG)
    plan = dict(name="cf2", plugin_installed_sha256="1" * 64,
                experiment=dict(name="cf2", part=part, design_version=cf2_design.VERSION,
                                design_sha256=cf2_design.design_digest(), inputs=inputs, inputs_sha256="2" * 64,
                                preregistration_sha256="3" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(success=True, captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/12/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def player(t):
    return f"{t} player 1 2 3 0 0 0 1"


def part_a_lines(reads, wrong=(), drawn=True, listing=False, missing=()):
    """What a game agreeing with the fixed sums (and, for containers with lists, drawing them) would write."""
    out = []
    cs = {c["role"]: c for c in INPUTS["containers"]}
    for r in reads:
        t = r["tag"]
        if r["question"] == "where":
            out.append(player(t))
            continue
        c = cs[r["container"]]
        if r["container"] in missing:
            out.append(f"{t} found none")
            continue
        w, v = r["w_fixed"], r["v_fixed"]
        listed = [(e["id"], e["count"]) for e in c["fixed"]]
        if c["route"] == "near":
            out.append(f"{t} found {r['expect_ref']} 1.0 2.0 3.0")
        elif drawn:
            # One draw of the list per entry count: i003 (weight 0.25, value 3) each time.
            n = sum(e["count"] for e in c["lists"])
            w, v = w + 0.25 * n, v + 3 * n
            listed.append((ITEMS["i003"]["id"], n))
        if r["container"] in wrong:
            v += 1000
        text = (f"{len(listed)} " + " ".join(f"{i} {k}" for i, k in listed)) if listing else "-1"
        out.append(f"{t} inventory 0 {w:.6f} {v}.000000 {text}")
    return out


def draw_lines(t, outcomes, ids, level=1):
    out = [f"{t} drawstart {level} 12.5 0"]
    for n, o in enumerate(outcomes):
        inv = " ".join(f"{ids[r]} {c}" for r, c in o)
        out.append(f"{t} draw {n} 0 7 {len(o)} {inv}".rstrip())
    out.append(f"{t} drawend {len(outcomes)} {level} 99.0")
    return out


def exact(dist, n):
    """n outcomes in the distribution's exact proportions (rounded)."""
    out = []
    for o, p in sorted(dist.items(), key=lambda kv: repr(kv[0])):
        out += [o] * int(round(p * n))
    return out


def part_b_lines(reads, ammo_model=None, lvlm_model="first_gave", weapon_too=True):
    ids = {r: it["id"] for r, it in ITEMS.items()}
    out = []
    for r in reads:
        t = r["tag"]
        if r["question"] == "where":
            out.append(player(t))
        elif r["question"] == "ammo":
            case = next(c for c in INPUTS["ammo_cases"] if c["role"] == r["case"])
            models = analyze_cf2.ammo_models(INPUTS, case)
            outcomes = exact(models[(ammo_model or "k={count}").format(count=r["count"]).replace(
                "k=1 times 1", "k=1")], 200)
            if weapon_too:
                outcomes = [o + ((case["weapon"], r["count"]),) for o in outcomes]
            out += draw_lines(t, outcomes, ids)
        elif r["question"] == "lvlm":
            out += draw_lines(t, exact(analyze_cf2.list_models(INPUTS, r["list"])[lvlm_model], 200), ids)
    return out


class AnalysisTests(unittest.TestCase):
    def analyse(self, part, lines, summary=True):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), part, lines)
            a = analyze_cf2.analyse(tmp)
            self.assertTrue((Path(tmp)/"analysis-cf2.json").is_file())
            if summary:
                a["summary"] = harness_result.build_cf2([Path(tmp)], "windows", "0123abc", "2026-12-12")
                self.assertEqual(harness_result.check(a["summary"]), [])
            return a

    def test_part_a_agrees_and_lists_drawn(self):
        _, reads = cf2_design.steps("A", INPUTS, LOG)
        with mock.patch.object(analyze_cf2, "MIN_NEAR", 3), mock.patch.object(analyze_cf2, "MIN_REF", 2):
            a = self.analyse("A", part_a_lines(reads))
            v = a["verdicts"]
            self.assertEqual(v[cf2_design.RULES["sums"]]["verdict"], "confirmed")
            lists = v[cf2_design.RULES["sums"] + " with leveled lists"]
            self.assertEqual(lists["verdict"], "lists drawn")
            self.assertEqual(lists["readings"], {"lists drawn": 2})
            self.assertEqual(a["player_levels"], [1, 1])
            a = self.analyse("A", part_a_lines(reads, listing=True))
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"] + " with leveled lists"]["verdict"], "lists drawn")
            a = self.analyse("A", part_a_lines(reads, drawn=False))
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"] + " with leveled lists"]["verdict"], "fixed sums")

    def test_part_a_refutes_and_counts_the_judged(self):
        _, reads = cf2_design.steps("A", INPUTS, LOG)
        with mock.patch.object(analyze_cf2, "MIN_NEAR", 3), mock.patch.object(analyze_cf2, "MIN_REF", 2):
            a = self.analyse("A", part_a_lines(reads, wrong=("near_2",)))
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"]]["verdict"], "refuted")
            a = self.analyse("A", part_a_lines(reads, missing=("near_3",)))
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"]]["verdict"], "inconclusive")
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"]]["judged"], 2)
            a = self.analyse("A", part_a_lines(reads, wrong=("ref_4",)))
            self.assertEqual(a["verdicts"][cf2_design.RULES["sums"] + " with leveled lists"]["verdict"],
                             "mixed or neither")
        # A found reference that is not the record's own is not judged.
        lines = [l.replace(f"found {reads[1]['expect_ref']} ", "found 5 ") for l in part_a_lines(reads)]
        a = self.analyse("A", lines)
        self.assertFalse(a["verdicts"][cf2_design.RULES["sums"]]["containers"][0]["judged"])

    def test_part_b_confirms(self):
        _, reads = cf2_design.steps("B", INPUTS, LOG)
        with mock.patch.object(analyze_cf2, "MIN_LVLM", 2):
            a = self.analyse("B", part_b_lines(reads))
        v = a["verdicts"]
        ammo = v[cf2_design.RULES["direct"]]
        self.assertEqual(ammo["verdict"], "confirmed", ammo["not_separated"])
        self.assertEqual(ammo["judged_three"], 2)
        self.assertEqual(ammo["cases"][1]["with_weapon"], ammo["cases"][1]["valid"])
        lv = v[cf2_design.RULES["first_gave"]]
        self.assertEqual(lv["verdict"], "confirmed", lv["not_separated"])
        self.assertEqual(lv["cases"][0]["rejected"], ["cap_after", "first", "first_passed", "ignored", "pick_first"])

    def test_part_b_refutes(self):
        _, reads = cf2_design.steps("B", INPUTS, LOG)
        a = self.analyse("B", part_b_lines(reads, ammo_model="k=1 times {count}", lvlm_model="cap_after"))
        self.assertEqual(a["verdicts"][cf2_design.RULES["direct"]]["verdict"], "refuted")
        self.assertEqual(a["verdicts"][cf2_design.RULES["direct"]]["disagree"], ["w1_c3", "w2_c3"])
        self.assertEqual(a["verdicts"][cf2_design.RULES["first_gave"]]["verdict"], "refuted")
        a = self.analyse("B", part_b_lines(reads, ammo_model="k=1"))
        self.assertEqual(a["verdicts"][cf2_design.RULES["direct"]]["disagree"], ["w1_c3", "w2_c3"])

    def test_part_b_minimum(self):
        _, reads = cf2_design.steps("B", INPUTS, LOG)
        lines = [l for l in part_b_lines(reads) if not re.match(r"k[24] draw ", l)]
        a = self.analyse("B", lines)
        self.assertEqual(a["verdicts"][cf2_design.RULES["direct"]]["verdict"], "inconclusive")
        self.assertEqual(a["verdicts"][cf2_design.RULES["direct"]]["judged_three"], 0)
        self.assertEqual(a["verdicts"][cf2_design.RULES["first_gave"]]["verdict"], "inconclusive")

    def test_power_before_the_run(self):
        p = analyze_cf2.power(INPUTS, runs=20, draws=200)
        self.assertEqual(p["ammo"]["w1_c3"]["rejects"]["k=1 times 3"], 1.0)
        self.assertEqual(p["lvlm"]["lvlm_1"]["rejects"]["first"], 1.0)
        self.assertEqual(sum(p["verdicts"].values()), 40)

    def test_reported_after_the_run(self):
        _, reads = cf2_design.steps("A", INPUTS, LOG)
        a = self.analyse("A", part_a_lines(reads, wrong=("near_2",), drawn=False))
        rep = a["summary"]["models"]["A"]["reported_after_the_run"]
        self.assertEqual(rep["near_2"], dict(listed=False, weight_less_fixed=0.0, value_less_fixed=1000))
        self.assertEqual(rep["ref_5"]["list_units"], 2)
        self.assertEqual(rep["ref_5"]["value_less_fixed"], 0)
        self.assertIn("reported, not judged", a["summary"]["notes"])

    def test_the_committed_result(self):
        data = json.loads((harness.ROOT/"results"/"cf2-windows-2026-12-12.json").read_text())
        self.assertEqual(harness_result.check(data), [])
        self.assertEqual(sorted(data["models"]), ["A", "B"])
        for part in data["models"].values():
            self.assertEqual(part["preregistration_sha256"], cf2_design.PREREGISTRATION_SHA256)
            self.assertEqual(part["inputs_sha256"], cf2_design.INPUTS_SHA256)
            self.assertEqual(part["design_sha256"], cf2_design.design_digest())
        self.assertEqual(data["verdicts"][cf2_design.RULES["sums"]], "refuted")
        self.assertEqual(data["verdicts"][cf2_design.RULES["direct"]], "confirmed")
        self.assertEqual(data["verdicts"][cf2_design.RULES["first_gave"]], "confirmed")

    def test_failed_run_not_judged_and_no_log(self):
        _, reads = cf2_design.steps("A", INPUTS, LOG)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "A", part_a_lines(reads))
            (Path(tmp)/"result.json").write_text(json.dumps(dict(success=False, captures=[])))
            analyze_cf2.analyse(tmp)
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result.build_cf2([Path(tmp)], "windows", "0123abc", "2026-12-12")
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf2.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
