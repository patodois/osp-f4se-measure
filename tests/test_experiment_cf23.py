# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF23 (docs/cf23.md): the design's lines, early checks and safety, the input checks, the plan's pins, and the
analysis of synthetic probe logs from simulated games (the engine's model, and games that depart from it). Synthetic
records only."""
import copy
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import cf23_design as D
import analyze_cf23 as C
import pk1_design as P
import run_experiment as harness

LOG = "osp_" + "2" * 32


def ent(point, fn, value, priority=0, av=None, off_with=None, holds=True):
    return dict(point=point, fn=fn, value=value, priority=priority, rank=0, av=av, off_with=off_with,
                holds_for_item=holds, tab0=[], tab1=0)


def perk(i, entries=(), level=0, plugin="Fallout4.esm"):
    return dict(plugin=plugin, id=0x400 + i, level=level, ranks=1, own=0, next=None, entries=list(entries), ability=[])


PERKS = {r: perk(30 + n) for n, r in enumerate(P.PERK_ROLES)}
PERKS.update(
    mag_1=perk(1, [ent(29, 2, 10.0, off_with="mag_2"), ent(29, 2, 3.0, 1, holds=False)]),
    mag_2=perk(2, [ent(29, 2, 30.0, off_with="other")], level=9),
    mag_4=perk(3, [ent(29, 2, 150.0, 2), ent(30, 2, -2.0, 4)], level=40),
    mag_mul=perk(4, [ent(29, 3, 1.1)]),
    dur_1=perk(5, [ent(30, 3, 1.5, off_with="dur_2")]),
    dur_2=perk(6, [ent(30, 3, 2.0, off_with="other")], level=9),
    dur_av=perk(7, [ent(30, 14, 0.02, av="fn14_av")]))
INPUTS = dict(plugin="Fallout4.esm", start_cell="TestCell",
              avs={r: dict(plugin="Fallout4.esm", id=0x500 + i, edid="Av" + r) for i, r in enumerate(P.AV_INDEX)},
              attributes={r: "At" + r for r in P.ATTRIBUTE_ROLES}, perks=PERKS,
              item=dict(id=0x601, mag=60.0, dur=5, direction="down", av="rads"),
              scratch=dict(id=0x602, edid="TestScratch"),
              attacker=dict(base=0x701, weapon=0x702, base_damage=10.0),
              player_weapon=dict(id=0x703, ammo=0x704, base_damage=20.0), victim=0x705, player_outfit=0x706,
              settings={k: dict(physical=1.0) for k in ("factor", "exponent", "min_reduction", "max_reduction")})
ENGINE = dict(route=True, clamp=True, order="descending", tabs="holder", fn={}, rounding="exact")


class Game:
    """The player's rads under the item and the perks held: `sw` picks the route (modav lowered by the item), the
    stop at 0, the order, the tabs, the functions' readings and the duration's rounding."""

    def __init__(self, **sw):
        self.sw = dict(ENGINE, **sw)
        self.rads, self.fn14, self.held = 0.0, 0.0, []

    def doses(self, roles, starts):
        v = dict(tabs=self.sw["tabs"], order=self.sw["order"], fn=self.sw["fn"])
        p = C.predictions(INPUTS, roles, {"g": v}, self.fn14, self.sw["rounding"])["g"]
        return [(s, p["rate"], p["duration"]) for s in starts]

    def curve(self, start, doses, t):
        if not self.sw["route"]:
            return start
        v = start - sum(rate * max(0.0, min(t - s - 0.4, dur)) for s, rate, dur in doses if dur > 0)
        return max(v, 0.0) if self.sw["clamp"] else v

    def avs(self, roles, rads):
        out = []
        for r in roles:
            v = dict(rads=rads, health=10000.0 - max(rads, 0), fn14_av=self.fn14, endurance=1.0).get(r, 0.0)
            b = 10000.0 if r == "health" else 1.0 if r == "endurance" else 0.0
            out.append(f"{P.AV_INDEX[r]}:{v:.6f}:{b:.6f}:{(v / 10000.0 if r == 'health' else 1.0):.6f}")
        return " ".join(out)

    def track(self, r):
        t, roles, role = r["tag"], r["avs"], r.get("perk")
        has = lambda: f"xp {int(role in self.held)} fs -1" if role else "x -1 fs -1"
        if r.get("dur_av") is not None:
            self.fn14 = float(r["dur_av"])
        out = [f"{t} trkbegin 100.000 {has()} | {self.avs(roles, self.rads)}"]
        doses = []
        if r["action"] in (P.ADDPERK, P.REMOVEPERK):
            if r["action"] == P.ADDPERK:
                self.held.append(role)
            else:
                self.held.remove(role)
            out.append(f"{t} act 1 0.010 {r['action']} {int(role in self.held)}")
        elif r.get("item"):
            out.append(f"{t} act 1 0.010 1 0 1 0")
            doses = self.doses(r.get("roles") or [], [0.0] + ([r["at"]] if r.get("second") else []))
        else:
            out.append(f"{t} act 1 0.010 0")
        start, n = self.rads, int(r["seconds"] / 0.05)
        for k in range(1, n + 1):
            tt = k * 0.05
            if r.get("second") and abs(tt - r["at"]) < 0.025:
                out.append(f"{t} act 2 {tt:.3f} 1 0 1 0")
            out.append(f"{t} trk {tt:.3f} {tt + 0.002:.3f} {has()} | {self.avs(roles, self.curve(start, doses, tt))}")
        self.rads = self.curve(start, doses, r["seconds"])
        out.append(f"{t} trkend {n} {r['seconds']:.3f} 0 0")
        if r["case"].endswith("_pre"):
            self.rads += D.RADS_RAISE      # the console's modav after the read-back
        return out

    def lines(self, reads):
        out = []
        for r in reads:
            if r["question"] == "track":
                out += self.track(r)
            elif r["question"] in ("arm", "av"):
                out.append(f"{r['tag']} {'hitsarm 1' if r['question'] == 'arm' else 'hitsav 0 1'}")
            else:
                out.append(f"{r['tag']} status 0 0 0 0 100 100 -1 0 20 4096 8 0 1 0 0 0")
        return out


def analyse(game, inputs=INPUTS):
    st, reads = D.steps("A", inputs, LOG)
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        plan = dict(name="cf23", experiment=dict(name="cf23", part="A", design_version=D.VERSION,
                                                 design_sha256=D.design_digest(), inputs=inputs, reads=reads,
                                                 preregistration_sha256=D.PREREGISTRATION_SHA256,
                                                 inputs_sha256="3" * 64))
        (run/"plan.json").write_text(json.dumps(plan))
        (run/"probe.log").write_text("".join(f"[12/13/2026 - 09:00:00PM] osp {l}\n" for l in game.lines(reads)))
        return C.analyse(run)


def verdicts(a):
    return {k: v["verdict"] for k, v in a["verdicts"].items()}


class DesignTests(unittest.TestCase):
    def test_lines_checks_and_safety(self):
        st, reads = D.steps("A", INPUTS, LOG)
        self.assertEqual(D.safety(st, INPUTS), [])
        harness.check_early_steps(st)
        cmds = [c for s in st for c in s.get("commands", []) if not c.startswith("cgf")]
        self.assertEqual(cmds.count(f"player.modav Avrads {D.RADS_RAISE}"), len(D.CASES))
        self.assertFalse(any(("setav Avrads" in c or "forceav Avrads" in c) for c in cmds))
        checks = [s for s in st if "assert_value" in s]
        self.assertEqual(len(checks), 1 + len(D.CASES))
        control = next(r for r in reads if r.get("case") == D.CONTROL and r["question"] == "track")
        self.assertEqual(checks[0]["assert_value"], dict(tag=control["tag"], index=P.AV_INDEX["rads"],
                                                         min_fall=D.CONTROL_MIN_FALL, timeout_ms=D.EARLY_TIMEOUT_MS))
        clears = [r for r in reads if str(r.get("case", "")).endswith("_clear")]
        self.assertEqual([c["assert_value"]["tag"] for c in checks[1:]], [r["tag"] for r in clears])
        self.assertTrue(all(c["assert_value"]["max_end"] == D.CLEAR_END and c["assert_value"]["min_end"] == -D.CLEAR_END
                            for c in checks[1:]))
        # every perk taken before the clearing doses; the cases in PK1's order
        held = []
        for r in reads:
            if r["question"] == "track" and r.get("change") == "add":
                held.append(r["role"])
            if r["question"] == "track" and r.get("change") == "remove":
                held.remove(r["role"])
            if str(r.get("case", "")).endswith("_clear"):
                self.assertEqual(held, [])
        self.assertEqual([r["case"] for r in reads if r.get("item") and r.get("phase") != "clear"],
                         [c[0] for c in D.CASES])
        for bad in ("player.setav Avrads 500", "player.modav Avrads 900", "player.kill", "player.setav Avhealth 5"):
            self.assertTrue(D.safety([{"commands": [bad]}], INPUTS), bad)

    def test_input_checks(self):
        D.check_inputs(INPUTS)
        for change in (dict(item=dict(INPUTS["item"], mag=40.0)), dict(item=dict(INPUTS["item"], direction="up"))):
            with self.assertRaises(ValueError):
                D.check_inputs(dict(copy.deepcopy(INPUTS), **change))

    def test_pins(self):
        root = Path(__file__).resolve().parents[1]
        self.assertEqual(hashlib.sha256((root/D.PREREGISTRATION).read_bytes()).hexdigest(), D.PREREGISTRATION_SHA256)
        text = (root/D.PREREGISTRATION).read_text()
        self.assertIn(D.design_digest(), text)
        self.assertIn(D.INPUTS_SHA256, text)
        for rule in D.RULES.values():
            self.assertIn(rule, text)


class PlanTests(unittest.TestCase):
    def plan(self, hits=True):
        raw = json.dumps(INPUTS).encode()
        prereg = (harness.ROOT/D.PREREGISTRATION).read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf23.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf23", prepared=prepared, cf23_part="A", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", hashlib.sha256(raw).hexdigest()):
                return harness.prepare_plan(args)

    def test_plan(self):
        e = self.plan()["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf23", "A", D.design_digest()))
        self.assertEqual([x["script"] for x in e["probe"]["extra"]], ["osp_hits"])
        with self.assertRaisesRegex(ValueError, "osp_hits"):
            self.plan(hits=False)


class AnalysisTests(unittest.TestCase):
    def test_the_engine_model_confirms(self):
        a = analyse(Game())
        self.assertEqual(verdicts(a), {r: "confirmed" for r in D.RULES.values()})
        self.assertIsNone(a["reported"]["gate"].get("fails"))
        self.assertEqual(a["verdicts"][D.RULES["duration"]]["rounding"], ["applied"])

    def test_the_route_or_the_stop_at_zero_failing_judges_nothing(self):
        for game in (Game(route=False), Game(clamp=False)):
            a = analyse(game)
            self.assertTrue(a["reported"]["gate"]["fails"])
            self.assertEqual(set(verdicts(a).values()), {"inconclusive"})

    def test_departures(self):
        v = verdicts(analyse(Game(order="ascending")))
        self.assertEqual(v[D.RULES["order"]], "corrected")
        v = verdicts(analyse(Game(order="descending_ties_reversed")))
        self.assertEqual(v[D.RULES["order"]], "corrected")
        v = verdicts(analyse(Game(tabs="ignored")))
        self.assertEqual(v[D.RULES["tab"]], "corrected")
        a = analyse(Game(fn={14: "times"}))
        self.assertEqual(a["verdicts"][D.RULES["fn14"]].get("model"), "times")    # dur_av_0 read as a total of 0
        a = analyse(Game(fn={2: "set"}))
        self.assertEqual(a["verdicts"][D.RULES["add"]].get("model"), "set")
        a = analyse(Game(rounding="floor"))
        self.assertEqual(a["verdicts"][D.RULES["duration"]]["verdict"], "confirmed")
        self.assertEqual(a["verdicts"][D.RULES["duration"]]["rounding"], ["applied_floor"])
        self.assertEqual(a["verdicts"][D.RULES["fn14"]]["verdict"], "confirmed")
        self.assertEqual(a["verdicts"][D.RULES["fn14"]]["rounding"], "floor")


if __name__ == "__main__":
    unittest.main()


# ---------------------------------------------------------------------------- part R, the route pilot
INPUTS_R = dict(copy.deepcopy(INPUTS), item_effect=dict(plugin="Fallout4.esm", id=0x603),
                raisers=dict(small=dict(plugin="Fallout4.esm", id=0x604, mag=12.0, dur=0),
                             large=dict(plugin="Fallout4.esm", id=0x605, mag=20.0, dur=0)))


class PilotGame:
    """Three layers of the rads: the console's modav (`fixed`), its damageav (`dmg`), the raisers' entries (`eff`).
    The item lowers `eff` (and `dmg` when `item_lowers_damage`) at its rate for its duration, down to 0; the
    console's use applies it only when `console_uses`."""

    def __init__(self, item_lowers_damage=False, console_uses=True):
        self.lowers_damage, self.console_uses = item_lowers_damage, console_uses
        self.fixed = self.dmg = self.eff = 0.0
        self.effect_until = -1.0

    def rads(self):
        return self.fixed + self.dmg + self.eff

    def line(self, roles, has):
        r = self.rads()
        avs = " ".join(f"{P.AV_INDEX[x]}:{(r if x == 'rads' else 10000.0 - r):.6f}:"
                       f"{(10000.0 if x == 'health' else 0.0):.6f}:1.000000" for x in roles)
        return f"me {int(has)} fs -1 | {avs}"

    def lower(self, dt):
        cut = min(self.eff, 60.0 * dt)
        self.eff -= cut
        if self.lowers_damage:
            self.dmg -= min(self.dmg, 60.0 * dt - cut)

    def track(self, r):
        t, case, way = r["tag"], r["case"], r.get("way")
        if r.get("phase") == "use" and way in ("R1", "R2"):
            if way == "R1":
                self.fixed += D.RADS_RAISE
            else:
                self.dmg += D.RADS_RAISE
        if r.get("phase") == "clear" and way in ("R1", "R2"):
            if way == "R1":
                self.fixed -= D.RADS_RAISE
            else:
                self.dmg = max(0.0, self.dmg - D.RADS_RAISE)
        uses = []
        if "_dose" in case:
            self.eff += INPUTS_R["raisers"]["small" if way == "R3" else "large"]["mag"]
        elif r["action"] == P.CONSUME:
            uses = [0.0] + ([r["at"]] if r.get("second") else [])
        elif r.get("phase") == "use" and self.console_uses:
            uses = [(D.U2_LEAD_MS if way in ("R1", "R2") else D.DOSE_LEAD_MS) / 1000 + 7.6]
        out = [f"{t} trkbegin 100.000 {self.line(r['avs'], False)}"]
        if r["action"] == P.CONSUME:
            out.append(f"{t} act 1 0.010 1 0 1 0")
        start, n, on_from = 0.0, int(r["seconds"] / 0.05), None
        for k in range(1, n + 1):
            tt = k * 0.05
            for u in uses:
                if abs(tt - u - 0.4) < 0.025:
                    self.effect_until = tt + 5.0
                    on_from = tt
            if on_from is not None and tt <= self.effect_until:
                self.lower(0.05)
            on = on_from is not None and tt <= self.effect_until
            out.append(f"{t} trk {tt:.3f} {tt + 0.002:.3f} {self.line(r['avs'], on)}")
        count = 0 if (r["action"] == P.CONSUME or self.console_uses or r.get("phase") != "use") else 1
        out.append(f"{t} trkend {n} {r['seconds']:.3f} {count} 0")
        return out

    def lines(self, reads):
        out = []
        for r in reads:
            if r["question"] == "track":
                out += self.track(r)
            elif r["question"] in ("arm", "av"):
                out.append(f"{r['tag']} {'hitsarm 1' if r['question'] == 'arm' else 'hitsav 0 1'}")
            else:
                out.append(f"{r['tag']} status 0 0 0 0 100 100 -1 0 20 4096 8 0 1 0 0 0")
        return out


def analyse_r(game):
    st, reads = D.steps("R", INPUTS_R, LOG)
    with tempfile.TemporaryDirectory() as tmp:
        run = Path(tmp)
        plan = dict(name="cf23", experiment=dict(name="cf23", part="R", design_version=D.R_VERSION,
                                                 design_sha256=D.design_digest("R"), inputs=INPUTS_R, reads=reads,
                                                 preregistration_sha256=D.R_PROTOCOL_SHA256, inputs_sha256="3" * 64))
        (run/"plan.json").write_text(json.dumps(plan))
        (run/"probe.log").write_text("".join(f"[12/13/2026 - 09:00:00PM] osp {l}\n" for l in game.lines(reads)))
        return C.analyse(run)


class PilotTests(unittest.TestCase):
    def test_steps_and_safety(self):
        st, reads = D.steps("R", INPUTS_R, LOG)
        self.assertEqual(D.safety(st, INPUTS_R, "R"), [])
        self.assertEqual(len(reads), 88)
        lines = [c for s in st for c in s.get("commands", [])]
        for want in ("player.modav Avrads 500", "player.modav Avrads -500", "player.damageav Avrads -500",
                     "player.damageav Avrads 500", "player.additem 00000601 1", "player.equipitem 00000601"):
            self.assertIn(want, lines)
        self.assertTrue(D.safety([{"commands": ["player.damageav Avrads -500"]}], INPUTS_R, "A"))
        self.assertTrue(D.safety([{"commands": ["player.additem 00000604 1"]}], INPUTS_R, "R"))
        uses = [r for r in reads if r.get("phase") == "use"]
        self.assertEqual([r["case"] for r in uses], [r + u for r in D.RAISES for u in D.USES])
        effect = INPUTS_R["item_effect"]["id"]
        for r in uses:
            call = next(c for s in st for c in s.get("commands", []) if f'"{r["tag"]}"' in c)
            self.assertEqual(call.split()[-2], str(effect))      # the item's magic effect, the extra form
        doses = [r for r in reads if "_dose" in r.get("case", "")]
        self.assertEqual(len(doses), 2 * (D.R3_DOSES + D.R4_DOSES))
        # Part A is unchanged by part R.
        self.assertEqual(D.steps("A", INPUTS, LOG)[1][-1]["tag"], "k72")
        self.assertLess(D.describe(INPUTS_R, ("R",), batch_cost=7.6, launch=90)["R"]["expected_seconds"], 12 * 60)

    def test_input_checks(self):
        D.check_inputs_r(INPUTS_R)
        for change in (dict(item_effect={}), dict(item_effect=dict(plugin="Other.esm", id=1)),
                       dict(raisers=dict(INPUTS_R["raisers"], large=dict(INPUTS_R["raisers"]["large"], mag=19.0))),
                       dict(raisers=dict(INPUTS_R["raisers"], small=dict(INPUTS_R["raisers"]["small"], dur=5)))):
            with self.assertRaises(ValueError):
                D.check_inputs_r(dict(copy.deepcopy(INPUTS_R), **change))

    def test_pins(self):
        root = Path(__file__).resolve().parents[1]
        text = (root/D.R_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), D.R_PROTOCOL_SHA256)
        self.assertIn(D.design_digest("R"), text.decode())
        self.assertIn(D.R_INPUTS_SHA256, text.decode())

    def test_plan(self):
        raw = json.dumps(INPUTS_R).encode()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"cf23r.json").write_bytes(raw)
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex"); (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf23", prepared=prepared, cf23_part="R", probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "R_INPUTS_SHA256", hashlib.sha256(raw).hexdigest()):
                e = harness.prepare_plan(args)["experiment"]
            self.assertEqual((e["part"], e["preregistration_sha256"], len(e["reads"])), ("R", D.R_PROTOCOL_SHA256, 88))
            self.assertEqual([x["script"] for x in e["probe"]["extra"]], ["osp_hits"])
            (prepared/"cf23r.json").write_bytes(raw + b" ")
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "R_INPUTS_SHA256", hashlib.sha256(raw).hexdigest()):
                with self.assertRaisesRegex(ValueError, "cf23r.json"):
                    harness.prepare_plan(args)

    def test_the_report(self):
        a = analyse_r(PilotGame())
        rp = a["route_pilot"]
        self.assertNotIn("verdicts", a)
        self.assertEqual(rp["lowered"], ["R3U1", "R3U2", "R4U1", "R4U2"])
        r4 = rp["cells"]["R4U1"]
        self.assertAlmostEqual(r4["start"], 420.0)
        self.assertAlmostEqual(r4["fall"], 300.0, delta=4)
        self.assertAlmostEqual(r4["rate_while_on"], 60.0, delta=3)
        self.assertTrue(r4["used"])
        self.assertEqual(r4["doses"], dict(asked=D.R4_DOSES, consumed=D.R4_DOSES))
        self.assertAlmostEqual(r4["clear_end"], 0.0)
        r1 = rp["cells"]["R1U1"]
        self.assertAlmostEqual(r1["start"], 500.0)
        self.assertEqual((r1["fall"], r1["lowered"], r1["clear_end"]), (0.0, False, 0.0))
        self.assertIsNotNone(r1["effect_on"])
        a = analyse_r(PilotGame(item_lowers_damage=True, console_uses=False))
        self.assertEqual(a["route_pilot"]["lowered"], ["R2U1", "R3U1", "R4U1"])
        self.assertFalse(a["route_pilot"]["cells"]["R4U2"]["used"])
