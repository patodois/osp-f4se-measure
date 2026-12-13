# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF8 (docs/cf8.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs: part A on a synthetic land cell (heights that tell the two diagonals apart), part B on
synthetic placed copies (form IDs printed signed, as Papyrus prints the 0xFF index). Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf8_design as D
import analyze_cf8
import harness_result
import run_experiment as harness

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1, "DLCCoast.esm": 3}
GX, GY = 2, -1
X0, Y0 = 4096.0 * GX, 4096.0 * GY


def field(r, c):
    # a sloped, uneven field: every alternative family separates from the engine's reading at most vertices
    return 1000.0 + 20 * c + 12 * r + 40 * ((r * c) % 3) + 64 * ((r + c) % 2)


def cell(role, n, gx=GX, gy=GY):
    return dict(role=role, coc=f"TestCell{n}", cell=0x7000 + n, grid=[gx, gy],
                heights=[[field(r - 1, c - 1) for c in range(35)] for r in range(35)])


def land():
    cells = [cell("t1", 1), cell("t2", 2, GX + 3, GY)]
    pts = []
    fam = ("units4", "units16", "colfirst", "stream", "north", "east")
    for n, c in enumerate(cells):
        x0, y0 = 4096.0 * c["grid"][0], 4096.0 * c["grid"][1]
        got = dict(vertex=0, spacing=0, quad=0)
        for r in range(2, 31, 3):
            for k in range(3 + n, 31, 4):
                x, y = x0 + 128.0 * k, y0 + 128.0 * r
                cand = D.land_candidates(c, x, y)
                if got["vertex"] < 13 and D.separates(cand, "swne", fam):
                    got["vertex"] += 1
                    pts.append(dict(role=f"{c['role']}v{k:02d}{r:02d}", cell=c["role"], kind="vertex", spacing=0, x=x, y=y))
                elif got["spacing"] < 5 and D.separates(cand, "swne", ("spacing124",)):
                    got["spacing"] += 1
                    pts.append(dict(role=f"{c['role']}s{k:02d}{r:02d}", cell=c["role"], kind="vertex", spacing=1, x=x, y=y))
                xq, yq = x + 64.0, y + 64.0
                if got["quad"] < 7 and D.separates(D.land_candidates(c, xq, yq), "swne", ("nwse",)):
                    got["quad"] += 1
                    pts.append(dict(role=f"{c['role']}q{k:02d}{r:02d}", cell=c["role"], kind="quad", x=xq, y=yq))
        for k in range(4):
            inside = k % 2 == 0
            pts.append(dict(role=f"{c['role']}b{k}", cell=c["role"], kind="border", x=x0 + 128 * (4 + k),
                            y=y0 + 4096 + (-8 if inside else 8), z=2000.0, inside=int(inside),
                            expect_cell=c["cell"] if inside else 0x7100 + 4 * n + k))
    return dict(cells=cells, points=pts)


def box(role, n, entries, templated, plugin="Fallout4.esm"):
    return dict(role=role, plugin=plugin, base=0x3000 + n,
                fixed=[dict(id=(PLUGINS[plugin] << 24) | (0x800 + 16 * n + k), count=1 + k % 2,
                            weight=None if templated and k % 2 == 0 else 1.5, value=None if templated and k % 2 == 0 else 10 + k,
                            kind="ARMO" if templated and k % 2 == 0 else "MISC", templated=templated and k % 2 == 0)
                       for k in range(entries)])


def listed(n):
    b = box("a1", n, 3, True, "DLCRobot.esm")
    w = [e["id"] for e in b["fixed"] if e["templated"]]
    b["lists"] = [dict(weapon=x, ammo=(1 << 24) | 0x990, low=2, high=6, entries=1) for x in w]
    return b


INPUTS = dict(plugins=PLUGINS, plugin="Fallout4.esm", health="Health", health_av=0x700, land=land(),
              containers=[box("n1", 1, 4, True), box("n2", 2, 5, True), box("n3", 3, 3, True, "DLCCoast.esm"),
                          box("c1", 4, 4, False), box("c2", 5, 9, False), box("c3", 6, 3, False, "DLCCoast.esm"),
                          listed(7)])


def copy(**change):
    i = json.loads(json.dumps(INPUTS))
    i.update(change)
    return i


class DesignTests(unittest.TestCase):
    def test_the_synthetic_land_has_enough_points(self):
        pts = INPUTS["land"]["points"]
        kinds = [(p["kind"], p.get("spacing")) for p in pts]
        self.assertEqual((kinds.count(("vertex", 0)), kinds.count(("vertex", 1)), kinds.count(("quad", None)),
                          kinds.count(("border", None))), (26, 10, 14, 8))

    def test_part_a_tours_the_cells(self):
        st, reads = D.steps("AT", INPUTS, LOG)
        q = [r["question"] for r in reads]
        pts = INPUTS["land"]["points"]
        self.assertEqual((q.count("land"), q.count("border"), q.count("tour_cell")), (len(pts), 8, 2))
        self.assertEqual(q.count("health"), len(pts) + 2)
        self.assertEqual(D.safety(st, "AT", INPUTS), [])
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertEqual([c for c in cmds if c.startswith("coc ")], ["coc TestCell1", "coc TestCell2"])
        self.assertEqual(cmds.count("player.setav Health 5000"), 1)
        # version 2: each load is followed by the wait and then a confirmed snapshot, before any probe call
        for k, s in enumerate(st):
            if any(c.startswith("coc ") for c in s.get("commands", [])):
                j = k + 1
                while "wait_ms" in st[j]:
                    j += 1
                self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), 120000)
                self.assertEqual(st[j]["commands"], ["ospsnap"])
                self.assertTrue(st[j]["tag"].startswith("load-t"))
                self.assertTrue(all(c.startswith("cgf") for c in st[j + 1]["commands"]))
        self.assertEqual([s["tag"] for s in st if "tag" in s], ["start", "load-t1", "load-t2"])
        # a point is set LIFT above the higher of the engine's two splits
        p = pts[0]
        self.assertIn(f"player.setpos z {D.lift_height(INPUTS['land']['cells'][0], p['x'], p['y']):.1f}", cmds)
        # AU: the same reads, cells and points in reverse
        st_u, reads_u = D.steps("AU", INPUTS, LOG)
        cmds_u = [c for s in st_u for c in s.get("commands", [])]
        self.assertEqual([c for c in cmds_u if c.startswith("coc ")], ["coc TestCell2", "coc TestCell1"])
        land_t = [r["role"] for r in reads if r["question"] == "land"]
        land_u = [r["role"] for r in reads_u if r["question"] == "land"]
        self.assertEqual(sorted(land_t), sorted(land_u))
        self.assertEqual(land_u[0], [p["role"] for p in pts if p["cell"] == "t2"][-1])
        # one read, one batch: no console change shares a batch with a probe call
        for s in st:
            c = s.get("commands", [])
            self.assertFalse(any(x.startswith("player.") or x.startswith("coc") for x in c) and
                             any(x.startswith("cgf") for x in c))
        bad = [dict(s, commands=[x.replace("coc TestCell1", "coc Elsewhere") for x in s["commands"]])
               if s.get("commands") else s for s in st]
        self.assertTrue(D.safety(bad, "AT", INPUTS))
        self.assertTrue(D.safety(st, "B", INPUTS))
        asks = [dict(s, commands=[x.replace('"cell"', '"kill"') for x in s["commands"]]) if s.get("commands") else s
                for s in st]
        self.assertTrue(D.safety(asks, "AU", INPUTS))

    def test_part_b_copies_one_a_batch(self):
        st, reads = D.steps("B", INPUTS, LOG)
        q = [(r["question"], r.get("container")) for r in reads]
        self.assertEqual(q.count(("copy", "n1")), D.COPIES)
        self.assertEqual(q.count(("copy", "c3")), D.CONTROL_COPIES)
        self.assertEqual(q.count(("copy", "a1")), D.CONTROL_COPIES)
        self.assertEqual(D.safety(st, "B"), [])
        self.assertTrue(D.safety(st, "AT", INPUTS))
        batches = [s for s in st if s.get("commands") and any("InventoryPlaced" in c for c in s["commands"])]
        self.assertTrue(all(sum("InventoryPlaced" in c for c in s["commands"]) == 1 for s in batches))

    def test_input_refusals(self):
        def bad(part, i):
            with self.assertRaises(ValueError):
                D.steps(part, i, LOG)
        bad("B", copy(containers=INPUTS["containers"][:6]))
        c = json.loads(json.dumps(INPUTS["containers"])); c[3]["fixed"][0]["templated"] = True
        bad("B", c and copy(containers=c))
        c = json.loads(json.dumps(INPUTS["containers"])); c[6]["lists"][0]["ammo"] = c[6]["fixed"][1]["id"]
        bad("B", copy(containers=c))
        c = json.loads(json.dumps(INPUTS["containers"])); c[0]["lists"] = c[6]["lists"]
        bad("B", copy(containers=c))
        def land_without(pred):
            l = json.loads(json.dumps(INPUTS["land"]))
            drop = [p for p in l["points"] if pred(p)][:3]
            l["points"] = [p for p in l["points"] if p not in drop]
            return copy(land=l)
        bad("AT", land_without(lambda p: p["kind"] == "vertex" and not p["spacing"]))
        bad("AT", land_without(lambda p: p.get("spacing") == 1))
        bad("AT", land_without(lambda p: p["kind"] == "quad"))
        bad("AT", land_without(lambda p: p["kind"] == "border"))
        l = json.loads(json.dumps(INPUTS["land"]))
        q = next(p for p in l["points"] if p["kind"] == "quad"); q["x"] = q["x"] - 64.0
        bad("AT", copy(land=l))    # on a vertex line the two splits agree
        l = json.loads(json.dumps(INPUTS["land"]))
        v = next(p for p in l["points"] if p["kind"] == "vertex"); v["x"] += 10.0
        bad("AT", copy(land=l))    # a vertex point off its vertex
        l = json.loads(json.dumps(INPUTS["land"])); l["cells"][0]["heights"] = l["cells"][0]["heights"][:33]
        bad("AU", copy(land=l))
        bad("AT", copy(health="Health; kill"))
        bad("AT", copy(plugins=dict(PLUGINS, **{"Other.esp": 9})))

    def test_the_candidates_are_ex1s(self):
        c = INPUTS["land"]["cells"][0]
        x, y = X0 + 128 * 5, Y0 + 128 * 7
        cand = D.land_candidates(c, x, y)
        self.assertEqual(cand["swne"], field(7, 5))
        self.assertEqual(cand["units4"], (field(7, 5) / 2, field(7, 5) / 2))
        self.assertEqual(cand["north"][0], field(32 - 7, 5))
        self.assertEqual(cand["east"][0], field(7, 32 - 5))
        # row accumulation read back is the engine's own heights
        off, b = D.raw_bytes(c)
        self.assertAlmostEqual(8.0 * (off + sum(b[r][0] for r in range(1, 8)) + sum(b[7][1:6])), field(7, 5))
        with self.assertRaises(ValueError):
            D.land_candidates(c, X0 - 10, Y0)


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf8.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf8", prepared=prepared, cf8_part=part, probe=pex, documents=tmp,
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
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf8", part, D.design_digest()))
            self.assertNotIn("extra", e["probe"])
        self.assertIn("cf8", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("AT", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("B", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        for rule in list(D.RULES_A.values()) + list(D.RULES_B.values()) + [D.REPORTED_B]:
            self.assertIn(rule, prereg.decode())


def signed(x):
    return x - (1 << 32) if x >= 1 << 31 else x


def write_run(folder, part, lines):
    steps, reads = D.steps(part, INPUTS, LOG)
    plan = dict(name="cf8", experiment=dict(name="cf8", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return analyze_cf8.analyse(tmp)


# ---------------------------------------------------------------------------------------------------- part A

def lines_a(part="AT", reading="swne", off=(), blocked=(), wrong_cell=(), on_object=()):
    """The game as the engine reads it, or with one alternative reading (`reading`) in its place; `off` points rest
    at the alternative of their own rule; `on_object` 40 units above every candidate."""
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
        elif q == "border":
            out.append(f"{t} ask 20 {0 if r['role'] in wrong_cell else 1} {r['expect_cell']}")
        elif q == "land":
            if r["kind"] == "border":
                z = r["z_set"] - 100
            else:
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


PTS = INPUTS["land"]["points"]
VERTEX = [p["role"] for p in PTS if p["kind"] == "vertex" and not p["spacing"]]
SPACING = [p["role"] for p in PTS if p.get("spacing") == 1]
QUADS = [p["role"] for p in PTS if p["kind"] == "quad"]
BORDERS = [p["role"] for p in PTS if p["kind"] == "border"]
VERTEX_RULES = ("units", "accumulation", "origin")


class PartATests(unittest.TestCase):
    def verdicts(self, **kw):
        return {k: x["verdict"] for k, x in analyse(kw.pop("part", "AT"), lines_a(**kw))["verdicts"].items()}

    def test_the_engines_reading_confirms(self):
        for part in ("AT", "AU"):
            a = analyse(part, lines_a(part))
            v = a["verdicts"]
            want = {r: "confirmed" for r in D.RULES_A.values()}
            want[D.RULES_A["other"]] = "refuted"
            self.assertEqual({k: x["verdict"] for k, x in v.items()}, want)
            self.assertGreaterEqual(v[D.RULES_A["units"]]["judged"], 26)
            self.assertGreaterEqual(v[D.RULES_A["spacing"]]["judged"], 10)
            self.assertEqual((v[D.RULES_A["diagonal"]]["judged"], v[D.RULES_A["cells"]]["judged"]), (14, 8))
            self.assertEqual(a["reported"]["tour_cells"], dict(read=2, agree=2))
            self.assertEqual(a["reported"]["health"]["under_full"], 0)

    def test_an_alternative_reading_refutes_its_rule(self):
        for reading, rule in (("units4", "units"), ("units16", "units"), ("colfirst", "accumulation"),
                              ("stream", "accumulation"), ("north", "origin"), ("east", "origin"),
                              ("spacing124", "spacing")):
            v = self.verdicts(reading=reading)
            self.assertEqual(v[D.RULES_A[rule]], "refuted", reading)
        v = self.verdicts(reading="nwse")
        self.assertEqual((v[D.RULES_A["diagonal"]], v[D.RULES_A["other"]]), ("refuted", "confirmed"))

    def test_one_point_off_leaves_the_rule_open(self):
        v = analyse("AT", lines_a(off=(QUADS[0], VERTEX[0], SPACING[0])))["verdicts"]
        self.assertEqual((v[D.RULES_A["diagonal"]]["verdict"], v[D.RULES_A["diagonal"]]["alternative"]), ("inconclusive", 1))
        self.assertEqual(v[D.RULES_A["units"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES_A["spacing"]]["verdict"], "inconclusive")
        a = analyse("AT", lines_a(on_object=(VERTEX[1],)))
        self.assertEqual(a["verdicts"][D.RULES_A["origin"]]["neither"], [VERTEX[1]])
        self.assertEqual(a["verdicts"][D.RULES_A["origin"]]["verdict"], "inconclusive")
        self.assertEqual([x["role"] for x in a["reported"]["off_every_candidate"]], [VERTEX[1]])

    def test_a_point_not_reached_is_left_out(self):
        a = analyse("AT", lines_a(blocked=(QUADS[0], QUADS[1], QUADS[2], BORDERS[0], BORDERS[1], BORDERS[2])))
        self.assertEqual(a["verdicts"][D.RULES_A["diagonal"]]["judged"], 11)
        self.assertEqual(a["verdicts"][D.RULES_A["diagonal"]]["verdict"], "inconclusive")
        self.assertEqual(a["verdicts"][D.RULES_A["cells"]]["judged"], 5)
        self.assertEqual(a["verdicts"][D.RULES_A["cells"]]["verdict"], "inconclusive")
        self.assertEqual(len(a["reported"]["unplaced"]), 6)

    def test_a_border_read_in_another_cell_refutes(self):
        v = analyse("AT", lines_a(wrong_cell=(BORDERS[3],)))["verdicts"][D.RULES_A["cells"]]
        self.assertEqual((v["verdict"], v["disagree"]), ("refuted", [BORDERS[3]]))

    def test_across_the_two_launches(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            for part, kw in (("AT", {}), ("AU", dict(off=(QUADS[0],)))):
                d = Path(tmp) / part; d.mkdir()
                write_run(d, part, lines_a(part, **kw)); analyze_cf8.analyse(d); runs.append(d)
            a = analyze_cf8.across(Path(tmp) / "across.json", runs)
            v = {k: x["verdict"] for k, x in a["verdicts"].items()}
            self.assertEqual(v[D.RULES_A["units"]], "confirmed")
            self.assertEqual(v[D.RULES_A["diagonal"]], "inconclusive")
            self.assertEqual(v[D.RULES_A["other"]], "refuted")
            with self.assertRaises(ValueError):
                analyze_cf8.across(Path(tmp) / "x.json", [runs[0], runs[0]])


# ---------------------------------------------------------------------------------------------------- part B

def lines_b(drawn=True, control_ok=True, copy_index=0xFF, ammo=(4, 7, 9, 12)):
    _, reads = D.steps("B", INPUTS, LOG)
    by = {c["role"]: c for c in INPUTS["containers"]}
    lines = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q != "copy":
            lines.append(f"{t} player 1 2 3 0 0 0 1"); continue
        c = by[r["container"]]
        w, v = (r["w_fixed"], r["v_fixed"]) if r["w_fixed"] is not None else (20.0, 300)
        if c["role"].startswith("n") and drawn:
            w, v = w + r["copy"], v + 10 * r["copy"]
        elif c["role"].startswith("c") and not control_ok:
            w += 1.0
        lines.append(f"{t} found {signed((copy_index << 24) + 0x800 + len(lines))} 1.0 2.0 3.0")
        ent = [(e["id"], e["count"]) for e in c["fixed"]]
        if c["role"] == "a1":
            ent.append((c["lists"][0]["ammo"], ammo[r["copy"] % len(ammo)]))
        lines.append(f"{t} inventory 0 {w:.6f} {v} {len(ent)} " + " ".join(f"{signed(f)} {n}" for f, n in ent))
    return lines


class PartBTests(unittest.TestCase):
    def test_the_predictions_confirm(self):
        a = analyse("B", lines_b())
        v = a["verdicts"]
        self.assertEqual({k: x["verdict"] for k, x in v.items()}, {r: "confirmed" for r in D.RULES_B.values()})
        self.assertEqual(v[D.RULES_B["copies"]]["cases"]["n1"]["distinct"], D.COPIES)
        self.assertEqual(v[D.RULES_B["control"]]["judged"], 3 * D.CONTROL_COPIES)
        rep = a["reported"][D.REPORTED_B]
        n = D.CONTROL_COPIES
        self.assertEqual((rep["copies"], rep["record_forms_at_record_counts"], rep["ammo_in_range"]), (n, n, n))

    def test_alternatives(self):
        self.assertEqual(analyse("B", lines_b(drawn=False))["verdicts"][D.RULES_B["copies"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(control_ok=False))["verdicts"][D.RULES_B["control"]]["verdict"], "refuted")

    def test_ammunition_outside_one_draw_per_weapon_is_reported(self):
        rep = analyse("B", lines_b(ammo=(0, 5, 13)))["reported"][D.REPORTED_B]
        self.assertEqual((rep["ammo_in_range"], rep["ammo_counts"]), (1, [[0], [5], [13]]))

    def test_only_copies_placed_in_the_run_count(self):
        v = analyse("B", lines_b(copy_index=0x01))["verdicts"]
        self.assertEqual({x["verdict"] for x in v.values()}, {"inconclusive"})


class SummaryTests(unittest.TestCase):
    def runs(self, root, at_lines, au_lines, b_lines):
        out = []
        for part, lines in (("AT", at_lines), ("AU", au_lines), ("B", b_lines)):
            run = root / part
            run.mkdir()
            write_run(run, part, lines)
            plan = json.loads((run / "plan.json").read_text())
            plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
            (run / "plan.json").write_text(json.dumps(plan))
            (run / "result.json").write_text(json.dumps(dict(success=True)))
            (run / "ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
            analyze_cf8.analyse(run)
            out.append(run)
        return out

    def test_the_land_rules_are_judged_across_both_launches(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            runs = self.runs(root, lines_a("AT"), lines_a("AU", on_object=(VERTEX[0],)), lines_b())
            s = harness_result.build_cf8(runs, "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            v = s["verdicts"]
            self.assertEqual(v[D.RULES_A["units"]], "inconclusive")  # confirmed in one launch, open in the other
            self.assertEqual(v[D.RULES_A["accumulation"]], "inconclusive")
            self.assertEqual(v[D.RULES_A["cells"]], "confirmed")
            self.assertEqual(v[D.RULES_A["other"]], "refuted")
            self.assertEqual(sorted(s["models"]), ["AT", "AU", "B"])
            self.assertEqual(len(s["evidence_sha256"]), 15)
            with self.assertRaisesRegex(ValueError, "both launches"):
                harness_result.build_cf8(runs[:1] + runs[2:], "windows", "0123abc", "2026-12-13")
            with self.assertRaisesRegex(ValueError, "two runs"):
                harness_result.build_cf8([runs[0], runs[0]], "windows", "0123abc", "2026-12-13")


if __name__ == "__main__":
    unittest.main()
