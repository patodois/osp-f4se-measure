# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF11 (docs/cf11.md): the design's commands and safety, the input checks, the plan's pins, the pre-pass and the
analysis of synthetic probe logs: the land tours on a synthetic cell (heights that tell every family apart), part B
on synthetic placed copies. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf11_design as D
import analyze_cf11
import run_experiment as harness
import harness_result
from test_experiment_cf8 import field, cell, signed

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1, "DLCNukaWorld.esm": 6}
FAM = ("units4", "units16", "colfirst", "stream", "north", "east")


def land():
    cells = [cell("u1", 1, 2, -1), cell("u2", 2, 5, -1)]
    pts = []
    for n, c in enumerate(cells):
        x0, y0 = 4096.0 * c["grid"][0], 4096.0 * c["grid"][1]
        got = dict(vertex=0, spacing=0, quad=0)
        for r in range(2, 31, 3):
            for k in range(3 + n, 31, 4):
                x, y = x0 + 128.0 * k, y0 + 128.0 * r
                cand = D.land_candidates(c, x, y)
                if got["vertex"] < 14 and D.separates(cand, "swne", FAM):
                    got["vertex"] += 1
                    pts.append(dict(role=f"{c['role']}v{k:02d}{r:02d}", cell=c["role"], kind="vertex", spacing=0, x=x, y=y))
                elif got["spacing"] < 5 and D.separates(cand, "swne", ("spacing124",)):
                    got["spacing"] += 1
                    pts.append(dict(role=f"{c['role']}s{k:02d}{r:02d}", cell=c["role"], kind="vertex", spacing=1, x=x, y=y))
                xq, yq = x + 64.0, y + 64.0
                if got["quad"] < 7 and D.separates(D.land_candidates(c, xq, yq), "swne", ("nwse",)):
                    got["quad"] += 1
                    pts.append(dict(role=f"{c['role']}q{k:02d}{r:02d}", cell=c["role"], kind="quad", x=xq, y=yq))
    return dict(cells=cells, points=pts)


TID = 0x0005_0001
KNOWN = [dict(id=0x0005_0100 + k, weight=0.5 * k, value=3 + k) for k in range(6)]
R1 = dict(role="r1", plugin="DLCNukaWorld.esm", base=0x4321,
          fixed=[dict(id=(6 << 24) | (0x900 + k), count=1, kind="WEAP", templated=k < 3, weight=None, value=None)
                 for k in range(5)])
INPUTS = dict(plugins=PLUGINS, plugin="Fallout4.esm", health="Health", health_av=0x700, land=land(),
              containers=[dict(role="m1", plugin="Fallout4.esm", base=0x3001, templated=dict(id=TID, count=5),
                               known=KNOWN), R1])
PTS = INPUTS["land"]["points"]
VERTEX = [p["role"] for p in PTS if p["kind"] == "vertex" and not p["spacing"]]
SPACING = [p["role"] for p in PTS if p.get("spacing") == 1]
QUADS = [p["role"] for p in PTS if p["kind"] == "quad"]
R = D.LAND_RULES


def copy(**change):
    i = json.loads(json.dumps(INPUTS))
    i.update(change)
    return i


class DesignTests(unittest.TestCase):
    def test_the_synthetic_land_has_enough_points(self):
        self.assertEqual((len(VERTEX), len(SPACING), len(QUADS)), (28, 10, 14))

    def test_three_tours_and_no_border(self):
        st_p, reads_p = D.steps("P", INPUTS, LOG)
        st_t, reads_t = D.steps("LT", INPUTS, LOG)
        st_u, reads_u = D.steps("LU", INPUTS, LOG)
        self.assertEqual(st_p, st_t)
        q = [r["question"] for r in reads_t]
        self.assertEqual((q.count("land"), q.count("border"), q.count("tour_cell")), (len(PTS), 0, 2))
        for st, part in ((st_p, "P"), (st_t, "LT"), (st_u, "LU")):
            self.assertEqual(D.safety(st, part, INPUTS), [])
            self.assertTrue(D.safety(st, "B", INPUTS))
        land_t = [r["role"] for r in reads_t if r["question"] == "land"]
        land_u = [r["role"] for r in reads_u if r["question"] == "land"]
        self.assertEqual(land_u, list(reversed(land_t)))
        cmds = [c for s in st_t for c in s.get("commands", [])]
        self.assertEqual([c for c in cmds if c.startswith("coc ")], ["coc TestCell1", "coc TestCell2"])

    def test_part_b_copies_one_a_batch(self):
        st, reads = D.steps("B", INPUTS, LOG)
        q = [(r["question"], r.get("container")) for r in reads]
        self.assertEqual((q.count(("copy", "m1")), q.count(("copy", "r1"))), (D.COPIES_M, D.COPIES_R))
        self.assertEqual(D.safety(st, "B"), [])
        batches = [s for s in st if s.get("commands") and any("InventoryPlaced" in c for c in s["commands"])]
        self.assertEqual(len(batches), D.COPIES_M + D.COPIES_R)
        self.assertTrue(all(sum("InventoryPlaced" in c for c in s["commands"]) == 1 for s in batches))

    def test_input_refusals(self):
        def bad(part, i):
            with self.assertRaises(ValueError):
                D.steps(part, i, LOG)
        c = json.loads(json.dumps(INPUTS["containers"])); c[0]["known"].append(dict(id=TID, weight=1.0, value=1))
        bad("B", copy(containers=c))
        c = json.loads(json.dumps(INPUTS["containers"])); c[1]["fixed"] = [dict(e, templated=False) for e in c[1]["fixed"]]
        bad("B", copy(containers=c))
        bad("B", copy(containers=INPUTS["containers"][:1]))
        l = json.loads(json.dumps(INPUTS["land"])); l["points"].append(dict(PTS[0], role="b1", kind="border"))
        bad("P", copy(land=l))
        l = json.loads(json.dumps(INPUTS["land"])); l["points"] = [p for p in l["points"] if p["role"] not in QUADS[:3]]
        bad("LT", copy(land=l))

    def test_describe_counts_the_batches(self):
        d = D.describe(INPUTS)
        self.assertEqual(d["B"]["reads"], D.COPIES_M + D.COPIES_R + 2)
        self.assertGreater(d["P"]["expected_minutes"], d["P"]["minutes"])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf11.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf11", prepared=prepared, cf11_part=part, probe=pex, documents=tmp,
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
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf11", part, D.design_digest()))
        self.assertIn("cf11", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("P", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("B", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        for rule in [r[0] for r in R] + [D.REPORTED_LAND[0], D.RULE_B]:
            self.assertIn(rule, prereg.decode())


def write_run(folder, part, lines, t=1, ok=True):
    folder.mkdir()
    steps, reads = D.steps(part, INPUTS, LOG)
    plan = dict(name="cf11", experiment=dict(name="cf11", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(success=ok)))
    (folder/"harness.jsonl").write_text(json.dumps(dict(event="preflight", time_ns=t)) + "\n")
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return folder


def lines_land(part, reading="swne", off=(), on_object=(), blocked=()):
    _, reads = D.steps(part, INPUTS, LOG)
    cells = {c["role"]: c for c in INPUTS["land"]["cells"]}
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "where":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "health":
            out.append(f"{t} values 5000 724 1.0")
        elif q == "tour_cell":
            out.append(f"{t} ask 20 1 {r['expect_cell']}")
        elif q == "land":
            c = D.land_candidates(cells[r["cell"]], r["x"], r["y"])
            key = reading
            if r["role"] in off:
                key = "nwse" if r["kind"] == "quad" else "spacing124" if r["spacing"] else "units4"
            if r["kind"] == "quad" and key not in ("swne", "nwse"):
                key = "swne"
            z = c[key] if not isinstance(c[key], tuple) else c[key][0]
            if r["role"] in on_object:
                z = max(v if not isinstance(v, tuple) else max(v) for v in c.values()) + 40.0
            x = r["x"] + (30.0 if r["role"] in blocked else 0.0)
            out.append(f"{t} player {x:.6f} {r['y']:.6f} {z:.6f} 0 0 0.5 1")
    return out


def verdicts(a):
    return {k: x["verdict"] for k, x in a["verdicts"].items()}


class LandTests(unittest.TestCase):
    def test_the_prepass_excludes_only_points_at_no_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = write_run(Path(tmp)/"p", "P", lines_land("P", on_object=(VERTEX[0], QUADS[0]), off=(VERTEX[1],),
                                                         blocked=(VERTEX[2],)))
            a = analyze_cf11.analyse(p)
            self.assertEqual(a["excluded"], sorted([VERTEX[0], QUADS[0]]))
            self.assertNotIn("verdicts", a)
            # the same object in LT: the excluded points are not judged, so the rules confirm
            t = write_run(Path(tmp)/"t", "LT", lines_land("LT", on_object=(VERTEX[0], QUADS[0])), t=2)
            v = analyze_cf11.analyse(t)
            self.assertEqual(v["prepass"]["run"], "p")
            want = {r[0]: "confirmed" for r in R + (D.REPORTED_LAND,)}
            want["land_quad_diagonal_nw_se_v1"] = "refuted"
            self.assertEqual(verdicts(v), want)
            # a point at an alternative in P stays in, and leaves its rule open in LT
            t2 = write_run(Path(tmp)/"t2", "LT", lines_land("LT", off=(VERTEX[1],)), t=3)
            self.assertEqual(verdicts(analyze_cf11.analyse(t2))["land_vhgt_units_8_v1"], "inconclusive")
            # an object P did not see leaves the rule open (no exclusion after the pre-pass)
            t3 = write_run(Path(tmp)/"t3", "LT", lines_land("LT", on_object=(VERTEX[5],)), t=4)
            self.assertEqual(verdicts(analyze_cf11.analyse(t3))["land_grid_origin_southwest_v1"], "inconclusive")

    def test_the_earliest_good_prepass_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp)/"a-failed", "P", lines_land("P"), t=1, ok=False)
            write_run(Path(tmp)/"b-late", "P", lines_land("P"), t=9)
            write_run(Path(tmp)/"c-early", "P", lines_land("P", on_object=(VERTEX[3],)), t=5)
            t = write_run(Path(tmp)/"t", "LT", lines_land("LT"), t=10)
            a = analyze_cf11.analyse(t)
            self.assertEqual((a["prepass"]["run"], a["prepass"]["excluded"]), ("c-early", [VERTEX[3]]))
            a = analyze_cf11.analyse(t, prepass=Path(tmp)/"b-late")
            self.assertEqual(a["prepass"]["excluded"], [])

    def test_no_prepass_judges_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = analyze_cf11.analyse(write_run(Path(tmp)/"t", "LT", lines_land("LT")))
            self.assertEqual((a["prepass"], a["verdicts"]), (None, {}))

    def test_alternatives_refute(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp)/"p", "P", lines_land("P", reading="north"))
            v = verdicts(analyze_cf11.analyse(write_run(Path(tmp)/"t", "LT", lines_land("LT", reading="north"), t=2)))
            self.assertEqual(v["land_grid_origin_southwest_v1"], "refuted")

    def test_across(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp)/"p", "P", lines_land("P"))
            t = write_run(Path(tmp)/"t", "LT", lines_land("LT"), t=2)
            u = write_run(Path(tmp)/"u", "LU", lines_land("LU", off=(QUADS[1],)), t=3)
            analyze_cf11.analyse(t); analyze_cf11.analyse(u)
            a = analyze_cf11.across(Path(tmp)/"x.json", [t, u])
            v = {k: x["verdict"] for k, x in a["verdicts"].items()}
            self.assertEqual((v["land_vhgt_units_8_v1"], v["land_quad_diagonal_sw_ne_v1"]), ("confirmed", "inconclusive"))
            with self.assertRaises(ValueError):
                analyze_cf11.across(Path(tmp)/"y.json", [t, t])


def lines_b(m_drawn=True, r_drawn=True, unvalued=(), index=0xFF):
    _, reads = D.steps("B", INPUTS, LOG)
    out = []
    for n, r in enumerate(reads):
        t = r["tag"]
        if r["question"] != "copy":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        out.append(f"{t} found {signed((index << 24) + 0x800 + n)} 1.0 2.0 3.0")
        if r["container"] == "m1":
            k = r["copy"]
            ent = [(TID, 5)] + [(KNOWN[j]["id"], 1 + (k + j) % 4) for j in range(6)]
            if k in unvalued:
                ent.append((0x0005_0999, 1))
            v = sum(c * KNOWN[j]["value"] for j, (f, c) in enumerate(ent[1:7])) + 100 + (7 * (k % 3) if m_drawn else 0)
            w = sum(c * KNOWN[j]["weight"] for j, (f, c) in enumerate(ent[1:7])) + 20.0
        else:
            ent = [(e["id"], 1) for e in R1["fixed"]]
            v, w = 300 + (10 * r["copy"] if r_drawn else 0), 20.0
        out.append(f"{t} inventory 0 {w:.6f} {v} {len(ent)} " + " ".join(f"{signed(f)} {c}" for f, c in ent))
    return out


class PartBTests(unittest.TestCase):
    def analyse(self, lines):
        with tempfile.TemporaryDirectory() as tmp:
            return analyze_cf11.analyse(write_run(Path(tmp)/"b", "B", lines))["verdicts"][D.RULE_B]

    def test_the_share_differs(self):
        v = self.analyse(lines_b())
        self.assertEqual(v["verdict"], "confirmed")
        self.assertEqual((v["groups"]["m1"]["valid"], v["groups"]["m1"]["distinct_values"]), (D.COPIES_M, 3))
        self.assertEqual(v["groups"]["r1"]["distinct_totals"], D.COPIES_R)

    def test_one_share_refutes(self):
        v = self.analyse(lines_b(m_drawn=False))
        self.assertEqual((v["groups"]["m1"]["verdict"], v["verdict"]), ("refuted", "refuted"))
        v = self.analyse(lines_b(r_drawn=False))
        self.assertEqual((v["groups"]["r1"]["verdict"], v["verdict"]), ("refuted", "refuted"))

    def test_a_form_without_a_value_leaves_the_copy_out(self):
        v = self.analyse(lines_b(unvalued=range(20)))
        self.assertEqual((v["groups"]["m1"]["valid"], v["groups"]["m1"]["not_valid"]["unvalued_form"]), (4, 20))
        self.assertEqual((v["groups"]["m1"]["verdict"], v["verdict"]), ("inconclusive", "inconclusive"))

    def test_only_copies_placed_in_the_run_count(self):
        self.assertEqual(self.analyse(lines_b(index=0x01))["verdict"], "inconclusive")


class SummaryTests(unittest.TestCase):
    def runs(self, root, parts):
        out = []
        for n, (part, lines) in enumerate(parts):
            run = write_run(root / part, part, lines, t=n + 1)
            plan = json.loads((run / "plan.json").read_text())
            plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
            (run / "plan.json").write_text(json.dumps(plan))
            (run / "ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            analyze_cf11.analyse(run)
            out.append(run)
        return out

    def test_the_land_rules_are_judged_across_both_launches_with_the_prepass(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runs = self.runs(root, [("P", lines_land("P", on_object=(VERTEX[0],))),
                                    ("LT", lines_land("LT", on_object=(VERTEX[0],))),
                                    ("LU", lines_land("LU", on_object=(VERTEX[0],), off=(QUADS[2],))),
                                    ("B", lines_b())])
            s = harness_result.build_cf11(runs, "windows", "0123abc", "2026-12-14")
            self.assertEqual(harness_result.check(s), [])
            v = s["verdicts"]
            self.assertEqual(v["land_vhgt_units_8_v1"], "confirmed")
            self.assertEqual(v["land_quad_diagonal_sw_ne_v1"], "inconclusive")
            self.assertEqual(v["land_vhgt_row_accumulation_v1"], "reported: confirmed")
            self.assertEqual(v[D.RULE_B], "confirmed")
            self.assertEqual(len(s["evidence_sha256"]), 24)
            with self.assertRaisesRegex(ValueError, "pre-pass"):
                harness_result.build_cf11(runs[1:], "windows", "0123abc", "2026-12-14")
            with self.assertRaisesRegex(ValueError, "both launches"):
                harness_result.build_cf11(runs[:2], "windows", "0123abc", "2026-12-14")


if __name__ == "__main__":
    unittest.main()
