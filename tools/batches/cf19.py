# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF19's declaration (docs/batches.md). Confirmation batch 19 (docs/cf19.md): trigger boxes read by where the player
is placed, stages the records do not hold set by the console and by a script's call, the location change event on the
moves, children whose own flag agrees with their chain, and reference aliases filled from a location's special
references, predicted before this run in docs/cf19-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf19.json) are pinned in cf19_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf19.json")
# Version 1's one run (2026-12-13): the game reloaded the save during the third move's wait.
V1_RUN_PROBE_LOG = "09b3cee5eb5ff41ad646ac048fc90806ca491652f064e0bf13a47a3b720574cf"
V1_REVIEW = dict(
    what=("a failed run, not judged: during the wait after the third move the game loaded the test save again (the "
          "plugin's load snapshot holds the save's own player state) and the harness stopped before the next step; "
          "the 12 reads lost are all of the location rule's last two moves. The player died of radiation: the "
          "health bar's radiation share grew from small to nearly all over the four minutes at the add-on place and "
          "the two minutes after it, with the health raised to 5000 only, and the game stayed in front throughout"),
    analysis_recount="the pinned analysis rerun on a copy of the run gives its file byte for byte",
    absent_stage=("the pinned analysis's refutation of quest_set_stage_absent_state_cf16_v1 is 2 of 4 stopped quests "
                  "set by the console left stopped, both the only quests with a story manager event in their record; "
                  "4 of 4 set by the script's call and 2 of 2 without an event set by the console started; console "
                  "against script is confounded with event against none, so version 2 crosses them"),
    version_2=("the add-on place moved last, followed by one move out of it, the health raised to 100000 and read "
               "with the radiation at every place; the second box's points at heights where the player was read "
               "standing; event and no-event quests under both routes"))


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF19 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf19":
        raise ValueError("a CF19 summary takes CF19 runs only")
    res = json.loads((run / "result.json").read_text())
    failed = res.get("success") is not True
    if not (run / "analysis-cf19.json").is_file() or failed and "loaded a save during the run" not in str(res.get("failure")):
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
    v1 = e["design_version"] == 1
    if failed:
        # A run the game reloaded is published as a failed run: the analysis's verdicts are kept as what it would
        # have said, none is judged (docs/cf19-preregistration.md).
        part.update(rules_if_judged=part.pop("rules"), failure=res.get("failure"))
        verdicts = {rule: "not judged (a failed run)" for rule in verdicts}
        if p.get("sha256") == V1_RUN_PROBE_LOG:
            part["review_after_run"] = V1_REVIEW
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF19",
        question="Confirmation batch 19: trigger boxes turned about z read by where the player is placed, stages the "
                 "records do not hold set by the console and by a script's call, the location change event on "
                 f"{'four' if v1 else 'five'} moves, children whose own flag agrees with their chain, and reference "
                 "aliases filled from a location's special references, on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf19.py", decision_rules="docs/cf19-preregistration.md",
                     design="tools/cf19_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): QuestState, Stage, "
                    "StageDone, Running, StageSet, StartQuest, AliasRef, AliasCollection, RefInfo, "
                    + ("Ask and Player" if v1 else "Ask, Player and Values"),
                    start="the level-1 save, one fresh game process, never saved; " + (
                        "four moves by the console, the player placed by setpos at the first two places" if v1 else
                        "five moves by the console, the player placed by setpos at the first and fourth places")),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts) and not failed,
        status=("a failed run, not judged: the game loaded a save during the run, so every read after it was lost "
                f"({p.get('answered')} of {p.get('calls')} probe calls answered)" if failed
                else "see verdicts; a failed run is not judged"),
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
              "and by a script, the location change event on each move, child flags agreeing with their chain, "
              "reference aliases filled from a location's special references"),
    run_line="python3 tools/run_experiment.py CF19 --part A --probe build/probe/osp_probe.pex",
)
