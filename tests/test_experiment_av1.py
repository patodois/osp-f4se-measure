# SPDX-License-Identifier: MIT OR Apache-2.0
"""AV1 (docs/av1.md): the design's commands and their closed patterns, the
private input's checks, and both parts run whole against a fake game that
writes the probe's log and the snapshots from synthetic rules; then the
analysis's verdicts and the public summary's check. Synthetic records and
synthetic logs only."""
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_av1
import av1_design
import experiment_core as core
import harness_result
import run_experiment as harness
import windows_desktop as win
from test_experiment_windows import Fake

LOG = "osp_" + "0123456789abcdef" * 2
EDITOR = dict(experience="AvExp", health="AvHp", action_points="AvAp", carry_weight="AvCw", intelligence="AvInt",
              strength="AvStr", endurance="AvEnd", agility="AvAgi", listed_one="AvL1", unlisted_one="AvU1")
INPUTS = dict(
    actor_values={role: dict(plugin="test.esm", id=0x100 + i, editor_id=name)
                  for i, (role, name) in enumerate(EDITOR.items())},
    references=dict(fixed_ref=dict(plugin="test.esm", id=0xA01), rel_ref=dict(plugin="test.esm", id=0xA02)),
    bases=dict(fixed_base=dict(plugin="test.esm", id=0xB01), half_base=dict(plugin="test.esm", id=0xB02),
               three_halves=dict(plugin="test.esm", id=0xB03)),
    base_values=dict(actors=["player", "fixed_ref"], placed=["fixed_base"], avs=["listed_one", "unlisted_one", "health"],
                     expected={a: dict(listed_one=dict(listed=True, records=7.0),
                                       unlisted_one=dict(listed=False, default=2.0),
                                       health=dict(listed=True, records=80.0, derived=True))
                               for a in ("player", "fixed_ref", "fixed_base")}),
    relative=dict(references=["rel_ref"], placed=["fixed_base", "half_base", "three_halves"],
                  words=dict(rel_ref=dict(pc_level_mult=True, word=1000, min=2, max=0),
                             fixed_base=dict(pc_level_mult=False, word=6, min=0, max=0),
                             half_base=dict(pc_level_mult=True, word=750, min=0, max=0),
                             three_halves=dict(pc_level_mult=True, word=1500, min=15, max=30))),
    changes=dict(actors=["player", "fixed_ref"], avs=["strength"]))


def total(level):
    return (level - 1) * 200 + 75 * (level - 1) * (level - 2) / 2


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in av1_design.PARTS:
            text, reads = av1_design.sequence(part, INPUTS, LOG)
            steps = core.parse_sequence(text)  # validates every command
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            calls = [c for s in steps for c in s.get("commands", []) if c.startswith("cgf ")]
            self.assertEqual(len(calls), len(reads) + 1 + sum(c.split('"')[1].endswith("Mark") for c in calls))
            self.assertEqual(sum(r["question"] == "xp_curve" for r in reads), 102)
            # A call that changes the game is alone in its batch.
            for s in steps:
                changers = [c for c in s.get("commands", []) if re.search(r'"osp_probe\.(Change|RewardXP)"', c)]
                if changers:
                    self.assertEqual(len([c for c in s["commands"] if '"osp_probe.Mark"' not in c]), 1)

    def test_part_a_and_b_contents(self):
        text, reads = av1_design.sequence("A", INPUTS, LOG)
        self.assertIn("player.modav AvExp 10", text); self.assertIn("player.modav AvExp 5000", text)
        self.assertIn("player.setav AvInt 10", text)
        self.assertIn(f'cgf "osp_probe.Change" "{LOG}" "k', text)
        self.assertEqual(sum(r["question"] == "changes" for r in reads), 2 * len(av1_design.PROTOCOL))
        self.assertEqual(text.count("snapshot ch"), len(av1_design.PROTOCOL))
        text, reads = av1_design.sequence("B", INPUTS, LOG)
        self.assertEqual([l for l in text.splitlines() if "setlevel" in l],
                         [f"player.setlevel {n}" for n in av1_design.LEVELS])
        self.assertIn(f'"osp_probe.Placed" "{LOG}"', text)
        self.assertEqual(len(av1_design.design_digest()), 64)

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS)); del bad["actor_values"]["experience"]
        with self.assertRaisesRegex(ValueError, "experience"):
            av1_design.sequence("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["relative"]["references"] = ["nobody"]
        with self.assertRaisesRegex(ValueError, "not a reference"):
            av1_design.sequence("B", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["actor_values"]["health"]["id"] = 0
        with self.assertRaises(ValueError):
            av1_design.sequence("A", bad, LOG)
        with self.assertRaises(ValueError):
            av1_design.sequence("C", INPUTS, LOG)
        with self.assertRaises(ValueError):
            core.validate_command(f'cgf "osp_probe.Change" "{LOG}" "k1" "player" 0 "test.esm" 1 "set" 5 6 7')
        core.validate_command("player.modav AvExp 25")

    def test_relative_candidates(self):
        c = analyze_av1.relative_candidates(7, dict(pc_level_mult=True, word=750, min=0, max=0))
        self.assertEqual(c, dict(floor=5.0, round_half_up=5.0, round_half_even=5.0, ceil=6.0))
        c = analyze_av1.relative_candidates(7, dict(pc_level_mult=True, word=1500, min=15, max=30))
        self.assertEqual(set(c.values()), {15.0})
        c = analyze_av1.relative_candidates(30, dict(pc_level_mult=True, word=1500, min=15, max=30))
        self.assertEqual(set(c.values()), {30.0})
        self.assertEqual(analyze_av1.relative_candidates(9, dict(pc_level_mult=False, word=6)), dict(fixed=6.0))
        # The post-run observation keeps a lower bound of 0 as 0.
        self.assertEqual(analyze_av1.floor_as_written(1, dict(pc_level_mult=True, word=750, min=0, max=0)), 0.0)
        self.assertEqual(analyze_av1.floor_as_written(11, dict(pc_level_mult=True, word=1500, min=15, max=30)), 16.0)
        self.assertEqual(analyze_av1.floor_as_written(30, dict(pc_level_mult=True, word=1100, min=20, max=35)), 33.0)


class FakeGame:
    """Synthetic rules: the hypothesis's XP curve, E1's derived values, rewards
    multiplied by 1 + 0.03 Intelligence and floored, base values as expected, the
    relative level floored, and changes as base / modifier / damage."""
    def __init__(self):
        self.level, self.xp, self.special = 1, 0.0, dict(AvStr=1.0, AvEnd=1.0, AvAgi=1.0, AvInt=1.0)
        self.avs = {}  # (actor, editor) -> [base, modifier, damage]

    def entry(self, actor, editor):
        if (actor, editor) not in self.avs:
            base = dict(AvL1=7.0, AvU1=2.0, AvStr=self.special["AvStr"] if actor == "player" else 4.0).get(editor, 0.0)
            self.avs[(actor, editor)] = [base, 0.0, 0.0]
        return self.avs[(actor, editor)]

    def triple(self, actor, editor):
        if actor == "player" and editor in ("AvHp", "AvAp", "AvCw", "AvExp"):
            top = self.derived(editor)
            return top, top, 1.0
        base, mod, dmg = self.entry(actor, editor)
        top = base + mod
        return top - dmg, base, (top - dmg) / top if top else 0.0

    def derived(self, editor):
        e, a, s = self.special["AvEnd"], self.special["AvAgi"], self.special["AvStr"]
        return dict(AvHp=80 + 5 * e + (self.level - 1) * (2.5 + 0.5 * e), AvAp=60 + 10 * a, AvCw=200 + 10 * s,
                    AvExp=self.xp)[editor]

    def relevel(self):
        while total(self.level + 1) <= self.xp:
            self.level += 1

    def rows(self):
        rows = []
        for editor in ("AvExp", "AvHp", "AvAp", "AvCw", "AvStr", "AvEnd", "AvAgi", "AvInt", "AvL1", "AvU1"):
            if editor in ("AvEnd", "AvAgi", "AvInt"):
                v = self.special[editor]; rows.append(dict(editor_id=editor, base=v, current=v, maximum=v)); continue
            value, base, pct = self.triple("player", editor)
            rows.append(dict(editor_id=editor, base=base, current=value, maximum=value / pct if pct else value))
        return rows

    def call(self, function, args):
        name = {v["id"]: k for k, v in INPUTS["references"].items()}
        av = {v["id"]: v["editor_id"] for v in INPUTS["actor_values"].values()}
        def actor(p, i): return "player" if p == "player" else name[i]
        def fmt(*v): return " ".join(f"{x:.6f}" if isinstance(x, float) else str(x) for x in v)
        if function == "XPForLevel":
            return f"xpfor {int(total(args[0]))}"
        if function == "Player":
            return "player " + fmt(1.0, 2.0, 3.0, 0.0, 0.0, 90.0, self.level)
        if function == "Values":
            return "values " + fmt(*self.triple(actor(args[0], args[1]), av[args[3]]))
        if function == "Level":
            return f"level {max(2, self.level)}"
        if function == "Placed":
            base = {v["id"]: k for k, v in INPUTS["bases"].items()}[args[1]]
            w = INPUTS["relative"]["words"][base]
            level = w["word"] if not w["pc_level_mult"] else min(w["max"] or 999, max(w["min"] or 1, math.floor(self.level * w["word"] / 1000)))
            text = f"placed {level}"
            if args[3]:
                text += " " + fmt(*self.triple(base, av[args[3]]))
            return text
        if function == "Change":
            who, editor, op, x = actor(args[0], args[1]), av[args[3]], args[4], float(args[5])
            before = self.triple(who, editor)
            e = self.entry(who, editor)
            if op == "set": e[0] = x
            elif op == "mod": e[1] += x
            elif op == "damage": e[2] += x
            elif op == "restore": e[2] = max(0.0, e[2] - x)
            if who == "player" and editor in self.special: self.special[editor] = e[0]
            return "change " + fmt(*before, *self.triple(who, editor))
        if function == "RewardXP":
            before = (self.xp, self.level)
            gain = args[0] if args[1] else math.floor(args[0] * (1 + 0.03 * self.special["AvInt"]))
            self.xp += gain; self.relevel()
            return "reward " + fmt(float(before[0]), before[1], float(self.xp), self.level)
        raise AssertionError(function)

    def console(self, line):
        words = line.split()
        if words[0] == "player.modav": self.xp += float(words[2]); self.relevel()
        elif words[0] == "player.setav": self.special[words[1]] = float(words[2])
        elif words[0] == "player.setlevel": self.level = int(words[1]); self.xp = total(self.level)


def arguments(line):
    """A cgf line's function and arguments (quoted strings, whole numbers)."""
    parts = re.findall(r'"([^"]*)"|(-?[0-9]+)', line[4:])
    words = [q if q else int(n) for q, n in parts]
    return words[0].split(".")[1], words[1], words[2:]


class Av1RunTests(Fake):
    def test_both_parts_whole(self):
        with tempfile.TemporaryDirectory() as directory:
            runs = [self.run_part(Path(directory), part) for part in ("A", "B")]
            a = json.loads((runs[0]/"analysis-av1.json").read_text())
            b = json.loads((runs[1]/"analysis-av1.json").read_text())
            self.assertEqual(a["probe_log"]["answered"], a["probe_log"]["calls"])
            self.assertEqual(a["xp_curve"]["verdict"], "confirmed"); self.assertEqual(b["xp_curve"]["verdict"], "confirmed")
            self.assertEqual(a["xp_curve"]["steps"][0], dict(level=1, step_to_next=200.0))
            self.assertEqual(a["xp_console"]["verdict"], "confirmed")
            self.assertTrue(a["xp_console"]["experience_is_running_total"])
            self.assertEqual([s["level"] for s in a["xp_console"]["steps"]][3:6], [1, 2, 2])
            self.assertEqual(a["xp_reward"]["variants_matching_every_step"], ["floor"])
            self.assertEqual(a["base_values"]["verdict_records"], "confirmed")
            self.assertEqual(a["base_values"]["verdict_default"], "confirmed")
            ops = a["changes"]["per_op"]
            self.assertIn("base_is_amount", ops["set"]["holds"]); self.assertIn("damage_kept", ops["set"]["holds"])
            self.assertIn("value_down_by_amount", ops["damage"]["holds"])
            self.assertIn("maximum_by_amount", ops["mod"]["holds"]); self.assertIn("base_by_amount", ops["mod"]["fails"])
            self.assertIn("value_up_to_no_damage", ops["restore"]["holds"])
            self.assertEqual(b["derived"]["verdict_within"], "confirmed")
            self.assertEqual(b["experience_after_setlevel"]["equals_total_for_level"], len(av1_design.LEVELS))
            rel = {(e["actor"], e["placed"]): e for e in b["relative"]}
            self.assertEqual(rel[("half_base", True)]["variants_matching_every_point"], ["floor"])
            self.assertEqual(rel[("fixed_base", True)]["variants_matching_every_point"], ["fixed"])
            self.assertEqual(b["relative_verdict"], dict(verdict="confirmed", settling_actors=2,
                                                         variants_shared_by_settling_actors=["floor"]))
            # The synthetic game holds a lower bound of 0 at 1, so the as-written floor misses level 1 only.
            self.assertEqual(rel[("half_base", True)]["floor_bounds_as_written"], rel[("half_base", True)]["read"] - 1)
            self.assertEqual({d["experience_minus_total"] for d in b["experience_after_setlevel"]["differences"]}, {0.0})
            summary = harness_result.build(runs[0], "synthetic platform", "0000000", "2026-12-05", also=runs[1])
            self.assertEqual(harness_result.check(summary), [])
            self.assertEqual(summary["experiment"], "AV1"); self.assertEqual(summary["method"]["parts"], ["A", "B"])
            self.assertTrue(summary["accepted_measurement"], summary["verdicts"])
            self.assertEqual(summary["verdicts"]["relative_levels"], "confirmed")

    def run_part(self, root, part):
        game_dir = root/("game" + part); (game_dir/"Data/Scripts").mkdir(parents=True)
        (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
        docs = root/("Documents" + part); (docs/"TestSaves").mkdir(parents=True)
        (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        custom = b"[General]\r\nSLocalSavePath=TestSaves\\\r\n"
        (docs/"Fallout4Custom.ini").write_bytes(custom)
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        prepared = root/"prepared"; prepared.mkdir(exist_ok=True)
        (prepared/"av1.json").write_text(json.dumps(INPUTS))
        (root/"osp_probe.pex").write_bytes(b"synthetic compiled probe")
        args = mock.Mock(game_dir=game_dir, documents=docs, experiment="AV1", design="minimal", prepared=prepared,
                         output=root/"runs", console_keycode=win.CONSOLE, start_timeout=1, snapshot_timeout=1,
                         run_timeout=100, saves_dir=None, input_source=None, difficulty=None, settings_list=None,
                         load_by_startup_command=False, settle_seconds=0, console_keycode_scan=None,
                         probe=root/"osp_probe.pex", av1_part=part)
        plan = harness.prepare_plan(args); plan["plugin_matches"] = True
        out = docs/"F4SE/osp-measure"; counters = dict(snap=1)
        fake = FakeGame(); state = dict(log=None)
        catalogue = ["cgf", "setlevel", "setav", "modav", "ospsnap", "qqq"]
        settings = [dict(name=n, found=True, value=v) for n, v in
                    (("iXPBase", 200), ("iXPBumpBase", 75), ("fXPModBase", 1.0), ("fXPModMult", 0.03))]

        class Game:
            alive_now = True
            def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
            def discover(self): return True
            def alive(self): return self.alive_now
            def stop(self): self.alive_now = False

        def snapshot(sequence, tag, mode, event="console_snapshot"):
            value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4,
                         capture_mode=mode, player=dict(level=fake.level, actor_values=fake.rows()),
                         capabilities=dict(light_capture=True), console_commands=catalogue,
                         game_settings=dict(items=settings), game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23"))
            (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

        def run_lines(lines):
            scripts = docs/"Logs/Script"
            for line in filter(None, lines):
                if not line.startswith("cgf "):
                    if line not in ("ospsnap",): fake.console(line)
                    continue
                self.assertTrue((game_dir/"Data/Scripts/osp_probe.pex").is_file())
                function, log, rest = arguments(line)
                (scripts/"User").mkdir(parents=True, exist_ok=True)
                if function == "Open":
                    state["log"] = scripts/"User"/(log + ".0.log"); state["log"].write_text(""); continue
                tag, rest = rest[0], rest[1:]
                text = "mark 1" if function == "Mark" else fake.call(function, rest)
                with state["log"].open("a") as stream:
                    stream.write(f"[12/05/2026 - 01:00:00PM] osp {tag} {text}\n")

        def launch(*a, **k):
            snapshot(1, "", "full", "post_load_game")
            return mock.Mock(pid=21)

        def action(console, command=None, toggle=False, keys=()):
            if toggle:
                console.opened = not console.opened
            if command in (None, "qqq"):
                if command == "qqq": console.game.alive_now = False
                return
            batch = (game_dir/(command.split()[1]+".txt")).read_bytes().decode("ascii").split("\r\n")
            control = (out/"control.tag").read_text().splitlines()
            run_lines(batch)
            if "ospsnap" in batch:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")

        with mock.patch.object(harness, "launch_preflight", return_value=dict(processes={10: "steam.exe"})), \
             mock.patch.object(harness, "require_accessibility"), \
             mock.patch.object(harness, "OwnedGame", Game), \
             mock.patch.object(harness.Console, "action", action), \
             mock.patch.object(harness.time, "sleep"), \
             mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"):
            run = harness.execute(plan, args)
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"], result)
        self.assertEqual(sorted(p.name for p in (game_dir/"Data/Scripts").iterdir()), [])
        self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), custom)
        self.assertFalse((docs/"Logs").exists() and any((docs/"Logs").rglob("*.log")))
        analyze_av1.analyse(run)
        return run


if __name__ == "__main__":
    unittest.main()
