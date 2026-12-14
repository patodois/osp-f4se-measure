#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The confirmation batch registry (tools/batch_registry.py, tools/batches/, docs/batches.md): every declaration is well
formed, the harness and the summary builder derive what each batch used to edit by hand, and the old --cfN-part
spellings still parse."""
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest import mock

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import batch_registry as R  # noqa: E402
import harness_result  # noqa: E402
import run_experiment as harness  # noqa: E402

ROOT = TOOLS.parent
BATCHES = R.batches()


class DiscoveryTests(unittest.TestCase):
    def test_every_file_declares_one_batch_in_number_order(self):
        files = sorted(p.name for p in R.FOLDER.iterdir() if p.suffix == ".py" and p.name != "__init__.py")
        self.assertTrue(all(R.FILE_NAME.fullmatch(f) for f in files), files)
        self.assertEqual(sorted(BATCHES), sorted(f[:-3] for f in files))
        numbers = [b.number for b in BATCHES.values()]
        self.assertEqual(numbers, sorted(numbers))
        self.assertGreaterEqual(len(BATCHES), 9)

    def test_declarations_are_well_formed(self):
        labels = [b.label for b in BATCHES.values()]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertFalse(set(labels) & set(harness.OTHER_EXPERIMENTS))
        for name, b in BATCHES.items():
            with self.subTest(name):
                self.assertEqual(b.name, name)
                self.assertEqual(b.label, name.upper())
                self.assertEqual(len(b.parts), len(set(b.parts)))
                self.assertLessEqual(set(b.probe_parts), set(b.parts))
                self.assertLessEqual(set(b.hits_parts), set(b.probe_parts))
                self.assertTrue(b.plan is not None or b.probe_parts == b.parts)
                self.assertTrue(b.build_result is None or callable(b.build_result))
                for doc in b.docs:
                    self.assertTrue((ROOT / doc).is_file(), doc)
                self.assertTrue((ROOT / b.analysis).is_file(), b.analysis)
                self.assertTrue(b.run_line.startswith("python3 tools/run_experiment.py " + b.label))
                if b.parts:
                    self.assertIn("--part " + b.parts[0], b.run_line)
                self.assertNotIn(chr(0x2014), b.measures + b.run_line + b.part_help + b.private_input)

    def test_design_modules_agree(self):
        for name, b in BATCHES.items():
            with self.subTest(name):
                self.assertEqual(b.design, name + "_design")
                design = R.design_of(b)
                self.assertEqual(tuple(getattr(design, "PARTS", ())), b.parts)
                self.assertTrue((ROOT / design.PREREGISTRATION).is_file())
                self.assertIn(design.PREREGISTRATION, b.docs)

    def test_every_design_and_document_has_a_declaration(self):
        designs = {p.name[:-len("_design.py")] for p in TOOLS.glob("cf*_design.py")}
        self.assertEqual(designs, set(BATCHES))
        docs = {p.stem for p in (ROOT / "docs").glob("cf*.md") if not p.stem.endswith("-preregistration")}
        self.assertEqual(docs, set(BATCHES))

    def test_old_builders_are_reached(self):
        # CF1 to CF9 keep their builders in harness_result.py; a later batch's builder lives in its declaration.
        for name, b in BATCHES.items():
            if b.build_result is None or name == "cf3" or not hasattr(harness_result, "build_" + name):
                continue
            with self.subTest(name), mock.patch.object(harness_result, "build_" + name, return_value="built") as built:
                self.assertEqual(b.build_result(["r1", "r2"], "p", "c", "d"), "built")
                built.assert_called_once_with(["r1", "r2"], "p", "c", "d")


def declaration(**over):
    raw = dict(name="cf1", design="cf1_design", parts=("A", "B"), measures="m", run_line="python3 x")
    raw.update(over)
    return raw


class MalformedTests(unittest.TestCase):
    def refused(self, raw, stem="cf1"):
        with self.assertRaises(R.BatchError):
            R.declare(raw, stem)

    def test_refusals(self):
        R.declare(declaration(), "cf1")
        self.refused(declaration(), "cf2")                       # name is not the file's
        self.refused(declaration(colour="red"))                  # unknown field (a typo)
        raw = declaration(); del raw["measures"]
        self.refused(raw)                                        # a required field missing
        self.refused(declaration(parts=("A", "A")))              # a part twice
        self.refused(declaration(parts=("a",)))                  # not a part name
        self.refused(declaration(parts=["A"]))                   # not a tuple
        self.refused(declaration(hits_parts=("C",)))             # hits outside the probe's parts
        self.refused(declaration(probe_parts=("A",)))            # the common plan needs the probe in every part
        self.refused(declaration(parts=()))                      # one unnamed part needs a plan of its own
        self.refused(declaration(design="no_such_design"))
        self.refused(declaration(level_one=1))
        self.refused(declaration(build_result="build_cf1"))
        self.refused(declaration(measures="two\nlines"))
        self.refused(declaration(docs=("elsewhere/cf1.md",)))
        self.refused(declaration(parts=(), probe_parts=(), plan=lambda *a: None))   # analyze_failed True, no probe log

    def test_defaults(self):
        b = R.declare(declaration(hits_parts=("B",)), "cf1")
        self.assertEqual((b.probe_parts, b.level_one, b.also, b.holds, b.build_result), (("A", "B"), True, True, False, None))
        self.assertEqual(b.docs, ("docs/cf1.md", "docs/cf1-preregistration.md"))
        self.assertIn("part B: with `osp_hits.pex` beside it", b.private_input)

    def test_folder_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            package = Path(tmp) / "scanbatches"
            package.mkdir()
            (package / "__init__.py").write_text("")
            for n in (10, 2, 1):
                (package / ("cf%d.py" % n)).write_text(
                    "BATCH = dict(name='cf%d', design='cf1_design', parts=('A',), measures='m', run_line='r')\n" % n)
            sys.path.insert(0, tmp)
            try:
                self.assertEqual(list(R.scan(package, "scanbatches")), ["cf1", "cf2", "cf10"])
                (package / "cf3x.py").write_text("")
                with self.assertRaises(R.BatchError):
                    R.scan(package, "scanbatches")
            finally:
                sys.path.remove(tmp)
                for key in [k for k in sys.modules if k.startswith("scanbatches")]:
                    del sys.modules[key]


class DerivedTests(unittest.TestCase):
    """What every batch used to add by hand to the shared files, now derived from the declarations."""

    def test_shared_tuples(self):
        probe = {n for n, b in BATCHES.items() if b.probe_parts}
        self.assertLessEqual(probe, set(harness.PROBE_EXPERIMENTS))
        self.assertNotIn("cf3", harness.PROBE_EXPERIMENTS)
        for name in ("cf1", "cf2", "cf4", "cf5", "cf6", "cf7", "cf8", "cf9", "cf10", "cf12", "cf13", "cf15", "cf17", "cf19"):
            self.assertIn(name, harness.PROBE_EXPERIMENTS)
            self.assertIn(name, harness.LEVEL_ONE_EXPERIMENTS)
        self.assertNotIn("cf3", harness.LEVEL_ONE_EXPERIMENTS)
        self.assertEqual({n for n, b in BATCHES.items() if b.holds} & {"cf3", "cf5"}, {"cf3", "cf5"})
        self.assertEqual([n for n, b in BATCHES.items() if b.quick_close], ["cf3"])
        # CF3, CF12 and CF14 have one run (as main's --also help said before the port).
        self.assertEqual({n for n, b in BATCHES.items() if not b.also}, {"cf3", "cf12", "cf14"})
        # The hit counter beside the probe: CF1's and CF4's part B, CF6's part A, CF13's part E, CF14's part A, CF20's
        # part K and CF21's part L (the lock watcher of the probe's revision 3).
        self.assertEqual({n: b.hits_parts for n, b in BATCHES.items() if b.hits_parts},
                         {"cf1": ("B",), "cf4": ("B",), "cf6": ("A",), "cf13": ("E",), "cf14": ("A",), "cf20": ("K", "W"),
                          "cf21": ("L", "T")})

    def test_messages_as_before(self):
        before = ("--probe is for JUMP, AV1, IT1, C1, AL1, DM1, AM1, EF1, PK1, CF1, CF2, CF4, CF5's part A, CF6, CF7, "
                  "CF8, CF9 and TP")
        words = "--probe is for " + R.words(("JUMP", "AV1", "IT1", "C1", "AL1", "DM1", "AM1", "EF1", "PK1")
                        + tuple(w for w in map(R.probe_words, list(BATCHES.values())[:9]) if w) + ("TP",))
        self.assertEqual(words, before)
        holds = ("m1", "it1") + tuple(n for n, b in list(BATCHES.items())[:9] if b.holds)
        self.assertEqual("key holds are " + R.words(n.upper() for n in holds) + " only", "key holds are M1, IT1, CF3 and CF5 only")

    def test_failed_runs(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = Path(tmp)
            plan = dict(experiment=dict(part="B"))
            self.assertFalse(R.analyze_failed(BATCHES["cf9"], plan, run))
            self.assertFalse(R.analyze_failed(BATCHES["cf3"], plan, run))
            self.assertFalse(R.analyze_failed(BATCHES["cf5"], plan, run))
            (run / "plan.json").write_text("{}")
            self.assertTrue(R.analyze_failed(BATCHES["cf3"], plan, run))
            self.assertTrue(R.analyze_failed(BATCHES["cf5"], plan, run))
            self.assertFalse(R.analyze_failed(BATCHES["cf5"], dict(experiment=dict(part="A")), run))
            self.assertFalse(R.analyze_failed(BATCHES["cf9"], plan, run))
            (run / "probe.log").write_text("")
            self.assertTrue(R.analyze_failed(BATCHES["cf9"], plan, run))

    def test_summary_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            runs = [Path(tmp) / "a", Path(tmp) / "b"]
            for run in runs:
                run.mkdir()
                for f, v in (("plan.json", dict(name="cf9")), ("result.json", {}), ("analysis-cf9.json", {}),
                             ("ready.json", {})):
                    (run / f).write_text(json.dumps(v))
            with mock.patch.object(harness_result, "build_cf9", return_value=dict(built=True)) as built:
                self.assertEqual(harness_result._build(runs[0], "Windows", "c", "d", also=[runs[1]]), dict(built=True))
                self.assertEqual(built.call_args[0][0], runs)
            with mock.patch.object(harness_result, "build_cf3", return_value=dict(built=3)) as built:
                for run in runs:
                    (run / "plan.json").write_text(json.dumps(dict(name="cf3")))
                    (run / "analysis-cf3.json").write_text("{}")
                self.assertEqual(harness_result._build(runs[0], "Windows", "c", "d", also=runs[1]), dict(built=3))
                self.assertEqual(built.call_args[0][:5], (runs[0], dict(name="cf3"), {}, {}, {}))
            with mock.patch.dict(harness.BATCHES, {"cf9": R.declare(declaration(name="cf9", design="cf9_design"), "cf9")}):
                for run in runs:
                    (run / "plan.json").write_text(json.dumps(dict(name="cf9")))
                with self.assertRaisesRegex(ValueError, "no publishable summary"):
                    harness_result._build(runs[0], "Windows", "c", "d")

    def test_index(self):
        text = R.index_markdown()
        for b in BATCHES.values():
            self.assertIn("| `" + b.label + "` |", text)
            self.assertIn(b.run_line, text)
        for link in re.findall(r"\]\(([^)]+)\)", text):
            self.assertTrue((ROOT / "docs" / link).is_file(), link)
        harness_md = (ROOT / "docs/harness.md").read_text()
        self.assertIn("[batches.md](batches.md)", harness_md)
        self.assertIn("python3 tools/batch_registry.py", harness_md)
        self.assertFalse(re.search(r"^\| `CF[0-9]+` \|", harness_md, re.M), "a per-batch row in docs/harness.md")
        self.assertTrue((ROOT / "docs/batches.md").is_file())


class CommandLineTests(unittest.TestCase):
    """--part, and each batch's own --cfN-part kept as the same option."""

    def parsed(self, *argv):
        """The arguments main() hands to prepare_plan (stopped there), or the refusal it prints."""
        seen = {}

        def stop(args, **kw):
            seen["args"] = args
            raise ValueError("stopped before the plan")
        with mock.patch.object(harness, "prepare_plan", side_effect=stop), \
             mock.patch("sys.stderr") as err, self.assertRaises(SystemExit):
            harness.main(list(argv) + ["--dry-run"])
        if "args" in seen:
            return seen["args"]
        return "".join(c.args[0] for c in err.write.call_args_list)

    PROBE = str(ROOT / "build/probe/osp_probe.pex")

    def test_old_spellings_parse(self):
        for name, b in BATCHES.items():
            for part in b.parts:
                with self.subTest(name=name, part=part):
                    probe = ["--probe", self.PROBE] if part in b.probe_parts else []
                    old = self.parsed(b.label, "--" + name + "-part", part, *probe)
                    new = self.parsed(b.label, "--part", part, *probe)
                    for args in (old, new):
                        self.assertNotIsInstance(args, str, args)
                        self.assertEqual((args.part, getattr(args, name + "_part")), (part, part))
                        self.assertEqual(R.chosen_part(b, args), part)

    def test_default_part(self):
        args = self.parsed("CF8", "--probe", self.PROBE)
        self.assertEqual((args.part, args.cf8_part), ("AT", "AT"))
        args = self.parsed("CF3")
        self.assertIsNone(args.part)

    def test_refusals(self):
        self.assertIn("--cf9-part is CF9-only", self.parsed("CF8", "--cf9-part", "X", "--probe", self.PROBE))
        self.assertIn("--part is for the confirmation batches", self.parsed("SMOKE", "--part", "A"))
        self.assertIn("CF3 has one part", self.parsed("CF3", "--part", "A"))
        self.assertIn("--part for CF9 is one of O, X", self.parsed("CF9", "--part", "A", "--probe", self.PROBE))
        self.assertIn("name different parts", self.parsed("CF9", "--part", "O", "--cf9-part", "X", "--probe", self.PROBE))
        self.assertIn("CF9 needs --probe", self.parsed("CF9", "--part", "X"))
        self.assertIn("CF5 needs --probe", self.parsed("CF5", "--part", "A"))
        self.assertIn("--probe is for", self.parsed("CF5", "--part", "B", "--probe", self.PROBE))
        self.assertNotIsInstance(self.parsed("CF5", "--part", "B"), str)


class NewBatchTests(unittest.TestCase):
    """A batch the shared files never name runs from its declaration alone: here CF9's design under another number."""

    def test_a_declared_batch_plans_and_parses(self):
        import test_experiment_cf9 as T
        import cf9_design
        b = R.declare(dict(name="cf99", design="cf9_design", parts=("O", "X"), measures="m",
                           run_line="python3 tools/run_experiment.py CF99 --part O"), "cf99")
        raw = json.dumps(T.INPUTS).encode()
        with tempfile.TemporaryDirectory() as tmp, \
             mock.patch.dict(harness.BATCHES, {"cf99": b}), \
             mock.patch.object(harness, "PROBE_EXPERIMENTS", harness.PROBE_EXPERIMENTS + ("cf99",)), \
             mock.patch.object(cf9_design, "INPUTS_SHA256", hashlib.sha256(raw).hexdigest()):
            tmp = Path(tmp)
            prepared = tmp / "prepared"; prepared.mkdir()
            (prepared / "cf99.json").write_bytes(raw)
            pex = tmp / "osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp / "Saves"; saves.mkdir(); (saves / "a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="cf99", prepared=prepared, part="X", probe=pex, documents=tmp,
                             output=tmp / "out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves):
                e = harness.prepare_plan(args)["experiment"]
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("cf99", "X", cf9_design.design_digest()))
            seen = {}

            def stop(args, **kw):
                seen["args"] = args
                raise ValueError("stopped")
            with mock.patch.object(harness, "prepare_plan", side_effect=stop), mock.patch("sys.stderr"), \
                 self.assertRaises(SystemExit):
                harness.main(["CF99", "--cf99-part", "X", "--probe", str(ROOT / "build/probe/osp_probe.pex"), "--dry-run"])
            self.assertEqual(seen["args"].part, "X")


if __name__ == "__main__":
    unittest.main()
