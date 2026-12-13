# Confirmation batches: one file a batch

Original code is MIT OR Apache-2.0. A confirmation batch (CF1, CF2, ...) predicts
pending rules before the run, at points no earlier run read, and judges them by
decision rules fixed in a pre-registration ([harness.md](harness.md)). Until
CF9 every batch also edited the same lines of three shared files: the
experiment tuples, the plan block, the `--cfN-part` option and its guard, the
`--probe` check and its message and the docstring of `tools/run_experiment.py`;
the builder's dispatch and the `--also` tuple of `tools/harness_result.py`;
the table row and run line of `docs/harness.md`. Batches drafted side by side
then conflicted on every merge.

Now each batch declares itself in a file of its own, `tools/batches/cfN.py`, and
`tools/batch_registry.py` finds the declarations by listing that folder (in
number order: CF9 before CF10). The harness and the summary builder derive
from the declarations everything a batch used to add by hand. **A new batch
adds files only.**

## What a batch is made of

All new files, named after the batch:

| File | What it holds |
| --- | --- |
| `tools/cfN_design.py` | `VERSION`, `PARTS`, `PREREGISTRATION`, `PREREGISTRATION_SHA256`, `INPUTS_SHA256`, `design_digest()`, `steps(part, inputs, log)` returning the steps and the reads |
| `tools/analyze_cfN.py` | the analysis the harness runs after the run (`analysis-cfN.json`) |
| `tools/batches/cfN.py` | the declaration: a module-level dict `BATCH` (below) |
| `tests/test_experiment_cfN.py` | the batch's tests (found by `tests/run_experiment_tests.py`) |
| `docs/cfN.md`, `docs/cfN-preregistration.md` | the design and the decision rules |

## The declaration

`BATCH = dict(...)` with these fields (`tools/batch_registry.py`, `FIELDS`, is
the reference; an unknown field is refused, so a typo fails the tests):

| Field | Default | Meaning |
| --- | --- | --- |
| `name` | required | `"cfN"`, the file's own name |
| `design` | required | the design module, `"cfN_design"`; imported only when a plan is prepared |
| `parts` | required | the parts, one launch each, the first the default; `()` for one unnamed part (then `plan` is required) |
| `part_help` | empty | one line on the parts, shown by `--help` |
| `probe_parts` | every part | parts that read through the probe (`--probe FILE` under `build/`) |
| `hits_parts` | none | parts that also need `osp_hits.pex` beside the probe |
| `level_one` | `True` | the ready snapshot must show a level-1 player |
| `holds`, `scenes`, `caps_toggle`, `quick_close` | `False` | the plan holds movement keys, takes node dumps, taps Caps Lock (put back after the run), closes the console without the pause after its key; native Windows only |
| `analyze_failed` | `True` | a failed run is analysed and reported, never judged: `True` when its probe log is there, `False` never, or a function `(plan, run)` |
| `also` | `True` | the summary builds from several runs, one per part (`--also`) |
| `plan` | the common plan | a function `(batch, args, context)` returning `(experiment, steps, sequence)`, for a batch whose plan is not the common shape (CF3, CF5) |
| `build_result` | none | the summary: a function `(runs, platform, harness_commit, date)`, `runs[0]` the run given, then the `--also` runs; without it `harness_result.py build` refuses the batch |
| `measures`, `private_input`, `platforms` | required, derived, `Windows` | the batch's row of the experiment table |
| `docs` | `docs/cfN.md` and `docs/cfN-preregistration.md` | the batch's own documents |
| `run_line` | required | the command line that runs it, with `--part` |

The common plan (`standard_plan`) is CF1's to CF9's shape: the
pre-registration's and the private input's SHA-256 checked against the design's
pins before anything is launched, the design's steps for the part, the probe,
and the hit counter where `hits_parts` says. A batch of that shape needs no
`plan`:

```python
import json


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    ...  # what build_cfN did


BATCH = dict(
    name="cfN",
    design="cfN_design",
    parts=("A", "B"),
    part_help="CFN: part A (...) or B (...); docs/cfN.md",
    hits_parts=("B",),
    build_result=build_result,
    measures="Confirmation batch N: ...",
    run_line="python3 tools/run_experiment.py CFN --part A --probe build/probe/osp_probe.pex  # then B",
)
```

## What the shared files derive

| Was edited by each batch | Now |
| --- | --- |
| `PROBE_EXPERIMENTS` | the batches with `probe_parts` |
| the provenance tuple | every batch (none reads `provenance.json`) |
| the level-1 tuple | `LEVEL_ONE_EXPERIMENTS`, the batches with `level_one` |
| the failed-run analysis tuple | `analyze_failed` |
| the key hold, node dump, Caps Lock and quick close names | `holds`, `scenes`, `caps_toggle`, `quick_close` |
| the stop on a save loaded again | every batch |
| `elif name=="cfN"` in `prepare_plan` | `plan`, or the common plan |
| `--cfN-part`, its guard, the argument choices | generated from `parts` |
| the `--probe` check and its message | `probe_parts` |
| the docstring list | the docstring names the folder |
| `harness_result.py`: dispatch, `--also` tuple and help | `build_result`, `also` |
| `docs/harness.md`: row and run line | one row for all batches; `python3 tools/batch_registry.py` prints the table and run lines |

## Parts on the command line

`--part P` chooses a batch's part. Each batch with parts also gets its own
spelling, `--cfN-part P`, generated from the declaration: the same option, so
command lines recorded in results, run sheets and the batches' documents stay
valid. Another batch's `--cfN-part` is refused (`--cf9-part is CF9-only`), as
is `--part` for an experiment that is no batch, a part the batch does not have,
and `--part` with a `--cfN-part` that names a different part. The older
experiments keep their own options (`--av1-part`, `--tp-part`, ...).

## Checks

`tests/test_experiment_batches.py` (run by `python3 tests/run_experiment_tests.py`)
checks that every file of `tools/batches/` is a well-formed declaration, that
names and the parts of each batch are unique, that every `tools/cfN_design.py`
and `docs/cfN.md` has a declaration and every declaration's documents and
analysis exist, that the design's `PARTS` are the declared parts, that the
index links resolve and `docs/harness.md` holds no per-batch row, that both
spellings of a part parse, and that a batch the shared files never name plans
and parses from its declaration alone.

## What stays shared

- `results/README.md` gets the batch's result rows after its run, as for every
  experiment; that is one merge at a time, after the drafting.
- A new kind of step, read-out or script beside the probe is a change to the
  harness or the registry itself: its own commit, merged before the batches
  that use it.

## Batches drafted before the registry

CF10, CF11, CF12, CF13 and CF14 were drafted with hunks in the three shared
files. Each moves them into its own declaration; its design, analysis, tests
and documents stay as they are.

1. Bring the draft onto a main that holds the registry. CF10 and CF11 were
   drafted on a main older than the test profile and CF8's and CF9's version 2:
   rebase them first.
2. Drop every hunk of the draft in `tools/run_experiment.py`,
   `tools/harness_result.py` and `docs/harness.md`: take main's version of the
   three files. Nothing of the batch stays in them.
3. Add `tools/batches/cfNN.py` from the dropped hunks: the comment of the
   `elif name=="cfNN"` block becomes the docstring; the `--cfNN-part` choices
   become `parts` (same order, the default first) and its help `part_help`;
   the parts that check `osp_hits.pex` become `hits_parts`; the table row
   (without the two document links) becomes `measures`; the run line becomes
   `run_line` with `--part`. All five plan blocks are the common shape, so no
   `plan`.
4. Move `build_cfNN` and its `CFNN_EVIDENCE` from `tools/harness_result.py`
   into the declaration as `build_result`: `import json` at the top of the
   file, and harness_result's helpers imported inside the function (`from
   harness_result import FORMAT, digest, _cf4_words`, or `_short` for CF14).
   A test that called `harness_result.build_cfNN` calls the declaration's
   `build_result` (`from batches.cfNN import build_result`).
5. Run `python3 tests/run_experiment_tests.py`, `python3 -m unittest discover -s
   tests -p 'test_harness_result.py'` and `python3 tools/check_public_tree.py`.

| Batch | `parts` | `hits_parts` | `build_result` | Notes |
| --- | --- | --- | --- | --- |
| CF10 | `("A", "B")` | none | none: the draft has no builder yet | rebase first |
| CF11 | `("P", "LT", "LU", "B")` | none | `build_cf11` moved | rebase first; the draft is not committed yet; its test calls `build_cf11` |
| CF12 | `("A",)` | none | `build_cf12` moved | its builder refuses a second run; its test calls `build_cf12` |
| CF13 | `("V", "E")` | `("E",)` | `build_cf13` moved | |
| CF14 | `("A",)` | `("A",)` | `build_cf14` moved (`_short`) | its test calls `_build`, unchanged |

The messages stay as the drafts wrote them (`CF13 part E needs osp_hits.pex
next to the probe`, `CF14 needs osp_hits.pex next to the probe`), and the
drafts' tests keep working: they build their argument objects with `cfNN_part`,
which the plan still reads, and look for the batch in `PROBE_EXPERIMENTS`,
which now lists it from the declaration.
