# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF25's declaration (docs/batches.md). Confirmation batch 25 (docs/cf25.md): where a placed actor stands by the kind
of AI package its records give it, and (reported) what an actor of a templated base holds of its own record's fixed
entries, read at the level-1 save with nothing changed, predicted before this run in docs/cf25-preregistration.md,
whose SHA-256 and the private input's (build/experiments/cf25.json) are pinned in cf25_design.py and checked by the
harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf25.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF25 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf25":
        raise ValueError("a CF25 summary takes CF25 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf25.json").is_file():
        raise ValueError("a failed CF25 run is not judged (docs/cf25-preregistration.md)")
    a = json.loads((run / "analysis-cf25.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), rules=a["verdicts"],
                reported=a["reported"])
    verdicts = {rule: x["verdict"] for rule, x in a["verdicts"].items()}
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF25",
        question="Confirmation batch 25: whether a placed actor whose packages hold none of the master package "
                 "template stands at its record's position at the level-1 save, with nothing changed, at actors no "
                 "earlier input named, on Windows; actors with such a package and what templated actors hold of "
                 "their own fixed entries are reported.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf25.py", decision_rules="docs/cf25-preregistration.md",
                     design="tools/cf25_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): RefInfo and Holds",
                    start="the level-1 save, one fresh game process, never saved; reads only"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None, accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf25",
    design="cf25_design",
    parts=("A",),
    part_help=("CF25: part A (placed actors' positions by package kind; templated actors' own entries, reported; "
               "reads only); docs/cf25.md"),
    build_result=build_result,
    measures=("Confirmation batch 25: where a placed actor stands by the kind of AI package its records give it, "
              "read at the level-1 save, at new actors"),
    run_line="python3 tools/run_experiment.py CF25 --part A --probe build/probe/osp_probe.pex",
)
