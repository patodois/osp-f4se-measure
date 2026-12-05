# SPDX-License-Identifier: MIT OR Apache-2.0
"""IT1 (docs/it1.md): the design's commands and their closed patterns, the
private input's checks and the plan. Synthetic records only."""
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import it1_design
import run_experiment as harness

LOG = "osp_" + "0123456789abcdef" * 2


def item(i, weight=1.0, value=1, **more):
    return dict(id=0x300 + i, type="MISC", weight=weight, value=value, **more)


def entry(level, role, count=1, b10=0, kind="item"):
    return {"level": level, "count": count, "b10": b10, kind: role}


def lst(i, entries, lvld=0, lvlm=0, lvlf=0, lvlg=None, lvsg=(), llkc=0, onam=0):
    return dict(id=0x400 + i, lvld=lvld, lvlm=lvlm, lvlf=lvlf, lvlg=lvlg, llkc=llkc, lvsg=list(lvsg), onam=onam,
                entries=entries)


INPUTS = dict(
    plugin="test.esm",
    items={f"i{n:02d}": item(n) for n in range(12)},
    lists=dict(
        l00=lst(0, [entry(1, "i00")]),
        l01=lst(1, [entry(1, "i01"), entry(1, "i02"), entry(1, "i03")]),
        l02=lst(2, [entry(1, "i01"), entry(4, "i02"), entry(9, "i03")], lvlf=0),
        l03=lst(3, [entry(1, "i04", b10=60), entry(1, "i05", count=2)], lvlf=4, lvld=20,
                lvlg=dict(id=0x501, record_value=50.0)),
        l04=lst(4, [entry(1, "l01", kind="list"), entry(1, "i06")], lvlf=4, lvlm=1, lvsg=[dict(id=0x502, record_value=10.0)]),
    ),
    cases=[dict(role="single", list="l00", count=1, tests="one"), dict(role="choice", list="l01", count=3, tests="c"),
           dict(role="levels", list="l02", count=1, tests="lv"), dict(role="chance", list="l03", count=1, tests="ch"),
           dict(role="nested", list="l04", count=1, tests="n")],
    spawns=[dict(case="choice", container=0x601)],
    holder=0x602,
    start=dict(player=dict(cnto=[], outfit=[dict(item="i07")], templated=False),
               holders=dict(actor_untemplated=dict(id=0x701, kind="actor", templated=False, cnto=[dict(item="i08", count=2)],
                                                   outfit=[dict(item="i07")], template_flags=0, template=None),
                            actor_templated_a=dict(id=0x702, kind="actor", templated=True, cnto=[], outfit=[dict(item="i07")],
                                                   template_flags=129, template=dict(cnto=[], outfit=[dict(item="i09")])),
                            actor_templated_b=dict(id=0x703, kind="actor", templated=True, cnto=[], outfit=[dict(item="i07")],
                                                   template_flags=129, template=dict(cnto=[], outfit=[dict(item="i10")])),
                            container_fixed_a=dict(id=0x704, kind="container", templated=False,
                                                   cnto=[dict(item="i08", count=5)], outfit=[]),
                            container_fixed_b=dict(id=0x705, kind="container", templated=False,
                                                   cnto=[dict(item="i09", count=1)], outfit=[]),
                            container_lists=dict(id=0x706, kind="container", templated=False,
                                                 cnto=[dict(list="l01", count=1), dict(item="i10", count=1)], outfit=[]))),
    natives=dict(holder=0x602, misc="i00", armour_a="i01", armour_b="i02", armour_unheld="i03", weapon_a="i04",
                 weapon_b="i05"),
    encumbrance=dict(fill="i11"),
    actor_values=dict(carry_weight=dict(id=0x123)),
    save_place=dict(zone_min_level=1, zone_max_level=5))


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in it1_design.PARTS:
            steps, reads = it1_design.steps(part, INPUTS, LOG)
            for s in steps:  # parse_sequence validated them; the scene steps' commands too
                for c in s.get("commands", []):
                    core.validate_command(c)
            tags = [r["tag"] for r in reads]
            self.assertEqual(len(tags), len(set(tags)))
            calls = [c for s in steps for c in s.get("commands", []) if c.startswith("cgf ")]
            marks = sum(c.split('"')[1].endswith("Mark") for c in calls)
            self.assertEqual(len(calls), len(reads) + 1 + marks)
            snaps = [s["tag"] for s in steps if "tag" in s]
            self.assertEqual(len(snaps), len(set(snaps)))
            self.assertTrue(steps[-1].get("quit"))
            self.assertTrue(all(s["wait_ms"] <= 60000 for s in steps if "wait_ms" in s))
            # A call that changes the game is alone in its batch (with its mark).
            for s in steps:
                changers = [c for c in s.get("commands", [])
                            if re.search(r'"osp_probe\.(Draws|Spawns|Natives|FillTo)"', c)]
                if changers:
                    self.assertEqual(len([c for c in s["commands"] if '"osp_probe.Mark"' not in c]), 1)

    def test_parts(self):
        steps, reads = it1_design.steps("A", INPUTS, LOG)
        draws = [r for r in reads if r["question"] == "draws"]
        self.assertEqual([r["case"] for r in draws], [c["role"] for c in INPUTS["cases"]])
        self.assertTrue(all(r["draws"] == it1_design.DRAWS for r in draws))
        self.assertEqual([r["holder"] for r in reads if r["question"] == "start" and "holder" in r],
                         ["player"] + list(it1_design.HOLDERS))
        self.assertEqual(sorted(r["id"] for r in reads if r["question"] == "globals"), [0x501, 0x502])
        self.assertEqual(sum(r["question"] == "spawns" for r in reads), 1)
        self.assertFalse(any("hold" in s or "scene" in s for s in steps))
        # 200 draws wait 55 s: one wait step.
        steps, reads = it1_design.steps("B", INPUTS, LOG)
        self.assertEqual(it1_design.level_cases(INPUTS), ["levels"])
        self.assertEqual([r["level"] for r in reads if r["question"] == "level"], list(it1_design.LEVELS_B))
        self.assertEqual([c for s in steps for c in s.get("commands", []) if "setlevel" in c],
                         [f"player.setlevel {n}" for n in it1_design.LEVELS_B])
        self.assertEqual(it1_design.scene_count(steps), 3 * (12 + 1))
        holds = [s for s in steps if "hold" in s]
        self.assertEqual(len(holds), 36)
        self.assertEqual({h["seconds"] for h in holds}, set(it1_design.DURATIONS))
        self.assertEqual([r["offset"] for r in reads if r["question"] == "encumbrance"], [-1, 0, 1])
        natives = next(c for s in steps for c in s.get("commands", []) if '"osp_probe.Natives"' in c)
        self.assertEqual(natives, f'cgf "osp_probe.Natives" "{LOG}" "k0" "test.esm" {0x602} {0x300} {0x301} {0x302} '
                                  f'{0x303} {0x304} {0x305}')
        # Every segment is before-dumped, held, and the state ends with a dump.
        names = [s.get("scene") or s.get("name") for s in steps if "scene" in s or "hold" in s]
        self.assertEqual(names[:3], ["e0s00_before", "e0s00", "e0s01_before"])
        self.assertIn("e2_end", names)
        self.assertEqual(len(it1_design.movement_design()["segments"]), 36)
        steps, reads = it1_design.steps("P", INPUTS, LOG)
        self.assertTrue(all(r["draws"] == it1_design.PILOT_DRAWS for r in reads if r["question"] in ("draws", "spawns")))
        self.assertEqual([r["offset"] for r in reads if r["question"] == "encumbrance"], [1])
        self.assertEqual(len(it1_design.design_digest()), 64)

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS)); bad["natives"]["misc"] = "nothing"
        with self.assertRaisesRegex(ValueError, "natives misc"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["lists"]["l01"]["entries"][0]["item"] = "i99"
        with self.assertRaisesRegex(ValueError, "neither"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); bad["cases"][0]["count"] = 0
        with self.assertRaisesRegex(ValueError, "count"):
            it1_design.steps("A", bad, LOG)
        bad = json.loads(json.dumps(INPUTS)); del bad["start"]["holders"]["container_lists"]
        with self.assertRaisesRegex(ValueError, "container_lists"):
            it1_design.steps("P", bad, LOG)
        with self.assertRaises(ValueError):
            it1_design.steps("C", INPUTS, LOG)
        # The closed pattern takes the new functions and their argument counts only.
        core.validate_command(f'cgf "osp_probe.Draws" "{LOG}" "k1" "test.esm" 1 2 3 200')
        core.validate_command(f'cgf "osp_probe.FillTo" "{LOG}" "k1" "test.esm" 1 291 -1')
        core.validate_command(f'cgf "osp_probe.Natives" "{LOG}" "k1" "test.esm" 1 2 3 4 5 6 7')
        for bad_call in (f'cgf "osp_probe.Draws" "{LOG}" "k1" "test.esm" 1 2 3',
                         f'cgf "osp_probe.Natives" "{LOG}" "k1" "test.esm" 1 2 3 4 5 6 7 8',
                         f'cgf "osp_probe.Inventory" "{LOG}" "k1" "player"',
                         f'cgf "osp_probe.Drop" "{LOG}" "k1" "player" 0'):
            with self.assertRaises(ValueError):
                core.validate_command(bad_call)


class PlanTests(unittest.TestCase):
    def plan(self, part, windows):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp/"prepared"; prepared.mkdir()
            (prepared/"it1.json").write_text(json.dumps(INPUTS))
            pex = tmp/"osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp/"Saves"; saves.mkdir(); (saves/"a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="it1", prepared=prepared, it1_part=part, probe=pex, documents=tmp,
                             output=tmp/"out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", windows), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                return harness.prepare_plan(args)

    def test_plan(self):
        plan = self.plan("A", True)
        e = plan["experiment"]
        self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("it1", "A", it1_design.design_digest()))
        self.assertEqual(e["probe"]["log"], "osp_" + plan["token"])
        self.assertIsNone(e["movement"])
        plan = self.plan("B", True)
        self.assertEqual(plan["experiment"]["scene_count"], 39)
        self.assertEqual(len(plan["experiment"]["movement"]["segments"]), 36)
        with self.assertRaisesRegex(ValueError, "native Windows"):
            self.plan("B", False)
        self.assertIn("it1", harness.PROBE_EXPERIMENTS)

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--it1-part", "B", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["IT1", "--dry-run"])  # no --probe


if __name__ == "__main__":
    unittest.main()
