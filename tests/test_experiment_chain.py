# SPDX-License-Identifier: MIT OR Apache-2.0
"""CHAIN: several parts in one launch (tools/launch_share.py). The rules that decide what may share a launch,
the drift check between parts, and whole simulated chains against a fake game that writes each part's probe
log: one launch, separate evidence per part, a failure that stops the parts after it, a state change between
parts that stops the chain, and the files put back. Synthetic records and synthetic logs only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import launch_share as share
import run_experiment as harness
import windows_desktop as win
from test_experiment_windows import Fake

PEX = b"synthetic compiled probe"


def steps(log, *lines):
    text = [f'cgf "osp_probe.Open" "{log}"', "wait 100", "snapshot start"] + [l.format(log=log) for l in lines] + ["qqq"]
    return core.parse_sequence("\n".join(text) + "\n")


def plan(name="cf2", part="A", lines=(), token="0" * 32, **over):
    log = "osp_" + token
    p = dict(name=name, token=token, save="s.fos", documents="d", saves_directory="d/t", game_directory="g",
             plugin_build_sha256="x", plugin_installed_sha256="x", profile=dict(platform="windows"),
             steps=steps(log, *lines), execution_mode="step", validation=False,
             experiment=dict(name=name, part=part, probe=dict(log=log, pex="p.pex", pex_sha256="aa")))
    p.update(over)
    return p


READ = ('cgf "osp_probe.Player" "{log}" "p1"', 'cgf "osp_probe.Inventory" "{log}" "i1" "test.esm" 2561', "wait 200")


class RuleTests(unittest.TestCase):
    def test_reads_only(self):
        self.assertEqual(share.read_only(steps("osp_" + "1" * 32, *READ)), [])
        ask = 'cgf "osp_probe.Ask" "{log}" "k1" "player" "test.esm" 0 "%s" 7'
        self.assertEqual(share.read_only(steps("osp_" + "1" * 32, ask % "faction", ask % "location")), [])
        self.assertEqual(len(share.read_only(steps("osp_" + "1" * 32, ask % "setrank", ask % "kill"))), 2)
        why = share.read_only(steps("osp_" + "1" * 32, 'cgf "osp_probe.Draws" "{log}" "d1" "test.esm" 1 2 1 5',
                                    "coc RoomCell", "player.setav luck 5", "getav luck"))
        self.assertEqual(len(why), 3)
        self.assertIn("draws changes the game", why[0]); self.assertIn("coc", why[1]); self.assertIn("setav", why[2])

    def test_read_only_list_matches_the_closed_pattern_and_the_probe(self):
        # Every read-only probe function is one the closed list knows, with its arity.
        self.assertLessEqual(share.READ_ONLY_PROBE, set(core.PROBE_ARITY))
        self.assertLessEqual(share.INVENTORY_PROBE, share.READ_ONLY_PROBE)
        source = (Path(__file__).resolve().parents[1]/"papyrus"/"osp_probe.psc").read_text()
        for name in share.READ_ONLY_PROBE:
            body = source.split("\nFunction ")[[b.split("(")[0].casefold() for b in source.split("\nFunction ")].index(name)]
            body = body.split("EndFunction")[0]
            for changer in ("PlaceAtMe", "AddItem", "RemoveItem", ".Delete", "SetValue", "ModValue", "DamageValue",
                            "RestoreValue", "EquipItem", "MoveTo", "Kill", "SetStage", ".Start(", "RemoveAll", "Cast",
                            "AddSpell", "AddPerk", "SetFactionRank", "RewardPlayerXP", "StartCombat", "Fire"):
                self.assertNotIn(changer, body, name + " calls " + changer)

    def test_a_chain_of_reads_then_anything(self):
        a = plan(lines=READ, token="1" * 32)
        b = plan(name="c1", part="B", lines=("player.setav luck 5",), token="2" * 32)
        summary = share.check_chain([a, b])
        self.assertEqual(summary["parts"], ["CF2 part A", "C1 part B"]); self.assertEqual(summary["launches_saved"], 1)
        self.assertEqual(summary["seconds_saved_estimate"], 204)

    def test_refusals(self):
        reads = plan(lines=READ, token="1" * 32)
        change = plan(name="c1", lines=("player.setav luck 5",), token="2" * 32)
        cases = [
            ([reads], "2 to 6 parts"),
            ([change, reads], "console command setav is not a read"),
            ([reads, plan(lines=READ, token="3" * 32)], "a part appears twice"),
            ([reads, plan(name="c1", save="other.fos", token="3" * 32)], "save differs"),
            ([reads, plan(name="c1", token="3" * 32, experiment=dict(name="c1", part="A", probe=dict(log="x", pex="p", pex_sha256="bb")))],
             "another probe build"),
            ([reads, plan(name="al1", token="3" * 32, experiment=dict(name="al1", part="A", from_menu=True))], "starts from the menu"),
            ([reads, plan(name="cf3", token="3" * 32)], "not an experiment that can share"),
            ([reads, plan(name="c1", lines=('cgf "osp_probe.Holds" "{log}" "h" "test.esm" 2561 "test.esm" 7',), token="3" * 32)],
             "also named by"),
            ([plan(name=n, token=str(k) * 32) for k, n in enumerate(("av1", "it1", "c1", "dm1", "am1", "ef1", "pk1"))], "2 to 6 parts"),
        ]
        for parts, reason in cases:
            with self.assertRaisesRegex(ValueError, reason):
                share.check_chain(parts)

    def test_the_session_probe_installs_every_extra_once(self):
        hits = dict(script="osp_hits", pex="h.pex", pex_sha256="cc")
        a = plan(token="1" * 32)
        b = plan(name="dm1", token="2" * 32, experiment=dict(name="dm1", part="B", probe=dict(log="y", pex="p.pex", pex_sha256="aa", extra=[hits])))
        self.assertEqual(share.session_probe([a, b])["extra"], [hits])
        self.assertEqual(share.check_chain([a, b])["probe_extra"], ["osp_hits"])

    def test_drift(self):
        snap = dict(player=dict(level=1, equipped_weapon=None, actor_values=[dict(form_id="1", base=5, current=5, maximum=5)]))
        same = share.state_projection(snap)
        self.assertEqual(share.drift(same, share.state_projection(json.loads(json.dumps(snap)))), [])
        snap["player"]["actor_values"][0]["current"] = 4
        self.assertEqual(share.drift(same, share.state_projection(snap)), ["actor value 1 current 5 -> 4"])


class ChainRunTests(Fake):
    def setUp(self):
        super().setUp()
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        root = self.root = Path(self.tmp.name)
        self.game_dir = root/"game"; (self.game_dir/"Data/Scripts").mkdir(parents=True)
        (self.game_dir/"Data/Scripts/Other.pex").write_bytes(b"synthetic other script")
        (self.game_dir/"f4se_loader.exe").write_bytes(b"synthetic"); (self.game_dir/"Fallout4.exe").write_bytes(b"synthetic")
        self.docs = root/"Documents"; (self.docs/"TestSaves").mkdir(parents=True); (self.docs/"Logs/BNet").mkdir(parents=True)
        (self.docs/"TestSaves/synthetic.fos").write_bytes(b"synthetic")
        self.custom = b"[General]\r\nSLocalSavePath=TestSaves\\\r\n"
        (self.docs/"Fallout4Custom.ini").write_bytes(self.custom)
        (self.docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        (root/"osp_probe.pex").write_bytes(PEX)
        self.args = mock.Mock(game_dir=self.game_dir, documents=self.docs, experiment="SMOKE", design="minimal",
                              prepared=root/"prepared", output=root/"runs", console_keycode=win.CONSOLE,
                              start_timeout=1, snapshot_timeout=1, run_timeout=100, saves_dir=None, input_source=None,
                              difficulty=None, settings_list=None, load_by_startup_command=False, settle_seconds=0,
                              console_keycode_scan=None, part=None)

    def part(self, name, part, *lines):
        p = harness.prepare_plan(self.args); p["plugin_matches"] = True
        log = "osp_" + p["token"]
        p.update(name=name, steps=steps(log, *lines), run_directory=str(self.args.output/(name + "-" + p["token"])))
        p["experiment"] = dict(name=name, part=part, snapshot_count=2,
                               probe=dict(log=log, pex=str(self.root/"osp_probe.pex"), pex_sha256=hashlib.sha256(PEX).hexdigest()))
        return p

    def chain(self, parts):
        c = dict(parts[0]); c.update(chain=parts, chain_probe=share.session_probe(parts), chain_summary=share.check_chain(parts))
        return c

    def run_chain(self, chain, die_on=None, drift_on=None):
        out = self.docs/"F4SE/osp-measure"; counters = dict(snap=1); state = dict(health=100.0, alive=True)
        launches = []
        test = self

        class Game:
            def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
            def discover(self): return True
            def alive(self): return state["alive"]
            def stop(self): state["alive"] = False

        def snapshot(sequence, tag, mode, event="console_snapshot"):
            value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4, capture_mode=mode,
                         player=dict(level=1, actor_values=[dict(form_id="000002D4", base=100, current=state["health"], maximum=100)]),
                         capabilities=dict(light_capture=True), console_commands=["cgf", "ospsnap", "qqq", "setav"])
            (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

        def run_lines(lines):
            scripts = self.docs/"Logs/Script"
            for line in filter(None, lines):
                if line == die_on:
                    state["alive"] = False
                if line.startswith("cgf "):
                    test.assertTrue((self.game_dir/"Data/Scripts/osp_probe.pex").is_file())
                    words = line.split('"'); function, log = words[1].split(".")[1], words[3]
                    (scripts/"User").mkdir(parents=True, exist_ok=True)
                    with (scripts/"Papyrus.0.log").open("a") as stream:
                        stream.write("synthetic script engine line\n")
                    user = scripts/"User"/(log + ".0.log")
                    if function == "Open":
                        user.write_text(""); continue
                    if words[5] == drift_on:
                        state["health"] = 90.0
                    with user.open("a") as stream:
                        stream.write(f"[12/13/2026 - 01:00:00AM] osp {words[5]} {function.lower()} 1\n")

        def launch(*a, **k):
            launches.append(a)
            snapshot(1, "", "full", "post_load_game")
            return mock.Mock(pid=21)

        def action(console, command=None, toggle=False, keys=()):
            if toggle:
                console.opened = not console.opened
            if command in (None, "qqq"):
                if command == "qqq": state["alive"] = False
                return
            batch = (self.game_dir/(command.split()[1] + ".txt")).read_bytes().decode("ascii").split("\r\n")
            control = (out/"control.tag").read_text().splitlines()
            run_lines(batch)
            if "ospsnap" in batch and state["alive"]:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")

        error = None
        with mock.patch.object(harness, "launch_preflight", return_value=dict(processes={10: "steam.exe"})), \
             mock.patch.object(harness, "require_accessibility"), \
             mock.patch.object(harness, "OwnedGame", Game), \
             mock.patch.object(harness.Console, "action", action), \
             mock.patch.object(harness.time, "sleep"), \
             mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"):
            try:
                harness.execute(chain, self.args)
            except harness.ExperimentFailed as failed:
                error = failed
        folders = [Path(p["run_directory"]) for p in chain["chain"]]
        results = [json.loads((f/"result.json").read_text()) for f in folders]
        # Whatever happened: one launch, and the machine as found.
        self.assertEqual(len(launches), 1)
        self.assertEqual(sorted(p.name for p in (self.game_dir/"Data/Scripts").iterdir()), ["Other.pex"])
        self.assertEqual(sorted(p.name for p in self.game_dir.iterdir()), ["Data", "Fallout4.exe", "f4se_loader.exe"])
        self.assertEqual((self.docs/"Fallout4Custom.ini").read_bytes(), self.custom)
        self.assertEqual(sorted(p.name for p in (self.docs/"Logs").iterdir()), ["BNet"])
        return error, folders, results

    def test_three_parts_one_launch_each_with_its_own_evidence(self):
        a = self.part("cf2", "A", *READ)
        b = self.part("c1", "A", 'cgf "osp_probe.Player" "{log}" "q1"', 'cgf "osp_probe.Holds" "{log}" "h1" "test.esm" 3000 "test.esm" 7')
        c = self.part("cf1", "B", 'cgf "osp_probe.Player" "{log}" "r1"', "player.setav luck 5", 'cgf "osp_probe.Player" "{log}" "r2"')
        error, folders, results = self.run_chain(self.chain([a, b, c]))
        self.assertIsNone(error)
        self.assertEqual([r["success"] for r in results], [True, True, True])
        self.assertEqual([r["chain"]["index"] for r in results], [0, 1, 2])
        tags = [sorted(l.split()[4] for l in (f/"probe.log").read_text().splitlines()) for f in folders]
        self.assertEqual(tags, [["i1", "p1"], ["h1", "q1"], ["r1", "r2"]])
        for f, p in zip(folders, (a, b, c)):
            self.assertEqual(json.loads((f/"plan.json").read_text())["token"], p["token"])
            self.assertEqual(json.loads((f/"ready.json").read_text())["capture_mode"], "full")
            self.assertTrue((f/"start.json").is_file()); self.assertTrue((f/"harness.jsonl").is_file())
        # The launch lives in the first part's folder only.
        self.assertTrue((folders[0]/"originals").is_dir()); self.assertTrue((folders[0]/"launch.log").is_file())
        self.assertFalse((folders[1]/"originals").exists())
        self.assertEqual(json.loads((folders[0]/"chain.json").read_text())["summary"]["launches_saved"], 2)
        self.assertNotIn("chain", json.loads((folders[0]/"plan.json").read_text()))

    def test_a_failed_part_stops_the_rest_and_keeps_the_earlier_verdicts(self):
        a = self.part("cf2", "A", *READ)
        b = self.part("c1", "A", 'cgf "osp_probe.Player" "{log}" "q1"', "wait 100", 'cgf "osp_probe.Player" "{log}" "q2"')
        c = self.part("cf1", "B", 'cgf "osp_probe.Player" "{log}" "r1"')
        error, folders, results = self.run_chain(self.chain([a, b, c]), die_on=f'cgf "osp_probe.Player" "osp_{b["token"]}" "q1"')
        self.assertIsNotNone(error)
        self.assertEqual([r["success"] for r in results], [True, False, False])
        self.assertIn("exited", results[1]["failure"]); self.assertTrue(results[2]["failure"].startswith("not run: C1 part A failed"))
        self.assertFalse((folders[2]/"start.json").exists())

    def test_a_state_change_between_parts_stops_the_chain(self):
        a = self.part("cf2", "A", 'cgf "osp_probe.Player" "{log}" "drift"')
        b = self.part("c1", "A", 'cgf "osp_probe.Player" "{log}" "q1"')
        error, folders, results = self.run_chain(self.chain([a, b]), drift_on="drift")
        self.assertEqual([r["success"] for r in results], [True, False])
        self.assertIn("the state changed between parts", results[1]["failure"])
        self.assertFalse((folders[1]/"start.json").exists())


class CliTests(unittest.TestCase):
    def test_part_is_for_chain_only_and_a_chain_needs_parts(self):
        with mock.patch.object(harness, "require_accessibility"):
            for argv, message in ((["SMOKE", "--part", "SMOKE", "--dry-run"], "--part is for CHAIN only"),
                                  (["CHAIN", "--dry-run"], "CHAIN needs --part"),
                                  (["CHAIN", "--part", "CHAIN", "--dry-run"], "--part takes one experiment")):
                with self.assertRaises(SystemExit) as stop, mock.patch("sys.stderr") as err:
                    harness.main(argv)
                self.assertEqual(stop.exception.code, 2)
                self.assertIn(message, "".join(c.args[0] for c in err.write.call_args_list))


if __name__ == "__main__":
    unittest.main()
