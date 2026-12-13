# SPDX-License-Identifier: MIT OR Apache-2.0
"""The walk gym's design and analysis (docs/tp5-protocol.md): the placements and their safety, the cell gate with the
written disabled flag and the rest height, and the readings on a simulated game (a capsule of a known radius falling
straight down unless a solid of ours is under it). Synthetic records, synthetic plugin bytes, a synthetic table."""
import hashlib
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_tp
import analyze_tw
import harness_result
import test_profile as tp
import tp_design
import tw_design

REPO = Path(__file__).resolve().parents[1]
LOG = "osp_" + "0123456789abcdef" * 2
BASE = "Synthetic.esm:000101"
REFS = dict(entry=([0, -256, 0], 0), floor_a=([0, 0, 0], 0), wall_face=([-768, 256, 128], 1.570796),
            box_disabled=([256, 256, 128], 1.570796), box_enabled=([640, 256, 128], 1.570796), door=([0, 256, 0], 0),
            ramp_30=([-768, 512, 64], 0.523599), ramp_50=([256, 512, 98], 0.872665))
HEADER = ("label x y z surface_z surface_primitive surface_class surface_facing surface_instance surfaces ring_min "
          "ring_max ring_missing rest_x rest_y rest_z grounded ticks rest_minus_surface moved rest_instance").split()
# label, x, y, start z, surface z, model rest (x, y, z)
ROWS = [("entry", 0, -256, 40, 0, 0, -256, 0), ("step_8_before", -768, 700, 40, 0, -768, 700, 0),
        ("step32_top", 0, 896, 92, 32, 0, 896, 32), ("ramp30_+0", -768, 512, 400, 64, -768, 512, 66.5),
        ("ramp50_+0", 256, 512, 400, 98, 256, 601.7, 0), ("slab120_on", -256, -768, 220, 152, -256, -768, 152),
        ("slab120_under", -256, -768, 80, 0, -256, -768, -8), ("dip8", -768, -512, 40, -8, -768, -512, -8),
        ("curb8", -256, -512, 40, 8, -256, -512, 8), ("ramp45_+0", 0, 512, 400, 90, 0, 512, 97),
        ("door_south", 0, 200, 40, 0, 0, 200, 0)]
RADIUS = 20.0


def write_gym(folder):
    folder.mkdir(parents=True, exist_ok=True)
    plugin = folder/tw_design.PLUGIN_FILE
    plugin.write_bytes(b"synthetic walk gym bytes")
    roles = [("gym", "CELL")] + [(r, "REFR") for r in REFS]
    ids = [dict(role=r, signature=s, object_id="%06X" % (0x800 + i), editor_id="ospwg" + r) for i, (r, s) in enumerate(roles)]
    refs = [dict(role=r, base=BASE, position=p, rotation=[a, 0, 0], **({"disabled": True} if r == "box_disabled" else {}))
            for r, (p, a) in REFS.items()]
    case = dict(plugin=tw_design.PLUGIN_FILE, masters=["Synthetic.esm"], cells=[dict(role="gym", references=refs)])
    case_bytes = json.dumps(case).encode()
    (folder/"osp_test_walkgym.case.json").write_bytes(case_bytes)
    (folder/(plugin.name + ".ids.json")).write_text(json.dumps(ids))
    (folder/(plugin.name + ".scripts.json")).write_text("[]")
    digest, case_digest = hashlib.sha256(plugin.read_bytes()).hexdigest(), hashlib.sha256(case_bytes).hexdigest()
    (folder/(plugin.name + ".sha256")).write_text(f"{digest}  {plugin.name}\n{case_digest}  osp_test_walkgym.case.json\n")
    lines = ["\t".join(HEADER)]
    for label, x, y, z, sz, rx, ry, rz in ROWS:
        row = dict(zip(HEADER, ["0"] * len(HEADER)), label=label, x=x, y=y, z=z, surface_z=sz, rest_x=rx, rest_y=ry,
                   rest_z=rz)
        lines.append("\t".join(str(row[h]) for h in HEADER))
    table = ("\n".join(lines) + "\n").encode()
    (folder/tw_design.DROPS_FILE).write_bytes(table)
    return plugin, digest, case_digest, hashlib.sha256(table).hexdigest()


def gym_inputs(folder, index=7):
    plugin, digest, case_digest, table = write_gym(folder)
    with mock.patch.object(tw_design, "PLUGIN_SHA256", digest), mock.patch.object(tw_design, "CASE_SHA256", case_digest), \
            mock.patch.object(tw_design, "DROPS_SHA256", table):
        return tw_design.make_inputs(tp.load_test_plugin(plugin, digest), index)


class Gym:
    """A simulated game: the placement lands where it is put; the capsule (RADIUS) falls straight down unless an
    enabled wall or box tile is under it or within RADIUS of its line (then it is pushed off, or rests on the top);
    ramps of 50 degrees or more slide to their foot; everything else rests where the table's model says."""

    def __init__(self, inputs, disabled_reads=None):
        self.inputs = inputs
        self.disabled = {r: v["disabled"] for r, v in inputs["refs"].items()}
        if disabled_reads is not None:
            self.disabled["box_disabled"] = disabled_reads

    def settle(self, read):
        x, y, z = read["at"]
        rest = [x, y, 0.0]
        for role in ("wall_face", "box_disabled", "box_enabled"):
            if self.disabled[role]:
                continue
            px, py, pz = self.inputs["refs"][role]["position"]
            if abs(x - px) <= 128 and py - 16 <= y <= py + 16:
                rest = [x, y, pz + 128]
            elif abs(x - px) <= 128 and py + 16 < y < py + 16 + RADIUS:
                rest = [x, py + 16 + RADIUS + 0.4, 0.0]
        if read.get("model") and read["station"] != "wall":
            rest = list(read["model"])
        return [x, y, z] + [z - 5, z - 20] + [rest[2]] * 5 + [rest[0], rest[1], 4.1]


def gym_log(reads, inputs, z=0.0, disabled_reads=None):
    game = Gym(inputs, disabled_reads)
    lo, out = inputs["load_order_base"], []
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        if q == "stand":
            out.append(f"osp {t} player 0 -256 {z} 0 0 0 1")
        elif q == "formkind":
            out.append(f"osp {t} formkind {inputs['forms'][role]['id']} {inputs['forms'][role]['kind']}")
        elif q in ("ref", "refafter"):
            ref = inputs["refs"][role]
            flag = int(game.disabled[role])
            out.append(f"osp {t} ref {lo | ref['id']} {ref['base']} {lo | inputs['cell_id']} {flag} {1 - flag} "
                       + " ".join(str(v) for v in ref["position"]))
        elif q == "toggle":
            before = int(game.disabled[role])
            game.disabled[role] = r["enable"] == 0
            out.append(f"osp {t} toggle {before} {int(game.disabled[role])}")
        elif q == "settle":
            out.append(f"osp {t} settle " + " ".join(f"{v:.3f}" for v in game.settle(r)))
        else:
            out.append(f"osp {t} mark 1")
    return "\n".join(out) + "\n"


class WalkGymTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.inputs = gym_inputs(self.dir/"plugin")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tw_design.PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tw_design.PROTOCOL_SHA256)
        for value in (tw_design.design_digest(), tw_design.PLUGIN_SHA256, tw_design.CASE_SHA256,
                      tw_design.DROPS_SHA256, tw_design.WRITER_COMMIT):
            self.assertIn(value.encode(), text)

    def test_inputs_and_placements(self):
        i = self.inputs
        labels = [d["label"] for d in i["drops"]]
        self.assertNotIn("step_8_before", labels)
        self.assertNotIn("door_south", labels)
        ramp = next(d for d in i["drops"] if d["label"] == "ramp30_+0")
        self.assertEqual(ramp["at"][2], 67 + tw_design.CLEARANCE)     # lowered: above the model's rest
        self.assertEqual(next(d for d in i["drops"] if d["label"] == "slab120_under")["at"][2], 80)
        wall = [d for d in i["drops"] if d["station"] == "wall"]
        self.assertEqual([d["at"][1] - d["face"] for d in wall], list(tw_design.WALL_OFFSETS))
        self.assertTrue(i["refs"]["box_disabled"]["disabled"])
        st, reads = tw_design.steps("W", i, LOG)
        self.assertEqual(tw_design.safety(st, i), [])
        settles = [r for r in reads if r["question"] == "settle"]
        self.assertEqual(len(settles), len(i["drops"]) + len(i["doors"]) + 4 + len(tw_design.REPEATS))
        batch = next(s for s in st if "commands" in s and s["commands"][0].startswith("player.setpos"))
        self.assertEqual([c.split()[1] for c in batch["commands"][:3]], ["x", "y", "z"])
        self.assertIn("osp_probe.Settle", batch["commands"][3])
        self.assertLessEqual(tw_design.describe(i)["W"]["expected_minutes"], 30)
        with self.assertRaises(ValueError):
            tw_design.steps("0", i, LOG)

    def test_the_safety_check(self):
        i = self.inputs
        bad = [dict(commands=["player.setpos z 900"]), dict(commands=["disable"]),
               dict(commands=[f'cgf "osp_probe.Toggle" "{LOG}" "k1" "{tw_design.PLUGIN_FILE}" '
                              f'{i["forms"]["box_disabled"]["id"]} 1']),
               dict(commands=[f'cgf "osp_probe.SetCount" "{LOG}" "k1" "A.esm" 1 "B.esm" 2 3'])]
        self.assertEqual(len(tw_design.safety(bad, i)), 4)

    def test_the_cell_gate(self):
        st, reads = tw_design.steps("W", self.inputs, LOG)
        self.assertEqual(tp_design.cell_gate(gym_log(reads, self.inputs), self.inputs, reads), ([], True))
        bad, done = tp_design.cell_gate(gym_log(reads, self.inputs, disabled_reads=False), self.inputs, reads)
        self.assertTrue(done and any("disabled 0" in b for b in bad))
        bad, done = tp_design.cell_gate(gym_log(reads, self.inputs, z=-30.0), self.inputs, reads)
        self.assertTrue(done and any("rest on the floor" in b for b in bad))

    def run_folder(self, **k):
        st, reads = tw_design.steps("W", self.inputs, LOG)
        run = self.dir/"T-tp-w"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part="W", reads=reads, inputs=self.inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=1),
                                                     test_profile=dict(plugins=[dict(file=tw_design.PLUGIN_FILE)]))))
        items = [dict(name="Synthetic.esm", kind="full", mod_index=0)] + [
            dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(1, 7)] + [
            dict(name=tw_design.PLUGIN_FILE, kind="full", mod_index=7)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(gym_log(reads, self.inputs, **k))
        return run

    def test_the_summary_has_the_readings_and_no_names(self):
        run = self.run_folder()
        a = analyze_tp.analyse(run)
        plan = json.loads((run/"plan.json").read_text())
        plan["test_profile"] = dict(plugins=[dict(file=tw_design.PLUGIN_FILE, sha256="a" * 64, case_sha256="b" * 64,
                                                  writer_commit="e0986db")])
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(run, plan, dict(success=True), a, {}, "Windows 10, test profile", "c",
                                       "2026-12-13")
        self.assertEqual(data["experiment"], "TPW")
        self.assertEqual(data["models"]["counts"]["settled"], data["models"]["counts"]["asked"])
        self.assertEqual(data["models"]["wall"]["radius_at_most"], 20)
        self.assertIn("entry", data["models"]["rest_points"])
        self.assertEqual(harness_result.check(data), [])

    def test_the_readings_on_a_simulated_game(self):
        a = analyze_tp.analyse(self.run_folder())
        self.assertTrue(a["cell"]["passed"], a["cell"])
        w = a["walk"]
        self.assertEqual(w["counts"]["placed"], w["counts"]["asked"])
        self.assertEqual(w["counts"]["settled"], w["counts"]["asked"])
        self.assertEqual(w["wall"]["radius_above"], 12)
        self.assertEqual(w["wall"]["radius_at_most"], 20)
        self.assertTrue(w["wall"]["consistent"])
        self.assertEqual(w["wall"]["classes"]["wall-16"], "on_top")
        self.assertEqual(w["door"]["reading"], "nothing_on_the_line")
        self.assertEqual({k: v["collision"] for k, v in w["boxes"].items()},
                         dict(box_disabled_written=False, box_enabled_written=True, box_enabled_disabled=False,
                              box_enabled_enabled=True))
        self.assertEqual([(t["enable"], t["line"][1:], t["ref_disabled"]) for t in w["toggles"]],
                         [(0, ["0", "1"], "1"), (1, ["1", "0"], "0")])
        self.assertEqual(w["ramps"]["steepest_holding"], 45)
        self.assertEqual(w["ramps"]["gentlest_sliding"], 50)
        self.assertEqual(w["model"]["agree"], w["model"]["compared"])
        self.assertEqual(set(w["repeats"]), set(tw_design.REPEATS))
        self.assertTrue(all(v["dz"] == 0 for v in w["repeats"].values()))
        self.assertTrue((Path(self.dir/"T-tp-w")/"analysis-tp.json").is_file())

    def test_a_failed_cell_check_voids_the_readings(self):
        a = analyze_tp.analyse(self.run_folder(disabled_reads=False))
        self.assertFalse(a["cell"]["passed"])
        self.assertTrue(a["void"])
        self.assertEqual(analyze_tw.summary(a), "readings void (cell check)")


if __name__ == "__main__":
    unittest.main()
