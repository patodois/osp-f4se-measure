# SPDX-License-Identifier: MIT OR Apache-2.0
"""Bind an eight-point equivalence proof to saved observations and run inputs."""
import hashlib
import json
import math
from pathlib import Path
from analysis_common import actor_values, load_run
from e1_design import ROLES, make_design


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def ini_file(docs, name):
    """The INI of that name; on a case-sensitive file system (Linux, where the
    game made Fallout4.INI) the one file whose name matches without case."""
    exact = Path(docs)/name
    if exact.exists() or not Path(docs).is_dir():
        return exact
    found = [p for p in Path(docs).iterdir() if p.name.casefold() == name.casefold()]
    return found[0] if len(found) == 1 else exact


def context(plan, root):
    docs = Path(plan["documents"])
    source = sorted((root/"tools").glob("*.py"))
    return dict(plugin=plan["plugin_build_sha256"], save=digest(plan["save"]),
                provenance=digest(plan["provenance_file"]), profile=plan["profile"],
                settings_list=digest(Path(plan["game_directory"])/"Data/F4SE/Plugins/osp_measure_settings.txt"),
                ini={name:digest(ini_file(docs,name)) if ini_file(docs,name).exists() else None
                     for name in ("Fallout4.ini","Fallout4Prefs.ini","Fallout4Custom.ini")},
                harness={p.name:digest(p) for p in source})


def ready_projection(snapshot):
    settings=snapshot.get("game_settings",{})
    if (snapshot.get("schema_version",0)!=4 or snapshot.get("capture_mode")!="full"
        or settings.get("complete") is not True or not isinstance(settings.get("items"),list)):
        raise ValueError("validation requires full ready with completed name-list coverage")
    # SDK-unknown raw-u32 rows legitimately set values_complete=false. Preserve
    # that limit and compare the observed payload/diagnostics, not unused high
    # union bytes or process addresses. A miss is still a completed lookup.
    # A decoded string row's raw_u32 is the low half of a string pointer. On
    # native Windows the heap-allocated ones moved between two fresh sessions
    # (first live Windows validation, 2026-12-05: 211 rows, equal text); the
    # decoded text is the observation and is compared instead.
    def row_projection(row):
        keys=("name","lookup_completed","found","type","type_prefix","value","value_encoding","raw_u32","errors")
        pointer=row.get("type")=="string" and row.get("value_encoding")=="decoded"
        return {key:row.get(key) for key in keys if not (pointer and key=="raw_u32")}
    return dict(values_complete=settings.get("values_complete"),items=[row_projection(row) for row in settings["items"]])


def point_projection(snapshot, point, roles):
    rows=actor_values(snapshot,roles)
    if snapshot["player"].get("level") != point["level"]:
        raise ValueError("requested level was not applied")
    result={"level":point["level"],"attributes":{},"outcomes":{}}
    for role in ROLES:
        row=rows.get(role) or {}
        if row.get("base") != point["attributes"][role]:
            raise ValueError("requested base attribute was not applied: "+role)
        result["attributes"][role]={key:row.get(key) for key in ("base","current","maximum")}
    for role in ("health","action_points","carry_weight"):
        row=rows.get(role) or {}
        result["outcomes"][role]={key:row.get(key) for key in ("base","maximum")}
    for group in ("attributes","outcomes"):
        for row in result[group].values():
            if any(type(v) not in (int,float) or not math.isfinite(v) for v in row.values()):
                raise ValueError("missing/nonfinite E1 observation")
    return result


def initial_projection(snapshot,roles):
    rows=actor_values(snapshot,roles)
    # Use the same projection, without imposing experiment stimuli on the save.
    point=dict(level=snapshot["player"].get("level"),
               attributes={role:(rows.get(role) or {}).get("base") for role in ROLES})
    return point_projection(snapshot,point,roles)


def compare_runs(step, burst):
    a,pa,sa=load_run(step); b,pb,sb=load_run(burst)
    design=make_design("validation")
    plans=[json.loads((Path(p)/"plan.json").read_text()) for p in (step,burst)]
    if not a["success"] or not b["success"] or plans[0]["execution_mode"]!="step" or plans[1]["execution_mode"]!="burst":
        raise ValueError("validation runs must succeed in step and burst modes")
    if any(plan["experiment"].get("design")!=design for plan in plans) or pa!=pb:
        raise ValueError("validation design/provenance mismatch")
    if plans[0]["save"]!=plans[1]["save"] or plans[0]["token"]==plans[1]["token"]:
        raise ValueError("validation needs two fresh sessions loading the same save")
    if sa["ready"].get("session_id")==sb["ready"].get("session_id"):
        raise ValueError("validation reused a plugin session")
    ready=ready_projection(sa["ready"])
    if ready!=ready_projection(sb["ready"]):raise ValueError("ready settings changed between validation sessions")
    if initial_projection(sa["ready"],pa["actor_values"])!=initial_projection(sb["ready"],pb["actor_values"]):
        raise ValueError("initial player observations changed between validation sessions")
    expected={"ready"}|{p["id"] for p in design["points"]}
    if set(sa)!=expected or set(sb)!=expected:raise ValueError("validation capture count mismatch")
    for point in design["points"]:
        if point_projection(sa[point["id"]],point,pa["actor_values"])!=point_projection(sb[point["id"]],point,pb["actor_values"]):
            raise ValueError("step/burst E1 values differ at "+point["id"])
    return ready


def evidence_files(directory):
    directory=Path(directory)
    result=json.loads((directory/"result.json").read_text())
    files=["plan.json","result.json","provenance.json"]+[r["path"] for r in result["captures"]]
    return {name:digest(directory/name) for name in files}


def make_proof(step,burst,inputs):
    ready=compare_runs(step,burst)
    _,provenance,snapshots=load_run(step)
    return dict(passed=True,point_count=len(make_design("validation")["points"]),context=inputs,
                ready_settings=ready,ready_player=initial_projection(snapshots["ready"],provenance["actor_values"]),
                runs=[dict(path=str(Path(p).resolve()),files=evidence_files(p)) for p in (step,burst)])


def require_proof(path,inputs):
    try:
        proof=json.loads(Path(path).read_text())
        if proof.get("passed") is not True or proof.get("point_count")!=8 or proof.get("context")!=inputs:
            raise ValueError("validation context is stale or failed")
        for run in proof["runs"]:
            if evidence_files(run["path"])!=run["files"]:raise ValueError("validation evidence changed")
        if len(proof["runs"])!=2:raise ValueError("two validation runs required")
        ready=compare_runs(*(r["path"] for r in proof["runs"]))
        if ready!=proof["ready_settings"]:raise ValueError("validation ready evidence changed")
        _,provenance,snapshots=load_run(proof["runs"][0]["path"])
        if initial_projection(snapshots["ready"],provenance["actor_values"])!=proof["ready_player"]:
            raise ValueError("validation initial player evidence changed")
        return proof
    except (OSError,ValueError,KeyError,TypeError) as error:
        raise RuntimeError("E1 burst requires matching --validate-burst evidence: "+str(error)) from error
