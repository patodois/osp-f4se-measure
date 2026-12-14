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
