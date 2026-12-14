# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF23's declaration (docs/batches.md). Confirmation batch 23 (docs/cf23.md): six pending perk rules read on a consumed
item's rads entry (PK1's item cases, with the rads raised by the console's modav and the route checked by the run
itself), predicted before this run in docs/cf23-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf23.json) are pinned in cf23_design.py and checked by the harness before anything is launched.
"""
import hashlib
import json
from pathlib import Path

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf23.json")


# CF23's one run (2026-12-13, Windows, confirm-29): the early check stopped it at the control (24 of 73 probe calls
# answered). Read after the run, line by line against EF1's part A, where the same item lowered rads: the raise held
# (modav took the rads value from 0 to 500, base 0), the item was given and consumed (the probe's count 0, 1 after
# AddItem, 0 after EquipItem), and the rads read 500 at all 15 reads over 9.2 s. In EF1 the same item and the same
# probe call (the same count line) took rads that another item's entry had raised (12) to 0 within 0.5 s, and no
# lower although its entry's total is 300; EF1 never consumed it on rads raised by modav. Whether the item's effect
# was on is not read: the probe reads it on the track's extra form (HasMagicEffect), and this run gave none. Nothing
# is judged; a pilot of the route comes first.
# Keyed by the run's probe log, so no other run takes this review.
RUN_PROBE_LOG = "9b0a3361563ef5a7662d2ce4af1219d2353a0a9defa6e7c80090cffa0e30789a"


def plan(batch, args, context):
    """Part A: the common shape. Part R, the route pilot (reported, never judged): its protocol
    (docs/cf23-route-pilot-preregistration.md) and its private input (build/experiments/cf23r.json) checked against
    the design's pins before anything is launched; the probe and the hit counter as part A's."""
    import batch_registry as R
    if context.part != "R":
        return R.standard_plan(batch, args, context)
    design = R.design_of(batch)
    if hashlib.sha256((context.root / design.R_PROTOCOL).read_bytes()).hexdigest() != design.R_PROTOCOL_SHA256:
        raise ValueError(batch.label + " part R: " + design.R_PROTOCOL + " is not the file fixed before the run")
    raw = (args.prepared / design.R_INPUTS).read_bytes()
    if hashlib.sha256(raw).hexdigest() != design.R_INPUTS_SHA256:
        raise ValueError(batch.label + " part R: " + design.R_INPUTS + " is not the input the protocol pinned")
    inputs = json.loads(raw)
    steps, reads = design.steps("R", inputs, "osp_" + context.token)
    probe = R.probe_files(batch, "R", args, context.token, context.hits_script)
    experiment = dict(name=batch.name, part="R", design_version=design.R_VERSION, design_sha256=design.design_digest("R"),
                      preregistration_sha256=design.R_PROTOCOL_SHA256, inputs_sha256=hashlib.sha256(raw).hexdigest(),
                      inputs=inputs, reads=reads, probe=probe, snapshot_count=1 + sum("tag" in s for s in steps))
    return experiment, steps, json.dumps(dict(steps=steps), sort_keys=True)


def build_result(runs, platform, harness_commit, date):
    if any(json.loads((Path(r) / "plan.json").read_text())["experiment"]["part"] == "R" for r in runs):
        raise ValueError("CF23's part R is a pilot: reported in its analysis (analysis-cf23.json), not summarised")
    out = _build(runs, platform, harness_commit, date)
    if isinstance(out, dict) and out.get("evidence_sha256", {}).get("A/probe.log") == RUN_PROBE_LOG:
        out["review_after_run"] = dict(
            what=("judged nothing: the run stopped at its control, as pre-registered. The rads value rose to 500 "
                  "under modav (base 0) and the item was consumed (count 0, then 1 after AddItem, then 0 after "
                  "EquipItem), but the rads read 500 at all 15 reads over 9.2 s (a fall of at least 250 was needed)"),
            after_the_run=("EF1's part A compared line by line: the same item and the same probe call (the same count "
                           "line) took rads raised by another item's entry (12) to 0 within 0.5 s and held at 0 for "
                           "9 s, although the entry's total is 300; EF1 never consumed the item on rads raised by "
                           "modav. The route's assumption (that modav raises rads the item can lower) did not hold "
                           "in this run; whether the item's effect was applied is not read (the probe reads it on "
                           "the track's extra form, and this run gave none). A pilot of the route alone (ways to raise the rads, "
                           "ways to use the item) comes before any new batch"))
        out["status"] = "judged nothing: the route's control failed (the item did not lower rads raised by modav)"
    return out


def _build(runs, platform, harness_commit, date):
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
    parts=("A", "R"),
    part_help="CF23: A, PK1's item cases with the rads raised by modav (docs/cf23.md); R, the route pilot "
              "(docs/cf23-route-pilot-preregistration.md)",
    hits_parts=("A", "R"),
    plan=plan,
    docs=("docs/cf23.md", "docs/cf23-preregistration.md", "docs/cf23-route-pilot-preregistration.md"),
    also=False,
    build_result=build_result,
    measures=("Confirmation batch 23: the magnitude and duration entry points on a consumed item, function 2, function "
              "14, a tab run on 0 and the descending order outside PK1, on a consumed item's rads entry"),
    run_line="python3 tools/run_experiment.py CF23 --part A --probe build/probe/osp_probe.pex  # the hit counter beside it",
)
