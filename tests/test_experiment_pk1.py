# SPDX-License-Identifier: MIT OR Apache-2.0
"""PK1 (docs/pk1.md): the design's commands and their closed patterns, the private input's checks, the plan, the
predictions' arithmetic by hand, and the analysis of synthetic logs from simulated games (one that follows every
engine rule, one that follows other named candidates, one that enforces requirements). Synthetic records only."""
import contextlib
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import pk1_design
import analyze_pk1
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def ent(point, fn, value, priority=0, rank=0, av=None, off_with=None, holds=True):
    return dict(point=point, fn=fn, value=value, priority=priority, rank=rank, av=av, off_with=off_with,
                holds_for_item=holds, tab0=[], tab1=0)


def perk(i, entries=(), ability=(), level=0, plugin="Fallout4.esm"):
    return dict(plugin=plugin, id=0x400 + i, level=level, ranks=1, own=0, next=None, entries=list(entries),
                ability=list(ability))


def ab(av, mag, arch, detrimental=False):
    return dict(av=av, mag=mag, arch=arch, detrimental=detrimental, conds=0)


PERKS = dict(
    mag_1=perk(1, [ent(29, 2, 10.0, off_with="mag_2"), ent(29, 2, 3.0, 1, holds=False)]),
    mag_2=perk(2, [ent(29, 2, 30.0, off_with="other")], level=9),
    mag_4=perk(3, [ent(29, 2, 150.0, 2), ent(30, 2, -1.0, 4)], level=40),
    mag_mul=perk(4, [ent(29, 3, 1.1)]),
    dur_1=perk(5, [ent(30, 3, 1.5, off_with="dur_2")]),
    dur_2=perk(6, [ent(30, 3, 2.0, off_with="other")], level=9),
    dur_av=perk(7, [ent(30, 14, 0.02, av="fn14_av")]),
    req_level=perk(8, [ent(35, 3, 1.4)], level=20),
    req_own=dict(perk(9, ability=[ab("health", 15.0, 34)]), own=1),
    ab34=perk(10, [ent(22, 3, 1.2)], [ab("agility", 3.0, 34), ab("endurance", 3.0, 34)]),
    ab0=perk(11, ability=[ab("ab0_av", 0.2, 0, True)]),
    set_ab=perk(12, [ent(36, 1, 10.0, 1)], [ab("set_ab_av", 1.0, 0)], plugin="Other.esm"),
    xp_a=perk(13, [ent(22, 3, 1.2)]),
    xp_b=perk(14, [ent(22, 3, 1.1)]),
    taken_mul=perk(15, [ent(36, 3, 0.4)]),
    taken_mul_late=perk(16, [ent(36, 3, 1.5, 90)]),
    taken_av=perk(17, [ent(36, 13, 1.0, 3, av="fn13_av")], plugin="Other.esm"),
    dealt_mul=perk(18, [ent(35, 3, 1.3)]),
    dealt_mul2=perk(19, [ent(35, 3, 3.0)]),
    dealt_set=perk(20, [ent(35, 1, 500.0)]),
    dealt_mul_late=perk(21, [ent(35, 3, 1.4, 20), ent(36, 3, 0.5, 120)], plugin="Other.esm"),
    rank=perk(22, [ent(35, 3, 1.0 + 0.1 * (k + 1), rank=k) for k in range(5)]))
SETTINGS = {k: dict(physical=v) for k, v in (("factor", 0.15), ("exponent", 0.365), ("min_reduction", 0.05),
                                             ("max_reduction", 0.99))}
INPUTS = dict(plugin="Fallout4.esm", start_cell="TestCell",
              avs={r: dict(plugin="Other.esm" if r == "fn13_av" else "Fallout4.esm", id=0x500 + i, edid="Av" + r)
                   for i, r in enumerate(pk1_design.AV_INDEX)},
              attributes={r: "At" + r for r in pk1_design.ATTRIBUTE_ROLES}, perks=PERKS,
              item=dict(id=0x601, mag=50.0, dur=4, direction="down", av="rads"),
              scratch=dict(id=0x602, edid="TestScratch"),
              attacker=dict(base=0x701, weapon=0x702, base_damage=10.0),
              player_weapon=dict(id=0x703, ammo=0x704, base_damage=20.0), victim=0x705, player_outfit=0x706,
              settings=SETTINGS)


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in pk1_design.PARTS:
            steps, reads = pk1_design.steps(part, INPUTS, LOG)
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
            for s in steps:
                cs = [c for c in s.get("commands", []) if '"osp_probe.Mark"' not in c]
                probe = [c for c in cs if c.startswith("cgf ")]
                # A console change is never in a batch with a probe call (one read, one batch).
                if probe:
                    self.assertEqual(probe, cs, s)
                changers = [c for c in probe if re.search(
                    r'"osp_probe\.(EfTrack|Spawn|FireAt|Watch|RewardXP|Remove|Adopt|GlobalValue)"', c)]
                if changers:
                    self.assertEqual(len(probe), 1, s)
            # An EfTrack, Watch or FireAt call is followed by a wait longer than it runs.
            for i, s in enumerate(steps):
                for c in s.get("commands", []):
                    m = re.search(r'"osp_probe\.(EfTrack|Watch|FireAt)"', c)
                    if not m:
                        continue
                    words = c.split()
                    need = {"EfTrack": lambda: int(words[-3]) * 1000 + 5000,
                            "Watch": lambda: int(words[-1]) * 1000 + 5000,
                            "FireAt": lambda: int(words[-2]) * 1600 + 3000}[m.group(1)]()
                    waited, j = 0, i + 1
                    while j < len(steps) and "wait_ms" in steps[j]:
                        waited, j = waited + steps[j]["wait_ms"], j + 1
                    self.assertGreaterEqual(waited, need, c)

    def test_parts(self):
        names = {p: pk1_design.case_names(p) for p in pk1_design.PARTS}
        for case in ("req_mag_4", "req_level", "req_own", "req_rank_before", "fn277", "ab34_held", "ab34_removed",
                     "life_held", "ab0", "set_ability", "xp_control", "xp_a", "xp_a_direct", "xp_ab"):
            self.assertIn(case, names["A"])
        for case, *_ in pk1_design.ITEM_CASES:
            self.assertIn(case, names["A"])
        for case in ("taken_control_r0", "taken_control_r50", "taken_mul_r50", "taken_set_r50", "taken_set_mul_r0",
                     "taken_set_mul_late_r0", "taken_av_0", "taken_av_1", "placed_add", "placed_r50", "placed_probe+"):
            self.assertIn(case, names["B"])
        for case in ("dealt_control_r200", "dealt_mul_r200", "dealt_both_r0", "dealt_set_r200",
                     "dealt_set_mul_late_r0", "rank_3", "rank_console_2", "dealt_control_end_r0"):
            self.assertIn(case, names["C"])
        self.assertLess(set(names["P"]) - {"end"}, set(names["A"]) | set(names["B"]) | set(names["C"]) |
                        {"dealt_console+", "dealt_console-", "rank-1"})
        steps, reads = pk1_design.steps("B", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertIn("addperk 00000412", commands)               # the placed attacker, by the console's pick
        i = commands.index("addperk 00000412")
        self.assertEqual(commands[i - 1], "picklastref")
        give = next(r for r in reads if r.get("case") == "set_ab+")
        self.assertIn(f'cgf "osp_probe.EfTrack" "{LOG}" "{give["tag"]}" "Other.esm" 0 6 1 {0x40C} '
                      f'{(1 << 12) + (1 << 18)}', commands)        # a second master's perk by the probe
        steps, reads = pk1_design.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertIn("set TestScratch to player.getbasevalue Avendurance", commands)
        item = next(r for r in reads if r.get("case") == "item_mag_4_mul")
        self.assertEqual((item["roles"], item["held"], item["perk"]), (["mag_4", "mag_mul"], ["mag_4", "mag_mul"],
                                                                       "mag_4"))
        x = next(r for r in reads if r.get("case") == "xp_ab")
        self.assertEqual(x["held"], ["xp_a", "xp_b"])

    def test_refusals(self):
        def bad(change, part="A"):
            data = json.loads(json.dumps(INPUTS))
            change(data)
            with self.assertRaises(ValueError):
                pk1_design.steps(part, data, LOG)
        bad(lambda d: d.update(plugin="other.esm"))
        bad(lambda d: d.update(start_cell="bad name"))
        bad(lambda d: d["avs"].pop("rads"))
        bad(lambda d: d["perks"].pop("rank"))
        bad(lambda d: d["perks"]["mag_1"].update(plugin="Other.esm"))     # shares the item's call
        bad(lambda d: d["perks"]["dealt_mul"].update(plugin="Other.esm"))   # the console names it
        bad(lambda d: d["perks"]["mag_mul"]["entries"][0].update(fn=5))
        bad(lambda d: d["perks"]["dur_av"]["entries"][0].update(av="luck"))
        bad(lambda d: d["perks"]["ab0"]["ability"][0].update(arch=7))
        bad(lambda d: d["item"].update(dur=4.5))
        bad(lambda d: d["settings"]["factor"].pop("physical"))
        with self.assertRaises(ValueError):
            pk1_design.steps("D", INPUTS, LOG)
        for good in ("set g to player.getbasevalue endurance", "set g to player.getvalue endurance",
                     "addperk 0000abcd", "removeperk 0000abcd", "player.addperk 0000abcd"):
            core.validate_command(good)
        for bad_command in ("set g to player.getbasevalue 0000abcd", "addperk endurance", "setperkpoints 3",
                            "set g to getvalue endurance x"):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class PlanTests(unittest.TestCase):
    def plan(self, part, hits=True):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"pk1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="pk1", prepared=prepared, pk1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("C")
        e_ = plan["experiment"]
        self.assertEqual((e_["name"], e_["part"], e_["design_sha256"]), ("pk1", "C", pk1_design.design_digest()))
        self.assertEqual(e_["probe"]["log"], "osp_" + plan["token"])
        self.assertEqual([x["script"] for x in e_["probe"]["extra"]], ["osp_hits"])
        self.assertIn("pk1", harness.PROBE_EXPERIMENTS)
        with self.assertRaises(ValueError):
            self.plan("P", hits=False)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["EF1", "--pk1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["PK1", "--dry-run"])  # no --probe


class ArithmeticTests(unittest.TestCase):
    """The predictions by hand, on the synthetic records."""

    def test_order(self):
        es = analyze_pk1.entries(INPUTS, ["mag_4", "mag_mul"], 29, item=True)
        self.assertAlmostEqual(analyze_pk1.apply(50.0, es, "ascending"), 50 * 1.1 + 150)      # mag_mul first (0 < 2)
        self.assertAlmostEqual(analyze_pk1.apply(50.0, es, "descending"), (50 + 150) * 1.1)
        self.assertAlmostEqual(analyze_pk1.apply(50.0, es, "set_add_first"), (50 + 150) * 1.1)
        es = analyze_pk1.entries(INPUTS, ["set_ab", "taken_mul"], 36)
        self.assertAlmostEqual(analyze_pk1.apply(6.0, es, "ascending"), 10.0)      # x0.4 (0), then set (1)
        self.assertAlmostEqual(analyze_pk1.apply(6.0, es, "descending"), 4.0)
        es = analyze_pk1.entries(INPUTS, ["set_ab", "taken_mul_late"], 36)
        self.assertAlmostEqual(analyze_pk1.apply(6.0, es, "ascending"), 15.0)      # set (1), then x1.5 (90)
        self.assertAlmostEqual(analyze_pk1.apply(6.0, es, "multiply_first"), 10.0)
        es = analyze_pk1.entries(INPUTS, ["mag_1", "mag_mul"], 29, item=True)       # a tie at priority 0
        self.assertAlmostEqual(analyze_pk1.apply(50.0, es, "ascending"), (50 + 10) * 1.1)   # by perk: mag_1 first

    def test_tabs_ranks_functions(self):
        self.assertEqual([e["value"] for e in analyze_pk1.entries(INPUTS, ["mag_1", "mag_2"], 29, item=True)],
                         [30.0])
        self.assertEqual(len(analyze_pk1.entries(INPUTS, ["mag_1", "mag_2"], 29, "ignored", item=True)), 2)
        self.assertEqual([e["value"] for e in analyze_pk1.entries(INPUTS, ["rank"] * 3, 35)], [1.3])
        self.assertEqual([e["value"] for e in analyze_pk1.entries(INPUTS, ["rank"] * 3, 35, rank={"rank": "same"})],
                         [1.1])
        self.assertEqual(len(analyze_pk1.entries(INPUTS, ["rank"] * 3, 35, rank={"rank": "cumulative"})), 3)
        es = analyze_pk1.entries(INPUTS, ["dur_av"], 30, item=True)
        self.assertAlmostEqual(analyze_pk1.apply(4.0, es, av={"fn14_av": 50}), 8.0)
        self.assertAlmostEqual(analyze_pk1.apply(4.0, es, fn={14: "times"}, av={"fn14_av": 50}), 4.0)
        self.assertAlmostEqual(analyze_pk1.apply(4.0, es, fn={14: "plus"}, av={"fn14_av": 50}), 5.0)
        p = analyze_pk1.item_predictions(INPUTS, ["dur_1", "mag_4"], {"a": {}, "d": {"order": "descending"}})
        self.assertAlmostEqual(p["a"]["duration"], 4 * 1.5 - 1)
        self.assertAlmostEqual(p["d"]["duration"], (4 - 1) * 1.5)
        self.assertAlmostEqual(p["a"]["total"], min(200 * 5, pk1_design.RADS_START))   # design 3: cut at 0

    def test_verdict(self):
        c = lambda *fits: dict(fits=list(fits))
        self.assertEqual(analyze_pk1.verdict({"a": c("x", "y"), "b": c("x")}, "x", ("y",))["verdict"], "confirmed")
        self.assertEqual(analyze_pk1.verdict({"a": c("y")}, "x", ("y",))["verdict"], "corrected")
        self.assertEqual(analyze_pk1.verdict({"a": c("x", "y")}, "x", ("y",))["verdict"], "inconclusive")
        self.assertEqual(analyze_pk1.verdict({"a": c("x"), "b": c("y")}, "x", ("y",))["verdict"], "inconclusive")
        self.assertEqual(analyze_pk1.verdict({"a": c("x"), "b": c()}, "x", ("y",))["verdict"], "unexplained")
        self.assertEqual(analyze_pk1.verdict({"a": dict(left_out="why")}, "x", ("y",))["verdict"], "inconclusive")


# ---------------------------------------------------------------------------- a simulated game

ENGINE = dict(dealt="pre", taken="post", order="ascending", tabs="holder", rank="equal", fn14="one_plus",
              fn13="times", xp="after", req="free", ability="modifier", ab34="modifier", removal="gone",
              fn277="base", placed=True)
OTHER = dict(dealt="post", taken="pre", order="descending", tabs="ignored", rank="same", fn14="plus",
             fn13="one_plus", xp="factor", req="free", ability="base", ab34="base", removal="stays",
             fn277="value", placed=False)
ENFORCED = dict(ENGINE, req="enforced")
FACTOR = 2.0          # the player's shots: the loss is FACTOR * D * m (DM1)
NPC_D = 0.825         # the attacker's D per point of its weapon's base damage (DM1)


def m(d, r):
    return analyze_pk1.multiplier("physical", d, r, SETTINGS, "multiplier")


class Game:
    def __init__(self, sw):
        self.sw = sw
        self.held = {0: [], 1: []}
        self.av = {r: [0.0, 0.0] for r in pk1_design.AV_INDEX}
        for r, v in (("health", 1000.0), ("intelligence", 1.0), ("endurance", 1.0), ("agility", 1.0),
                     ("ab0_av", 1.0), ("xp", 0.0)):
            self.av[r] = [v, v]
        self.stuck = {}
        self.fn14_av, self.fn13_av = 0.0, 0.0
        self.global_ = 0.0

    def ability_delta(self):
        out = {}
        for role in dict.fromkeys(self.held[0]):
            for a in PERKS[role]["ability"]:
                how = self.sw["ab34"] if a["arch"] == 34 else self.sw["ability"]
                s = (-1 if a["detrimental"] else 1) * a["mag"]
                if how == "none":
                    continue
                d = out.setdefault(a["av"], [0.0, 0.0])
                d[0] += s
                if how == "base":
                    d[1] += s
        for k, (dv, db) in self.stuck.items():
            d = out.setdefault(k, [0.0, 0.0])
            d[0] += dv
            d[1] += db
        return out

    def value(self, role):
        d = self.ability_delta().get(role, [0.0, 0.0])
        return self.av[role][0] + d[0], self.av[role][1] + d[1]

    def act(self, action, role, slot):
        if action == pk1_design.ADDPERK:
            if self.sw["req"] == "enforced" and (PERKS[role]["level"] > 1 or PERKS[role]["own"]):
                return
            self.held[slot].append(role)
        elif action == pk1_design.REMOVEPERK and role in self.held[slot]:
            if self.sw["removal"] == "stays" and slot == 0:
                for a in PERKS[role]["ability"]:
                    how = self.sw["ab34"] if a["arch"] == 34 else self.sw["ability"]
                    if how != "none":
                        s = (-1 if a["detrimental"] else 1) * a["mag"]
                        d = self.stuck.setdefault(a["av"], [0.0, 0.0])
                        d[0] += s
                        d[1] += s if how == "base" else 0.0
            self.held[slot] = [x for x in self.held[slot] if x != role]

    def avs_text(self, roles, slot, extra=None):
        out = []
        for r in roles:
            v, b = self.value(r) if slot == 0 else (1000.0, 1000.0)
            if extra and r in extra:
                v = extra[r]
            out.append(f"{pk1_design.AV_INDEX[r]}:{v:.6f}:{b:.6f}:{(v / b if b else 1.0):.6f}")
        return " ".join(out)

    def has_text(self, role, slot):
        return f"xp {int(role in self.held[slot])} fs -1" if role else "x -1 fs -1"

    def item_curve(self, roles, t):
        sw = self.sw
        it = INPUTS["item"]
        av = {"fn14_av": self.fn14_av}
        fn = {14: sw["fn14"]}
        mag = analyze_pk1.apply(it["mag"], analyze_pk1.entries(INPUTS, roles, 29, sw["tabs"], item=True),
                                sw["order"], fn, av)
        dur = analyze_pk1.apply(it["dur"], analyze_pk1.entries(INPUTS, roles, 30, sw["tabs"], item=True),
                                sw["order"], fn, av)
        return max(0.0, pk1_design.RADS_START - mag * max(0.0, min(t - 0.4, dur)))

    def track(self, r, clock):
        t, out = r["tag"], []
        slot, role = r["slot"], r.get("perk")
        roles = r["avs"]
        case = r["case"]
        if case == "attributes":
            for a in ("intelligence", "endurance", "agility"):
                self.av[a] = [5.0, 5.0]
        if case in ("taken_av+", "taken_av_read"):
            self.fn13_av = float(pk1_design.TAKEN_AV[0 if case == "taken_av+" else 1])
        if r.get("dur_av") is not None:
            self.fn14_av = float(r["dur_av"])
        extra = {}
        item = r.get("item")
        if item:   # rads take a share of health (pilot 2): at RADS_START, health's value falls by that share
            extra = {"rads": pk1_design.RADS_START,
                     "health": self.av["health"][0] * (1 - pk1_design.RADS_START / pk1_design.RADS_LETHAL)}
        if "fn14_av" in roles:
            extra["fn14_av"] = self.fn14_av
        if "fn13_av" in roles:
            extra["fn13_av"] = self.fn13_av
        out.append(f"{t} trkbegin {clock:.3f} {self.has_text(role, slot)} | {self.avs_text(roles, slot, extra)}")
        if r["action"] in (pk1_design.ADDPERK, pk1_design.REMOVEPERK):
            self.act(r["action"], role, slot)
            out.append(f"{t} act 1 0.010 {r['action']} {int(role in self.held[slot])}")
        elif item:
            out.append(f"{t} act 1 0.010 1 0 1 0")
        else:
            out.append(f"{t} act 1 0.010 0")
        done2 = not r.get("second")
        n = int(r["seconds"] / 0.05)
        for k in range(1, n + 1):
            tt = k * 0.05
            if not done2 and tt >= r["at"]:
                self.act(r["second"], role, slot)
                out.append(f"{t} act 2 {tt:.3f} {r['second']} {int(role in self.held[slot])}")
                done2 = True
            if item:
                extra["rads"] = self.item_curve(r["roles"], tt)
            out.append(f"{t} trk {tt:.3f} {tt + 0.002:.3f} {self.has_text(role, slot)} | "
                       f"{self.avs_text(roles, slot, extra)}")
        out.append(f"{t} trkend {n} {r['seconds']:.3f} 0 0")
        return out

    def global_line(self, r):
        if r["phase"].endswith("sentinel"):
            v = pk1_design.SENTINEL
        elif r["phase"] == "held value":
            v = self.value("endurance")[0]
        elif r["phase"] == "held":
            v = self.value("endurance")[1 if self.sw["fn277"] == "base" else 0]
        else:
            v = self.value("endurance")[1]
        return f"{r['tag']} global {float(v):.6f}"

    def xp(self, r):
        sw = self.sw
        n, f = r["amount"], 1 + 0.03 * self.value("intelligence")[0]
        es = analyze_pk1.entries(INPUTS, self.held[0], 22)
        k = analyze_pk1.apply(1.0, es)
        ex = sum(e["value"] - 1 for e in es)
        if r["direct"]:
            gain = n * k if sw["xp"] == "after" else n * (1 + ex)
        else:
            gain = n * f * k if sw["xp"] == "after" else n * (f + ex)
        b = self.av["xp"][0]
        self.av["xp"][0] += gain
        return f"{r['tag']} reward {b:.6f} 1 {self.av['xp'][0]:.6f} 1"

    def hit_loss(self, r):
        sw = self.sw
        dr = r["resist"]["dr"]
        d = NPC_D * INPUTS["attacker"]["base_damage"]
        att = analyze_pk1.entries(INPUTS, self.held[1], 35) if sw["placed"] else []
        d = analyze_pk1.apply(d, att, sw["order"])
        es = analyze_pk1.entries(INPUTS, self.held[0], 36)
        av = {"fn13_av": self.fn13_av}
        fn = {13: sw["fn13"]}
        if sw["taken"] == "post":
            return analyze_pk1.apply(d * m(d, dr), es, sw["order"], fn, av)
        dd = analyze_pk1.apply(d, es, sw["order"], fn, av)
        return dd * m(dd, dr)

    def watch(self, r, clock):
        t, out = r["tag"], []
        loss = self.hit_loss(r)
        h = 1000.0
        dr = r["resist"]["dr"]
        out.append(f"{t} watch {clock:.3f} {h:.6f} 1000.000000 1000.000000 {dr:.6f} 0.000000 0.000000 0.000000 "
                   f"0.000000 100.000000")
        ev = []
        for k in range(15):
            tt = clock + 1 + k
            ev.append(f"ev hit {k + 1} {tt:.3f} 0 1 1234 {INPUTS['attacker']['weapon']} 0 0 0 0 0 {h - loss:.6f} 0")
            out.append(f"{t} drop {k + 1} {tt + 0.01:.3f} {h:.6f} {h - loss:.6f}")
            h -= loss
        out.append(f"{t} watchend 3000 15 {clock + r['seconds']:.3f} {h:.6f} 0.000000 0 100.000000")
        return out, ev

    def shots(self, r):
        sw = self.sw
        dr = r["resist"]
        d = INPUTS["player_weapon"]["base_damage"]
        es = analyze_pk1.entries(INPUTS, self.held[0], 35, rank={"rank": sw["rank"]})
        if sw["dealt"] == "pre":
            dd = analyze_pk1.apply(d, es, sw["order"])
            loss = FACTOR * dd * m(dd, dr)
        else:
            loss = analyze_pk1.apply(FACTOR * d * m(d, dr), es, sw["order"])
        out = [f"{r['tag']} shot {k} 1.0 5000.000000 {5000 - loss:.6f}" for k in range(r["shots"])]
        return out + [f"{r['tag']} shotend {r['shots']}"]


def lines_for(part, sw):
    steps, reads = pk1_design.steps(part, INPUTS, LOG)
    g = Game(sw)
    lines, clock = [], 100.0
    for r in reads:
        t, q = r["tag"], r["question"]
        if r.get("case", "").startswith("item_") and r["case"].endswith("_pre"):
            g.av["health"] = [float(pk1_design.HEALTH_ITEMS)] * 2   # the console's setav before each item case
        if q == "track":
            # the console's perk changes (a has read follows each)
            if r.get("route") == "console":
                g.act(pk1_design.ADDPERK if r["change"] == "add" else pk1_design.REMOVEPERK, r["perk"], r["slot"])
            lines += g.track(r, clock)
            clock += r["seconds"] + 6
        elif q == "global":
            lines.append(g.global_line(r))
        elif q == "xp":
            lines.append(g.xp(r))
        elif q == "watch":
            out, ev = g.watch(r, clock)
            lines += out + ev
            clock += r["seconds"] + 8
        elif q == "shots":
            lines += g.shots(r)
        elif q == "setv":
            lines.append(f"{t} setv 0.000000 {float(r['value']):.6f} {float(r['value']):.6f} 1")
        elif q == "remove" and r["slot"] == 1:
            g.held[1] = []
            lines.append(f"{t} remove 1")
        elif q in ("arm", "av"):
            lines.append(f"{t} {'hitsarm 1' if q == 'arm' else 'hitsav 0 1'}")
        else:
            lines.append(f"{t} {q} 1")
    return lines


def write_run(folder, part, lines):
    steps, reads = pk1_design.steps(part, INPUTS, LOG)
    plan = dict(name="pk1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="pk1", part=part, design_version=pk1_design.VERSION,
                                design_sha256=pk1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"probe.log").write_text("\n".join(f"[12/06/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


class AnalysisTests(unittest.TestCase):
    def run_parts(self, parts, sw):
        with tempfile.TemporaryDirectory() as tmp:
            dirs = []
            for part in parts:
                d = Path(tmp)/part
                d.mkdir()
                write_run(d, part, lines_for(part, sw))
                dirs.append(d)
            return analyze_pk1.analyse(dirs)

    def verdicts(self, a):
        return {k: v.get("verdict", v.get("verdict_if_judged")) for k, v in a["rules"].items()
                if isinstance(v, dict) and ("verdict" in v or "verdict_if_judged" in v)}

    def test_engine_game(self):
        a = self.run_parts("ABC", ENGINE)
        for p in "ABC":
            pl = a["runs"][p]["probe_log"]
            self.assertEqual(pl["answered"], pl["calls"], p)
        v = self.verdicts(a)
        for rule, verdict in v.items():
            want = "not measured" if rule in analyze_pk1.NOT_MEASURED else "confirmed"
            self.assertEqual(verdict, want, (rule, json.dumps(a["rules"][rule], default=str)[:3000]))
        self.assertEqual(a["rules"]["perk_entry_order_priority_v1"]["fit_by_every_case"], ["ascending"])

    def test_other_game(self):
        a = self.run_parts("ABC", OTHER)
        v = self.verdicts(a)
        r = a["rules"]
        for rule, model in (("perk_damage_dealt_before_resistance_v1", "post"),
                            ("perk_damage_taken_after_loss_v1", "pre"),
                            ("perk_entry_order_priority_v1", "descending"),
                            ("perk_tab_run_on_0_owner_v1", "ignored"),
                            ("perk_entry_rank_v1", "same"),
                            ("perk_fn_14_multiply_one_plus_av_mult_v1", "plus"),
                            ("perk_fn_13_multiply_av_mult_v1", "one_plus"),
                            ("perk_xp_gain_after_formula_v1", "factor"),
                            ("perk_ability_archetype_34_as_0_v1", "base")):
            self.assertEqual((v[rule], r[rule].get("model")), ("corrected", model), (rule, r[rule]))
        self.assertEqual(v["perk_abilities_while_held_v1"], "corrected")
        self.assertEqual(r["perk_abilities_while_held_v1"]["while_held"]["model"], "base")
        self.assertEqual(r["perk_abilities_while_held_v1"]["after_remove"]["model"], "stays")
        self.assertEqual(v["perk_run_actors_v1"], "inconclusive")   # HasPerk moved, the hits did not
        self.assertEqual(a["sites"], dict(taken="pre", dealt="post", xp="factor"))
        for rule in ("perk_fn_3_multiply_v1", "perk_model_records_v1", "perk_entry_point_roles_caller_v1",
                     "perk_fn_1_set_v1", "perk_fn_2_add_v1", "perk_effect_magnitude_consumed_v1"):
            self.assertEqual(v[rule], "confirmed", (rule, r[rule]))
        self.assertEqual(v["perk_requirements_conditions_v1"], "confirmed")

    def test_published_summary(self):
        """The summary judges the parts together, carries no identifier, and lists a missed shot after the runs."""
        import harness_result
        with tempfile.TemporaryDirectory() as tmp:
            dirs = []
            for part in "ABC":
                d = Path(tmp)/part
                d.mkdir()
                lines = lines_for(part, ENGINE)
                if part == "C":   # one missed shot in the first rank point
                    tag = next(r["tag"] for r in pk1_design.steps("C", INPUTS, LOG)[1] if r.get("case") == "rank_2")
                    i = next(i for i, l in enumerate(lines) if l.startswith(tag + " shot 0 "))
                    lines[i] = f"{tag} shot 0 1.0 5000.000000 5000.000000"
                write_run(d, part, lines)
                dirs.append(d)
            data = harness_result.build_pk1(dirs, "test", "0" * 7, "2026-12-06")
            self.assertEqual(harness_result.check(data), [])
            self.assertTrue(data["accepted_measurement"])
            self.assertEqual(data["verdicts"]["perk_fn_3_multiply_v1"], "confirmed")
            miss = data["models"]["after_the_runs"]["shots_with_a_miss"]["perk_entry_rank_v1"]["C:rank_2"]
            self.assertEqual((miss["hits"], miss["fits"]), (2, ["equal"]))
            self.assertFalse(any((d/"analysis-pk1.json").exists() for d in dirs))   # nothing written into the runs

    def test_enforced_and_pilot(self):
        a = self.run_parts("A", ENFORCED)
        v = self.verdicts(a)
        self.assertEqual(v["perk_requirements_conditions_v1"], "corrected")
        self.assertIn("not read as held", json.dumps(a["rules"]["perk_entry_order_priority_v1"]))
        a = self.run_parts("A", dict(ENGINE, fn277="value"))
        self.assertEqual((a["rules"]["cond_fn_277_base_actor_value_v1"]["verdict"],
                          a["rules"]["cond_fn_277_base_actor_value_v1"].get("model")), ("corrected", "value"))
        # OTHER's archetype 34 moves the base with the value, so function 277 has no case there (not apart)
        o = self.run_parts("A", OTHER)
        self.assertEqual(o["rules"]["cond_fn_277_base_actor_value_v1"]["verdict"], "inconclusive")
        p = self.run_parts("P", ENGINE)
        self.assertTrue(p["reported_only"])
        self.assertNotIn('"verdict":', json.dumps(p["rules"]))   # the rule's parts too (pilot 2's analysis)
        pv = self.verdicts(p)
        for rule in ("perk_damage_dealt_before_resistance_v1", "perk_damage_taken_after_loss_v1",
                     "perk_fn_14_multiply_one_plus_av_mult_v1", "cond_fn_277_base_actor_value_v1"):
            self.assertEqual(pv[rule], "confirmed", (rule, p["rules"][rule]))
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            write_run(d, "A", lines_for("A", ENGINE))
            (d/"probe.log").unlink()
            self.assertIsNone(analyze_pk1.analyse([d])["probe_log"])


class ReloadTests(unittest.TestCase):
    """Design 2, after pilot 1 (the player died and the game reloaded its save four times): the harness stops at an
    unasked snapshot, a failed PK1 run is still analysed (reported, never judged), and the item cases set health
    before the rads."""

    def test_an_unasked_snapshot_is_seen(self):
        from snapshot_index import SnapshotIndex
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            index = SnapshotIndex(root, set())
            def write(n, tag, event="console_snapshot"):
                (root/f"s-{n}.json").write_text(json.dumps(dict(session_id="s", sequence=n, tag=tag, event=event)))
            write(1, "", "post_load_game")
            index.find(loaded=True)
            self.assertIsNone(index.unexpected())
            write(2, "ready")
            self.assertIsNotNone(index.find(tag="ready"))
            self.assertIsNone(index.unexpected())
            write(3, "", "post_load_game")             # the death's reload
            self.assertEqual(index.unexpected().name, "s-3.json")

    def test_a_failed_run_is_analysed(self):
        build = Path(harness.ROOT)/"build"
        build.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=build) as tmp:
            tmp = Path(tmp)
            run = tmp/"pk1-run"; run.mkdir()
            (run/"probe.log").write_text("")
            plan = dict(name="pk1", experiment=dict(name="pk1"))
            with mock.patch.object(harness, "require_accessibility"), \
                 mock.patch.object(harness, "prepare_plan", return_value=plan), \
                 mock.patch.object(harness, "execute", side_effect=harness.ExperimentFailed("experiment failed: x", run)), \
                 mock.patch.object(harness.subprocess, "run") as sub, \
                 contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as stop:
                    harness.main(["PK1", "--probe", str(build/"probe/osp_probe.pex"), "--prepared", str(tmp),
                                  "--output", str(tmp)])
            self.assertEqual(stop.exception.code, 2)
            self.assertEqual(sub.call_args.args[0][1:], [str(Path(harness.ROOT)/"tools"/"analyze_pk1.py"), str(run)])
            self.assertFalse(sub.call_args.kwargs["check"])

    def test_design_3_keeps_the_player_alive(self):
        """Pilot 2 died at 2500 rads with health 10000: rads at most RADS_START (half of the lethal 1000), forced
        only after a read-back of health at HEALTH_ITEMS and rads at 0; every exposure read back before it."""
        for part in pk1_design.PARTS:
            steps, reads = pk1_design.steps(part, INPUTS, LOG)
            self.assertEqual(pk1_design.safety(steps, INPUTS), [])
            commands = [c for s in steps for c in s.get("commands", [])]
            self.assertFalse([c for c in commands if c.startswith(("player.forceav Avrads", "player.modav Avrads"))])
            based = [float(c.split()[2]) for c in commands if c.startswith("player.setav Avrads ")]
            self.assertTrue(all(0 <= v <= pk1_design.RADS_START for v in based), based)
            if part in "PA":
                self.assertIn(float(pk1_design.RADS_START), based)
            if part in "PC":
                i = commands.index("player.setangle z 0", commands.index("player.setangle z 0") + (part == "P"))
                self.assertTrue(any(c.startswith('cgf "osp_probe.Spawn"') for c in commands[i:]))
            cases = [r.get("case") for r in reads]
            for i, r in enumerate(reads):
                if r.get("item") or r.get("question") == "watch":
                    pre = cases.index(r["case"] + "_pre")
                    self.assertFalse([x for x in reads[pre + 1:i] if x.get("item") or x.get("question") == "watch"])
            self.assertIn("alive_end", cases)
            self.assertFalse(set(cases) & set(pk1_design.DROPPED_ITEM_CASES))
            if part == "P":
                st = [r for r in reads if r.get("question") == "status"]
                self.assertEqual([r["case"] for r in st], ["alive_items", "alive_hits", "removed_1", "removed_2",
                                                           "alive_end"])

    def test_safety_refuses_a_lethal_value(self):
        st = [dict(commands=["player.forceav Avrads 2500"]), dict(commands=["player.modav Avhealth -10"]),
              dict(commands=["player.setav Avhealth 50", "player.kill", "player.forceav Avrads 0"]),
              dict(commands=["player.damageav Avrads 10", "setav aggression 3"]),
              dict(commands=["player.setav Avrads 600", "player.setav Avrads 500", "player.restoreav Avrads 1000000"])]
        # design 4: a forced value is pinned (pilot 3), so forceav on the rads is refused at any value, 0 too
        self.assertEqual(len(pk1_design.safety(st, INPUTS)), 7)
        strong = json.loads(json.dumps(INPUTS))
        strong["attacker"]["base_damage"] = 400
        self.assertEqual(len(pk1_design.safety([], strong)), 1)
        saved = pk1_design.RADS_START
        try:
            pk1_design.RADS_START = 2500   # pilots 1 and 2
            with self.assertRaises(ValueError):
                pk1_design.steps("P", INPUTS, LOG)
        finally:
            pk1_design.RADS_START = saved

    def test_shots_that_hit_nothing(self):
        """Pilot 3: 15 shots, none lowered the victim's health: the route failed, named as such."""
        run = types.SimpleNamespace(shots={"x": dict(losses=[0.0] * pk1_design.SHOTS, back={})})
        self.assertEqual(analyze_pk1.shots_read(run, "x")[1],
                         "no shot lowered the victim's health (the route failed, not the formula)")

    def test_a_cut_run_is_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            lines = lines_for("A", ENGINE)
            cut = next(i for i, l in enumerate(lines) if l.startswith(next(
                r["tag"] for r in pk1_design.steps("A", INPUTS, LOG)[1] if r.get("case") == "item_control") + " "))
            lines = lines[:cut] + ["ev dying 1 398.2 0 -1 0 1", "ev death 2 407.9 0 -1 0 1"]
            write_run(d, "A", lines)
            (d/"result.json").write_text(json.dumps(dict(success=False, failure="the game loaded a save")))
            a = analyze_pk1.analyse([d])
            self.assertTrue(a["reported_only"])
            self.assertIn("A", a["failed_runs"])
            self.assertTrue(a["runs"]["A"]["player_died"])
            self.assertEqual(a["runs"]["A"]["last_answered"]["next_unanswered"]["case"], "item_control")
            self.assertEqual(a["rules"]["cond_fn_277_base_actor_value_v1"]["verdict_if_judged"], "confirmed")


if __name__ == "__main__":
    unittest.main()
