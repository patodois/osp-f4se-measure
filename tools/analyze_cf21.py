# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21's analysis (docs/cf21-preregistration.md). Part E: `effect_start_effects_v1` from the probe's HasEffect rows.
A row is judged when HasEffect answered for its holder, the holder is not dead and, for a placed actor, the player's
pose after its cell's load names that cell; it agrees when the read equals the expected value. The rule's outcome:
`supports` when every judged row agrees with at least MIN_ROWS effects and MIN_ROWS controls judged, `contradicts`
when any judged row disagrees, `open` otherwise. On Linux an outcome is an observation labelled by platform; native
Windows decides. Writes analysis-cf21.json in the run folder; rows appear by role only."""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import probe_lines
from experiment_core import write_json
import cf21_design as D
import probe_reads

RULE_E = "effect_start_effects_v1"


def parsed(found, tag):
    lines = found.get(tag)
    return probe_reads.parse(*lines[0]) if lines else None


def part_e(found, reads):
    landed = {}
    for r in reads:
        if r["question"] == "landed":
            p = parsed(found, r["tag"])
            landed[r["cell"]] = None if p is None else bool(p.get("found") and p["cell"] == r["cell"])
    rows = []
    for r in reads:
        if r["question"] != "effect":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], at=r["at"], expect=r["expect"])
        if p is None:
            row.update(judged=False, why="no answer")
        elif not p.get("found"):
            row.update(judged=False, why="holder or effect not found")
        elif p["dead"]:
            row.update(judged=False, why="holder dead", read=int(p["has"]))
        elif r["at"] == "cell" and not landed.get(r["cell"]):
            row.update(judged=False, why="cell not landed" if landed.get(r["cell"]) is False else "landing not read",
                       read=int(p["has"]))
        else:
            row.update(judged=True, read=int(p["has"]), agrees=int(p["has"]) == r["expect"], loaded=p["loaded"])
        rows.append(row)
    judged = [x for x in rows if x["judged"]]
    effects = sum(1 for x in judged if x["expect"] == 1)
    controls = sum(1 for x in judged if x["expect"] == 0)
    if any(not x["agrees"] for x in judged):
        outcome = "contradicts"
    elif effects >= D.MIN_ROWS and controls >= D.MIN_ROWS:
        outcome = "supports"
    else:
        outcome = "open"
    return dict(rows=rows, cells_landed=sum(1 for v in landed.values() if v), cells=len(landed),
                judged_effects=effects, judged_controls=controls,
                disagreeing=[x["role"] for x in judged if not x["agrees"]]), {RULE_E: outcome}


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc, revision 3); rules and rows in "
                  "docs/cf21-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"), platform=plan.get("profile", {}).get("platform")
                  if isinstance(plan.get("profile"), dict) else None, verdicts={})
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf21.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    detail, verdicts = part_e(found, reads)
    result.update(e=detail, verdicts=verdicts)
    write_json(run / "analysis-cf21.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf21.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    d = a.get("e") or {}
    print(f"CF21 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; cells landed "
          f"{d.get('cells_landed')} of {d.get('cells')}; judged {d.get('judged_effects')} effects, "
          f"{d.get('judged_controls')} controls; {a['verdicts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
