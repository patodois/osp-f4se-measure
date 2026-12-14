# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF23's declaration (docs/batches.md). Confirmation batch 23 (docs/cf23.md): six pending perk rules read on a consumed
item's rads entry (PK1's item cases, with the rads raised by the console's modav and the route checked by the run
itself), predicted before this run in docs/cf23-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf23.json) are pinned in cf23_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf23.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF23 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf23":
        raise ValueError("a CF23 summary takes CF23 runs only")
    res = json.loads((run / "result.json").read_text())
    failed = res.get("success") is not True
    if not (run / "analysis-cf23.json").is_file():
        raise ValueError("a CF23 run without its analysis is not summarised")
    a = json.loads((run / "analysis-cf23.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    gate = (a.get("reported") or {}).get("gate") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), rules=a.get("verdicts", {}),
                reported=a.get("reported"))
    verdicts = {rule: x["verdict"] for rule, x in a.get("verdicts", {}).items()}
    if failed:
        # A run an early check stopped, or that failed, is published as not judged (docs/cf23-preregistration.md).
        part.update(rules_if_judged=part.pop("rules"), failure=res.get("failure"))
        verdicts = {rule: "not judged (a failed run)" for rule in verdicts}
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF23",
        question="Confirmation batch 23: six pending perk rules (the magnitude and duration entry points on a consumed "
                 "item, function 2, function 14, a tab run on 0, the descending order outside PK1) read on a consumed "
                 "item's rads entry under the game's own perks, with the rads raised by the console's modav, on "
                 "Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf23.py", decision_rules="docs/cf23-preregistration.md",
                     design="tools/cf23_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"], read_outs="the probe's user log (papyrus/osp_probe.psc): EfTrack with the hit "
                    "counter's actor values, AddPerk and RemovePerk by the probe",
                    start="the level-1 save, one fresh game process, never saved; the rads raised by modav before "
                          "each case, the control and the clearing doses checked by the run"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts) and not failed and not gate.get("fails"),
        status=(f"a failed or stopped run, not judged ({p.get('answered')} of {p.get('calls')} probe calls answered)"
                if failed else "the route did not hold: " + gate["fails"] if gate.get("fails")
                else "see verdicts; a failed run is not judged"),
        evidence_sha256={f"A/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf23",
    design="cf23_design",
    parts=("A",),
    part_help="CF23: one part (PK1's item cases with the rads raised by modav); docs/cf23.md",
    hits_parts=("A",),
    also=False,
    build_result=build_result,
    measures=("Confirmation batch 23: the magnitude and duration entry points on a consumed item, function 2, function "
              "14, a tab run on 0 and the descending order outside PK1, on a consumed item's rads entry"),
    run_line="python3 tools/run_experiment.py CF23 --part A --probe build/probe/osp_probe.pex  # the hit counter beside it",
)
