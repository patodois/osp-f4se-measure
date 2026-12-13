# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF17's declaration (docs/batches.md). Confirmation batch 17 (docs/cf17.md): quest aliases read at the level-1 save
at new points (one location-ref row, created references and their base, collection aliases from the location's placed
references), then the start state block SAS (placed actors alive at the start; persistent references in a loaded
window after one cell load), predicted before this run in docs/cf17-preregistration.md, whose SHA-256 and the private
input's (build/experiments/cf17.json) are pinned in cf17_design.py and checked by the harness before anything is
launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf17.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF17 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf17":
        raise ValueError("a CF17 summary takes CF17 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf17.json").is_file():
        raise ValueError("a failed CF17 run is not judged (docs/cf17-preregistration.md)")
    a = json.loads((run / "analysis-cf17.json").read_text())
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
        result_format=FORMAT, kind="harness_experiment", experiment="CF17",
        question="Confirmation batch 17: quest aliases read at the level-1 save at new points (one location-ref row, "
                 "created references and their base, collection aliases holding the location's placed references "
                 "of the type), then placed actors alive at the start and persistent references in the window one "
                 "cell load gives, on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf17.py", decision_rules="docs/cf17-preregistration.md",
                     design="tools/cf17_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): AliasRef, AliasCollection, "
                    "DeadRef and RefInfo",
                    start="the level-1 save, one fresh game process, never saved; one cell load by the console "
                          "after the reads at the save's place"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None, accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf17",
    design="cf17_design",
    parts=("A",),
    part_help="CF17: part A (quest aliases at the level-1 save, then the start state after one cell load); docs/cf17.md",
    build_result=build_result,
    measures=("Confirmation batch 17: reference and collection aliases at the level-1 save at new points (one "
              "location-ref row, created references and their base, collections of the location's placed "
              "references), placed actors alive at the start, persistent references in a loaded window"),
    run_line="python3 tools/run_experiment.py CF17 --part A --probe build/probe/osp_probe.pex",
)
