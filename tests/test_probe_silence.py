# SPDX-License-Identifier: MIT OR Apache-2.0
"""The harness's probe silence guard (tools/run_experiment.py, MARK_GRACE_SECONDS): before each batch, the marks of
probe batches sent two or more batches earlier must be in the probe's user log, or the run stops at once."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import run_experiment as harness

LOG = "osp_0123456789abcdef0123456789abcdef"


def mark(tag): return 'cgf "osp_probe.Mark" "%s" "%s"' % (LOG, tag)


def line(text): return "[12/13/2026 - 03:25:58PM] osp " + text + "\n"


class Clock:
    def __init__(self): self.now, self.sleeps = 0.0, []
    def __call__(self): return self.now
    def sleep(self, s): self.sleeps.append(s); self.now += s


class GuardTests(unittest.TestCase):
    def test_marks_are_read_from_the_probe_calls_only(self):
        commands = ['cgf "osp_probe.Ask" "%s" "k1" 1' % LOG, mark("m1"), "player.placeatme 0001 1",
                    'cgf "osp_hits.Mark" "%s" "x"' % LOG, mark("M2")]
        self.assertEqual(harness.batch_marks(commands), ["m1", "M2"])
        self.assertEqual(harness.batch_marks(["qqq", "setav health 5"]), [])

    def test_the_last_batch_is_not_due_yet(self):
        self.assertEqual(harness.marks_due([]), [])
        self.assertEqual(harness.marks_due([["m1"]]), [])
        self.assertEqual(harness.marks_due([["m1"], ["m2", "m3"], ["m4"]]), ["m1", "m2", "m3"])

    def test_missing_marks_need_the_answer_line(self):
        text = line("k1 ask 1 0") + line("m1 mark 1") + line("M3 mark 1") + line("m10 mark 1")
        self.assertEqual(harness.missing_marks(text, ["m1", "m2", "m3", "m1"]), ["m2"])
        self.assertEqual(harness.missing_marks("", ["m1"]), ["m1"])
        # A tag written in another line's text is not an answer.
        self.assertEqual(harness.missing_marks(line("k2 note m4 mark 1x"), ["m4"]), ["m4"])

    def test_wait_reads_until_the_grace_then_gives_the_missing(self):
        with tempfile.TemporaryDirectory() as d:
            log = Path(d)/(LOG + ".0.log")
            clock = Clock()
            self.assertEqual(harness.await_marks(log, ["m1"], grace=5, clock=clock, sleep=clock.sleep), ["m1"])
            self.assertEqual(clock.sleeps, [1] * 5)
            log.write_text(line("m1 mark 1"))
            clock = Clock()
            self.assertEqual(harness.await_marks(log, ["m1"], grace=5, clock=clock, sleep=clock.sleep), [])
            self.assertEqual(clock.sleeps, [])

            class Late(Clock):
                def sleep(self, s):
                    super().sleep(s)
                    if self.now >= 3: log.write_text(line("m1 mark 1") + line("m2 mark 1"))
            clock = Late()
            self.assertEqual(harness.await_marks(log, ["m1", "m2"], grace=30, clock=clock, sleep=clock.sleep), [])
            self.assertEqual(clock.sleeps, [1, 1, 1])

    def test_the_guard_is_in_the_common_step_loop_before_every_batch(self):
        source = (Path(__file__).resolve().parents[1]/"tools"/"run_experiment.py").read_text()
        loop = source[source.index("for i,step in enumerate(steps):"):]
        guard = loop.index("missing=await_marks(probe_user_log,due)")
        self.assertLess(guard, loop.index('console.execute("bat "+plan["batch"]+"_s"+str(i))\n                log("batch"'))
        self.assertLess(loop.index("if \"wait_ms\" in step:"), guard)
        self.assertIn('raise RuntimeError("probe silent: mark "', loop)


if __name__ == "__main__":
    unittest.main()
