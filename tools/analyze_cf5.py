#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF5 analysis (docs/cf5.md): one part's run against the predictions and decision criteria fixed in
docs/cf5-preregistration.md before it.

    python3 tools/analyze_cf5.py RUN

Part A reads the probe's log (CF4's readers); part B reads node dumps and hold times (CF3's and M1's readers).
Writes RUN/analysis-cf5.json. Records appear by their roles in the private input (tour cells c01..., containers
u01..., v01... and l01...), never by form ID or name. Standard library only.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_cf4 import ask_words, container_read, weight_agrees, readings
from analyze_cf3 import segment_rows, line
from analyze_m1 import camera, load
from experiment_core import write_json
import cf3_design
import cf4_design as P4
import cf5_design as D


def _verdict(n, enough, wrong, separated=True):
    """refuted when any judged case disagrees; confirmed when none does, enough were judged and the run told the
    prediction from its alternatives; else inconclusive."""
    return "refuted" if wrong else "confirmed" if n >= enough and separated else "inconclusive"


# ---------------------------------------------------------------------------------------------------- part A

def drawn_reading(c, r):
    """The rule `inventory_loaded_container_listing_sums_cf4_v1` for one read: the listing holds the record's fixed
    entries, every other form one its lists can give, and weight and value are the listing's sums (the zero class
    weighed 0); an empty listing reads 0 and 0."""
    listing = r.get("listing")
    if listing is None:
        return False
    fixed = Counter()
    stats = {}
    for x in c["fixed"]:
        fixed[x["id"]] += x["count"]
        stats[x["id"]] = (x["weight"], x["value"], x["zero"])
    for k, x in c["leaves"].items():
        stats.setdefault(int(k), tuple(x))
    if any(listing.get(f, 0) < n for f, n in fixed.items()):
        return False
    extra = {f for f, n in listing.items() if n > fixed.get(f, 0)}
    if any(str(f) not in c["leaves"] for f in extra) or any(f not in stats for f in listing):
        return False
    lw = sum(n * stats[f][0] for f, n in listing.items() if not stats[f][2])
    lv = sum(n * stats[f][1] for f, n in listing.items())
    return weight_agrees(r["weight"], lw) and r["value"] == lv


def part_a(found, reads, inputs):
    cs = {c["role"]: c for c in inputs["containers"]}
    cell_ok, cells, previous = {}, [], 0
    conts = []
    for rd in reads:
        q = rd.get("question")
        lines = found.get(rd["tag"], [])
        if q == "cell":
            a = ask_words(lines)
            cell_ok[rd["cell"]] = bool(a and a[1] == 1 and a[2] == rd["expect_cell"])
        elif q == "location":
            t = next(x for x in inputs["tour"] if x["role"] == rd["cell"])
            a = ask_words(lines)
            row = dict(cell=rd["cell"], why=rd["why"], features=rd["features"], in_cell=cell_ok.get(rd["cell"], False),
                       answered=a is not None)
            row["judged"] = row["in_cell"] and row["answered"]
            if a is not None:
                tt = dict(t, chain=rd["chain"])
                row["outcome"] = P4.location_outcome(a[2], tt, previous)
                row["candidates"] = {k: a[2] == P4.predicted_location(k, tt, previous) for k in P4.LOCATION_CANDIDATES}
                row["in_root_location"] = a[1] if not rd["chain"] else None
                previous = a[2]
            cells.append(row)
        elif q == "container":
            c = cs[rd["container"]]
            r = container_read(lines)
            row = dict(container=c["role"], group=rd["group"], loaded=rd["loaded"], units=rd["units"],
                       entries=rd["entries"], fixed_nonzero=D.fixed_nonzero(c), answered=r["answered"],
                       weight=r.get("weight"), value=r.get("value"),
                       listed=None if r.get("listing") is None else sum(r["listing"].values()))
            if rd["loaded"]:
                row["found_own"] = r["found"] == rd["expect_ref"]
                row["in_cell"] = cell_ok.get(rd["cell"], False)
                row["judged"] = r["answered"] and row["found_own"] and row["in_cell"]
            else:
                row["judged"] = r["answered"]
            if row["judged"]:
                row["readings"] = readings(c, rd, r)
                if rd["loaded"]:
                    row["agrees"] = drawn_reading(c, r)
                else:
                    row["predicted"] = [rd["predicted_weight"], rd["predicted_value"]]
                    row["agrees"] = weight_agrees(r["weight"], rd["predicted_weight"]) and r["value"] == rd[
                        "predicted_value"] and not row["listed"]
            conts.append(row)
    out = {}
    # a1: the current location after a console load.
    jl = [r for r in cells if r["judged"] and "candidates" in r]
    radius = [r for r in jl if r["why"] == "radius"]
    holds = {k: sum(r["candidates"][k] for r in jl) for k in P4.LOCATION_CANDIDATES}
    out["current_location"] = dict(
        rule=D.RULES["location"], judged=len(jl), radius_cells_judged=len(radius), cells=cells,
        outcomes=dict(Counter(r["outcome"] for r in jl)), candidates_hold=holds,
        fails={k: [r["cell"] for r in jl if not r["candidates"][k]] for k in P4.LOCATION_CANDIDATES},
        verdict=_verdict(len(jl), D.MIN_PLACES, any(not r["candidates"]["radius_parent"] for r in jl),
                         separated=bool(radius)))
    # a2: containers read where they stand, ordinary and vendor chests.
    st = [r for r in conts if not r["loaded"]]
    js = [r for r in st if r["judged"]]
    per = {g: [r for r in js if r["group"] == g] for g in ("u", "v")}
    apart = [r for r in js if r["units"] != r["entries"]]
    nonzero = [r for r in js if r["fixed_nonzero"]]
    enough = len(per["u"]) >= D.MIN_PLAIN and len(per["v"]) >= D.MIN_VENDOR
    out["containers_standing"] = dict(
        rule=D.RULES["unloaded"], listed=len(st), judged=len(js), judged_by_group={g: len(v) for g, v in per.items()},
        units_apart_judged=len(apart), fixed_nonzero_judged=len(nonzero),
        disagree={g: [r["container"] for r in v if not r["agrees"]] for g, v in per.items()},
        readings_hold={k: sum(r["readings"][k] for r in js) for k in P4.CONTAINER_READINGS}, rows=st,
        verdict=_verdict(len(js), D.MIN_PLAIN + D.MIN_VENDOR, any(not r["agrees"] for r in js),
                         separated=enough and len(apart) >= D.MIN_UNITS_APART and len(nonzero) >= D.MIN_FIXED_NONZERO))
    # a3: containers of the loaded cells.
    lo = [r for r in conts if r["loaded"]]
    jlo = [r for r in lo if r["judged"]]
    listed = [r for r in jlo if r["listed"]]
    out["containers_loaded"] = dict(
        rule=D.RULES["loaded"], listed=len(lo), judged=len(jlo), listing_something=len(listed),
        empty=sum(1 for r in jlo if not r["listed"]), disagree=[r["container"] for r in jlo if not r["agrees"]],
        readings_hold={k: sum(r["readings"][k] for r in jlo) for k in P4.CONTAINER_READINGS}, rows=lo,
        verdict=_verdict(len(jlo), D.MIN_LOADED, any(not r["agrees"] for r in jlo),
                         separated=len(listed) >= D.MIN_LISTED))
    return out


def analyse_a(run, plan):
    e = plan["experiment"]
    reads, inputs = e["reads"], e["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf5-preregistration.md", part="A", design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        return dict(result, probe_log=None, reason="no probe log in the run")
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")))
    players = [found.get(r["tag"], []) for r in reads if r.get("question") == "where"]
    result["player_levels"] = [int(float(w[6])) if l and l[0][0] == "player" and len(w := l[0][1]) == 7
                               and NUMBER.fullmatch(w[6]) else None for l in players]
    result["verdicts"] = part_a(found, reads, inputs)
    return result


# ---------------------------------------------------------------------------------------------------- part B

def key_set(rows, key, block, pred, tol, offset):
    out = line([r for r in rows if r["block"] == block and r["keys_name"] == key])
    if out.get("judged"):
        out["relative_error"] = out["speed"] / pred - 1
        off = [((x - offset) + 180) % 360 - 180 for x in out.get("bearing_minus_heading_deg", [])]
        out["bearing_error_deg"] = sorted(off)[len(off) // 2] if off else None
        out["within"] = abs(out["relative_error"]) <= tol["per_keys"] and (
            out["bearing_error_deg"] is not None and abs(out["bearing_error_deg"]) <= tol["bearing_deg"])
    return out


def gait_rule(rows, block, keys, pred, design, minimum, taken=None):
    tol = design["tolerance"]
    sets = {k: key_set(rows, k, block, pred, tol, design["offsets"][k]) for k in keys}
    judged = [k for k in keys if sets[k].get("judged")]
    out = dict(predicted=pred, key_sets=sets, judged_key_sets=len(judged), needed=minimum)
    if judged:
        xs = [[r["held_s"] for r in rows if r["block"] == block and r["keys_name"] == k and r.get("accepted")] for k in judged]
        ys = [[r["distance"] for r in rows if r["block"] == block and r["keys_name"] == k and r.get("accepted")] for k in judged]
        pooled = cf3_design.pooled_slope(xs, ys)
        out.update(pooled_speed=pooled, pooled_relative_error=pooled / pred - 1)
    if taken is not None and not taken(out):
        return dict(out, verdict="inconclusive", refuted_by=[], reason="the gait or state the block needs did not take")
    wrong = [k for k in judged if not sets[k]["within"]]
    pooled_wrong = bool(judged) and abs(out["pooled_relative_error"]) > tol["pooled"]
    out["refuted_by"] = wrong + (["pooled"] if pooled_wrong else [])
    out["verdict"] = "refuted" if out["refuted_by"] else "confirmed" if len(judged) >= minimum else "inconclusive"
    return out


def combine(*verdicts):
    return "refuted" if "refuted" in verdicts else "confirmed" if all(v == "confirmed" for v in verdicts) else "inconclusive"


def analyse_b(run, plan):
    e = plan["experiment"]
    design = e["design"]
    _, events, dumps, scenes = load(run)
    rows = segment_rows(design, events, dumps)
    pred, tol = design["predicted"], design["tolerance"]
    dumps_b = {}
    for name in list(design["sneak_dumps"]) + ["rest_start", "rest_a", "rest_b", "rest_end"]:
        if name not in scenes:
            dumps_b[name] = dict(present=False)
            continue
        c = camera(scenes[name])
        c["present"] = True
        c["sneaking"] = "offset" in c and c["offset"][2] < design["sneak_taken_eye"]
        dumps_b[name] = c
    sneaking = lambda *names: all(dumps_b[n].get("sneaking") for n in names)
    diag = {g: gait_rule(rows, "diagonal_" + g, cf5_keys("diagonal"), pred[g], design, design["min_diagonals"],
                         taken=None if g == "run" else
                         (lambda o: "pooled_speed" not in o or o["pooled_speed"] < design["walk_taken"] * pred["run"]))
            for g in ("run", "walk")}
    sneak = {}
    for g, names in (("run", ("sneak_a", "sneak_b")), ("walk", ("sneak_b", "sneak_c"))):
        def taken(o, g=g, names=names):
            ok = sneaking(*names)
            if g == "walk" and "pooled_speed" in o:
                ok = ok and o["pooled_speed"] < design["sneak_walk_taken"]
            return ok
        sneak[g] = gait_rule(rows, "sneak_" + g, cf5_keys("sneak"), pred["sneak_" + g], design,
                             design["min_sneak_directions"], taken=taken)
    judged_eye = [n for n in design["sneak_dumps"] if dumps_b[n].get("sneaking") and dumps_b[n].get("camera_complete")]
    wrong_eye = [n for n in judged_eye if not (abs(dumps_b[n]["offset"][2] - pred["sneak_eye"]) <= tol["eye"]
                                               and dumps_b[n]["horizontal_offset"] <= tol["eye_horizontal"])]
    eye = dict(predicted=pred["sneak_eye"], tolerance=tol["eye"], judged=len(judged_eye), disagree=wrong_eye,
               verdict="refuted" if wrong_eye else "confirmed" if len(judged_eye) >= design["min_sneak_dumps"] else
               "inconclusive")
    verdicts = dict(diagonal=dict(rule=design["rules"]["diagonal"], run=diag["run"], walk=diag["walk"],
                                  verdict=combine(diag["run"]["verdict"], diag["walk"]["verdict"])),
                    sneak=dict(rule=design["rules"]["sneak"], run=sneak["run"], walk=sneak["walk"], eye=eye,
                               verdict=combine(sneak["run"]["verdict"], sneak["walk"]["verdict"], eye["verdict"])))
    outcome = json.loads((run / "result.json").read_text()) if (run / "result.json").is_file() else {}
    return dict(method="node dumps and hold times (CF3's readers); predictions and decision criteria in "
                "docs/cf5-preregistration.md", part="B", design_sha256=e["design_sha256"],
                design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                movement_sha256=design.get("sha256"), run_succeeded=outcome.get("success"),
                verdicts=verdicts, camera_dumps=dumps_b, segments=rows)


def cf5_keys(kind):
    return D.DIAGONALS if kind == "diagonal" else D.DIRECTIONS


# ---------------------------------------------------------------------------------------------------- both

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    result = analyse_a(run, plan) if plan["experiment"]["part"] == "A" else analyse_b(run, plan)
    write_json(run / "analysis-cf5.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf5.py RUN")
    a = analyse(argv[0])
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items() if isinstance(x, dict) and "verdict" in x}
    if a["part"] == "A":
        p = a.get("probe_log") or {}
        print(f"CF5 part A: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    else:
        n = sum(1 for r in a["segments"] if r.get("accepted"))
        print(f"CF5 part B: {n} of {len(a['segments'])} segments accepted; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
