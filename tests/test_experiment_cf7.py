# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF7 (docs/cf7.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs: part A on synthetic references, parents, children and globals; part B on synthetic placed
copies (form IDs printed signed, as Papyrus prints the 0xFF index). Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf7_design as D
import analyze_cf7
import run_experiment as harness

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1, "DLCCoast.esm": 3}


def ref(role, n, plugin="Fallout4.esm", kind="STAT", **more):
    return dict(role=role, plugin=plugin, ref=0x5000 + n, kind=kind, pos=[100.0 * n, -50.0 * n, 8.5], **more)


def inputs_a():
    flags = [ref(f"f{n:02d}", n, flag=int(n <= 9), plugin="DLCRobot.esm" if n in (1, 12) else "Fallout4.esm")
             for n in range(1, 19)]
    parents = [ref(f"p{n:02d}", 100 + n, flag=int(n <= 4)) for n in range(1, 9)]
    parents[7]["plugin"] = "DLCCoast.esm"
    xesp, k = [], 200
    # p01..p04 disabled, bit 0 clear (chain: disabled; own flag clear): 2 children each
    # p05..p07 enabled, bit 0 set (chain: disabled): 3 children each; p08 enabled, bit 0 clear: 3 children
    for p in parents:
        n = int(p["role"][1:])
        bit = 1 if 5 <= n <= 7 else 0
        for _ in range(2 if n <= 4 else 3):
            k += 1
            xesp.append(ref(f"x{len(xesp) + 1:02d}", k, plugin=p["plugin"], kind="ACTI" if k % 5 else "MSTT",
                            parent=p["role"], opposite=bit, xesp_flags=bit | 0x80, own_flag=0))
    globs = [dict(role=f"g{n:02d}", plugin="Fallout4.esm" if n % 4 else "DLCCoast.esm", id=0x900 + n, fltv=1.5 * n,
                  constant=int(n <= 12)) for n in range(1, 27)]
    return dict(flag_refs=flags, parents=parents, xesp=xesp, globals=globs)


def box(role, n, entries, templated, plugin="Fallout4.esm"):
    return dict(role=role, plugin=plugin, base=0x3000 + n,
                fixed=[dict(id=(PLUGINS[plugin] << 24) | (0x800 + 16 * n + k), count=1 + k % 2,
                            weight=None if templated and k % 2 == 0 else 1.5, value=None if templated and k % 2 == 0 else 10 + k,
                            kind="WEAP" if templated and k % 2 == 0 else "MISC", templated=templated and k % 2 == 0)
                       for k in range(entries)])


INPUTS = dict(plugins=PLUGINS, pos_kinds=["STAT", "ACTI", "SCOL"], a=inputs_a(),
              containers=[box("n1", 1, 5, True, "DLCCoast.esm"), box("n2", 2, 3, True), box("n3", 3, 7, True),
                          box("c1", 4, 4, False, "DLCCoast.esm"), box("c2", 5, 9, False)])


def copy(**change):
    i = json.loads(json.dumps(INPUTS))
    i.update(change)
    return i


class DesignTests(unittest.TestCase):
    def test_part_a_reads_only(self):
        st, reads = D.steps("A", INPUTS, LOG)
        q = [r["question"] for r in reads]
        a = INPUTS["a"]
        self.assertEqual((q.count("flag"), q.count("parent"), q.count("child"), q.count("global")),
                         (len(a["flag_refs"]), len(a["parents"]), len(a["xesp"]), len(a["globals"])))
        # each parent is read right before its children
        order = [(r["question"], r.get("parent", r["role"])) for r in reads if r["question"] in ("parent", "child")]
        self.assertEqual(order[0], ("parent", "p01"))
        self.assertEqual(order[1:3], [("child", "p01")] * 2)
        self.assertTrue(all(r["question"] != "parent" or reads[n + 1]["question"] == "child" for n, r in enumerate(reads)))
        # an MSTT child's position is reported only
        self.assertTrue(any(r["question"] == "child" and r["pos"] is None for r in reads))
        self.assertEqual(D.safety(st, "A"), [])
        self.assertEqual(st[-1], {"quit": True})
        calls = [c for s in st for c in s.get("commands", []) if c.startswith("cgf")]
        self.assertTrue(all(c.count('"') <= 2 * 3 + 0 or "osp_probe.RefInfo" in c or "GlobalValue" in c or "Mark" in c
                            or "Player" in c or "Open" in c for c in calls))
        marks = sum(1 for c in calls if "osp_probe.Mark" in c)
        self.assertEqual(marks, 1 + -(-(len(reads) - 2) // D.BLOCK) + 1)
        bad = [dict(s, commands=["player.setav health 1"]) if s.get("commands") else s for s in st]
        self.assertTrue(D.safety(bad, "A"))
        placed = [dict(s, commands=[c.replace("osp_probe.RefInfo", "osp_probe.InventoryPlaced") for c in s["commands"]])
                  if s.get("commands") else s for s in st]
        self.assertTrue(D.safety(placed, "A"))

    def test_part_b_copies_one_a_batch(self):
        st, reads = D.steps("B", INPUTS, LOG)
        q = [(r["question"], r.get("container")) for r in reads]
        self.assertEqual(q.count(("copy", "n1")), D.COPIES)
        self.assertEqual(q.count(("copy", "c2")), D.CONTROL_COPIES)
        c1 = [r for r in reads if r.get("container") == "c1"][0]
        self.assertEqual((c1["w_fixed"], c1["v_fixed"]), D.fixed_sums(INPUTS["containers"][3]))
        self.assertIsNone([r for r in reads if r.get("container") == "n1"][0]["w_fixed"])
        self.assertEqual(D.safety(st, "B"), [])
        self.assertEqual(D.safety(st, "A") != [], True)
        batches = [s for s in st if s.get("commands") and any("InventoryPlaced" in c for c in s["commands"])]
        self.assertTrue(all(sum("InventoryPlaced" in c for c in s["commands"]) == 1 for s in batches))

    def test_input_refusals(self):
        def bad(part, i):
            with self.assertRaises(ValueError):
                D.steps(part, i, LOG)
        bad("B", copy(containers=INPUTS["containers"][:4]))
        flipped = json.loads(json.dumps(INPUTS["containers"])); flipped[3]["fixed"][0]["templated"] = True
        bad("B", copy(containers=flipped))
        noweight = json.loads(json.dumps(INPUTS["containers"])); noweight[4]["fixed"][0]["weight"] = None
        bad("B", copy(containers=noweight))
        a = json.loads(json.dumps(INPUTS["a"])); a["xesp"][0]["opposite"] = 1
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["xesp"][0]["plugin"] = "DLCRobot.esm"
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["flag_refs"] = [f for f in a["flag_refs"] if f["flag"]]
        bad("A", copy(a=a))
        a = json.loads(json.dumps(INPUTS["a"])); a["globals"] = a["globals"][:10]
        bad("A", copy(a=a))
        bad("A", copy(plugins=dict(PLUGINS, **{"Other.esp": 9})))


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf7.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf7", prepared=prepared, cf7_part=part, probe=pex, documents=tmp,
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
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf7", part, D.design_digest()))
            self.assertNotIn("extra", e["probe"])
        self.assertIn("cf7", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("A", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("B", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        for rule in list(D.RULES_A.values()) + list(D.RULES_B.values()):
            self.assertIn(rule, prereg.decode())


def signed(x):
    """A form ID as Papyrus prints it: a 32-bit signed integer."""
    return x - (1 << 32) if x >= 1 << 31 else x


def write_run(folder, part, lines):
    steps, reads = D.steps(part, INPUTS, LOG)
    plan = dict(name="cf7", experiment=dict(name="cf7", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return analyze_cf7.analyse(tmp)


# ---------------------------------------------------------------------------------------------------- part A

def lines_a(own_flag_rules=False, chain_ignores_bit=False, moved=(), globals_off=(), wrong_form=(), silent=()):
    """The engine's rules on the synthetic records; the switches put one alternative in place of a rule."""
    _, reads = D.steps("A", INPUTS, LOG)
    a = INPUTS["a"]
    par = {p["role"]: p for p in a["parents"]}
    kids = {x["role"]: x for x in a["xesp"]}
    rows = {r["role"]: r for r in a["flag_refs"] + a["parents"] + a["xesp"]}
    lines = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q in ("where", "open") or r["function"] == "Player":
            lines.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if r.get("role") in silent:
            continue
        if q == "global":
            v = r["fltv"] + (1.0 if r["role"] in globals_off else 0.0)
            lines.append(f"{t} global {v:.6f}"); continue
        row = rows[r["role"]]
        if q == "child":
            x = kids[r["role"]]
            p = par[x["parent"]]
            state = x["own_flag"] if own_flag_rules else p["flag"] ^ (0 if chain_ignores_bit else x["opposite"])
        else:
            state = row["flag"]
        form = signed((PLUGINS[row["plugin"]] << 24) | row["ref"]) + (1 if r["role"] in wrong_form else 0)
        x, y, z = (c + (2.0 if r["role"] in moved else 0.0) for c in row["pos"])
        lines.append(f"{t} ref {form} 4096 0 {state} 0 {x:.6f} {y:.6f} {z:.6f}")
    return lines


class PartATests(unittest.TestCase):
    def test_the_engines_rules_confirm_all_nine(self):
        a = analyse("A", lines_a())
        self.assertEqual({k: v["verdict"] for k, v in a["verdicts"].items()}, {r: "confirmed" for r in D.RULES_A.values()})
        self.assertEqual(a["verdicts"][D.RULES_A["chain"]]["separating"], 17)
        self.assertEqual(a["verdicts"][D.RULES_A["opposite"]]["judged"], 9)
        self.assertEqual(a["reported"]["parents"], dict(judged=8, agree_with_flag=8))

    def test_alternatives_refute(self):
        v = analyse("A", lines_a(own_flag_rules=True))["verdicts"]
        for k in ("chain", "follows", "initial", "own"):
            self.assertEqual(v[D.RULES_A[k]]["verdict"], "refuted", k)
        v = analyse("A", lines_a(chain_ignores_bit=True))["verdicts"]
        self.assertEqual((v[D.RULES_A["opposite"]]["verdict"], v[D.RULES_A["own"]]["verdict"]), ("refuted", "refuted"))
        v = analyse("A", lines_a(moved=("f03",)))["verdicts"]
        self.assertEqual(v[D.RULES_A["placed"]]["disagree"], ["f03"])
        self.assertEqual(v[D.RULES_A["natives"]]["verdict"], "refuted")
        v = analyse("A", lines_a(globals_off=("g02",)))["verdicts"][D.RULES_A["globals"]]
        self.assertEqual((v["verdict"], v["constant_disagree"]), ("refuted", ["g02"]))
        v = analyse("A", lines_a(globals_off=("g20",)))["verdicts"][D.RULES_A["globals"]]
        self.assertEqual((v["verdict"], v["other_disagree"]), ("inconclusive", ["g20"]))

    def test_a_wrong_or_missing_reference_is_left_out(self):
        a = analyse("A", lines_a(wrong_form=("f01", "f02", "f03")))
        v = a["verdicts"][D.RULES_A["flag"]]
        self.assertEqual((v["judged"], v["verdict"]), (15, "inconclusive"))
        self.assertIn("flag:f01", a["reported"]["unanswered"])
        v = analyse("A", lines_a(silent=("p01",)))["verdicts"][D.RULES_A["chain"]]
        self.assertEqual(v["judged"], len(INPUTS["a"]["xesp"]) - 2)

    def test_a_dlc_reference_reads_by_its_load_order_index(self):
        self.assertEqual(analyze_cf7.ref_words(["16797953", "1", "0", "1", "0", "1.0", "2.0", "3.0"])["form"], 0x01005101)
        self.assertEqual(analyze_cf7.ref_words(["-16772168", "1", "0", "1", "0", "1.0", "2.0", "3.0"])["form"], 0xFF0013B8)
        self.assertIsNone(analyze_cf7.ref_words(["0"]))


# ---------------------------------------------------------------------------------------------------- part B

def lines_b(drawn=True, listing_ok=True, control_ok=True, copy_index=0xFF, split_stack=False):
    _, reads = D.steps("B", INPUTS, LOG)
    by = {c["role"]: c for c in INPUTS["containers"]}
    lines = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q != "copy":
            lines.append(f"{t} player 1 2 3 0 0 0 1"); continue
        c = by[r["container"]]
        templated = c["role"].startswith("n")
        w, v = (r["w_fixed"], r["v_fixed"]) if not templated else (20.0, 300)
        if templated:
            w, v = w + (r["copy"] if drawn else 0), v + 10 * (r["copy"] if drawn else 0)
        elif not control_ok:
            w += 1.0
        lines.append(f"{t} found {signed((copy_index << 24) + 0x800 + len(lines))} 1.0 2.0 3.0")
        ent = []
        for e in c["fixed"]:
            if split_stack and e["count"] == 2:
                ent += [(e["id"], 1), (e["id"], 1)]
            else:
                ent.append((e["id"], e["count"]))
        if not listing_ok and templated:
            ent[0] = (ent[0][0], ent[0][1] + 1)
        lines.append(f"{t} inventory 0 {w:.6f} {v} {len(ent)} " + " ".join(f"{signed(f)} {n}" for f, n in ent))
    return lines


class PartBTests(unittest.TestCase):
    def test_the_predictions_confirm(self):
        v = analyse("B", lines_b())["verdicts"]
        self.assertEqual({k: x["verdict"] for k, x in v.items()}, {r: "confirmed" for r in D.RULES_B.values()})
        self.assertEqual(v[D.RULES_B["copies"]]["cases"]["n1"]["distinct"], D.COPIES)
        self.assertEqual(v[D.RULES_B["listing"]]["judged"], 3 * D.COPIES)
        self.assertEqual(v[D.RULES_B["control"]]["judged"], 2 * D.CONTROL_COPIES)

    def test_alternatives(self):
        self.assertEqual(analyse("B", lines_b(drawn=False))["verdicts"][D.RULES_B["copies"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(listing_ok=False))["verdicts"][D.RULES_B["listing"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(control_ok=False))["verdicts"][D.RULES_B["control"]]["verdict"], "refuted")

    def test_a_form_in_two_stacks_is_counted_once_with_its_sum(self):
        v = analyse("B", lines_b(split_stack=True))["verdicts"]
        self.assertEqual(v[D.RULES_B["listing"]]["verdict"], "confirmed")

    def test_only_copies_placed_in_the_run_count(self):
        v = analyse("B", lines_b(copy_index=0x01))["verdicts"]
        self.assertEqual({x["verdict"] for x in v.values()}, {"inconclusive"})


if __name__ == "__main__":
    unittest.main()
