# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21's declaration (docs/batches.md). Confirmation batch 21 (docs/cf21.md), design version 4: part E,
`effect_start_effects_v1` read with the probe's revision 3 HasEffect, part L, the lock rules, part S, the auto state, and part M, the rotation after a move. Its rows and decisions are fixed in
docs/cf21-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf21.json) are pinned in
cf21_design.py and checked by the harness before anything is launched. A Linux run is an observation labelled by
platform; native Windows decides.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf21.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF21 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf21":
        raise ValueError("a CF21 summary takes CF21 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf21.json").is_file():
        raise ValueError("a failed CF21 run is not judged (docs/cf21-preregistration.md)")
    a = json.loads((run / "analysis-cf21.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    d = a.get("e") or dict(a.get("s") or {}, **(a.get("l") or {})) or a.get("m") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), cells=d.get("cells"),
                cells_landed=d.get("cells_landed"), judged_effects=d.get("judged_effects"),
                judged_controls=d.get("judged_controls"), judged_with_lock=d.get("judged_with_lock"),
                judged_without_lock=d.get("judged_without_lock"), judged_inherited=d.get("judged_inherited"),
                disagreeing=(d.get("disagreeing") or []) + ((a.get("s") or {}).get("disagreeing") or [] if a.get("l") else []),
                **({"player_health_lowest": d["health"]["lowest"]} if d.get("health") else {}))
    native = platform == "windows"
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF21",
        question=("Confirmation batch 21, part T: part L's lock rules and part S's inherited auto state in one launch "
                  "(vm_lock_state_v1, walk_door_lock_record_closed_v1, vm_lock_state_event_v1, pex_auto_state_inherited_v1)."
                  if e["part"] == "T" else "Confirmation batch 21, part W: whether an actor's active magic effects at the "
                  "start are those of its start spells' entries without conditions (effect_start_effects_v1), read with "
                  "the probe's HasEffect at eleven cells." if e["part"] == "W" else
                  "Confirmation batch 21, part E: whether an actor's active magic effects at the start are those of its "
                  "start spells' entries without conditions (effect_start_effects_v1), read with the probe's HasEffect."
                  if e["part"] == "E" else "Confirmation batch 21, part L: lock state at first load and after a script's "
                  "Lock, and its lock events (vm_lock_state_v1, walk_door_lock_record_closed_v1, vm_lock_state_event_v1)."
                  if e["part"] == "L" else "Confirmation batch 21, part S: whether a script that declares no auto state "
                  "starts in its nearest ancestor's (pex_auto_state_inherited_v1), read with the probe's ScriptState."
                  if e["part"] == "S" else "Confirmation batch 21, part M: the rotation of a reference and of an actor "
                  "after a script's MoveTo, with and without the target's rotation asked (timeline_move_match_rotation_v1 "
                  "from design version 6; timeline_move_stored_rotation_v1, timeline_actor_stored_rotation_v1, "
                  "timeline_actor_target_rotation_v1)."),
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf21.py", decision_rules="docs/cf21-preregistration.md",
                     design="tools/cf21_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=[e["part"]], read_outs="the probe's user log (papyrus/osp_probe.psc, revision 3) and our second script's lock events",
                    start="the level-1 save, one fresh game process, never saved; one console load per cell"),
        models={e["part"]: part}, verdicts=a["verdicts"], negative_controls_pass=None,
        accepted_measurement=native,
        status=("decided on native Windows" if native else "observed under " + str(platform) + "; native Windows decides"),
        evidence_sha256={f"{e['part']}/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Rows appear by "
              "role only."))


BATCH = dict(
    name="cf21",
    design="cf21_design",
    parts=("E", "L", "S", "M", "T", "W"),
    part_help="CF21: part E (effect_start_effects_v1 with HasEffect), L (the lock rules), S (the auto state), M (the rotation after MoveTo), T (L then S in one launch) or W (E at eleven cells, Windows); design version 6; docs/cf21.md",
    hits_parts=("L", "T"),
    build_result=build_result,
    measures="Confirmation batch 21, parts E, L, S and M: magic effects at the start with the probe's HasEffect; lock state and lock events; inherited auto states; rotation after MoveTo",
    run_line="python3 tools/run_experiment.py CF21 --part E --probe build/probe/osp_probe.pex",
)
