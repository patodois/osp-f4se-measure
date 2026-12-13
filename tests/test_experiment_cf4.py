# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF4 (docs/cf4.md): the design's commands and closed patterns, the predictions and readings, the input checks,
the plan's pins and the analysis of synthetic logs. Synthetic records only."""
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
import cf4_design as D
import analyze_cf4
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1}
ROOT_LOC = 0x2CF0


def cell(n, why, chain, lcsr=False, radius=False, flagged=(), controls=()):
    return dict(role=f"c{n:02d}", coc=f"Cell{n}", cell=0x1000 + n, why=why, location=chain[0] if chain else None,
                chain=list(chain), features=dict(xlcn=bool(chain), lcsr=lcsr if chain else None, depth=len(chain),
                                                 parent_radius=radius), flagged=list(flagged), controls=list(controls))


TOUR = [cell(1, "dead", [0x2001, ROOT_LOC], flagged=[0x3001]),
        cell(2, "dead", [], flagged=[0x3002]),
        cell(3, "dead", [0x2003, 0x2103, ROOT_LOC], lcsr=True, flagged=[0x3003, 0x3004]),
        cell(4, "dead", [], flagged=[0x3005]),
        cell(5, "dead", [0x2005], flagged=[0x3006]),
        cell(6, "dead", [], flagged=[0x3007])] + \
       [cell(n, "place", [0x2000 + n, 0x2100 + n, ROOT_LOC], lcsr=n % 2 == 0) for n in range(7, 12)] + \
       [cell(n, "control", [0x2000 + n, 0x2100 + n, ROOT_LOC], lcsr=True, controls=[0x3000 + n]) for n in range(12, 17)] + \
       [cell(17, "replication", [0x2017, 0x2117, ROOT_LOC], radius=True)]


def container(role, loaded, units, entries, fixed=(), cell_role=None, n=0):
    c = dict(role=role, ref=0x4000 + n, base=0x5000 + n, loaded=loaded, cell=cell_role, persistent=not loaded,
             fixed=[dict(id=i, count=k, weight=w, value=v, type="MISC", zero=z) for i, k, w, v, z in fixed],
             list_units=units, list_entries=entries,
             leaves={str(0x601): [1.0, 5, False], str(0x602): [0.5, 3, True]})
    if loaded:
        c["pos"] = [n, 2 * n, -3]
    return c


CONTAINERS = [container(f"u{n:02d}", False, 2 + n % 3, 1 + n % 2, fixed=[(0x701, 2, 1.5, 4, False)] if n < 3 else (),
                        n=n) for n in range(1, 11)] + \
             [container(f"l{n:02d}", True, 3, 2, cell_role=f"c{n:02d}", n=20 + n) for n in range(1, 16)]
DOSES = [dict(role=f"d{n + 1}", item=0x6001 + n, odds=o, magnitude=m, spell=0x6101 + n, cure=0x6201 + n % 3,
              cure_magnitude=9999.0)
         for n, (o, m) in enumerate([("odds1", 15.0), ("odds1", 20.0), ("odds2", 25.0), ("odds3", 35.0),
                                     ("odds4", 35.0), ("odds5", 50.0)])]
INPUTS = dict(plugin="Fallout4.esm", plugins=PLUGINS, root_location=ROOT_LOC, health="HealthAv", tour=TOUR,
              containers=CONTAINERS, odds={f"odds{k}": dict(id=0x6300 + k) for k in range(1, 6)}, count_av=0x6400,
              doses=DOSES)


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in D.PARTS:
            steps, reads = D.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
                    if c.startswith("cgf "):
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertEqual(D.safety(steps, INPUTS), [])

    def test_part_a(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        text = json.dumps(steps)
        # The unloaded containers first, at the save's place, before the health and the first load.
        first_coc = text.index("coc Cell1")
        self.assertLess(text.index('\\"k10\\" \\"Fallout4.esm\\"'), first_coc)
        self.assertLess(text.index("player.setav HealthAv 5000"), first_coc)
        cocs = re.findall(r"coc (Cell[0-9]+)", text)
        self.assertEqual(cocs, [f"Cell{n}" for n in range(1, 18)])
        q = [r["question"] for r in reads]
        self.assertEqual(q.count("cell"), 17)
        self.assertEqual(q.count("location"), 17)
        self.assertEqual(q.count("dead"), 7 + 5)
        self.assertEqual(q.count("actor_location"), 12)
        self.assertEqual(q.count("container"), 25)
        # A cell without a location is asked about the root location; the chain is in load-order IDs.
        loc = [r for r in reads if r["question"] == "location"]
        self.assertEqual(loc[1]["chain"], [])
        self.assertIn(f'\\"location\\" {ROOT_LOC}', text)
        self.assertEqual(loc[1]["previous_cell"], "c01")
        near = [r for r in reads if r["question"] == "container" and r["loaded"]]
        self.assertEqual(near[0]["function"], "InventoryNear")
        self.assertIn('osp_probe.InventoryNear\\" \\"' + LOG, text)
        u = [r for r in reads if r["question"] == "container" and not r["loaded"]]
        self.assertEqual((u[0]["w_fixed"], u[0]["v_fixed"], u[0]["units"], u[0]["entries"]), (3.0, 8, 3, 2))
        # Each container read is alone in its batch.
        for s in steps:
            calls = [c for c in s.get("commands", []) if "Inventory" in c]
            self.assertLessEqual(len(calls), 1)

    def test_part_b(self):
        steps, reads = D.steps("B", INPUTS, LOG)
        text = json.dumps(steps)
        self.assertIn("player.aps osp_hits", text)
        doses = [r for r in reads if r["question"] == "dose"]
        self.assertEqual(len(doses), 18)
        self.assertEqual([(r["mode"], r["n"]) for r in doses[:3]], [(1, 2), (2, 2), (1, 1)])
        # odds1 is slot 12; the plan word: mode 1, N 2, odds slot 12, count slot 9.
        self.assertEqual(D.plan_word(1, 2, 12), 1 + 20 + 1200000 + 90000000)
        self.assertIn(f'osp_probe.EfDose\\" \\"{LOG}\\" \\"{doses[0]["tag"]}\\" \\"Fallout4.esm\\" {0x6001} '
                      f'{0x6201} {0x6101} 0 91200021', text)
        av = [r for r in reads if r["question"] == "av"]
        self.assertEqual(len(av), 6)

    def test_location_candidates(self):
        t1, t2, t17 = TOUR[0], TOUR[1], TOUR[16]
        self.assertEqual(D.predicted_location("own", t1, 0), 0x2001)
        self.assertEqual(D.predicted_location("lcsr_or_parent", t1, 0), ROOT_LOC)
        self.assertEqual(D.predicted_location("radius_parent", t1, 0), 0x2001)
        self.assertEqual(D.predicted_location("own", t2, 0x2001), 0)
        self.assertEqual(D.predicted_location("own_or_previous", t2, 0x2001), 0x2001)
        self.assertEqual(D.predicted_location("radius_parent", t17, 0), 0x2117)
        self.assertEqual(D.predicted_location("lcsr_or_parent", TOUR[2], 0), 0x2003)
        self.assertEqual(D.predicted_location("lcsr_or_parent", TOUR[4], 0), 0x2005)  # no parent
        self.assertEqual(D.location_outcome(0x2117, t17, 0), "parent")
        self.assertEqual(D.location_outcome(0, t2, 0x2001), "none")
        self.assertEqual(D.location_outcome(0x2001, t2, 0x2001), "previous")
        self.assertEqual(D.location_outcome(ROOT_LOC, TOUR[2], 0), "grandparent")
        self.assertEqual(D.location_outcome(0x9999, TOUR[2], 0), "other")

    def test_refusals(self):
        def bad(change, part="A"):
            d = json.loads(json.dumps(INPUTS))
            change(d)
            with self.assertRaises(ValueError):
                D.steps(part, d, LOG)

        bad(lambda d: d["tour"][0].update(chain=[], location=None, features=dict(
            xlcn=False, lcsr=None, depth=0, parent_radius=False)))  # the first cell has no location
        bad(lambda d: d["tour"][2].update(chain=[], location=None, features=dict(
            xlcn=False, lcsr=None, depth=0, parent_radius=False)))  # two cells without a location in a row
        bad(lambda d: d["tour"][0].update(coc="Cell 1"))
        bad(lambda d: d["tour"][0].update(why="other"))
        bad(lambda d: d["tour"][0].update(flagged=[]))
        bad(lambda d: d["tour"][1].update(flagged=[0x3001]))
        bad(lambda d: d["tour"][0]["features"].update(depth=3))
        bad(lambda d: d.update(tour=d["tour"][:11]))
        bad(lambda d: d["containers"][0].update(persistent=False))
        bad(lambda d: d["containers"][0].update(list_units=0, list_entries=0))
        bad(lambda d: d["containers"][10].update(cell="c99"))
        bad(lambda d: d["containers"][10].pop("pos"))
        bad(lambda d: d["containers"][0].update(leaves={}))
        bad(lambda d: d.update(containers=d["containers"][:16]))
        bad(lambda d: d.update(health="Health Av"))
        bad(lambda d: d["plugins"].update({"Other.esp": 2}))
        bad(lambda d: d["doses"][0].update(odds="odds9"), "B")
        bad(lambda d: d["doses"][0].update(cure_magnitude=50.0), "B")
        bad(lambda d: [x.update(magnitude=25.0) for x in d["doses"]], "B")
        bad(lambda d: d.update(doses=d["doses"][:4]), "B")
        with self.assertRaises(ValueError):
            D.steps("C", INPUTS, LOG)

    def test_safety_refuses_other_commands(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        self.assertTrue(D.safety(steps + [dict(commands=['cgf "osp_probe.Setv" "x" "t" 1'])], INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc OtherCell"])], INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.setav HealthAv 1"])], INPUTS))
        self.assertTrue(D.safety([dict(commands=['cgf "osp_probe.Ask" "x" "t" "player" "Fallout4.esm" 0 "kill" 0'])],
                                 INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.additem f 1"])], INPUTS))
        self.assertEqual(D.safety([dict(commands=["ospsnap", "coc Cell3"])], INPUTS), [])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf4.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf4", prepared=prepared, cf4_part=part, probe=pex, documents=tmp,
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
        a = self.plan("A")["experiment"]
        self.assertEqual((a["name"], a["part"], a["design_sha256"]), ("cf4", "A", D.design_digest()))
        self.assertNotIn("extra", a["probe"])
        b = self.plan("B")["experiment"]
        self.assertEqual([x["script"] for x in b["probe"]["extra"]], ["osp_hits"])
        self.assertIn("cf4", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "osp_hits"):
            self.plan("B", hits=False)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("A", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("A", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--cf4-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["CF4", "--dry-run"])  # no --probe


def write_run(folder, part, lines, inputs=INPUTS):
    steps, reads = D.steps(part, inputs, LOG)
    plan = dict(name="cf4", plugin_installed_sha256="1" * 64,
                experiment=dict(name="cf4", part=part, design_version=D.VERSION, design_sha256=D.design_digest(),
                                inputs=inputs, inputs_sha256="2" * 64, preregistration_sha256="3" * 64, reads=reads,
                                probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(success=True, captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/12/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def player(t):
    return f"{t} player 1 2 3 0 0 0 1"


def part_a_lines(reads, location="own", alive_flagged=(), off_cell=(), unloaded="units_off", loaded="listing_sums"):
    """What a game following the given location candidate and container readings would write."""
    out, previous, cur = [], 0, {}
    tour = {t["role"]: t for t in TOUR}
    cs = {c["role"]: c for c in CONTAINERS}
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "where":
            out.append(player(t))
        elif q == "cell":
            ok = r["cell"] not in off_cell
            out.append(f"{t} ask 20 {int(ok)} {r['expect_cell'] if ok else 7}")
        elif q == "location":
            read = D.predicted_location(location, tour[r["cell"]], previous)
            cur[r["cell"]] = read
            out.append(f"{t} ask 20 1 {read}")
            previous = read
        elif q == "dead":
            dead = r["expect_dead"]
            if r["actor_class"] == "flagged" and r["expect_ref"] in alive_flagged:
                dead = 0
            out.append(f"{t} deadref {dead} 0 1 ref")
        elif q == "actor_location":
            out.append(f"{t} ask 30 1 {cur[r['cell']]}")
        elif q == "container":
            c = cs[r["container"]]
            reading = loaded if r["loaded"] else unloaded
            listing = [(e["id"], e["count"]) for e in c["fixed"]]
            if reading == "units_off":
                w, v = r["w_fixed_nonzero"] - r["units"], r["v_fixed"] - r["units"]
            elif reading == "fixed_sums":
                w, v = r["w_fixed"], r["v_fixed"]
            else:  # the lists drawn: two of the first leaf and one of the second (weight 0.5, zero class)
                listing += [(0x601, 2), (0x602, 1)]
                w = r["w_fixed"] + 2.0 + (0.0 if reading == "listing_sums_zero" else 0.5)
                v = r["v_fixed"] + 13
            if r["loaded"]:
                out.append(f"{t} found {r['expect_ref']} 1.0 2.0 3.0")
            text = f"{len(listing)} " + " ".join(f"{i} {k}" for i, k in listing) if listing else "-1"
            out.append(f"{t} inventory 0 {w:.6f} {v}.000000 {text}")
    return out


def part_b_lines(reads, rise=None, cure_to_rest=True, rest=-70.0, held=0):
    out, value = [], {}
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "where":
            out.append(player(t))
        elif q == "av":
            out.append(f"{t} hitsav 9 1")
        elif q == "arm":
            out.append(f"{t} hitsarm 1")
        elif q == "dose":
            k, m = r["odds"], r["magnitude"] if rise is None else rise
            o = value.setdefault(k, rest)
            for c in range(r["n"]):
                if r["mode"] == 1:
                    o1 = rest if cure_to_rest else o - 9999
                    out.append(f"{t} cure {c} {o} {o1} {o1} {held} -1 0 1.0")
                    o = o1
                out.append(f"{t} dose {c} 0 {held} -1 0 0 {o} {o + m} 2.0")
                o = o + m
            value[k] = o
            out.append(f"{t} doseend {r['n']} 0 3.0")
    return out


class AnalysisTests(unittest.TestCase):
    def analyse(self, part, lines):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), part, lines)
            a = analyze_cf4.analyse(tmp)
            self.assertTrue((Path(tmp)/"analysis-cf4.json").is_file())
            return a

    def test_part_a_confirms_and_reads_the_candidates(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = self.analyse("A", part_a_lines(reads))["verdicts"]
        self.assertEqual(a["dead_flag"]["verdict"], "confirmed")
        self.assertEqual(a["dead_flag"]["judged"], 7)
        self.assertEqual(a["controls_alive"]["alive"], 5)
        loc = a["current_location"]
        self.assertEqual(loc["judged"], 17)
        self.assertIn("own", loc["candidates_at_every_cell"])
        self.assertNotIn("own_or_previous", loc["candidates_at_every_cell"])
        self.assertNotIn("lcsr_or_parent", loc["candidates_at_every_cell"])
        self.assertNotIn("radius_parent", loc["candidates_at_every_cell"])
        self.assertEqual(loc["outcomes"]["none"], 3)
        self.assertTrue(all(x["same_as_player"] for x in loc["actor_locations"]))
        self.assertEqual(a["containers_unloaded"]["readings_at_every_container"], ["units_off"])
        self.assertEqual(a["containers_loaded"]["readings_at_every_container"], ["listing_sums"])

    def test_part_a_other_candidates_and_readings(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = self.analyse("A", part_a_lines(reads, location="own_or_previous", unloaded="fixed_sums",
                                           loaded="listing_sums_zero"))["verdicts"]
        self.assertEqual(a["current_location"]["candidates_at_every_cell"], ["own_or_previous"])
        self.assertEqual(a["current_location"]["outcomes"]["previous"], 3)
        self.assertEqual(a["containers_unloaded"]["readings_at_every_container"], ["fixed_sums"])
        self.assertEqual(a["containers_loaded"]["readings_at_every_container"], ["listing_sums_zero"])
        a = self.analyse("A", part_a_lines(reads, location="radius_parent"))["verdicts"]
        self.assertEqual(sorted(a["current_location"]["candidates_at_every_cell"]), ["radius_parent"])
        a = self.analyse("A", part_a_lines(reads, location="lcsr_or_parent"))["verdicts"]
        self.assertEqual(a["current_location"]["candidates_at_every_cell"], ["lcsr_or_parent"])

    def test_part_a_refutes_and_counts_the_judged(self):
        _, reads = D.steps("A", INPUTS, LOG)
        a = self.analyse("A", part_a_lines(reads, alive_flagged=[0x3003]))["verdicts"]
        self.assertEqual(a["dead_flag"]["verdict"], "refuted")
        # Out of the cell: its actors, location and containers are not judged.
        a = self.analyse("A", part_a_lines(reads, off_cell=["c01", "c03", "c05"]))["verdicts"]
        self.assertEqual(a["dead_flag"]["judged"], 3)
        self.assertEqual(a["dead_flag"]["verdict"], "inconclusive")
        self.assertEqual(a["current_location"]["judged"], 14)
        self.assertEqual(a["containers_loaded"]["judged"], 12)
        a = self.analyse("A", part_a_lines(reads, off_cell=[f"c{n:02d}" for n in range(1, 7)]))["verdicts"]
        self.assertEqual(a["current_location"]["verdict"], "too few cells judged")
        self.assertEqual(a["containers_loaded"]["verdict"], "too few containers judged")
        # Nothing at all answered.
        a = self.analyse("A", [])["verdicts"]
        self.assertEqual(a["dead_flag"]["verdict"], "inconclusive")

    def test_part_b_confirms(self):
        _, reads = D.steps("B", INPUTS, LOG)
        a = self.analyse("B", part_b_lines(reads))
        v = a["verdicts"]["addiction_odds"]
        self.assertEqual(v["verdict"], "confirmed", v)
        self.assertEqual(v["judged_items"], 6)
        self.assertGreaterEqual(v["stacked_cures"], 6)
        self.assertEqual(a["slots_set"], 6)

    def test_part_b_refutes(self):
        _, reads = D.steps("B", INPUTS, LOG)
        for lines in (part_b_lines(reads, rise=25.0), part_b_lines(reads, cure_to_rest=False),
                      part_b_lines(reads, held=1)):
            self.assertEqual(self.analyse("B", lines)["verdicts"]["addiction_odds"]["verdict"], "refuted")

    def test_part_b_scope_and_minimum(self):
        _, reads = D.steps("B", INPUTS, LOG)
        # A rest of 10: the 50 item's two stacked doses (from 60 and 110) are above the cap, reported, not judged.
        v = self.analyse("B", part_b_lines(reads, rest=10.0))["verdicts"]["addiction_odds"]
        d6 = next(x for x in v["items"] if x["item"] == "d6")
        self.assertEqual((d6["dose_lines"], d6["judged_doses"]), (5, 3))
        self.assertFalse(d6["judged"])
        self.assertEqual(v["verdict"], "confirmed")
        lines = [l for l in part_b_lines(reads) if not any(f" {r['tag']} " in f" {l}" for r in reads
                                                           if r.get("item") in ("d1", "d2"))]
        self.assertEqual(self.analyse("B", lines)["verdicts"]["addiction_odds"]["verdict"], "inconclusive")


class SummaryTests(unittest.TestCase):
    def test_summary_of_both_parts_passes_the_check(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            _, ra = D.steps("A", INPUTS, LOG)
            write_run(Path(a), "A", part_a_lines(ra, location="radius_parent", loaded="fixed_sums"))
            _, rb = D.steps("B", INPUTS, LOG)
            write_run(Path(b), "B", part_b_lines(rb))
            analyze_cf4.analyse(a)
            analyze_cf4.analyse(b)
            s = harness_result.build_cf4([Path(a), Path(b)], "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(s["verdicts"]["dead_flag"], "confirmed")
            self.assertEqual(s["verdicts"]["addiction_odds"], "confirmed")
            rep = s["models"]["A"]["reported_after_the_run"]
            self.assertEqual(rep["current_location"]["places_telling_radius_parent_apart"]["own"], ["c17"])
            self.assertEqual(rep["containers_loaded"]["empty_zero"], 15)
            with self.assertRaises(ValueError):
                harness_result.build_cf4([Path(a), Path(a)], "windows", "0123abc", "2026-12-13")


if __name__ == "__main__":
    unittest.main()
