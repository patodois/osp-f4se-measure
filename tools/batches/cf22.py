# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF22's declaration (docs/batches.md). Confirmation batch 22 (docs/cf22.md): the quests a new game starts, what an
unopened container holds and where a placed actor stands, read at the level-1 save with nothing changed, predicted
before this run in docs/cf22-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf22.json)
are pinned in cf22_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf22.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF22 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf22":
        raise ValueError("a CF22 summary takes CF22 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf22.json").is_file():
        raise ValueError("a failed CF22 run is not judged (docs/cf22-preregistration.md)")
    a = json.loads((run / "analysis-cf22.json").read_text())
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
        result_format=FORMAT, kind="harness_experiment", experiment="CF22",
        question="Confirmation batch 22: the quests a new game starts, what an unopened container holds (its "
                 "record's fixed entries and nothing else) and where a placed actor stands, read at the level-1 save "
                 "with nothing changed, at new points, on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf22.py", decision_rules="docs/cf22-preregistration.md",
                     design="tools/cf22_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): RefInfo, Holds, "
                    "Inventory and QuestState",
                    start="the level-1 save, one fresh game process, never saved; reads only"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None, accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf22",
    design="cf22_design",
    parts=("A",),
    part_help=("CF22: part A (the quests a new game starts, unopened containers' contents, placed actors' "
               "positions; reads only); docs/cf22.md"),
    build_result=build_result,
    measures=("Confirmation batch 22: the quests a new game starts, what an unopened container holds and where a "
              "placed actor stands, read at the level-1 save, at new points"),
    run_line="python3 tools/run_experiment.py CF22 --part A --probe build/probe/osp_probe.pex",
)
