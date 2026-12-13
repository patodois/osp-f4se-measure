# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF3's declaration (docs/batches.md). Confirmation batch 3 (docs/cf3.md): M1's speeds and camera at rest predicted
at new points, the drop and the jump measured; the pre-registration's SHA-256 is pinned in cf3_design.py and checked
here before anything is launched. No private input: no record is named. One unnamed part, key holds and node dumps
on native Windows only, a Caps Lock tap (put back after the run), and drops that close the console without the usual
pause after its key (quick_close). A run that stops after the judged blocks keeps their dumps and is analysed
(docs/cf3-preregistration.md).
"""
import json


def plan(batch, args, context):
    if not context.windows:
        raise ValueError("CF3 holds movement keys through the native Windows boundary only")
    import batch_registry
    import cf3_design
    from experiment_core import validate_command
    batch_registry.check_preregistration(batch, cf3_design, context.root)
    design = cf3_design.make_design()
    if design["sha256"] != cf3_design.design_digest(design):
        raise ValueError("CF3: the design does not match its digest")
    steps = cf3_design.steps(design)
    for step in steps:
        for line in step.get("commands", ()):
            validate_command(line)
    experiment = dict(name=batch.name, design=design, design_version=cf3_design.VERSION, design_sha256=design["sha256"],
                      preregistration_sha256=cf3_design.PREREGISTRATION_SHA256, snapshot_count=1,
                      scene_count=sum("scene" in s for s in steps))
    return experiment, steps, json.dumps(design, sort_keys=True)


def analyze_failed(plan, run):
    return (run / "plan.json").is_file()


def build_result(runs, platform, harness_commit, date):
    import harness_result
    run = runs[0]
    plan, result, analysis, ready = (json.loads((run / f).read_text())
                                     for f in ("plan.json", "result.json", "analysis-cf3.json", "ready.json"))
    return harness_result.build_cf3(run, plan, result, analysis, ready, platform, harness_commit, date)


BATCH = dict(
    name="cf3",
    design="cf3_design",
    parts=(),
    probe_parts=(),
    level_one=False,
    holds=True,
    scenes=True,
    caps_toggle=True,
    quick_close=True,
    analyze_failed=analyze_failed,
    also=False,
    plan=plan,
    build_result=build_result,
    measures=("Confirmation batch 3: the walk and run ground speeds in four key directions and the camera at rest, "
              "predicted from M1 at new points; the drop from rest, the jump, the start of a hold, a diagonal and "
              "sneaking measured with their analysis fixed first; the drops close the console without the usual "
              "pause after its key (`quick_close`)"),
    private_input="none (the pre-registration's SHA-256 pinned)",
    platforms="Windows only",
    run_line="python3 tools/run_experiment.py CF3",
)
