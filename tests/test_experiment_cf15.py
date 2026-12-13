# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF15 (docs/cf15.md): the design's commands and safety, the input checks, the plan's pins, the declaration, and the
analysis of synthetic probe logs answering as the engine's model predicts or not. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf15_design as D
import analyze_cf15
import batch_registry
import run_experiment as harness

LOG = "osp_" + "1" * 32
PLUGINS = {"Fallout4.esm": 0, "DLCRobot.esm": 1, "DLCCoast.esm": 3, "DLCNukaWorld.esm": 6}
F, C = "Fallout4.esm", "DLCCoast.esm"


def alias(role, n, plugin=F, **more):
    return dict(role=role, plugin=plugin, quest=0x700 + n, alias=n % 7, **more)


def save():
    s = dict(location=[alias(f"l{n:02d}", n, predict=[F, 0x1000 + n], fnam=0) for n in range(22)],
             control=[alias("k01", 90, predict=[F, 0x1090])],
             distinct=[alias(f"d{n:02d}", 100 + n, predict=[F, 0x1100 + n], judged=int(n > 0)) for n in range(6)],
             placed=[alias(f"p{n:02d}", 200 + n, C, predict=[C, 0x1200 + n]) for n in range(11)],
             unique=[alias(f"u{n:02d}", 300 + n, predict=[F, 0x1300 + n], player=0) for n in range(18)] +
                    [alias("v00", 330, predict=[F, 0x14], player=1)],
             forced=[alias(f"f{n:02d}", 400 + n, predict=[F, 0x1400 + n]) for n in range(11)],
             stopped=[alias(f"t{n:02d}", 450 + n, predict_running=[F, 0x1450 + n]) for n in range(3)],
             created=[alias(f"c{n:02d}", 500 + n, object=[F, 0x1500 + n], actor=n % 2) for n in range(7)],
             collections=[alias(f"m{n:02d}", 600 + n, C, predict=[]) for n in range(9)],
             voice=[alias(f"w{n:02d}", 700 + n, accept=[[F, 0x1700 + n]], reject=[[F, 0x1780 + n]], voice_types=1)
                    for n in range(3)])
    s["shared"] = []
    for g in range(5):
        members = [[F, 0x1800 + 16 * g + k] for k in range(3)]
        for k in range(3):
            s["shared"].append(dict(role=f"s{3 * g + k:02d}", plugin=F, quest=0x780 + g, alias=k, group=f"g{g:02d}",
                                    predict=members[k], members=members))
    s["sources"] = [alias("o00", 800), alias("o01", 801), alias("o02", 802, C)]
    s["external"] = [alias(f"x{n:02d}", 810 + n, source=f"o0{n % 3}") for n in range(9)]
    return s


STARTS = [dict(role="q00", plugin=F, quest=0x900, first=0, count=4, inventory=[F, 0x1903],
               aliases=[dict(alias=0, rule="forced", predict=[F, 0x1900], judged=1, items=0),
                        dict(alias=1, rule="location", predict=[F, 0x1901], judged=1, items=0),
                        dict(alias=3, rule="location", predict=[F, 0x1903], judged=1, items=1)]),
          dict(role="q01", plugin="DLCNukaWorld.esm", quest=0x910, first=0, count=3, inventory=None,
               aliases=[dict(alias=a, rule="unique", predict=["DLCNukaWorld.esm", 0x1910 + a], judged=int(a < 2),
                             items=0) for a in range(3)])]
INPUTS = dict(plugins=PLUGINS, save=save(), starts=STARTS)


def copy():
    return json.loads(json.dumps(INPUTS))


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def rt(form, base=4096):
    return "0" if not form else f"{signed(form)} {signed(base)} 0 0 1 1.0 2.0 3.0"


def write_run(folder, lines):
    steps, reads = D.steps("A", INPUTS, LOG)
    plan = dict(name="cf15", experiment=dict(name="cf15", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf15.analyse(tmp)


def lines(off=(), not_running=(), not_ref=(), source_ref=True, members=None, started_before=(), created_base=0):
    """The engine's model on the synthetic records. off: roles holding another reference; not_running: roles whose
    quest does not run; not_ref: roles the probe answers are not reference aliases; members: what collections hold."""
    _, reads = D.steps("A", INPUTS, LOG)
    vin = {v["role"]: v for v in INPUTS["save"]["voice"]}
    made = {}
    out = []
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        run = 0 if role in not_running else 1
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if role in not_ref and r["function"] == "AliasRef":
            out.append(f"{t} aliasref {run} 10 -1"); continue
        if q == "control_ref":
            out.append(f"{t} aliasref 1 10 -1"); continue
        if q in ("control_collection", "collection"):
            got = r["expect"] if members is None or q == "control_collection" else members
            out.append(f"{t} collection {run} 10 {len(got)}")
            out += [f"{t} member {k} {rt(m)}" for k, m in enumerate(got)]
            out.append(f"{t} collectionend {len(got)}"); continue
        if q in ("location", "placed", "forced", "distinct", "shared", "unique"):
            form = r["expect"] + (1 if role in off else 0)
            out.append(f"{t} aliasref {run} 10 {rt(form if run else 0)}"); continue
        if q == "stopped":
            out.append(f"{t} aliasref {1 if role in not_running else 0} 0 {rt(0x7777 if role in off else 0)}"); continue
        if q == "created":
            form = made.setdefault(role, 0xFF000800 + len(made))
            if role in off and r["phase"] == "end":
                form += 1
            out.append(f"{t} aliasref {run} 10 {rt(form, r['object'] + created_base)}"); continue
        if q == "source":
            out.append(f"{t} aliasref 1 10 {rt(0x2000 + int(role[1:]) if source_ref else 0)}"); continue
        if q == "external":
            form = (0x2000 + int(r["source"][1:]) if source_ref else 0) + (1 if role in off else 0)
            out.append(f"{t} aliasref {run} 10 {rt(form)}"); continue
        if q == "voice":
            v = vin[role]
            base = D.form_of(INPUTS, (v["reject"] if role in off else v["accept"])[0])
            out.append(f"{t} aliasref {run} 10 {rt(0x3000, base)}"); continue
        if q in ("before", "after"):
            out.append(f"{t} aliasref 0 0 0" if q == "before" else f"{t} aliasref 1 10 0"); continue
        if q == "items":
            out.append(f"{t} inventory 0 0 0 0"); continue
        if q == "start":
            before = 1 if role in started_before else 0
            out.append(f"{t} start {before} -1 1 1 10")
            for k in range(r["aliases"][0]["alias"], r["aliases"][0]["alias"] + 10):
                a = next((a for a in r["aliases"] if a["alias"] == k), None)
                if a:
                    form = a["expect"] + (1 if f"{role}.{k}" in off else 0)
                    out.append(f"{t} startref {k} {rt(form)}")
            continue
        raise AssertionError(q)
    return out


def verdicts(a):
    return {k: x["verdict"] for k, x in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(steps[-1], {"quit": True})
        self.assertFalse(D.safety(steps, "A", INPUTS))
        fns = {r["function"] for r in reads}
        self.assertEqual(fns, {"Player", "AliasRef", "AliasCollection", "StartQuest", "Inventory"})
        starts = [c for c in commands if ".StartQuest" in c]
        self.assertEqual(len(starts), 2)
        self.assertTrue(all(" 0 0 " in c for c in starts))
        for c in commands:
            if c.startswith("cgf"):
                __import__("experiment_core").validate_command(c)   # raises on a command off the closed list

    def test_borrowers_share_a_block_with_their_source(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        block, where = 0, {}
        for s in steps:
            for c in s.get("commands", []):
                for r in reads:
                    if f'"{r["tag"]}"' in c:
                        where[r["tag"]] = block
            if "commands" in s:
                block += 1
        src = {r["role"]: where[r["tag"]] for r in reads if r["question"] == "source"}
        for r in reads:
            if r["question"] == "external":
                self.assertEqual(where[r["tag"]], src[r["source"]])

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        bad = json.loads(json.dumps(steps))
        bad[0]["commands"] = ['cgf "osp_probe.StartQuest" "%s" "k1" "Fallout4.esm" 9999 0 0 1' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[0]["commands"] = ['cgf "osp_probe.StartQuest" "%s" "k1" "Fallout4.esm" 2304 1 0 4' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[0]["commands"] = ['cgf "osp_probe.Inventory" "%s" "k1" "Fallout4.esm" 1' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[0]["commands"] = ['cgf "osp_probe.SetGlobal" "%s" "k1" "Fallout4.esm" 1 2' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[0]["commands"] = ["player.moveto 00001234"]
        self.assertTrue(D.safety(bad, "A", INPUTS))

    def test_input_checks(self):
        for change in (lambda i: i["save"].pop("voice"),
                       lambda i: i["save"]["location"][0].update(plugin="Other.esm"),
                       lambda i: i["save"]["location"][1].update(role="l00"),
                       lambda i: i["save"]["external"][0].update(source="o99"),
                       lambda i: i["starts"][0].update(count=11),
                       lambda i: i["starts"][0]["aliases"][0].update(alias=7),
                       lambda i: i["save"]["voice"][0].update(reject=i["save"]["voice"][0]["accept"]),
                       lambda i: i["plugins"].update({"Fallout4.esm": 1}),
                       lambda i: i.update(starts=[])):
            i = copy()
            change(i)
            with self.assertRaises(ValueError):
                D.check_inputs(i, "A")
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertLessEqual(d["expected_minutes"], 50)
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["timeout_seconds"], 60 * (d["budget_minutes"] + 4))

    def test_dropped_rules_are_not_judged(self):
        a = analyse(lines())
        self.assertFalse(set(D.DROPPED) & set(a["verdicts"]))
        self.assertEqual(len(a["verdicts"]), 10)


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf15.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf15", prepared=prepared, part="A", probe=pex, documents=tmp,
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
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf15", "A", D.design_digest()))
        self.assertIn("cf15", harness.PROBE_EXPERIMENTS)

    def test_pins(self):
        with self.assertRaises(ValueError):
            self.plan(inputs_sha="1" * 64)
        with self.assertRaises(ValueError):
            self.plan(prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        text = prereg.decode()
        self.assertIn(D.INPUTS_SHA256, text)
        self.assertIn(D.design_digest(), text)
        for rule in list(D.RULES.values()) + list(D.DROPPED):
            self.assertIn(rule, text)
        self.assertNotIn(chr(0x2014), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf15"]
        self.assertEqual((b.label, b.parts, b.design), ("CF15", ("A",), "cf15_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(lines())
        self.assertEqual(set(verdicts(a).values()), {"confirmed"}, verdicts(a))
        self.assertEqual(a["reported"]["control"], dict(as_reference_alias="not_reference_alias",
                                                        as_collection="collection", count=1, members_as_predicted=True))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES["location"]]["judged"], 24)
        self.assertEqual(v[D.RULES["unique"]]["judged"], 21)
        self.assertEqual(v[D.RULES["unique"]]["player_base_agree"], 1)
        self.assertEqual(v[D.RULES["distinct"]]["judged"], 5)
        self.assertEqual(v[D.RULES["shared"]]["groups_same_order"], 5)
        self.assertEqual(v[D.RULES["forced"]]["stopped"]["judged"], 3)
        self.assertEqual(v[D.RULES["created"]]["kept"], 7)

    def test_not_a_reference_alias_is_not_judged(self):
        a = analyse(lines(not_ref={"l00", "l01", "l02"}))
        v = a["verdicts"][D.RULES["location"]]
        self.assertEqual((v["judged"], v["disagree"], v["verdict"]), (21, 0, "confirmed"))
        self.assertEqual(v["states"]["not_reference_alias"], 3)

    def test_disagreements_refute(self):
        a = analyse(lines(off={"l03", "l04", "p01", "p02", "u01", "u02", "f01", "f02", "c00", "c01", "x00", "x01",
                               "w00", "w01", "d01", "d02"}))
        for k in ("location", "placed", "unique", "forced", "created", "external", "voice", "distinct"):
            self.assertEqual(a["verdicts"][D.RULES[k]]["verdict"], "refuted", k)

    def test_one_disagreement_is_inconclusive(self):
        a = analyse(lines(off={"q00.1"}))
        self.assertEqual(a["verdicts"][D.RULES["location"]]["verdict"], "inconclusive")

    def test_shared_order_and_set(self):
        a = analyse(lines(off={"s00", "s01"}))
        v = a["verdicts"][D.RULES["shared"]]
        self.assertEqual((v["verdict"], v["groups_same_set"], v["groups_same_order"]), ("refuted", 4, 4))

    def test_collections_filled_refute(self):
        a = analyse(lines(members=[0x1234]))
        v = a["verdicts"][D.RULES["collection"]]
        self.assertEqual((v["verdict"], v["counts"]), ("refuted", [1] * 9))

    def test_not_running_is_not_judged(self):
        a = analyse(lines(not_running={f"p{n:02d}" for n in range(3)}))
        v = a["verdicts"][D.RULES["placed"]]
        self.assertEqual((v["judged"], v["verdict"]), (8, "inconclusive"))

    def test_a_running_start_is_not_judged(self):
        a = analyse(lines(started_before={"q00"}))
        self.assertFalse(a["reported"]["starts"]["q00"]["judged"])
        self.assertEqual(a["verdicts"][D.RULES["location"]]["judged"], 22)

    def test_external_needs_a_held_reference(self):
        a = analyse(lines(source_ref=False))
        v = a["verdicts"][D.RULES["external"]]
        self.assertEqual((v["judged"], v["with_reference"], v["verdict"]), (9, 0, "inconclusive"))

    def test_created_base(self):
        a = analyse(lines(created_base=1))
        v = a["verdicts"][D.RULES["created"]]
        self.assertEqual((v["same_base"], v["verdict"]), (0, "refuted"))

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf15.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
