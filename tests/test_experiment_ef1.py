# SPDX-License-Identifier: MIT OR Apache-2.0
"""EF1 (docs/ef1.md): the design's commands and their closed patterns, the private input's checks, the plan, and
the analysis of synthetic logs from simulated games (one that follows every engine rule, one that does not).
Synthetic records only."""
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
import ef1_design
import analyze_ef1
import harness_result
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def ent(av, mag, dur, flags=0x800, arch=0, **more):
    return dict(av=av, arch=arch, flags=flags, mag=mag, dur=dur, conds=0, mgef=1, **more)


FORMS = dict(
    heal=dict(kind="item", plugin="Fallout4.esm", id=0x101, entries=[ent("health", 4.0, 10)]),
    heal_big=dict(kind="item", plugin="Fallout4.esm", id=0x102, entries=[ent("health", 11.0, 10)]),
    instant=dict(kind="item", plugin="Fallout4.esm", id=0x103, entries=[ent("health", 9.0, 0),
                                                                     ent("rads", 12.0, 0, 0x804, cond_at_start="true")]),
    rads_down=dict(kind="item", plugin="Fallout4.esm", id=0x104, entries=[ent("rads", 60.0, 5)]),
    harm=dict(kind="item", plugin="Other.esm", id=0x105, entries=[ent("health", 30.0, 0, 0x205)]),
    harm_attr=dict(kind="item", plugin="Fallout4.esm", id=0x106,
                 entries=[ent("health", 2.0, 10), ent("rads", 7.0, 0, 0x804), ent("perception", 1.0, 120, 0x1807)]),
    cond_rate=dict(kind="item", plugin="Fallout4.esm", id=0x107,
                   entries=[ent("health", 2.0, 10, cond_at_start="true"), ent("health", 3.0, 10, cond_at_start="false"),
                            ent("rads", 4.0, 0, 0x804)]),
    ap_instant=dict(kind="item", plugin="Fallout4.esm", id=0x108, entries=[ent("health", 4.5, 10), ent("ap", 50.0, 0)]),
    addictive=dict(kind="item", plugin="Fallout4.esm", id=0x109, chance=0.1, addiction=0x204,
                 entries=[ent("intelligence", 2.0, 300, 0x902, 34), ent("addiction", 25.0, 0, 0x8004)]),
    fortify=dict(kind="item", plugin="Fallout4.esm", id=0x10A, entries=[ent("poison", 250.0, 300, 0x802)]),
    cure=dict(kind="item", plugin="Fallout4.esm", id=0x10B, entries=[ent("addiction", 9999.0, 0)]),
    spell_short=dict(kind="spell", plugin="Fallout4.esm", id=0x201, spell_type=0, entries=[ent("speed", 1.0, 7, 0x802)]),
    ability_attr=dict(kind="spell", plugin="Fallout4.esm", id=0x202, spell_type=4,
                 entries=[ent("charisma", 1.0, 0, 0xa02, 34)]),
    ability_count=dict(kind="spell", plugin="Fallout4.esm", id=0x203, spell_type=10,
                        entries=[ent("strength", 1.0, 0, 0xa06, 34), ent("addictioncount", 1.0, 0, 0x8a02)]),
    addiction_spell=dict(kind="spell", plugin="Fallout4.esm", id=0x204, spell_type=10,
                        entries=[ent("addictioncount", 1.0, 0, 0x8a02)]),
    effect_short=dict(kind="mgef", plugin="Fallout4.esm", id=0x301),
    effect_fortify=dict(kind="mgef", plugin="Fallout4.esm", id=0x302),
    effect_addiction=dict(kind="mgef", plugin="Fallout4.esm", id=0x303),
    perk_cond=dict(kind="perk", plugin="Fallout4.esm", id=0x401),
    perk_rads_a=dict(kind="perk", plugin="Fallout4.esm", id=0x402),
    perk_rads_b=dict(kind="perk", plugin="Fallout4.esm", id=0x403))
INPUTS = dict(plugin="Fallout4.esm", start_cell="TestCell", other_cell="OtherCell",
              avs={r: dict(id=0x500 + i, edid="Av" + r) for i, r in enumerate(ef1_design.AV_INDEX)}, forms=FORMS,
              globals=dict(scratch=dict(id=0x601, edid="TestScratch"), timescale=dict(id=0x602, edid="TestScale")),
              victim=0x701,
              spell_cases=[dict(role="player", base=0, listed=[0x801], controls=[0x802, 0x803]),
                           dict(role="npc_a", base=0x901, listed=[0x804, 0x801], controls=[0x802]),
                           dict(role="npc_b", base=0x902, listed=[0x805], controls=[0x802]),
                           dict(role="npc_c", base=0x903, listed=[0x806, 0x807, 0x802], controls=[]),
                           dict(role="npc_d", base=0x904, listed=[0x808], controls=[0x802, 0x803])])


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list(self):
        for part in ef1_design.PARTS:
            steps, reads = ef1_design.steps(part, INPUTS, LOG)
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
            # A call or console line that changes the game is alone in its batch (with its mark), and a read never
            # shares a batch with the change it measures.
            for s in steps:
                cs = [c for c in s.get("commands", []) if '"osp_probe.Mark"' not in c]
                changers = [c for c in cs if re.search(r'"osp_probe\.(EfTrack|EfSpells|EfAddict|EfDose|Spawn|KillSlot)"', c)
                            or c.startswith("set ")]
                if changers:
                    self.assertEqual(len(cs), 1, s)
                if any('"osp_probe.' in c for c in cs):
                    self.assertFalse([c for c in cs if not c.startswith("cgf ")], s)
            # An EfTrack call is followed by a wait longer than it runs.
            for i, s in enumerate(steps):
                for c in s.get("commands", []):
                    if '"osp_probe.EfTrack"' in c:
                        seconds = int(c.split()[-3])
                        waited, j = 0, i + 1
                        while j < len(steps) and "wait_ms" in steps[j]:
                            waited, j = waited + steps[j]["wait_ms"], j + 1
                        self.assertGreaterEqual(waited, seconds * 1000 + 5000, c)

    def test_parts(self):
        names = {p: ef1_design.case_names(p) for p in ef1_design.PARTS}
        for case in ("heal_rate", "heal_ts40", "heal_full", "instant", "rads_down", "harm", "harm_attr",
                     "harm_attr_end", "spell_cast", "spell_twice", "spell_dispel", "heal_twice", "heal_two_items",
                     "cond_add", "cond_remove", "addspell_short", "ability_held", "fn214", "fn264",
                     "rads_500_full", "cell_other", "death_after"):
            self.assertIn(case, names["A"])
        self.assertEqual(names["B"][-8:], ["addiction_start", "addict_control", "addict_walk", "addict_walk_reads",
                                           "addict_cure", "addict_fresh", "addict_cycles", "end"])
        steps, reads = ef1_design.steps("A", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        w = next(r for r in reads if r.get("case") == "heal_twice")
        self.assertIn(f'cgf "osp_probe.EfTrack" "{LOG}" "{w["tag"]}" "Fallout4.esm" {0x101} 2011 16 0 1', commands)
        s = next(r for r in reads if r.get("case") == "heal_two_items")
        self.assertIn(f'cgf "osp_probe.EfTrack" "{LOG}" "{s["tag"]}" "Fallout4.esm" {0x101} 1002011 16 {0x102} 1',
                      commands)
        f = next(r for r in reads if r.get("case") == "harm")
        self.assertIn(f'"osp_probe.EfTrack" "{LOG}" "{f["tag"]}" "Other.esm" {0x105} 1 4 0 1', " ".join(commands))
        self.assertIn("set TestScale to 40", commands)
        self.assertIn(f"set TestScratch to player.hasmagiceffect {0x302:08x}", commands)
        self.assertIn(f"set TestScratch to player.hasspell {0x202:08x}", commands)
        self.assertIn("player.modav Avrads 400", commands)
        self.assertIn("coc OtherCell", commands)
        # the sentinel's set and its read come before every condition's set
        i = commands.index(f"set TestScratch to player.hasspell {0x202:08x}")
        self.assertEqual(commands[i - 3], f"set TestScratch to {ef1_design.SENTINEL}")
        steps, reads = ef1_design.steps("B", INPUTS, LOG)
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertIn(f'cgf "osp_probe.EfSpells" "{LOG}" "k21" "Fallout4.esm" 0 {0x801} {0x802} {0x803} 0', commands)
        a = [r for r in reads if r["question"] == "dose"]
        self.assertEqual([(r["n"], r["mode"]) for r in a], [(12, 2), (300, 1), (25, 3)])
        f = a[1]
        self.assertIn(f'cgf "osp_probe.EfDose" "{LOG}" "{f["tag"]}" "Fallout4.esm" {0x109} {0x10B} {0x204} {0x303} '
                      f'{1 + 3000 + 800000 + 90000000}', commands)
        # design 2: the layer cases start restored (no damage on the actor value they judge)
        steps, reads = ef1_design.steps("A", INPUTS, LOG)
        flat = [c for s in steps for c in s.get("commands", [])]
        for case, av in (("spell_cast", "speed"), ("instant", "rads"), ("cond_add", "rads"), ("fortify", "poison")):
            tag = next(r["tag"] for r in reads if r.get("case") == case)
            i = next(i for i, c in enumerate(flat) if f'"{tag}"' in c)
            self.assertIn(f"player.restoreav Av{av} 1000000", flat[max(0, i - 8):i], case)
        self.assertEqual(ef1_design.how(3, 5, 30.0), 30053)
        self.assertEqual(ef1_design.mask(["speed"], 1), 4 + (1 << 20))
        # design 3: part C sets the attributes above 1 before its sign and AddSpell cases
        steps, reads = ef1_design.steps("C", INPUTS, LOG)
        flat = [c for s in steps for c in s.get("commands", [])]
        for r in ef1_design.ATTRIBUTES:
            self.assertIn(f"player.setav Av{r} 5", flat)
        self.assertEqual([c for c in ef1_design.case_names("C") if c not in ("start", "perks", "end")],
                         ["harm", "harm_attr", "addspell_short", "ability_held", "ability_attr_held", "addictive_one",
                          "addict_control", "harm_attr_end"])
        i = next(i for i, s in enumerate(steps) if any(f'"{next(r["tag"] for r in reads if r.get("case") == "harm_attr")}"' in c
                                                         for c in s.get("commands", [])))
        j = next(i for i, s in enumerate(steps) if any(f'"{next(r["tag"] for r in reads if r.get("case") == "harm_attr_end")}"' in c
                                                         for c in s.get("commands", [])))
        self.assertGreater(sum(s.get("wait_ms", 0) for s in steps[i:j]), 120000)
        d = ef1_design.describe(INPUTS)
        self.assertEqual(set(d), {"P", "A", "B", "C"})
        self.assertLessEqual(d["P"]["minutes"], 8)
        self.assertGreater(d["B"]["expected_minutes"], d["B"]["minutes"])
        self.assertEqual(len(ef1_design.design_digest()), 64)

    def test_refusals(self):
        def bad(change, part="A"):
            data = json.loads(json.dumps(INPUTS))
            change(data)
            with self.assertRaises(ValueError):
                ef1_design.steps(part, data, LOG)
        bad(lambda d: d.update(plugin="other.esm"))
        bad(lambda d: d.update(start_cell="bad name"))
        bad(lambda d: d["avs"].pop("rads"))
        bad(lambda d: d["forms"]["spell_short"].update(kind="item"))
        bad(lambda d: d["forms"]["ability_attr"].update(plugin="Other.esm"))
        bad(lambda d: d["forms"]["heal"]["entries"][0].update(av="luck"))
        bad(lambda d: d["spell_cases"].pop())
        bad(lambda d: d["spell_cases"][1].update(listed=[1, 2, 3], controls=[4, 5]))
        bad(lambda d: d["spell_cases"][0].update(base=5))
        bad(lambda d: d["forms"]["cure"].update(plugin="Other.esm"), "B")
        bad(lambda d: d["forms"]["effect_addiction"].update(id=0x300000), "B")
        with self.assertRaises(ValueError):
            ef1_design.steps("D", INPUTS, LOG)
        for good in (f'cgf "osp_probe.EfTrack" "{LOG}" "k1" "Fallout4.esm" 5 1 3 0 1',
                     f'cgf "osp_probe.EfSpells" "{LOG}" "k1" "Fallout4.esm" 0 1 2 3 4',
                     f'cgf "osp_probe.EfAddict" "{LOG}" "k1" "Fallout4.esm" 5 8 6 300 1',
                     f'cgf "osp_probe.EfDose" "{LOG}" "k1" "Fallout4.esm" 5 8 6 7 90803001',
                     "set g to player.hasmagiceffect 0000abcd", "set g to player.hasspell 0000abcd"):
            core.validate_command(good)
        for bad_command in (f'cgf "osp_probe.EfTrack" "{LOG}" "k1" "Fallout4.esm" 5 1 3 0',
                            f'cgf "osp_probe.EfAddict" "{LOG}" "k1" "Fallout4.esm" 5 8 6 300 1 2',
                            f'cgf "osp_probe.EfDose" "{LOG}" "k1" "Fallout4.esm" 5 8 6 7',
                            "set g to player.hasmagiceffectkeyword 0000abcd", "player.addspell 0000abcd",
                            "player.cast 0000abcd"):
            with self.assertRaises(ValueError):
                core.validate_command(bad_command)


class PlanTests(unittest.TestCase):
    def plan(self, part, hits=True):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"ef1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            if hits:
                (tmp/"osp_hits.pex").write_bytes(b"hits")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="ef1", prepared=prepared, ef1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("A")
        e_ = plan["experiment"]
        self.assertEqual((e_["name"], e_["part"], e_["design_sha256"]), ("ef1", "A", ef1_design.design_digest()))
        self.assertEqual(e_["probe"]["log"], "osp_" + plan["token"])
        self.assertEqual([x["script"] for x in e_["probe"]["extra"]], ["osp_hits"])
        self.assertIn("ef1", harness.PROBE_EXPERIMENTS)
        with self.assertRaises(ValueError):
            self.plan("P", hits=False)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["C1", "--ef1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["EF1", "--dry-run"])  # no --probe


# ---------------------------------------------------------------------------- a simulated game

BASE = dict(health=1000.0, ap=100.0, speed=100.0, poison=0.0, perception=5.0, intelligence=5.0, charisma=5.0,
            strength=5.0, addiction=100.0, addictioncount=0.0, endurance=5.0, carryweight=200.0, rads=0.0)


def values(case, r, t, game):
    """(value, base, maximum) per actor value role at time t of a case, in a game with the switches of `game`."""
    t2 = r["at"]
    out = {k: [v, v, v] for k, v in BASE.items()}
    h = out["health"]
    h[0] -= r.get("damage", 0)
    out["ap"][0] -= r.get("ap_damage", 0)
    rads = r.get("rads", 0)
    if case.startswith("rads_"):
        out["rads"] = [rads, 0.0, rads]
        if game["rads_cut"]:
            h[0] = 1000 - rads - r.get("damage", 0)
        return out

    if t < 0 and case not in ("rads_down", "cell_other", "cell_back", "harm_attr_end", "ability_remove"):
        return out  # the read before the first action

    def rate(m, a, b):
        return m * max(0.0, min(t, b) - a)
    scale = 1.0 if game["duration"] == "real" or case != "heal_ts40" else 0.5
    if case in ("heal_rate", "heal_ts40"):
        h[0] += rate(4, 0, 10 * scale)
    elif case == "ap_hurt":
        h[0] += rate(4.5, 0, 10)
        out["ap"][0] += 50
    elif case == "instant":
        h[0] += 9
        out["rads"] = [12.0, 0.0, 12.0]
    elif case == "ability_remove":
        out["charisma"] = [6.0, 5.0, 6.0] if t < 0 else [5.0, 5.0, 5.0]
    elif case == "rads_down":
        r0 = max(0.0, 12 - rate(60, 0, 5))
        out["rads"] = [r0, 0.0, 12.0] if r0 else [0.0, 0.0, 0.0]
    elif case == "harm":
        h[0] -= 30
    elif case == "harm_attr":
        h[0] += rate(2, 0, 10)
        out["rads"] = [7.0, 0.0, 7.0]
        out["perception"] = [4.0, 5.0, 4.0]
    elif case == "heal_full" and game.get("heal_layer") == "modifier":
        h[0] += rate(4, 0, 10)
    elif case == "ap_full" and game.get("heal_layer") == "modifier":
        h[0] += rate(4.5, 0, 10)
        out["ap"][0] += 50
    elif case in ("spell_cast", "spell_twice", "spell_dispel", "addspell_short", "death_cast"):
        level = 0
        if case == "addspell_short":
            level = 1 if t < t2 and game.get("addspell") != "by_type" else 0
        elif case == "spell_dispel":
            level = 1 if t < t2 else 0
        elif case == "spell_twice":
            if game["stack"] == "add":
                level = (1 if t < 7 else 0) + (1 if t2 <= t < t2 + 7 else 0)
            else:
                level = 1 if t < t2 + 7 else 0
        else:
            level = 1 if t < 7 else 0
        out["speed"] = [100.0 + level, 100.0, 100.0 + level]
    elif case == "heal_twice":
        h[0] += rate(4, 0, 10) + (rate(4, t2, t2 + 10) if game["stack"] == "add" else
                                   rate(4, t2, t2 + 10) - rate(4, t2, 10))
    elif case == "heal_two_items":
        h[0] += rate(4, 0, 10) + rate(11, t2, t2 + 10)
    elif case in ("cond_add", "cond_remove"):
        first, then = (2, 3) if case == "cond_add" else (3, 2)
        if game["conditions"] == "at_start":
            h[0] += rate(first, 0, 10)
        else:
            h[0] += rate(first, 0, t2) + rate(then, t2, 10)
        out["rads"] = [4.0, 0.0, 4.0]
    elif case == "ability_held":
        out["addictioncount"] = [1.0, 0.0, 1.0] if t < t2 else [0.0, 0.0, 0.0]
    elif case in ("ability_attr_held", "ability_add"):
        out["charisma"] = [6.0, 5.0, 6.0] if (t < t2 or case == "ability_add") else [5.0, 5.0, 5.0]
    elif case in ("fortify", "cell_other", "cell_back"):
        out["poison"] = [250.0, 0.0, 250.0]
    return out


def has(case, r, t, game):
    t2 = r["at"]
    if t < 0:  # the read before the first action
        return {"spell_cast": "me 0 fs 0", "spell_twice": "me 0 fs 0", "spell_dispel": "me 0 fs 0",
                "addspell_short": "me 0 fs 0", "death_cast": "me 0 fs 0", "fortify": "me 0 fs -1",
                "cond_add": "xp 0 fs -1", "cond_remove": "xp 1 fs -1", "ability_remove": "x -1 fs 1",
                "ability_held": "x -1 fs 0", "ability_attr_held": "x -1 fs 0", "ability_add": "x -1 fs 0",
                }.get(case, has(case, r, 0.0, game))
    if case in ("spell_cast", "spell_twice", "death_cast"):
        on = t < 7 or (case == "spell_twice" and t < t2 + 7)
        return f"me {int(on)} fs 0"
    if case == "spell_dispel":
        return f"me {int(t < t2)} fs 0"
    if case == "addspell_short":
        return f"me {int(t < t2 and game.get('addspell') != 'by_type')} fs {int(t < t2)}"
    if case == "death_after":
        return "me 0 fs 0"
    if case in ("fortify", "cell_other", "cell_back"):
        return "me 1 fs -1"
    if case == "cond_add":
        return f"xp {int(t >= t2)} fs -1"
    if case == "cond_remove":
        return f"xp {int(t < t2)} fs -1"
    if case in ("ability_held", "ability_attr_held"):
        return f"x -1 fs {int(t < t2)}"
    if case == "ability_add":
        return "x -1 fs 1"
    if case == "ability_remove":
        return "x -1 fs 0"
    if case == "addictive_one":
        return "xs 0 fs -1"
    return "x -1 fs -1"


def avtext(vals, roles):
    """The game's percentage (the pilot): the value over the base, 1 at a base of 0."""
    words = []
    for role in roles:
        v, b, m = vals[role]
        p = v / b if b != 0 else 1.0
        words.append(f"{ef1_design.AV_INDEX[role]}:{v:.6f}:{b:.6f}:{p:.6f}")
    return " ".join(words)


def track_lines(r, game, start=100.0):
    case, t = r["case"], r["tag"]
    out = [f"{t} trkbegin {start:.3f} {has(case, r, -1, game)} | {avtext(values(case, r, -1.0, game), r['avs'])}"]
    out.append(f"{t} act 1 0.010000 {r['action']} 0 1 0" if r["action"] == 1 else f"{t} act 1 0.010000 {r['action']} 1")
    step, now, done = 0.05, 0.05, False
    while now < r["seconds"]:
        if r["second"] and not done and now >= r["at"]:
            out.append(f"{t} act 2 {now:.6f} {r['second']} 1")
            done = True
        out.append(f"{t} trk {now:.6f} {now + 0.001:.6f} {has(case, r, now, game)} | "
                   f"{avtext(values(case, r, now, game), r['avs'])}")
        now += step
    out.append(f"{t} trkend {len(out)} {r['seconds']:.3f} 0 0")
    return out


def lines_for(part, game):
    steps, reads = ef1_design.steps(part, INPUTS, LOG)
    lines, clock = [], 100.0
    scratch = None
    rng = random.Random(7)
    perks = {"perk_cond": 0}
    for r in reads:
        t = r["tag"]
        q = r["question"]
        if q == "track":
            lines += track_lines(r, game, clock)
            clock += r["seconds"] + 6
        elif q == "global":
            if r["global_role"] == "timescale":
                lines.append(f"{t} global {20.0 if r['phase'] != 'set 40' else 40.0:.6f}")
                continue
            if r["phase"].endswith("sentinel"):
                v = ef1_design.SENTINEL
            elif r["case"] == "perks":
                v = 0
            elif r["case"] == "fn214":
                v = 1 if r["phase"] == "during" else 0
            else:
                v = 1 if r["phase"] == "held" else 0
            lines.append(f"{t} global {float(v):.6f}")
        elif q == "spells":
            c = next(x for x in INPUTS["spell_cases"] if x["role"] == r["case"])
            hs = [1] * len(c["listed"]) + [0] * len(c["controls"])
            hs = (hs + [-1, -1, -1, -1])[:4]
            lines.append(f"{t} spells 12345 0 " + " ".join(map(str, hs)))
            lines.append(f"{t} spells 12345 1 " + " ".join(map(str, hs)))
        elif q == "addict":
            k = 0
            for i in range(r["doses"]):
                held = 1 if (i * 7919 + r["mode"]) % 10 == 0 else 0
                k += held
                lines.append(f"{t} dose {i} {held} 100.000000 75.000000 0 {clock + i:.3f}")
            lines.append(f"{t} doseend {r['doses']} {k} {clock + r['doses']:.3f}")
        elif q == "dose":
            lines += dose_lines(r, game, rng)
        elif q in ("arm", "av"):
            lines.append(f"{t} {'hitsarm 1' if q == 'arm' else 'hitsav 0 1'}")
        else:
            lines.append(f"{t} {q} 1")
    return lines


def dose_lines(r, game, rng):
    """EfDose: the engine's game draws the record's chance (0.1) per dose; the other game addicts when the odds
    (-70, +25 a dose, back to -70 with the cure) reach 100."""
    t, out, seen = r["tag"], [], 0
    odds, held = -70.0, False

    def one(c, i):
        nonlocal odds, held, seen
        b = odds
        odds += 25
        new = (rng.random() < 0.1) if game.get("addiction") != "threshold" else (odds >= 100)
        held = held or new
        out.append(f"{t} dose {c} {i} {int(held)} {int(held)} 0.000000 {float(held):.6f} {b:.6f} {odds:.6f} 1.0")
        return held
    for c in range(r["n"]):
        if r["mode"] in (1, 3):
            o0 = odds
            odds, held = -70.0, False
            out.append(f"{t} cure {c} {o0:.6f} -70.000000 -70.000000 0 0 0.000000 1.0")
        if r["mode"] == 3:
            for i in range(12):
                if one(c, i):
                    seen += 1
                    break
        else:
            seen += one(c, 0)
    out.append(f"{t} doseend {r['n']} {seen} 2.0")
    return out


def write_run(folder, part, lines):
    steps, reads = ef1_design.steps(part, INPUTS, LOG)
    plan = dict(name="ef1", plugin_installed_sha256="1" * 64,
                experiment=dict(name="ef1", part=part, design_version=ef1_design.VERSION,
                                design_sha256=ef1_design.design_digest(), inputs=INPUTS, inputs_sha256="2" * 64,
                                reads=reads, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder/"plan.json").write_text(json.dumps(plan))
    (folder/"result.json").write_text(json.dumps(dict(captures=[])))
    (folder/"ready.json").write_text(json.dumps(dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))))
    (folder/"probe.log").write_text("\n".join(f"[12/06/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")


ENGINE = dict(rads_cut=True, duration="real", stack="add", conditions="at_start")
OTHER = dict(rads_cut=False, duration="scaled", stack="refresh", conditions="continuous", heal_layer="modifier",
             addspell="by_type", addiction="threshold")


class AnalysisTests(unittest.TestCase):
    def run_part(self, part, game):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            write_run(tmp, part, lines_for(part, game))
            return analyze_ef1.analyse(tmp)

    def test_engine_game(self):
        a = self.run_part("A", ENGINE)
        self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
        v = {k: r["verdict"] for k, r in a["rules"].items()}
        for rule in ("effect_rate_per_second_v1", "effect_duration_real_seconds_v1", "effect_recover_modifier_layer_v1",
                     "effect_instant_once_v1", "effect_change_damage_layer_v1", "effect_change_modifier_layer_v1",
                     "effect_detrimental_negative_v1", "effect_stack_add_v1", "effect_conditions_at_start_v1",
                     "effect_rads_cut_max_health_v1", "effect_natives_v1", "effect_addspell_constant_v1",
                     "cond_fn_214_magic_effect_v1", "cond_fn_264_spell_v1", "effect_model_apply_records_v1"):
            self.assertEqual(v[rule], "confirmed", (rule, a["rules"][rule]))
        self.assertEqual(v["effect_stack_refresh_v1"], "corrected")
        self.assertEqual(v["effect_list_record_order_v1"], "not measured")
        self.assertEqual(a["rules"]["effect_stack_add_v1"]["reported"]["heal_two_items"]["fits"], ["both"])

    def test_other_game(self):
        a = self.run_part("A", OTHER)
        v = {k: r["verdict"] for k, r in a["rules"].items()}
        self.assertEqual(v["effect_rads_cut_max_health_v1"], "corrected")
        self.assertEqual(v["effect_stack_add_v1"], "corrected")
        self.assertEqual(v["effect_stack_refresh_v1"], "confirmed")
        self.assertEqual(v["effect_conditions_at_start_v1"], "corrected")
        self.assertEqual(v["effect_duration_real_seconds_v1"], "corrected")
        self.assertEqual(v["effect_change_damage_layer_v1"], "corrected")
        self.assertEqual((v["effect_addspell_constant_v1"], a["rules"]["effect_addspell_constant_v1"]["model"]),
                         ("corrected", "by_type"))
        c = {k: r["verdict"] for k, r in self.run_part("C", ENGINE)["rules"].items()}
        self.assertEqual((c["effect_detrimental_negative_v1"], c["effect_addspell_constant_v1"]), ("confirmed", "confirmed"))
        b = self.run_part("B", OTHER)["rules"]["effect_addiction_chance_v1"]
        self.assertEqual((b["verdict"], b["model"], b["fresh"]["seen"], set(b["cycles"]["seen_at"])),
                         ("corrected", "threshold", 0, {6}))

    def test_part_b_and_pilot(self):
        a = self.run_part("B", ENGINE)
        r = a["rules"]
        self.assertEqual(r["effect_start_spell_lists_v1"]["verdict"], "confirmed")
        add = r["effect_addiction_chance_v1"]
        self.assertEqual(add["fresh"]["valid"], 300)
        self.assertEqual(add["verdict"], "confirmed", add)
        p = self.run_part("P", ENGINE)
        self.assertTrue(p["reported_only"])
        self.assertTrue(all(x["verdict"] in ("pilot (reported)", "not measured", "reported")
                            for x in p["rules"].values()))

    def test_result_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            for part, game in (("A", ENGINE), ("P", ENGINE), ("B", OTHER)):
                d = Path(tmp)/part
                d.mkdir()
                write_run(d, part, lines_for(part, game))
                analyze_ef1.analyse(d)
                runs.append(d)
            data = harness_result.build_ef1(runs, "windows", "0123abc", "2026-12-06")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual(data["verdicts"]["effect_addiction_chance_v1"], "corrected")
            self.assertEqual(data["verdicts"]["effect_rate_per_second_v1"], "confirmed")
            hz = data["models"]["B"]["after_the_run"]["addiction"]["by_dose"]
            self.assertEqual(hz[6]["addicted"], 25)
            with self.assertRaises(ValueError):
                harness_result.build_ef1(runs[:1] * 2, "windows", "0123abc", "2026-12-06")

    def test_result_summary_part_c(self):
        # Part C judges the sign and AddSpell rules when present; part A's verdicts of those are reported.
        with tempfile.TemporaryDirectory() as tmp:
            runs = []
            for part, game in (("A", OTHER), ("C", ENGINE)):
                d = Path(tmp)/part
                d.mkdir()
                write_run(d, part, lines_for(part, game))
                analyze_ef1.analyse(d)
                runs.append(d)
            only_a = harness_result.build_ef1(runs[:1], "windows", "0123abc", "2026-12-06")
            self.assertEqual(only_a["verdicts"]["effect_addspell_constant_v1"], "corrected")
            data = harness_result.build_ef1(runs, "windows", "0123abc", "2026-12-06")
            self.assertEqual(harness_result.check(data), [])
            self.assertEqual((data["verdicts"]["effect_detrimental_negative_v1"],
                              data["verdicts"]["effect_addspell_constant_v1"]), ("confirmed", "confirmed"))
            self.assertEqual(data["verdicts"]["effect_stack_add_v1"], "corrected")
            self.assertEqual(data["models"]["A"]["rules"]["effect_addspell_constant_v1"]["verdict"], "corrected")

    def test_interval(self):
        lo, hi = analyze_ef1.clopper_pearson(5, 50, 0.95)
        self.assertAlmostEqual(lo, 0.0333, places=3)
        self.assertAlmostEqual(hi, 0.2181, places=3)
        self.assertEqual(analyze_ef1.clopper_pearson(0, 10)[0], 0.0)


if __name__ == "__main__":
    unittest.main()
