# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF17 (docs/cf17.md): the design's commands and safety, the early checks, the input checks, the plan's pins, the
declaration, and the analysis of synthetic probe logs answering as the engine's model predicts or not. Synthetic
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
import cf17_design as D
import analyze_cf17
import batch_registry
import run_experiment as harness

LOG = "osp_" + "1" * 32
F, C = "Fallout4.esm", "DLCCoast.esm"
PLUGINS = {F: 0, "DLCRobot.esm": 1, C: 3}
SQ = [-10, -2]


def alias(role, n, plugin=F, **more):
    return dict(role=role, plugin=plugin, quest=0x700 + n, alias=n % 7, **more)


def save():
    created = []
    for n in range(16):
        leveled = n % 4 == 0
        created.append(alias(f"c{n:02d}", 500 + n, object=[F, 0x1500 + n], leveled=leveled,
                             gives=[[F, 0x1580 + n], [F, 0x15C0 + n]] if leveled else []))
    return dict(location=[alias(f"l{n:02d}", n, predict=[F, 0x1000 + n], fnam=0) for n in range(30)],
                control=[alias("k01", 90, predict=[F, 0x1090])],
                created=created,
                collections=[alias(f"m{n:02d}", 600 + n, C, predict=[[C, 0x1600 + 4 * n], [F, 0x1601 + 4 * n]],
                                   own_no_type=[[C, 0x1602 + 4 * n]], child_type=[[C, 0x1603 + 4 * n]])
                             for n in range(11)])


def sas():
    pers = [dict(role=f"p{n:02d}", ref=0x2000 + n, square=[SQ[0] + n % 3 - 1, SQ[1] + n % 5 - 2], disabled=n >= 30,
                 kind="in") for n in range(32)]
    pers += [dict(role=f"r{n:02d}", ref=0x2100 + n, square=[SQ[0] + 3, SQ[1] + n % 3], disabled=False, kind="ring")
             for n in range(8)]
    return dict(actors=[dict(role=f"d{n:02d}", ref=0x3000 + n, dead_flag=n >= 60) for n in range(64)],
                coc="TestCell", coc_cell=0x4000, coc_square=SQ, persistent=pers, health="Health")


INPUTS = dict(plugins=PLUGINS, save=save(), sas=sas())


def copy():
    return json.loads(json.dumps(INPUTS))


def signed(v):
    return v - (1 << 32) if v >= 1 << 31 else v


def rt(form, base=4096, disabled=0, loaded=1, x=1.0, y=2.0):
    return "0" if not form else f"{signed(form)} {signed(base)} 0 {disabled} {loaded} {x} {y} 3.0"


def write_run(folder, lines):
    steps, reads = D.steps("A", INPUTS, LOG)
    plan = dict(name="cf17", experiment=dict(name="cf17", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=INPUTS,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf17.analyse(tmp)


def lines(off=(), not_running=(), members=None, created_base=0, leveled_base="give", dead=(), disabled=(),
          moved=True, not_loaded=(), silent=()):
    """The engine's model on the synthetic records. off: roles holding another reference (created: another at the
    end); members: what every collection holds; created_base: added to a plain created reference's base;
    leveled_base: 'give' or 'list'; dead and disabled: SAS actors so; not_loaded: persistent references not loaded;
    silent: tags with no line."""
    _, reads = D.steps("A", INPUTS, LOG)
    made, out = {}, []
    px, py = (SQ[0] * 4096 + 100.0, SQ[1] * 4096 + 100.0) if moved else (1.0, 2.0)
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        if t in silent:
            continue
        run = 0 if role in not_running else 1
        if q == "where":
            out.append(f"{t} player 1.0 2.0 3 0 0 0 1"); continue
        if q == "player_ref":
            out.append(f"{t} ref 20 7 0 0 1 {px} {py} 3.0"); continue
        if q == "location":
            out.append(f"{t} aliasref {run} 10 {rt(r['expect'] + (1 if role in off else 0))}"); continue
        if q in ("location_ref", "control_place"):
            out.append(f"{t} ref {rt(r['expect_ref'], loaded=0)}"); continue
        if q == "control_ref":
            out.append(f"{t} aliasref 1 10 -1"); continue
        if q in ("control_collection", "collection"):
            got = r["expect"] if members is None or q == "control_collection" else members
            out.append(f"{t} collection {run} 10 {len(got)}")
            out += [f"{t} member {k} {rt(m)}" for k, m in enumerate(got)]
            out.append(f"{t} collectionend {len(got)}"); continue
        if q == "created":
            form = made.setdefault(role, 0xFF000800 + len(made))
            if role in off and r["phase"] == "end":
                form += 1
            base = (r["gives"][0] if leveled_base == "give" else r["object"]) if r["leveled"] else \
                r["object"] + created_base
            out.append(f"{t} aliasref {run} 10 {rt(form, base)}"); continue
        if q == "alive":
            out.append(f"{t} deadref {int(role in dead)} {int(role in disabled)} 0 {rt(r['expect_ref'], loaded=0)}")
            continue
        if q == "persistent":
            sx, sy = r["square"]
            x, y = sx * 4096 + 10.0, sy * 4096 + 10.0
            loaded = int(not r["disabled"] and r["kind"] == "in" and role not in not_loaded)
            out.append(f"{t} ref {rt(r['expect_ref'], disabled=int(r['disabled']), loaded=loaded, x=x, y=y)}")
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
        self.assertEqual({r["function"] for r in reads}, {"Player", "AliasRef", "AliasCollection", "DeadRef",
                                                         "RefInfo"})
        self.assertEqual([c for c in commands if c.startswith("coc ")], ["coc TestCell"])
        for c in commands:
            if c.startswith("cgf"):
                __import__("experiment_core").validate_command(c)
        harness.check_early_steps(steps)

    def test_the_early_checks(self):
        steps, reads = D.steps("A", INPUTS, LOG)
        tag = {r["tag"]: r for r in reads}
        answered = [s["assert_answered"] for s in steps if "assert_answered" in s]
        moved = [s["assert_moved"] for s in steps if "assert_moved" in s]
        self.assertEqual(len(answered), 1)
        self.assertEqual(len(answered[0]["tags"]), D.BLOCK)
        self.assertEqual({tag[t]["question"] for t in answered[0]["tags"]}, {"location", "location_ref"})
        self.assertEqual(len(moved), 1)
        self.assertEqual(tag[moved[0]["start"]]["question"], "where")
        self.assertEqual(tag[moved[0]["tag"]]["at"], "loaded")
        k = next(n for n, s in enumerate(steps) if "assert_moved" in s)
        self.assertTrue(any(s.get("tag") == "load-1" for s in steps[:k]))
        later = [r["question"] for r in reads if int(r["tag"][1:]) > int(moved[0]["tag"][1:])]
        self.assertEqual(set(later), {"persistent", "player_ref", "where"})

    def test_safety_refuses(self):
        steps, _ = D.steps("A", INPUTS, LOG)
        for c in ('cgf "osp_probe.StartQuest" "%s" "k1" "Fallout4.esm" 9999 0 0 1' % LOG,
                  'cgf "osp_probe.Kill" "%s" "k1" "Fallout4.esm" 9999' % LOG,
                  "player.moveto 00001234", "coc OtherCell", "player.setav Health 6000"):
            bad = json.loads(json.dumps(steps))
            bad[0]["commands"] = [c]
            self.assertTrue(D.safety(bad, "A", INPUTS), c)
        bad = json.loads(json.dumps(steps))
        bad[0]["commands"] = ["coc TestCell"]
        self.assertIn("more than one cell load", D.safety(bad, "A", INPUTS))

    def test_input_checks(self):
        for change in (lambda i: i["save"].pop("collections"),
                       lambda i: i["save"]["location"][0].update(plugin="Other.esm"),
                       lambda i: i["save"]["location"][1].update(role="l00"),
                       lambda i: i["save"]["created"][0].update(gives=[]),
                       lambda i: i["save"]["collections"][0].update(predict=[]),
                       lambda i: i["sas"].pop("health"),
                       lambda i: i["sas"].update(coc="bad name;qqq"),
                       lambda i: i["sas"]["actors"][1].update(ref=i["sas"]["actors"][0]["ref"]),
                       lambda i: i["sas"].update(actors=i["sas"]["actors"][:30]),
                       lambda i: i["sas"]["persistent"][0].update(kind="near"),
                       lambda i: i["plugins"].update({F: 1})):
            i = copy()
            change(i)
            with self.assertRaises(ValueError):
                D.check_inputs(i, "A")
        with self.assertRaises(ValueError):
            D.steps("B", INPUTS, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertLessEqual(d["expected_minutes"], 40)
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["timeout_seconds"], 60 * (d["budget_minutes"] + 4))


class EarlyCheckTests(unittest.TestCase):
    def log(self, tmp, text):
        p = Path(tmp)/"user.log"
        p.write_text(text)
        return p

    def test_missing_and_positions(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(harness.probe_missing(Path(tmp)/"none.log", ["k1"]), ["k1"])
            p = self.log(tmp, "[x] osp k0 player 1.5 2.5 3 0 0 0 1\n[x] osp k2 ref 20 7 0 0 1 4000.0 -9000.0 3.0\n")
            self.assertEqual(harness.probe_missing(p, ["k0", "k1", "k2"]), ["k1"])
            self.assertEqual(harness.probe_positions(p, "k0", "k2"), ((1.5, 2.5), (4000.0, -9000.0)))
            self.assertIsNone(harness.probe_positions(p, "k0", "k3"))

    def test_hits_and_value_reads(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = self.log(tmp, "[x] osp k4 shot 0 5.0 100.0 87.0\n[x] osp k4 shot 1 6.6 87.0 87.0\n"
                              "[x] osp k5 shot 0 9.0 50.0 40.0\n"
                              "[x] osp k6 trkbegin 1.0 me 0 fs 0 | 16:500.0:0.0:1.0 0:100:100:1\n"
                              "[x] osp k6 trk 1.0 1.05 me 1 fs 0 | 16:440.5:0.0:1.0\n")
            self.assertIsNone(harness.probe_hits(p, "k4"))
            self.assertIsNone(harness.probe_track_value(p, "k6", 16))
            with open(p, "a") as f:
                f.write("[x] osp k4 shotend 2\n[x] osp k6 trkend 3 2.0 0 0\n")
            self.assertEqual(harness.probe_hits(p, "k4"), (1, 2))
            self.assertEqual(harness.probe_track_value(p, "k6", 16), (500.0, 440.5))
            self.assertEqual(harness.probe_track_value(p, "k6", 3), (None, None))

    def test_malformed_checks_are_refused(self):
        harness.check_early_steps([{"assert_hits": dict(tag="k4", min_hits=8, timeout_ms=30000)},
                                   {"assert_value": dict(tag="k6", index=16, min_fall=250, timeout_ms=30000)},
                                   {"assert_value": dict(tag="k6", index=16, max_end=1.0, timeout_ms=30000)},
                                   {"assert_value": dict(tag="k6", index=16, max_end=1.0, min_end=-1.0, timeout_ms=30000)}])
        for bad in ({"assert_hits": dict(tag="k4", min_hits=0, timeout_ms=30000)},
                    {"assert_hits": dict(tag="k4", min_hits=8, timeout_ms=30000, extra=1)},
                    {"assert_value": dict(tag="k6", index=16, timeout_ms=30000)},
                    {"assert_value": dict(tag="k6", index=16, min_end=2, max_end=1, timeout_ms=30000)},
                    {"assert_value": dict(tag="k6", index=16, max_start=1, timeout_ms=30000)},
                    {"assert_value": dict(tag="k6", index=20, max_end=1, timeout_ms=30000)},
                    {"assert_value": dict(tag="k6", index=16, min_fall=0, timeout_ms=30000)}):
            with self.assertRaises(ValueError):
                harness.check_early_steps([bad])

        good = {"assert_moved": dict(start="k0", tag="k9", min_units=2048, timeout_ms=60000)}
        harness.check_early_steps([good])
        for bad in ({"assert_answered": dict(tags=[], timeout_ms=60000)},
                    {"assert_answered": dict(tags=["K1"], timeout_ms=60000)},
                    {"assert_answered": dict(tags=["k1"], timeout_ms=600000)},
                    {"assert_moved": dict(start="k0", tag="k9", min_units=0, timeout_ms=60000)},
                    dict(good, wait_ms=1)):
            with self.assertRaises(ValueError):
                harness.check_early_steps([bad])


class PlanTests(unittest.TestCase):
    def plan(self, inputs_sha=None, prereg_sha=None, experiment="cf17"):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf17.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment=experiment, prepared=prepared, part="A", probe=pex, documents=tmp,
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
        p = self.plan()
        e = p["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf17", "A", D.design_digest()))
        self.assertIn("cf17", harness.PROBE_EXPERIMENTS)
        self.assertIn("cf17", harness.LEVEL_ONE_EXPERIMENTS)
        self.assertTrue(any("assert_moved" in s for s in p["steps"]))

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
        for rule in D.RULES.values():
            self.assertIn(rule, text)
        self.assertNotIn(chr(0x2014), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf17"]
        self.assertEqual((b.label, b.parts, b.design), ("CF17", ("A",), "cf17_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(lines())
        self.assertEqual(set(verdicts(a).values()), {"confirmed"}, verdicts(a))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES["location"]]["judged"], 30)
        self.assertEqual(v[D.RULES["location"]]["predicted_references"], {"disabled 0 loaded 0": 30})
        self.assertEqual(v[D.RULES["created"]]["judged"], 16)
        self.assertEqual((v[D.RULES["created_base"]]["leveled_judged"], v[D.RULES["created_base"]]["leveled_agree"]),
                         (4, 4))
        self.assertEqual(v[D.RULES["collection"]]["judged"], 11)
        self.assertEqual(v[D.RULES["alive"]]["judged"], 60)
        self.assertEqual(v[D.RULES["alive"]]["flagged"], 4)
        p = v[D.RULES["persistent"]]
        self.assertEqual((p["enabled_judged"], p["disabled_judged"], p["ring"]), (30, 2, 8))
        self.assertTrue(p["player_square_as_input"])
        self.assertEqual(a["reported"]["control"]["as_reference_alias"], "not_reference_alias")
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])

    def test_disagreements_refute(self):
        a = analyse(lines(off={"l03", "l04", "c01", "c02"}, created_base=1, dead={"d01", "d02"},
                          not_loaded={"p01", "p02"}, members=[0x1234]))
        self.assertEqual(set(verdicts(a).values()), {"refuted"}, verdicts(a))
        k = a["verdicts"][D.RULES["collection"]]["kinds"]
        self.assertEqual((k["missing"], k["extra_other"]), (11, 11))

    def test_one_disagreement_is_inconclusive(self):
        a = analyse(lines(off={"l03"}, dead={"d01"}))
        self.assertEqual(a["verdicts"][D.RULES["location"]]["verdict"], "inconclusive")
        self.assertEqual(a["verdicts"][D.RULES["alive"]]["verdict"], "inconclusive")

    def test_a_leveled_base_that_is_the_list_disagrees(self):
        v = analyse(lines(leveled_base="list"))["verdicts"][D.RULES["created_base"]]
        self.assertEqual((v["verdict"], v["leveled_base_is_the_list"], v["disagree"]), ("refuted", 4, 4))

    def test_collection_kinds(self):
        own = INPUTS["save"]["collections"][0]
        extra = D.form_of(INPUTS, own["own_no_type"][0])
        got = sorted(D.form_of(INPUTS, k) for k in own["predict"]) + [extra]
        v = analyse(lines(members=got))["verdicts"][D.RULES["collection"]]
        self.assertEqual(v["cases"][0]["extra_without_type"], 1)
        self.assertEqual(v["verdict"], "refuted")

    def test_disabled_and_unanswered_actors_are_not_judged(self):
        a = analyse(lines(disabled={f"d{n:02d}" for n in range(25)}))
        v = a["verdicts"][D.RULES["alive"]]
        self.assertEqual((v["judged"], v["disabled"], v["verdict"]), (35, 25, "inconclusive"))

    def test_not_running_is_not_judged(self):
        v = analyse(lines(not_running={f"l{n:02d}" for n in range(12)}))["verdicts"][D.RULES["location"]]
        self.assertEqual((v["judged"], v["verdict"]), (18, "inconclusive"))

    def test_without_the_players_read_nothing_persistent_is_judged(self):
        _, reads = D.steps("A", INPUTS, LOG)
        silent = {r["tag"] for r in reads if r["question"] == "player_ref" and r.get("at") == "loaded"}
        v = analyse(lines(silent=silent))["verdicts"][D.RULES["persistent"]]
        self.assertEqual((v["judged"], v["unanswered"], v["verdict"]), (0, 40, "inconclusive"))

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf17.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
