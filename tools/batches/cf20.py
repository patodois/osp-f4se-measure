# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF20's declaration (docs/batches.md). Confirmation batch 20 (docs/cf20.md), design version 4: part K, the known cases
of the probe's revision 3 (docs/probe-reads.md), each new call and closed-list change read once before any rule depends
on it (Fall dropped after versions 1 and 2); part W, the Windows launch: part K's checks plus the removeitem half of
inventory_set_by_caller_v1 and three ammunition rules by AM2's tests. Its checks are fixed in docs/cf20-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf20.json) are pinned in cf20_design.py and checked by the harness before anything is launched.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf20.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF20 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf20":
        raise ValueError("a CF20 summary takes CF20 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf20.json").is_file():
        raise ValueError("a failed CF20 run is not judged (docs/cf20-preregistration.md)")
    a = json.loads((run / "analysis-cf20.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                checks={k: x["result"] for k, x in a["checks"].items()}, revision_3=a["revision_3"])
    w = a.get("w")
    if w:
        part.update(removeitem_judged=w["set_by_caller"]["judged_per_removal"],
                    removeitem_disagreeing=w["set_by_caller"]["disagreeing"],
                    first_forms_not_separated=w["first_forms"]["rule"]["not_separated"],
                    ammo_cases={c["case"]: c.get("verdict") for c in w["two_draws"]["cases"] + w["actor_own"]["cases"]})
    native = platform == "windows"
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF20",
        question=f"Confirmation batch 20, part {e['part']}: the known cases of the probe's revision 3 (its reads, lock watcher, "
                 "three named changes and the console's removeitem and weather read), before any rule depends on them"
                 + ("; with the removeitem half of inventory_set_by_caller_v1, a weapon's ammunition given with it from a "
                    "list and directly (inventory_weapon_ammo_two_draws_v1), maximum-count lists "
                    "(inventory_leveled_max_count_first_forms_v1) and an actor's own weapon's ammunition "
                    "(inventory_weapon_ammo_actor_own_v1)." if e["part"] == "W" else "."),
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf20.py", decision_rules="docs/cf20-preregistration.md",
                     design="tools/cf20_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=[e["part"]], read_outs="the probe's user log (papyrus/osp_probe.psc, revision 3) and our second "
                    "script's lock events (papyrus/osp_hits.psc)" + ("; inventories after the probe's Draws into empty "
                    "containers and of actors it placed (PlacedMany)" if e["part"] == "W" else ""),
                    start="the level-1 save, one fresh game process, never saved; one cell load by the console"),
        models={e["part"]: part}, verdicts=a.get("verdicts") or {}, negative_controls_pass=None,
        accepted_measurement=bool(w) and native,
        status=(f"probe revision 3 known cases: {a['revision_3']}; no rule judged" if not w else
                f"probe revision 3 known cases: {a['revision_3']}; rules "
                + ("decided on native Windows" if native else "observed under " + str(platform) + "; native Windows decides")),
        evidence_sha256={f"{e['part']}/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


BATCH = dict(
    name="cf20",
    design="cf20_design",
    parts=("K", "W"),
    part_help="CF20: part K (the probe's revision 3 known cases) or W (part K with the removeitem rows and the ammunition, the Windows launch); design version 4; docs/cf20.md",
    hits_parts=("K", "W"),
    build_result=build_result,
    measures=("Confirmation batch 20, part K: the probe's revision 3 calls and the console's removeitem and weather "
              "read against known cases (no rule judged); part W: the same with removeitem and the ammunition rules"),
    run_line="python3 tools/run_experiment.py CF20 --part K --probe build/probe/osp_probe.pex",
)
