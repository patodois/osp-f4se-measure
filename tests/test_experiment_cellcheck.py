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
