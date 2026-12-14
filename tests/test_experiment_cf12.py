# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF12 (docs/cf12.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs (the console's reads through the scratch global, the pick checks, the place gate). Synthetic
records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf12_design as D
import analyze_cf12
import harness_result
import run_experiment as harness
from experiment_core import validate_command

LOG = "osp_" + "1" * 32
RACE = 0x13000


def place(n):
    cells = [0x4001, 0x4002, 0x4003]
    refs = [dict(role=f"r{n}{k}", ref=0x6000 + 16 * n + k, base=0x7000 + 16 * n + k, kind="FURN", persistent=False,
                 cell=cells[n], kwda=[0x500 + 16 * n + k], keywords=[0x500 + 16 * n + k, 0x200], pos=[1.0, 2.0, 3.0])
            for k in range(2)]
    return dict(role=f"p{n + 1}", cell=cells[n], target=0x4100 + n, target_persistent=True,
                locations=[0x4200 + 16 * n + k for k in range(3 - (n == 2))], other_cell=cells[(n + 1) % 3],
                unrelated=0x4200 + 16 * ((n + 1) % 3), refs=refs)


def actor(n):
    return dict(role=f"a{n}", ref=0x8000 + n, base=0x8100 + n, race=RACE, kwda=[0x600 + n], race_kwda=[0x200],
                keywords=[0x200, 0x600 + n, 0x300], factions=[0x700 + n, 0x710], snam=[[0x700 + n, 0], [0x720, -1]],
                disabled=True)


INPUTS = dict(plugins={"Fallout4.esm": 0}, health="Health", health_av=0x2D4,
              scratch=dict(id=0x5000, edid="ScratchGlobal"),
              player=dict(ref=0x14, base=0x7, sex=0, race=RACE, kwda=[0x100], race_kwda=[0x200, 0x201],
                          other_base=0x8101, keywords=[0x201, 0x100, 0x300]),
              avs=[dict(role="v1", id=0x2001, edid="ValueOne", values=[13, 29]),
                   dict(role="v2", id=0x2002, edid="ValueTwo", values=[17, 41])],
              globals=[dict(role=f"g{k}", id=0x3000 + k, fltv=float(v)) for k, v in enumerate((25, 250, 16), 1)],
              places=[place(n) for n in range(3)], actors=[actor(n) for n in (1, 2, 3)])


def copy(**change):
    return dict(json.loads(json.dumps(INPUTS)), **change)


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf12", experiment=dict(name="cf12", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/15/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf12.analyse(tmp)


def lines(stuck=(), wrong=(), silent=(), away=(), keyword_wrong=(), base_wrong=()):
    """The predictions on the synthetic records. stuck: picks that did not take (the previous one still picked);
    wrong: (rule, n) the n-th console case of the rule reads the other value; silent: (rule, n) the console line did
    not run (the sentinel left); away: places the move did not reach; keyword_wrong / base_wrong: roles whose native
    keyword or base read differs."""
    _, reads = D.steps("A", INPUTS, LOG)
    out, seen = [], {}
    for r in reads:
        t, q = r["tag"], r["question"]
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if q == "cond":
            n = seen[r["rule"]] = seen.get(r["rule"], -1) + 1
            v = r["expect"]
            if r.get("pick") in stuck and r["rule"] == "fn72":
                v = 1 - v
            if (r["rule"], n) in wrong:
                v = 1 - v if v in (0, 1) else v + 1
            if (r["rule"], n) in silent:
                v = D.SENTINEL
            out.append(f"{t} global {float(v):.6f}")
        elif q == "global":
            out.append(f"{t} global {r['expect']:.6f}")
        elif q == "values":
            v = r["value"] or 0
            out.append(f"{t} values {v:.6f} {v:.6f} 1.000000")
        elif q == "ask":
            who = 0x14 if r["subject"] == "player" else next(a["ref"] for a in INPUTS["actors"] if a["role"] == r["subject"])
            e = r["expect"]
            if r["what"] == "cell":
                out.append(f"{t} ask {who} {0 if r['place'] in away else 1} 1234")
            elif r["what"] == "keyword":
                out.append(f"{t} ask {who} {1 - e if r['subject'] in keyword_wrong else e} 0")
            else:
                out.append(f"{t} ask {who} {e} 0")
        elif q == "ref":
            base = r["expect_base"] + (1 if r["subject"] in base_wrong else 0)
            out.append(f"{t} ref {r['expect_ref']} {base} 1234 0 1 1.0 2.0 3.0")
    return out


def verdicts(a):
    return {k: v["verdict"] for k, v in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("A", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        for c in cmds:
            validate_command(c)
        self.assertEqual([c for c in cmds if c.startswith("player.moveto ")],
                         [f"player.moveto {0x4100 + n:08x}" for n in range(3)])
        self.assertEqual([c for c in cmds if c.startswith("prid ")],
                         [f"prid {r['ref']:08x}" for r in D.picks(INPUTS)])
        self.assertFalse(any(c.startswith(("coc ", "setglobal", "enable", "disable", "kill", "placeatme")) for c in cmds))
        self.assertEqual(D.safety(st, "A", INPUTS), [])
        self.assertTrue(st[-1].get("quit"))
        # after each move: the load's wait, then a confirmed snapshot, before any probe call
        for k, step in enumerate(st):
            if any(c.startswith("player.moveto") for c in step.get("commands", [])):
                j = k + 1
                while "wait_ms" in st[j]:
                    j += 1
                self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), D.WAIT_AFTER_LOAD)
                self.assertEqual(st[j]["commands"], ["ospsnap"])
                self.assertEqual(st[j]["tag"][:6], "load-p")
        # every console read stands alone in its batch: the sentinel, the read, the probe's read of the global, a mark
        for s in st:
            c = s.get("commands", [])
            if any(x.startswith("set ") for x in c):
                self.assertEqual(len(c), 4)
                self.assertEqual(c[0], f"set ScratchGlobal to {D.SENTINEL}")
                self.assertIn('"osp_probe.GlobalValue"', c[2])
        n = {}
        for r in reads:
            if r["question"] == "cond":
                n[r["rule"]] = n.get(r["rule"], 0) + 1
        self.assertEqual(n, dict(fn74=3, fn72=2 + 2 * 9, fn560=3 + 9 + 12, fn14=4, fn71=6, fn67=6 + 12, fn359=11, fn70=4))
        self.assertEqual(sum(1 for r in reads if r["question"] == "ask" and r["rule"] == "keywords"), 3 + 9)

    def test_safety_refuses(self):
        def refused(c):
            return D.safety([dict(commands=[c])], "A", INPUTS)
        self.assertEqual(refused("set ScratchGlobal to getinfaction 00000710"), [])
        self.assertTrue(refused("set ScratchGlobal to getinfaction 00000711"))
        self.assertTrue(refused("set OtherGlobal to -7"))
        self.assertTrue(refused("set ScratchGlobal to 5"))
        self.assertTrue(refused("set ScratchGlobal to player.getinfaction 00000710"))
        self.assertTrue(refused("set ScratchGlobal to getdead"))
        self.assertTrue(refused("player.moveto 00006001"))
        self.assertTrue(refused("prid 00004100"))
        self.assertTrue(refused("player.setav ValueOne 14"))
        self.assertTrue(refused("player.setav Health 1"))
        self.assertTrue(refused("00008001.moveto player"))
        self.assertTrue(refused(f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "Fallout4.esm" 20480 1'))
        self.assertTrue(refused(f'cgf "osp_probe.Ask" "{LOG}" "k1" "ref" "Fallout4.esm" 32769 "kill" 0'))
        self.assertEqual(refused(f'cgf "osp_probe.Ask" "{LOG}" "k1" "ref" "Fallout4.esm" 32769 "faction" 1808'), [])

    def test_input_checks(self):
        def bad(inputs):
            with self.assertRaises(ValueError):
                D.steps("A", inputs, LOG)
        p = json.loads(json.dumps(INPUTS["places"])); p[0]["refs"][0]["keywords"] = [0x200, 0x200]
        bad(copy(places=p))
        p = json.loads(json.dumps(INPUTS["places"])); p[1]["refs"][1]["base"] = p[0]["refs"][0]["base"]
        bad(copy(places=p))
        p = json.loads(json.dumps(INPUTS["places"])); p[0]["unrelated"] = p[0]["locations"][1]
        bad(copy(places=p))
        p = json.loads(json.dumps(INPUTS["places"])); p[0]["refs"][0]["cell"] = 0x4002
        bad(copy(places=p))
        bad(copy(places=INPUTS["places"][:2]))
        bad(copy(globals=[dict(role="g1", id=0x3001, fltv=2.5)] + INPUTS["globals"][1:]))
        bad(copy(globals=[dict(role="g1", id=0x3001, fltv=250.0)] + INPUTS["globals"][1:]))
        bad(copy(avs=[dict(role="v1", id=0x2001, edid="ValueOne", values=[13, 13]), INPUTS["avs"][1]]))
        bad(copy(avs=[dict(role="v1", id=0x2001, edid="two words", values=[13, 29]), INPUTS["avs"][1]]))
        bad(copy(player=dict(INPUTS["player"], base=0x8)))
        bad(copy(actors=INPUTS["actors"][:1]))
        bad(copy(plugins={"Fallout4.esm": 0, "Other.esp": 9}))
        bad(copy(scratch=dict(id=0x5000, edid="two words")))

    def test_describe_uses_the_per_batch_cost(self):
        d = D.describe(INPUTS)["A"]
        st, _ = D.steps("A", INPUTS, LOG)
        batches = sum(1 for s in st if "commands" in s)
        self.assertEqual(d["batches"], batches)
        self.assertEqual(d["expected_seconds"], int(-(-(D.wait_seconds(st) + 8 * batches + 300) // 1)))
        self.assertGreater(D.describe(INPUTS, batch_cost=9)["A"]["expected_seconds"], d["expected_seconds"])


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf12.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf12", prepared=prepared, cf12_part="A", probe=pex, documents=tmp,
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
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf12", "A", D.design_digest()))
        self.assertEqual(e["snapshot_count"], 1 + 1 + 3)   # the harness's own, the start and the three loads
        self.assertIn("cf12", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan(inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan(prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        text = prereg.decode()
        self.assertIn(D.INPUTS_SHA256, text)
        self.assertIn(D.design_digest(), text)
        for rule in D.RULES.values():
            self.assertIn(rule, text)

    def test_the_command_line_takes_cf12(self):
        """The parser takes CF12 and its part: no "invalid choice" (a refusal after parsing also exits 2)."""
        import contextlib, io
        def said(argv):
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                try:
                    harness.main(argv)
                except SystemExit:
                    pass
            return err.getvalue() + out.getvalue()
        self.assertNotIn("invalid choice", said(["CF12", "--cf12-part", "A", "--dry-run"]))
        self.assertIn("invalid choice", said(["CF12", "--cf12-part", "B"]))


class AnalysisTests(unittest.TestCase):
    def test_all_confirm(self):
        a = analyse(lines())
        self.assertEqual(verdicts(a), {r: "confirmed" for r in D.RULES.values()})
        self.assertEqual(a["reported"]["picks"], {"verified": 9})
        self.assertEqual((a["reported"]["places_reached"], a["reported"]["places"]), (3, 3))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES["fn560"]]["judged"], 24)
        self.assertEqual(v[D.RULES["base"]]["judged"], 9)
        self.assertEqual(v[D.RULES["player_base"]]["judged"], 5)
        self.assertEqual(a["reported"]["natives"]["papyrus_fn71"], {"agrees": 6})

    def test_disagreements(self):
        a = analyse(lines(wrong=(("fn560", 0), ("fn560", 5), ("fn67", 3)), keyword_wrong=("a1", "a2"),
                          base_wrong=("r00",)))
        v = verdicts(a)
        self.assertEqual(v[D.RULES["fn560"]], "refuted")
        self.assertEqual(v[D.RULES["fn67"]], "inconclusive")
        self.assertEqual(v[D.RULES["keywords"]], "refuted")
        self.assertEqual(v[D.RULES["base"]], "inconclusive")
        self.assertEqual(v[D.RULES["fn74"]], "confirmed")
        self.assertEqual(a["verdicts"][D.RULES["fn67"]]["disagreeing"][0]["case"], "another cell")

    def test_a_pick_that_did_not_take_is_not_judged(self):
        a = analyse(lines(stuck=("a1", "a2", "a3")))
        v = a["verdicts"]
        self.assertEqual(a["reported"]["picks"], {"stuck": 3, "verified": 6})
        self.assertEqual(v[D.RULES["fn71"]]["judged"], 0)
        self.assertEqual(v[D.RULES["fn71"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES["fn72"]]["judged"], 2 + 12)
        self.assertEqual(v[D.RULES["fn72"]]["verdict"], "confirmed")

    def test_the_sentinel_left_and_a_place_not_reached(self):
        a = analyse(lines(silent=tuple(("fn74", k) for k in range(3)), away=("p1", "p2")))
        v = a["verdicts"]
        self.assertEqual(a["reported"]["sentinel_left"], {"fn74": 3})
        self.assertEqual(v[D.RULES["fn74"]]["verdict"], "inconclusive")
        self.assertEqual(a["reported"]["places_reached"], 1)
        self.assertEqual(v[D.RULES["fn359"]]["judged"], 3)
        self.assertEqual(v[D.RULES["fn359"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES["fn70"]]["judged"], 2)       # the last place's pair
        self.assertEqual(v[D.RULES["fn70"]]["verdict"], "confirmed")

    def test_the_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), lines())
            self.assertEqual(analyze_cf12.main([tmp]), 0)
            self.assertTrue((Path(tmp)/"analysis-cf12.json").is_file())


class SummaryTests(unittest.TestCase):
    def test_the_one_run_is_judged(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory) / "A"
            run.mkdir()
            write_run(run, lines())
            plan = json.loads((run / "plan.json").read_text())
            plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
            (run / "plan.json").write_text(json.dumps(plan))
            (run / "result.json").write_text(json.dumps(dict(success=True)))
            (run / "ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"),
                                                            f4se=dict(version="0.6.23"))))
            analyze_cf12.analyse(run)
            s = harness_result.build_cf12([run], "windows", "0123abc", "2026-12-15")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(s["verdicts"], {r: "confirmed" for r in D.RULES.values()})
            self.assertEqual(len(s["evidence_sha256"]), 5)
            with self.assertRaisesRegex(ValueError, "one run"):
                harness_result.build_cf12([run, run], "windows", "0123abc", "2026-12-15")
            (run / "result.json").write_text(json.dumps(dict(success=False)))
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result.build_cf12([run], "windows", "0123abc", "2026-12-15")


if __name__ == "__main__":
    unittest.main()
