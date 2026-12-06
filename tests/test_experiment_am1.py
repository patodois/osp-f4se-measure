# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM1 (docs/am1.md): the design's commands and their closed patterns, the
private input's checks, the plan, the tests and the analysis of synthetic
logs. Synthetic records only."""
from collections import Counter
from fractions import Fraction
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
import am1_design
import analyze_am1
import analyze_it1
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def lst(i, entries, **more):
    out = dict(id=0x400 + i, lvld=0, lvlm=0, lvlf=1, lvlg=None, llkc=0, lvsg=[], onam=0, entries=entries)
    out.update(more)
    return out


def e(item=None, count=1, b10=0, level=1, lst_=None):
    out = dict(level=level, count=count, b10=b10)
    out.update(dict(item=item) if item else dict(list=lst_))
    return out


ITEMS = dict(w1=dict(id=0x811, type="WEAP", lnam="la1", dnam_ammo="a1"),
             w2=dict(id=0x812, type="WEAP", lnam="la2", dnam_ammo="a1"),  # its LNAM gives a2, its DNAM names a1
             w3=dict(id=0x813, type="WEAP", lnam=None, dnam_ammo="a1"),
             a1=dict(id=0x821, type="AMMO"), a2=dict(id=0x822, type="AMMO"),
             m1=dict(id=0x831, type="MISC"), m2=dict(id=0x832, type="MISC"), m3=dict(id=0x833, type="MISC"))
LISTS = dict(
    la1=lst(1, [e("a1", c) for c in (5, 6, 7, 8, 9)]),
    la2=lst(2, [e("a2", c) for c in (1, 2, 3)]),
    lw1=lst(3, [e("w1")]),
    lc=lst(4, [e(m, b10=50) for m in ("m1", "m2", "m3")], lvlf=4, lvlm=2),
    lhalf=lst(5, [e("m1")], lvld=50),
    lc2=lst(6, [e(lst_="lhalf"), e("m2"), e("m3")], lvlf=4, lvlm=1),
    lg=lst(7, [e("m1")], lvld=100, lvlg=dict(id=0x951, record_value=100.0, constant=False)),
    lgc=lst(8, [e("m2")], lvld=80, lvlg=dict(id=0x952, record_value=95.0, constant=True)))
INPUTS = dict(
    plugin="Fallout4.esm", holder=0x801, items=ITEMS, lists=LISTS,
    actors=dict(act1=dict(id=0x901)), containers=dict(cont1=dict(id=0x911)),
    ammo_cases=[dict(role="direct_1", kind="direct", weapon="w1", part="AP", expect="k=1"),
                dict(role="direct_2", kind="direct", weapon="w2", part="A", expect="k=1"),
                dict(role="direct_3", kind="direct", weapon="w3", part="A", expect="k=0"),
                dict(role="direct_4", kind="direct", weapon="w1", count=2, part="A"),
                dict(role="listed_1", kind="listed", weapon="w1", list="lw1", part="A", expect="k=2"),
                dict(role="give_1", kind="give_player", weapon="w1", part="AP"),
                dict(role="give_2", kind="give_actor", weapon="w1", actor="act1", part="A"),
                dict(role="start_1", kind="start_actor", weapon="w1", actor="act1", part="AP"),
                dict(role="start_2", kind="start_container", weapon="w1", container="cont1", part="A")],
    lvlm_cases=[dict(role="lvlm_1", list="lc"), dict(role="lvlm_2", list="lc2")],
    global_cases=[dict(role="global_probe", route="probe", edid="TestGlobal", record_value=100.0, constant=False,
                       values=[0, 50], lists=["lg"], draw_at_record=True, **{"global": 0x951}),
                  dict(role="global_console", route="console", edid="TestConst", record_value=95.0, constant=True,
                       values=[0], lists=["lgc"], draw_at_record=False, **{"global": 0x952})])


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in am1_design.PARTS:
            steps, reads = am1_design.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
                    if c.startswith("cgf "):
                        # No probe call has more than 8 arguments after the log name (IT1: 10 never ran).
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            # A call or a console set that changes the game is alone in its batch (with its mark), and a read
            # never shares a batch with the change it measures.
            for s in steps:
                cs = [c for c in s.get("commands", []) if '"osp_probe.Mark"' not in c]
                changers = [c for c in cs if re.search(r'"osp_probe\.(Draws|Spawns|GiveRead|PlacedMany|SetGlobal)"', c)
                            or c.startswith("set ")]
                if changers:
                    self.assertEqual(len(cs), 1, s)

    def test_parts(self):
        steps, reads = am1_design.steps("A", INPUTS, LOG)
        ammo = [(r["case"], r["function"], r["draws"]) for r in reads if r["question"] == "ammo"]
        self.assertEqual(ammo, [("direct_1", "Draws", 200), ("direct_2", "Draws", 200), ("direct_3", "Draws", 200),
                                ("direct_4", "Draws", 200), ("listed_1", "Draws", 200), ("give_1", "GiveRead", 40),
                                ("give_2", "GiveRead", 40), ("start_1", "PlacedMany", 40),
                                ("start_2", "Spawns", 100)])
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertIn(f'cgf "osp_probe.Draws" "{LOG}" "k1" "Fallout4.esm" {0x801} {0x811} 1 200', commands)
        self.assertIn(f'cgf "osp_probe.Draws" "{LOG}" "k4" "Fallout4.esm" {0x801} {0x811} 2 200', commands)
        self.assertIn(f'cgf "osp_probe.GiveRead" "{LOG}" "k6" "Fallout4.esm" 0 {0x811} 1 40', commands)
        self.assertIn(f'cgf "osp_probe.GiveRead" "{LOG}" "k7" "Fallout4.esm" {0x901} {0x811} 1 40', commands)
        self.assertIn(f'cgf "osp_probe.PlacedMany" "{LOG}" "k8" "Fallout4.esm" {0x901} 40', commands)
        self.assertFalse([c for c in commands if c.startswith("set ")])
        steps, reads = am1_design.steps("B", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual([(r["question"], r.get("phase") or r.get("value")) for r in reads
                          if r.get("case", "").startswith("global")],
                         [("global", "start"), ("global", "start"), ("global_draws", None), ("change", 0),
                          ("global", "set 0"), ("global_draws", 0), ("global", "after 0"), ("change", 50),
                          ("global", "set 50"), ("global_draws", 50), ("global", "after 50"), ("global", "set 0"),
                          ("global_draws", 0), ("global", "after 0")])
        self.assertIn("set TestConst to 0", commands)
        self.assertIn(f'cgf "osp_probe.SetGlobal" "{LOG}" "k6" "Fallout4.esm" {0x951} 0', commands)
        # The console's set is followed by a wait, then the read-back in a batch of its own.
        i = next(n for n, s in enumerate(steps) if "set TestConst to 0" in s.get("commands", []))
        self.assertEqual(steps[i + 1].get("wait_ms"), am1_design.WAIT_AFTER_CHANGE)
        self.assertIn('"osp_probe.GlobalValue"', steps[i + 2]["commands"][0])
        self.assertEqual([r["draws"] for r in reads if r["question"] == "lvlm"], [200, 200])
        steps, reads = am1_design.steps("P", INPUTS, LOG)
        self.assertEqual([(r["case"], r["draws"]) for r in reads if r.get("draws")],
                         [("direct_1", 10), ("give_1", 5), ("start_1", 3), ("lvlm_1", 20), ("global_probe", 10),
                          ("global_console", 10)])
        d = am1_design.describe(INPUTS)
        self.assertEqual(set(d), {"P", "A", "B"})
        self.assertEqual(len(am1_design.design_digest()), 64)

    def test_refusals(self):
        def bad(change, part="A"):
            data = json.loads(json.dumps(INPUTS))
            change(data)
            with self.assertRaises(ValueError):
                am1_design.steps(part, data, LOG)
        bad(lambda d: d.update(plugin="other.esm"))
        bad(lambda d: d["items"]["w1"].update(lnam="nothing"))
        bad(lambda d: d["ammo_cases"][0].update(weapon="nothing"))
        bad(lambda d: d["ammo_cases"][0].update(kind="other"))
        bad(lambda d: d["ammo_cases"][0].update(count=3))
        bad(lambda d: d["ammo_cases"][6].update(actor="nobody"))
        bad(lambda d: d["global_cases"][1].update(edid="bad name"), "B")
        bad(lambda d: d["global_cases"][0].update(values=[101]), "B")
        bad(lambda d: d["lists"]["lc"]["entries"].append(dict(level=1, count=1, b10=0)), "B")
        with self.assertRaises(ValueError):
            am1_design.steps("C", INPUTS, LOG)
        for good in (f'cgf "osp_probe.GiveRead" "{LOG}" "k1" "Fallout4.esm" 0 5 1 40',
                     f'cgf "osp_probe.PlacedMany" "{LOG}" "k1" "Fallout4.esm" 5 40'):
            core.validate_command(good)
        for bad_command in (f'cgf "osp_probe.GiveRead" "{LOG}" "k1" "Fallout4.esm" 0 5 1',
                            f'cgf "osp_probe.PlacedMany" "{LOG}" "k1" "Fallout4.esm" 5 40 1'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class ModelTests(unittest.TestCase):
    def test_ammo_models(self):
        m = analyze_am1.ammo_models(INPUTS, INPUTS["ammo_cases"][0])
        self.assertEqual(set(m), {"k=0", "k=1", "k=2", "k=3", "k=4", "k=1 doubled"})
        self.assertEqual(m["k=1"][(("a1", 7),)], Fraction(1, 5))
        self.assertEqual(m["k=2"][(("a1", 10),)], Fraction(1, 25))
        self.assertEqual(m["k=1 doubled"][(("a1", 14),)], Fraction(1, 5))
        m = analyze_am1.ammo_models(INPUTS, INPUTS["ammo_cases"][1])
        self.assertIn("k=1, DNAM kind", m)
        self.assertEqual(m["k=1, DNAM kind"][(("a1", 2),)], Fraction(1, 3))
        self.assertEqual(analyze_am1.ammo_models(INPUTS, INPUTS["ammo_cases"][2]), {"k=0": analyze_it1.EMPTY})

    def test_lvlm_variants(self):
        def give(lst_, lvlm):
            return analyze_am1.Lists(INPUTS, dict(b10="chance_none_to_100", lvlg="replaces", lvlm=lvlm), 1,
                                     {}).give(lst_, 1)
        # Three entries each giving with 1/2, M = 2.
        d = give("lc", "first_gave")
        self.assertEqual(d[(("m1", 1), ("m2", 1))], Fraction(1, 4))
        self.assertEqual(d[(("m1", 1), ("m3", 1))], Fraction(1, 8))
        self.assertEqual(d[()], Fraction(1, 8))
        # A nested list that gives nothing half the time, M = 1: the first that gave, or the first that passed.
        self.assertEqual(give("lc2", "first_gave"), {(("m1", 1),): Fraction(1, 2), (("m2", 1),): Fraction(1, 2)})
        self.assertEqual(give("lc2", "first_passed"), {(("m1", 1),): Fraction(1, 2), (): Fraction(1, 2)})
        g = analyze_am1.Lists(INPUTS, dict(b10="chance_none_to_100", lvlg="record", lvlm="ignored"), 1,
                              {0x951: 0.0}).give("lg", 1)
        self.assertEqual(g, {(): Fraction(1)})

    def test_models_after_the_runs(self):
        # first_forms: M caps distinct forms; a nested entry of count N is N rounds, copies of a held form still join.
        inputs = json.loads(json.dumps(INPUTS))
        inputs["lists"]["pick"] = lst(9, [e("m2"), e("m3")])
        inputs["lists"]["lf"] = lst(10, [e("m1"), e(lst_="pick", count=2), e("m3")], lvlf=4, lvlm=2)
        d = analyze_am1.Lists(inputs, dict(b10="chance_none_to_100", lvlg="replaces", lvlm="first_forms"), 1,
                              {}).give("lf", 1)
        self.assertEqual(d, {(("m1", 1), ("m2", 1)): Fraction(1, 4), (("m1", 1), ("m3", 1)): Fraction(1, 4),
                             (("m1", 1), ("m2", 2)): Fraction(1, 4), (("m1", 1), ("m3", 2)): Fraction(1, 4)})
        g = analyze_am1.Lists(INPUTS, dict(b10="chance_none_to_100", lvlg="replaces", lvlm="first_forms"), 1,
                              {}).give("lc", 1)
        f = analyze_am1.Lists(INPUTS, dict(b10="chance_none_to_100", lvlg="replaces", lvlm="first_gave"), 1,
                              {}).give("lc", 1)
        self.assertEqual(g, f)  # single-form entries: the same as first_gave
        larger = analyze_am1.larger_of_two(INPUTS, INPUTS["ammo_cases"][0])
        self.assertEqual(larger[(("a1", 9),)], Fraction(9, 25))
        self.assertEqual(larger[(("a1", 5),)], Fraction(1, 25))
        self.assertIsNone(analyze_am1.larger_of_two(INPUTS, INPUTS["ammo_cases"][2]))

    def test_ordered_goodness(self):
        # A sum of many uniform draws: IT1's pooling makes one bin; the ordered bins see the shift.
        one = {((("a1", c),)): Fraction(1, 5) for c in (3, 4, 5, 6, 7)}
        k3, k4 = analyze_am1.times(one, 30), analyze_am1.times(one, 40)
        import random
        sample = analyze_am1._sample(k3, 40, random.Random(4))
        self.assertTrue(analyze_it1.goodness(sample, k4)[0])  # IT1's pooling: one bin, no test
        self.assertTrue(analyze_am1.ordered_goodness(sample, k3)[0])
        ok, p, reason = analyze_am1.ordered_goodness(sample, k4)
        self.assertFalse(ok)
        self.assertIn("count order", reason)
        self.assertFalse(analyze_am1.ordered_goodness(Counter({(("a2", 5),): 40}), k3)[0])  # impossible kind
        pw = analyze_am1.power({"k=1": one, "k=2": analyze_am1.times(one, 2)}, 40, sims=10,
                               test=analyze_am1.ordered_goodness)
        self.assertEqual(pw[("k=1", "k=2")], 1.0)


class PlanTests(unittest.TestCase):
    def plan(self, part):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"am1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="am1", prepared=prepared, am1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("B")
        e_ = plan["experiment"]
        self.assertEqual((e_["name"], e_["part"], e_["design_sha256"]), ("am1", "B", am1_design.design_digest()))
        self.assertEqual(e_["probe"]["log"], "osp_" + plan["token"])
        self.assertIn("am1", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["C1", "--am1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["AM1", "--dry-run"])  # no --probe


def write_run(folder, part, lines):
    steps, reads = am1_design.steps(part, INPUTS, LOG)
    plan = dict(name="am1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="am1", part=part, design_version=am1_design.VERSION,
                                design_sha256=am1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/06/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def inv(*pairs):
    return " ".join([str(len(pairs))] + [f"{f} {c}" for f, c in pairs])


def ammo_lines(r):
    """A game where a gift or a start brings one draw of LNAM, a listed weapon two."""
    t, n, case = r["tag"], r["draws"], r["case"]
    a1, w1 = 0x821, 0x811
    out = []
    if case in ("direct_1", "direct_2", "direct_3", "direct_4", "listed_1", "start_2"):
        out.append(f"{t} drawstart 1 1.0 -1")
        for k in range(n):
            if case == "direct_2":
                held = [(0x812, 1), (0x822, 1 + k % 3)]
            elif case == "direct_3":
                held = [(0x813, 1)]
            elif case == "direct_4":
                held = [(w1, 2), (a1, 10 + k % 5 + (k // 5) % 5)]
            elif case == "listed_1":
                held = [(w1, 1), (a1, 10 + k % 5 + (k // 5) % 5)]
            else:
                held = [(w1, 1), (a1, 5 + k % 5), (0x999, 3)]  # a form the input does not name
            out.append(f"{t} draw {k} 0 10 {inv(*held)}")
        out.append(f"{t} drawend {n} 1 50.0 -1")
    elif case in ("give_1", "give_2"):
        start = [(a1, 3), (0x831, 1)] if case == "give_1" else []
        out.append(f"{t} gstart 1 1.0 {inv(*start)}")
        for k in range(n):
            held = [(0x831, 1)] if case == "give_1" else []
            out.append(f"{t} give {k} {inv(*(held + [(w1, 1), (a1, (3 if case == 'give_1' else 0) + 5 + k % 5)]))}")
        out.append(f"{t} gend {n} 1 51.0")
    elif case == "start_1":
        out.append(f"{t} pstart 1 1.0")
        for k in range(n):
            out.append(f"{t} pnow {k} -1")
            out.append(f"{t} pdraw {k} 3 {inv((w1, 1), (a1, 5 + k % 5))}")
        out.append(f"{t} pend {n} 1 52.0")
    return out


def global_lines(r, state):
    t = r["tag"]
    if r["question"] == "change":
        state[r["case"]] = r["value"]
        return [f"{t} setglobal 0 {r['value']}"]
    if r["question"] == "global":
        if r["case"] == "global_console" and r["phase"].startswith("set "):
            state["global_console"] = int(r["phase"].split()[1])
        g = next(x for x in INPUTS["global_cases"] if x["role"] == r["case"])
        return [f"{t} global {float(state.get(r['case'], g['record_value'])):.6f}"]
    return []


def list_lines(r, state):
    """A game with `first_gave` and the global's value at run time as the list's chance of nothing."""
    t, n = r["tag"], r["draws"]
    out = [f"{t} drawstart 1 1.0 -1"]
    for k in range(n):
        if r["list"] == "lc":
            given = [0x831 + j for j in range(3) if (k >> j) & 1][:2]
        elif r["list"] == "lc2":
            given = [0x831 if k % 2 else 0x832]
        else:
            role = r["case"]
            g = next(x for x in INPUTS["global_cases"] if x["role"] == role)
            none = state.get(role, g["record_value"])
            item = 0x831 if r["list"] == "lg" else 0x832
            given = [item] if (k % 100) >= none else []
        out.append(f"{t} draw {k} -1 1 {inv(*[(f, 1) for f in given])}")
    out.append(f"{t} drawend {n} 1 50.0 -1")
    return out


def lines_for(part):
    steps, reads = am1_design.steps(part, INPUTS, LOG)
    state, lines = {}, []
    for r in reads:
        if r["question"] == "where":
            lines.append(f"{r['tag']} player 1 2 3 0 0 0 1")
        elif r["question"] == "ammo":
            lines += ammo_lines(r)
        elif r["question"] in ("change", "global"):
            lines += global_lines(r, state)
        else:
            lines += list_lines(r, state)
    return lines


class AnalysisTests(unittest.TestCase):
    def test_part_a(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, "A", lines_for("A"))
            a = analyze_am1.analyse(tmp)
            self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
            rows = {r["case"]: r for r in a["ammo"]}
            self.assertEqual(rows["direct_1"]["verdict"], "confirmed")
            self.assertEqual(rows["direct_1"]["unknown_forms"], 200)
            self.assertEqual(rows["direct_2"]["consistent"], ["k=1"])  # not the DNAM kind
            self.assertEqual(rows["direct_3"]["verdict"], "confirmed")
            self.assertEqual(rows["direct_4"]["verdict"], "decided")
            self.assertEqual(rows["direct_4"]["consistent"], ["k=2"])
            self.assertEqual(rows["listed_1"]["verdict"], "confirmed")
            self.assertEqual(rows["give_1"]["consistent"], ["k=1"])  # less the start counts
            self.assertEqual(rows["give_2"]["consistent"], ["k=1"])
            self.assertEqual(rows["start_1"]["consistent"], ["k=1"])
            self.assertEqual(rows["start_1"]["at_once"], dict(reads=40, with_ammo=0, same_as_one_second_later=0))
            self.assertEqual(rows["start_2"]["with_weapon"], 100)
            claims = {k: v["verdict"] for k, v in a["ammo_claims"].items()}
            self.assertEqual(claims["direct gift to a container: one draw of LNAM"], "confirmed")
            self.assertEqual(claims["weapon without LNAM: no ammunition"], "confirmed")
            self.assertEqual(claims["weapon from a list: two draws of LNAM"], "confirmed")
            self.assertEqual(claims["open cases (gift of 2, player, actor, starts)"], "inconclusive")
            self.assertTrue((tmp/"analysis-am1.json").is_file())

    def test_part_b(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, "B", lines_for("B"))
            a = analyze_am1.analyse(tmp)
            self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
            claims = a["list_claims"]
            self.assertEqual(claims["lvlm first_gave"]["verdict"], "confirmed", claims)
            self.assertEqual(claims["lvlg runtime value replaces LVLD"]["verdict"], "confirmed", claims)
            g = [r for r in a["lists"] if r["question"] == "global_draws"]
            self.assertEqual([(r["case"], r["read_back"], r.get("changed")) for r in g],
                             [("global_probe", 100.0, False), ("global_probe", 0.0, True),
                              ("global_probe", 50.0, True), ("global_console", 0.0, True)])
            self.assertEqual(a["globals"]["global_console"], [dict(phase="start", value=95.0),
                                                             dict(phase="set 0", value=0.0),
                                                             dict(phase="after 0", value=0.0)])

    def test_set_not_taken_and_missing_holder(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = am1_design.steps("B", INPUTS, LOG)
            lines = []
            for line in lines_for("B"):
                # The console's set never took: the read-back keeps the record value.
                tag = line.split()[0]
                r = next(x for x in reads if x["tag"] == tag)
                if r.get("case") == "global_console" and r["question"] == "global":
                    line = f"{tag} global 95.000000"
                lines.append(line)
            write_run(tmp, "B", lines)
            a = analyze_am1.analyse(tmp)
            g = [r for r in a["lists"] if r["case"] == "global_console"]
            self.assertEqual((g[0]["read_back"], g[0]["changed"]), (95.0, False))
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            steps, reads = am1_design.steps("A", INPUTS, LOG)
            give = next(r["tag"] for r in reads if r.get("case") == "give_2")
            lines = [l for l in lines_for("A") if not l.startswith(give + " ")] + [f"{give} gstart over 300"]
            write_run(tmp, "A", lines)
            rows = {r["case"]: r for r in analyze_am1.analyse(tmp)["ammo"]}
            self.assertEqual(rows["give_2"]["verdict"], "no answer")
            self.assertIn("256", rows["give_2"]["reason"])


    def test_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            for part in ("A", "B"):
                run = Path(tmp)/part; run.mkdir()
                write_run(run, part, lines_for(part))
                analyze_am1.analyse(run)
                runs.append(run)
            data = harness_result.build_am1(runs, "windows", "0123abc", "2026-12-06")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["verdicts"]["weapon from a list: two draws of LNAM"], "confirmed")
            self.assertEqual(data["verdicts"]["lvlm first_gave"], "confirmed")
            self.assertEqual(data["verdicts"]["ammo direct_4"], "decided")
            self.assertTrue(data["accepted_measurement"])
            self.assertNotIn(str(0x811), json.dumps(data))
            self.assertIn("k=2", data["models"]["A"]["ammo"][3]["models"])
            with self.assertRaises(ValueError):
                harness_result.build_am1(runs[:1] * 2, "windows", "0123abc", "2026-12-06")


if __name__ == "__main__":
    unittest.main()
