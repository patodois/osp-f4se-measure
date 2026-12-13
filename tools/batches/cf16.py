# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF16's declaration (docs/batches.md). Confirmation batch 16 (docs/cf16.md): quest stages set by the console, the
current stage, objectives, a partial quest record, enable parents, the disable native, triggers under an enable parent,
the location change event and the condition functions 56, 58, 59 and 1, predicted before this run in
docs/cf16-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf16.json) are pinned in
cf16_design.py and checked by the harness before anything is launched. The probe must be compiled from revision 2.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf16.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF16 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf16":
        raise ValueError("a CF16 summary takes CF16 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf16.json").is_file():
        raise ValueError("a failed CF16 run is not judged (docs/cf16-preregistration.md)")
    a = json.loads((run / "analysis-cf16.json").read_text())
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
                reported=a["reported"], cond_against_expectation=a.get("cond_against_expectation"))
    verdicts = {rule: x["verdict"] for rule, x in a["verdicts"].items()}
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF16",
        question="Confirmation batch 16: quest stages set by the console (on running and stopped quests, a stage below "
                 "the current one, a stage the record does not hold), objectives, a quest whose winning record is a "
                 "partial form, enable parents toggled with children of agreeing and pop-in flags, the disable native "
                 "on placed objects, triggers under an enable parent with the player inside, the location change "
                 "event of a player alias, and the condition functions 56, 58, 59 and 1 by the console against the "
                 "Papyrus natives, on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf16.py", decision_rules="docs/cf16-preregistration.md",
                     design="tools/cf16_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc, revision 2): QuestState, "
                    "Stage, StageDone, Running, ObjectiveDisplayed, ObjectiveCompleted, RefInfo, Distance, Ask, "
                    "Player and GlobalValue (the scratch global after the console's set)",
                    start="the level-1 save, one fresh game process, never saved; two moves by the console"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None, accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf16",
    design="cf16_design",
    parts=("A",),
    part_help=("CF16: part A (quest stages, objectives, enable parents, the disable native, triggers, the location "
               "change event, condition functions 56, 58, 59 and 1); docs/cf16.md"),
    build_result=build_result,
    measures=("Confirmation batch 16: quest stages set by the console and the current stage, objectives, a partial "
              "quest record, enable parents with agreeing and pop-in children, the disable native, triggers enabled "
              "with the player inside, the location change event, and the condition functions 56, 58, 59 and 1 "
              "against the Papyrus natives, at new points (probe revision 2)"),
    run_line="python3 tools/run_experiment.py CF16 --part A --probe build/probe/osp_probe.pex",
)
