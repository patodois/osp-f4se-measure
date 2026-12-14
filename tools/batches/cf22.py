# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF22's declaration (docs/batches.md). Confirmation batch 22 (docs/cf22.md): the quests a new game starts, what an
unopened container holds and where a placed actor stands, read at the level-1 save with nothing changed, predicted
before this run in docs/cf22-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf22.json)
are pinned in cf22_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf22.json")

# The run (2026-12-13): every probe call answered; the review written after it, from a recount of the raw run and our
# own reader of the masters' records and compiled scripts. The readings it names are observed after the data: they
# are not judged here and need a run of their own on new points.
RUN_PROBE_LOG = "d7c46215d65c7fefb66066276ebdf42d7a02158ae48b144a267d5e512a68096e"
REVIEW = dict(
    analysis_recount=("the pinned analysis rerun on a copy of the run gives its file byte for byte, and a count of the "
                      "raw probe log apart from it the same numbers"),
    discrimination=dict(
        inventory_start_records_v1=("50 of 50 judged: 31 fixed entries of 19 containers each held its record's count "
                                    "(9 counts above 1; 16 of the containers also hold leveled entries), and the "
                                    "control item read 0 in 19 of 19; an unopened container holding nothing is "
                                    "contradicted by the 31, holding anything by the 19 controls"),
        inventory_unopened_container_counts_v1=("19 of 19 judged: every listing empty (no array) while the counts "
                                                "read the record's; each container contradicts both a listing of the "
                                                "record's items and an empty container")),
    quests=dict(
        not_running=1,
        reading=("the one quest that did not run (stage 0, its start-up read absent) holds no stage, no alias and no "
                 "story manager event, and one script of its own, which calls a stopping method (Stop, Reset or "
                 "CompleteQuest) in its OnQuestInit, a function the start itself runs; of the 186, 6 have a script "
                 "of their own that calls one, the other 5 only in functions the start does not run (an event "
                 "handler, a timer, a named function), and all 5 ran; the 8 reported quests whose start-up fragment "
                 "calls one: 7 not running"),
        controls="32 quests without DNAM bit 0: none running",
        candidate=("a quest with DNAM bit 0 runs at the save unless a function its start runs (a start-up stage's "
                   "fragment, its own scripts' OnQuestInit) calls Stop, Reset or CompleteQuest: 185 of 185 here, "
                   "observed after the data")),
    actors=dict(
        off=18, within_half_unit=54, all_unloaded=True, none_disabled=True,
        offsets=("3.0 to 4,129.5 units on the largest axis, median about 120, 4 above 500"),
        reading=("every one of the 18 that stood elsewhere has, through its templates, one same default package "
                 "list (a master package template, a sit package and two package trees of their own); 5 more "
                 "actors with that list stood at their record's position; the other 49 (26 with no package and no "
                 "default list, 23 whose default list holds a travel package only) all stood at it; 16 of the 18 "
                 "have two or more linked references, 11 of the 54; no actor's reference is forced into a quest "
                 "alias"),
        candidate=("an actor whose packages and default package list hold no package of that master template "
                   "stands at its record's position at the save: 49 of 49 here, observed after the data")),
    scope=("reads only at the level-1 save, two minutes into a new game; the two candidates were written after the "
           "data and are not judged here"))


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
    if p.get("sha256") == RUN_PROBE_LOG:
        part["review_after_run"] = REVIEW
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
