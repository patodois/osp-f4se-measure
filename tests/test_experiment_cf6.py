# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF6 (docs/cf6.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs: part A on PK1's synthetic game (shots that miss included), part B on synthetic container
reads. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf6_design as D
import analyze_cf6
import pk1_design
import run_experiment as harness
import test_experiment_pk1 as T

LOG = T.LOG
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1}


def box(role, n, entries, templated, plugin="Fallout4.esm"):
    return dict(role=role, plugin=plugin, base=0x3000 + n, ref=0x3100 + n, pos=[n, -n, 57],
                fixed=[dict(id=(PLUGINS[plugin] << 24) | (0x800 + 16 * n + k), count=1 + k % 2, weight=1.5,
                            value=10 + k, kind="ARMO" if templated else "MISC", templated=templated and k % 2 == 0)
                       for k in range(entries)])


INPUTS = dict(T.INPUTS, plugins=PLUGINS, containers=[box("t1", 1, 3, True, "DLCRobot.esm"), box("t2", 2, 120, True),
                                                    box("t3", 3, 5, True), box("f1", 4, 4, False)])


class DesignTests(unittest.TestCase):
    def test_part_a_is_pk1s_route_with_five_shots(self):
        st, reads = D.steps("A", INPUTS, LOG)
        shots = [r for r in reads if r["question"] == "shots"]
        self.assertEqual([r["case"] for r in shots],
                         ["control_start"] + [f"rank_{n}" for n in range(1, 6)] +
                         ["rank_removed_once", "control_after_takes", "rank_console_1", "rank_console_2",
                          "rank_console_removed_once", "control_end"])
        self.assertTrue(all(r["shots"] == D.SHOTS == 5 and r["resist"] == 0 for r in shots))
        gives = [r for r in reads if r.get("change") == "add" and r.get("route") == "probe"]
        takes = [r for r in reads if r.get("change") == "remove" and r.get("route") == "probe"]
        self.assertEqual((len(gives), len(takes)), (5, 5))
        self.assertEqual(pk1_design.safety(st, INPUTS), [])
        self.assertEqual(st[-1], {"quit": True})

    def test_part_b_reads_and_copies(self):
        st, reads = D.steps("B", INPUTS, LOG)
        q = [(r["question"], r.get("container")) for r in reads]
        self.assertEqual(q.count(("copy", "t1")), D.COPIES)
        self.assertEqual(q.count(("copy", "f1")), D.CONTROL_COPIES)
        self.assertEqual(sum(1 for x in q if x[0] == "stand"), 8)
        self.assertEqual(D.safety_b(st), [])
        bad = [dict(s, commands=["player.setav health 1"]) if s.get("commands") else s for s in st]
        self.assertTrue(D.safety_b(bad))
        self.assertEqual(st[-1], {"quit": True})

    def test_input_refusals(self):
        def bad(part, **change):
            i = json.loads(json.dumps(INPUTS)); i.update(change)
            with self.assertRaises(ValueError):
                D.steps(part, i, LOG)
        bad("B", containers=INPUTS["containers"][:3])
        flipped = json.loads(json.dumps(INPUTS["containers"])); flipped[3]["fixed"][0]["templated"] = True
        bad("B", containers=flipped)
        perks = json.loads(json.dumps(INPUTS["perks"])); perks["rank"]["entries"] = perks["rank"]["entries"][:3]
        bad("A", perks=perks)


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf6.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/(harness.HITS_SCRIPT + ".pex")).write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf6", prepared=prepared, cf6_part=part, probe=pex, documents=tmp,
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
        self.assertEqual((a["name"], a["part"], a["design_sha256"]), ("cf6", "A", D.design_digest()))
        self.assertEqual(a["probe"]["extra"][0]["script"], harness.HITS_SCRIPT)
        b = self.plan("B")["experiment"]
        self.assertNotIn("extra", b["probe"])
        self.assertIn("cf6", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "next to the probe"):
            self.plan("A", hits=False)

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
        for rule in D.RULES.values():
            self.assertIn(rule, prereg.decode())


# ---------------------------------------------------------------------------------------------------- part A

class DownGame(T.Game):
    """One RemovePerk takes one rank (rank_down), not the perk."""
    def act(self, action, role, slot):
        if action == pk1_design.REMOVEPERK and role in self.held[slot]:
            self.held[slot].remove(role)
            return
        super().act(action, role, slot)


def lines_a(sw, misses=None, game=T.Game):
    """PK1's synthetic game on CF6's part A; misses: {case: shots of the point that read a loss of 0}."""
    steps, reads = D.steps("A", INPUTS, LOG)
    g = game(sw)
    lines = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q == "track":
            if r.get("route") == "console":
                g.act(pk1_design.ADDPERK if r["change"] == "add" else pk1_design.REMOVEPERK, r["perk"], r["slot"])
            lines += g.track(r, 100.0)
        elif q == "shots":
            out = g.shots(r)
            for k in (misses or {}).get(r["case"], ()):
                out[k] = f"{t} shot {k} 1.0 5000.000000 5000.000000"
            lines += out
        elif q == "setv":
            lines.append(f"{t} setv 0.000000 {float(r['value']):.6f} {float(r['value']):.6f} 1")
        elif q == "remove" and r["slot"] == 1:
            lines.append(f"{t} remove 1")
        elif q in ("arm", "av"):
            lines.append(f"{t} {'hitsarm 1' if q == 'arm' else 'hitsav 0 1'}")
        else:
            lines.append(f"{t} {q} 1")
    return lines


def write_run(folder, part, lines):
    steps, reads = D.steps(part, INPUTS, LOG)
    plan = dict(name="cf6", experiment=dict(name="cf6", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"probe.log").write_text("\n".join(f"[12/13/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return analyze_cf6.analyse(tmp)


class PartATests(unittest.TestCase):
    def test_engine_game_confirms_both(self):
        a = analyse("A", lines_a(T.ENGINE))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES["rank"]]["verdict"], "confirmed")
        self.assertEqual(v[D.RULES["rank"]]["judged"], 7)
        self.assertEqual(v[D.RULES["removal"]]["reading"], "gone")
        self.assertEqual(v[D.RULES["removal"]]["verdict"], "confirmed")
        self.assertTrue(all(c["agrees"] for c in a["controls_reported"].values()))

    def test_misses_are_left_out_not_counted(self):
        two = {f"rank_{n}": (0, 3) for n in range(1, 6)}          # 3 hits of 5: judged
        a = analyse("A", lines_a(T.ENGINE, dict(two, rank_console_1=(0, 1, 2, 3), rank_console_2=(1, 2, 3, 4))))
        r = a["verdicts"][D.RULES["rank"]]
        self.assertEqual((r["verdict"], r["judged"]), ("confirmed", 5))
        self.assertEqual(a["points"]["rank_console_1"]["skip"], "1 hit(s) of 5")
        self.assertEqual(a["points"]["rank_2"]["hits"], 3)
        few = {f"rank_{n}": (0, 1, 2, 3) for n in range(1, 4)}
        self.assertEqual(analyse("A", lines_a(T.ENGINE, few))["verdicts"][D.RULES["rank"]]["verdict"], "inconclusive")

    def test_other_rank_readings_refute(self):
        for model in ("same", "cumulative", "none"):
            r = analyse("A", lines_a(dict(T.ENGINE, rank=model)))["verdicts"][D.RULES["rank"]]
            self.assertEqual(r["verdict"], "refuted", model)

    def test_a_removal_of_one_rank(self):
        v = analyse("A", lines_a(T.ENGINE, game=DownGame))["verdicts"][D.RULES["removal"]]
        self.assertEqual((v["reading"], v["verdict"]), ("rank_down", "refuted"))

    def test_no_control(self):
        a = analyse("A", lines_a(T.ENGINE, {"control_start": (0, 1, 2, 3, 4)}))
        self.assertEqual(a["verdicts"][D.RULES["rank"]]["verdict"], "inconclusive")


# ---------------------------------------------------------------------------------------------------- part B

def signed(x):
    """A form ID as Papyrus prints it: a 32-bit signed integer."""
    return x - (1 << 32) if x >= 1 << 31 else x


def lines_b(drawn=True, kept=True, listing_ok=True, control_ok=True, copy_index=0xFF):
    steps, reads = D.steps("B", INPUTS, LOG)
    by = {c["role"]: c for c in INPUTS["containers"]}
    lines = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if q not in ("stand", "copy"):
            lines.append(f"{t} player 1 2 3 0 0 0 1" if q == "where" else f"{t} {q} 1")
            continue
        c = by[r["container"]]
        templated = c["role"] != "f1"
        extra_w, extra_v = 0.0, 0
        if templated:
            k = r.get("copy") if r["question"] == "copy" else (0 if kept or r["phase"] == "start" else 7)
            extra_w, extra_v = (3.0 + (k if drawn else 0), 100 + 10 * (k if drawn else 0))
        if not control_ok and c["role"] == "f1" and r["question"] == "copy":
            extra_w = 1.0
        # a copy placed in the run: the 0xFF index, which Papyrus writes signed
        ref = (PLUGINS[c["plugin"]] << 24) | c["ref"] if q == "stand" else signed((copy_index << 24) + 0x800 + len(lines))
        lines.append(f"{t} found {ref} 1.0 2.0 3.0")
        ent = D.entries_by_form(INPUTS, c) if templated else {}
        if not listing_ok and q == "copy" and templated:
            ent = dict(ent); ent[next(iter(ent))] += 1
        listing = " ".join(f"{f} {n}" for f, n in ent.items())
        lines.append(f"{t} inventory 0 {r['w_fixed'] + extra_w:.6f} {r['v_fixed'] + extra_v} {len(ent)}"
                     + (" " + listing if listing else ""))
    return lines


class PartBTests(unittest.TestCase):
    def test_drawn_per_reference_and_kept(self):
        v = analyse("B", lines_b())["verdicts"]
        self.assertEqual({k: x["verdict"] for k, x in v.items()}, {D.RULES[k]: "confirmed" for k in
                                                                   ("kept", "listing", "copies", "control")})
        self.assertEqual(v[D.RULES["copies"]]["cases"]["t1"]["distinct"], D.COPIES)

    def test_alternatives(self):
        v = analyse("B", lines_b(drawn=False))["verdicts"]
        self.assertEqual(v[D.RULES["copies"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(kept=False))["verdicts"][D.RULES["kept"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(listing_ok=False))["verdicts"][D.RULES["listing"]]["verdict"], "refuted")
        self.assertEqual(analyse("B", lines_b(control_ok=False))["verdicts"][D.RULES["control"]]["verdict"], "refuted")

    def test_a_copy_is_found_by_its_placed_index(self):
        # CF6 part B: every copy printed a negative ID and the digits-only parse took it for not found
        self.assertEqual(analyze_cf6.found_id([("found", ["-16772168", "1.0", "2.0", "3.0"])]), 0xFF0013B8)
        v = analyse("B", lines_b(copy_index=0x01))["verdicts"]
        self.assertEqual(v[D.RULES["copies"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES["control"]]["judged"], 2)


if __name__ == "__main__":
    unittest.main()
