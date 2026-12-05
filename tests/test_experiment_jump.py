# SPDX-License-Identifier: MIT OR Apache-2.0
"""JUMP (a situation file as a console batch): the format, the closed patterns,
the read-outs from a console output file, the watched file's removal, and a
whole simulated run against a fake game. Synthetic records only."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_jump
import experiment_core as core
import run_experiment as harness
import situation
import windows_desktop as win
from test_experiment_windows import Fake

SITUATION = """osp-situation 1
# synthetic records only
label a room after waking
start test.esm:00000A01/RoomCell 10 -20.5 3 180
stage QuestOne 1
item player test.esm:00000B01 3
av player test.esm:00000C01/Health 100
av player test.esm:00000C02 50
level 5
actor test.esm:00000D01 test.esm:00000A01 1 2 3
global test.esm:00000E01/SomeGlobal 2
perk test.esm:00000F01
faction player test.esm:00000F02 1
lock test.esm:00000F03 25
unlock test.esm:00000F05
weather test.esm:00000F04
hour 13.5
seek record.input 30
read stage QuestOne
read stagedone QuestOne 1
read objective QuestOne 1
read running test.esm:00000A10
read x
read angle
"""
ORDER = {"test.esm": 1}


class FormatTests(unittest.TestCase):
    def test_every_directive_becomes_a_command_or_a_reason(self):
        batch = situation.compile_batch(situation.parse(SITUATION), ORDER, "console")
        self.assertEqual(batch["load"], ["coc RoomCell"])
        self.assertEqual(batch["changes"][:4], ["player.setpos x 10", "player.setpos y -20.5",
                                               "player.setpos z 3", "player.setangle z 270"])
        for command in ("setstage QuestOne 1", "player.additem 01000B01 3", "player.setav Health 100",
                        "player.setlevel 5", "01000D01.moveto player", "01000D01.setpos z 3",
                        "set SomeGlobal to 2", "player.addperk 01000F01", "player.addtofaction 01000F02 1",
                        "01000F03.lock 25", "01000F05.unlock", "fw 01000F04", "set gamehour to 13.5"):
            self.assertIn(command, batch["changes"])
        self.assertEqual([r["command"] for r in batch["reads"]],
                         ["getstage QuestOne", "getstagedone QuestOne 1", "getobjectivedisplayed QuestOne 1",
                          "getquestrunning 01000A10", "player.getpos x", "player.getangle z"])
        self.assertEqual([r["directive"].split()[0] for r in batch["not_applied"]], ["av", "seek"])
        # Every line is accounted for: applied, read or not applied (label aside).
        lines = [l for l in SITUATION.splitlines()[1:] if l and not l.startswith(("#", "label"))]
        self.assertEqual(len(batch["applied"]) + len(batch["reads"]) + len(batch["not_applied"]), len(lines))
        for command in batch["load"] + batch["changes"] + [r["command"] for r in batch["reads"]]:
            core.validate_command(command)

    def test_refusals(self):
        for text in ("osp-situation 2\n", "label x\n", "osp-situation 1\nteleport 1\n",
                     "osp-situation 1\nstage Q.1 1\n", "osp-situation 1\nstart a.esm:1 0 0 nan 0\n",
                     "osp-situation 1\nhour 24\n", "osp-situation 1\nread pos; save\n"):
            with self.assertRaises(ValueError):
                situation.parse(text)
        with self.assertRaises(ValueError):  # a plugin with no index
            situation.Record("other.esm:00000001").form_id({"fallout4.esm": 0})
        batch = situation.compile_batch(situation.parse("osp-situation 1\nstart a.esm:1 0 0 0 0\n"), readout="console")
        self.assertEqual(batch["load"], [])
        self.assertIn("editor ID", batch["not_applied"][0]["why"])
        self.assertEqual(situation.console_angle(90), 0)
        self.assertEqual(situation.console_angle(0), 90)
        self.assertEqual(situation.console_angle(-90), 180)

    def test_sequence_loads_alone_then_changes_then_reads(self):
        batch = situation.compile_batch(situation.parse(SITUATION), ORDER, "console")
        name = "osp_" + "a" * 32 + "_console.txt"
        steps = core.parse_sequence(situation.sequence_text(batch, name))
        self.assertEqual(steps[0]["commands"], ['scof "' + name + '"', "coc RoomCell"])
        self.assertEqual(steps[1], {"wait_ms": situation.WAIT_AFTER_LOAD})
        self.assertEqual(steps[2]["commands"][0], "player.setpos x 10")
        tags = [s.get("tag") for s in steps if "tag" in s]
        self.assertEqual(tags, ["jumped", "read"])
        self.assertTrue(steps[-1]["quit"])
        with self.assertRaises(ValueError):
            situation.sequence_text(batch, "C:\\elsewhere.txt")

    def test_the_console_file_name_may_be_quoted(self):
        name = "osp_" + "b" * 32 + "_console.txt"
        core.validate_command('scof "' + name + '"'); core.validate_command("scof " + name)
        for bad in ('scof "' + name, 'scof ' + name + '"', 'scof ""' + name + '"'):
            with self.assertRaises(ValueError):
                core.validate_command(bad)

    def test_closed_patterns_refuse_free_text(self):
        for bad in ("setstage QuestOne", "setstage QuestOne 1 2", "scof other.txt", "scof ..\\osp_" + "a" * 32 + "_console.txt",
                    "player.addperk SomePerk", "set x to y", "set x to 1 2", "lock 5", "fw sunny",
                    "getvmquestvariable QuestOne a.b", "player.addtofaction 01000F02"):
            with self.assertRaises(ValueError):
                core.validate_command(bad)


class ReadoutTests(unittest.TestCase):
    READS = [dict(read="read stage Q", command="getstage Q"), dict(read="read x", command="player.getpos x")]

    def test_echo_alignment_skips_an_unanswered_command(self):
        text = "getstage Q\nsome error text\nplayer.getpos x\nGetPos: X >> 600.91\n"
        alignment, values = analyze_jump.readouts(text, self.READS)
        self.assertEqual(alignment, "echo")
        self.assertIsNone(values[0]["value"])
        self.assertEqual(values[1]["value"], 600.91)

    def test_order_alignment_and_refusal(self):
        alignment, values = analyze_jump.readouts("a >> 1.00\nb >> -2.5\n", self.READS)
        self.assertEqual((alignment, [v["value"] for v in values]), ("order", [1.0, -2.5]))
        alignment, values = analyze_jump.readouts("a >> 1.00\n", self.READS)
        self.assertIsNone(alignment)
        self.assertTrue(all(v["value"] is None and v["reason"] for v in values))


class WatchTests(unittest.TestCase):
    def test_a_game_written_file_is_removed_by_restore_and_by_recover(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); journal = root/"journal"; journal.mkdir()
            target = root/"osp_x_console.txt"
            transaction = core.FileTransaction(journal); transaction.watch(target)
            target.write_bytes(b"synthetic console text")
            transaction.restore()
            self.assertFalse(target.exists())
            journal2 = root/"journal2"; journal2.mkdir()
            core.FileTransaction(journal2).watch(target)
            target.write_bytes(b"synthetic")
            core.FileTransaction.recover(journal2)
            self.assertFalse(target.exists())
            target.write_bytes(b"there before")
            with self.assertRaises(ValueError):
                core.FileTransaction(root/"journal3").watch(target)


class TypedCommandTests(unittest.TestCase):
    def test_the_console_output_file_command_is_the_only_new_typed_text(self):
        game = mock.Mock(pid=7); game.alive.return_value = True
        for windows_keys in (True, False):
            pressed = []
            console = harness.Console(game, 41, lambda *a, **k: None)
            with mock.patch.object(harness, "WINDOWS", windows_keys), \
                 mock.patch.object(harness.Console, "bring_to_front"), \
                 mock.patch.object(harness, "front_pid", return_value=7), \
                 mock.patch.object(harness, "press_key", side_effect=lambda c, s, h: pressed.append(c)), \
                 mock.patch.object(harness.time, "sleep"):
                name = "scof osp_" + "0123456789abcdef" * 2 + "_console.txt"
                console.action(name)
                self.assertEqual(len(pressed), len(name) + 1)
                for bad in ("scof other.txt", "scof osp_" + "0" * 32 + "_console.txt x", "setstage Q 1"):
                    with self.assertRaises(ValueError):
                        console.action(bad)


class SimulatedRunTests(Fake):
    def test_simulated_run_copies_the_console_file_reads_it_and_removes_it(self):
        self.simulated(from_menu=False)

    def test_simulated_jump_from_the_menu_loads_by_the_startup_command(self):
        startup = self.simulated(from_menu=True)
        self.assertEqual(startup, ["coc RoomCell"])

    def test_from_menu_goes_on_without_a_load_capture(self):
        self.assertEqual(self.simulated(from_menu=True, menu_event=None), ["coc RoomCell"])

    def test_from_menu_stops_when_a_save_was_loaded_instead(self):
        with self.assertRaisesRegex(RuntimeError, "experiment failed"):
            self.simulated(from_menu=True, menu_event="post_load_game")

    def test_from_menu_needs_a_cell(self):
        batch = situation.compile_batch(situation.parse("osp-situation 1\nstage QuestOne 1\n", "s"), ORDER, "console")
        with self.assertRaises(ValueError):
            situation.sequence_text(batch, "osp_" + "0"*32 + "_console.txt", from_menu=True)

    def simulated(self, from_menu, menu_event="new_game"):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            game_dir = root/"game"; game_dir.mkdir()
            (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
            docs = root/"Documents"; (docs/"TestSaves").mkdir(parents=True)
            (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
            (docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
            (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
            (root/"s.situation").write_text("osp-situation 1\nstart test.esm:00000A01/RoomCell 1 2 3 90\n"
                                            "stage QuestOne 1\nread stage QuestOne\nread x\n")
            (root/"order.json").write_text(json.dumps(ORDER))
            args = mock.Mock(game_dir=game_dir, documents=docs, experiment="JUMP", design="minimal",
                             prepared=root/"prepared", output=root/"runs", console_keycode=win.CONSOLE,
                             start_timeout=1, snapshot_timeout=1, run_timeout=100, saves_dir=None,
                             input_source=None, difficulty=None, settings_list=None, load_by_startup_command=False,
                             settle_seconds=0, console_keycode_scan=None, situation=root/"s.situation",
                             load_order=root/"order.json", jump_from_menu=from_menu, menu_load_seconds=0.05,
                             readout="console", probe=None, trace_changes=False, position_order="xyza",
                             extra_changes=None)
            plan = harness.prepare_plan(args); plan["plugin_matches"] = True
            out = docs/"F4SE/osp-measure"; counters = dict(snap=1)
            state = dict(stage=0, x=0.0, console=None)
            catalogue = ["scof", "coc", "setpos", "setangle", "setstage", "getstage", "getpos", "ospsnap", "qqq"]

            class Game:
                alive_now = True
                def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
                def discover(self): return True
                def alive(self): return self.alive_now
                def stop(self): self.alive_now = False

            def snapshot(sequence, tag, mode, event="console_snapshot"):
                value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4,
                             capture_mode=mode, player=dict(level=1), capabilities=dict(light_capture=True),
                             console_commands=catalogue,
                             plugins=dict(items=[dict(name="Fallout4.esm", kind="full", mod_index=0),
                                                 dict(name="Test.esm", kind="full", mod_index=1)]))
                (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

            seen = dict(startup=None); typed = []; scofs = []

            def run_lines(lines):
                for line in filter(None, lines):
                    if line.startswith("scof "):
                        state["console"] = game_dir/line.split()[1].strip('"'); state["console"].write_text("")
                        scofs.append(line)
                        continue
                    if state["console"]:
                        with state["console"].open("a") as stream:
                            stream.write(line + "\n")
                            if line == "getstage QuestOne": stream.write(f"GetStage: >> {state['stage']:.2f}\n")
                            if line == "player.getpos x": stream.write(f"GetPos: >> {state['x']:.2f}\n")
                    if line == "setstage QuestOne 1": state["stage"] = 1
                    if line.startswith("player.setpos x "): state["x"] = float(line.split()[-1])

            def launch(*a, **k):
                ini = (docs/"Fallout4Custom.ini").read_text()
                command = next((l.split("=", 1)[1] for l in ini.splitlines()
                                if l.casefold().startswith("sstartingconsolecommand=")), "")
                if from_menu:
                    # The startup command runs from the menu: the game makes a new game.
                    lines = (game_dir/(command.split()[1]+".txt")).read_bytes().decode("ascii").split("\r\n")
                    seen["startup"] = list(filter(None, lines)); run_lines(lines)
                    if menu_event:
                        snapshot(1, "", "full", menu_event)
                    else:
                        counters["snap"] = 0
                else:
                    self.assertEqual(command, "")
                    snapshot(1, "", "full", "post_load_game")
                return mock.Mock(pid=21)

            def action(console, command=None, toggle=False, keys=()):
                if toggle:
                    console.opened = not console.opened
                if command in (None, "qqq"):
                    if command == "qqq": console.game.alive_now = False
                    return
                if command.startswith("scof "):
                    # Typed by the harness, never in a batch file.
                    typed.append(command); run_lines([command]); return
                batch = (game_dir/(command.split()[1]+".txt")).read_bytes().decode("ascii").split("\r\n")
                control = (out/"control.tag").read_text().splitlines()
                if from_menu:
                    self.assertFalse(any(l.startswith("coc ") for l in batch))
                run_lines(batch)
                if "ospnodes" in batch:
                    self.assertEqual(control[1], "nodes=00000014")
                    counters["nodes"] = counters.get("nodes", 0) + 1
                    world = dict(translation=[dict(decimal=state["x"]), dict(decimal=2.0), dict(decimal=3.0)])
                    dump = dict(session_id="synthetic", dump_counter=counters["nodes"], node_dump_schema=1, tag=control[0],
                                complete=True, requested_form_id="00000014",
                                roots=[dict(view="third_person", tree=dict(nodes=[dict(index=0, parent_index=None,
                                                                                     world=world)]))])
                    (out/f"synthetic-nodes-{counters['nodes']}.json").write_text(json.dumps(dump))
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
            # The game folder holds only what it held: batches and the console file removed.
            self.assertEqual(sorted(p.name for p in game_dir.iterdir()), ["Fallout4.exe", "f4se_loader.exe"])
            self.assertEqual(json.loads((run/"console-file.json").read_text())["found_in"], "game folder")
            analysis = analyze_jump.analyse(run)
            self.assertEqual(analysis["alignment"], "echo")
            self.assertEqual(analysis["player_position_after_jump"]["xyz"], [1.0, 2.0, 3.0])
            # Before the changes the fake player still stands where the load put it.
            self.assertEqual(analysis["player_position_before_changes"]["xyz"], [0.0, 2.0, 3.0])
            self.assertEqual([r["value"] for r in analysis["readouts"]], [1.0, 1.0])
            text = json.dumps(analysis)
            self.assertNotIn("GetStage", text)  # numbers, not the console's text
            # The quoted output file command went through a batch file, once.
            self.assertEqual((len(typed), len(scofs)), (0, 1))
            self.assertTrue(scofs[0].endswith('_console.txt"'))
            # The INI the startup command went into is back byte for byte.
            self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), b"[General]\r\nSLocalSavePath=TestSaves\\\r\n")
            return seen["startup"]


if __name__ == "__main__":
    unittest.main()
