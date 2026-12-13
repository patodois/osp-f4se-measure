# SPDX-License-Identifier: MIT OR Apache-2.0
"""JUMP read-outs through the probe (papyrus/osp_probe.psc): the calls a
situation compiles to, their closed pattern, the log's reading, the comparison
with an engine timeline, and a whole simulated run against a fake game that
writes the probe's log: the probe installed and removed, the script log
switched on and restored, the script log folder put back. Synthetic records
and synthetic logs only."""
import hashlib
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

LOG = "osp_" + "0123456789abcdef" * 2
SITUATION = """osp-situation 1
# synthetic records only
start test.esm:00000A01/RoomCell 10 -20.5 3 180
stage QuestOne 1
read stage test.esm:00000A10/QuestOne
read stagedone Test.esm:00000A10 1
read running test.esm:00000A10
read completed test.esm:00000A10
read objective test.esm:00000A10 2
read objectivedone test.esm:00000A10 2
read x
read angle
read level
read global test.esm:00000E01
read av player test.esm:00000C01
read av test.esm:00000D01 test.esm:00000C01
read stage QuestOne
read var test.esm:00000A10 someVar
"""
ORDER = {"test.esm": 1}


class ProbeFormatTests(unittest.TestCase):
    def batch(self, **k):
        return situation.compile_batch(situation.parse(SITUATION), ORDER, **k)

    def test_reads_become_probe_calls_or_reasons(self):
        batch = self.batch()
        calls = [(r["probe"]["function"], r["probe"]["arguments"], r["probe"]["field"]) for r in batch["reads"]]
        self.assertEqual(calls, [
            ("Stage", ["test.esm", 0xA10], 0), ("StageDone", ["Test.esm", 0xA10, 1], 0),
            ("Running", ["test.esm", 0xA10], 0), ("Completed", ["test.esm", 0xA10], 0),
            ("ObjectiveDisplayed", ["test.esm", 0xA10, 2], 0), ("ObjectiveCompleted", ["test.esm", 0xA10, 2], 0),
            ("Player", [], 0), ("Player", [], 5), ("Player", [], 6), ("GlobalValue", ["test.esm", 0xE01], 0),
            ("ValueOf", ["player", 0, "test.esm", 0xC01], 0), ("ValueOf", ["test.esm", 0xD01, "test.esm", 0xC01], 0)])
        # An editor ID alone and a quest variable: not applied, each with why.
        why = {r["directive"]: r["why"] for r in batch["not_applied"]}
        self.assertIn("plugin:XXXXXXXX", why["read stage QuestOne"])
        self.assertIn("variable", why["read var test.esm:00000A10 someVar"])
        # The changes are what the console way gives.
        self.assertEqual(batch["changes"], self.batch(readout="console")["changes"][:len(batch["changes"])])

    def test_every_call_fits_the_closed_pattern(self):
        batch = self.batch()
        text = situation.sequence_text(batch, LOG, trace_changes=True)
        steps = core.parse_sequence(text)  # validates every command
        commands = [c for s in steps for c in s.get("commands", [])]
        self.assertEqual(commands[0], "coc RoomCell")
        self.assertEqual(commands[1], f'cgf "osp_probe.Open" "{LOG}"')
        self.assertIn(f'cgf "osp_probe.StageDone" "{LOG}" "b1" "Test.esm" 2576 1', commands)
        self.assertIn(f'cgf "osp_probe.ValueOf" "{LOG}" "a10" "player" 0 "test.esm" 3073', commands)

    def test_sequence_reads_before_and_after_and_traces_the_changes(self):
        batch = self.batch()
        steps = core.parse_sequence(situation.sequence_text(batch, LOG, trace_changes=True))
        flat = []
        for s in steps:
            flat += s.get("commands", []) if "tag" not in s else ["snapshot " + s["tag"]]
            if "wait_ms" in s: flat.append(f"wait {s['wait_ms']}")
            if s.get("quit"): flat.append("qqq")
        tag = lambda c: c.split('"')[5] if c.startswith("cgf") and c.count('"') >= 6 else None
        tags = [tag(c) for c in flat if tag(c)]
        n = len(batch["reads"])
        self.assertEqual(tags[:n + 1], [f"b{i}" for i in range(n)] + ["bdone"])
        self.assertEqual(tags[-(n + 1):], [f"a{i}" for i in range(n)] + ["adone"])
        self.assertEqual(tags[n + 1:-(n + 1)], [f"c{k}" for k in range(len(batch["changes"]))])
        # The first change comes only after a wait for the before calls; each
        # traced change is followed by a wait and the player read.
        first = flat.index(batch["changes"][0])
        self.assertEqual(flat[first - 1], f"wait {situation.probe_wait(n + 1)}")
        self.assertEqual(flat[first + 1:first + 5], [f"wait {situation.WAIT_AFTER_TRACED_CHANGE}",
                                                     f'cgf "osp_probe.Player" "{LOG}" "c0"',
                                                     f"wait {situation.WAIT_AFTER_TRACED_CHANGE}",
                                                     batch["changes"][1]])
        self.assertEqual(flat[-3:], [f"wait {situation.probe_wait(n + 1)}", "snapshot read", "qqq"])
        self.assertLess(flat.index("snapshot jumped"), flat.index(f'cgf "osp_probe.Stage" "{LOG}" "a0" "test.esm" 2576'))

    def test_from_the_menu_the_load_is_the_startup_line(self):
        batch = self.batch()
        steps = core.parse_sequence(situation.sequence_text(batch, LOG, from_menu=True))
        self.assertEqual(steps[0], {"wait_ms": situation.WAIT_AFTER_MENU_LOAD})
        self.assertFalse(any(c.startswith("coc") for s in steps for c in s.get("commands", [])))

    def test_position_order(self):
        batch = self.batch(position_order="azxy")
        self.assertEqual(batch["changes"][:4], ["player.setangle z 270", "player.setpos z 3",
                                                "player.setpos x 10", "player.setpos y -20.5"])
        for bad in ("xyz", "xyzz", "xyzab"):
            with self.assertRaises(ValueError):
                self.batch(position_order=bad)

    def test_refusals(self):
        for bad in ('cgf "other.Stage" "' + LOG + '" "b0" "a.esm" 1', 'cgf "osp_probe.Save" "' + LOG + '"',
                    'cgf "osp_probe.Stage" "osp_x" "b0"', 'cgf "osp_probe.Stage" "' + LOG + '" "b0" "a.esm" 1 2 3 4 5',
                    'cgf "osp_probe.Stage" "' + LOG + '" "b0" "a;b"', 'cgf "osp_probe.Stage" "' + LOG + '" b0',
                    'cgf "osp_probe.Stage" "' + LOG + '" "b0" 1.5', "cgf osp_probe.Open"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_command(bad)
        for args in ((LOG, "B0"), ("osp_1", "b0"), (LOG, "b0", ['a"b'])):
            with self.assertRaises(ValueError):
                situation.probe_command("Stage", *args)
        with self.assertRaises(ValueError):
            situation.sequence_text(self.batch(), "osp_" + "0" * 32 + "_console.txt")
        with self.assertRaises(ValueError):  # tracing needs the probe
            situation.sequence_text(self.batch(readout="console"), "osp_" + "0" * 32 + "_console.txt",
                                    trace_changes=True)


def plan_of(reads, changes=(), trace=False):
    return dict(experiment=dict(readout="probe", reads=reads, probe=dict(changes=list(changes), trace_changes=trace)))


class ProbeLogTests(unittest.TestCase):
    READS = [dict(read="read stage a.esm:1", probe=dict(function="Stage", arguments=["a.esm", 1], field=0)),
             dict(read="read angle", probe=dict(function="Player", arguments=[], field=5)),
             dict(read="read global a.esm:2", probe=dict(function="GlobalValue", arguments=["a.esm", 2], field=0)),
             dict(read="read running a.esm:3", probe=dict(function="Running", arguments=["a.esm", 3], field=0))]
    LOG_TEXT = ("[12/05/2026 - 01:00:00PM] osp open open 1\n"
                "[12/05/2026 - 01:00:01PM] osp b1 player 1.5 2 3 0 0 270.000000 1\n"
                "[12/05/2026 - 01:00:01PM] osp b0 stage 0\n"
                "osp b2 global none\n"
                "osp b0 stage 9\n"
                "osp bDone mark 1\n"
                "osp c0 player 600.9 2 3 0 0 270 1\n"
                "osp a0 stage 1\nosp A1 player 1 2 3 0 0 90 1\nosp a2 global 13.5\nosp a3 stage 1\n")

    def test_lines_by_tag_with_reasons(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run/"plan.json").write_text(json.dumps(plan_of(self.READS, ["player.setpos x 600.9", "setstage Q 1"], True)))
            (run/"probe.log").write_text(self.LOG_TEXT)
            a = analyze_jump.analyse(run)
        values = [(r["before"], r["after"]) for r in a["readouts"]]
        self.assertEqual(values, [(0.0, 1.0), (270.0, 90.0), (None, 13.5), (None, None)])
        reasons = a["readouts"]
        self.assertIn("no form", reasons[2]["reason_before"])
        self.assertIn("no line", reasons[3]["reason_before"])
        self.assertIn("stage line", reasons[3]["reason_after"])  # a3 is a stage line, not a running one
        self.assertEqual(a["probe_log"]["repeated_tags"], 1)  # b0's second line is not taken
        self.assertTrue(a["probe_log"]["opened"] and a["probe_log"]["before_done"])
        self.assertFalse(a["probe_log"]["after_done"])
        self.assertEqual(a["trace"][0]["player"][:3], [600.9, 2.0, 3.0])
        self.assertEqual((a["trace"][0]["verb"], a["trace"][0]["axis"]), ("setpos", "x"))
        self.assertIsNone(a["trace"][1]["player"])
        self.assertNotIn("12/05/2026", json.dumps(a))  # numbers, not the log's text

    def test_no_log(self):
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            (run/"plan.json").write_text(json.dumps(plan_of(self.READS)))
            a = analyze_jump.analyse(run)
        self.assertIsNone(a["probe_log"])
        self.assertTrue(all(r["before"] is None and r["reason_after"] for r in a["readouts"]))

    def test_compare_with_an_engine_timeline(self):
        timeline = "\n".join(["osp-run-timeline\t1", "label\ta.esm:00000001\tQuestA",
                              "quest\t0.0\ta.esm:00000003\tStarted", "stage\t0.0\ta.esm:00000001\t1",
                              "objective\t0.0\ta.esm:00000001\t1\tdisplayed\ttrue",
                              "player\t0.0\tx\tx\t600.0\t-500.0\t-60.0"])
        analysis = dict(readouts=[dict(read="read stage a.esm:1", before=0.0, after=1.0),
                                  dict(read="read running a.esm:3", before=1.0, after=0.0),
                                  dict(read="read objective QuestA 1", before=0.0, after=1.0),
                                  dict(read="read x", before=0.0, after=640.0),
                                  dict(read="read angle", before=0.0, after=90.0)])
        rows, counts, kinds = analyze_jump.compare(analysis, timeline)
        self.assertEqual([r["same"] for r in rows], [True, False, True, False, None])
        self.assertEqual(counts, dict(rows=5, both=4, same=2, differ=2, game_missing=0, engine_missing=1))
        self.assertEqual(kinds["running"], dict(same=0, differ=1))


class ScriptLogTests(unittest.TestCase):
    def test_the_folder_is_put_back_and_a_full_one_is_refused(self):
        with tempfile.TemporaryDirectory() as directory:
            logs = Path(directory)/"Logs"/"Script"
            (logs.parent/"Other").mkdir(parents=True); (logs.parent/"Other"/"keep.log").write_text("x")
            state = harness.script_log_state(logs)
            (logs/"User").mkdir(parents=True)
            (logs/"Papyrus.0.log").write_text("synthetic"); (logs/"User"/(LOG + ".0.log")).write_text("synthetic")
            self.assertEqual(harness.clean_script_logs(state), dict(files=2, folders=2))
            self.assertFalse(logs.exists())
            self.assertTrue((logs.parent/"Other"/"keep.log").is_file())
            logs.mkdir(); (logs/"Papyrus.0.log").write_text("someone else's")
            with self.assertRaises(RuntimeError):
                harness.script_log_state(logs)


    def logs_with_files(self, directory):
        logs = Path(directory)/"Logs"/"Script"
        logs.parent.mkdir(parents=True)
        state = harness.script_log_state(logs)
        (logs/"User").mkdir(parents=True)
        (logs/"Papyrus.0.log").write_text("synthetic"); (logs/"User"/(LOG + ".0.log")).write_text("synthetic")
        return logs, state

    def test_a_file_still_held_by_the_ending_game_is_tried_again(self):
        # Seen on Windows: the game reported ended while it still held its log; the cleanup 43 ms later failed.
        with tempfile.TemporaryDirectory() as directory:
            logs, state = self.logs_with_files(directory)
            real, held = Path.unlink, [2]

            def unlink(path, *a, **k):
                if path.name == "Papyrus.0.log" and held[0]:
                    held[0] -= 1
                    raise PermissionError(13, "being used by another process")
                return real(path, *a, **k)
            with mock.patch.object(Path, "unlink", unlink), mock.patch.object(harness.time, "sleep") as sleep:
                removed = harness.clean_script_logs_when_free(state, lambda: True)
            self.assertEqual(removed, dict(files=2, folders=2, passes=3))
            self.assertEqual(sleep.call_count, 2)
            self.assertFalse(logs.exists())

    def test_the_cleanup_waits_for_the_game_and_gives_up_bounded(self):
        with tempfile.TemporaryDirectory() as directory:
            logs, state = self.logs_with_files(directory)
            answers = iter([False, False, True])
            with mock.patch.object(harness.time, "sleep"):
                removed = harness.clean_script_logs_when_free(state, lambda: next(answers))
            self.assertEqual((removed["files"], removed["passes"]), (2, 3))
            logs, state = self.logs_with_files(Path(directory)/"again")
            clock = iter(range(0, 1000, 30))
            with mock.patch.object(harness.time, "sleep"), \
                    mock.patch.object(harness.time, "monotonic", lambda: next(clock)):
                with self.assertRaises(PermissionError):
                    harness.clean_script_logs_when_free(state, lambda: False, timeout=60)
            self.assertTrue((logs/"Papyrus.0.log").is_file())

    def test_recover_puts_the_script_logs_back_after_a_restored_journal(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); run = root/"run"; originals = run/"originals"; originals.mkdir(parents=True)
            ini = root/"prefs.ini"; ini.write_bytes(b"x=1\r\n")
            transaction = core.FileTransaction(originals)
            transaction.stage_edit(ini, lambda raw: raw.replace(b"x=1", b"x=2"))
            transaction.restore()
            self.assertEqual(ini.read_bytes(), b"x=1\r\n")
            # Without a script log record a restored journal is refused, as before.
            with self.assertRaisesRegex(RuntimeError, "already restored"):
                harness.recover_run(run, lambda: False)
            logs, state = self.logs_with_files(root/"documents")
            (originals/"script-logs.json").write_text(json.dumps(state))
            with self.assertRaisesRegex(RuntimeError, "game closed"):
                harness.recover_run(run, lambda: True)
            self.assertTrue((logs/"Papyrus.0.log").is_file())
            out = harness.recover_run(run, lambda: False)
            self.assertEqual(out, dict(journal="already restored", script_logs=dict(files=2, folders=2, passes=1)))
            self.assertFalse(logs.exists())
            self.assertEqual(ini.read_bytes(), b"x=1\r\n")

    def test_recover_restores_a_journal_left_open_then_the_logs(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory); run = root/"run"; originals = run/"originals"; originals.mkdir(parents=True)
            ini = root/"prefs.ini"; ini.write_bytes(b"x=1\r\n")
            core.FileTransaction(originals).stage_edit(ini, lambda raw: raw.replace(b"x=1", b"x=2"))
            logs, state = self.logs_with_files(root/"documents")
            (originals/"script-logs.json").write_text(json.dumps(state))
            out = harness.recover_run(run, lambda: False)
            self.assertEqual(out["journal"], "restored")
            self.assertEqual(ini.read_bytes(), b"x=1\r\n")
            self.assertFalse(logs.exists())


class FrontLostTests(unittest.TestCase):
    def test_the_failure_says_when_the_game_had_ended(self):
        # The EX1 line's Console types through action(): its first check (the game alive) passes, then the game ends
        # while the keys go out (the CF line's _press is the same loop).
        class Game:
            pid, ended, calls = 7, False, 0

            def alive(self):
                self.calls += 1
                return self.calls == 1 or not self.ended
        game, logged = Game(), []
        console = harness.Console(game, 1, lambda event, **values: logged.append((event, values)))
        def press(keys):
            game.calls = 0
            with mock.patch.object(console, "bring_to_front", lambda: None):
                console.action(keys=keys, pause=False)
        with mock.patch.object(harness, "press_key") as presskey, mock.patch.object(harness, "front_pid", lambda: 7):
            press((30, 31))
        self.assertEqual(presskey.call_count, 2)
        game.ended = True
        with mock.patch.object(harness, "press_key") as presskey, mock.patch.object(harness, "front_pid", lambda: 99), \
                mock.patch.object(harness, "process_comm", lambda pid: "shell.exe"):
            with self.assertRaisesRegex(RuntimeError, r"^game window is not in front; no further keys sent "
                                                      r"\(the owned game had ended\)$"):
                press((30,))
        self.assertEqual(presskey.call_count, 0)
        self.assertEqual(logged[-1], ("front_lost", dict(front_pid=99, front_image="shell.exe", game_alive=False,
                                                         keys_sent=0)))
        game.ended = False
        with mock.patch.object(harness, "press_key"), mock.patch.object(harness, "front_pid", lambda: None):
            with self.assertRaisesRegex(RuntimeError, r"keys sent$"):
                press((30,))
        self.assertEqual(logged[-1][1]["front_image"], None)


class ProbeRunTests(Fake):
    def test_simulated_probe_run(self):
        self.run_probe()

    def test_a_script_of_the_probes_name_already_there_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, "experiment failed"):
            self.run_probe(present=True)

    def test_a_second_script_is_installed_beside_the_probe_and_removed(self):
        # DM1's hit counter (docs/dm1.md) rides on the probe's install: journaled as absent, removed after.
        self.run_probe(extra=True)
        with self.assertRaisesRegex(RuntimeError, "experiment failed"):
            self.run_probe(extra=True, present_extra=True)

    def run_probe(self, present=False, extra=False, present_extra=False):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            game_dir = root/"game"; (game_dir/"Data/Scripts").mkdir(parents=True)
            (game_dir/"Data/Scripts/Other.pex").write_bytes(b"synthetic other script")
            if present:
                (game_dir/"Data/Scripts/osp_probe.pex").write_bytes(b"synthetic")
            if present_extra:
                (game_dir/"Data/Scripts/osp_hits.pex").write_bytes(b"synthetic")
            (game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (game_dir/"Fallout4.exe").write_bytes(b"synthetic")
            docs = root/"Documents"; (docs/"TestSaves").mkdir(parents=True); (docs/"Logs/BNet").mkdir(parents=True)
            (docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
            custom = b"[General]\r\nSLocalSavePath=TestSaves\\\r\n"
            (docs/"Fallout4Custom.ini").write_bytes(custom)
            (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
            (root/"s.situation").write_text("osp-situation 1\nstart test.esm:00000A01/RoomCell 1 2 3 90\n"
                                            "stage QuestOne 1\nread stage test.esm:00000A10\nread x\n")
            (root/"order.json").write_text(json.dumps(ORDER))
            (root/"osp_probe.pex").write_bytes(b"synthetic compiled probe")
            args = mock.Mock(game_dir=game_dir, documents=docs, experiment="JUMP", design="minimal",
                             prepared=root/"prepared", output=root/"runs", console_keycode=win.CONSOLE,
                             start_timeout=1, snapshot_timeout=1, run_timeout=100, saves_dir=None,
                             input_source=None, difficulty=None, settings_list=None, load_by_startup_command=False,
                             settle_seconds=0, console_keycode_scan=None, situation=root/"s.situation",
                             load_order=root/"order.json", jump_from_menu=False, menu_load_seconds=0.05,
                             readout="probe", probe=root/"osp_probe.pex", trace_changes=True,
                             position_order="xyza", extra_changes=None)
            plan = harness.prepare_plan(args); plan["plugin_matches"] = True
            if extra:
                (root/"osp_hits.pex").write_bytes(b"synthetic hit counter")
                plan["experiment"]["probe"]["extra"] = [dict(script="osp_hits", pex=str(root/"osp_hits.pex"),
                    pex_sha256=hashlib.sha256(b"synthetic hit counter").hexdigest())]
            out = docs/"F4SE/osp-measure"; counters = dict(snap=1)
            state = dict(stage=0, x=0.0, log=None)
            catalogue = ["cgf", "coc", "setpos", "setangle", "setstage", "ospsnap", "qqq"]
            seen = dict(ini=None, installed=None, extra=None)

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

            def run_lines(lines):
                scripts = docs/"Logs/Script"
                for line in filter(None, lines):
                    if line.startswith("cgf "):
                        self.assertTrue((game_dir/"Data/Scripts/osp_probe.pex").is_file())
                        words = line.split('"')
                        function, log = words[1].split(".")[1], words[3]
                        (scripts/"User").mkdir(parents=True, exist_ok=True)
                        with (scripts/"Papyrus.0.log").open("a") as stream:
                            stream.write("synthetic script engine line\n")
                        if function == "Open":
                            state["log"] = scripts/"User"/(log + ".0.log"); state["log"].write_text("")
                            continue
                        tag = words[5]
                        text = {"Stage": f"stage {state['stage']}", "Mark": "mark 1",
                                "Player": f"player {state['x']} 2 3 0 0 90 1"}[function]
                        with state["log"].open("a") as stream:
                            stream.write(f"[12/05/2026 - 01:00:00PM] osp {tag} {text}\n")
                    if line == "setstage QuestOne 1": state["stage"] = 1
                    if line.startswith("player.setpos x "): state["x"] = float(line.split()[-1])

            def launch(*a, **k):
                seen["ini"] = (docs/"Fallout4Custom.ini").read_text()
                seen["installed"] = (game_dir/"Data/Scripts/osp_probe.pex").read_bytes()
                if (game_dir/"Data/Scripts/osp_hits.pex").is_file():
                    seen["extra"] = (game_dir/"Data/Scripts/osp_hits.pex").read_bytes()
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
                if "ospnodes" in batch:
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
            # During the run: the probe in the script folder, the script log on.
            self.assertEqual(seen["installed"], b"synthetic compiled probe")
            self.assertEqual(seen["extra"], b"synthetic hit counter" if extra else None)
            self.assertIn("bEnableLogging=1", seen["ini"]); self.assertIn("bEnableTrace=1", seen["ini"])
            self.assertIn("sResourceDataDirsFinal=STRINGS\\, SCRIPTS\\", seen["ini"])
            # After it: the script folder, the INI and the documents as found.
            self.assertEqual(sorted(p.name for p in (game_dir/"Data/Scripts").iterdir()), ["Other.pex"])
            self.assertEqual(json.loads((run/"scripts-before.json").read_text()),
                             json.loads((run/"scripts-after.json").read_text()))
            self.assertEqual((docs/"Fallout4Custom.ini").read_bytes(), custom)
            self.assertEqual(sorted(p.name for p in (docs/"Logs").iterdir()), ["BNet"])
            self.assertEqual(sorted(p.name for p in game_dir.iterdir()), ["Data", "Fallout4.exe", "f4se_loader.exe"])
            a = analyze_jump.analyse(run)
            self.assertEqual([(r["before"], r["after"]) for r in a["readouts"]], [(0.0, 1.0), (0.0, 1.0)])
            self.assertEqual([t["player"][0] for t in a["trace"]], [1.0, 1.0, 1.0, 1.0, 1.0])
            self.assertTrue(a["probe_log"]["after_done"])
            self.assertTrue((run/"papyrus.log").is_file())


if __name__ == "__main__":
    unittest.main()
