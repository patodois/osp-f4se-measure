# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF26's declaration (docs/batches.md). Confirmation batch 26 (docs/cf26.md), design version 1: part R, the known
cases (K4) and then the four rules the probe's revision 4 reaches (vm_activation_blocked_state_v1,
vm_furniture_in_use_v1, vm_sit_state_v1, vm_keyword_runtime_v1), at interior cells only, in one launch; part K4, the
known cases at the save's place alone. Its rows and decisions are fixed in docs/cf26-preregistration.md, whose SHA-256
and the private input's (build/experiments/cf26.json) are pinned in cf26_design.py and checked by the harness before
anything is launched. A Linux run is an observation labelled by platform; native Windows decides.
"""
import json

EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf26.json")


def build_result(runs, platform, harness_commit, date):
    from harness_result import FORMAT, digest, _cf4_words  # inside the function: the declaration stays light
    if len(runs) != 1:
        raise ValueError("a CF26 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf26":
        raise ValueError("a CF26 summary takes CF26 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf26.json").is_file():
        raise ValueError("a failed CF26 run is not judged (docs/cf26-preregistration.md)")
    a = json.loads((run / "analysis-cf26.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    k4 = a.get("k4") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), cells=a.get("cells"),
                cells_landed=a.get("cells_landed"), known_cases=k4.get("verdict"),
                judged={k: {n: v for n, v in (a.get(k) or {}).items() if n.startswith("judged_")} for k in ("a", "k", "s", "f")},
                disagreeing={k: (a.get(k) or {}).get("disagreeing") for k in ("a", "k", "s", "f")},
                player_rads_highest=(a.get("rads") or {}).get("highest"))
    native = platform == "windows"
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF26",
        question=("Confirmation batch 26, part R: the probe's known cases and then a reference's blocked activation, "
                  "furniture in use, an actor's sit state and a keyword removed at run time (vm_activation_blocked_state_v1, "
                  "vm_furniture_in_use_v1, vm_sit_state_v1, vm_keyword_runtime_v1), at interior cells."
                  if e["part"] == "R" else "Confirmation batch 26, part K4: the probe's revision 4 known cases at the save's place."),
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf26.py", decision_rules="docs/cf26-preregistration.md",
                     design="tools/cf26_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=[e["part"]], read_outs="the probe's user log (papyrus/osp_probe.psc, revision 4)",
                    start="the level-1 save, one fresh game process, never saved; one console load per cell"),
        models={e["part"]: part}, verdicts=a["verdicts"], negative_controls_pass=None,
        accepted_measurement=native,
        status=("decided on native Windows" if native else "observed under " + str(platform) + "; native Windows decides"),
        evidence_sha256={f"{e['part']}/{n}": digest(run / n) for n in EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Rows appear by "
              "role only."))


BATCH = dict(
    name="cf26",
    design="cf26_design",
    parts=("R", "K4"),
    part_help="CF26: part R (the known cases, then the four rules of the probe's revision 4, interior cells) or K4 (the known cases alone); design version 1; docs/cf26.md",
    build_result=build_result,
    measures="Confirmation batch 26, parts R and K4: blocked activation, furniture in use, sit state and a keyword removed at run time, with the probe's revision 4",
    run_line="python3 tools/run_experiment.py CF26 --part R --probe build/probe/osp_probe.pex",
)
