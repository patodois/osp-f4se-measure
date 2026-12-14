# SPDX-License-Identifier: MIT OR Apache-2.0
"""The test profile (docs/test-profile.md) and TP (docs/tp.md): the plugin list written and put back byte for
byte, the guards that keep the measurement install as it was, the journal's forced restore through --recover after
a killed run, the ready gate, TP's batches and safety, the cell gate, the analysis' readings on a simulated game,
a whole simulated TP0 run against the fake Win32 layer, and the summary's labels. Synthetic records and synthetic
plugin bytes only."""
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_tp
import experiment_core as core
import harness_result
import run_experiment as harness
import test_profile as tp
import tp_design
import windows_desktop as win
from test_experiment_windows import Fake

REPO = Path(__file__).resolve().parents[1]
PLUGIN = tp_design.PLUGIN_FILE
LOG = "osp_" + "0123456789abcdef" * 2
ORIGINAL_LIST = b"# synthetic comment line\r\n# another\r\n"
ROLES = [("g_entry", "GLOB"), ("g_ops", "GLOB"), ("g_cmp", "GLOB"), ("g_or_a", "GLOB"), ("g_or_b", "GLOB"),
         ("g_or_c", "GLOB"), ("kw_lab", "KYWD"), ("acti_lab", "ACTI"), ("room", "CELL"), ("r_floor", "REFR"),
         ("r_coc", "REFR"), ("r_marker", "REFR"), ("r_marker2", "REFR"), ("r_acti_1", "REFR"), ("r_acti_2", "REFR"),
         ("q_entries", "QUST"), ("q_order", "QUST"), ("q_repeat", "QUST"), ("q_norepeat", "QUST"),
         ("q_start", "QUST"), ("q_objectives", "QUST"), ("q_alias", "QUST"), ("q_conditions", "QUST")]
EDIDS = dict(q_repeat="ospqlRepeat", q_norepeat="ospqlNoRepeat", q_start="ospqlStart", room="ospqlRoom")
ROLES_BY_FIRST = dict(g_entry=["g_entry"], g_ops=["g_ops", "g_cmp"], g_or_a=["g_or_a", "g_or_b", "g_or_c"])
POSITIONS = dict(r_floor=[0, 0, 0], r_coc=[0, -160, 0], r_marker=[0, 128, 0], r_marker2=[128, 128, 0],
                 r_acti_1=[-128, 0, 0], r_acti_2=[128, 0, 0])


TILES = dict(r_floor_a=[-256, -256, 0], r_floor_b=[256, 256, 0])
# The quest lab version 4's room (the walk gym's): the entry point moved, a box written initially disabled.
GYM = dict(r_gym_floor_a=[0, -256, 0], r_gym_box_disabled=[256, 256, 128])


def write_plugin(folder, tiles=False, lab4=False):
    """A synthetic test plugin with its side files (fo4-testplugin's layout); returns (path, sha256, case sha256).
    tiles: the quest lab version 2's layout (floor tiles added as references)."""
    folder.mkdir(parents=True, exist_ok=True)
    plugin = folder/PLUGIN
    plugin.write_bytes(b"synthetic test plugin bytes" + (b" v2" if tiles else b"") + (b" v4" if lab4 else b""))
    roles = ROLES + ([(r, "REFR") for r in TILES] if tiles else []) + ([(r, "REFR") for r in GYM] if lab4 else [])
    positions = dict(POSITIONS, **(TILES if tiles else {}), **(GYM if lab4 else {}))
    if lab4:
        positions["r_coc"] = [0, -256, 0]
    ids = [dict(role=r, signature=s, object_id="%06X" % (0x800 + i), editor_id=EDIDS.get(r, "ospql" + r))
           for i, (r, s) in enumerate(roles)]
    fn72 = lambda base: dict(function=72, op=0, value=1.0, param1=base, run_on=5, param3=0)
    pair = lambda stage, cond: dict(stage=stage, entries=[dict(conditions=[cond], fragment=f"Frag_{stage}_0"),
                                                          dict(fragment=f"Frag_{stage}_1")])
    quests = [dict(role="q_alias", stages=[pair(10, fn72("Synthetic.esm:000101")), pair(20, fn72("ours:acti_lab"))],
                   aliases=[dict(id=0, forced_reference="ours:r_marker"), dict(id=1, forced_reference="ours:r_acti_1")]),
              dict(role="q_conditions", aliases=[dict(id=0, forced_reference="ours:r_marker")], stages=[
                  pair(10, dict(function=56, op=0, value=1.0, param1="ours:q_alias")),
                  pair(40, fn72("Synthetic.esm:000101")),
                  pair(60, dict(function=47, op=3, value=5.0, param1="Synthetic.esm:000202", run_on=2,
                                reference="Synthetic.esm:000303"))])]
    case = dict(plugin=PLUGIN, masters=["Synthetic.esm"], quests=quests,
                globals=[dict(role=r, value=float(v)) for r, v in tp_design.GLOBAL_DEFAULTS.items()],
                cells=[dict(role="room", references=[
                    dict(role=r, base="ours:acti_lab" if r.startswith("r_acti") else "Synthetic.esm:000101",
                         position=positions[r], **({"disabled": True} if r == "r_gym_box_disabled" else {}))
                    for r in positions])])
    case_file = folder/"osp_test_questlab.case.json"
    case_file.write_text(json.dumps(case))
    (folder/(PLUGIN + ".ids.json")).write_text(json.dumps(ids))
    (folder/(PLUGIN + ".scripts.json")).write_text(json.dumps([
        dict(script="osp_ql_frag_entries", attached="quest fragments", record="q_entries", functions=["Frag_10_0"],
             properties=[]),
        dict(script="osp_ql_acti", attached="object", record="acti_lab", functions=[], properties=[])]))
    digest, case_digest = (hashlib.sha256(p.read_bytes()).hexdigest() for p in (plugin, case_file))
    (folder/(PLUGIN + ".sha256")).write_text(f"{digest}  {PLUGIN}\n{case_digest}  {case_file.name}\n")
    return plugin, digest, case_digest


def pinned(digest, case_digest):
    return [mock.patch.object(tp_design, "PLUGIN_SHA256", digest), mock.patch.object(tp_design, "CASE_SHA256", case_digest)]


class PluginListTests(unittest.TestCase):
    def test_our_plugin_goes_last_and_the_original_bytes_stay(self):
        self.assertEqual(tp.with_test_plugin(ORIGINAL_LIST, PLUGIN), ORIGINAL_LIST + b"*" + PLUGIN.encode() + b"\r\n")
        self.assertEqual(tp.with_test_plugin(b"a\nb", PLUGIN), b"a\nb\n*" + PLUGIN.encode() + b"\n")
        self.assertEqual(tp.with_test_plugin(b"", PLUGIN), b"*" + PLUGIN.encode() + b"\r\n")
        with self.assertRaises(ValueError):
            tp.with_test_plugin(b"*OSP_TEST_old.esp\r\n", PLUGIN)
        with self.assertRaises(ValueError):
            tp.with_test_plugin(b"", "other.esp")

    def test_the_list_is_found_whatever_its_case(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            self.assertEqual(tp.find_plugins_txt(folder).name, "plugins.txt")
            (folder/"Plugins.txt").write_bytes(b"")
            self.assertEqual(tp.find_plugins_txt(folder).name, "Plugins.txt")
            with self.assertRaises(ValueError):
                tp.plugins_folder("")

    def test_side_files_are_checked(self):
        with tempfile.TemporaryDirectory() as d:
            plugin, digest, case_digest = write_plugin(Path(d))
            info = tp.load_test_plugin(plugin, digest)
            self.assertEqual((info["sha256"], info["case_sha256"]), (digest, case_digest))
            self.assertEqual(info["scripts"], ["osp_ql_acti", "osp_ql_frag_entries"])
            with self.assertRaisesRegex(ValueError, "not the one given"):
                tp.load_test_plugin(plugin, "0" * 64)
            (plugin.parent/"osp_test_questlab.case.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "case file"):
                tp.load_test_plugin(plugin, digest)


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.root = Path(self.dir.name)
        self.game = self.root/"game"; (self.game/"Data"/"Scripts").mkdir(parents=True)
        (self.game/"Data"/"Base.esm").write_bytes(b"synthetic")
        self.listing = self.root/"local"/"Plugins.txt"; self.listing.parent.mkdir()
        self.listing.write_bytes(ORIGINAL_LIST)
        self.repo = self.root/"repo"; self.out = self.repo/"build"/"runs"; self.out.mkdir(parents=True)

    def problems(self):
        return tp.measurement_guard(self.game, self.listing, self.repo, self.out)

    def test_a_clean_install_passes_and_the_baseline_is_recorded(self):
        self.assertEqual(self.problems(), [])
        record = tp.record_baseline(self.repo, self.game, self.listing)
        self.assertEqual(record["plugins_txt_sha256"], hashlib.sha256(ORIGINAL_LIST).hexdigest())
        self.assertEqual(record["data_plugins"], ["Base.esm"])
        self.assertEqual(self.problems(), [])

    def test_a_test_file_or_a_changed_list_refuses_a_measurement_run(self):
        tp.record_baseline(self.repo, self.game, self.listing)
        (self.game/"Data"/PLUGIN).write_bytes(b"x")
        self.assertIn("test plugin in Data: " + PLUGIN, self.problems())
        with self.assertRaisesRegex(RuntimeError, "no baseline"):
            tp.record_baseline(self.repo, self.game, self.listing)
        (self.game/"Data"/PLUGIN).unlink()
        (self.game/"Data"/"Scripts"/"osp_ql_acti.pex").write_bytes(b"x")
        self.assertTrue(any("Scripts" in p for p in self.problems()))
        (self.game/"Data"/"Scripts"/"osp_ql_acti.pex").unlink()
        self.listing.write_bytes(ORIGINAL_LIST + b"Other.esp\r\n")
        self.assertTrue(any("not the recorded original" in p for p in self.problems()))
        self.listing.write_bytes(ORIGINAL_LIST + b"*" + PLUGIN.encode() + b"\r\n")
        self.assertTrue(any("names a test plugin" in p for p in self.problems()))

    def test_an_unrestored_test_run_refuses_every_run(self):
        journal = self.out/"T-tp-abc"/"originals"; journal.mkdir(parents=True)
        (journal/"journal.json").write_text(json.dumps(dict(restored=False, entries=[])))
        (self.out/"T-tp-empty").mkdir()
        self.assertEqual(self.problems(), ["test run not restored: T-tp-abc (run --recover on it first)"])
        (journal/"journal.json").write_text(json.dumps(dict(restored=True, entries=[])))
        self.assertEqual(self.problems(), [])

    def test_manifests_name_what_changed(self):
        before = tp.data_manifest(self.game, self.listing)
        (self.game/"Data"/"New.esp").write_bytes(b"x")
        self.listing.write_bytes(b"changed")
        self.assertEqual(tp.manifest_changes(before, tp.data_manifest(self.game, self.listing)),
                         ["data_top:New.esp", "plugins_txt"])

    def test_save_folders_are_read_by_metadata_only(self):
        saves = self.root/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"x")
        with mock.patch.object(Path, "read_bytes", side_effect=AssertionError("save content read")):
            self.assertEqual(list(tp.save_folder_metadata(saves)), ["a.fos"])
        self.assertIsNone(tp.save_folder_metadata(self.root/"none"))


class ForcedRestoreTests(unittest.TestCase):
    def test_recover_puts_the_list_back_even_after_the_game_rewrote_it(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); journal = root/"journal"; journal.mkdir()
            listing = root/"Plugins.txt"; listing.write_bytes(ORIGINAL_LIST)
            other = root/"ours.esp"
            t = core.FileTransaction(journal)
            t.stage(listing, tp.with_test_plugin(ORIGINAL_LIST, PLUGIN)); t.force(listing)
            t.stage(other, b"plugin")
            # The run is killed; the game had rewritten the list in its own way.
            listing.write_bytes(b"*" + PLUGIN.encode() + b"\n")
            core.FileTransaction.recover(journal)
            self.assertEqual(listing.read_bytes(), ORIGINAL_LIST)
            self.assertFalse(other.exists())
            self.assertEqual((journal/"0.found").read_bytes(), b"*" + PLUGIN.encode() + b"\n")
            with self.assertRaisesRegex(RuntimeError, "already restored"):
                core.FileTransaction.recover(journal)

    def test_a_list_absent_before_is_removed(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d); journal = root/"journal"; journal.mkdir()
            listing = root/"plugins.txt"
            t = core.FileTransaction(journal)
            t.stage(listing, tp.with_test_plugin(b"", PLUGIN)); t.force(listing)
            core.FileTransaction.recover(journal)
            self.assertFalse(listing.exists())
            with self.assertRaises(ValueError):
                core.FileTransaction(journal).force(listing)


class ReadyGateTests(unittest.TestCase):
    def ready(self, *items):
        return dict(plugins=dict(complete=True, items=[dict(name=n, kind=k, mod_index=i, record_flags_hex=f)
                                                       for n, k, i, f in items]))

    def test_our_plugin_last_full_not_master_not_localized(self):
        good = self.ready(("Base.esm", "full", 0, "00000081"), ("Second.esm", "full", 1, "00000001"),
                          (PLUGIN, "full", 2, "00000000"))
        self.assertEqual(tp.ready_problems(good, PLUGIN, 2), [])
        self.assertEqual(tp.load_order(good)[2]["mod_index"], 2)
        self.assertTrue(tp.ready_problems(good, PLUGIN, 3))
        master = self.ready(("Base.esm", "full", 0, "1"), (PLUGIN, "full", 1, "00000001"))
        self.assertIn("master or localized", " ".join(tp.ready_problems(master, PLUGIN, 1)))
        not_last = self.ready(("Base.esm", "full", 0, "1"), (PLUGIN, "full", 1, "0"), ("Late.esl", "light", 254, "200"))
        self.assertIn("not the last", " ".join(tp.ready_problems(not_last, PLUGIN, 1)))
        gap = self.ready(("Base.esm", "full", 0, "1"), ("Third.esm", "full", 2, "1"), (PLUGIN, "full", 3, "0"))
        self.assertIn("in a row", " ".join(tp.ready_problems(gap, PLUGIN, 3)))
        self.assertEqual(tp.ready_problems(self.ready(("Base.esm", "full", 0, "1")), PLUGIN, 1),
                         ["the test plugin is not loaded"])


def inputs_for(folder, index=2, lab=1):
    plugin, digest, case_digest = write_plugin(folder, tiles=lab == 2, lab4=lab == 4)
    names = {1: ("PLUGIN_SHA256", "CASE_SHA256"), 2: ("LAB2_PLUGIN_SHA256", "LAB2_CASE_SHA256"),
             4: ("LAB4_PLUGIN_SHA256", "LAB4_CASE_SHA256")}[lab]
    with mock.patch.object(tp_design, names[0], digest), mock.patch.object(tp_design, names[1], case_digest):
        return tp_design.make_inputs(tp.load_test_plugin(plugin, digest), index), plugin, digest, case_digest


class DesignTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.inputs, *_ = inputs_for(Path(self.dir.name))

    def test_the_protocol_is_pinned(self):
        protocol = (REPO/tp_design.PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), tp_design.PROTOCOL_SHA256)
        self.assertIn(tp_design.design_digest().encode(), protocol)
        protocol2 = (REPO/tp_design.TP2_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol2).hexdigest(), tp_design.TP2_PROTOCOL_SHA256)
        self.assertIn(tp_design.tp2_digest().encode(), protocol2)
        self.assertEqual(tp_design.protocol_of("2"), (tp_design.TP2_PROTOCOL, tp_design.TP2_PROTOCOL_SHA256))
        protocol4 = (REPO/tp_design.LAB2_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol4).hexdigest(), tp_design.LAB2_PROTOCOL_SHA256)
        for value in (tp_design.lab2_digest(), tp_design.LAB2_PLUGIN_SHA256, tp_design.LAB2_CASE_SHA256,
                      tp_design.LAB2_WRITER_COMMIT):
            self.assertIn(value.encode(), protocol4)
        self.assertEqual(tp_design.protocol_of("0", 2), (tp_design.LAB2_PROTOCOL, tp_design.LAB2_PROTOCOL_SHA256))
        for value in (tp_design.PLUGIN_SHA256, tp_design.CASE_SHA256, tp_design.WRITER_COMMIT):
            self.assertIn(value.encode(), protocol)

    def test_the_lab_4_reads_every_reference_its_disabled_flag_and_stage_50(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        inputs, *_ = inputs_for(Path(d.name), lab=4)
        self.assertEqual((inputs["lab"], inputs["rest_gate"], inputs["xy_gate"]), (4, True, True))
        self.assertTrue(inputs["refs"]["r_gym_box_disabled"]["disabled"])
        self.assertEqual(inputs["refs"]["r_coc"]["position"], [0.0, -256.0, 0.0])
        steps, reads = tp_design.steps("2", inputs, LOG)
        self.assertEqual(tp_design.safety(steps, inputs), [])
        self.assertEqual([r["stage"] for r in reads if r.get("case") == "state3"], [50, 50])
        self.assertEqual(tp_design.version_of("2", 4), 104)
        self.assertEqual(tp_design.protocol_of("0", 4), (tp_design.LAB4_PROTOCOL, tp_design.LAB4_PROTOCOL_SHA256))
        protocol = (REPO/tp_design.LAB4_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), tp_design.LAB4_PROTOCOL_SHA256)
        for value in (tp_design.lab4_digest(), tp_design.LAB4_PLUGIN_SHA256, tp_design.LAB4_CASE_SHA256,
                      tp_design.LAB4_WRITER_COMMIT):
            self.assertIn(value.encode(), protocol)
        with self.assertRaises(ValueError):
            tp_design.steps("1", inputs, LOG)

    def test_tp3_runs_parts_1_and_2_on_the_lab_4_under_its_own_preregistration(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        inputs, *_ = inputs_for(Path(d.name), lab=4)
        steps, reads = tp_design.steps("3", inputs, LOG)
        self.assertEqual(tp_design.safety(steps, inputs), [])
        for c in (c for s in steps for c in s.get("commands", [])):
            core.validate_command(c)
        self.assertEqual(sum("gate" in s for s in steps), 1)
        self.assertEqual(steps[-1], {"quit": True})
        self.assertEqual(len({r["tag"] for r in reads}), len(reads))
        groups = {r.get("group") for r in reads} - {None}
        self.assertEqual(groups, {f"G{i}" for i in range(1, 15)})
        self.assertEqual(tp_design.version_of("3", 4), 301)
        self.assertEqual(tp_design.digest_of("3", 4), tp_design.tp3_digest())
        self.assertEqual(tp_design.protocol_of("3", 4), (tp_design.TP3_PROTOCOL, tp_design.TP3_PROTOCOL_SHA256))
        protocol = (REPO/tp_design.TP3_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), tp_design.TP3_PROTOCOL_SHA256)
        for value in (tp_design.tp3_digest(), tp_design.lab4_digest(), tp_design.LAB4_PLUGIN_SHA256,
                      tp_design.LAB4_CASE_SHA256, tp_design.LAB4_WRITER_COMMIT):
            self.assertIn(value.encode(), protocol)
        for rule in tp_design.TP3_RULES:
            self.assertIn(("`" + rule + "`").encode(), protocol)
        self.assertIn("3", tp_design.describe(inputs))
        for lab in (1, 2):
            other, *_ = inputs_for(Path(d.name) / str(lab), lab=lab)
            with self.assertRaises(ValueError):
                tp_design.steps("3", other, LOG)

    def test_the_lab_2_reads_every_reference_and_runs_parts_0_and_2(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        inputs, *_ = inputs_for(Path(d.name), lab=2)
        self.assertEqual(inputs["lab"], 2)
        steps, reads = tp_design.steps("0", inputs, LOG)
        self.assertEqual(len([r for r in reads if r["question"] == "ref"]), 8)
        self.assertEqual(tp_design.safety(steps, inputs), [])
        tp_design.steps("2", inputs, LOG)
        with self.assertRaises(ValueError):
            tp_design.steps("1", inputs, LOG)
        self.assertEqual(set(tp_design.describe(inputs)), {"0", "2"})

    def test_inputs(self):
        i = self.inputs
        self.assertEqual(len(i["forms"]), 23)
        self.assertEqual(i["refs"]["r_acti_1"]["base"], (2 << 24) | 0x807)
        self.assertEqual(i["refs"]["r_floor"]["base"], 0x101)
        with self.assertRaises(ValueError):
            tp_design.make_inputs(dict(sha256="0" * 64, case_sha256="0", file=PLUGIN), 2)

    def test_every_command_is_on_the_closed_list_and_the_safe_list(self):
        by_part = {}
        for part in tp_design.TP1_PARTS + tp_design.TP2_PARTS:     # part 3 runs on the lab 4 only (its own test)
            steps, reads = tp_design.steps(part, self.inputs, LOG)
            commands = by_part[part] = [c for s in steps for c in s.get("commands", [])]
            for c in commands:
                core.validate_command(c)
            self.assertEqual(tp_design.safety(steps, self.inputs), [])
            self.assertEqual(sum("gate" in s for s in steps), 1)
            self.assertEqual(steps[-1], {"quit": True})
            self.assertEqual(len({r["tag"] for r in reads}), len(reads))
            self.assertIn("coc ospqlRoom", commands)
            self.assertLess(commands.index("player.aps osp_hits"), commands.index("coc ospqlRoom"))
        setcount = [c for c in by_part["2"] if "SetCount" in c]
        self.assertEqual(len(setcount), 3)
        self.assertTrue(tp_design.safety([{"commands": setcount}]))      # without the case's facts: refused
        other = setcount[0].replace(" 514 ", " 515 ")
        self.assertNotEqual(other, setcount[0])
        self.assertTrue(tp_design.safety([{"commands": [other]}], self.inputs))
        commands = by_part["1"]
        self.assertIn("setstage ospqlRepeat 10", commands)
        self.assertIn("startquest ospqlStart", commands)
        self.assertTrue(tp_design.safety([{"commands": ["setstage someotherquest 10"]}]))
        self.assertTrue(tp_design.safety([{"commands": [f'cgf "osp_probe.StageSet" "{LOG}" "k1" "Other.esp" 1 2']}]))
        with self.assertRaises(ValueError):
            core.validate_command("startquest SomeQuest")
        d = tp_design.describe(self.inputs)
        self.assertLess(d["0"]["expected_minutes"], d["1"]["expected_minutes"])

    def test_the_cell_gate(self):
        steps, reads = tp_design.steps("0", self.inputs, LOG)
        text = simulated_log(reads, self.inputs)
        self.assertEqual(tp_design.cell_gate(text, self.inputs, reads), ([], True))
        self.assertEqual(tp_design.cell_gate("", self.inputs, reads), ([], False))
        bad, complete = tp_design.cell_gate(simulated_log(reads, self.inputs, wrong_kind="kw_lab"), self.inputs, reads)
        self.assertTrue(complete)
        self.assertEqual(len(bad), 1)
        # Version 2: the height is reported, not gated (tp-1's player sank by tens of units between the two reads).
        self.assertEqual(tp_design.cell_gate(simulated_log(reads, self.inputs, fall=True), self.inputs, reads),
                         ([], True))
        bad, _ = tp_design.cell_gate(simulated_log(reads, self.inputs, moved=True), self.inputs, reads)
        self.assertEqual(len(bad), 1)
        self.assertIn("entry point", bad[0])
        # The script engine keeps one copy of each string whatever its case: tp-1 logged `k1` as `K1`.
        first = next(r["tag"] for r in reads if r["question"] == "stand")
        upper = text.replace(f"osp {first} player", f"osp {first.upper()} player").replace(" global", " Global")
        self.assertNotEqual(upper, text)
        self.assertEqual(tp_design.cell_gate(upper, self.inputs, reads), ([], True))


# ------------------------------------------------------------------------------------------- a simulated game

class Game:
    """Our quest lab as the registry's assertions describe it (the candidate each group should pick)."""
    ENTRIES = {("q_entries", 10): [("g_entry", 1, "10_0"), ("g_entry", 2, "10_1"), (None, None, "10_2")],
               ("q_entries", 20): [("stage_entries", 20, "20_0"), (None, None, "20_1")],
               ("q_entries", 50): [("stage_entries", 50, "50_0"), ("stage_below", 50, "50_1"), (None, None, "50_2")],
               ("q_entries", 30): [(None, None, "30_0")],
               ("q_entries", 40): [("g_entry", 1, "40_0"), ("g_entry", 2, "40_1")]}
    SHORT = analyze_tp.SHORT

    def __init__(self, inputs, mode="first_after"):
        self.inputs, self.mode = inputs, mode
        self.count, self.objectives = 3, {}
        self.by_id = {f["id"]: r for r, f in inputs["forms"].items()}
        self.stage = {q: 0 for q in tp_design.QUESTS}
        self.done = {q: set() for q in tp_design.QUESTS}
        self.running = {q: False for q in tp_design.QUESTS}
        self.g = dict(tp_design.GLOBAL_DEFAULTS)
        self.mine, self.shared, self.registered = 0, 0, False
        self.out = []

    def put(self, tag, text):
        self.out.append(f"[12/13/2026 - 01:00:00AM] osp {tag} {text}")

    def ev(self, text):
        self.put("ev", text)

    def holds(self, quest, stage, entry):
        kind, value, _ = entry
        if kind is None:
            return True
        if kind == "stage_entries":
            return self.stage["q_entries"] == value
        if kind == "stage_below":
            return self.stage["q_entries"] < value
        return self.g[kind] == value

    def conditions(self, stage):
        g = self.g
        a, b, c = (bool(g[k]) for k in ("g_or_a", "g_or_b", "g_or_c"))
        ops = {100: g["g_ops"] == 1, 101: g["g_ops"] != 1, 102: g["g_ops"] > 1, 103: g["g_ops"] >= 1,
               104: g["g_ops"] < 1, 105: g["g_ops"] <= 1}
        table = {10: self.running["q_alias"], 40: True, 60: self.count >= 5,
                 20: self.stage["q_entries"] == 10, 30: 30 in self.done["q_entries"], 50: g["g_ops"] == 1,
                 200: (a or b) and c, 210: a and (b or c), 300: g["g_ops"] == g["g_cmp"], **ops}
        return table[stage]

    def set_stage(self, quest, stage):
        repeat = quest == "q_repeat"
        if stage in self.done[quest] and not repeat:
            return False
        self.running[quest] = True
        self.stage[quest] = stage
        self.done[quest].add(stage)
        short = self.SHORT.get(quest, quest)
        if quest in ("q_conditions", "q_alias"):
            held = self.conditions(stage) if quest == "q_conditions" else stage == 10
            names = ([f"{stage}_0", f"{stage}_1"] if self.mode == "every_before" else [f"{stage}_0"]) if held \
                else [f"{stage}_1"]
            for name in names:
                self.ev(f"frag {short} {name} {stage} 1 1 0.0")
        elif quest == "q_entries" and self.mode == "every_before":
            entries = self.ENTRIES[(quest, stage)]
            self.stage[quest] = -1          # conditions read before the stage is current
            for e in [e for e in entries if self.holds(quest, stage, e)]:
                self.ev(f"frag entries {e[2]} {stage} 1 1 0.0")
            self.stage[quest] = stage
        elif quest == "q_entries":
            entries = self.ENTRIES[(quest, stage)]
            first = next((e for e in entries if self.holds(quest, stage, e)), None)
            if first:
                self.ev(f"frag entries {first[2]} {stage} 1 1 0.0")
        elif quest == "q_order":
            self.ev(f"frag order {stage} {stage} 1 1 0.0")
            if stage == 10:
                self.mine, self.shared = 7, 11
                self.ev("nest order before 10")
                ok = self.set_stage(quest, 20)
                self.ev(f"nest order after {int(ok)} 20 1")
            elif stage == 20:
                self.ev(f"var order 20 {self.mine}")
            elif stage == 30:
                self.ev(f"var order 30 {self.mine} {self.shared}")
            self.ev(f"stageset order {stage} 0 {self.stage[quest]} 0.0")
            if self.registered:
                self.ev(f"remote start {self.inputs['forms']['q_order']['id']} {stage} 0 0.0")
        else:
            self.ev(f"frag {short} {stage} {stage} 1 1 0.0")
        return True

    def start(self, quest):
        self.running[quest] = True
        self.set_stage(quest, 5)
        self.ev("questinit start 5 1 1 0.0")
        self.registered = True
        self.ev("register start 1")

    def reset(self, quest):
        self.stage[quest], self.done[quest], self.running[quest] = 0, set(), False


def simulated_log(reads, inputs, wrong_kind=None, fall=False, console=None, moved=False, mode="first_after"):
    """The user log the probe and our scripts would write for these reads (console: the console lines by read tag)."""
    game = Game(inputs, mode)
    kw = inputs["load_order_base"] | inputs["forms"]["kw_lab"]["id"]

    def ref_id(role):
        return inputs["load_order_base"] | inputs["refs"][role]["id"]
    lo = inputs["load_order_base"]
    stand = iter([0.0, -20.0 if fall else 0.0])
    entry_y = inputs["refs"][inputs.get("entry_role", "r_coc")]["position"][1]
    for r in reads:
        t, q = r["tag"], r["question"]
        role = r.get("role")
        if q == "stand":
            game.put(t, f"player 0 {entry_y + (40 if moved and r['phase'] == 'second' else 0):g} {next(stand)} 0 0 0 1")
        elif q == "formkind":
            kind = "form" if role == wrong_kind else inputs["forms"][role]["kind"]
            game.put(t, f"formkind {inputs['forms'][role]['id']} {kind}")
        elif q == "ref":
            ref = inputs["refs"][role]
            x, y, z = ref["position"]
            flag = int(ref.get("disabled", False))
            game.put(t, f"ref {lo | ref['id']} {ref['base']} {lo | inputs['cell_id']} {flag} {1 - flag} {x} {y} {z}")
        elif q == "running":
            game.put(t, f"running {int(game.running[r.get('quest', role)])}")
        elif q == "global":
            game.put(t, f"global {float(game.g[role])}")
        elif q == "round":
            quest = r["quest"]
            game.put(t, f"round {game.stage[quest]} {int(r['stage'] in game.done[quest])} 0 0 0 1 - - -")
            game.reset(quest)
            for k, v in enumerate(r["values"]):
                game.g[ROLES_BY_FIRST[r["first"]][k]] = v
            game.put(t, f"stagecall {r['stage']}")
            ok = game.set_stage(quest, r["stage"])
            game.put(t, f"stageset 0 0 0 {int(ok)} {game.stage[quest]} 1 1 0.0")
        elif q == "stageset":
            quest = r["quest"]
            game.put(t, f"stagecall {r['stage']}")
            before = f"{game.stage[quest]} {int(r['stage'] in game.done[quest])} {int(game.running[quest])}"
            ok = game.set_stage(quest, r["stage"])
            game.put(t, f"stageset {before} {int(ok)} {game.stage[quest]} 1 1 0.0")
        elif q == "stop":
            game.running[r["quest"]] = False
            game.put(t, "queststop 1 0 0")
        elif q == "reset":
            game.reset(r["quest"])
            game.objectives = {k: v for k, v in game.objectives.items() if k[0] != r["quest"]}
            if r.get("start"):
                game.running[r["quest"]] = True
                if r["quest"] == "q_alias":
                    game.ev(f"props alias {ref_id('r_marker')} {ref_id('r_acti_1')} {ref_id('r_marker2')} 4")
            game.put(t, "questreset 0 0 0 0 1")
        elif q == "aliasref":
            held = ref_id("r_marker" if r["alias"] == 0 else "r_acti_1") if game.running["q_alias"] else 0
            game.put(t, f"aliasref {int(game.running['q_alias'])} 0 {held} 1 2 0 1")
        elif q == "objective":
            state = game.objectives.setdefault(("q_objectives", r["index"]), [0, 0, 0])
            if r["action"]:
                state[r["action"] - 1] = r["value"]
            game.put(t, f"objective {r['index']} {state[0]} {state[1]} {state[2]}")
        elif q == "setcount":
            game.put(t, f"setcount {game.count} {r['target']}")
            game.count = r["target"]
        elif q in ("start", "console", "activate"):
            game.put(t, "mark 1")
            line = " ".join(r.get("lines", []))
            if q == "start" or line.startswith("startquest"):
                game.start("q_start")
            elif line.startswith("setstage"):
                quest = r["quest"]
                game.set_stage(quest, int(line.split()[-1]))
            elif q == "activate":
                values = "1 10 99 %d" % kw
                if role == "r_acti_2":
                    values = "1 20 99 %d" % kw if mode == "first_after" else "0 20 99 0"
                game.ev(f"acti activate {ref_id(role or 'r_acti_1')} {values} 1 0.0")
                if role == "r_acti_1" and game.running["q_alias"]:
                    game.ev(f"alias activate 2 {ref_id(role)} 1 0.0")
        elif q == "activatecall":
            game.put(t, "activate 1 0.0")
        elif q == "startcall":
            game.put(t, "start 0 -1 1 1 5")
        elif q == "stage":
            game.put(t, f"stage {game.stage[r['quest']]}")
        elif q == "stagedone":
            game.put(t, f"stagedone {int(r['stage'] in game.done[r['quest']])}")
        elif q == "trace":
            game.put(t, "settle 0 -160 -60 -80 -100 -20 -50 -90 -110 -40 0 -158 4.1")
        elif q == "arm":
            game.put(t, "hitsarm 1")
        else:
            game.put(t, "mark 1" if q in ("cellcheck",) else "player 0 0 0 0 0 0 1")
    return "\n".join(game.out) + "\n"




class AnalysisTests(unittest.TestCase):
    def run_folder(self, part, version=tp_design.VERSION, lab=1, **k):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        inputs, *_ = inputs_for(Path(d.name)/"plugin", lab=lab)
        steps, reads = tp_design.steps(part, inputs, LOG)
        run = Path(d.name)/"T-tp-x"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part=part, reads=reads, inputs=inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=version),
                                                     test_profile=dict(plugins=[dict(file=PLUGIN)]))))
        items = [dict(name="Base.esm", kind="full", mod_index=0), dict(name="Second.esm", kind="full", mod_index=1),
                 dict(name=PLUGIN, kind="full", mod_index=2)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(simulated_log(reads, inputs, **k))
        return run

    def test_tp0(self):
        a = analyze_tp.analyse(self.run_folder("0"))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(a["cell"]["plugin_index"], 2)
        self.assertEqual({k: v["result"] for k, v in a["activations"].items()}, dict(r_acti_1="1", r_acti_2="1"))
        self.assertEqual(len(a["activations"]["r_acti_1"]["events"]), 1)

    def test_tp1_picks_the_registry_readings_on_a_game_that_follows_them(self):
        a = analyze_tp.analyse(self.run_folder("1"))
        g = a["groups"]
        self.assertEqual({k: (v.get("verdict"), v.get("reading")) for k, v in g.items() if k not in ("G5", "G8")},
                         dict(G1=("observed", "first_after"), G2=("observed", "standard"),
                              G3=("observed", "and_of_or_groups"), G4=("observed", "global_value"),
                              G6=("observed", "flag_only"), G7=("observed", "startup_then_init")))
        self.assertEqual(g["G2"]["by_code"], {str(i): n for i, n in enumerate(analyze_tp.STANDARD)})
        self.assertEqual({k: v["reading"] for k, v in g["G5"]["functions"].items()}, dict(fn58="as_written", fn59="as_written"))
        self.assertEqual({k: g["G8"][k]["reading"] for k in ("order", "instance", "stageset", "remote")},
                         dict(order="nested", instance="one_instance_kept", stageset="after_fragment", remote="received"))

    def test_tp2_picks_the_registry_readings_on_a_game_that_follows_them(self):
        a = analyze_tp.analyse(self.run_folder("2", version=tp_design.TP2_VERSION))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        g = a["groups"]
        self.assertEqual((g["G9"]["verdict"], g["G9"]["reading"]), ("observed", "base_then_reference"))
        self.assertEqual({k: (g["G10"][k]["verdict"], g["G10"][k]["reading"]) for k in ("forced", "alias_value", "alias_event")},
                         dict(forced=("observed", "forced_while_running"), alias_value=("observed", "alias_values"),
                              alias_event=("observed", "while_filled")))
        self.assertEqual((g["G11"]["objectives"]["reading"], g["G11"]["stop"]["reading"]), ("as_set", "kept"))
        self.assertEqual({k: (v["verdict"], v["reading"]) for k, v in g["G12"]["functions"].items()},
                         {k: ("observed", "as_written") for k in ("fn56", "fn72", "fn47")})
        self.assertEqual([x["holds"] for x in g["G12"]["functions"]["fn47"]["rounds"]], [False, True, True])
        self.assertEqual([x["holds"] for x in g["G12"]["functions"]["fn72"]["rounds"]], [True, False, True])
        self.assertEqual((g["G13"]["verdict"], g["G13"]["reading"]), ("observed", "first_after"))

    def test_tp2s_summary_carries_every_reading_at_best_observed(self):
        run = self.run_folder("2", version=tp_design.TP2_VERSION)
        a = analyze_tp.analyse(run)
        plan = json.loads((run/"plan.json").read_text())
        plan["test_profile"] = dict(plugins=[dict(file=PLUGIN, sha256="a" * 64, case_sha256="b" * 64,
                                                  writer_commit="3a832b6")])
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(run, plan, {}, a, {}, "Windows 10, test profile", "c", "2026-12-13")
        self.assertEqual(data["experiment"], "TP2")
        self.assertEqual(data["models"]["G10"]["forced"]["reading"], "forced_while_running")
        self.assertEqual(data["models"]["G12"]["functions"]["fn47"]["reading"], "as_written")
        self.assertNotIn("values", data["models"]["G11"]["stop"])
        a["groups"]["G10"]["forced"]["verdict"] = "confirmed"
        with self.assertRaises(ValueError):
            harness_result.build_tp(run, plan, {}, a, {}, "Windows 10, test profile", "c", "2026-12-13")

    def test_tp2_picks_tp1s_readings_on_a_game_that_follows_them(self):
        g = analyze_tp.analyse(self.run_folder("2", version=tp_design.TP2_VERSION, mode="every_before"))["groups"]
        self.assertEqual(g["G9"]["reading"], "reference_replaces")
        self.assertEqual(g["G13"]["reading"], "every_before")
        self.assertEqual({k: v["reading"] for k, v in g["G12"]["functions"].items()},
                         {k: "as_written" for k in ("fn56", "fn72", "fn47")})

    def test_a_failed_cell_check_voids_tp2(self):
        g = analyze_tp.analyse(self.run_folder("2", version=tp_design.TP2_VERSION, moved=True))["groups"]
        self.assertEqual(g["G12"]["functions"]["fn47"]["verdict"], "void")
        self.assertEqual(g["G10"]["forced"]["verdict"], "void")
        self.assertEqual(g["G9"]["verdict"], "void")

    def test_the_lab_2_reports_the_player_and_tp4s_plan_still_gates_it(self):
        a = analyze_tp.analyse(self.run_folder("0", version=102, lab=2, fall=True, moved=True))
        self.assertTrue(a["cell"]["passed"], a["cell"])                 # revision 4: reported, not gated
        self.assertEqual(len(a["cell"]["traces"]), tp_design.TRACES)
        self.assertEqual(a["cell"]["stand"][1][1], "-120")
        run = self.run_folder("0", version=101, lab=2, fall=True)        # tp-4's plan: inputs without the switches
        plan = json.loads((run/"plan.json").read_text())
        for k in ("rest_gate", "xy_gate"):
            plan["experiment"]["inputs"].pop(k)
        (run/"plan.json").write_text(json.dumps(plan))
        a = analyze_tp.analyse(run)
        self.assertFalse(a["cell"]["passed"])
        self.assertIn("rest on the floor", a["cell"]["mismatches"][0])
        g = analyze_tp.analyse(self.run_folder("2", version=102, lab=2))["groups"]
        self.assertEqual(g["G12"]["functions"]["fn47"]["reading"], "as_written")
        self.assertEqual((g["G14"]["verdict"], g["G14"]["reading"]), ("observed", "kept"))   # the simulation keeps it
        self.assertNotIn("G14", analyze_tp.analyse(self.run_folder("2"))["groups"])

    def test_the_lab_4_gates_the_player_again_and_reads_stage_50(self):
        a = analyze_tp.analyse(self.run_folder("0", version=104, lab=4))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        for k in (dict(fall=True), dict(moved=True)):
            a = analyze_tp.analyse(self.run_folder("0", version=104, lab=4, **k))
            self.assertFalse(a["cell"]["passed"], k)
        for mode in ("first_after", "every_before"):
            g = analyze_tp.analyse(self.run_folder("2", version=104, lab=4, mode=mode))["groups"]
            self.assertEqual((g["G13"]["verdict"], g["G13"]["reading"]), ("observed", mode))
            self.assertEqual(g["G13"]["rounds"], 4 + (len(tp_design.FN72) + 2 + len(tp_design.FN47_OFFSETS)))
            self.assertIn("G14", g)

    def test_tp3_reads_every_group_and_says_each_rule_agrees_on_a_game_that_follows_the_engine(self):
        run = self.run_folder("3", version=301, lab=4)
        a = analyze_tp.analyse(run)
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(set(a["groups"]), {f"G{i}" for i in range(1, 15)})
        self.assertEqual((a["groups"]["G1"]["verdict"], a["groups"]["G1"]["reading"]), ("observed", "first_after"))
        self.assertEqual(set(a["rules"]), set(tp_design.TP3_RULES))
        # The simulated game keeps the objective hidden after it was completed (the engine's reading).
        self.assertEqual({k: r["outcome"] for k, r in a["rules"].items()}, {k: "agrees" for k in tp_design.TP3_RULES})
        plan = json.loads((run/"plan.json").read_text())
        plan["test_profile"] = dict(plugins=[dict(file=PLUGIN, sha256="a" * 64, case_sha256="b" * 64,
                                                  writer_commit="a4bcaf0")])
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(run, plan, {}, a, {}, "Linux under Proton, test profile", "c", "2026-12-13")
        self.assertEqual(data["experiment"], "TP3")
        self.assertEqual(data["models"]["rules"]["vm_remote_events_v1"]["outcome"], "agrees")
        self.assertEqual(harness_result.check(data), [])

    def test_tp3_names_the_readings_earlier_runs_observed_as_departures(self):
        a = analyze_tp.analyse(self.run_folder("3", version=301, lab=4, mode="every_before"))
        g, rules = a["groups"], a["rules"]
        self.assertEqual((g["G1"]["verdict"], g["G1"]["reading"]), ("observed", "every_before"))
        self.assertEqual((g["G13"]["verdict"], g["G13"]["reading"]), ("observed", "every_before"))
        departs = {k: r["reading"] for k, r in rules.items() if r["outcome"] == "departs"}
        self.assertEqual(departs, dict(quest_stage_log_entry_v1="every_before", cond_log_entry_state_v1="every_before",
                                       vmad_reference_scripts_v1="reference_replaces"))
        self.assertTrue(all(r["profile"] == "test" for r in rules.values()))

    def test_tp3s_rule_needs_every_group_it_is_read_in(self):
        obs = lambda reading: dict(verdict="observed", reading=reading)
        groups = dict(G11=dict(objectives=obs("hide_clears_completed")), G14=obs("kept"))
        rule = analyze_tp.tp3_rules(groups)["quest_objectives_v1"]
        self.assertEqual((rule["outcome"], rule["why"]), ("inconclusive", "the groups read different readings"))
        groups["G14"] = obs("hide_clears_completed")
        rule = analyze_tp.tp3_rules(groups)["quest_objectives_v1"]
        self.assertEqual((rule["outcome"], rule["reading"]), ("departs", "hide_clears_completed"))
        groups["G14"] = dict(verdict="inconclusive", why="a read is missing")
        self.assertEqual(analyze_tp.tp3_rules(groups)["quest_objectives_v1"]["outcome"], "inconclusive")
        g8 = dict(G8=dict(instance=obs("not_kept"), stageset=obs("after_fragment")))
        rules = analyze_tp.tp3_rules(g8)
        self.assertEqual(rules["quest_fragment_instance_v1"]["outcome"], "departs")
        self.assertEqual(rules["quest_on_stage_set_v1"]["outcome"], "agrees")

    def test_the_height_gates_only_a_version_1_run(self):
        a = analyze_tp.analyse(self.run_folder("1", fall=True))
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(a["cell"]["stand_z"], [0.0, -20.0])
        a = analyze_tp.analyse(self.run_folder("1", version=1, fall=True))
        self.assertFalse(a["cell"]["passed"])
        self.assertIn("version 1", a["cell"]["mismatches"][0])
        self.assertEqual({g["verdict"] for g in a["groups"].values()}, {"void"})
        self.assertTrue(analyze_tp.analyse(self.run_folder("0", version=1))["cell"]["passed"])

    def test_a_failed_cell_check_voids_every_group(self):
        a = analyze_tp.analyse(self.run_folder("1", wrong_kind="g_ops"))
        self.assertFalse(a["cell"]["passed"])
        self.assertEqual({g["verdict"] for g in a["groups"].values()}, {"void"})

    def test_no_fragment_line_leaves_groups_inconclusive(self):
        run = self.run_folder("1")
        text = "\n".join(l for l in (run/"probe.log").read_text().splitlines() if " osp ev " not in l)
        (run/"probe.log").write_text(text + "\n")
        g = analyze_tp.analyse(run)["groups"]
        self.assertEqual(g["G1"]["verdict"], "inconclusive")
        self.assertEqual(g["G7"]["verdict"], "inconclusive")


# ------------------------------------------------------------------------------------------- a whole simulated run

class TestProfileRunTests(Fake):
    def setUp(self):
        super().setUp()
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        root = self.root = Path(self.dir.name)
        # A repository root of the test's own (the protocol, build/ and the baseline live under it).
        self.repo = root/"repo"; (self.repo/"docs").mkdir(parents=True)
        protocol = b"synthetic protocol"
        (self.repo/tp_design.PROTOCOL).write_bytes(protocol)
        self.plugin, digest, case_digest = write_plugin(self.repo/"build"/"tp")
        self.digest = digest
        probe = self.repo/"build"/"probe"; (probe/"test").mkdir(parents=True)
        (probe/"osp_probe.pex").write_bytes(b"synthetic probe")
        (probe/"osp_hits.pex").write_bytes(b"synthetic hit counter")
        for s in ("osp_ql_acti", "osp_ql_frag_entries", "osp_tplog"):
            (probe/"test"/(s + ".pex")).write_bytes(b"synthetic " + s.encode())
        self.probe = probe/"osp_probe.pex"
        game = self.game = root/"game"; (game/"Data"/"Scripts").mkdir(parents=True)
        (game/"Data"/"Base.esm").write_bytes(b"synthetic"); (game/"Data"/"Scripts"/"Other.pex").write_bytes(b"other")
        (game/"f4se_loader.exe").write_bytes(b"synthetic"); (game/"Fallout4.exe").write_bytes(b"synthetic")
        docs = self.docs = root/"Documents"
        for f in ("TestSaves", "OSPTestSaves", "Saves", "Logs/BNet"):
            (docs/f).mkdir(parents=True)
        (docs/"TestSaves"/"measure.fos").write_bytes(b"synthetic measure save")
        (docs/"OSPTestSaves"/"test.fos").write_bytes(b"synthetic test save")
        (docs/"Saves"/"owner.fos").write_bytes(b"synthetic owner save")
        self.custom = b"[General]\r\nSLocalSavePath=TestSaves\\\r\n"
        self.prefs = b"[Launcher]\r\nsOther=1\r\n"
        (docs/"Fallout4Custom.ini").write_bytes(self.custom); (docs/"Fallout4Prefs.ini").write_bytes(self.prefs)
        self.listing = root/"Local"/"Fallout4"/"Plugins.txt"; self.listing.parent.mkdir(parents=True)
        self.listing.write_bytes(ORIGINAL_LIST)
        (self.listing.parent/"DLCList.txt").write_bytes(b"synthetic")
        for p in pinned(digest, case_digest) + [mock.patch.object(harness, "ROOT", self.repo),
                                                 mock.patch.object(tp_design, "PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())]:
            p.start(); self.addCleanup(p.stop)
        tp.record_baseline(self.repo, game, self.listing)

    def args(self, part="0"):
        return mock.Mock(game_dir=self.game, documents=self.docs, experiment="TP", profile="test", design="minimal",
                         prepared=self.repo/"build"/"experiments", output=self.repo/"build"/"runs",
                         console_keycode=win.CONSOLE, start_timeout=1, snapshot_timeout=1, run_timeout=1000,
                         saves_dir=None, local_save_path=None, input_source=None, difficulty=None, settings_list=None,
                         load_by_startup_command=False, settle_seconds=0, console_keycode_scan=None,
                         test_plugin=self.plugin, test_plugin_sha256=self.digest, test_plugin_index=1,
                         plugins_txt=self.listing, tp_part=part, probe=self.probe, expect_player=None)

    def test_the_harness_takes_part_3_and_refuses_it_on_a_lab_before_version_4(self):
        with self.assertRaisesRegex(ValueError, "version 4 only"):
            harness.prepare_plan(self.args("3"))

    def run_tp(self, wrong_kind=None, crash=False, game_rewrites_list=True, args=None, log=None, loaded=(PLUGIN,),
               silent_after=None):
        args = self.args() if args is None else args
        plan = harness.prepare_plan(args); plan["plugin_matches"] = True
        self.assertTrue(Path(plan["run_directory"]).name.startswith("T-tp-"))
        self.assertEqual(plan["local_save_path"], "OSPTestSaves")
        inputs, reads = plan["experiment"]["inputs"], plan["experiment"]["reads"]
        out = self.docs/"F4SE/osp-measure"; counters = dict(snap=1)
        seen = {}
        catalogue = ["cgf", "coc", "aps", "setstage", "startquest", "ospsnap", "qqq"]
        log_text = (simulated_log(reads, inputs, wrong_kind=wrong_kind) if log is None else log(reads, inputs)).splitlines()
        by_tag = {}
        for line in log_text:
            by_tag.setdefault(line.split(" osp ")[1].split()[0], []).append(line)
        state = dict(written=set(), current=None)
        test = self

        class Game:
            alive_now = True
            def __init__(self, *a): self.pid = 20; self.identity = ("synthetic", "synthetic")
            def discover(self): return True
            def alive(self): return self.alive_now
            def stop(self): self.alive_now = False

        def snapshot(sequence, tag, mode, event="console_snapshot"):
            items = [dict(name="Base.esm", kind="full", mod_index=0, record_flags_hex="00000001")] + [
                dict(name=name, kind="full", mod_index=1 + n, record_flags_hex="00000000") for n, name in enumerate(loaded)]
            value = dict(session_id="synthetic", sequence=sequence, tag=tag, event=event, schema_version=4,
                         capture_mode=mode, player=dict(level=1), capabilities=dict(light_capture=True),
                         console_commands=catalogue, plugins=dict(complete=True, items=items))
            (out/f"synthetic-{sequence}.json").write_text(json.dumps(value))

        def launch(*a, **k):
            seen["data"] = sorted(p.name for p in (test.game/"Data").iterdir())
            seen["scripts"] = sorted(p.name for p in (test.game/"Data"/"Scripts").iterdir())
            seen["list"] = test.listing.read_bytes()
            seen["custom"] = (test.docs/"Fallout4Custom.ini").read_text()
            seen["prefs"] = (test.docs/"Fallout4Prefs.ini").read_text()
            if game_rewrites_list:
                test.listing.write_bytes(b"*" + PLUGIN.encode() + b"\n")  # the game writes the list its own way
            snapshot(1, "", "full", "post_load_game")
            return mock.Mock(pid=21)

        def action(console, command=None, toggle=False, keys=()):
            if toggle:
                console.opened = not console.opened
            if command in (None, "qqq"):
                if command == "qqq": console.game.alive_now = False
                return
            batch = (test.game/(command.split()[1] + ".txt")).read_bytes().decode("ascii").split("\r\n")
            control = (out/"control.tag").read_text().splitlines()
            user = test.docs/"Logs/Script/User"; user.mkdir(parents=True, exist_ok=True)
            state["batches"] = state.get("batches", 0) + 1
            # silent_after: a game menu opens after that many batches and the script calls stop answering.
            silent = silent_after is not None and state["batches"] > silent_after
            for line in filter(None, batch):
                if line.startswith("cgf ") and not silent:
                    words = line.split('"')
                    if words[1].endswith(".Open"):
                        (user/(words[3] + ".0.log")).write_text("")
                        (test.docs/"Logs/Script/Papyrus.0.log").write_text("synthetic\n")
                        continue
                    tag = words[5]
                    if words[1] == "osp_probe.Mark" and tag not in by_tag:
                        # The probe's Mark writes its line at once (the harness's silence guard reads it).
                        with (user/(words[3] + ".0.log")).open("a") as stream:
                            stream.write("[12/13/2026 - 03:25:58PM] osp " + tag + " mark 1\n")
                        continue
                    if tag in by_tag and tag not in state["written"]:
                        state["written"].add(tag)
                        with (user/(words[3] + ".0.log")).open("a") as stream:
                            # the tag's lines and the events our scripts wrote right after them
                            start = log_text.index(by_tag[tag][0])
                            end = start
                            while end < len(log_text) and (log_text[end] in by_tag[tag] or " osp ev " in log_text[end]):
                                end += 1
                            stream.write("\n".join(log_text[start:end]) + "\n")
            if crash and any(l.startswith("coc ") for l in batch):
                raise SystemExit("killed")
            if "ospsnap" in batch:
                counters["snap"] += 1
                snapshot(counters["snap"], control[0], "full" if control[0].endswith(":ready") else "light")

        restore = core.FileTransaction.restore
        def no_restore(self, owned_only=False):
            if crash and not owned_only:
                raise KeyboardInterrupt("killed before the restoration")
            return restore(self, owned_only)

        with mock.patch.object(harness, "launch_preflight", return_value=dict(processes={10: "steam.exe"})), \
             mock.patch.object(harness, "require_accessibility"), \
             mock.patch.object(harness, "OwnedGame", Game), \
             mock.patch.object(harness.Console, "action", action), \
             mock.patch.object(harness.time, "sleep"), \
             mock.patch.object(harness.subprocess, "Popen", side_effect=launch), \
             mock.patch.object(harness.signal, "signal"), \
             mock.patch.object(core.FileTransaction, "restore", no_restore):
            try:
                run = harness.execute(plan, args)
            except harness.ExperimentFailed as failed:
                run = failed.run
        return run, seen

    def assert_as_found(self, run):
        self.assertEqual(self.listing.read_bytes(), ORIGINAL_LIST)
        self.assertEqual(sorted(p.name for p in (self.game/"Data").iterdir()), ["Base.esm", "Scripts"])
        self.assertEqual(sorted(p.name for p in (self.game/"Data"/"Scripts").iterdir()), ["Other.pex"])
        self.assertEqual((self.docs/"Fallout4Custom.ini").read_bytes(), self.custom)
        self.assertEqual((self.docs/"Fallout4Prefs.ini").read_bytes(), self.prefs)
        self.assertEqual(sorted(p.name for p in self.game.iterdir()), ["Data", "Fallout4.exe", "f4se_loader.exe"])
        self.assertEqual(tp.measurement_guard(self.game, self.listing, self.repo, run.parent), [])

    def test_the_walk_gym_prepares_part_w_only(self):
        import test_experiment_walkgym as gym
        import tw_design
        plugin, digest, case_digest, table = gym.write_gym(self.repo/"build"/"gym")
        protocol = b"synthetic walk gym protocol"
        (self.repo/tw_design.PROTOCOL).write_bytes(protocol)
        patches = [mock.patch.object(tw_design, "PLUGIN_SHA256", digest), mock.patch.object(tw_design, "CASE_SHA256", case_digest),
                   mock.patch.object(tw_design, "DROPS_SHA256", table),
                   mock.patch.object(tw_design, "PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())]
        for p in patches:
            p.start(); self.addCleanup(p.stop)
        args = self.args("W"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        plan = harness.prepare_plan(args)
        e = plan["experiment"]
        self.assertEqual((e["part"], e["design_version"], e["design_sha256"]), ("W", 1, tw_design.design_digest()))
        self.assertEqual(e["inputs"]["design"], "tw")
        self.assertEqual(plan["test_profile"]["plugins"][0]["writer_commit"], tw_design.WRITER_COMMIT)
        self.assertTrue(any("osp_probe.Settle" in c for s in plan["steps"] for c in s.get("commands", [])))
        with self.assertRaises(ValueError):
            harness.prepare_plan(self.args("W"))          # the quest lab has no part W
        args = self.args("0"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        with self.assertRaises(ValueError):
            harness.prepare_plan(args)                    # the walk gym has no part 0

    def test_the_talk_stage_prepares_part_t_only(self):
        import test_experiment_talkstage as talk
        import tt_design
        plugin, digest, case_digest = talk.write_stage(self.repo/"build"/"talk")
        (self.repo/"build"/"probe"/"test"/"osp_ts_frag_high.pex").write_bytes(b"synthetic")
        protocol = b"synthetic talk stage protocol"
        (self.repo/tt_design.PROTOCOL).write_bytes(protocol)
        for p in (mock.patch.object(tt_design, "PLUGIN_SHA256", digest), mock.patch.object(tt_design, "CASE_SHA256", case_digest),
                  mock.patch.object(tt_design, "PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())):
            p.start(); self.addCleanup(p.stop)
        args = self.args("T"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        plan = harness.prepare_plan(args)
        e = plan["experiment"]
        self.assertEqual((e["part"], e["design_sha256"], e["inputs"]["design"]), ("T", tt_design.design_digest(), "tt"))
        self.assertEqual(plan["test_profile"]["plugins"][0]["writer_commit"], tt_design.WRITER_COMMIT)
        args = self.args("W"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        with self.assertRaises(ValueError):
            harness.prepare_plan(args)

    def test_a_tp0_run_installs_for_the_run_only_and_says_test_profile(self):
        run, seen = self.run_tp()
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"], result)
        self.assertEqual(result["profile"], "test")
        self.assertEqual(result["test_plugins"][0]["sha256"], self.digest)
        self.assertEqual([p["mod_index"] for p in result["load_order"]], [0, 1])
        # During the run: our plugin, its scripts, the list with our plugin last, the third save folder.
        self.assertEqual(seen["data"], ["Base.esm", "Scripts", PLUGIN])
        self.assertEqual(seen["scripts"], ["Other.pex", "osp_hits.pex", "osp_probe.pex", "osp_ql_acti.pex",
                                           "osp_ql_frag_entries.pex", "osp_tplog.pex"])
        self.assertEqual(seen["list"], ORIGINAL_LIST + b"*" + PLUGIN.encode() + b"\r\n")
        self.assertIn("SLocalSavePath=OSPTestSaves\\", seen["custom"])
        self.assertIn("bEnableFileSelection=1", seen["prefs"])
        # After it: everything as found, the owner's and the measurement saves untouched.
        self.assert_as_found(run)
        a = analyze_tp.analyse(run)
        self.assertTrue(a["cell"]["passed"], a["cell"])

    def test_the_bisection_installs_six_plugins_for_the_run_only(self):
        import test_experiment_cellcheck as cc
        import tc_design
        plugin, digest, patches = cc.write_v3(self.repo/"build"/"tp")
        protocol = b"synthetic bisection protocol"
        (self.repo/tc_design.V3_PROTOCOL).write_bytes(protocol)
        for p in patches + [mock.patch.object(tc_design, "V3_PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())]:
            p.start(); self.addCleanup(p.stop)
        args = self.args("B"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        plan = harness.prepare_plan(args)
        e, test = plan["experiment"], plan["test_profile"]
        self.assertEqual((e["part"], e["design_version"], e["design_sha256"]), ("B", 3, tc_design.v3_digest()))
        self.assertEqual([p["file"] for p in test["plugins"]], list(cc.V3_FILES))
        self.assertEqual([Path(p).name for p in test["plugin_paths"]], list(cc.V3_FILES))
        self.assertEqual([s["script"] for s in test["scripts"]], ["osp_tplog"])
        self.assertEqual(test["mod_index"], 1)
        self.assertNotIn("plugin_paths", json.dumps(test["plugins"]))
        run, seen = self.run_tp(args=args, log=lambda r, i: "".join("[12/13/2026 - 01:00:00AM] " + l + "\n" for l in cc.v3_log(i, r).splitlines()), loaded=cc.V3_FILES)
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"], result)
        self.assertEqual([p["file"] for p in result["test_plugins"]], list(cc.V3_FILES))
        self.assertEqual(seen["data"], sorted(["Base.esm", "Scripts"] + list(cc.V3_FILES)))
        self.assertEqual(seen["scripts"], ["Other.pex", "osp_hits.pex", "osp_probe.pex", "osp_tplog.pex"])
        self.assertEqual(seen["list"], ORIGINAL_LIST + b"".join(b"*" + f.encode() + b"\r\n" for f in cc.V3_FILES))
        self.assert_as_found(run)
        a = analyze_tp.analyse(run)
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(a["bisection"]["cause"]["reading"], "no_row_fails")
        self.assertEqual(a["bisection"]["run"]["loose_scripts"], 1)

    def test_the_split_installs_eight_plugins_for_the_run_only(self):
        import test_experiment_cellcheck as cc
        import tc_design
        plugin, digest, patches = cc.write_v4(self.repo/"build"/"tp")
        protocol = b"synthetic split protocol"
        (self.repo/tc_design.V4_PROTOCOL).write_bytes(protocol)
        for p in patches + [mock.patch.object(tc_design, "V4_PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())]:
            p.start(); self.addCleanup(p.stop)
        args = self.args("S"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        plan = harness.prepare_plan(args)
        e, test = plan["experiment"], plan["test_profile"]
        self.assertEqual((e["part"], e["design_version"], e["design_sha256"]), ("S", 4, tc_design.v4_digest()))
        self.assertEqual([p["file"] for p in test["plugins"]], list(cc.V4_FILES))
        log = lambda r, i: "".join("[12/13/2026 - 01:00:00AM] " + l + "\n"
                                   for l in cc.v4_log(i, r, heights=cc.PREDICTED).splitlines())
        run, seen = self.run_tp(args=args, log=log, loaded=cc.V4_FILES)
        result = json.loads((run/"result.json").read_text())
        self.assertTrue(result["success"], result)
        self.assertEqual(seen["data"], sorted(["Base.esm", "Scripts"] + list(cc.V4_FILES)))
        self.assertEqual(seen["list"], ORIGINAL_LIST + b"".join(b"*" + f.encode() + b"\r\n" for f in cc.V4_FILES))
        self.assert_as_found(run)
        a = analyze_tp.analyse(run)
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual(a["bisection"]["cause"]["reading"], "geometry_height")
        args = self.args("B"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        with self.assertRaises(ValueError):
            harness.prepare_plan(args)                    # the split's room is part S only

    def test_the_bisection_stops_on_a_row_out_of_its_place(self):
        import test_experiment_cellcheck as cc
        import tc_design
        plugin, digest, patches = cc.write_v3(self.repo/"build"/"tp")
        protocol = b"synthetic bisection protocol"
        (self.repo/tc_design.V3_PROTOCOL).write_bytes(protocol)
        for p in patches + [mock.patch.object(tc_design, "V3_PROTOCOL_SHA256", hashlib.sha256(protocol).hexdigest())]:
            p.start(); self.addCleanup(p.stop)
        args = self.args("B"); args.test_plugin, args.test_plugin_sha256 = plugin, digest
        # The load order is checked before any change is sent: a row out of its place stops the run.
        run, _ = self.run_tp(args=args, log=lambda r, i: "".join("[12/13/2026 - 01:00:00AM] " + l + "\n" for l in cc.v3_log(i, r).splitlines()), loaded=cc.V3_FILES[1:] + cc.V3_FILES[:1])
        result = json.loads((run/"result.json").read_text())
        self.assertFalse(result["success"])
        self.assertIn("load order is not the expected one", result["failure"])
        self.assert_as_found(run)

    def test_a_failed_cell_check_stops_the_run_and_puts_everything_back(self):
        run, _ = self.run_tp(wrong_kind="r_floor")
        result = json.loads((run/"result.json").read_text())
        self.assertFalse(result["success"])
        self.assertIn("the cell check failed", result["failure"])
        self.assert_as_found(run)

    def test_a_silent_probe_stops_the_run_at_once_and_puts_everything_back(self):
        with mock.patch.object(harness, "MARK_GRACE_SECONDS", 0.05):
            run, _ = self.run_tp(silent_after=10)
        result = json.loads((run/"result.json").read_text())
        self.assertFalse(result["success"])
        self.assertIn("probe silent: mark", result["failure"])
        events = [json.loads(line) for line in (run/"harness.jsonl").read_text().splitlines()]
        stop = next(e for e in events if e["event"] == "probe_silent")
        self.assertTrue(stop["missing"])
        # Nothing more sent after the stop but the quit.
        after = [e for e in events[events.index(stop):] if e["event"] == "batch"]
        self.assertEqual(after, [])
        self.assert_as_found(run)

    def test_a_killed_run_is_recovered_byte_for_byte(self):
        run, _ = self.run_tp(crash=True)
        # Killed before the restoration: our files still in place, the list as the game left it.
        self.assertTrue((self.game/"Data"/PLUGIN).is_file())
        self.assertEqual(self.listing.read_bytes(), b"*" + PLUGIN.encode() + b"\n")
        problems = tp.measurement_guard(self.game, self.listing, self.repo, run.parent)
        self.assertTrue(any(run.name in p for p in problems))
        # A measurement run is refused until the test run is recovered.
        self.api.live.discard(20)
        with mock.patch("sys.stdout"):
            harness.main(["--recover", str(run), "--plugins-txt", str(self.listing)])
        self.assert_as_found(run)
        self.assertTrue(any(p.suffix == ".found" for p in (run/"originals").iterdir()))

    def test_the_profiles_do_not_mix(self):
        args = self.args(); args.profile = "measure"
        with self.assertRaisesRegex(ValueError, "test profile"):
            harness.prepare_plan(args)
        args = self.args(); args.experiment = "SMOKE"
        with self.assertRaisesRegex(ValueError, "test profile"):
            harness.prepare_plan(args)
        (self.docs/"Fallout4Custom.ini").write_bytes(b"[General]\r\nSLocalSavePath=OSPTestSaves\\\r\n")
        smoke = self.args(); smoke.experiment, smoke.profile = "SMOKE", "measure"
        with self.assertRaisesRegex(ValueError, "never loads from the test profile"):
            harness.prepare_plan(smoke)
        with self.assertRaisesRegex(ValueError, "measurement save folder is the test profile's"):
            harness.prepare_plan(self.args())

    def test_a_run_is_refused_while_a_test_file_is_in_data(self):
        (self.game/"Data"/PLUGIN).write_bytes(b"left over")
        run, _ = self.run_tp()
        result = json.loads((run/"result.json").read_text())
        self.assertIn("not in its measurement state", result["failure"])
        (self.game/"Data"/PLUGIN).unlink()


class SummaryTests(unittest.TestCase):
    def test_labels(self):
        data = dict(result_format=1, kind="harness_experiment", experiment="TP0", profile="test",
                    test_plugins=[dict(sha256="a" * 64, case_sha256="b" * 64, writer_commit="3a832b6")],
                    game={}, platform="Windows 10, test profile", harness=dict(commit="c" * 40), models={},
                    accepted_measurement=True, evidence_sha256={})
        self.assertEqual(harness_result.check(data), [])
        self.assertTrue(harness_result.check(dict(data, platform="Windows 10")))
        self.assertTrue(harness_result.check(dict(data, models=dict(G1=dict(verdict="confirmed")))))
        self.assertTrue(harness_result.check({k: v for k, v in data.items() if k != "profile"}))
        self.assertTrue(harness_result.check(dict(data, test_plugins=[dict(sha256="x", case_sha256="b" * 64,
                                                                           writer_commit="3a832b6")])))

    def test_a_test_profile_run_never_builds_as_vanilla(self):
        with tempfile.TemporaryDirectory() as d:
            run = Path(d)/"T-tp-x"; run.mkdir()
            (run/"plan.json").write_text(json.dumps(dict(name="tp", test_profile=dict(plugins=[]))))
            (run/"result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "test profile"):
                harness_result.build(run, "Windows 10", "c", "2026-12-13")
            vanilla = Path(d)/"cf6-x"; vanilla.mkdir()
            (vanilla/"plan.json").write_text(json.dumps(dict(name="cf6")))
            (vanilla/"result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "not made in the test profile"):
                harness_result.build(vanilla, "Windows 10, test profile", "c", "2026-12-13")
            (run/"plan.json").write_text(json.dumps(dict(name="cf6", test_profile=dict(plugins=[]))))
            with self.assertRaisesRegex(ValueError, "only as TP"):
                harness_result.build(run, "Windows 10, test profile", "c", "2026-12-13")
            with self.assertRaises(SystemExit):
                harness_result.main(["build", str(run), "--platform", "Windows 10, test profile", "--harness-commit", "c",
                                     "--date", "2026-12-13", "--out", str(Path(d)/"tp0-windows-2026-12-13.json")])


if __name__ == "__main__":
    unittest.main()
