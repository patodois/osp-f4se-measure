# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF25's analysis (docs/cf25-preregistration.md), one run: each placed actor's RefInfo against its record's position,
judged when no package of the master package template is among its packages (none, or a travel package only),
reported otherwise; each holder's Holds of its base's fixed entries and of the control item, reported. Verdicts by the
pre-registered protocol. Records appear by role, never by form ID or name.
usage: analyze_cf25.py RUN"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import analyze_cf16
from analyze_cf22 import holds
from analyze_it1 import probe_lines
from experiment_core import write_json
import cf25_design as D


def verdict(key, judged, disagree):
    if D.REFUTE_AT[key] is not None and disagree >= D.REFUTE_AT[key]:
        return "refuted"
    return "confirmed" if not disagree and judged >= D.MIN[key] else "inconclusive"


def _group():
    return dict(cases=0, judged=0, disagree=0, unanswered=0, other_ref=0, within_1=0, loaded=0, disabled=0,
                largest_axis=None, disagreeing=[])


def actors(found, reads):
    """(the judged actors' tally with its verdict, the master kind's tally, the cases per package kind)"""
    judged, master = _group(), _group()
    worst = {id(judged): 0.0, id(master): 0.0}
    kinds = Counter()
    for r in reads:
        if r.get("question") != "actor":
            continue
        out = judged if r["judged"] else master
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
        worst[id(out)] = max(worst[id(out)], d)
        off = d > D.POS_TOL[0]
        kinds[(r["package"], "elsewhere" if off else "at its position")] += 1
        if off:
            out["disagree"] += 1
            out["within_1"] += d <= D.POS_TOL[1]
            out["disagreeing"].append(dict(role=r["role"], package=r["package"], axis_max=round(d, 3),
                                           loaded=got["loaded"]))
    for g in (judged, master):
        g["largest_axis"] = round(worst[id(g)], 3) if g["judged"] else None
    judged["verdict"] = verdict("position", judged["judged"], judged["disagree"])
    return judged, master, {f"{k} {w}": n for (k, w), n in sorted(kinds.items())}


def holders(found, reads):
    out = dict(cases=0, answered=0, equal=0, unanswered=0, controls=0, controls_zero=0, differing=[])
    for r in reads:
        if r.get("question") != "holds":
            continue
        out["cases"] += 1
        n = holds(found, r)
        if n is None:
            out["unanswered"] += 1
            continue
        out["answered"] += 1
        if r.get("control"):
            out["controls"] += 1
            out["controls_zero"] += n == 0
        if n == r["count"]:
            out["equal"] += 1
        else:
            out["differing"].append(dict(holder=r["holder"], control=bool(r.get("control")), want=r["count"], got=n))
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): RefInfo and Holds, reads only at the level-1 save; "
                  "predictions and decision criteria in docs/cf25-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf25.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    judged, master, kinds = actors(found, reads)
    result.update(verdicts={D.RULES["position"]: judged},
                  reported=dict(master_package_template=master, by_package=kinds, holders=holders(found, reads)))
    write_json(run / "analysis-cf25.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf25.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF25 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
