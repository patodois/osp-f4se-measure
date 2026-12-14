# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF22's analysis (docs/cf22-preregistration.md), one run: each placed actor's RefInfo against its record's position;
each container's Holds of its record's fixed entries and of the control item, and its listing (Inventory); QuestState
of the quests with DNAM bit 0 (judged), of those whose start-up fragment stops a quest (reported) and of quests without
the bit (controls, reported). Verdicts by the pre-registered protocol. Records appear by role, never by form ID or name.
usage: analyze_cf22.py RUN"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

import analyze_cf16
from analyze_it1 import INTEGER, NUMBER, inventory_words, probe_lines
from experiment_core import write_json
import cf22_design as D


def line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def holds(found, read):
    w = line(found, read, "holds")
    return int(w[0]) if w and len(w) == 2 and INTEGER.fullmatch(w[0]) else None


def listing(found, read):
    """The forms the Inventory line lists, or None when unanswered or malformed."""
    w = line(found, read, "inventory")
    if not w or len(w) < 4 or w[0] not in ("0", "1") or not NUMBER.fullmatch(w[1]):
        return None
    entries = inventory_words(w[3:], w[0] == "1")
    return None if entries is None else [e[0] & 0xFFFFFFFF for e in entries]


def verdict(key, judged, disagree):
    if D.REFUTE_AT[key] is not None and disagree >= D.REFUTE_AT[key]:
        return "refuted"
    return "confirmed" if not disagree and judged >= D.MIN[key] else "inconclusive"


def actors(found, reads):
    out = dict(cases=0, judged=0, disagree=0, unanswered=0, other_ref=0, within_1=0, loaded=0, disabled=0,
               largest_axis=None, disagreeing=[])
    worst = 0.0
    for r in reads:
        if r.get("question") != "actor":
            continue
        out["cases"] += 1
        got = analyze_cf16.items(found, r)
        if got is None or None in got["pos"]:
            out["unanswered"] += 1
            continue
        if got["form"] != r["expect_ref"]:
            out["other_ref"] += 1
            continue
        out["judged"] += 1
        out["loaded"] += got["loaded"] == 1
        out["disabled"] += got["disabled"] == 1
        d = max(abs(a - b) for a, b in zip(got["pos"], r["pos"]))
        worst = max(worst, d)
        if d > D.POS_TOL[0]:
            out["disagree"] += 1
            out["within_1"] += d <= D.POS_TOL[1]
            out["disagreeing"].append(dict(role=r["role"], axis_max=round(d, 3), loaded=got["loaded"]))
    out["largest_axis"] = round(worst, 3) if out["judged"] else None
    out["verdict"] = verdict("position", out["judged"], out["disagree"])
    return out


def containers(found, reads):
    by = defaultdict(lambda: dict(holds=[], listing=None, answered=True))
    for r in reads:
        if r.get("question") == "holds":
            by[r["container"]]["holds"].append((r, holds(found, r)))
        elif r.get("question") == "listing":
            by[r["container"]]["listing"] = (r, listing(found, r))
    rec = dict(cases=0, judged=0, disagree=0, unanswered=0, controls=0, controls_zero=0, disagreeing=[])
    uno = dict(cases=0, judged=0, disagree=0, unanswered=0, listed_fixed=0, listing_empty=0, disagreeing=[])
    for role, c in by.items():
        for r, n in c["holds"]:
            rec["cases"] += 1
            if n is None:
                rec["unanswered"] += 1
                continue
            rec["judged"] += 1
            if r.get("control"):
                rec["controls"] += 1
                rec["controls_zero"] += n == 0
            if n != r["count"]:
                rec["disagree"] += 1
                rec["disagreeing"].append(dict(container=role, control=bool(r.get("control")), want=r["count"], got=n))
        uno["cases"] += 1
        lr, ls = c["listing"] or (None, None)
        fixed = [(r, n) for r, n in c["holds"] if not r.get("control")]
        if ls is None or any(n is None for _, n in fixed):
            uno["unanswered"] += 1
            continue
        uno["judged"] += 1
        listed = set(ls) & set(lr["fixed"])
        uno["listed_fixed"] += bool(listed)
        uno["listing_empty"] += not ls
        if listed or any(n != r["count"] for r, n in fixed):
            uno["disagree"] += 1
            uno["disagreeing"].append(dict(container=role, counts_equal=all(n == r["count"] for r, n in fixed),
                                           fixed_listed=len(listed), listed=len(ls)))
    rec["verdict"] = verdict("records", rec["judged"], rec["disagree"])
    uno["verdict"] = verdict("unopened", uno["judged"], uno["disagree"])
    return rec, uno


def quests(found, reads):
    out = {k: Counter() for k in D.KINDS}
    for r in reads:
        if r.get("question") != "quest":
            continue
        got = analyze_cf16.items(found, r)
        c = out[r["kind"]]
        c["cases"] += 1
        if got is None:
            c["unanswered"] += 1
            continue
        c["answered"] += 1
        c["running"] += got["running"] == 1
        if r["startup"]:
            c["startup_read"] += 1
            c["startup_done"] += got["done"] == 1
    j = out["judged"]
    v = dict(cases=j["cases"], judged=j["answered"], running=j["running"], not_running=j["answered"] - j["running"],
             unanswered=j["unanswered"], startup_read=j["startup_read"], startup_done=j["startup_done"])
    v["verdict"] = verdict("start", v["judged"], v["not_running"])
    return v, {k: dict(out[k]) for k in ("self", "control")}


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): RefInfo, Holds, Inventory and QuestState, reads only "
                  "at the level-1 save; predictions and decision criteria in docs/cf22-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf22.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    rec, uno = containers(found, reads)
    start, other = quests(found, reads)
    result.update(verdicts={D.RULES["start"]: start, D.RULES["records"]: rec, D.RULES["unopened"]: uno,
                            D.RULES["position"]: actors(found, reads)},
                  reported=dict(self_stopping=other["self"], controls=other["control"]))
    write_json(run / "analysis-cf22.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf22.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF22 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
