# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF18 (docs/cf18.md): the design's commands and safety, the input checks, the plan's pins, the declaration, and the
analysis of synthetic probe logs answering as the engine's model predicts or not. Synthetic records only."""
import hashlib
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf18_design as D
import analyze_cf18
import analyze_it1 as I
import batch_registry
import experiment_core as core
import run_experiment as harness

LOG = "osp_" + "1" * 32
ITEMS = {f"j{n:02d}": dict(id=0xF910 + n, type=("MISC", "ARMO", "ALCH")[n % 3], weight=0.5 * (n + 1), value=1, bod2=None)
         for n in range(12)}
ITEMS.update(a0=dict(id=0xF800, type="ARMO", weight=1.0, value=1, bod2=0x7C8),
             a1=dict(id=0xF801, type="ARMO", weight=1.0, value=1, bod2=0x7C8),
             a2=dict(id=0xF802, type="ARMO", weight=1.0, value=1, bod2=0x7C8),
             m0=dict(id=0xF803, type="MISC", weight=1.0, value=1, bod2=None),
             w0=dict(id=0xF804, type="WEAP", weight=None, value=None, bod2=None),
             w1=dict(id=0xF805, type="WEAP", weight=None, value=None, bod2=None))


def lst(ident, lvlf, entries):
    return dict(id=ident, lvld=0, lvlm=0, lvlf=lvlf, lvlg=None, llkc=0, lvsg=[], onam=0,
                entries=[dict(level=lv, count=c, b10=0, **x) for lv, c, x in entries])


LISTS = {"m0": lst(0xF920, 0, [(1, 1, dict(item="j00"))]),
         "m1": lst(0xF921, 0, [(1, 1, dict(item=f"j0{n}")) for n in (1, 2, 3)]),
         "m2": lst(0xF922, 2, [(1, 1, dict(item=f"j0{n}")) for n in (1, 2)]),
         "m3": lst(0xF923, 4, [(1, 2, dict(item="j04")), (1, 1, dict(list="m0"))]),
         "m4": lst(0xF924, 0, [(1, 1, dict(item="j05")), (1, 1, dict(item="j06")), (5, 1, dict(item="j07"))]),
         "m5": lst(0xF925, 1, [(1, 1, dict(item="j05")), (5, 1, dict(item="j07"))])}
INPUTS = dict(plugin="Fallout4.esm", plugins={"Fallout4.esm": 0}, holder=0xF900, items=ITEMS, lists=LISTS,
              natives=dict(holder=0xF901, misc="m0", armour_a="a0", armour_b="a1", armour_unheld="a2", weapon_a="w0",
                           weapon_b="w1"),
              weights=[dict(role=f"w{n}", item=f"j{n + 6:02d}", count=n + 1) for n in range(6)],
              cases=[dict(role="single", list="m0", count=1), dict(role="choice", list="m1", count=1),
                     dict(role="rounds", list="m2", count=3), dict(role="use_all", list="m3", count=1),
                     dict(role="levels", list="m4", count=1), dict(role="all_levels", list="m5", count=1)],
              level_cases=["levels", "all_levels"], level=20, draws=60,
              qsr=[dict(role=f"q{n:02d}", quest=0xA00 + n, flagged=n < 40) for n in range(56)], save_place={})


def copy():
    return json.loads(json.dumps(INPUTS))


def write_run(folder, lines, inputs=INPUTS):
    steps, reads = D.steps("A", inputs, LOG)
    plan = dict(name="cf18", experiment=dict(name="cf18", part="A", design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), lines)
        return analyze_cf18.analyse(tmp)


def lines(wrong_step=None, heavy=(), short=(), outside=(), stopped=(), silent=()):
    """The engine's model on the synthetic records. wrong_step: a natives step whose read flips a_worn; heavy: weight
    rows that weigh one more; short: rows whose count is one short; outside: list cases with one draw outside; stopped:
    flagged quests that do not run; silent: tags that never answer."""
    _, reads = D.steps("A", INPUTS, LOG)
    rng = random.Random(7)
    code = dict(untracked=-2, none=0, player=20, C=777)
    ids = {r: it["id"] for r, it in ITEMS.items()}
    cases = {c["role"]: c for c in INPUTS["cases"]}
    out, weight, level = [], 10.0, 1
    for r in reads:
        t, q = r["tag"], r["question"]
        if t in silent:
            continue
        if q == "level":
            if r["at"] == "set":
                level = INPUTS["level"]
            out.append(f"{t} player 1 2 3 0 0 0 {level}")
        elif q == "inv":
            if r["at"] not in ("start", "natives"):
                w = next(x for x in INPUTS["weights"] if x["role"] == r["at"])
                weight += w["count"] * ITEMS[w["item"]]["weight"] + (1.0 if w["role"] in heavy else 0)
            out.append(f"{t} inventory 1 {weight} 100 0")
        elif q == "holds":
            w = next(x for x in INPUTS["weights"] if x["role"] == r["role"])
            n = 2 if r["at"] == "start" else 2 + w["count"] - (1 if w["role"] in short else 0)
            out.append(f"{t} holds {n} 0")
        elif q == "running":
            out.append(f"{t} running {0 if r['role'] in stopped or not r['flagged'] and int(r['role'][1:]) % 2 else 1}")
        elif q == "natives":
            st = {k: 0 for k in I.FIELDS}
            st["container"] = "untracked"
            steps = range(0, 12) if r["call"] == "items" else [I.EQUIP_START] + list(range(12, 26))
            for k in steps:
                if k in I.STEPS:
                    st = I.STEPS[k][2](st)
                if k == wrong_step:
                    st = dict(st, a_worn=1 - st["a_worn"])
                enc = " ".join(str(code[st[f]] if f == "container" else st[f]) for f in I.FIELDS)
                out.append(f"{t} native {k} {enc} {enc}")
        elif q == "draws":
            c = cases[r["case"]]
            dist = I.Evaluator(INPUTS, {}, level).give(c["list"], c["count"])
            outs, weights = zip(*[(o, float(p)) for o, p in dist.items() if p])
            out.append(f"{t} drawstart {level} 10.0 0")
            for k in range(r["draws"]):
                o = list(rng.choices(outs, weights)[0])
                if r["case"] in outside and k == 3:
                    o = [("j11", 1)]
                inv = " ".join(f"{ids[role]} {n}" for role, n in o)
                out.append(f"{t} draw {k} 0 7 {len(o)} {inv}".rstrip())
            out.append(f"{t} drawend {r['draws']} {level} 40.0 0")
        else:
            raise AssertionError(q)
    return out


def verdicts(a):
    return {k: x["verdict"] for k, x in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("A", INPUTS, LOG)
        for s in st:
            for c in s.get("commands", []):
                core.validate_command(c)
        self.assertEqual(D.safety(st, "A", INPUTS), [])
        self.assertEqual(len({r["tag"] for r in reads}), len(reads))
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertEqual(sum(c.startswith("player.additem ") for c in cmds), 6)
        self.assertEqual(cmds.count("player.setlevel 20"), 1)
        self.assertFalse(any(c.startswith(("coc ", "player.setpos", "player.moveto", "setstage")) for c in cmds))
        # The first batch reads only, and every read of the quests comes before the first change.
        first_change = next(n for n, c in enumerate(cmds) if "nativesitems" in c.casefold())
        self.assertTrue(all("osp_probe.running" not in c.casefold() for c in cmds[first_change:]))

    def test_safety_refuses(self):
        st, _ = D.steps("A", INPUTS, LOG)
        bad = json.loads(json.dumps(st))
        k = next(n for n, s in enumerate(bad) if any(c.startswith("player.additem") for c in s.get("commands", [])))
        bad[k]["commands"] = ["player.additem 0000f805 3"]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[k]["commands"] = ["player.setlevel 50"]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[k]["commands"] = ['cgf "osp_probe.Draws" "%s" "k9" "Fallout4.esm" 63744 63777 2 60' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))
        bad[k]["commands"] = ['cgf "osp_probe.Fight" "%s" "k9" "Fallout4.esm" 1' % LOG]
        self.assertTrue(D.safety(bad, "A", INPUTS))

    def test_input_checks(self):
        for change in (lambda i: i["lists"]["m1"].update(lvld=50), lambda i: i["lists"]["m3"].update(lvlm=1),
                       lambda i: i["lists"]["m4"]["entries"][0].update(b10=60),
                       lambda i: i["items"]["a2"].update(bod2=0x10000),
                       lambda i: i["weights"][0].update(item="m0"), lambda i: i["qsr"].__delitem__(slice(0, 20)),
                       lambda i: i.update(level=1)):
            bad = copy()
            change(bad)
            with self.assertRaises(ValueError):
                D.steps("A", bad, LOG)

    def test_describe(self):
        d = D.describe(INPUTS)["A"]
        self.assertEqual(d["budget_minutes"], d["expected_minutes"] + 4)
        self.assertEqual(d["cases"], dict(weight=6, lists=8, start=40, controls=16))

    def plan(self, inputs_sha=None, prereg_sha=None):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf18.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf18", prepared=prepared, part="A", probe=pex, documents=tmp,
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
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf18", "A", D.design_digest()))
        self.assertIn("cf18", harness.PROBE_EXPERIMENTS)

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
        self.assertNotIn(chr(0x2013), text)

    def test_declaration(self):
        b = batch_registry.batches()["cf18"]
        self.assertEqual((b.label, b.parts, b.design), ("CF18", ("A",), "cf18_design"))
        self.assertIn("--part A", b.run_line)


class AnalysisTests(unittest.TestCase):
    def test_the_model_confirms(self):
        a = analyse(lines())
        self.assertEqual(set(verdicts(a).values()), {"confirmed"}, verdicts(a))
        v = a["verdicts"]
        self.assertEqual(v["inventory_leveled_list_v1"]["judged"], 8)
        self.assertEqual(v["quest_start_game_enabled_v1"]["controls"], 16)
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
        self.assertEqual(a["reported"]["player_level"], dict(start=1, set=20, end=20))

    def test_disagreements_refute(self):
        a = verdicts(analyse(lines(wrong_step=13, heavy=("w2",), short=("w4",), outside=("choice",))))
        self.assertEqual(a["inventory_equip_natives_v1"], "refuted")
        self.assertEqual(a["inventory_item_natives_v1"], "confirmed")
        self.assertEqual(a["inventory_carried_weight_v1"], "refuted")
        self.assertEqual(a["inventory_set_by_caller_v1"], "refuted")
        self.assertEqual(a["inventory_leveled_list_v1"], "refuted")

    def test_a_stopped_quest_is_inconclusive_never_refuted(self):
        a = analyse(lines(stopped=("q03",)))
        self.assertEqual(a["verdicts"]["quest_start_game_enabled_v1"]["verdict"], "inconclusive")
        self.assertEqual(a["verdicts"]["quest_start_game_enabled_v1"]["not_running"], 1)

    def test_silence_is_inconclusive(self):
        _, reads = D.steps("A", INPUTS, LOG)
        quiet = {r["tag"] for r in reads if r["question"] in ("natives", "draws")}
        a = verdicts(analyse(lines(silent=quiet)))
        for rule in ("inventory_item_natives_v1", "inventory_equip_natives_v1", "inventory_leveled_list_v1"):
            self.assertEqual(a[rule], "inconclusive")

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), [])
            (Path(tmp)/"probe.log").unlink()
            self.assertIsNone(analyze_cf18.analyse(tmp)["probe_log"])


if __name__ == "__main__":
    unittest.main()
