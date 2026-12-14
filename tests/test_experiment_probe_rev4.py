# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 4 (docs/probe-reads.md): Activation, Furniture and SitState (reads), ActivationSet and
KeywordRemove (each changes the game in one named way). Their console calls pass the closed list only with the
declared number of arguments; the reads call no native that changes the game; each change calls only the one it names
and refuses the player; the log lines parse. Synthetic plugin names, form IDs and logs only. Papyrus is not compiled
here (Caprica runs on the bench)."""
from pathlib import Path
import re
import sys
import unittest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/"tools"))
sys.path.insert(0, str(REPO/"tests"))
import analyze_it1
import experiment_core as core
import probe_reads
from test_experiment_probe_reads import CHANGES, body, declarations

LOG = "osp_" + "0123456789abcdef" * 2
PROBE = (REPO/"papyrus"/"osp_probe.psc").read_text()
NEW = {"activation": 3, "activationset": 4, "furniture": 3, "sitstate": 3, "keywordremove": 5}
OWN_CHANGES = (".Lock(", "SetPosition", "SetOpen", "GotoState", "BlockActivation", "RemoveKeyword", "AddKeyword")


class RevisionTests(unittest.TestCase):
    def test_the_revision_is_4_in_the_code_the_probe_and_the_doc(self):
        self.assertEqual(core.PROBE_REVISION, 4)
        self.assertIn("Probe revision 4 (docs/probe-reads.md)", PROBE)
        doc = (REPO/"docs"/"probe-reads.md").read_text()
        self.assertIn("## Revision 4", doc)
        for name in probe_reads.REVISION_4:
            self.assertIn(f"`{name}`", doc)
        self.assertNotIn("\u2014", doc)

    def test_arity_and_declarations(self):
        d = declarations()
        for name, arity in NEW.items():
            self.assertEqual(core.PROBE_ARITY[name], arity, name)
            self.assertEqual(len(d[name]) - 1, arity, name)
        self.assertEqual({f.casefold() for f in probe_reads.REVISION_4}, set(NEW))
        self.assertTrue(set(probe_reads.CHANGES_GAME) >= {"ActivationSet", "KeywordRemove"})


class CallTests(unittest.TestCase):
    GOOD = [("Activation", (("Test.esm", 2577),)), ("Activation", (("player", 0),)),
            ("ActivationSet", (("Test.esm", 2577), 1)), ("ActivationSet", (("Test.esm", 2577), 0)),
            ("Furniture", (("Test.esm", 2577),)), ("SitState", (("player", 0),)), ("SitState", (("Test.esm", 2600),)),
            ("KeywordRemove", (("Test.esm", 2600), ("Test.esm", 9)))]

    def test_good_calls_pass_with_their_arity_only(self):
        for function, args in self.GOOD:
            c = probe_reads.call(function, LOG, "r0", *args)
            self.assertEqual(core.validate_command(c), c)
            head, _, _ = c.rpartition(" ")
            for bad in (head, c + " 1", c + ' "x"'):
                with self.assertRaises(ValueError, msg=bad):
                    core.validate_command(bad)
        self.assertEqual(probe_reads.call("KeywordRemove", LOG, "r1", ("Test.esm", 2600), ("Other.esp", 9)),
                         f'cgf "osp_probe.KeywordRemove" "{LOG}" "r1" "Test.esm" 2600 "Other.esp" 9')

    def test_the_helper_refuses(self):
        for function, args in (("ActivationSet", (("player", 0), 1)), ("ActivationSet", (("Test.esm", 1), 2)),
                               ("KeywordRemove", (("player", 0), ("Test.esm", 9))),
                               ("KeywordRemove", (("Test.esm", 1), ("player", 0))),
                               ("Activation", (("slot", 1),)), ("SitState", (("slot", 1),)),
                               ("Furniture", (("slot", 1),))):
            with self.assertRaises(ValueError, msg=f"{function} {args}"):
                probe_reads.call(function, LOG, "r0", *args)


class ProbeSourceTests(unittest.TestCase):
    def test_the_reads_change_nothing(self):
        for name in ("Activation", "ActivationText", "Furniture", "SitState"):
            text = body(name)
            for word in CHANGES + OWN_CHANGES:
                self.assertNotIn(word, text, f"{name} calls {word}")

    def test_each_change_calls_only_its_own_and_refuses_the_player(self):
        allowed = {"ActivationSet": {"BlockActivation"}, "KeywordRemove": {"RemoveKeyword"}}
        for name, own in allowed.items():
            text = body(name)
            for word in CHANGES + OWN_CHANGES:
                if word not in own:
                    self.assertNotIn(word, text, f"{name} calls {word}")
            for word in own:
                self.assertEqual(text.count(word), 1, name)
            self.assertIn("r == Game.GetPlayer()", text, name)
        self.assertIn("r.BlockActivation(aiBlock != 0, false)", body("ActivationSet"))   # the activate text stays shown

    def test_each_call_writes_its_kind_and_a_none_line(self):
        for name, kind in (("Activation", "activation"), ("ActivationSet", "activationset"),
                           ("Furniture", "furniture"), ("SitState", "sitstate"), ("KeywordRemove", "kwremove")):
            self.assertIn(f'asTag + " {kind} none"', body(name), name)
            self.assertEqual(probe_reads.KINDS[kind], name)

    def test_only_documented_natives_are_new(self):
        stubs = {p.stem: p.read_text() for p in (REPO/"papyrus"/"stubs").glob("*.psc")}
        for script, native in (("ObjectReference", "IsActivationBlocked"), ("ObjectReference", "BlockActivation"),
                               ("ObjectReference", "IsFurnitureInUse"), ("ObjectReference", "RemoveKeyword"),
                               ("Actor", "GetSitState"), ("Actor", "GetFurnitureReference")):
            lines = stubs[script].splitlines()
            i = next(k for k, l in enumerate(lines) if re.match(r"(?:\S+ )?Function " + native + r"\(", l))
            self.assertTrue(lines[i].endswith(" native"), native)
            self.assertTrue(lines[i - 1].startswith(";"), native)
            self.assertNotIn("=", lines[i], native)          # no defaults: the probe passes every argument


class LogLineTests(unittest.TestCase):
    TEXT = "\n".join([
        "[12/14/2026 - 01:00:00PM] osp open open 1",
        "osp r0 activation 5000 0 1",
        "osp r1 activation none",
        "osp r2 activationset 5000 0 1 5000 1 1",
        "osp r3 furniture 5001 1 0 1",
        "osp r4 sitstate 20 0 0",
        "osp r5 sitstate 4242 3 5001",
        "osp r6 kwremove 4242 1 0 1",
        "osp r7 kwremove none",
        "osp r8 activation 5000 2 1",
        "osp r9 furniture 5001 1 0",
        "osp r10 kwremove 4242 1 x 1", ""])

    def test_lines_parse(self):
        found = analyze_it1.probe_lines(self.TEXT)
        got = {tag: probe_reads.parse(*lines[0]) for tag, lines in found.items() if tag != "open"}
        self.assertEqual(got["r0"], dict(found=True, id=5000, blocked=False, loaded=True))
        self.assertEqual(got["r1"], dict(found=False))
        self.assertEqual((got["r2"]["before"]["blocked"], got["r2"]["after"]["blocked"]), (False, True))
        self.assertEqual(got["r3"], dict(found=True, id=5001, in_use=True, in_use_unreserved=False, loaded=True))
        self.assertEqual(got["r4"], dict(found=True, actor=20, state=0, furniture=0))
        self.assertEqual(got["r5"]["furniture"], 5001)
        self.assertEqual(got["r6"], dict(found=True, id=4242, before=True, after=False, base=True))
        self.assertEqual(got["r7"], dict(found=False))
        self.assertIsNone(got["r8"])            # IsActivationBlocked is 0 or 1
        self.assertIsNone(got["r9"])            # four words
        self.assertIsNone(got["r10"])


if __name__ == "__main__":
    unittest.main()
