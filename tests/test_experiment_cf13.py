# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF13 (docs/cf13.md): the design's commands and safety, the input checks, the plan's pins, the command line, and
the analysis of synthetic probe logs for parts V and E (each rule confirmed by logs made from its own prediction,
refuted or left out by changed ones). Synthetic records only."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf13_design as D
import analyze_cf13 as A
import run_experiment as harness
import harness_result

LOG = "osp_" + "1" * 32


def _avs():
    roles = sorted(set(D.V_AVS) | set(D.E_INDEX) | {"rads"})
    return {r: dict(plugin="Fallout4.esm", id=0x100 + n, edid="av" + r, nam0=100.0 if r.startswith("cond") else 0.0)
            for n, r in enumerate(roles)}


def _entry(av, mag, dur=0, flags=0, arch=0):
    return dict(av=av, arch=arch, flags=flags, mag=mag, dur=dur, conds=0)


INPUTS = dict(
    plugins={"Fallout4.esm": 0}, avs=_avs(), odds_step=15.0,
    defaults=[dict(role=f"d{n}", plugin="Fallout4.esm", id=0x500 + n, edid=f"d{n}", nam0=v)
              for n, v in enumerate((-70.0, -70.0, 1.0, 1.5, 3.0, 100.0), 1)],
    relative=[dict(role="r1", plugin="Fallout4.esm", base=0x601, edid="r1", w6=750, w8=0, w10=0, levels=[44, 60, 80, 96]),
              dict(role="r2", plugin="Fallout4.esm", base=0x602, edid="r2", w6=1500, w8=15, w10=0, levels=[44, 68, 88, 96]),
              dict(role="r3", plugin="Fallout4.esm", base=0x603, edid="r3", w6=1100, w8=20, w10=35, levels=[60, 80]),
              dict(role="r4", plugin="Fallout4.esm", base=0x604, edid="r4", w6=1000, w8=62, w10=0, levels=[1, 44, 68, 96]),
              dict(role="r5", plugin="DLCNukaWorld.esm", base=0x605, edid="r5", w6=1000, w8=40, w10=60, levels=[44, 60, 68]),
              dict(role="r6", plugin="Fallout4.esm", base=0x606, edid="r6", w6=1000, w8=10, w10=99, levels=[1, 80, 96])],
    forms=dict(
        heal_limbs=dict(kind="spell", plugin="Fallout4.esm", id=0x701, edid="s1",
                        entries=[_entry(c, 100.0, flags=0x8A00) for c in D.CONDITIONS] + [_entry("health", 9999.0)]),
        curie_heal=dict(kind="spell", plugin="Fallout4.esm", id=0x702, edid="s2", entries=[_entry("health", 100.0, 1)]),
        food_a=dict(kind="item", plugin="Fallout4.esm", id=0x703, edid="i1", entries=[_entry("health", 4.0, 10)]),
        stack_a=dict(kind="item", plugin="DLCNukaWorld.esm", id=0x704, edid="i2", entries=[_entry("health", 6.0, 10)]),
        stack_b=dict(kind="item", plugin="DLCNukaWorld.esm", id=0x705, edid="i3", entries=[_entry("health", 4.5, 10)]),
        ability=dict(kind="spell", plugin="DLCNukaWorld.esm", id=0x706, edid="s3",
                     entries=[_entry("knockdown", 1.0, flags=0x202)]),
        wine=dict(kind="item", plugin="Fallout4.esm", id=0x707, edid="i4", entries=[_entry("odds", 15.0, flags=0x8004)]),
        cure=dict(kind="item", plugin="Fallout4.esm", id=0x708, edid="i5", entries=[_entry("odds", 9999.0)]),
        addiction_spell=dict(kind="spell", plugin="Fallout4.esm", id=0x709, edid="s4",
                             entries=[_entry("agility", 1.0, arch=34), _entry("count", 1.0, flags=0x8A02)]),
        addiction_effect=dict(kind="mgef", plugin="Fallout4.esm", id=0x70A, edid="m1")),
    npc=dict(plugin="Fallout4.esm", base=0x801, edid="n1"))


def copy(**change):
    return dict(json.loads(json.dumps(INPUTS)), **change)


def write_run(folder, part, lines, inputs=INPUTS):
    steps, reads = D.steps(part, inputs, LOG)
    plan = dict(name="cf13", experiment=dict(name="cf13", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), preregistration_sha256=D.PREREGISTRATION_SHA256, inputs=inputs,
                inputs_sha256="2" * 64, reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/14/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


def analyse(part, lines):
    with tempfile.TemporaryDirectory() as tmp:
        write_run(Path(tmp), part, lines)
        return A.analyse(tmp)


def verdicts(a):
    return {k: v["verdict"] for k, v in a["verdicts"].items()}


# ------------------------------------------------------------------------------------------- synthetic part V

def lines_v(resist=0.0, default_off=(), relative_off=(), change_off=(), reward_off=(), derived_off=(), level_off=()):
    """The game as the engine models it, with the changes named."""
    _, reads = D.steps("V", INPUTS, LOG)
    out, level, xp = [], 1, 0.0
    attrs = dict(luck=[1.0, 1.0, 0.0, 0.0], charisma=[1.0, 1.0, 0.0, 0.0])   # base, value, modifier, damage
    intel = float(D.INTELLIGENCE)
    point = None
    for r in reads:
        t, q = r["tag"], r["question"]
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1")
        elif q == "level":
            if r["design_level"] not in (1, None):
                level = r["design_level"] + (1 if r["design_level"] in level_off else 0)
                point = r["design_level"]
            out.append(f"{t} level {level}")
        elif q == "values" and r.get("case") in ("resist", "default"):
            b = resist if r["case"] == "resist" else r["nam0"] + (1 if r["av"] in default_off else 0)
            out.append(f"{t} values {b} {b} 1")
        elif q == "values" and r.get("case") == "intelligence":
            out.append(f"{t} values {intel} {intel} 1")
        elif q == "placed":
            pred = A.relative_level(level, r["w6"], r["w8"], r["w10"]) or int(level * r["w6"] // 1000)
            out.append(f"{t} placed {pred + (1 if (r['role'], r['design_level']) in relative_off else 0)}")
        elif q == "change":
            s = attrs[r["av"]]
            before = f"{s[0] + s[2] - s[3]} {s[0]} 1"
            n = r["amount"]
            if r["op"] == "set":
                s[0] = n
            elif r["op"] == "damage":
                s[3] += n
            elif r["op"] == "mod":
                s[2] += n
            else:
                s[3] = max(0, s[3] - n)
            v = s[0] + s[2] - s[3] + (1 if r["case"] in change_off else 0)
            out.append(f"{t} change {before} {v} {s[0]} 1")
        elif q == "reward":
            gain = r["amount"] if r["direct"] else r["amount"] * (1 + 0.03 * intel)
            before = (xp, level)
            xp += gain + (5 if r["case"] in reward_off else 0)
            level = max(level, A.level_for_xp(xp))
            out.append(f"{t} reward {before[0]} {before[1]} {xp} {level}")
        elif q == "values" and r.get("set_to") is not None:
            out.append(f"{t} values {r['set_to']} {r['set_to']} 1")
        elif q == "values" and r.get("derived"):
            pt = [p for p in D.LEVEL_POINTS if p[0] == r["design_level"]][0]
            L, e, a, s = level, pt[1], pt[2], pt[3]
            x = dict(health=A.health_e1(L, e), ap=60 + 10 * a, cw=200 + 10 * s)[r["av"]]
            x += 3 if (r["av"], r["design_level"]) in derived_off else 0
            out.append(f"{t} values {x} {x} 1")
    return out


# ------------------------------------------------------------------------------------------- synthetic part E

def _track(t, avs, series, acts=(), end_count=0, dead=0):
    """series: list of (time, {role: (v, b)}); acts: (n, time, result)."""
    def fmt(vals):
        return " ".join(f"{D.E_INDEX[k]}:{v}:{b}:1" for k, (v, b) in vals.items() if k in avs)
    out = [f"{t} trkbegin 100.0 x -1 fs -1 | {fmt(series[0][1])}"]
    for n, at, res in acts:
        out.append(f"{t} act {n} {at} {res}")
    for at, vals in series[1:]:
        out.append(f"{t} trk {at} {at} x -1 fs -1 | {fmt(vals)}")
    out.append(f"{t} trkend {len(series)} {series[-1][0]} {end_count} {dead}")
    return out


def lines_e(modifier_layer=False, drift=False, ability_stays=False, stack="add", npc_eats=True, npc_off=(),
            addiction="model", seed=7):
    _, reads = D.steps("E", INPUTS, LOG)
    out = []
    full = {c: (100.0, 100.0) for c in D.CONDITIONS}
    damaged = {c: (100.0 - d, 100.0) for c, d in zip(D.CONDITIONS, D.LAYER_DAMAGE)}
    rng = random.Random(seed)
    for r in reads:
        t, q = r["tag"], r["question"]
        if r["function"] == "Player":
            out.append(f"{t} player 1 2 3 0 0 0 1"); continue
        if q in ("arm", "av", "remove"):
            out.append(f"{t} {q} 1"); continue
        if q == "adopt":
            out.append(f"{t} adopt 1 20 500 500"); continue
        if q == "track":
            case, avs = r["case"], r["avs"]
            if case == "start":
                vals = dict(full, health=(1000.0, 1000.0), knockdown=(0.0, 0.0))
                out += _track(t, avs, [(0.0, vals), (0.5, vals)])
            elif case == "layer_drift":
                later = dict(damaged, cond2=(damaged["cond2"][0] + (5 if drift else 0), 100.0))
                out += _track(t, avs, [(0.0, damaged), (3.0, later)])
            elif case == "layer_cast":
                after = {c: (v + 100.0 if modifier_layer else 100.0, b) for c, (v, b) in damaged.items()}
                out += _track(t, avs, [(0.0, dict(damaged, health=(1000.0, 1000.0))),
                                       (4.0, dict(after, health=(1000.0, 1000.0)))], acts=[(1, 0.01, "2 1")])
            elif case.startswith("ability"):
                held = (1.0, 0.0)
                out += _track(t, avs, [(0.0, dict(knockdown=(0.0, 0.0))), (1.0, dict(knockdown=held)),
                                       (4.0, dict(knockdown=held if ability_stays else (0.0, 0.0)))],
                              acts=[(1, 0.01, "3 1"), (2, 3.0, "5 1")])
            elif case.startswith("stack"):
                tot = dict(stack_a=60.0, stack_b=45.0)
                if case in ("stack_a", "stack_b"):
                    gain = tot[case]
                    acts = [(1, 0.01, "1 0 1 0")]
                else:
                    gain = {"add": 105.0, "first": tot["stack_a" if case == "stack_ab" else "stack_b"]}[stack]
                    acts = [(1, 0.01, "1 0 1 0"), (2, 2.0, "1 0 1 0")]
                out += _track(t, avs, [(0.0, dict(health=(700.0, 1000.0))), (r["seconds"], dict(health=(700.0 + gain, 1000.0)))],
                              acts=acts)
            elif case == "other_drift":
                out += _track(t, avs, [(0.0, dict(health=(200.0, 500.0))), (4.0, dict(health=(200.0, 500.0)))])
            elif case == "other_rate_item":
                gain = (40.0 if npc_eats else 0.0) + (10 if case in npc_off else 0)
                out += _track(t, avs, [(0.0, dict(health=(200.0, 500.0))), (14.0, dict(health=(200.0 + gain, 500.0)))],
                              acts=[(1, 0.01, "1 0 1 0" if npc_eats else "1 0 1 1")])
            elif case == "other_rate_spell":
                gain = 100.0 + (10 if case in npc_off else 0)
                out += _track(t, avs, [(0.0, dict(health=(240.0, 500.0))), (6.0, dict(health=(240.0 + gain, 500.0)))],
                              acts=[(1, 0.01, "2 1")])
            elif case == "other_instant":
                out += _track(t, avs, [(0.0, dict(health=(340.0, 500.0))),
                                       (4.0, dict(health=(500.0 - (10 if case in npc_off else 0), 500.0)))],
                              acts=[(1, 0.01, "2 1")])
            else:
                vals = dict(odds=(-70.0, -70.0), count=(0.0, 0.0), agility=(1.0, 1.0), charisma=(1.0, 1.0))
                out += _track(t, avs, [(0.0, vals), (0.5, vals)])
            continue
        if q == "dose":
            for c in range(r["n"]):
                out.append(f"{t} cure {c} 0 -70 -70 0 0 0 1")
                odds = -70.0
                for i in range(D.CYCLE_MAX):
                    p = min(1.0, max(0.0, odds / 65.0))
                    if addiction == "model":
                        hit = rng.random() < p
                    elif addiction == "never":
                        hit = False
                    else:   # always from the first dose on
                        hit = True
                    out.append(f"{t} dose {c} {i} 0 {int(hit)} 0 {int(hit)} {odds} {odds + 15} 1")
                    odds += 15
                    if hit:
                        break
            out.append(f"{t} doseend {r['n']} {r['n']} 1")
    return out


# ------------------------------------------------------------------------------------------------------ tests

class DesignTests(unittest.TestCase):
    def test_commands_and_safety(self):
        st, reads = D.steps("V", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertEqual([c for c in cmds if c.startswith("player.setlevel")],
                         [f"player.setlevel {p[0]}" for p in D.LEVEL_POINTS])
        self.assertEqual([p[0] for p in D.LEVEL_POINTS], sorted(p[0] for p in D.LEVEL_POINTS))   # setlevel never lowers
        self.assertFalse(any(c.startswith(("coc", "player.moveto", "placeatme", "player.placeatme")) for c in cmds))
        self.assertEqual(sum(1 for r in reads if r["question"] == "placed"),
                         sum(len(x["levels"]) for x in INPUTS["relative"]))
        # every Change and RewardXP alone in its batch
        for s in st:
            calls = [c for c in s.get("commands", []) if c.startswith("cgf")]
            if any(".change" in c.casefold() or ".rewardxp" in c.casefold() for c in calls):
                self.assertEqual(len([c for c in calls if ".mark" not in c.casefold()]), 1)
        st, reads = D.steps("E", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertEqual([c for c in cmds if "placeatme" in c], ["player.placeatme 00000801 1"])
        self.assertEqual(sum(1 for r in reads if r["question"] == "dose"), len(D.CYCLE_CALLS))
        self.assertEqual(reads[-2]["case"], "addiction_end")
        for part in D.PARTS:
            st, _ = D.steps(part, INPUTS, LOG)
            self.assertEqual(D.safety(st, part, INPUTS), [])
            self.assertTrue(st[-1].get("quit"))

    def test_commands_fit_the_closed_list(self):
        from experiment_core import validate_command
        for part in D.PARTS:
            st, _ = D.steps(part, INPUTS, LOG)
            for s in st:
                for c in s.get("commands", []):
                    validate_command(c)

    def test_safety_refuses(self):
        self.assertTrue(D.safety([dict(commands=["coc PlaceThree"])], "V", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.placeatme 00000801 1"])], "V", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.placeatme 00000802 1"])], "E", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.setlevel 45"])], "V", INPUTS))
        self.assertTrue(D.safety([dict(commands=["player.setav avhealth 1"])], "E", INPUTS))
        call = f'cgf "osp_probe.EfDose" "{LOG}" "k1" "Fallout4.esm" 1 2 3 4 5'
        self.assertTrue(D.safety([dict(commands=[call])], "V", INPUTS))
        self.assertEqual(D.safety([dict(commands=[call])], "E", INPUTS), [])
        call = f'cgf "osp_probe.SetGlobal" "{LOG}" "k1" "Fallout4.esm" 2304 1'
        self.assertTrue(D.safety([dict(commands=[call])], "E", INPUTS))

    def test_input_checks(self):
        def bad(inputs):
            with self.assertRaises(ValueError):
                D.steps("V", inputs, LOG)
        rel = json.loads(json.dumps(INPUTS["relative"])); rel[0]["levels"] = [45]
        bad(copy(relative=rel))
        rel = json.loads(json.dumps(INPUTS["relative"])); rel[0]["levels"] = [42]   # 42 x 750 not whole
        bad(copy(relative=rel))
        bad(copy(defaults=INPUTS["defaults"][:5]))
        d = json.loads(json.dumps(INPUTS["defaults"])); d[0]["nam0"] = 0.0
        bad(copy(defaults=d))
        f = json.loads(json.dumps(INPUTS["forms"])); f["stack_b"]["plugin"] = "Fallout4.esm"
        bad(copy(forms=f))
        f = json.loads(json.dumps(INPUTS["forms"])); f["wine"]["plugin"] = "DLCCoast.esm"
        bad(copy(forms=f))
        f = json.loads(json.dumps(INPUTS["forms"])); f["heal_limbs"]["entries"][0]["flags"] = 0x2
        bad(copy(forms=f))
        bad(copy(plugins={"Fallout4.esm": 0, "DLCCoast.esm": 3}))
        a = json.loads(json.dumps(INPUTS["avs"])); a["energy"]["nam0"] = 5.0
        bad(copy(avs=a))

    def test_describe_uses_the_per_batch_cost(self):
        d = D.describe(INPUTS)
        for p in D.PARTS:
            st, _ = D.steps(p, INPUTS, LOG)
            batches = sum(1 for s in st if "commands" in s)
            self.assertEqual(d[p]["batches"], batches)
            self.assertEqual(d[p]["expected_seconds"], int(-(-(D.wait_seconds(st) + 8 * batches + 300) // 1)))


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, prereg_sha=None, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf13.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf13", prepared=prepared, cf13_part=part, probe=pex, documents=tmp,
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
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf13", part, D.design_digest()))
            self.assertEqual(bool(e["probe"].get("extra")), part == "E")
        self.assertIn("cf13", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "hits"):
            self.plan("E", hits=False)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "pre-registration"):
            self.plan("V", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "fixed before the run"):
            self.plan("E", prereg_sha="1" * 64)

    def test_the_pinned_preregistration_is_the_file(self):
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        self.assertEqual(hashlib.sha256(prereg).hexdigest(), D.PREREGISTRATION_SHA256)
        self.assertIn(D.INPUTS_SHA256, prereg.decode())
        self.assertIn(D.design_digest(), prereg.decode())
        for rule in list(D.RULES_V.values()) + list(D.RULES_E.values()) + list(D.DROPPED):
            self.assertIn(rule, prereg.decode())

    def test_the_command_line_takes_cf13(self):
        def said(argv):
            err, out = io.StringIO(), io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(out):
                try:
                    harness.main(argv)
                except SystemExit:
                    pass
            return err.getvalue() + out.getvalue()
        self.assertNotIn("invalid choice", said(["CF13", "--cf13-part", "E", "--dry-run"]))
        self.assertIn("CF13-only", said(["CF9", "--cf13-part", "E", "--dry-run", "--probe", "build/x.pex"]))
        self.assertIn("invalid choice", said(["CF13", "--cf13-part", "C"]))


class PartVTests(unittest.TestCase):
    def test_all_confirm(self):
        a = analyse("V", lines_v())
        self.assertEqual(verdicts(a), {k: "confirmed" for k in D.RULES_V.values()})
        v = a["verdicts"]
        self.assertEqual(v[D.RULES_V["relative"]]["judged"], 20)
        self.assertEqual(v[D.RULES_V["natives"]]["judged"], 10)
        self.assertEqual(v[D.RULES_V["derived"]]["judged"], 18)
        self.assertEqual(v[D.RULES_V["caller"]]["judged"], 24)
        self.assertEqual(v[D.RULES_V["default"]]["judged"], 8)

    def test_resistances_not_removed_are_left_out(self):
        v = analyse("V", lines_v(resist=5.0))["verdicts"][D.RULES_V["default"]]
        self.assertEqual((v["judged"], v["verdict"]), (6, "confirmed"))

    def test_disagreements(self):
        a = analyse("V", lines_v(default_off=("d1", "d2"), relative_off=(("r1", 44),), change_off=("c0", "c4"),
                                 reward_off=("x2",), derived_off=(("health", 60), ("cw", 96))))
        self.assertEqual(verdicts(a), {D.RULES_V["default"]: "refuted", D.RULES_V["relative"]: "inconclusive",
                                       D.RULES_V["natives"]: "refuted", D.RULES_V["derived"]: "refuted",
                                       D.RULES_V["caller"]: "confirmed"})

    def test_a_level_not_set_moves_the_relative_prediction(self):
        a = analyse("V", lines_v(level_off=(44, 60)))
        v = a["verdicts"]
        self.assertEqual(v[D.RULES_V["caller"]]["verdict"], "refuted")
        self.assertEqual(v[D.RULES_V["relative"]]["verdict"], "confirmed")   # judged at the level read


class PartETests(unittest.TestCase):
    def test_damage_layer_and_model_confirm(self):
        a = analyse("E", lines_e())
        self.assertEqual(verdicts(a), {D.RULES_E["damage"]: "confirmed", D.RULES_E["modifier"]: "refuted",
                                       D.RULES_E["ability"]: "confirmed", D.RULES_E["stack"]: "confirmed",
                                       D.RULES_E["others"]: "confirmed", D.RULES_E["addiction"]: "confirmed"})
        x = a["verdicts"][D.RULES_E["addiction"]]
        self.assertEqual(x["cycles"], sum(D.CYCLE_CALLS))
        self.assertGreaterEqual(x["inner"], 40)

    def test_modifier_layer(self):
        v = verdicts(analyse("E", lines_e(modifier_layer=True)))
        self.assertEqual((v[D.RULES_E["damage"]], v[D.RULES_E["modifier"]]), ("refuted", "confirmed"))

    def test_drift_leaves_a_condition_out(self):
        x = analyse("E", lines_e(drift=True))["verdicts"][D.RULES_E["damage"]]
        self.assertEqual((x["judged"], x["verdict"]), (5, "confirmed"))

    def test_refutations(self):
        v = verdicts(analyse("E", lines_e(ability_stays=True, stack="first", npc_off=("other_rate_spell",
                                                                                    "other_instant"),
                                          addiction="always")))
        self.assertEqual((v[D.RULES_E["ability"]], v[D.RULES_E["stack"]], v[D.RULES_E["others"]],
                          v[D.RULES_E["addiction"]]), ("refuted", "refuted", "refuted", "refuted"))

    def test_never_addicted_refutes_at_p_one(self):
        x = analyse("E", lines_e(addiction="never"))["verdicts"][D.RULES_E["addiction"]]
        self.assertEqual(x["verdict"], "refuted")
        self.assertEqual(len(x["impossible"]), 3 * sum(D.CYCLE_CALLS))   # odds 65, 80, 95: p = 1

    def test_an_item_the_actor_does_not_eat_is_left_out(self):
        x = analyse("E", lines_e(npc_eats=False))["verdicts"][D.RULES_E["others"]]
        self.assertEqual((x["judged"], x["verdict"]), (2, "confirmed"))


if __name__ == "__main__":
    unittest.main()


class SummaryTests(unittest.TestCase):
    def run_of(self, folder, part, lines, success=True):
        folder.mkdir()
        write_run(folder, part, lines)
        plan = json.loads((folder/"plan.json").read_text())
        plan.update(plugin_installed_sha256="3" * 64, sequence_sha256="4" * 64)
        (folder/"plan.json").write_text(json.dumps(plan))
        (folder/"result.json").write_text(json.dumps(dict(success=success)))
        (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
        A.analyse(folder)
        return folder

    def test_part_v_alone_and_a_failed_part_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            d = Path(directory)
            v = self.run_of(d/"V", "V", lines_v())
            s = harness_result.build_cf13([v], "windows", "0123abc", "2026-12-13")
            self.assertEqual(harness_result.check(s), [])
            self.assertEqual(s["method"]["parts"], ["V"])
            self.assertEqual(set(s["verdicts"].values()), {"confirmed"})
            self.assertEqual(len(s["verdicts"]), 5)
            self.assertIn("Part E is absent", s["notes"])
            self.assertNotIn("Part V is absent", s["notes"])
            e = self.run_of(d/"E", "E", lines_e(), success=False)
            with self.assertRaisesRegex(ValueError, "not judged"):
                harness_result.build_cf13([v, e], "windows", "0123abc", "2026-12-13")
            with self.assertRaisesRegex(ValueError, "same CF13 part"):
                harness_result.build_cf13([v, v], "windows", "0123abc", "2026-12-13")


class ReviewTests(unittest.TestCase):
    def test_part_es_second_run_leaves_the_other_actor_rule_unjudged_only(self):
        import importlib
        b = importlib.import_module("batches.cf13")
        self.assertEqual(set(b.E2_NOT_JUDGED), {"effect_other_actors_v1"})
        self.assertTrue(set(b.E2_NOTES) <= set(D.RULES_E.values()))

