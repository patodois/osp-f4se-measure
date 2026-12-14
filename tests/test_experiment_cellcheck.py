# SPDX-License-Identifier: MIT OR Apache-2.0
"""The cell check plugin's design and analysis (docs/tp8-protocol.md): the visits and their safety, the diagnostic
reads in their own scripts, and the decision rule on simulated games. Synthetic records and plugin bytes."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_tc
import analyze_tp
import experiment_core
import harness_result
import tc_design
import test_profile as tp

REPO = Path(__file__).resolve().parents[1]
LOG = "osp_" + "0123456789abcdef" * 2
BASE = "Synthetic.esm:000101"
FLAGS = dict(cell_a=(1, 3.4028234663852886e+38), cell_b=(1, 0.0), cell_d=(0x401, 3.4028234663852886e+38),
             cell_e=(3, 0.0))


def write_plugin(folder):
    folder.mkdir(parents=True, exist_ok=True)
    plugin = folder/tc_design.PLUGIN_FILE
    plugin.write_bytes(b"synthetic cell check bytes")
    ids, cells, n = [], [], 0x800
    for role, (flags, water) in FLAGS.items():
        letter = role[-1]
        ids.append(dict(role=role, signature="CELL", object_id="%06X" % n, editor_id="ospcc" + letter.upper())); n += 1
        refs = [dict(role=f"{letter}_entry", base=BASE, position=[0, -160, 0])]
        ids.append(dict(role=f"{letter}_entry", signature="REFR", object_id="%06X" % n, editor_id=None)); n += 1
        for x in (-256, 0, 256):
            for y in (-256, 0, 256):
                r = f"{letter}_floor_{x}_{y}"
                refs.append(dict(role=r, base=BASE, position=[x, y, 0]))
                ids.append(dict(role=r, signature="REFR", object_id="%06X" % n, editor_id=None)); n += 1
        cells.append(dict(role=role, editor_id="ospcc" + letter.upper(), flags=flags, water_height=water,
                          references=refs))
    case_bytes = json.dumps(dict(plugin=tc_design.PLUGIN_FILE, masters=["Synthetic.esm"], cells=cells)).encode()
    (folder/"osp_test_cellcheck.case.json").write_bytes(case_bytes)
    (folder/(plugin.name + ".ids.json")).write_text(json.dumps(ids))
    (folder/(plugin.name + ".scripts.json")).write_text("[]")
    digest, case_digest = hashlib.sha256(plugin.read_bytes()).hexdigest(), hashlib.sha256(case_bytes).hexdigest()
    (folder/(plugin.name + ".sha256")).write_text(f"{digest}  {plugin.name}\n{case_digest}  osp_test_cellcheck.case.json\n")
    return plugin, digest, case_digest


def inputs_of(folder):
    plugin, digest, case_digest = write_plugin(folder)
    with mock.patch.object(tc_design, "PLUGIN_SHA256", digest), mock.patch.object(tc_design, "CASE_SHA256", case_digest):
        return tc_design.make_inputs(tp.load_test_plugin(plugin, digest), 7)


# A simulated game: per cell, the heights of a trace and the swim state.
WATER = dict(cell_a=([-0.6, -10, -30, -60, -80, -95, -110, -100], 1), cell_b=([0.0] * 8, 0),
             cell_d=([0.0] * 8, 0), cell_e=([-40.0, -41, -41.5, -41, -40.5, -41, -41, -41], 1))


def game_log(inputs, reads, game, wrong_cell=False):
    lo, out = inputs["load_order_base"], []
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        cell = inputs["cells"].get(r.get("cell"), {})
        z, swim = game.get(r.get("cell"), ([0.0] * 8, 0))
        if q == "stand":
            out.append(f"osp {t} player 0 -160 {z[0]} 0 0 0 1")
        elif q == "formkind":
            out.append(f"osp {t} formkind {inputs['forms'][role]['id']} {inputs['forms'][role]['kind']}")
        elif q == "ref":
            ref = cell["refs"][role]
            out.append(f"osp {t} ref {lo | ref['id']} {ref['base']} {lo | cell['id']} 0 1 "
                       + " ".join(str(v) for v in ref["position"]))
        elif q == "settle":
            out.append(f"osp {t} settle 0 -160 " + " ".join(str(v) for v in z) + " 0 -158 4.1")
        elif q == "where":
            c = lo | (cell["id"] + (1 if wrong_cell else 0))
            out.append(f"osp {t} where " + " ".join(f"{v} {c} 511" for v in z) + " 4.1")
        elif q == "swim":
            out.append(f"osp {t} swim " + " ".join([str(swim)] * 8) + " 4.1")
        elif q in ("inside", "attached"):
            out.append(f"osp {t} {q} " + " ".join(["1"] * 8) + " 4.1")
        else:
            out.append(f"osp {t} mark 1")
    return "\n".join(out) + "\n"


class CellCheckTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.inputs = inputs_of(self.dir/"plugin")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tc_design.PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tc_design.PROTOCOL_SHA256)
        for value in (tc_design.design_digest(), tc_design.PLUGIN_SHA256, tc_design.CASE_SHA256,
                      tc_design.WRITER_COMMIT):
            self.assertIn(value.encode(), text)

    def test_the_visits_and_their_commands(self):
        i = self.inputs
        self.assertEqual(i["cells"]["cell_b"]["first_floor"], i["cells"]["cell_b"]["id"] + 2)
        st, reads = tc_design.steps("C", i, LOG)
        self.assertEqual(tc_design.safety(st, i), [])
        for s in st:
            for c in s.get("commands", []):
                experiment_core.validate_command(c)
        cocs = [c for s in st for c in s.get("commands", []) if c.startswith("coc ")]
        self.assertEqual(cocs, ["coc ospccA", "coc ospccB", "coc ospccD", "coc ospccE", "coc ospccB", "coc ospccA"])
        batch = next(s for s in st if "commands" in s and "osp_probe.Settle" in s["commands"][0])
        self.assertEqual([c.split('"')[1] for c in batch["commands"]],
                         ["osp_probe.Settle", "osp_cc_where.Where", "osp_cc_swim.Swim", "osp_cc_inside.Inside",
                          "osp_cc_attached.Attached"])
        self.assertTrue(batch["commands"][1].endswith(f'"{tc_design.PLUGIN_FILE}" {i["cells"]["cell_a"]["first_floor"]} 9'))
        self.assertLessEqual(tc_design.describe(i)["C"]["expected_minutes"], 15)
        with self.assertRaises(ValueError):
            tc_design.steps("0", i, LOG)

    def test_the_safety_check(self):
        bad = [dict(commands=["coc SomeOtherCell"]), dict(commands=[f'cgf "osp_cc_swim.Where" "{LOG}" "k1"']),
               dict(commands=[f'cgf "osp_probe.Toggle" "{LOG}" "k1" "{tc_design.PLUGIN_FILE}" 1 0']),
               dict(commands=[f'cgf "osp_cc_where.Where" "{LOG}" "k1" "Other.esp" 1 9'])]
        self.assertEqual(len(tc_design.safety(bad, self.inputs)), 4)

    def test_the_diagnostic_scripts_exist_one_read_each(self):
        for script, function, _ in tc_design.READS:
            text = (REPO/"papyrus"/"test"/(script + ".psc")).read_text()
            self.assertIn(f"ScriptName {script}", text)
            self.assertIn(f"Function {function}(string asLog, string asTag", text)
            self.assertNotIn("osp_probe", text.split("ScriptName", 1)[1])     # writes its own line
        self.assertEqual(sum("IsSwimming" in (REPO/"papyrus"/"test"/(s + ".psc")).read_text()
                             for s, _, _ in tc_design.READS), 1)

    def run_folder(self, game, papyrus="", **k):
        st, reads = tc_design.steps("C", self.inputs, LOG)
        run = self.dir/"T-tp-c"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part="C", reads=reads, inputs=self.inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=1),
                                                     test_profile=dict(plugins=[dict(file=tc_design.PLUGIN_FILE)]))))
        items = [dict(name="Synthetic.esm", kind="full", mod_index=0)] + [
            dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(1, 7)] + [
            dict(name=tc_design.PLUGIN_FILE, kind="full", mod_index=7)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(game_log(self.inputs, reads, game, **k))
        (run/"papyrus.log").write_text(papyrus)
        return run

    def test_the_water_height_supported(self):
        a = analyze_tp.analyse(self.run_folder(WATER))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        c = a["cellcheck"]["cells"]
        self.assertEqual([c[r]["outcome"] for r in tc_design.CELLS], ["no_rest", "rests", "rests", "no_rest"])
        self.assertEqual([c[r]["swims"] for r in tc_design.CELLS], [True, False, False, True])
        self.assertEqual(a["cellcheck"]["water_height"]["reading"], "supported")
        self.assertTrue(all(v["floors_3d_all"] and v["in_cell"] for v in a["cellcheck"]["visits"]))
        self.assertEqual(a["cellcheck"]["predictions"]["cell_e"]["swims"], True)

    def test_the_summary_has_rooms_and_no_names(self):
        for v, run in ((1, self.run_folder(WATER)),):
            a = analyze_tp.analyse(run)
            plan = json.loads((run/"plan.json").read_text())
            plan["test_profile"] = dict(plugins=[dict(file=tc_design.PLUGIN_FILE, sha256="a" * 64,
                                                      case_sha256="b" * 64, writer_commit="fbd6bdd24b56")])
            plan["plugin_installed_sha256"] = "c" * 64
            data = harness_result.build_tp(run, plan, dict(success=True), a, {}, "Windows 10, test profile", "c",
                                           "2026-12-13")
            self.assertEqual(data["experiment"], "TPC")
            self.assertEqual(data["models"]["water_height"], dict(verdict="observed", reading="supported"))
            self.assertEqual(data["models"]["rooms"]["room_a"]["outcome"], "no_rest")
            self.assertEqual(harness_result.check(data), [])

    def test_the_water_height_refuted(self):
        game = dict(WATER, cell_b=WATER["cell_a"])
        self.assertEqual(analyze_tp.analyse(self.run_folder(game))["cellcheck"]["water_height"]["reading"], "refuted")

    def test_a_missing_native_voids_its_read_only(self):
        log = "error: Method IsSwimming not found on Actor. Aborting call and returning None\nstack:\n\t[None].osp_cc_swim.Swim()\n"
        a = analyze_tp.analyse(self.run_folder(WATER, papyrus=log))["cellcheck"]
        self.assertEqual(a["scripts_logged"], ["osp_cc_swim"])
        self.assertIsNone(a["cells"]["cell_a"]["swims"])
        self.assertEqual(a["water_height"]["reading"], "supported")
        self.assertEqual(a["cells"]["cell_a"]["attached"], [1.0, 1.0])

    def test_the_wrong_cell_voids_the_visits(self):
        a = analyze_tp.analyse(self.run_folder(WATER, wrong_cell=True))["cellcheck"]
        self.assertEqual({v["outcome"] for v in a["visits"]}, {"void"})
        self.assertEqual(a["water_height"]["verdict"], "inconclusive")


if __name__ == "__main__":
    unittest.main()


def write_v2(folder, tiles=dict(cell_f=9, cell_g=3, cell_h=3, cell_i=3)):
    folder.mkdir(parents=True, exist_ok=True)
    plugin = folder/tc_design.PLUGIN_FILE
    plugin.write_bytes(b"synthetic cell check version 2 bytes")
    entry = dict(cell_f=(0, -256), cell_g=(0, -256), cell_h=(0, -160), cell_i=(0, -256))
    ids, cells, n = [], [], 0x800
    for role, k in tiles.items():
        letter = role[-1]
        ids.append(dict(role=role, signature="CELL", object_id="%06X" % n, editor_id="ospcc2" + letter.upper())); n += 1
        refs = []
        if role == "cell_i":
            refs.append(dict(role=f"{letter}_entry", base=BASE, position=[*entry[role], 0]))
        half = (k - 1) // 2
        for x in range(-half, half + 1):
            for y in range(-half, half + 1):
                refs.append(dict(role=f"{letter}_floor_{x * 256}_{y * 256}", base=BASE, position=[x * 256, y * 256, 0]))
        if role != "cell_i":
            refs.append(dict(role=f"{letter}_entry", base=BASE, position=[*entry[role], 0]))
        for r in refs:
            ids.append(dict(role=r["role"], signature="REFR", object_id="%06X" % n, editor_id=None)); n += 1
        cells.append(dict(role=role, editor_id="ospcc2" + letter.upper(), water_height=3.4028234663852886e+38,
                          references=refs))
    case_bytes = json.dumps(dict(plugin=tc_design.PLUGIN_FILE, masters=["Synthetic.esm"], cells=cells)).encode()
    (folder/"osp_test_cellcheck.case.json").write_bytes(case_bytes)
    (folder/(plugin.name + ".ids.json")).write_text(json.dumps(ids))
    (folder/(plugin.name + ".scripts.json")).write_text("[]")
    digest, case_digest = hashlib.sha256(plugin.read_bytes()).hexdigest(), hashlib.sha256(case_bytes).hexdigest()
    (folder/(plugin.name + ".sha256")).write_text(f"{digest}  {plugin.name}\n{case_digest}  osp_test_cellcheck.case.json\n")
    with mock.patch.object(tc_design, "V2_PLUGIN_SHA256", digest), mock.patch.object(tc_design, "V2_CASE_SHA256", case_digest):
        return tc_design.make_inputs(tp.load_test_plugin(plugin, digest), 7)


def v2_log(inputs, reads, failing=()):
    lo, out = inputs["load_order_base"], []
    sink = [-0.6, -10, -30, -60, -80, -95, -110, -100]
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        cell = inputs["cells"].get(r.get("cell"), {})
        z = sink if r.get("cell") in failing else [0.0] * 8
        entry = cell.get("refs", {}).get(cell.get("entry_role"), {}).get("position", [0, 0, 0])
        if q == "stand":
            out.append(f"osp {t} player {entry[0]} {entry[1]} {z[0]} 0 0 0 1")
        elif q == "formkind":
            out.append(f"osp {t} formkind {inputs['forms'][role]['id']} {inputs['forms'][role]['kind']}")
        elif q == "ref":
            ref = cell["refs"][role]
            out.append(f"osp {t} ref {lo | ref['id']} {ref['base']} {lo | cell['id']} 0 1 "
                       + " ".join(str(v) for v in ref["position"]))
        elif q == "settle":
            out.append(f"osp {t} settle {entry[0]} {entry[1]} " + " ".join(str(v) for v in z) + " 0 -250 4.1")
        elif q == "wheren":
            out.append(f"osp {t} wheren " + " ".join(f"{v} {lo | cell['id']} {cell['floors']}" for v in z) + " 4.1")
        elif q in ("inside", "attached"):
            out.append(f"osp {t} {q} " + " ".join(["1"] * 8) + " 4.1")
        else:
            out.append(f"osp {t} mark 1")
    return "\n".join(out) + "\n"


class CellCheckVersion2Tests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.inputs = write_v2(self.dir/"plugin")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tc_design.V2_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tc_design.V2_PROTOCOL_SHA256)
        for value in (tc_design.v2_digest(), tc_design.V2_PLUGIN_SHA256, tc_design.V2_CASE_SHA256,
                      tc_design.V2_WRITER_COMMIT):
            self.assertIn(value.encode(), text)
        self.assertEqual(tc_design.protocol_of("C", self.inputs), (tc_design.V2_PROTOCOL, tc_design.V2_PROTOCOL_SHA256))
        self.assertEqual(tc_design.version_of("C", self.inputs), 2)
        self.assertEqual(tc_design.digest_of("C"), tc_design.design_digest())       # version 1 without inputs

    def test_the_visits_and_their_commands(self):
        i = self.inputs
        self.assertEqual(i["cells"]["cell_f"]["floors"], 81)
        self.assertEqual(i["cells"]["cell_i"]["entry_order"], 0)
        self.assertEqual(i["extra_scripts"], list(tc_design.V2_EXTRA_SCRIPTS))
        st, reads = tc_design.steps("C", i, LOG)
        self.assertEqual(tc_design.safety(st, i), [])
        for s in st:
            for c in s.get("commands", []):
                experiment_core.validate_command(c)
        cocs = [c for s in st for c in s.get("commands", []) if c.startswith("coc ")]
        self.assertEqual(cocs, ["coc ospcc2F", "coc ospcc2G", "coc ospcc2H", "coc ospcc2I", "coc ospcc2I", "coc ospcc2F"])
        batch = next(s for s in st if "commands" in s and "osp_probe.Settle" in s["commands"][0])
        self.assertEqual([c.split('"')[1] for c in batch["commands"]],
                         ["osp_probe.Settle", "osp_cc_where.WhereN", "osp_cc_inside.Inside", "osp_cc_attached.Attached"])
        self.assertTrue(batch["commands"][1].endswith(f'{i["cells"]["cell_f"]["first_floor"]} 81'))
        self.assertLessEqual(tc_design.describe(i)["C"]["expected_minutes"], 16)

    def run_folder(self, failing):
        st, reads = tc_design.steps("C", self.inputs, LOG)
        run = self.dir/("T-tp-c2" + "".join(f[-1] for f in failing)); run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part="C", reads=reads, inputs=self.inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=2),
                                                     test_profile=dict(plugins=[dict(file=tc_design.PLUGIN_FILE)]))))
        items = [dict(name="Synthetic.esm", kind="full", mod_index=0)] + [
            dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(1, 7)] + [
            dict(name=tc_design.PLUGIN_FILE, kind="full", mod_index=7)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(v2_log(self.inputs, reads, failing))
        (run/"papyrus.log").write_text("")
        return run

    def test_the_readings(self):
        for failing, reading in (((), "all_hold"), (("cell_i",), "marker_order"), (("cell_h",), "entry_spot"),
                                 (("cell_g", "cell_h", "cell_i"), "floor_extent"),
                                 (tc_design.V2_CELLS, "other_geometry"), (("cell_h", "cell_i"), None)):
            a = analyze_tp.analyse(self.run_folder(failing))
            self.assertTrue(a["cell"]["passed"], a["cell"])
            c = a["cellcheck"]
            self.assertTrue(all(v["floors_3d_all"] and v["in_cell"] for v in c["visits"]))
            self.assertEqual(c["cause"].get("reading"), reading, c["cause"])


# ------------------------------------------------------------------------------------------- version 3 (tp-11)

V3_ROWS = tc_design.V3_ROWS       # the design's own, before a test patches them
V3_FILES = ("osp_test_walkgym.esp", "osp_test_bisect1.esp", "osp_test_bisect2.esp", "osp_test_bisect3.esp",
            "osp_test_bisect4.esp", tc_design.PLUGIN_FILE)


def write_v3(folder, table=None, files=V3_FILES, name="V3_ROWS"):
    """Six synthetic single-room plugins (the cell check plugin's room F as the first of two cells), their side files,
    and the design's rows patched to their pins: (the cell check plugin, its SHA-256, the patches). With `table`,
    `files` and `name`: another version's rows the same way (the last row's room is a one-cell plugin then)."""
    folder.mkdir(parents=True, exist_ok=True)
    rows = []
    for n, (row, file) in enumerate(zip(table or tc_design.V3_ROWS, files)):
        plugin = folder/file
        plugin.write_bytes(b"synthetic bisection plugin %d" % n)
        cell_role = row[5]
        prefix = "f_" if cell_role == "cell_f" else ""
        refs = [dict(role=f"{prefix}floor_{x}_{y}", base=BASE, position=[x, y, 0]) for x in (-256, 0, 256)
                for y in (-256, 0, 256)]
        refs.append(dict(role=f"{prefix}entry", base=BASE, position=[0, -256, 0]))
        if prefix == "":
            refs.append(dict(role="wall_a", base=BASE, position=[512, 512, 0]))
        ids = [dict(role=cell_role, signature="CELL", object_id="000800", editor_id=f"osptb{n}Room")]
        ids += [dict(role=r["role"], signature="REFR", object_id="%06X" % (0x801 + k), editor_id=None)
                for k, r in enumerate(refs) if not r["role"].endswith("entry")]
        ids.append(dict(role=f"{prefix}entry", signature="REFR", object_id="000852", editor_id=None))
        cells = [dict(role=cell_role, editor_id=f"osptb{n}Room", water_height=3.4028234663852886e+38, references=refs)]
        if prefix:
            cells.append(dict(role="cell_g", editor_id="osptbG", water_height=0.0, references=[]))
            ids.append(dict(role="cell_g", signature="CELL", object_id="000853", editor_id="osptbG"))
        case = folder/(file[:-4] + ".case.json")
        case.write_bytes(json.dumps(dict(plugin=file, masters=["Synthetic.esm"], cells=cells)).encode())
        (folder/(file + ".ids.json")).write_text(json.dumps(ids))
        (folder/(file + ".scripts.json")).write_text("[]")
        digest = hashlib.sha256(plugin.read_bytes()).hexdigest()
        case_digest = hashlib.sha256(case.read_bytes()).hexdigest()
        (folder/(file + ".sha256")).write_text(f"{digest}  {file}\n{case_digest}  {case.name}\n")
        rows.append((row[0], file, digest, case_digest) + row[4:])
    patches = [mock.patch.object(tc_design, name, tuple(rows))]
    return folder/files[-1], rows[-1][2], patches


def v3_log(inputs, reads, heights=None, wrong_room=(), late_trace=()):
    """The probe's lines of a simulated run: per visit, the heights `heights[label]` (default at rest) for the two
    Player reads and the trace; the visits in `wrong_room` read another room; in `late_trace` the trace's line comes
    after the room read after it."""
    heights = heights or {}
    out, held = [], {}
    for r in reads:
        t, q = r["tag"], r["question"]
        n, label = r.get("visit"), r.get("room")
        room = inputs["rooms"].get(label, {})
        base = room.get("mod_index", 0) << 24
        key = label + ("_again" if label in inputs["visits"][:n] else "") if label else None
        z = heights.get(key, [0.0] * 9)
        if q == "stand":
            out.append(f"osp {t} player 0 -256 {z[0 if r['phase'] == 'first' else 1]} 0 0 0 1")
        elif q == "entry":
            out.append(f"osp {t} ref {base | room['entry_id']} 50 {base | room['cell_id']} 0 1 0 -256 0")
        elif q == "room":
            cell = base | room["cell_id"]
            line = f"osp {t} ask 20 {0 if n in wrong_room else 1} {cell + (5 if n in wrong_room else 0)}"
            out.append(line)
            if r["phase"] == "after" and n in held:
                out.append(held.pop(n))
        elif q == "settle":
            line = f"osp {t} settle 0 -256 " + " ".join(str(v) for v in ([z[1]] + z[1:8])) + " 0 -256 4.6"
            if n in late_trace:
                held[n] = line
            else:
                out.append(line)
        elif q == "where_end":
            out.append(f"osp {t} player 0 -256 0 0 0 0 1")
    return "\n".join(out) + "\n"


SINKING = [-0.4, -30.0, -65.9, -66.0, -65.5, -65.8, -66.1, -65.9, -66.0]


class BisectionTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        plugin, digest, patches = write_v3(self.dir/"plugins")
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        self.inputs = tc_design.make_inputs(tp.load_test_plugin(plugin, digest), 7, "B")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tc_design.V3_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tc_design.V3_PROTOCOL_SHA256)
        self.assertIn(tc_design.V3_WRITER_COMMIT.encode(), text)
        self.assertIn(tc_design.V2_WRITER_COMMIT.encode(), text)
        for row in V3_ROWS:
            self.assertIn(row[2].encode(), text)
            self.assertIn(row[3].encode(), text)
            self.assertIn(row[0].encode(), text)
        self.assertEqual(V3_ROWS[-1][1:4], (tc_design.PLUGIN_FILE, tc_design.V2_PLUGIN_SHA256, tc_design.V2_CASE_SHA256))
        self.assertEqual([r[1] for r in V3_ROWS], list(V3_FILES))
        self.assertEqual(tc_design.V3_WAIT_PER_TRACE, 6500)
        # The digest pinned in the protocol is the design's (with its own rows, not the synthetic ones).
        with mock.patch.object(tc_design, "V3_ROWS", V3_ROWS):
            self.assertIn(tc_design.v3_digest().encode(), text)
            self.assertIn(tc_design.digest_of("B").encode(), text)

    def test_the_rows_and_their_indexes(self):
        i = self.inputs
        self.assertEqual([p["mod_index"] for p in i["plugins"]], list(range(7, 13)))
        self.assertEqual([p["file"] for p in i["plugins"]], list(V3_FILES))
        self.assertEqual([p["parent"] for p in i["plugins"]], [None, "P0", "B1", "B1", "B3", "B4"])
        self.assertEqual(i["rooms"]["C2"]["cell_role"], "cell_f")
        self.assertEqual({r["entry_id"] for r in i["rooms"].values()}, {0x852})
        self.assertEqual(i["rooms"]["P0"]["tiles"], 9)
        self.assertEqual(i["extra_scripts"], [])
        self.assertEqual((tc_design.version_of("B", i), tc_design.protocol_of("B", i)[0]), (3, "docs/tp11-protocol.md"))
        with self.assertRaises(ValueError):
            tc_design.make_inputs_v3(dict(tp.load_test_plugin(self.dir/"plugins"/V3_FILES[0],
                                                              tc_design.V3_ROWS[0][2])), 7)
        with self.assertRaises(ValueError):
            tc_design.make_inputs(tp.load_test_plugin(self.dir/"plugins"/tc_design.PLUGIN_FILE,
                                                      tc_design.V3_ROWS[-1][2]), 250, "B")

    def test_a_changed_row_is_refused(self):
        (self.dir/"plugins"/"osp_test_bisect2.esp").write_bytes(b"changed")
        with self.assertRaises(ValueError):
            tc_design.make_inputs(tp.load_test_plugin(self.dir/"plugins"/tc_design.PLUGIN_FILE,
                                                      tc_design.V3_ROWS[-1][2]), 7, "B")

    def test_the_visits_and_their_commands(self):
        i = self.inputs
        st, reads = tc_design.steps("B", i, LOG)
        self.assertEqual(tc_design.safety_v3(st, i), [])
        commands = [c for s in st for c in s.get("commands", [])]
        for c in commands:
            experiment_core.validate_command(c)
        self.assertEqual([c for c in commands if c.startswith("coc ")],
                         [f"coc osptb{n}Room" for n in (0, 1, 2, 3, 4, 5, 0)])
        self.assertFalse(any("osp_cc_" in c for c in commands))
        self.assertEqual(sum(r["question"] == "settle" for r in reads), 7)
        self.assertEqual(sum(r["question"] == "room" for r in reads), 14)
        asks = [c for c in commands if "osp_probe.Ask" in c]
        self.assertTrue(asks[0].endswith(f'"player" "{V3_FILES[0]}" 0 "cell" 2048'))
        self.assertLessEqual(tc_design.describe(i)["B"]["expected_minutes"], 15)
        with self.assertRaises(ValueError):
            tc_design.steps("C", i, LOG)
        # The trace's wait comes before the room read after it, in its own batch.
        n = next(k for k, s in enumerate(st) if "commands" in s and "osp_probe.Settle" in s["commands"][0])
        self.assertEqual(len(st[n]["commands"]), 1)
        self.assertEqual(st[n + 1].get("wait_ms", st[n + 1].get("wait")), tc_design.V3_WAIT_PER_TRACE)

    def test_the_safety_check(self):
        i = self.inputs
        bad = [dict(commands=["coc SomeOtherCell"]),
               dict(commands=[f'cgf "osp_probe.Toggle" "{LOG}" "k1" "{V3_FILES[0]}" 1 0']),
               dict(commands=[f'cgf "osp_probe.RefInfo" "{LOG}" "k1" "{V3_FILES[0]}" 2049']),
               dict(commands=[f'cgf "osp_probe.Ask" "{LOG}" "k1" "player" "Other.esp" 0 "cell" 2048']),
               dict(commands=[f'cgf "osp_probe.Ask" "{LOG}" "k1" "player" "{V3_FILES[1]}" 0 "kill" 2048']),
               dict(commands=[f'cgf "osp_cc_where.WhereN" "{LOG}" "k1" "{V3_FILES[1]}" 2049 81'])]
        self.assertEqual(len(tc_design.safety_v3(bad, i)), 6)

    def run_folder(self, log_text):
        st, reads = tc_design.steps("B", self.inputs, LOG)
        run = self.dir/"T-tp-b"; run.mkdir()
        plan = dict(experiment=dict(part="B", reads=reads, inputs=self.inputs, design_sha256="d", protocol_sha256="p",
                                    design_version=3, probe=dict(pex_sha256="e" * 64)),
                    test_profile=dict(plugins=[dict(file=f) for f in V3_FILES],
                                      scripts=[dict(script="osp_tplog")]))
        (run/"plan.json").write_text(json.dumps(plan))
        items = [dict(name="Synthetic.esm", kind="full", mod_index=0)] + [
            dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(1, 7)] + [
            dict(name=f, kind="full", mod_index=7 + n) for n, f in enumerate(V3_FILES)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(log_text(self.inputs, reads))
        (run/"papyrus.log").write_text("")
        return run

    def analyse(self, **k):
        return analyze_tp.analyse(self.run_folder(lambda i, r: v3_log(i, r, **k)))

    def test_every_row_holds(self):
        a = self.analyse()
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(a["cell"]["plugin_index"], 7)
        b = a["bisection"]
        self.assertEqual(list(b["rows"]), ["P0", "B1", "B2", "B3", "B4", "C2", "P0_again"])
        self.assertEqual({v["outcome"] for v in b["rows"].values()}, {"holds"})
        self.assertEqual(b["cause"]["reading"], "no_row_fails")
        self.assertEqual(b["run"], dict(probe_pex_sha256="e" * 64, loose_scripts=1, loose_script_names=["osp_tplog"],
                                        plugins=6))
        self.assertIn("loose scripts 1", analyze_tc.summary_v3(a))

    def test_the_first_failing_row_names_the_change(self):
        for rows, cause in (({"C2": SINKING}, "more_cells"), ({"B3": SINKING, "B4": SINKING, "C2": SINKING},
                                                               "extra_references"),
                            ({"B1": SINKING, "B2": SINKING}, "editor_ids"), ({"B2": SINKING}, "other_records"),
                            ({"B4": SINKING, "C2": SINKING}, "tiles_or_name")):
            with self.subTest(cause=cause):
                d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
                self.dir = Path(d.name)
                w = self.analyse(heights=rows)["bisection"]["cause"]
                self.assertEqual((w["verdict"], w.get("reading")), ("observed", cause))

    def test_the_control(self):
        self.assertEqual(self.analyse(heights={"P0": SINKING, "C2": SINKING})["bisection"]["cause"]["reading"], "run")
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        self.assertEqual(self.analyse(heights={"P0_again": SINKING, "C2": SINKING})["bisection"]["cause"]["reading"],
                         "drift")
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        w = self.analyse(heights={"P0": [0.0, 0.0, -1.5] + [0.0] * 6})["bisection"]
        self.assertEqual(w["rows"]["P0"]["outcome"], "unclear")
        self.assertEqual(w["cause"]["verdict"], "inconclusive")

    def test_a_wrong_room_or_a_late_trace_voids_the_visit(self):
        a = self.analyse(wrong_room=(2,), heights={"C2": SINKING})
        b = a["bisection"]
        self.assertEqual(b["rows"]["B2"]["outcome"], "void")
        self.assertFalse(a["cell"]["passed"])
        self.assertEqual(b["cause"]["verdict"], "inconclusive")
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        b = self.analyse(late_trace=(5,))["bisection"]
        self.assertEqual(b["rows"]["C2"]["outcome"], "void")
        self.assertIn("the trace's line is not before the room read after it", b["visits"][5]["problems"])

    def test_several_plugins_in_the_list_and_the_ready_check(self):
        listed = tp.with_test_plugin(b"*A.esm\r\n", list(V3_FILES))
        self.assertEqual(listed, b"*A.esm\r\n" + b"".join(b"*" + f.encode() + b"\r\n" for f in V3_FILES))
        self.assertEqual(tp.with_test_plugin(b"", V3_FILES[0]), b"*" + V3_FILES[0].encode() + b"\r\n")
        with self.assertRaises(ValueError):
            tp.with_test_plugin(b"", [V3_FILES[0], V3_FILES[0]])
        items = [dict(name="Base.esm", kind="full", mod_index=0, record_flags_hex="00000001")] + [
            dict(name=f, kind="full", mod_index=1 + n, record_flags_hex="00000000") for n, f in enumerate(V3_FILES)]
        self.assertEqual(tp.ready_problems(dict(plugins=dict(items=items)), list(V3_FILES), 1), [])
        swapped = items[:2] + [items[3], items[2]] + items[4:]
        swapped[2], swapped[3] = dict(swapped[2], mod_index=2), dict(swapped[3], mod_index=3)
        self.assertTrue(tp.ready_problems(dict(plugins=dict(items=swapped)), list(V3_FILES), 1))
        self.assertTrue(tp.ready_problems(dict(plugins=dict(items=items[:-1])), list(V3_FILES), 1))
        extra = items + [dict(name="osp_test_other.esp", kind="full", mod_index=7, record_flags_hex="00000000")]
        self.assertTrue(tp.ready_problems(dict(plugins=dict(items=extra)), list(V3_FILES), 1))

    def test_the_summary_has_rows_and_no_names(self):
        run = self.run_folder(lambda i, r: v3_log(i, r, heights={"B3": SINKING, "B4": SINKING, "C2": SINKING}))
        a = analyze_tp.analyse(run)
        plan = json.loads((run/"plan.json").read_text())
        plan["test_profile"] = dict(plugins=[dict(file=f, sha256="a" * 64, case_sha256="b" * 64, writer_commit="f718b3e96e76")
                                             for f in V3_FILES])
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(run, plan, dict(success=True), a, {}, "Windows 10, test profile", "c",
                                       "2026-12-13")
        self.assertEqual(data["experiment"], "TPB")
        self.assertEqual(data["models"]["cause"], dict(verdict="observed", reading="extra_references", row="B3",
                                                       prediction="undecided"))
        self.assertEqual(data["models"]["rows"]["B3"], dict(outcome="fails", min_z=-66.1, max_z=-0.4))
        self.assertEqual(data["models"]["run"], dict(probe_pex_sha256="e" * 64, loose_scripts=1, plugins=6))
        self.assertEqual(len(data["test_plugins"]), 6)
        self.assertEqual(harness_result.check(data), [])



# ------------------------------------------------------------------------------------------- version 4 (tp-12)

V4_ROWS = tc_design.V4_ROWS
V4_FILES = ("osp_test_walkgym.esp",) + tuple(f"osp_test_split{n}.esp" for n in range(1, 8))


def write_v4(folder):
    plugin, digest, patches = write_v3(folder, V4_ROWS, V4_FILES, "V4_ROWS")
    return plugin, digest, patches + [mock.patch.object(tc_design, "GIVEN_FILES", (tc_design.PLUGIN_FILE, V4_FILES[-1]))]


def v4_log(inputs, reads, heights=None, **k):
    """As v3_log; the control (the walk gym, visited last) is row P0."""
    return v3_log(inputs, reads, heights=heights, **k)


PREDICTED = {"S1": SINKING, "S6": SINKING}


class SplitTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        plugin, digest, patches = write_v4(self.dir/"plugins")
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        self.inputs = tc_design.make_inputs(tp.load_test_plugin(plugin, digest), 7, "S")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tc_design.V4_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tc_design.V4_PROTOCOL_SHA256)
        for row in V4_ROWS:
            self.assertIn(row[2].encode(), text)
            self.assertIn(row[3].encode(), text)
        self.assertEqual(V4_ROWS[0], tc_design.V3_ROWS[0])
        self.assertEqual([r[1] for r in V4_ROWS], list(V4_FILES))
        self.assertIn(tc_design.V4_WRITER_COMMIT.encode(), text)
        for name, _ in tc_design.V4_READINGS:
            self.assertIn(f"`{name}`".encode(), text)
        with mock.patch.object(tc_design, "V4_ROWS", V4_ROWS):
            self.assertIn(tc_design.v4_digest().encode(), text)

    def test_the_rows_visits_and_safety(self):
        i = self.inputs
        self.assertEqual(i["version"], 4)
        self.assertEqual([p["mod_index"] for p in i["plugins"]], list(range(7, 15)))
        self.assertEqual(i["plugin"], V4_FILES[-1])
        st, reads = tc_design.steps("S", i, LOG)
        self.assertEqual(tc_design.safety_v3(st, i), [])
        commands = [c for s in st for c in s.get("commands", [])]
        self.assertEqual([c for c in commands if c.startswith("coc ")],
                         [f"coc osptb{n}Room" for n in (1, 2, 3, 4, 5, 6, 7, 0)])
        self.assertEqual(sum(r["question"] == "settle" for r in reads), 8)
        self.assertLessEqual(tc_design.describe(i)["S"]["expected_minutes"], 15)
        with self.assertRaises(ValueError):
            tc_design.steps("B", i, LOG)
        self.assertEqual((tc_design.version_of("S", i), tc_design.protocol_of("S", i)[0]), (4, "docs/tp12-protocol.md"))

    def run_folder(self, heights):
        st, reads = tc_design.steps("S", self.inputs, LOG)
        run = self.dir/"T-tp-s"; run.mkdir()
        plan = dict(experiment=dict(part="S", reads=reads, inputs=self.inputs, design_sha256="d", protocol_sha256="p",
                                    design_version=4, probe=dict(pex_sha256="e" * 64)),
                    test_profile=dict(plugins=[dict(file=f) for f in V4_FILES], scripts=[dict(script="osp_tplog")]))
        (run/"plan.json").write_text(json.dumps(plan))
        items = [dict(name="Synthetic.esm", kind="full", mod_index=0)] + [
            dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(1, 7)] + [
            dict(name=f, kind="full", mod_index=7 + n) for n, f in enumerate(V4_FILES)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(v4_log(self.inputs, reads, heights=heights))
        (run/"papyrus.log").write_text("")
        return run

    def cause(self, heights):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup); self.dir = Path(d.name)
        return analyze_tp.analyse(self.run_folder(heights))["bisection"]["cause"]

    def test_the_predicted_pattern(self):
        a = analyze_tp.analyse(self.run_folder(PREDICTED))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        b = a["bisection"]
        self.assertEqual(list(b["rows"]), ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "P0"])
        w = b["cause"]
        self.assertEqual((w["verdict"], w["reading"], w["prediction_check"], w["disabled_counts"], w["minimal_floor"]),
                         ("observed", "geometry_height", "supported", False, True))
        self.assertIn("prediction supported", analyze_tc.summary_v3(a))
        plan = json.loads((self.dir/"T-tp-s"/"plan.json").read_text())
        plan["test_profile"]["plugins"] = [dict(file=f, sha256="a" * 64, case_sha256="b" * 64, writer_commit="57f25fb60cf3")
                                           for f in V4_FILES]
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(self.dir/"T-tp-s", plan, dict(success=True), a, {}, "Windows 10, test profile",
                                       "c", "2026-12-13")
        self.assertEqual(data["experiment"], "TPS")
        self.assertEqual(data["models"]["cause"]["holding"], ["S2", "S3", "S4", "S5"])
        self.assertEqual(harness_result.check(data), [])

    def test_the_other_readings(self):
        everything = {f"S{n}": SINKING for n in range(1, 7)}
        for heights, reading, check in (
                ({k: v for k, v in everything.items() if k != "S5"}, "door", "refuted"),
                ({k: v for k, v in everything.items() if k not in ("S3", "S4")}, "turned", "refuted"),
                ({"S7": SINKING}, "named_references", "refuted"),
                ({}, "all_hold", "refuted"),
                (dict(everything), "none_hold", "refuted"),
                ({"S1": SINKING, "S2": SINKING, "S6": SINKING}, "other", "refuted"),
                ({"S1": SINKING}, "other", "refuted")):
            with self.subTest(reading=reading, heights=sorted(heights)):
                w = self.cause(heights)
                self.assertEqual((w["verdict"], w["reading"], w["prediction_check"]), ("observed", reading, check))
        self.assertTrue(self.cause({"S1": SINKING})["disabled_counts"])

    def test_the_control_and_a_void_room(self):
        self.assertEqual(self.cause(dict(PREDICTED, P0=SINKING))["reading"], "control_fails")
        self.assertEqual(self.cause(dict(PREDICTED, S3=[0.0, 0.0, -1.5] + [0.0] * 6))["verdict"], "inconclusive")
