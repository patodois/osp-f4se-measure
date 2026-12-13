# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF9's analysis (docs/cf9-preregistration.md): writes analysis-cf9.json in a run folder. Part O: whether children
whose own initially-disabled flag says disabled while their enable chain says enabled take the chain. Part X: reference
aliases filled from one location-ref row, globals set and read back, and children after their parent's console
disable and enable. Records appear by role, never by form ID or name.
usage: analyze_cf9.py RUN"""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_cf7 import ref_words
from experiment_core import write_json
import cf9_design as D


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _nums(words, n):
    if not words or len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


def _protocol(judged, disagree, enough):
    """EX1's protocol for its design-3 rules: refuted when at least two judged cases disagree; confirmed when none
    does and enough were judged; inconclusive otherwise (one disagreeing case is reported)."""
    return "refuted" if disagree >= 2 else "confirmed" if not disagree and enough else "inconclusive"


def _ref(found, r):
    w = ref_words(_line(found, r, "ref"))
    return None if w is None or w["form"] != r["expect_ref"] else w


def _global_agrees(v, want):
    return abs(v - want) <= D.GLOBAL_ABS + D.GLOBAL_REL * abs(want)


def pairs(found, reads, questions):
    """phase, state -> parent role -> (parent read, {child role: (read dict, child read)})."""
    out = {}
    for r in reads:
        q = r.get("question")
        if q not in questions:
            continue
        key = (r["phase"], r.get("state"))
        w = _ref(found, r)
        if q.endswith("parent"):
            out.setdefault(key, {})[r["role"]] = [w, {}]
        else:
            out.setdefault(key, {}).setdefault(r["parent"], [None, {}])[1][r["role"]] = (r, w)
    return out


def toggled(found, reads):
    """Children read after their parent's console disable or enable: judged when the parent answered in the toggled
    state; agree when the child reads that state inverted by bit 0; separating when that differs from the child's
    read before the toggles."""
    before = {}
    for (phase, state), ps in pairs(found, reads, ("parent", "child")).items():
        for _, (pw, kids) in ps.items():
            for role, (r, w) in kids.items():
                if w is not None:
                    before[role] = w["disabled"]
    row = dict(judged=0, agree=0, disagree=0, separating=0, parent_not_toggled=0, children=set())
    for (phase, state), ps in pairs(found, reads, ("toggled_parent", "toggled_child")).items():
        want_parent = int(state == "disable")
        for _, (pw, kids) in ps.items():
            for role, (r, w) in kids.items():
                if pw is None or w is None:
                    continue
                if pw["disabled"] != want_parent:
                    row["parent_not_toggled"] += 1
                    continue
                expect = want_parent ^ r["opposite"]
                row["judged"] += 1
                row["children"].add(role)
                row["agree" if w["disabled"] == expect else "disagree"] += 1
                row["separating"] += before.get(role) is not None and before[role] != expect
    row["children"] = len(row["children"])
    return row


def part_o(found, reads, inputs):
    rows = []
    for (phase, state), ps in pairs(found, reads, ("parent", "child")).items():
        for prole, (pw, kids) in ps.items():
            for role, (r, w) in kids.items():
                if pw is None or w is None:
                    continue
                chain = pw["disabled"] ^ r["opposite"]
                rows.append(dict(role=role, parent=prole, chain=chain, read=w["disabled"], loaded=w["loaded"],
                                 parent_as_record=int(pw["disabled"] == r["parent_flag"])))
    sep = [x for x in rows if x["chain"] != 1]          # the own flag (1) and the chain differ
    own = sum(1 for x in sep if x["read"] == 1)
    chain = sum(1 for x in sep if x["read"] == x["chain"])
    parents = len({x["parent"] for x in sep})
    enough = len(sep) >= D.MIN["own"] and parents >= D.MIN["own_parents"]
    verdict = "refuted" if own >= 2 and own > chain else "confirmed" if not own and enough else "inconclusive"
    V = {D.RULES_O["own"]: dict(judged=len(sep), parents=parents, follow_own_flag=own, take_chain=chain, verdict=verdict)}
    where = [dict(phase=r["phase"], answered=bool(_line(found, r, "player"))) for r in reads
             if r.get("question") == "where"]
    health = [_nums(_line(found, r, "values"), 3) for r in reads if r.get("question") == "health"]
    rep = dict(children=dict(read=len(rows), loaded=sum(x["loaded"] for x in rows),
                             parents_as_record=sum(x["parent_as_record"] for x in rows)),
               after_toggles=toggled(found, reads), places=where,
               health=dict(reads=len(health), answered=sum(h is not None for h in health),
                           lowest_fraction=min((h[2] for h in health if h), default=None)))
    return V, rep


def part_x(found, reads, inputs):
    al = dict(read=0, running=0, agree=0, disagree=0, read_empty=0)
    sets = dict(judged=0, agree=0, disagree=0, before_is_stored=0)
    for r in reads:
        q = r.get("question")
        if q == "alias":
            w = _line(found, r, "aliasref")
            if not w or w == ["none"] or len(w) < 3 or w[0] not in ("0", "1"):
                continue
            al["read"] += 1
            if w[0] != "1":
                continue
            al["running"] += 1
            ref = ref_words(w[2:]) if w[2:] != ["0"] else None
            got = ref["form"] if ref else 0
            al["read_empty"] += got == 0
            al["agree" if got == r["expect_ref"] else "disagree"] += 1
        elif q == "setglobal":
            v = _nums(_line(found, r, "setglobal"), 2)
            if v is not None:
                sets["before_is_stored"] += _global_agrees(v[0], r["fltv"])
        elif q == "global_after":
            v = _nums(_line(found, r, "global"), 1)
            if v is not None:
                sets["judged"] += 1
                sets["agree" if _global_agrees(v[0], r["new"]) else "disagree"] += 1
    al["verdict"] = _protocol(al["running"], al["disagree"], al["running"] >= D.MIN["aliases"])
    sets["verdict"] = _protocol(sets["judged"], sets["disagree"], sets["judged"] >= D.MIN["global_sets"])
    t = toggled(found, reads)
    t["verdict"] = _protocol(t["judged"], t["disagree"], t["judged"] >= D.MIN["toggles"] and
                             t["separating"] >= D.MIN["toggles_separating"] and t["children"] >= D.MIN["toggle_children"])
    V = {D.RULES_X["alias"]: al, D.RULES_X["globals"]: sets, D.RULES_X["toggles"]: t}
    initial = [(r, w) for ps in pairs(found, reads, ("parent", "child")).values() for _, (pw, kids) in ps.items()
               for _, (r, w) in kids.items() if pw is not None and w is not None]
    rep = dict(initial_children=dict(read=len(initial),
                                     chain_agree=sum(1 for r, w in initial if w["disabled"] == r["parent_flag"] ^ r["opposite"])))
    return V, rep


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf9-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
    else:
        data = log.read_bytes()
        found = probe_lines(data.decode("latin-1"))
        reads = e["reads"]
        result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                                   answered=sum(1 for r in reads if found.get(r["tag"])))
        V, rep = (part_o if e["part"] == "O" else part_x)(found, reads, e["inputs"])
        result.update(verdicts=V, reported=rep)
    write_json(run / "analysis-cf9.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf9.py RUN")
    a = analyse(argv[0])
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    p = a.get("probe_log") or {}
    print(f"CF9 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
