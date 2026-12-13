# SPDX-License-Identifier: MIT OR Apache-2.0
"""The closed list's read-only condition shapes inside `set GLOBAL to (...)`: EX1 design 6's four (item count, quest
running, current stage, stage done) and the distance to one reference by its form ID. Anything that writes, takes an
editor ID where a form ID is required, or adds words is refused."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import experiment_core as core  # noqa: E402


class SetReadTests(unittest.TestCase):
    def test_the_read_shapes_are_accepted(self):
        for ok in ("set gscratch to player.getitemcount 0001eed7", "set gscratch to 0012abcd.getitemcount 0001eed7",
                   "set gscratch to getquestrunning 0001ed62", "set gscratch to player.getquestrunning 0001ed62",
                   "set gscratch to getstage 0001ed62", "set gscratch to player.getstage 0001ed62",
                   "set gscratch to getstagedone 0001ed62 10", "set gscratch to player.getdistance 0012abcd",
                   "set gscratch to 0012abcd.getdistance 0012abce", "set gscratch to getdistance 0012abcd",
                   "set gscratch to player.getisid 00000007", "set gscratch to 5"):
            self.assertEqual(core.validate_command(ok), ok)

    def test_everything_else_is_refused(self):
        for bad in ("set gscratch to getstage mq101", "set gscratch to getquestrunning mq101",
                    "set gscratch to getstagedone 0001ed62", "set gscratch to getstagedone 0001ed62 10 1",
                    "set gscratch to 0012abcd.getstagedone 0001ed62 10", "set gscratch to 0012abcd.getstage 0001ed62",
                    "set gscratch to 0012abcd.getquestrunning 0001ed62", "set gscratch to getstagedone 0001ed62 123456",
                    "set gscratch to player.getitemcount caps001", "set gscratch to player.getitemcount 0001eed7 5",
                    "set gscratch to player.getdistance someref", "set gscratch to player.getdistance 0012abcd 1",
                    "set gscratch to player.getdistance", "set gscratch to getstage 0001ed62 + 1",
                    "set gscratch to player.additem 0001eed7 1", "set gscratch to player.setav strength 10",
                    "set gscratch to player.getitemcount", "set gscratch to setstage 0001ed62 10",
                    "set gscratch to getstage 0001ed62\nsetstage 0001ed62 10",
                    "set gscratch to getstage 0001ed62; setstage 0001ed62 10",
                    "set 1scratch to getstage 0001ed62", "set gscratch to getdistance 0012abc"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_command(bad)

    def test_the_item_count_stays_inside_set(self):
        # The bare console verb is not on the list: the count is read only into a global.
        with self.assertRaises(ValueError):
            core.validate_command("player.getitemcount 0001eed7")

if __name__ == "__main__":
    unittest.main()
