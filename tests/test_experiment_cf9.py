# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF9 (docs/cf9.md): the design's commands and safety, the input checks, the plan's pins, and the analysis of
synthetic probe logs: part O on synthetic own-flag children in loaded and persistent places, part X on synthetic
aliases, globals and toggled enable parents. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf9_design as D
import analyze_cf9
import harness_result
import experiment_core
import run_experiment as harness

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1, "DLCCoast.esm": 3}


def ref(role, n, plugin="Fallout4.esm", **more):
    return dict(role=role, plugin=plugin, ref=0x5000 + n, pos=[100.0 * n, -50.0 * n, 8.5], **more)


def own():
    places = [dict(role="s0", coc=""), dict(role="s1", coc="PlaceOne"), dict(role="s2", coc="PlaceTwo")]
    parents = [ref("p1", 1, "DLCRobot.esm", place="s0", flag=1, persistent=1),
               ref("p2", 2, place="s0", flag=0, persistent=1),
               ref("p3", 3, place="s1", flag=0, persistent=1),
               ref("p4", 4, place="s2", flag=0, persistent=1)]
    kids = [("p1", 1, 1), ("p2", 0, 1), ("p2", 0, 1), ("p2", 0, 1), ("p3", 0, 0), ("p4", 0, 0)]
    children = []
    for k, (p, opp, pers) in enumerate(kids):
        plugin = parents[int(p[1]) - 1]["plugin"]
        children.append(ref(f"c{k + 1}", 20 + k, plugin, parent=p, opposite=opp, xesp_flags=opp | 0x80, own_flag=1,
                            persistent=pers, linked=0))
    return dict(places=places, parents=parents, children=children)


def x():
    parents = [ref(f"p{n}", 100 + n, "DLCCoast.esm" if n == 6 else "Fallout4.esm", flag=int(n <= 2), kind="STAT")
               for n in range(1, 7)]
    children, k = [], 0
    for p in parents:
        for j in range(3):
            k += 1
            opp = int(p["role"] == "p3" or (p["role"] == "p4" and j == 0))
            children.append(ref(f"x{k:02d}", 200 + k, p["plugin"], parent=p["role"], opposite=opp,
                                xesp_flags=opp, own_flag=0, kind="ACTI"))
    globs = [dict(role=f"g{n:02d}", plugin="DLCRobot.esm" if n == 3 else "Fallout4.esm", id=0x900 + n,
                  fltv=0.25 * n) for n in range(1, 15)]
    aliases = [dict(role=f"q{n:02d}", quest=0x700 + n, alias=n % 5, rule=1, predict=0x1000 + n, rows_or_count=1)
               for n in range(1, 23)]
    return dict(parents=parents, children=children, globals=globs, aliases=aliases)


INPUTS = dict(plugins=PLUGINS, health="Health", health_av=724, own=own(), x=x())


def copy(**change):
    return dict(json.loads(json.dumps(INPUTS)), **change)


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def write_run(folder, part, lines):
    steps, reads = D.steps(part, INPUTS, LOG)
    plan = dict(name="cf9", experiment=dict(name="cf9", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return analyze_cf9.analyse(tmp)


def lines(part, own_flag=False, sticky=(), alias_off=(), not_running=(), global_off=(), silent=()):
    """The engine's rules on the synthetic records; own_flag: a child keeps its own flag; sticky: children that
    keep their first state after a toggle; alias_off: aliases filled with another reference."""
    _, reads = D.steps(part, INPUTS, LOG)
    s = INPUTS["own"] if part == "O" else INPUTS["x"]
    par = {p["role"]: p for p in s["parents"]}
    rows = {r["role"]: r for r in s["parents"] + s["children"]}
    out = []
    for r in reads:
        t, q = r["tag"], r["question"]
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if q == "health":
            out.append(f"{t} values 4900 5000 0.98"); continue
        if r.get("role") in silent:
            continue
        if q == "alias":
            running = 0 if r["role"] in not_running else 1
            form = r["expect_ref"] + (1 if r["role"] in alias_off else 0)
            out.append(f"{t} aliasref {running} 10 {signed(form)} 4096 0 0 1 1.0 2.0 3.0"); continue
        if q == "setglobal":
            out.append(f"{t} setglobal {r['fltv']:.6f} {r['new']:.6f}"); continue
        if q == "global_after":
            out.append(f"{t} global {r['new'] + (1.0 if r['role'] in global_off else 0.0):.6f}"); continue
        row = rows[r["role"]]
        state_now = r.get("state")
        if q.endswith("parent"):
            disabled = row["flag"] if state_now is None else int(state_now == "disable")
        else:
            p = par[row["parent"]]
            first = 1 if own_flag else p["flag"] ^ row["opposite"]
            if state_now is None or r["role"] in sticky:
                disabled = first
            else:
                disabled = int(state_now == "disable") ^ row["opposite"]
        form = signed((PLUGINS[row["plugin"]] << 24) | row["ref"])
        x_, y_, z_ = row["pos"]
        out.append(f"{t} ref {form} 4096 0 {disabled} 1 {x_:.6f} {y_:.6f} {z_:.6f}")
    return out


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("O", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertIn("coc PlaceOne", cmds)
        self.assertIn(f"{(1 << 24) | 0x5001:08x}.disable", cmds)
        self.assertEqual(sum(1 for c in cmds if c.startswith("coc ")), 2)
        self.assertEqual(sum(1 for r in reads if r["question"] == "child"), 6)
        # version 2: after each load, the wait and then a confirmed snapshot, before any probe call
        for k, step in enumerate(st):
            if any(c.startswith("coc ") for c in step.get("commands", [])):
                j = k + 1
                while "wait_ms" in st[j]:
                    j += 1
                self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), 120000)
                self.assertEqual((st[j]["commands"], st[j]["tag"][:6]), (["ospsnap"], "load-s"))
                self.assertTrue(all(c.startswith("cgf") for c in st[j + 1]["commands"]))
        self.assertEqual([x["tag"] for x in st if "tag" in x], ["start", "load-s1", "load-s2"])
        st, reads = D.steps("X", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertFalse(any(c.startswith(("coc ", "player.")) for c in cmds))
        self.assertEqual(sum(1 for c in cmds if c.endswith(".enable")), 6)
        self.assertEqual(sum(1 for r in reads if r["question"] == "toggled_child"), 36)
        for part in D.PARTS:
            st, _ = D.steps(part, INPUTS, LOG)
            self.assertEqual(D.safety(st, part, INPUTS), [])
            self.assertEqual(st[-1]["commands"][-1] if "commands" in st[-1] else "qqq", "qqq")

    def test_safety_refuses(self):
        st, _ = D.steps("X", INPUTS, LOG)
        bad = [dict(commands=["00005999.disable"])]
        self.assertTrue(D.safety(bad, "X", INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc PlaceOne"])], "X", INPUTS))
        self.assertTrue(D.safety([dict(commands=["coc Elsewhere"])], "O", INPUTS))
        g = INPUTS["x"]["globals"][0]
        call = f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "{g["plugin"]}" {g["id"]} 99'
        self.assertTrue(D.safety([dict(commands=[call])], "X", INPUTS))
        call = f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "{g["plugin"]}" {g["id"]} {D.new_value(g)}'
        self.assertEqual(D.safety([dict(commands=[call])], "X", INPUTS), [])
        self.assertTrue(D.safety([dict(commands=[call])], "O", INPUTS))
        with self.assertRaises(ValueError):
            experiment_core.validate_command("player.disable")
        with self.assertRaises(ValueError):
            experiment_core.validate_command("00005001.disable 1")
        self.assertEqual(experiment_core.validate_command("00005001.enable"), "00005001.enable")

    def test_input_checks(self):
        def bad(part, inputs):
            with self.assertRaises(ValueError):
                D.steps(part, inputs, LOG)
        o = json.loads(json.dumps(INPUTS["own"])); o["children"][4]["persistent"] = 0; o["places"][2]["coc"] = ""
        bad("O", copy(own=o))
        o = json.loads(json.dumps(INPUTS["own"])); o["children"][1]["own_flag"] = 0
        bad("O", copy(own=o))
        o = json.loads(json.dumps(INPUTS["own"])); o["children"][0]["opposite"] = 0; o["children"][0]["xesp_flags"] = 0x80
        bad("O", copy(own=o))
        o = json.loads(json.dumps(INPUTS["own"])); o["children"] = o["children"][:5]
        bad("O", copy(own=o))
        bad("O", copy(health="bad name"))
        a = json.loads(json.dumps(INPUTS["x"])); a["globals"] = a["globals"][:11]
        bad("X", copy(x=a))
        a = json.loads(json.dumps(INPUTS["x"])); a["aliases"][0]["rule"] = 3
        bad("X", copy(x=a))
        a = json.loads(json.dumps(INPUTS["x"])); a["children"][0]["own_flag"] = 1
        bad("X", copy(x=a))
        bad("X", copy(plugins=dict(PLUGINS, **{"Other.esp": 9})))

    def test_describe(self):
        d = D.describe(INPUTS)
        self.assertEqual(set(d), set(D.PARTS))
        self.assertTrue(all(v["expected_minutes"] <= 45 for v in d.values()))


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf9.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf9", prepared=prepared, cf9_part=part, probe=pex, documents=tmp,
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
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf9", part, D.design_digest()))
        self.assertIn("cf9", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("O", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("X", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        for rule in list(D.RULES_O.values()) + list(D.RULES_X.values()):
            self.assertIn(rule, prereg.decode())


class PartOTests(unittest.TestCase):
    def test_the_chain_confirms(self):
        a = analyse("O", lines("O"))
        v = a["verdicts"][D.RULES_O["own"]]
        self.assertEqual((v["judged"], v["parents"], v["follow_own_flag"], v["verdict"]), (6, 4, 0, "confirmed"))
        rep = a["reported"]
        self.assertEqual(rep["after_toggles"]["disagree"], 0)
        self.assertEqual(rep["health"]["answered"], 2)
        self.assertEqual(rep["children"]["parents_as_record"], 6)

    def test_the_own_flag_refutes(self):
        v = analyse("O", lines("O", own_flag=True))["verdicts"][D.RULES_O["own"]]
        self.assertEqual((v["follow_own_flag"], v["verdict"]), (6, "refuted"))

    def test_too_few_judged(self):
        v = analyse("O", lines("O", silent=("c5", "c6")))["verdicts"][D.RULES_O["own"]]
        self.assertEqual((v["judged"], v["verdict"]), (4, "inconclusive"))


class PartXTests(unittest.TestCase):
    def test_all_three_confirm(self):
        a = analyse("X", lines("X"))
        self.assertEqual({k: v["verdict"] for k, v in a["verdicts"].items()},
                         {r: "confirmed" for r in D.RULES_X.values()})
        t = a["verdicts"][D.RULES_X["toggles"]]
        self.assertEqual((t["judged"], t["children"], t["separating"]), (36, 18, 18))
        g = a["verdicts"][D.RULES_X["globals"]]
        self.assertEqual((g["judged"], g["before_is_stored"]), (14, 14))
        self.assertEqual(a["reported"]["initial_children"]["chain_agree"], 18)

    def test_disagreements(self):
        v = analyse("X", lines("X", alias_off=("q01", "q02"), global_off=("g01",), sticky=("x01", "x02")))["verdicts"]
        self.assertEqual(v[D.RULES_X["alias"]]["verdict"], "refuted")
        self.assertEqual(v[D.RULES_X["globals"]]["verdict"], "inconclusive")
        self.assertEqual(v[D.RULES_X["toggles"]]["verdict"], "refuted")

    def test_not_running_is_not_judged(self):
        v = analyse("X", lines("X", not_running=("q01", "q02", "q03")))["verdicts"][D.RULES_X["alias"]]
        self.assertEqual((v["read"], v["running"], v["verdict"]), (22, 19, "inconclusive"))


class SummaryTests(unittest.TestCase):
    def test_each_part_is_judged_by_itself(self):
        with tempfile.TemporaryDirectory() as directory:
            runs = []
            for part in ("O", "X"):
                run = Path(directory) / part
                run.mkdir()
                write_run(run, part, lines(part))
                plan = json.loads((run / "plan.json").read_text())
                plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
                (run / "plan.json").write_text(json.dumps(plan))
                (run / "result.json").write_text(json.dumps(dict(success=True)))
                (run / "ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"),
                                                                f4se=dict(version="0.6.23"))))
                analyze_cf9.analyse(run)
                runs.append(run)
            s = harness_result.build_cf9(runs, "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(sorted(s["models"]), ["O", "X"])
            self.assertEqual(s["verdicts"][D.RULES_O["own"]], "confirmed")
            self.assertEqual(len(s["evidence_sha256"]), 10)
            with self.assertRaisesRegex(ValueError, "two runs"):
                harness_result.build_cf9([runs[0], runs[0]], "windows", "0123abc", "2026-12-13")


if __name__ == "__main__":
    unittest.main()
