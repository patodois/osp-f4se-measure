#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""The confirmation batches (CF1, CF2, ...) as a registry (docs/batches.md).

Each batch declares itself in a file of its own, `tools/batches/cfN.py`, as a module-level dict `BATCH`. The harness
(tools/run_experiment.py) and the summary builder (tools/harness_result.py) find the batches by listing that folder,
so adding a batch adds files and edits no line that another batch also edits. What a declaration holds is FIELDS
below; `docs/batches.md` is the guide.

Run as a script, this prints the batches' table and run lines (Markdown); it reads only, and imports no design.
"""
import hashlib
import importlib
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace

TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
FOLDER = TOOLS / "batches"
FILE_NAME = re.compile(r"cf([1-9][0-9]*)\.py")
PART_NAME = re.compile(r"[A-Z0-9]{1,3}")
REQUIRED = object()

# Every field a declaration may hold: (what it is, its default). REQUIRED fields have no default.
FIELDS = dict(
    # "cfN", the file's own name.
    name=("str", REQUIRED),
    # The design module under tools/ (cfN_design), imported only when a plan is prepared.
    design=("str", REQUIRED),
    # The parts, one launch each; the first is the default. Empty: one part with no name (then `plan` is required).
    parts=("parts", REQUIRED),
    # One line on the parts, the help of --part for this batch.
    part_help=("str", ""),
    # Parts that read through the probe (--probe FILE under build/). Default: every part.
    probe_parts=("parts", None),
    # Parts that also need the hit counter (osp_hits.pex) beside the probe.
    hits_parts=("parts", ()),
    # The ready snapshot must show a level-1 player (setlevel cannot lower a level).
    level_one=("bool", True),
    # The plan may hold movement keys, take node dumps, tap Caps Lock (put back after the run), or close the console
    # without the usual pause after its key (steps marked quick_close). Each needs native Windows.
    holds=("bool", False),
    scenes=("bool", False),
    caps_toggle=("bool", False),
    quick_close=("bool", False),
    # A failed run is still analysed and reported, never judged: True when its probe log is there, False never, or a
    # function (plan, run folder) -> bool.
    analyze_failed=("failed", True),
    # The summary builds from several runs, one per part (harness_result.py build RUN --also RUN ...).
    also=("bool", True),
    # The plan: None for the common shape (standard_plan below), else a function (batch, args, context) returning
    # (experiment, steps, sequence).
    plan=("callable?", None),
    # The publishable summary: a function (runs, platform, harness_commit, date) -> dict; runs[0] is the run given,
    # then the --also runs. None while the batch has no summary yet (harness_result.py refuses to build one).
    build_result=("callable?", None),
    # The row of docs/harness.md's table, printed by this script: what it measures, the private input, platforms.
    measures=("str", REQUIRED),
    private_input=("str", None),
    platforms=("str", "Windows"),
    # The batch's own documents. Default: docs/cfN.md and docs/cfN-preregistration.md.
    docs=("paths", None),
    # The command line (and its comment) that runs the batch, as docs/harness.md shows them.
    run_line=("str", REQUIRED),
)


class BatchError(ValueError):
    """A declaration that is not well formed."""


def _parts(value, what):
    if not isinstance(value, tuple) or any(not isinstance(p, str) or not PART_NAME.fullmatch(p) for p in value):
        raise BatchError(what + ": a tuple of part names (one to three capitals or digits)")
    if len(set(value)) != len(value):
        raise BatchError(what + ": a part is named twice")
    return value


def declare(raw, stem):
    """The checked declaration of tools/batches/<stem>.py, defaults filled, as an object with one attribute a field."""
    if not isinstance(raw, dict):
        raise BatchError(stem + ": BATCH is a dict")
    unknown = sorted(set(raw) - set(FIELDS))
    if unknown:
        raise BatchError(stem + ": unknown fields " + ", ".join(unknown))
    out = {}
    for field, (kind, default) in FIELDS.items():
        if field not in raw:
            if default is REQUIRED:
                raise BatchError(stem + ": " + field + " is required")
            out[field] = default
            continue
        value = raw[field]
        what = stem + "." + field
        if kind == "str" and (not isinstance(value, str) or not value or "\n" in value):
            raise BatchError(what + ": a non-empty one-line string")
        if kind == "bool" and type(value) is not bool:
            raise BatchError(what + ": True or False")
        if kind == "parts":
            value = _parts(value, what)
        if kind == "callable?" and value is not None and not callable(value):
            raise BatchError(what + ": a function or None")
        if kind == "failed" and type(value) is not bool and not callable(value):
            raise BatchError(what + ": True, False or a function")
        if kind == "paths" and (not isinstance(value, tuple) or not value
                                or any(not isinstance(p, str) or not p.startswith("docs/") for p in value)):
            raise BatchError(what + ": a tuple of paths under docs/")
        out[field] = value
    b = SimpleNamespace(**out)
    if b.name != stem:
        raise BatchError(stem + ": name must be the file's own name")
    if not re.fullmatch(r"[a-z][a-z0-9_]*", b.design) or not (TOOLS / (b.design + ".py")).is_file():
        raise BatchError(stem + ": design names a module under tools/")
    b.probe_parts = b.parts if b.probe_parts is None else b.probe_parts
    if not set(b.probe_parts) <= set(b.parts) or not set(b.hits_parts) <= set(b.probe_parts):
        raise BatchError(stem + ": probe_parts within parts, hits_parts within probe_parts")
    if b.plan is None and (not b.parts or b.probe_parts != b.parts):
        raise BatchError(stem + ": the common plan reads through the probe in every named part; give a plan otherwise")
    if b.analyze_failed is True and not b.probe_parts:
        raise BatchError(stem + ": analyze_failed True needs a probe log; give False or a function")
    b.number = int(FILE_NAME.fullmatch(stem + ".py").group(1))
    b.label = stem.upper()
    b.docs = b.docs or ("docs/" + stem + ".md", "docs/" + stem + "-preregistration.md")
    b.analysis = "tools/analyze_" + stem + ".py"
    if b.private_input is None:
        hits = ""
        if b.hits_parts:
            hits = " (" + _which(b, b.hits_parts, "part", "parts") + ": with `osp_hits.pex` beside it)"
        b.private_input = "`build/experiments/" + stem + ".json` (its SHA-256 pinned), `--probe`" + hits
    return b


def _which(b, parts, one, many):
    if len(parts) == 1:
        return one + " " + parts[0]
    return many + " " + ", ".join(parts[:-1]) + " and " + parts[-1]


def scan(folder=FOLDER, package="batches"):
    """The declarations in `folder`, in batch order (CF1, CF2, ..., CF10): a dict name -> declaration."""
    found = []
    for path in folder.iterdir():
        if path.name == "__init__.py" or path.name.startswith(".") or path.name == "__pycache__":
            continue
        match = FILE_NAME.fullmatch(path.name)
        if not match:
            raise BatchError("tools/batches/" + path.name + ": only cfN.py files declare batches")
        found.append((int(match.group(1)), path.stem))
    out = {}
    for _, stem in sorted(found):
        module = importlib.import_module(package + "." + stem)
        if not hasattr(module, "BATCH"):
            raise BatchError(stem + ": no BATCH")
        out[stem] = declare(module.BATCH, stem)
    return out


_BATCHES = None


def batches():
    """Every declared batch, found once per process: a dict name -> declaration, in batch order."""
    global _BATCHES
    if _BATCHES is None:
        if str(TOOLS) not in sys.path:
            sys.path.insert(0, str(TOOLS))
        _BATCHES = scan()
    return _BATCHES


def design_of(batch):
    return importlib.import_module(batch.design)


def chosen_part(batch, args):
    """The part a plan runs: --part, else the batch's own --cfN-part spelling (recorded command lines; the tests'
    argument objects), else the first part. A name the batch does not have falls back to the first part, as the
    per-batch code did; main() refuses one before."""
    for value in (getattr(args, "part", None), getattr(args, batch.name + "_part", None)):
        if isinstance(value, str) and value in batch.parts:
            return value
    return batch.parts[0] if batch.parts else None


def _who(batch, part, parts):
    return batch.label if tuple(parts) == batch.parts else batch.label + " part " + part


def probe_files(batch, part, args, token, hits_script):
    """The probe (and the hit counter where the part needs it) as the plan records them."""
    pex = getattr(args, "probe", None)
    if not isinstance(pex, Path) or not pex.is_file():
        raise ValueError(_who(batch, part, batch.probe_parts) + " needs --probe FILE (the compiled osp_probe.pex)")
    probe = dict(log="osp_" + token, pex=str(pex), pex_sha256=hashlib.sha256(pex.read_bytes()).hexdigest())
    if part in batch.hits_parts:
        hits = pex.parent / (hits_script + ".pex")
        if not hits.is_file():
            raise ValueError(_who(batch, part, batch.hits_parts) + " needs " + hits_script + ".pex next to the probe")
        probe["extra"] = [dict(script=hits_script, pex=str(hits), pex_sha256=hashlib.sha256(hits.read_bytes()).hexdigest())]
    return probe


def check_preregistration(batch, design, root):
    prereg = (root / design.PREREGISTRATION).read_bytes()
    if hashlib.sha256(prereg).hexdigest() != design.PREREGISTRATION_SHA256:
        raise ValueError(batch.label + ": " + design.PREREGISTRATION + " is not the file fixed before the run (SHA-256 differs)")


def pinned_inputs(batch, design, args):
    """The private input build/experiments/cfN.json, refused unless it is the file the pre-registration pinned."""
    raw = (args.prepared / (batch.name + ".json")).read_bytes()
    inputs = json.loads(raw)
    if hashlib.sha256(raw).hexdigest() != design.INPUTS_SHA256:
        raise ValueError(batch.label + ": " + batch.name + ".json is not the input fixed in the pre-registration (SHA-256 differs)")
    return raw, inputs


def standard_plan(batch, args, context):
    """The common shape (CF1, CF2, CF4, CF6 to CF9): the pre-registration's and the private input's SHA-256 checked
    against the design's pins before anything is launched; the design's steps for the part; the probe (and the hit
    counter where the part needs it). Returns (experiment, steps, sequence)."""
    design = design_of(batch)
    check_preregistration(batch, design, context.root)
    raw, inputs = pinned_inputs(batch, design, args)
    part = context.part
    probe_log = "osp_" + context.token
    steps, reads = design.steps(part, inputs, probe_log)
    sequence = json.dumps(dict(steps=steps), sort_keys=True)
    probe = probe_files(batch, part, args, context.token, context.hits_script)
    experiment = dict(name=batch.name, part=part, design_version=design.VERSION, design_sha256=design.design_digest(),
                      preregistration_sha256=design.PREREGISTRATION_SHA256,
                      inputs_sha256=hashlib.sha256(raw).hexdigest(), inputs=inputs, reads=reads, probe=probe,
                      snapshot_count=1 + sum("tag" in step for step in steps))
    return experiment, steps, sequence


def plan(batch, args, context):
    return (batch.plan or standard_plan)(batch, args, context)


def analyze_failed(batch, plan, run):
    """Whether a failed run of this batch is analysed (reported, never judged)."""
    if batch.analyze_failed is True:
        return (Path(run) / "probe.log").is_file()
    if batch.analyze_failed is False:
        return False
    return bool(batch.analyze_failed(plan, Path(run)))


def needs_probe(batch, part):
    return part in batch.probe_parts


def probe_words(batch):
    """How the --probe refusal names the batch: CF5's part A, or CF1."""
    if not batch.probe_parts:
        return None
    if batch.probe_parts == batch.parts:
        return batch.label
    return batch.label + "'s " + _which(batch, batch.probe_parts, "part", "parts")


def words(names):
    names = list(names)
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def index_markdown(found=None):
    """The table rows and run lines of every batch, as docs/harness.md shows the other experiments'."""
    found = batches() if found is None else found
    rows = ["| Experiment | What it measures | Private input | Platforms |", "| --- | --- | --- | --- |"]
    for b in found.values():
        links = ", ".join("[" + Path(d).name + "](" + Path(d).name + ")" for d in b.docs)
        rows.append("| `" + b.label + "` | " + b.measures + " (" + links + ") | " + b.private_input + " | "
                    + b.platforms + " |")
    lines = [b.run_line for b in found.values()]
    return "\n".join(rows) + "\n\n```sh\n" + "\n".join(lines) + "\n```\n"


def main(argv=None):
    sys.stdout.write(index_markdown())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
