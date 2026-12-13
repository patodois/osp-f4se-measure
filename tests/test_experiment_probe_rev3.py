# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 3 (docs/probe-reads.md): HasEffect, LockState, Angle, ScriptState, LockWatch, LockSet, MoveRef
and Fall, our second script's lock watcher, and the two closed-list changes (`removeitem`; `getiscurrentweather` in the
`set` pattern). Their console calls pass the closed list only with the declared number of arguments; the four reads
and the registration call no native that changes the game; the three changes call only the one they name; the log
lines parse. Synthetic plugin names, form IDs and logs only. Papyrus is not compiled here (Caprica runs on the bench)."""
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
HITS = (REPO/"papyrus"/"osp_hits.psc").read_text()
NEW = {"haseffect": 5, "lockstate": 3, "angle": 3, "scriptstate": 7, "lockwatch": 3, "lockset": 4, "moveref": 6,
       "fall": 4}


class RevisionTests(unittest.TestCase):
    def test_the_revision_is_3_in_the_code_the_probe_and_the_doc(self):
        self.assertEqual(core.PROBE_REVISION, 3)
        self.assertIn("Probe revision 3 (docs/probe-reads.md)", PROBE)
        doc = (REPO/"docs"/"probe-reads.md").read_text()
        self.assertIn("## Revision 3", doc)
        for name in probe_reads.REVISION_3:
            self.assertIn(f"`{name}`", doc)
        self.assertNotIn("—", doc)

    def test_arity_and_declarations(self):
        d = declarations()
        for name, arity in NEW.items():
            self.assertEqual(core.PROBE_ARITY[name], arity, name)
            self.assertEqual(len(d[name]) - 1, arity, name)
        self.assertEqual({f.casefold() for f in probe_reads.REVISION_3}, set(NEW))


class CallTests(unittest.TestCase):
    GOOD = [("HasEffect", (("Test.esm", 2577), ("Test.esm", 9))), ("HasEffect", (("player", 0), ("Other.esp", 9))),
            ("LockState", (("Test.esm", 2577),)), ("Angle", (("player", 0),)), ("Angle", (("Test.esm", 2577),)),
            ("ScriptState", ("Test.esm", 2576, -1, "SomeScript")), ("ScriptState", ("Test.esm", 2576, 3, "A:B:Name")),
            ("LockWatch", (("Test.esm", 2577),)), ("LockSet", (("Test.esm", 2577), 0)),
            ("LockSet", (("Test.esm", 2577), 1)), ("MoveRef", (("Test.esm", 2577), ("Test.esm", 2578), 1)),
            ("MoveRef", (("Test.esm", 2577), ("player", 0), 0)), ("Fall", (256, 40, 50)), ("Fall", (1, 1, 10))]

    def test_good_calls_pass_with_their_arity_only(self):
        for function, args in self.GOOD:
            c = probe_reads.call(function, LOG, "r0", *args)
            self.assertEqual(core.validate_command(c), c)
            head, _, _ = c.rpartition(" ")
            for bad in (head, c + " 1", c + ' "x"'):
                with self.assertRaises(ValueError, msg=bad):
                    core.validate_command(bad)
        self.assertEqual(probe_reads.call("ScriptState", LOG, "r1", "Test.esm", 2576, 3, "A:B:Name"),
                         f'cgf "osp_probe.ScriptState" "{LOG}" "r1" "Test.esm" 2576 3 "A" "B" "Name"')
        self.assertEqual(probe_reads.call("Fall", LOG, "r2", 256, 40, 50), f'cgf "osp_probe.Fall" "{LOG}" "r2" 256 40 50')

    def test_the_helper_refuses(self):
        for function, args in (("LockSet", (("player", 0), 1)), ("LockSet", (("Test.esm", 1), 2)),
                               ("MoveRef", (("player", 0), ("Test.esm", 1), 1)),
                               ("MoveRef", (("Test.esm", 1), ("slot", 1), 1)), ("HasEffect", (("slot", 1), ("T", 1))),
                               ("HasEffect", (("Test.esm", 1), ("player", 0))), ("Angle", (("slot", 1),)),
                               ("ScriptState", ("Test.esm", 1, -2, "S")), ("ScriptState", ("Test.esm", 1, 0, "A:B:C:D")),
                               ("Fall", (0, 40, 50)), ("Fall", (513, 40, 50)), ("Fall", (256, 61, 50)),
                               ("Fall", (256, 40, 9)), ("Fall", (256, 40, 1001)), ("Watch", (1,))):
            with self.assertRaises(ValueError, msg=f"{function} {args}"):
                probe_reads.call(function, LOG, "r0", *args)


class ListChangeTests(unittest.TestCase):
    def test_removeitem(self):
        for c in ("player.removeitem 0000f805 3", "0001a2b3.removeitem 0000f805 99999", "Player.RemoveItem 0000F805 1"):
            self.assertEqual(core.validate_command(c), c)
        for c in ("player.removeitem 0000f805 0", "player.removeitem 0000f805 100000", "player.removeitem 0000f805 3 1",
                  "removeitem 0000f805 3", "player.removeitem f805 3", "player.removeitem caps001 3",
                  "0001a2b3.removeitem 0000f805 -1", "player.removeitem 0000f805 3; qqq"):
            with self.assertRaises(ValueError, msg=c):
                core.validate_command(c)

    def test_getiscurrentweather_in_set_only_without_a_prefix(self):
        for c in ("set ospgtest to getiscurrentweather 0001f00d", "getiscurrentweather 0001f00d"):
            self.assertEqual(core.validate_command(c), c)
        for c in ("set ospgtest to player.getiscurrentweather 0001f00d",
                  "set ospgtest to 0001a2b3.getiscurrentweather 0001f00d",
                  "set ospgtest to getiscurrentweather skyclear", "set ospgtest to getiscurrentweather 0001f00d 1",
                  "set ospgtest to fw 0001f00d"):
            with self.assertRaises(ValueError, msg=c):
                core.validate_command(c)

    def test_the_earlier_set_shapes_are_unchanged(self):
        for c in ("set ospgtest to getstagedone 0001f00d 10", "set ospgtest to player.getstage 0001f00d",
                  "set ospgtest to getquestrunning 0001f00d"):
            self.assertEqual(core.validate_command(c), c)


class ProbeSourceTests(unittest.TestCase):
    def test_the_reads_and_the_registration_change_nothing(self):
        for name in ("HasEffect", "LockState", "LockText", "Angle", "PoseText", "ScriptState", "LockWatch"):
            text = body(name)
            for word in CHANGES:
                self.assertNotIn(word, text, f"{name} calls {word}")
            for word in (".Lock(", "SetPosition", "SetOpen", "GotoState"):
                self.assertNotIn(word, text, f"{name} calls {word}")

    def test_each_change_calls_only_its_own(self):
        allowed = {"LockSet": {".Lock("}, "MoveRef": {"MoveTo", "Wait("}, "Fall": {"SetPosition", "Wait("}}
        for name, own in allowed.items():
            text = body(name)
            for word in list(CHANGES) + [".Lock(", "SetPosition", "SetOpen", "GotoState"]:
                if word not in own:
                    self.assertNotIn(word, text, f"{name} calls {word}")
            for word in own:
                self.assertIn(word, text, name)
        for name in ("LockSet", "MoveRef"):
            self.assertIn("Game.GetPlayer()", body(name))            # the player is refused as the reference changed

    def test_each_call_writes_its_kind_and_a_none_line(self):
        for name, kind in (("HasEffect", "haseffect"), ("LockState", "lockstate"), ("Angle", "angle"),
                           ("ScriptState", "sstate"), ("LockWatch", "lockwatch"), ("LockSet", "lockset"),
                           ("MoveRef", "moveref"), ("Fall", "fall")):
            text = body(name)
            self.assertIn(f'asTag + " {kind} none"', text, name)
            self.assertEqual(probe_reads.KINDS[kind], name)

    def test_fall_limits_match_the_helper(self):
        text = body("Fall")
        for name, (low, high) in probe_reads.FALL_LIMITS.items():
            arg = dict(height="aiHeight", samples="aiSamples", ms="aiMs")[name]
            self.assertIn(f"{arg} < {low} || {arg} > {high}", text)
        # sample 0: the height read once at once after the raise, before any wait (CF20 part K's first Linux run)
        raise_at = text.index("SetPosition(")
        self.assertLess(raise_at, text.index("p.GetPositionZ()", raise_at))
        self.assertLess(text.index("p.GetPositionZ()", raise_at), text.index("Wait(step)"))
        self.assertIn("(aiSamples + 1)", text)

    def test_the_lock_watcher_in_the_second_script(self):
        self.assertIn('RegisterForRemoteEvent(akRef, "OnLockStateChanged")', HITS)
        self.assertIn("Event ObjectReference.OnLockStateChanged(ObjectReference akSender)", HITS)
        m = re.search(r"Event ObjectReference\.OnLockStateChanged.*?EndEvent", HITS, re.S).group(0)
        for word in CHANGES + (".Lock(", "SetPosition"):
            self.assertNotIn(word, m)
        self.assertIn('"ev lock "', m)

    def test_only_documented_natives_are_new(self):
        stubs = {p.stem: p.read_text() for p in (REPO/"papyrus"/"stubs").glob("*.psc")}
        for script, kind, native in (("ObjectReference", "Function", "IsLocked"),
                                     ("ObjectReference", "Function", "GetLockLevel"),
                                     ("ObjectReference", "Function", "GetOpenState"),
                                     ("ObjectReference", "Function", "GetScale"),
                                     ("ObjectReference", "Function", "Lock"),
                                     ("ObjectReference", "Function", "SetPosition"),
                                     ("ObjectReference", "Event", "OnLockStateChanged"),
                                     ("ScriptObject", "Function", "GetState"), ("Actor", "Function", "HasMagicEffect")):
            lines = stubs[script].splitlines()
            i = next(k for k, l in enumerate(lines) if re.match(r"(?:\S+ )?" + kind + " " + native + r"\(", l))
            self.assertTrue(lines[i].endswith(" native"), native)
            self.assertTrue(lines[i - 1].startswith(";"), native)


class LogLineTests(unittest.TestCase):
    TEXT = "\n".join([
        "[12/14/2026 - 01:00:00PM] osp open open 1",
        "osp r0 haseffect 4242 1 0 1",
        "osp r1 haseffect none",
        "osp r2 lockstate 5000 1 50 3 1",
        "osp r3 angle 20 3000 10.5 -20.25 300.0 0.0 0.0 271.5 1.0",
        "osp r4 sstate 1 Waiting",
        "osp r5 sstate 1",
        "osp r6 sstate 0",
        "osp r7 lockwatch 5000 1 50 3 1 1",
        "osp r8 lockset 5000 1 50 3 1 5000 0 50 3 1",
        "osp r9 moveref " + " ".join(["5000 3000 1 2 3 0 0 90 1"] * 3) + " 0",
        "osp r10 fall 10 20 300 256 100.5 3 100.6 556 100.7 540.2 100.8 511.9",
        "osp r11 fall 10 20 300 256 100.5 3 100.6 556",
        "osp r12 haseffect 4242 2 0 1",
        "osp r13 sstate 1 two words",
        "osp ev lock 1 12.5 5000 0 50",
        "osp ev lock 2 x 5000 0 50",
        "osp ev hit 3 13.0 0 1 4242 0 0 0 0 0 0 100 0", ""])

    def test_lines_parse(self):
        found = analyze_it1.probe_lines(self.TEXT)
        got = {tag: probe_reads.parse(*lines[0]) for tag, lines in found.items() if tag not in ("open", "ev")}
        self.assertEqual(got["r0"], dict(found=True, actor=4242, has=True, dead=False, loaded=True))
        self.assertEqual(got["r1"], dict(found=False))
        self.assertEqual(got["r2"], dict(found=True, id=5000, locked=True, level=50, open=3, loaded=True))
        self.assertEqual((got["r3"]["az"], got["r3"]["cell"], got["r3"]["scale"]), (271.5, 3000, 1.0))
        self.assertEqual(got["r4"], dict(found=True, script=True, state="Waiting"))
        self.assertEqual(got["r5"], dict(found=True, script=True, state=""))
        self.assertEqual(got["r6"], dict(found=True, script=False))
        self.assertTrue(got["r7"]["registered"])
        self.assertEqual((got["r8"]["before"]["locked"], got["r8"]["after"]["locked"]), (True, False))
        self.assertEqual((got["r9"]["later"]["az"], got["r9"]["match"]), (90.0, False))
        self.assertEqual(got["r10"]["samples"][2], (100.8, 511.9))
        self.assertEqual(got["r10"]["t0"], 100.5)
        self.assertIsNone(got["r11"])           # fewer samples than announced
        self.assertIsNone(got["r12"])           # HasMagicEffect is 0 or 1
        self.assertIsNone(got["r13"])           # a state name is one word

    def test_lock_events(self):
        self.assertEqual(probe_reads.lock_events(self.TEXT),
                         [dict(seq=1, t=12.5, ref=5000, locked=False, level=50)])


if __name__ == "__main__":
    unittest.main()
