# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM2 (docs/am2.md): the design's commands, its safety check, the private input's checks, the list variants fixed
before the runs, the plan, the harness's stop at an unasked load, and the analysis of synthetic logs. Synthetic
records only."""
from collections import Counter
from fractions import Fraction
import json
from pathlib import Path
import random
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import am2_design
import am2_lists
import analyze_am2
import run_experiment as harness
from snapshot_index import SnapshotIndex

LOG = "osp_" + "0123456789abcdef" * 2
DLC = "DLCworkshop01.esm"


def lst(i, entries, plugin="Fallout4.esm", **more):
    out = dict(id=0x400 + i, plugin=plugin, lvld=0, lvlm=0, lvlf=3, lvlg=None, llkc=0, lvsg=[], onam=0,
               entries=entries)
    out.update(more)
    return out


def e(item=None, count=1, b10=0, level=1, lst_=None):
    out = dict(level=level, count=count, b10=b10)
    out.update(dict(item=item) if item else dict(list=lst_))
    return out


def actor(i, plugin="Fallout4.esm", **more):
    out = dict(id=0x900 + i, plugin=plugin, aggression=0, enemy_to_player=False, script=False, template_flags=0)
    out.update(more)
    return out


ITEMS = dict(
    wt=dict(id=0x811, plugin=DLC, type="WEAP", lnam="lone", templated=True),      # templated, use-all list
    wu=dict(id=0x812, plugin=DLC, type="WEAP", lnam="lone", templated=False),     # untemplated, the same list
    w3=dict(id=0x813, type="WEAP", lnam="l59", templated=False),                  # untemplated, flags 3
    wl=dict(id=0x814, type="WEAP", lnam="l37", templated=True),
    wm=dict(id=0x815, type="WEAP", templated=True),                               # melee, no list
    ad=dict(id=0x821, plugin=DLC, type="AMMO"), a1=dict(id=0x822, type="AMMO"), a2=dict(id=0x823, type="AMMO"),
    m1=dict(id=0x831, type="MISC"), m2=dict(id=0x832, type="MISC"), m3=dict(id=0x833, type="MISC"),
    m4=dict(id=0x834, type="MISC"))
LISTS = dict(
    lone=lst(1, [e("ad")], plugin=DLC, lvlf=4),
    l59=lst(2, [e("a1", c) for c in (5, 6, 7, 8, 9)]),
    l37=lst(3, [e("a2", c) for c in (3, 4, 5, 6, 7)]),
    lw3=lst(4, [e("wl")]),
    lw0=lst(5, [e("wl")], lvlf=0),
    pick=lst(6, [e("m2"), e("m3"), e("m4")]),
    # M 2: one item with a chance, then a nested pick-one list of count 3 (C1's and AM1's shape).
    lf=lst(7, [e("m1", b10=50), e(lst_="pick", count=3)], lvlf=4, lvlm=2),
    # M 2, single forms with chances; the last shares a form with the first (the engine's scope).
    ls=lst(8, [e("m1", b10=50), e("m2", b10=50), e("m3", b10=50), e("m1")], lvlf=4, lvlm=2),
    # M 2: a nested entry before the last shares a form with an earlier entry.
    lsh=lst(9, [e("m2", b10=50), e(lst_="pick", b10=30), e("m1"), e("m4")], lvlf=4, lvlm=2))
INPUTS = dict(
    plugins={"Fallout4.esm": 0, DLC: 1}, holders={"Fallout4.esm": 0x801, DLC: 0x802}, items=ITEMS, lists=LISTS,
    actors=dict(act1=actor(1), act2=actor(2, plugin=DLC)),
    ammo_cases=[dict(role="direct_tu", kind="direct", weapon="wt", group="templated_use_all", part="AP"),
                dict(role="direct_uu", kind="direct", weapon="wu", group="untemplated_use_all", part="A",
                     expect="k=0"),
                dict(role="direct_u3", kind="direct", weapon="w3", group="untemplated_flags3", part="AP"),
                dict(role="listed_f3_2", kind="listed", weapon="wl", list="lw3", count=2, group="list_count",
                     part="A", expect="k=4"),
                dict(role="listed_f0_2", kind="listed", weapon="wl", list="lw0", count=2, group="list_count",
                     part="AP", expect="k=4"),
                dict(role="own_1", kind="start_actor", weapon="w3", actor="act1", group="actor_own", part="AP"),
                dict(role="own_2", kind="start_actor", weapon="wl", actor="act2", group="actor_own", part="A"),
                dict(role="give_it1", kind="give_player", weapon="wm", group="it1_melee", part="AP", expect="k=0")],
    lvlm_cases=[dict(role="lvlm_1", list="lf", part="PB", scope=False),
                dict(role="lvlm_2", list="ls", part="B", scope=True),
                dict(role="lvlm_3", list="lsh", part="B", scope=False)])


def give(inputs, role, lvlm):
    return am2_lists.Lists2(inputs, dict(b10="chance_none_to_100", lvlg="replaces", lvlm=lvlm), 1, {}).give(role, 1)


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in am2_design.PARTS:
            steps, reads = am2_design.steps(part, INPUTS, LOG)
            for s in steps:
                for c in s.get("commands", []):
                    core.validate_command(c)
                    if c.startswith("cgf "):
                        self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 3, 8, c)
                cs = [c for c in s.get("commands", []) if '"osp_probe.Mark"' not in c]
                if any(re.search(r'"osp_probe\.(Draws|GiveRead|PlacedMany)"', c) for c in cs):
                    self.assertEqual(len(cs), 1, s)  # a change alone in its batch
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertEqual(am2_design.safety(steps, INPUTS), [])

    def test_parts(self):
        steps, reads = am2_design.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        # A record of a DLC is drawn into the empty container of that DLC, by plugin and ID within it.
        self.assertIn(f'cgf "osp_probe.Draws" "{LOG}" "k1" "{DLC}" {0x802} {0x811} 1 200', commands)
        self.assertIn(f'cgf "osp_probe.Draws" "{LOG}" "k4" "Fallout4.esm" {0x801} {0x404} 2 200', commands)
        self.assertIn(f'cgf "osp_probe.PlacedMany" "{LOG}" "k7" "{DLC}" {0x902} 100', commands)
        self.assertIn(f'cgf "osp_probe.GiveRead" "{LOG}" "k8" "Fallout4.esm" 0 {0x815} 1 40', commands)
        self.assertEqual([(r["case"], r["draws"]) for r in reads if r.get("draws")],
                         [("direct_tu", 200), ("direct_uu", 200), ("direct_u3", 200), ("listed_f3_2", 200),
                          ("listed_f0_2", 200), ("own_1", 100), ("own_2", 100), ("give_it1", 40)])
        steps, reads = am2_design.steps("P", INPUTS, LOG)
        self.assertEqual([(r["case"], r["draws"]) for r in reads if r.get("draws")],
                         [("direct_tu", 10), ("direct_u3", 10), ("listed_f0_2", 10), ("own_1", 3), ("give_it1", 5),
                          ("lvlm_1", 20)])
        steps, reads = am2_design.steps("B", INPUTS, LOG)
        self.assertEqual([r["case"] for r in reads if r["question"] == "lvlm"], ["lvlm_1", "lvlm_2", "lvlm_3"])
        self.assertEqual(set(am2_design.describe(INPUTS)), {"P", "A", "B"})
        self.assertEqual(len(am2_design.design_digest()), 64)

    def test_safety_refuses_what_could_harm(self):
        def refused(change):
            data = json.loads(json.dumps(INPUTS))
            change(data)
            with self.assertRaises(ValueError) as cm:
                am2_design.steps("A", data, LOG)
            return str(cm.exception)
        self.assertIn("unaggressive", refused(lambda d: d["actors"]["act1"].update(aggression=1)))
        self.assertIn("hostile", refused(lambda d: d["actors"]["act1"].update(enemy_to_player=True)))
        self.assertIn("script", refused(lambda d: d["actors"]["act2"].update(script=True)))
        self.assertIn("template", refused(lambda d: d["actors"]["act2"].update(template_flags=0x100)))
        self.assertIn("declares", refused(lambda d: d["actors"]["act1"].pop("aggression")))
        steps, _ = am2_design.steps("A", INPUTS, LOG)
        for bad in ("player.kill", "player.setav health 1", "player.placeatme 12345 1", "coc testcell",
                    f'cgf "osp_probe.GiveRead" "{LOG}" "k9" "Fallout4.esm" {0x901} {0x815} 1 40',
                    f'cgf "osp_probe.PlacedMany" "{LOG}" "k9" "Fallout4.esm" {0x901} 101',
                    f'cgf "osp_probe.PlacedMany" "{LOG}" "k9" "Fallout4.esm" {0x999} 3',
                    f'cgf "osp_probe.HitsAv" "{LOG}" "k9" 1 2 3'):
            self.assertTrue(am2_design.safety(steps + [dict(commands=[bad])], INPUTS), bad)

    def test_input_refusals(self):
        def bad(change, part="A"):
            data = json.loads(json.dumps(INPUTS))
            change(data)
            with self.assertRaises(ValueError):
                am2_design.steps(part, data, LOG)
        bad(lambda d: d["plugins"].update({"Fallout4.esm": 3}))
        bad(lambda d: d["items"]["wt"].update(plugin="Other.esm"))
        bad(lambda d: d["holders"].pop(DLC))
        bad(lambda d: d["ammo_cases"][0].update(group="other"))
        bad(lambda d: d["ammo_cases"][0].update(weapon="a1"))
        bad(lambda d: d["ammo_cases"][3].update(count=3))
        bad(lambda d: d["ammo_cases"][1].update(expect="k=9"))
        bad(lambda d: d["lvlm_cases"][0].update(scope=None), "B")
        bad(lambda d: d["lvlm_cases"][0].update(list="pick"), "B")
        with self.assertRaises(ValueError):
            am2_design.steps("C", INPUTS, LOG)


class ListVariantTests(unittest.TestCase):
    def test_first_forms_fixed_before_the_run(self):
        d = give(INPUTS, "lf", "first_forms")
        # m1 given (1/2): one place left, the first round's form joins and later rounds add only that form.
        self.assertEqual(d[(("m1", 1), ("m2", 3))], Fraction(1, 2) * Fraction(1, 27))
        self.assertEqual(d[(("m1", 1), ("m2", 1))], Fraction(1, 2) * Fraction(1, 3) * Fraction(4, 9))
        # m1 not given: two places; three rounds of three forms.
        self.assertNotIn((("m2", 1), ("m3", 1), ("m4", 1)), d)
        self.assertEqual(sum(d.values()), 1)
        stop = give(INPUTS, "lf", "forms_round_stop")
        self.assertEqual(stop[(("m1", 1), ("m2", 1))], Fraction(1, 2) * Fraction(1, 3))  # rounds stop at M forms
        # Single-form entries: first_forms is first_gave.
        self.assertEqual(give(INPUTS, "ls", "first_forms"), give(INPUTS, "ls", "first_gave"))
        # A nested entry sharing a held form takes no place under first_forms, one under first_gave.
        self.assertNotEqual(give(INPUTS, "lsh", "first_forms"), give(INPUTS, "lsh", "first_gave"))
        # forms_all reaches every entry: a held form given later still joins.
        self.assertGreater(give(INPUTS, "ls", "forms_all").get((("m1", 2), ("m2", 1)), 0), 0)
        self.assertEqual(give(INPUTS, "ls", "first_forms").get((("m1", 2), ("m2", 1)), 0), 0)

    def test_nested_count_without_each_count_flag(self):
        inputs = json.loads(json.dumps(INPUTS))
        inputs["lists"]["pick"]["lvlf"] = 1  # no each-count flag: one pick of count 3
        d = give(inputs, "lf", "first_forms")
        self.assertEqual(d[(("m2", 3),)], Fraction(1, 2) * Fraction(1, 3))
        self.assertNotIn((("m2", 1), ("m3", 2)), d)

    def test_list_test_sees_rare_outcomes(self):
        d = give(INPUTS, "lf", "first_forms")
        rng = random.Random(3)
        obs = analyze_am2._sample(d, 200, rng)
        self.assertTrue(am2_lists.list_test(obs, d)[0])
        self.assertFalse(am2_lists.list_test(obs, give(INPUTS, "lf", "first_gave"))[0])


class PlanTests(unittest.TestCase):
    def test_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"am2.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="am2", prepared=prepared, am2_part="B", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                plan = harness.prepare_plan(args)
        e_ = plan["experiment"]
        self.assertEqual((e_["name"], e_["part"], e_["design_sha256"]), ("am2", "B", am2_design.design_digest()))
        self.assertIn("am2", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AM1", "--am2-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["AM2", "--dry-run"])  # no --probe

    def test_unasked_snapshot_is_seen(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            index = SnapshotIndex(tmp, set())
            index.session, index.next_sequence = "abc", 2
            self.assertIsNone(index.unexpected())
            (tmp/"abc-2.json").write_text("{}")
            self.assertEqual(index.unexpected().name, "abc-2.json")
            index.pending["abc-2.json"] = object()
            self.assertIsNone(index.unexpected())


# ---------------------------------------------------------------------------- synthetic games

def rid(inputs, role):
    it = inputs["items"][role]
    return (inputs["plugins"][it.get("plugin", "Fallout4.esm")] << 24) | it["id"]


def inv(pairs):
    return " ".join([str(len(pairs))] + [f"{f} {c}" for f, c in pairs])


def lines_for(part, truth, seed=5):
    """A game: `truth` maps an ammo group to the model name it follows, and `lvlm` to the list variant."""
    rng = random.Random(seed)
    steps, reads = am2_design.steps(part, INPUTS, LOG)
    out = []
    for r in reads:
        t = r["tag"]
        if r["question"] == "where":
            out.append(f"{t} player 1 2 3 0 0 0 1")
            continue
        if r["question"] == "lvlm":
            d = give(INPUTS, r["list"], truth["lvlm"])
            out.append(f"{t} drawstart 1 1.0 -1")
            for k, o in enumerate(analyze_am2._sample(d, r["draws"], rng).elements()):
                out.append(f"{t} draw {k} -1 1 {inv([(rid(INPUTS, x), c) for x, c in o])}")
            out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
            continue
        case = next(c for c in INPUTS["ammo_cases"] if c["role"] == r["case"])
        models = analyze_am2.ammo_models(INPUTS, case)
        label = next(x for x in models if truth[case["group"]] in x.split(" = "))
        sample = list(analyze_am2._sample(models[label], r["draws"], rng).elements())
        w = (rid(INPUTS, case["weapon"]), case.get("count", 1))
        if case["kind"] == "start_actor":
            out.append(f"{t} pstart 1 1.0")
            for k, o in enumerate(sample):
                held = [w] + [(rid(INPUTS, x), c) for x, c in o]
                out.append(f"{t} pnow {k} {inv(held)}")
                out.append(f"{t} pdraw {k} 2 {inv(held)}")
            out.append(f"{t} pend {r['draws']} 1 52.0")
        elif case["kind"] == "give_player":
            out.append(f"{t} gstart 1 1.0 {inv([(0x999, 1)])}")
            for k, o in enumerate(sample):
                out.append(f"{t} give {k} {inv([(0x999, 1), w] + [(rid(INPUTS, x), c) for x, c in o])}")
            out.append(f"{t} gend {r['draws']} 1 51.0")
        else:
            out.append(f"{t} drawstart 1 1.0 -1")
            for k, o in enumerate(sample):
                out.append(f"{t} draw {k} 0 10 {inv([w] + [(rid(INPUTS, x), c) for x, c in o])}")
            out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
    return out


def write_run(folder, part, lines):
    steps, reads = am2_design.steps(part, INPUTS, LOG)
    plan = dict(name="am2", experiment=dict(name="am2", part=part, design_version=am2_design.VERSION,
                                            design_sha256=am2_design.design_digest(), inputs=INPUTS,
                                            inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/06/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


TRUTH = dict(templated_use_all="k=0", untemplated_use_all="k=0", untemplated_flags3="k=1", actor_own="larger of two",
             list_count="k=4", it1_melee="k=0", lvlm="first_forms")


class AnalysisTests(unittest.TestCase):
    def analyse(self, part, truth):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, part, lines_for(part, truth))
            a = analyze_am2.analyse(tmp)
            self.assertTrue((tmp/"analysis-am2.json").is_file())
            return a

    def test_part_a(self):
        a = self.analyse("A", TRUTH)
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
        rows = {r["case"]: r for r in a["ammo"]}
        self.assertEqual(rows["direct_tu"]["consistent"], ["k=0"])
        self.assertEqual(rows["direct_tu"]["unknown_forms"], 0)  # the DLC's load-order IDs map back
        self.assertEqual(rows["direct_uu"]["verdict"], "confirmed")
        self.assertEqual(rows["own_1"]["at_once"]["same_as_one_second_later"], 100)
        claims = a["ammo_claims"]
        cause = claims["direct_7's cause (templated use-all against untemplated flags 3)"]
        self.assertEqual((cause["verdict"], cause["cause"]), ("decided", "the use-all flag alone stops the ammunition"))
        self.assertEqual(claims["an actor's own directly held weapon: the larger of two draws"]["verdict"], "confirmed")
        self.assertEqual(claims["a weapon a list gives: two draws per weapon (count 1 and 2, flags 0 and 3)"]["verdict"],
                         "confirmed")
        self.assertEqual(claims["IT1's melee weapon given to the player: none"]["verdict"], "confirmed")

    def test_part_a_other_truths(self):
        truth = dict(TRUTH, templated_use_all="k=1", untemplated_flags3="k=0", actor_own="k=1", list_count="k=2")
        claims = self.analyse("A", truth)["ammo_claims"]
        cause = claims["direct_7's cause (templated use-all against untemplated flags 3)"]
        self.assertEqual(cause["cause"], "a weapon without an object template brings none")
        self.assertEqual(claims["an actor's own directly held weapon: the larger of two draws"]["verdict"], "corrected")
        self.assertEqual(claims["a weapon a list gives: two draws per weapon (count 1 and 2, flags 0 and 3)"]["verdict"],
                         "corrected")

    def test_part_b(self):
        claims = self.analyse("B", TRUTH)["list_claims"]
        self.assertEqual(claims["lvlm first_forms"]["verdict"], "confirmed", claims)
        claims = self.analyse("B", dict(TRUTH, lvlm="first_gave"))["list_claims"]
        self.assertNotEqual(claims["lvlm first_forms"]["verdict"], "confirmed")

    def test_pilot_is_reported_only(self):
        a = self.analyse("P", TRUTH)
        self.assertTrue(a["reported_only"])
        for c in list(a["ammo_claims"].values()) + list(a["list_claims"].values()):
            self.assertNotIn("verdict", c)

    def test_power(self):
        pw = analyze_am2.list_power(INPUTS, n=200, sims=3)
        self.assertEqual(pw["first_forms"], 1.0)


if __name__ == "__main__":
    unittest.main()
