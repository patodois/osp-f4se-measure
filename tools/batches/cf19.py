# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF19's declaration (docs/batches.md). Confirmation batch 19 (docs/cf19.md): trigger boxes read by where the player
is placed, stages the records do not hold set by the console and by a script's call, the location change event on four
moves, children whose own flag agrees with their chain, and reference aliases filled from a location's special
references, predicted before this run in docs/cf19-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf19.json) are pinned in cf19_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf19.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF19 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf19":
        raise ValueError("a CF19 summary takes CF19 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf19.json").is_file():
        raise ValueError("a failed CF19 run is not judged (docs/cf19-preregistration.md)")
    a = json.loads((run / "analysis-cf19.json").read_text())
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
        result_format=FORMAT, kind="harness_experiment", experiment="CF19",
        question="Confirmation batch 19: trigger boxes turned about z read by where the player is placed, stages the "
                 "records do not hold set by the console and by a script's call, the location change event on four "
                 "moves, children whose own flag agrees with their chain, and reference aliases filled from a "
                 "location's special references, on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf19.py", decision_rules="docs/cf19-preregistration.md",
                     design="tools/cf19_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): QuestState, Stage, "
                    "StageDone, Running, StageSet, StartQuest, AliasRef, AliasCollection, RefInfo, Ask and Player",
                    start="the level-1 save, one fresh game process, never saved; four moves by the console, the "
                          "player placed by setpos at the first two places"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None, accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf19",
    design="cf19_design",
    parts=("A",),
    part_help="CF19: part A (trigger boxes, absent stages, location changes, child flags, location aliases); docs/cf19.md",
    build_result=build_result,
    measures=("Confirmation batch 19: trigger boxes turned about z, stages the records do not hold set by the console "
              "and by a script, the location change event on four moves, child flags agreeing with their chain, "
              "reference aliases filled from a location's special references"),
    run_line="python3 tools/run_experiment.py CF19 --part A --probe build/probe/osp_probe.pex",
)
