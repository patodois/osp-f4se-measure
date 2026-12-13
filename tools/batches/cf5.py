# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF5's declaration (docs/batches.md). Confirmation batch 5 (docs/cf5.md): five rules written after CF3's and CF4's
data, predicted before this run in docs/cf5-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf5.json, part A) are pinned in cf5_design.py and checked here before anything is launched. Part A
reads through the probe (CF4's routes); part B moves the player (CF3's routes, no probe: key holds, node dumps and a
Caps Lock tap on native Windows only). A failed run is analysed and reported, never judged: part A when its probe log
is there, part B when its plan is (docs/cf5-preregistration.md).
"""
import hashlib
import json


def plan(batch, args, context):
    import batch_registry
    import cf5_design
    from experiment_core import validate_command
    batch_registry.check_preregistration(batch, cf5_design, context.root)
    part = context.part
    common = dict(name=batch.name, part=part, design_version=cf5_design.VERSION, design_sha256=cf5_design.design_digest(),
                  preregistration_sha256=cf5_design.PREREGISTRATION_SHA256)
    if part == "A":
        raw, inputs = batch_registry.pinned_inputs(batch, cf5_design, args)
        probe_log = "osp_" + context.token
        steps, reads = cf5_design.steps(part, inputs, probe_log)
        sequence = json.dumps(dict(steps=steps), sort_keys=True)
        probe = batch_registry.probe_files(batch, part, args, context.token, context.hits_script)
        experiment = dict(common, inputs_sha256=hashlib.sha256(raw).hexdigest(), inputs=inputs, reads=reads, probe=probe,
                          snapshot_count=1 + sum("tag" in step for step in steps))
        return experiment, steps, sequence
    if not context.windows:
        raise ValueError("CF5 part B holds movement keys through the native Windows boundary only")
    design = cf5_design.make_design()
    if design["sha256"] != cf5_design.M.design_digest(design):
        raise ValueError("CF5: the design does not match its digest")
    steps, _ = cf5_design.steps(part, None, None)
    for step in steps:
        for line in step.get("commands", ()):
            validate_command(line)
    experiment = dict(common, design=design, snapshot_count=1, scene_count=sum("scene" in s for s in steps))
    return experiment, steps, json.dumps(design, sort_keys=True)


def analyze_failed(plan, run):
    if (run / "probe.log").is_file():
        return True
    return plan["experiment"].get("part") == "B" and (run / "plan.json").is_file()


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf5(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf5",
    design="cf5_design",
    parts=("A", "B"),
    part_help=("CF5: part A (the cell tour: current location, containers) or B (the diagonal and sneaking); "
               "docs/cf5.md"),
    probe_parts=("A",),
    holds=True,
    scenes=True,
    caps_toggle=True,
    analyze_failed=analyze_failed,
    plan=plan,
    build_result=build_result,
    measures=("Confirmation batch 5: the current location after a cell load (refuted), containers with leveled "
              "lists read where they stand (vendor chests included) and in loaded cells, the diagonal and sneaking "
              "speeds (confirmed), each `observed` after CF3 or CF4, predicted at new points"),
    private_input=("`build/experiments/cf5.json` (its SHA-256 pinned; part A), `--probe` (part A); part B: none, "
                   "native Windows only"),
    run_line="python3 tools/run_experiment.py CF5 --part A --probe build/probe/osp_probe.pex  # then --part B (no probe)",
)
