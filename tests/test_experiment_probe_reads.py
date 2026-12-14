# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 2 reads (docs/probe-reads.md): Distance, Combat, QuestProperty and QuestState. Their console
calls pass the closed list only with the declared number of arguments; PROBE_ARITY and the cgf pattern match the
functions papyrus/osp_probe.psc declares; the four change nothing (no native that changes the game in their bodies);
their log lines parse. Synthetic plugin names, form IDs and logs only. Papyrus is not compiled here (Caprica runs on
the bench)."""
from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/"tools"))
import analyze_it1
import experiment_core as core
import probe_reads
import situation

LOG = "osp_" + "0123456789abcdef" * 2
PROBE = (REPO/"papyrus"/"osp_probe.psc").read_text()
CELL_CHECK = {"where", "wheren", "swim", "inside", "attached"}   # functions of the cell check's own scripts
NEW = {"distance": 5, "combat": 3, "questproperty": 7, "queststate": 4}
# Natives (and the second script's helpers) that change the game; none may appear in a revision 2 read.
CHANGES = ("SetValue", "ModValue", "DamageValue", "RestoreValue", "PlaceAtMe", "Delete", "AddItem", "RemoveItem",
           "RemoveAllItems", "DropObject", "Drop(", "EquipItem", "UnequipItem", "Kill", "SetStage", "Start(", "Stop(",
           "Reset(", "MoveTo", "Disable", "Enable", "SetPropertyValue", "CallFunction", "StartCombat", "StopCombat",
           "Activate", "SetFactionRank", "AddSpell", "RemoveSpell", "DispelSpell", "AddPerk", "RemovePerk", ".Cast(",
           ".Fire(", "SetObjective", "Arm(", "SetAv", "Adopt", "Bring", "Mend", "RewardPlayerXP", "Wait(")


def declarations():
    """function name (casefolded) -> [(type, name)] of every global function of the probe."""
    out = {}
    for m in re.finditer(r"^(?:\w+(?:\[\])? )?Function (\w+)\(([^)]*)\) global", PROBE, re.M):
        out[m.group(1).casefold()] = [tuple(p.split()) for p in m.group(2).split(",") if p.strip()]
    return out


def body(function):
    m = re.search(r"^(?:\w+ )?Function " + function + r"\(.*?^EndFunction", PROBE, re.M | re.S)
    return m.group(0)


class ClosedListTests(unittest.TestCase):
    def test_arity_matches_the_declarations(self):
        d = declarations()
        for name, arity in core.PROBE_ARITY.items():
            if name in CELL_CHECK:
                continue
            self.assertIn(name, d, name)
            params = d[name]
            self.assertEqual(params[0], ("string", "asLog"), name)
            self.assertEqual(len(params) - 1, arity, name)
            self.assertTrue(all(t in ("string", "int") for t, _ in params), name)   # what the console can pass
        for name, arity in NEW.items():
            self.assertEqual(core.PROBE_ARITY[name], arity)

    def test_the_pattern_names_exactly_the_probe_functions(self):
        group = re.search(r"osp_probe\\\.\(\?:(.*?)\)", core.JUMP_PATTERNS["cgf"], re.S).group(1)
        self.assertEqual(set(group.split("|")), set(core.PROBE_ARITY) - CELL_CHECK)

    def test_the_new_calls_pass_with_their_arity_only(self):
        good = [probe_reads.call("Distance", LOG, "r0", ("player", 0), ("Test.esm", 2577)),
                probe_reads.call("Distance", LOG, "r1", ("Test.esm", 2577), ("Other.esp", 9)),
                probe_reads.call("Combat", LOG, "r2", ("player", 0)),
                probe_reads.call("Combat", LOG, "r3", ("slot", 1)),
                probe_reads.call("Combat", LOG, "r4", ("Test.esm", 2577)),
                probe_reads.call("QuestProperty", LOG, "r5", "Test.esm", 2576, "SomeQuestScript", "Count"),
                probe_reads.call("QuestProperty", LOG, "r6", "Test.esm", 2576, "Space:Inner:QF_Name", "Alias_A"),
                probe_reads.call("QuestState", LOG, "r7", "Test.esm", 2576, 10)]
        self.assertEqual(good[0], f'cgf "osp_probe.Distance" "{LOG}" "r0" "player" 0 "Test.esm" 2577')
        self.assertEqual(good[5], f'cgf "osp_probe.QuestProperty" "{LOG}" "r5" "Test.esm" 2576 "-" "-" '
                                  f'"SomeQuestScript" "Count"')
        self.assertEqual(good[6], f'cgf "osp_probe.QuestProperty" "{LOG}" "r6" "Test.esm" 2576 "Space" "Inner" '
                                  f'"QF_Name" "Alias_A"')
        for c in good:
            self.assertEqual(core.validate_command(c), c)
        for c in good:
            head, _, last = c.rpartition(" ")
            for bad in (head, c + " 1", c + ' "x"'):            # one argument fewer or more
                with self.assertRaises(ValueError, msg=bad):
                    core.validate_command(bad)
        for bad in (f'cgf "osp_probe.QuestProperty" "{LOG}" "r5" "Test.esm" 2576 "-" "A:B" "S" "P"',   # no colon
                    f'cgf "osp_probe.Distance" "{LOG}" "r0" "player" 0 "Test.esm" 1.5',
                    f'cgf "osp_probe.Combat" "{LOG}" "r2" player 0',
                    f'cgf "osp_probe.QuestState" "osp_x" "r7" "Test.esm" 2576 10',
                    f'cgf "osp_probe.GetPropertyValue" "{LOG}" "r7" "Count"'):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_command(bad)

    def test_the_helper_refuses_what_the_call_cannot_carry(self):
        for args in (("Distance", ("slot", 1), ("player", 0)),
                     ("QuestProperty", "Test.esm", 1, "A:B:C:Name", "P"),
                     ("QuestProperty", "Test.esm", 1, "Name", "P:Q"),
                     ("QuestProperty", "Test.esm", 1, "Name", ""),
                     ("Combat", ("Test.esm", -1)),
                     ("Ask", "x")):
            with self.assertRaises(ValueError, msg=str(args)):
                probe_reads.call(args[0], LOG, "r0", *args[1:])


class ProbeSourceTests(unittest.TestCase):
    def test_the_new_reads_change_nothing(self):
        for name in ("Distance", "Combat", "QuestProperty", "QuestState", "VarText", "CellIdOf"):
            text = body(name)
            for word in CHANGES:
                self.assertNotIn(word, text, f"{name} calls {word}")

    def test_each_read_writes_its_kind_and_a_none_line(self):
        for name, kind in (("Distance", "distance"), ("Combat", "combat"), ("QuestProperty", "qprop"),
                           ("QuestState", "queststate")):
            text = body(name)
            self.assertIn(f'asTag + " {kind} none"', text, name)
            self.assertIn(f'" {kind} ', text, name)
            self.assertEqual(probe_reads.KINDS[kind], name)

    def test_only_documented_vanilla_natives_are_new(self):
        stubs = {p.stem: p.read_text() for p in (REPO/"papyrus"/"stubs").glob("*.psc")}
        for script, native in (("ObjectReference", "GetDistance"), ("Actor", "IsInCombat"),
                               ("Actor", "GetCombatState"), ("Actor", "GetCombatTarget"),
                               ("ScriptObject", "CastAs"), ("ScriptObject", "GetPropertyValue")):
            lines = stubs[script].splitlines()
            i = next(k for k, l in enumerate(lines) if re.match(r"\S+ Function " + native + r"\(", l))
            self.assertTrue(lines[i].endswith(" native"), native)
            self.assertTrue(lines[i - 1].startswith(";"), native)            # its source, right above it
            self.assertIn(f"falloutck.uesp.net/wiki/{script}_Script", stubs[script], native)

    def test_the_revision_is_written_in_the_probe_and_the_doc(self):
        self.assertGreaterEqual(core.PROBE_REVISION, 2)      # revision 3 is tests/test_experiment_probe_rev3.py's
        self.assertIn("Probe revision 2 (docs/probe-reads.md)", PROBE)
        doc = (REPO/"docs"/"probe-reads.md").read_text()
        self.assertIn("revision 2", doc)
        for name in ("Distance", "Combat", "QuestProperty", "QuestState"):
            self.assertIn(f"`{name}`", doc)


class LogLineTests(unittest.TestCase):
    LOG_TEXT = "\n".join([
        "[12/13/2026 - 01:00:00PM] osp open open 1",
        "[12/13/2026 - 01:00:01PM] osp r0 distance 312.504913 3000 3000",
        "osp r1 distance none",
        "osp R2 combat 20 1 1 -16777210 0",
        "osp r3 combat none",
        "osp r4 combat 4242 0 2 0 0",
        "osp r5 qprop 1 10 1 int 3",
        "osp r6 qprop 0 0 0",
        "osp r7 qprop 1 20 1 form 2577",
        "osp r8 qprop 1 20 1 string two words",
        "osp r9 qprop 1 20 1 bool 1",
        "osp r10 qprop 1 20 1 none",
        "osp r11 qprop 1 20 1 float 0.500000",
        "osp r12 qprop none",
        "osp r13 queststate 1 20 0",
        "osp r14 queststate none",
        "osp r15 qprop 1 20 1 int x",
        "osp r16 combat 20 2 0 0 0", ""])

    def test_lines_parse(self):
        found = analyze_it1.probe_lines(self.LOG_TEXT)
        got = {tag: probe_reads.parse(*lines[0]) for tag, lines in found.items() if tag != "open"}
        self.assertEqual(got["r0"], dict(found=True, distance=312.504913, cell_a=3000, cell_b=3000))
        self.assertEqual(got["r1"], dict(found=False))
        self.assertEqual(got["r2"], dict(found=True, actor=20, in_combat=True, state=1, target=-16777210, dead=False))
        self.assertEqual(got["r4"]["state"], 2)
        self.assertEqual(got["r5"], dict(found=True, running=True, stage=10, script=True, type="int", value=3))
        self.assertEqual(got["r6"], dict(found=True, running=False, stage=0, script=False))
        self.assertEqual((got["r7"]["type"], got["r7"]["value"]), ("form", 2577))
        self.assertEqual(got["r8"]["value"], "two words")
        self.assertIs(got["r9"]["value"], True)
        self.assertEqual((got["r10"]["type"], got["r10"]["value"]), ("none", None))
        self.assertEqual(got["r11"]["value"], 0.5)
        self.assertEqual(got["r12"], dict(found=False))
        self.assertEqual(got["r13"], dict(found=True, running=True, stage=20, stage_done=False))
        self.assertIsNone(got["r15"])       # malformed
        self.assertIsNone(got["r16"])       # IsInCombat is 0 or 1
        self.assertIsNone(probe_reads.parse("stage", ["1"]))   # not a revision 2 or 3 kind

    def test_the_jump_reader_takes_the_new_kinds_too(self):
        import analyze_jump
        found, repeated = analyze_jump.probe_lines(self.LOG_TEXT)
        self.assertEqual(found["r13"], ("queststate", ["1", "20", "0"]))
        self.assertEqual(repeated, 0)


if __name__ == "__main__":
    unittest.main()
