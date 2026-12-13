# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF6's analysis (docs/cf6-preregistration.md): writes analysis-cf6.json in a run folder. Part A: the rank rule
and the reading of one removal, from the player's shots, a point judged on its hits alone (at least MIN_HITS that
agree; a shot below MISS_BELOW missed). Part B: the never-opened containers' reads and placed copies: the draw kept
within a run, the listing fixed by the record, the templated part drawn per placed reference, the fixed-only
control. Names stay out: containers and cases by role. usage: analyze_cf6.py RUN"""
import hashlib
import json
import re
from pathlib import Path
import statistics
import sys

import analyze_pk1 as K
from analyze_cf2 import container_read
from analyze_it1 import probe_lines
from experiment_core import write_json
import cf6_design as D

WEIGHT_TOL = 0.01      # two weight reads of one holder agree within this (CF2: printed to 1e-6, float sums)
NEEDED_RANK = 5        # judged rank points of 7
NEEDED_LISTINGS = 10   # judged listings of the templated holders' reads
MIN_COPIES = 6         # valid copies of a templated base for its copies case


def _verdict(n, enough, wrong):
    return "refuted" if wrong else "confirmed" if n >= enough else "inconclusive"


# ---------------------------------------------------------------------------------------------------- part A

def point(run, case):
    """(value, reason): the median of a point's hits, or None with the reason it is left out."""
    s = run.shots.get(case)
    if not s or len(s["losses"]) < D.SHOTS:
        return None, "fewer shots than asked"
    hits = sorted(x for x in s["losses"] if x >= D.MISS_BELOW)
    if len(hits) < D.MIN_HITS:
        return None, f"{len(hits)} hit(s) of {D.SHOTS}"
    mid = statistics.median(hits)
    if hits[-1] - hits[0] > K.SHOT_SPREAD * mid + K.ABS_TOL:
        return None, "the hits of the point disagree: " + ", ".join(f"{x:.4f}" for x in hits)
    dr = s["back"].get("dr", {})
    if dr.get("read") is None or abs(dr["read"] - dr["asked"]) > 0.01:
        return None, "the victim's resistance was not read back"
    return mid, None


def rank_values(inputs):
    return [e["value"] for e in sorted(inputs["perks"]["rank"]["entries"], key=lambda e: e["rank"]) if e["point"] == 35]


def rank_predictions(l0, v, n):
    prod = 1.0
    for x in v[:n]:
        prod *= x
    return dict(equal=l0 * v[n - 1], same=l0 * v[0], cumulative=l0 * prod, none=l0)


def judge(observed, preds):
    fits = sorted(k for k, p in preds.items() if abs(observed - p) <= K.tol(p))
    return fits


def part_a(run):
    inputs = run.inputs
    v = rank_values(inputs)
    out = dict(points={})
    for case in [r["case"] for r in run.reads if r.get("question") == "shots"]:
        val, why = point(run, case)
        s = run.shots.get(case) or {}
        out["points"][case] = dict(losses=[round(x, 4) for x in s.get("losses", [])], value=val, skip=why,
                                   hits=sum(1 for x in s.get("losses", []) if x >= D.MISS_BELOW))
    l0 = out["points"]["control_start"]["value"]
    out["control"] = l0
    rules = {}
    if l0 is None:
        rules[D.RULES["rank"]] = dict(verdict="inconclusive", reason="no control at the start: " +
                                      str(out["points"]["control_start"]["skip"]))
        rules[D.RULES["removal"]] = dict(verdict="inconclusive", reason="no control at the start")
        out["rules"] = rules
        return out
    cases = {}
    for name, n, route in [(f"rank_{k}", k, "probe") for k in range(1, D.RANK_GIVES + 1)] + \
                          [(f"rank_console_{k}", k, "console") for k in range(1, D.CONSOLE_GIVES + 1)]:
        p = out["points"][name]
        preds = rank_predictions(l0, v, n)
        skip = p["skip"] or run.held_ok(name, ["rank"])
        c = dict(gives=n, route=route, predictions={k: round(x, 4) for k, x in preds.items()}, observed=p["value"],
                 judged=skip is None, skip=skip)
        if skip is None:
            c["fits"] = judge(p["value"], preds)
            c["agrees"] = "equal" in c["fits"]
        cases[name] = c
    judged = [c for c in cases.values() if c["judged"]]
    wrong = [k for k, c in cases.items() if c["judged"] and not c["agrees"]]
    others = {m: [k for k, c in cases.items() if c["judged"] and m not in c["fits"]] for m in ("same", "cumulative", "none")}
    separated = all(others.values())
    rules[D.RULES["rank"]] = dict(engine="equal", verdict=_verdict(len(judged), NEEDED_RANK, wrong) if separated or wrong
                                  else "inconclusive", judged=len(judged), needed=NEEDED_RANK, refuted_by=wrong,
                                  alternatives_rejected_by=others, cases=cases)
    rem = {}
    for name, gives in (("rank_removed_once", D.RANK_GIVES), ("rank_console_removed_once", D.CONSOLE_GIVES)):
        p = out["points"][name]
        preds = dict(gone=l0, rank_down=l0 * v[gives - 2])
        c = dict(gives=gives, predictions={k: round(x, 4) for k, x in preds.items()}, observed=p["value"],
                 judged=p["skip"] is None, skip=p["skip"])
        if c["judged"]:
            c["fits"] = judge(p["value"], preds)
        rem[name] = c
    j = [c for c in rem.values() if c["judged"]]
    gone = [c for c in j if c["fits"] == ["gone"]]
    down = [c for c in j if c["fits"] == ["rank_down"]]
    rv = "gone" if len(j) == 2 and len(gone) == 2 else "rank_down" if len(j) == 2 and len(down) == 2 else \
         "mixed" if gone and down else "inconclusive"
    rules[D.RULES["removal"]] = dict(predicted="gone", reading=rv, verdict="confirmed" if rv == "gone" else
                                     "refuted" if rv in ("rank_down", "mixed") else "inconclusive", cases=rem)
    controls = {k: dict(observed=out["points"][k]["value"], skip=out["points"][k]["skip"],
                        agrees=None if out["points"][k]["value"] is None else
                        abs(out["points"][k]["value"] - l0) <= K.tol(l0))
                for k in ("control_after_takes", "control_end")}
    out["controls_reported"] = controls
    out["rules"] = rules
    return out


def analyse_a(run_dir, plan):
    run = K.Run(run_dir)
    e = plan["experiment"]
    result = _head(plan, "A")
    if run.log_bytes is None:
        return dict(result, probe_log=None, reason="no probe log in the run")
    result["probe_log"] = dict(sha256=hashlib.sha256(run.log_bytes).hexdigest(), bytes=len(run.log_bytes),
                               calls=len(e["reads"]), answered=sum(1 for r in e["reads"] if run.found.get(r["tag"])))
    result["events"] = {k: len(v) for k, v in run.evs.items()} if isinstance(run.evs, dict) else None
    a = part_a(run)
    result.update(points=a["points"], control=a.get("control"), controls_reported=a.get("controls_reported"),
                  verdicts=a["rules"])
    return result


# ---------------------------------------------------------------------------------------------------- part B

def found_id(lines):
    """The form ID on a `found` line as 32 unsigned bits. A reference placed during the run has the 0xFF index,
    which Papyrus prints as a negative number; CF2's container_read takes digits only and so read every placed copy
    in CF6 part B as not found. Repaired after that run: the run's verdicts stay those of the pinned analysis, and
    this reading is reported, not judged (docs/cf6.md)."""
    for kind, words in lines:
        if kind == "found" and words and re.fullmatch(r"-?[0-9]+", words[0]):
            return int(words[0]) & 0xFFFFFFFF
    return None


def same_totals(a, b):
    return abs(a["weight"] - b["weight"]) <= WEIGHT_TOL and a["value"] == b["value"]


def part_b(found, reads, inputs):
    by_role = {c["role"]: c for c in inputs["containers"]}
    rows = []
    for r in reads:
        if r.get("question") not in ("stand", "copy"):
            continue
        c = by_role[r["container"]]
        x = container_read(found.get(r["tag"], []))
        x["found"] = found_id(found.get(r["tag"], []))
        row = dict(container=r["container"], question=r["question"], phase=r.get("phase"), copy=r.get("copy"),
                   answered=x["answered"], w_fixed=r["w_fixed"], v_fixed=r["v_fixed"])
        if r["question"] == "stand":
            want = (inputs["plugins"][c["plugin"]] << 24) | c["ref"]
            row["found_own"] = x["found"] == want
        else:
            row["found_own"] = x["found"] is not None and x["found"] >> 24 == 0xFF   # placed in the run
        if x["answered"]:
            row.update(weight=x["weight"], value=x["value"], excess_weight=round(x["weight"] - r["w_fixed"], 4),
                       excess_value=x["value"] - r["v_fixed"])
            lst = x.get("listing")
            row["listed"] = None if lst is None else len(lst)
            row["listing_equals_record"] = None if not lst else lst == D.entries_by_form(inputs, c)
        row["valid"] = row["answered"] and row["found_own"]
        rows.append(row)
    V = {}
    # kept within a run: the start and end reads where each stands
    kept = {}
    for role in D.ROLES_B:
        s = [x for x in rows if x["container"] == role and x["question"] == "stand" and x["valid"]]
        if len(s) == 2:
            kept[role] = dict(judged=True, agrees=same_totals(s[0], s[1]),
                              reads=[(x["weight"], x["value"]) for x in s])
        else:
            kept[role] = dict(judged=False, skip="not both reads valid")
    j = [k for k in kept.values() if k["judged"]]
    V[D.RULES["kept"]] = dict(verdict=_verdict(len(j), 3, [r for r, k in kept.items() if k["judged"] and not k["agrees"]]),
                              judged=len(j), needed=3, cases=kept)
    # the listing fixed by the record (templated holders: every valid read that lists)
    lst = [x for x in rows if x["container"] != "f1" and x["valid"] and x.get("listing_equals_record") is not None]
    V[D.RULES["listing"]] = dict(verdict=_verdict(len(lst), NEEDED_LISTINGS,
                                                  [i for i, x in enumerate(lst) if not x["listing_equals_record"]]),
                                 judged=len(lst), needed=NEEDED_LISTINGS,
                                 unlisted=sum(1 for x in rows if x["container"] != "f1" and x["valid"] and
                                              x.get("listing_equals_record") is None),
                                 disagree=[dict(container=x["container"], question=x["question"], copy=x["copy"],
                                                listed=x["listed"]) for x in lst if not x["listing_equals_record"]])
    # drawn per placed reference: distinct totals among a templated base's copies
    cop = {}
    for role in ("t1", "t2", "t3"):
        cs = [x for x in rows if x["container"] == role and x["question"] == "copy" and x["valid"]]
        distinct = sorted({(round(x["weight"], 2), x["value"]) for x in cs})
        cop[role] = dict(valid=len(cs), distinct=len(distinct), judged=len(cs) >= MIN_COPIES and role != "t3",
                         reading=None if len(cs) < MIN_COPIES else "per_reference" if len(distinct) > 1 else "per_base",
                         excess_weight=[x["excess_weight"] for x in cs], excess_value=[x["excess_value"] for x in cs])
    j = [c for c in cop.values() if c["judged"]]
    V[D.RULES["copies"]] = dict(predicted="per_reference", verdict=_verdict(len(j), 2, [r for r, c in cop.items()
                                if c["judged"] and c["reading"] != "per_reference"]), judged=len(j), needed=2,
                                cases=cop, reported=["t3"])
    # the fixed-only control: every valid read equals the record's sums
    f = [x for x in rows if x["container"] == "f1" and x["valid"]]
    bad = [i for i, x in enumerate(f) if not (abs(x["excess_weight"]) <= WEIGHT_TOL and x["excess_value"] == 0)]
    V[D.RULES["control"]] = dict(verdict=_verdict(len(f), D.CONTROL_COPIES + 1, bad), judged=len(f),
                                 needed=D.CONTROL_COPIES + 1, disagree=[f[i] for i in bad])
    return rows, V


def analyse_b(run, plan):
    e = plan["experiment"]
    reads, inputs = e["reads"], e["inputs"]
    result = _head(plan, "B")
    log = run / "probe.log"
    if not log.is_file():
        return dict(result, probe_log=None, reason="no probe log in the run")
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    rows, V = part_b(found, reads, inputs)
    result.update(reads=rows, verdicts=V)
    return result


# ---------------------------------------------------------------------------------------------------- both

def _head(plan, part):
    e = plan["experiment"]
    return dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                "docs/cf6-preregistration.md", part=part, design_sha256=e["design_sha256"],
                design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                inputs_sha256=e.get("inputs_sha256"))


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    result = analyse_a(run, plan) if plan["experiment"]["part"] == "A" else analyse_b(run, plan)
    write_json(run / "analysis-cf6.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf6.py RUN")
    a = analyse(argv[0])
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items() if isinstance(x, dict) and "verdict" in x}
    p = a.get("probe_log") or {}
    print(f"CF6 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
