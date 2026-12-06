# SPDX-License-Identifier: MIT OR Apache-2.0
"""DM1 (docs/dm1.md): the design's commands and their closed patterns, the private input's checks, the plan (the hit
counter installed beside the probe) and the analysis of a synthetic log. Synthetic records only."""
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
import dm1_design
import analyze_dm1
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2
SETTINGS = {k: {t: v for t in ("physical", "energy", "poison", "radiation")} for k, v in
            (("factor", 0.15), ("exponent", 0.365), ("min_reduction", 0.05), ("max_reduction", 0.99))}
INPUTS = dict(
    load_order={"Fallout4.esm": 0}, plugin="Fallout4.esm", start_cell="TestStart", player_outfit=0x101,
    outfit_rating=3, attacker=dict(base=0x201, weapon=0x202, base_damage=8),
    avs={role: dict(id=0x300 + i, edid="TestAv" + role.title()) for i, role in enumerate(dm1_design.AV_INDEX)},
    weapons=[dict(role="w2", id=0x401, ammo=0, base_damage=14, kind="melee"),
             dict(role="w3", id=0x402, ammo=0, base_damage=23, kind="melee")],
    typed=[dict(role="energy", type="energy", id=0x411, ammo=0x412, base_damage=0, typed_damage=24),
           dict(role="energy_alt", type="energy", id=0x415, ammo=0x412, base_damage=0, typed_damage=21),
           dict(role="radiation", type="radiation", id=0x413, ammo=0x414, base_damage=0, typed_damage=10)],
    player_weapon=dict(id=0x421, ammo=0x422, base_damage=13),
    armour=[dict(role="a1", id=0x501, rating=10), dict(role="a2", id=0x502, rating=2)],
    victim=dict(base=0x601),
    aliased=[dict(role="alias_plain", quest=0x701, alias=1, action="hurt"),
             dict(role="alias_essential", quest=0x702, alias=0, action="hurt_kill")],
    referenced=[dict(role="protected", ref=0x801, action="hurt")],
    stats=[dict(role="s1", base=0x901, level=6, creature=False,
                listed=dict(health=140, ap=50, cw=0, strength=0, endurance=0, agility=0)),
           dict(role="s2", base=0x902, level=2, creature=False,
                listed=dict(health=100, ap=50, cw=0, strength=0, endurance=0, agility=0)),
           dict(role="s3", base=0x903, level=5, creature=True,
                listed=dict(health=15, ap=100, cw=0, strength=0, endurance=8, agility=0))],
    dead_cells=[dict(role="cell_1", coc="TestCellA", refs=[dict(id=0xA01, flagged=1), dict(id=0xA02, flagged=0)]),
                dict(role="cell_2", coc="TestCellB", refs=[dict(id=0xA03, flagged=1)])],
    settings=SETTINGS)


def commands(part, inputs=INPUTS):
    steps, reads = dm1_design.steps(part, inputs, LOG)
    return steps, reads, [c for s in steps for c in s.get("commands", [])]


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in dm1_design.PARTS:
            steps, reads, cmds = commands(part)
            for c in cmds:
                core.validate_command(c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            for c in cmds:  # at most 8 arguments after the function's name (10 never ran)
                if c.startswith("cgf "):
                    self.assertLessEqual(len(re.findall(r'"[^"]*"|\S+', c)) - 2, 8, c)
            self.assertFalse([c for c in cmds if re.match(r"[0-9a-f]{8}\.", c)])  # no reference prefix
            # One read, one batch: no console change shares a batch with a probe call, and the start is alone.
            for s in steps:
                c = s.get("commands", [])
                probe = [x for x in c if x.startswith("cgf ")]
                self.assertTrue(not probe or len(probe) == len(c), c)
                if any('"osp_probe.HitsArm"' in x for x in c):
                    self.assertEqual(len([x for x in c if '"osp_probe.Mark"' not in x]), 1)
                if any('"osp_probe.Watch"' in x or '"osp_probe.Hurt"' in x or '"osp_probe.KillSlot"' in x
                       for x in c):
                    self.assertEqual(len([x for x in c if '"osp_probe.Mark"' not in x]), 1, c)
            self.assertEqual(cmds[0], "coc TestStart")
            self.assertIn("player.aps osp_hits", cmds)
            self.assertLess(cmds.index("player.aps osp_hits"), next(i for i, c in enumerate(cmds) if "HitsArm" in c))

    def test_pilot(self):
        steps, reads, cmds = commands("P")
        cases = [r["case"] for r in reads if r["question"] == "watch"]
        self.assertEqual(cases, ["naked", "armour_1", "e2_r0", "e2_r50", "w2_r0", "energy_0", "energy_50",
                                 "energy_alt_0", "radiation_0"])
        # Version 2: the attacker engaged (Fight 1 0) in the batch right before every exposure, after its setup.
        batches = [s.get("commands", []) for s in steps if s.get("commands")]
        for i, c in enumerate(batches):
            if any('"osp_probe.Watch"' in x for x in c):
                last_probe = next(b for b in reversed(batches[:i]) if any(x.startswith("cgf ") for x in b))
                self.assertTrue(any('"osp_probe.Fight"' in x and x.endswith(" 1 0") for x in last_probe), last_probe)
        adopt = next(i for i, c in enumerate(cmds) if '"osp_probe.Adopt"' in c)
        # Version 3: E2's weapon put by the probe right after the adoption, with the engagement in its batch.
        self.assertTrue(cmds[adopt + 2].startswith('cgf "osp_probe.Gear"') and f" {0x202} " in cmds[adopt + 2])
        self.assertIn('"osp_probe.Fight"', cmds[adopt + 3])
        # The rads reset around the radiation exposure, after its resistance and before its weapon.
        rr = cmds.index("player.forceav TestAvRr 0")
        resets = [i for i, c in enumerate(cmds) if c == "player.forceav TestAvRads 0"]
        gear = next(i for i, c in enumerate(cmds) if '"osp_probe.Gear"' in c and f" {0x413} " in c)
        watch = next(i for i, c in enumerate(cmds) if '"osp_probe.Watch"' in c and
                     f'"{next(r["tag"] for r in reads if r.get("case") == "radiation_0")}"' in c)
        self.assertEqual(len(resets), 2)
        self.assertTrue(rr < resets[0] < gear < watch < resets[1])
        self.assertIn("player.placeatme 00000201 1", cmds)
        self.assertIn("player.forceav TestAvDr 50", cmds)
        self.assertIn("player.forceav TestAvEr 50", cmds)
        self.assertIn("player.setav TestAvHealth 1000", cmds)
        self.assertEqual([r["resist"] for r in reads if r["question"] == "shots"], [0, 10])
        self.assertEqual([r["case"] for r in reads if r["question"] == "adoptalias"], ["alias_plain"])
        self.assertEqual(len([r for r in reads if r["question"] == "stats"]), 2)
        self.assertTrue(steps[-1].get("quit"))
        self.assertIn("coc TestCellA", cmds)
        self.assertNotIn("coc TestCellB", cmds)
        # The cells come last, after the player's health is raised.
        self.assertLess(cmds.index("player.setav TestAvHealth 5000"), cmds.index("coc TestCellA"))
        self.assertIn(f'cgf "osp_probe.Watch" "{LOG}" "k{next(r["tag"][1:] for r in reads if r["question"] == "watch")}" 0 '
                      f'{dm1_design.EXPOSURE_P}', cmds)

    def test_parts_a_and_b(self):
        steps, reads, cmds = commands("A")
        cases = [r["case"] for r in reads if r["question"] == "watch"]
        self.assertEqual(cases[:3], ["naked", "armour_1", "armour_2"])
        for r in (0, 1, 10, 50, 100, 200, 10000):
            self.assertIn(f"e2_r{r}", cases)
        self.assertFalse([c for c in cases if c.startswith("energy")])  # version 3: energy by the player's shots (B)
        self.assertEqual([c for c in cases if c.startswith("radiation")], ["radiation_0", "radiation_50"])
        self.assertEqual(len(cases), 14)
        self.assertGreaterEqual(dm1_design.wait_seconds(steps), 14 * dm1_design.EXPOSURE_A)
        steps, reads, cmds = commands("B")
        shots = [r for r in reads if r["question"] == "shots"]
        self.assertEqual([(r["weapon"], r["resist"], r["er"]) for r in shots],
                         [("player_weapon", 0, 0), ("player_weapon", 10, 0), ("player_weapon", 200, 0),
                          ("energy", 0, 0), ("energy", 0, 10), ("energy", 0, 50), ("energy", 0, 100), ("energy", 50, 0)])
        self.assertTrue(all(r["shots"] == dm1_design.SHOTS_B for r in shots))
        for r in shots:  # the victim's dr, er and health set by the probe in the batch before its shots
            asked = [x for x in reads if x["tag"] in r["setv"]]
            self.assertEqual([(x["av"], x["value"]) for x in asked],
                             [("dr", r["resist"]), ("er", r["er"]), ("health", dm1_design.VICTIM_HEALTH)])
            fire = next(i for i, c in enumerate(cmds) if f'"{r["tag"]}"' in c)
            self.assertIn(f" {0x411 if r['weapon'] == 'energy' else 0x421} ", cmds[fire])
            self.assertTrue(all(f'"{x}"' in cmds[fire - 2 - k] for k, x in enumerate(reversed(r["setv"]))))
        self.assertEqual([(r["question"], r["case"]) for r in reads if r["question"] in ("hurt", "kill")],
                         [("hurt", "hurt plain"), ("kill", "kill plain"), ("kill", "kill plain none"),
                          ("hurt", "alias_plain"), ("hurt", "alias_essential"), ("kill", "alias_essential"),
                          ("hurt", "protected")])
        self.assertIn(f'cgf "osp_probe.KillSlot" "{LOG}" "{next(r["tag"] for r in reads if r["question"] == "kill" and r["case"] == "kill plain none")}"'
                      f' 1 -1', cmds)
        self.assertEqual(len([r for r in reads if r["question"] == "deadref"]), 3)
        self.assertEqual(set(dm1_design.describe(INPUTS)), set(dm1_design.PARTS))
        self.assertEqual(len(dm1_design.design_digest()), 64)
        self.assertEqual(dm1_design.VERSION, 3)
        steps, reads, cmds = commands("A")
        self.assertEqual(len([c for c in cmds if c == "player.forceav TestAvRads 0"]), 4)

    def test_refusals(self):
        for change in (lambda i: i["avs"].pop("rads"), lambda i: i["weapons"].pop(),
                       lambda i: i.__setitem__("load_order", {"Fallout4.esm": 0, "Other.esm": 1}),
                       lambda i: i.__setitem__("typed", [x for x in i["typed"] if x["type"] != "energy"]), lambda i: i["armour"].pop(),
                       lambda i: i["aliased"][0].__setitem__("action", "shoot"),
                       lambda i: i["stats"][0]["listed"].pop("cw"), lambda i: i["dead_cells"][0].__setitem__("coc", "a b"),
                       lambda i: i["settings"]["factor"].pop("poison"), lambda i: i.__setitem__("start_cell", "1x")):
            bad = json.loads(json.dumps(INPUTS))
            change(bad)
            with self.assertRaises(ValueError):
                dm1_design.steps("P", bad, LOG)
        with self.assertRaises(ValueError):
            dm1_design.steps("C", INPUTS, LOG)
        for bad_command in (f'cgf "osp_probe.Watch" "{LOG}" "k1" 0', "player.aps osp_probe", "00000014.aps osp_hits",
                            f'cgf "osp_probe.FireAt" "{LOG}" "k1" "Fallout4.esm" 1 2 3'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class PlanTests(unittest.TestCase):
    def plan(self, part, hits=True):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"dm1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="dm1", prepared=prepared, dm1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        e = self.plan("A")["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("dm1", "A", dm1_design.design_digest()))
        self.assertEqual([x["script"] for x in e["probe"]["extra"]], ["osp_hits"])
        self.assertEqual(len(e["probe"]["extra"][0]["pex_sha256"]), 64)
        self.assertIn("dm1", harness.PROBE_EXPERIMENTS)
        with self.assertRaisesRegex(ValueError, "osp_hits"):
            self.plan("P", hits=False)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["C1", "--dm1-part", "A", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["DM1", "--dry-run"])  # no --probe


def write_run(folder, part, lines):
    steps, reads = dm1_design.steps(part, INPUTS, LOG)
    plan = dict(name="dm1", plugin_installed_sha256="1" * 64, experiment=dict(name="dm1", part=part, design_version=dm1_design.VERSION,
                                            design_sha256=dm1_design.design_digest(), inputs=INPUTS,
                                            inputs_sha256="2" * 64, reads=reads,
                                            probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"probe.log").write_text("\n".join(f"[12/05/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    return reads


def state(slot, dead=0, bleeding=0, essential=0, health=100.0, killer=-1, killer_id=0):
    return f"{slot} {dead} {bleeding} {essential} {health} 140.0 {killer} {killer_id} 77 88 99 0 1 1.0 2.0 3.0"


class Log:
    """A synthetic probe log: exposures with hits and drops, and the other reads."""
    def __init__(self, reads):
        self.reads, self.lines, self.seq, self.t = reads, [], 0, 100.0
        self.ids = {"e2": INPUTS["attacker"]["weapon"]}
        self.ids.update({w["role"]: w["id"] for w in INPUTS["weapons"] + INPUTS["typed"]})

    def tag(self, question, **match):
        return next(r["tag"] for r in self.reads if r["question"] == question and
                    all(r.get(k) == v for k, v in match.items()))

    def event(self, text):
        self.seq += 1
        self.lines.append(f"ev {text.format(seq=self.seq)}")

    def exposure(self, case, d, dr=0.0, n=12, power_every=0, double=False, source=None):
        tag = self.tag("watch", case=case)
        if source is None:  # the exposure's weapon (version 3 counts its hits only)
            source = self.ids[next(r["weapon"] for r in self.reads if r["tag"] == tag)]
        health = 1000.0
        self.lines.append(f"{tag} watch {self.t} {health} 1000.0 1000.0 {dr} 0.0 0.0 0.0 0.0")
        for i in range(n):
            self.t += 1.0
            power = 1 if power_every and i % power_every == power_every - 1 else 0
            loss = d * (1.5 if power else 1.0)
            self.event(f"hit {{seq}} {self.t + 0.05} 0 1 123 {source} 0 {power} 0 0 0 {health - loss}")
            if double and i == 0:
                self.event(f"hit {{seq}} {self.t + 0.06} 0 1 123 {source} 0 0 0 0 0 {health - loss}")
            self.lines.append(f"{tag} drop {i + 1} {self.t} {health} {health - loss}")
            health -= loss
        self.lines.append(f"{tag} restore {self.t + 0.1} {health} 1000.0")
        self.lines.append(f"{tag} watchend 500 {n} {self.t + 0.5} 1000.0 0.0 0")
        self.t += 2

    def shots(self, weapon, resist, er, losses, set_ok=True):
        r = next(x for x in self.reads if x["question"] == "shots" and (x["weapon"], x["resist"], x["er"]) ==
                 (weapon, resist, er))
        for tag in r["setv"]:
            asked = next(x for x in self.reads if x["tag"] == tag)["value"]
            self.lines.append(f"{tag} setv 0.0 {asked if set_ok else 0.0} {asked} 2")
        for i, d in enumerate(losses):
            self.lines.append(f"{r['tag']} shot {i} {50.0 + i} 1000.0 {1000.0 - d}")



def loss_at(d, r):
    return d if r == 0 else d * min(max((0.15 * d / r) ** 0.365, 0.05), 0.99)


class AnalysisTests(unittest.TestCase):
    def test_hits(self):
        steps, reads = dm1_design.steps("A", INPUTS, LOG)
        log = Log(reads)
        log.lines.append("k0 hitsarm 1")
        log.exposure("naked", 6.6)
        log.exposure("armour_1", loss_at(6.6, 10), dr=10.0)
        log.exposure("armour_2", loss_at(6.6, 12), dr=12.0)
        for r in (0, 1, 10, 50, 100, 200, 10000):
            log.exposure(f"e2_r{r}", loss_at(6.6, r), dr=float(r), power_every=4 if r == 0 else 0, double=r == 0,
                         n=16 if r == 0 else 12)
        log.exposure("w2_r0", 14 * 0.825)
        log.exposure("w3_r0", 23 * 0.825)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "A", log.lines)
            a = analyze_dm1.analyse(tmp)
        rows = a["rows"]
        self.assertTrue(a["setup"]["armed"])
        self.assertEqual(rows["1_e2_one_hit"]["verdict"], "confirmed")
        e0 = next(e for e in a["exposures"] if e["case"] == "e2_r0")
        self.assertEqual(e0["power_hits"], 4)
        self.assertAlmostEqual(e0["power_loss"], 9.9, places=3)
        self.assertEqual(e0["drops_with_several_hits"], 1)
        self.assertEqual(e0["single_hit_drops"], 15)
        self.assertEqual(rows["2_weapons"]["verdict"], "confirmed")
        self.assertEqual(rows["3_outside_e2"]["verdict"], "confirmed")
        self.assertEqual(rows["3_outside_e2"]["bounds_verdict"], "confirmed")
        self.assertEqual(rows["3_outside_e2"]["bounds_agreeing"], ["multiplier"])
        self.assertEqual(rows["6_armour"]["verdict"], "confirmed")
        self.assertEqual(rows["hit_damage_restorable"]["verdict"], "confirmed")
        self.assertEqual(rows["4_player_attacking"]["verdict"], "inconclusive")  # part A fires no shot
        # Hits by another weapon of the attacker (the pilot's kept its own) are counted apart, not judged.
        log = Log(reads)
        log.exposure("e2_r0", 6.6, source=0x999)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "A", log.lines)
            a = analyze_dm1.analyse(tmp)
        e0 = next(e for e in a["exposures"] if e["case"] == "e2_r0")
        self.assertEqual((e0["hits_from_attacker"], e0["hits_other_weapon"]), (0, 12))
        self.assertEqual(a["rows"]["1_e2_one_hit"]["verdict"], "inconclusive")

    def test_e2_one_hit_confirmed_and_too_few(self):
        steps, reads = dm1_design.steps("P", INPUTS, LOG)
        log = Log(reads)
        log.exposure("e2_r0", 6.6)
        log.exposure("e2_r50", 1.5770)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "P", log.lines)
            a = analyze_dm1.analyse(tmp)
        self.assertEqual(a["rows"]["1_e2_one_hit"]["verdict"], "confirmed")
        self.assertEqual(a["rows"]["1_e2_one_hit"]["route"], "hit events")
        self.assertTrue(a["reported_only"])
        log = Log(reads)
        log.exposure("e2_r0", 6.6, n=5)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "P", log.lines)
            self.assertEqual(analyze_dm1.analyse(tmp)["rows"]["1_e2_one_hit"]["verdict"], "inconclusive")

    def test_unset_resistance_not_judged(self):
        """The second pilot: the victim's resistance read back 0 after it was set to 10, so the point is not judged."""
        steps, reads = dm1_design.steps("B", INPUTS, LOG)
        log = Log(reads)
        log.shots("player_weapon", 0, 0, [13.0] * 4)
        log.shots("player_weapon", 10, 0, [13.0] * 4, set_ok=False)
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "B", log.lines)
            row = analyze_dm1.analyse(tmp)["rows"]["4_player_attacking"]
        self.assertEqual(row["verdict"], "inconclusive")
        self.assertFalse(row["points"][0]["judged"])

    def test_version_2_reads(self):
        """The first pilot's shape: radiation hits 100 apart that the drops merged, a restore that could not restore,
        the player's death (the game writes `Death` in another case), and version 2's guard, Fight and Gear lines."""
        steps, reads = dm1_design.steps("P", INPUTS, LOG)
        log = Log(reads)
        tag = log.tag("watch", case="radiation_0")
        log.lines.append(f"{tag} watch 511.8 500.0 1000.0 1000.0 0.0 50.0 0.0 0.0 500.0 80.5")
        for i, (t, h) in enumerate(((512.34, 400.0), (512.66, 300.0), (512.99, 200.0))):
            log.event(f"hit {{seq}} {t} 0 1 123 1043 2457 0 0 0 0 {h} {600.0 + 100 * i}")
        log.lines.append(f"{tag} drop 1 512.34 500.0 400.0")
        log.lines.append(f"{tag} restore 512.49 400.0 400.0")
        log.lines.append(f"{tag} restore 512.73 400.0 300.0")
        log.lines.append(f"{tag} drop 2 512.73 400.0 300.0")
        log.lines.append(f"{tag} watchend 9 2 513.5 200.0 800.0 0 95.0")
        log.event("guard {seq} 513.0 200.0 800.0 200.0 800.0 1")
        log.event("dying {seq} 513.7 0 1 123 1")
        log.lines.append(f"ev Death {log.seq + 1} 513.8 0 1 123 1")
        gear = log.tag("gear", weapon="energy")
        log.lines.append(f"{gear} gear 0 505 2 0")
        fight = log.tag("fight", slot=1)
        log.lines.append(f"{fight} fight 1 64.5 1 0 {0x202}")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "P", log.lines)
            a = analyze_dm1.analyse(tmp)
        e = next(x for x in a["exposures"] if x["case"] == "radiation_0")
        self.assertEqual(e["drops"], 2)
        self.assertEqual(e["event_losses"]["classes"], [dict(loss=100.0, count=3, low=100.0, high=100.0)])
        self.assertEqual(e["event_losses"]["rads_per_hit"], [dict(loss=100.0, count=2, low=100.0, high=100.0)])
        self.assertEqual(e["attacker_distance"], [80.5, 95.0])
        self.assertEqual(a["guard"], dict(n=1, disarmed=1, rads_max=800.0))
        self.assertTrue(a["player_died"])
        self.assertEqual(a["probe_log"]["events"], {"hit": 3, "guard": 1, "dying": 1, "death": 1})
        changes = a["setup"]["changes"]
        self.assertEqual(next(c for c in changes if c.get("gear"))["gear"], dict(equipped=0, ammo=505, tries=2,
                                                                                 holds="none"))
        self.assertEqual(next(c for c in changes if c.get("fight"))["fight"], dict(distance=64.5, in_combat=1,
                                                                                   target_slot=0, holds="e2"))

    def test_actors(self):
        steps, reads = dm1_design.steps("B", INPUTS, LOG)
        log = Log(reads)
        # Two loss classes (body 13, head 26), as the second pilot saw; a miss (0) is not a hit.
        for r in (0, 10, 200):
            log.shots("player_weapon", r, 0, [loss_at(13, r)] * 5 + [loss_at(26, r)] * 2 + [0.0])
        for er in (0, 10, 50, 100):
            log.shots("energy", 0, er, [loss_at(24, er)] * 8)
        log.shots("energy", 50, 0, [24.0] * 8)
        log.lines.append(f"{log.tag('status', case='fight victim')} status {state(4, dead=1, killer=3, killer_id=5)}")
        log.event("hit {seq} 60.0 4 3 5 6 0 0 0 0 0 20.0")
        log.event("dying {seq} 61.0 4 3 5 1")
        log.event("death {seq} 62.0 4 3 5 1")
        for q, case, slot, dead, killer in (("hurt", "hurt plain", 5, 1, -1), ("kill", "kill plain", 6, 1, 0),
                                            ("kill", "kill plain none", 1, 1, -1), ("hurt", "alias_plain", 7, 1, -1),
                                            ("hurt", "alias_essential", 7, 0, -1), ("kill", "alias_essential", 7, 1, 0),
                                            ("hurt", "protected", 7, 0, -1)):
            tag = log.tag(q, case=case)
            t = 70.0 + log.seq
            log.lines.append(f"{tag} {q} {t} 0")
            for s in (0, 1, 3):
                log.lines.append(f"{tag} {q}at {s} {state(slot, dead=dead if s else 0, killer=killer if dead else -1, killer_id=20 if killer == 0 and dead else 0, bleeding=1 - dead if case == 'alias_essential' and q == 'hurt' else 0)}")
            if dead:
                log.event(f"dying {{seq}} {t + 0.1} {slot} {killer} {20 if killer == 0 else 0} 1")
                log.event(f"death {{seq}} {t + 0.2} {slot} {killer} {20 if killer == 0 else 0} 1")
        log.lines.append(f"{log.tag('stats', case='s1')} stats 6.0 190.0 190.0 1.0 150.0 150.0 1.0 240.0 240.0 1.0 4.0 5.0 4.0")
        log.lines.append(f"{log.tag('stats', case='s2')} stats 2.0 130.0 130.0 1.0 150.0 150.0 1.0 240.0 240.0 1.0 4.0 5.0 4.0")
        log.lines.append(f"{log.tag('stats', case='s3')} stats 5.0 15.0 15.0 1.0 300.0 300.0 1.0 150.0 150.0 1.0 4.0 12.0 4.0")
        for r, dead in ((0xA01, 1), (0xA02, 0), (0xA03, 1)):
            log.lines.append(f"{log.tag('deadref', case='cell_1' if r < 0xA03 else 'cell_2', flagged=1 - (r == 0xA02))} "
                             f"deadref {dead} 0 1 {r} 9 9 0 1 0.0 0.0 0.0")
        with tempfile.TemporaryDirectory() as tmp:
            write_run(Path(tmp), "B", log.lines)
            a = analyze_dm1.analyse(tmp)
        rows = a["rows"]
        self.assertEqual(rows["4_player_attacking"]["verdict"], "confirmed")
        self.assertEqual([c["loss"] for c in rows["4_player_attacking"]["d_classes"]], [13.0, 26.0])
        self.assertEqual(rows["5_damage_types"]["energy"]["verdict"], "confirmed")
        self.assertTrue(next(p for p in rows["5_damage_types"]["energy"]["points"] if p["other"] == 50)["equals_d"])
        self.assertEqual(rows["7_npc_values"]["verdicts"], {"health": "M1 confirmed", "ap": "M1 confirmed",
                                                            "cw": "M1 confirmed"})
        self.assertEqual(rows["8_death_at_zero"]["verdict"], "confirmed")
        self.assertEqual([x["case"] for x in rows["8_death_at_zero"]["aliased"]],
                         ["alias_plain", "alias_essential", "protected"])
        self.assertEqual(rows["9_kill"]["verdict"], "confirmed")
        self.assertEqual(rows["10_dead_at_start"]["verdict"], "confirmed")
        self.assertEqual(rows["11_event_order"]["verdict"], "confirmed")
        self.assertEqual(a["fights"][0]["events"], ["hit", "dying", "death"])


class SummaryTests(unittest.TestCase):
    def test_summary_of_a_and_b(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            runs = []
            for part in ("A", "B"):
                run = tmp/part; run.mkdir()
                steps, reads = dm1_design.steps(part, INPUTS, LOG)
                log = Log(reads)
                if part == "A":
                    log.exposure("e2_r0", 6.6)
                else:
                    log.shots("player_weapon", 0, 0, [13.0] * 4)
                    log.shots("player_weapon", 10, 0, [loss_at(13, 10)] * 4)
                    log.event("dying {seq} 61.0 4 3 5 1")
                write_run(run, part, log.lines)
                (run/"analysis-dm1.json").write_text(json.dumps(analyze_dm1.analyse(run)))
                runs.append(run)
            data = harness_result.build_dm1(runs, "windows", "0123abc", "2026-12-06")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["verdicts"]["A_1_e2_one_hit"], "confirmed")
            self.assertEqual(data["verdicts"]["B_4_player_attacking"], "confirmed")
            self.assertIn("A_5_damage_types_radiation", data["verdicts"])
            self.assertNotIn("A_5_damage_types_energy", data["verdicts"])  # energy is B's (version 3)
            self.assertNotIn("A_4_player_attacking", data["verdicts"])
            self.assertEqual(sorted(data["evidence_sha256"])[0], "part_A/analysis-dm1.json")
            numbers = []
            def walk(v):
                if isinstance(v, dict):
                    [walk(x) for x in v.values()]
                elif isinstance(v, list):
                    [walk(x) for x in v]
                elif isinstance(v, (int, float)) and not isinstance(v, bool):
                    numbers.append(v)
            walk(data["models"])
            for ident in (0x202, 0x421, 0x411, 0x601, 0x701, 0x801, 0xA01, 0x901, 123):
                self.assertNotIn(ident, numbers)
            with self.assertRaises(ValueError):
                harness_result.build_dm1(runs[:1] * 2, "windows", "0123abc", "2026-12-06")


if __name__ == "__main__":
    unittest.main()
