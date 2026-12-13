# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF16's analysis (docs/cf16-preregistration.md), one run: every read's items parsed from the probe log; each case's
gates checked on the reads that carry them; each judged case compared with the value the design wrote before the run;
the condition functions' console reads compared with the Papyrus native read just before and just after; the
absent-stage cases classed as changed or unchanged; the verdicts by the pre-registered protocol. Records appear by
role, never by form ID or name.
usage: analyze_cf16.py RUN"""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json
import cf16_design as D

KIND = dict(QuestState="queststate", Running="running", Stage="stage", StageDone="stagedone",
            ObjectiveDisplayed="objective", ObjectiveCompleted="objectivedone", RefInfo="ref", Ask="ask",
            Player="player", Distance="distance", GlobalValue="global")


def _words(found, read):
    kind = KIND.get(read["function"])
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _int(w):
    return int(w) if INTEGER.fullmatch(w) else None


def _num(w):
    return float(w) if NUMBER.fullmatch(w) else None


def items(found, read):
    """The read's answer as a dict of items, or None when unanswered or malformed."""
    w = _words(found, read)
    f = read["function"]
    if not w or w == ["none"]:
        return None
    try:
        if f == "QuestState" and len(w) == 3:
            r, s, d = (_int(x) for x in w)
            return None if None in (r, s, d) else dict(running=r, stage=s, done=d)
        if f in ("Running", "Stage", "StageDone") and len(w) == 1 and _int(w[0]) is not None:
            return {dict(Running="running", Stage="stage", StageDone="done")[f]: _int(w[0])}
        if f in ("ObjectiveDisplayed", "ObjectiveCompleted") and len(w) == 1 and _int(w[0]) is not None:
            return dict(value=_int(w[0]))
        if f == "RefInfo" and len(w) == 8 and all(_int(x) is not None for x in w[:5]):
            return dict(form=_int(w[0]) & 0xFFFFFFFF, base=_int(w[1]) & 0xFFFFFFFF, cell=_int(w[2]) & 0xFFFFFFFF,
                        disabled=_int(w[3]), loaded=_int(w[4]), pos=[_num(x) for x in w[5:]])
        if f == "Ask" and len(w) == 3 and all(_int(x) is not None for x in w):
            out = dict(subject=_int(w[0]) & 0xFFFFFFFF, value=_int(w[1]), id=_int(w[2]) & 0xFFFFFFFF)
            out["in"] = out["value"]
            out["loc"] = out["id"]
            return out
        if f == "Player" and len(w) == 7 and all(_num(x) is not None for x in w):
            return dict(x=_num(w[0]), y=_num(w[1]), z=_num(w[2]))
        if f == "Distance" and len(w) == 3 and _num(w[0]) is not None:
            return dict(distance=_num(w[0]), cell_a=_int(w[1]), cell_b=_int(w[2]))
        if f == "GlobalValue" and len(w) == 1 and _num(w[0]) is not None:
            return dict(value=_num(w[0]))
    except (TypeError, ValueError):
        return None
    return None


def inside(inputs, role, pos, margin=0.0):
    """Whether (x, y, z) lies in the trigger's box: its half extents about its position, turned by its z rotation;
    the player may stand up to Z_BELOW under the box."""
    t = next(t for t in inputs["far"]["triggers"] if t["role"] == role)
    dx, dy = pos["x"] - t["pos"][0], pos["y"] - t["pos"][1]
    c, s = math.cos(t["rot_z"]), math.sin(t["rot_z"])
    lx, ly = c * dx + s * dy, -s * dx + c * dy
    hx, hy, hz = t["half"]
    dz = pos["z"] - t["pos"][2]
    return abs(lx) <= hx + margin and abs(ly) <= hy + margin and -hz - D.Z_BELOW - margin <= dz <= hz + margin


def _gate_ok(inputs, read, got, g):
    if got is None:
        return False
    if g["op"] == "inside":
        return inside(inputs, g["value"], got)
    if g["op"] == "outside":
        return not inside(inputs, g["value"], got, margin=64.0)
    v = got.get(g["item"])
    want = read.get("expect") if g["value"] == "expect" else g["value"]
    if v is None:
        return False
    return v < want if g["op"] == "lt" else v == want


def gates(found, reads, inputs):
    """case -> True when every gate item of the case holds (a case with no gate holds)."""
    out = defaultdict(lambda: True)
    for r in reads:
        if not r.get("gate"):
            continue
        got = items(found, r)
        for g in r["gate"]:
            out[g["case"]] = out[g["case"]] and _gate_ok(inputs, r, got, g)
    return out


def _protocol(judged, disagree, key):
    if disagree >= D.REFUTE_AT[key]:
        return "refuted"
    return "confirmed" if not disagree and judged >= D.MIN[key] else "inconclusive"


def judged_cases(found, reads, gate, trusted=("QuestState", "Distance")):
    """rule -> case -> dict(answered, agree, gated) over the judge items. A read of a revision 2 function whose known
    case did not agree (not in `trusted`) counts as unanswered."""
    out = defaultdict(dict)
    for r in reads:
        if not r.get("judge"):
            continue
        got = items(found, r) if r["function"] in trusted or r["function"] not in ("QuestState", "Distance") else None
        for j in r["judge"]:
            c = out[j["rule"]].setdefault(j["case"], dict(answered=True, agree=True, items=[]))
            v = None if got is None else got.get(j["item"])
            c["answered"] = c["answered"] and v is not None
            c["agree"] = c["agree"] and v == j["value"]
            c["items"].append(dict(item=j["item"], expect=j["value"], read=v))
    for rule, cs in out.items():
        for case, c in cs.items():
            c["gated"] = gate[case]
    return out


def cond_cases(found, reads, trusted=("QuestState", "Distance")):
    """The console reads of functions 56, 58, 59 and 1, each against the native read before and after it (a revision 2
    native whose known case did not agree counts as unanswered)."""
    natives = defaultdict(dict)
    for r in reads:
        if r.get("pair") and r.get("side") and r["question"] in ("qs", "dist"):
            natives[r["pair"]][r["side"]] = (r, items(found, r) if r["function"] in trusted else None)
    out = defaultdict(dict)
    for r in reads:
        if r.get("question") != "cond":
            continue
        rule = r["rule"]
        g = items(found, r)
        v = None if g is None or abs(g["value"] - D.SENTINEL) < 1e-6 else g["value"]
        item = D.COND_ITEM[rule]
        nb = natives[r["pair"]].get("before", (None, None))[1]
        na = natives[r["pair"]].get("after", (None, None))[1]
        b, a = (None if n is None else n.get(item) for n in (nb, na))
        tol = D.DIST_TOL if rule == "fn1" else 1e-6
        stable = b is not None and a is not None and abs(a - b) <= (D.DIST_STABLE if rule == "fn1" else 0)
        judged = stable and v is not None
        agree = judged and abs(v - (a + b) / 2) <= tol
        out[rule][r["case"]] = dict(subject=r["subject"] or "none", console=v, native_before=b, native_after=a,
                                    expect=r.get("expect"), judged=judged, agree=agree,
                                    sentinel_left=g is not None and v is None)
    return out


def absent_cases(found, reads, trusted=("QuestState", "Distance")):
    """Each absent-stage case: the quest's running, stage and the absent stage's done, before and after the set."""
    pairs = defaultdict(dict)
    for r in reads:
        if r.get("absent"):
            pairs[r["absent"]][r["side"]] = items(found, r) if "QuestState" in trusted else None
    out = {}
    for case, p in pairs.items():
        b, a = p.get("before"), p.get("after")
        if b is None or a is None:
            out[case] = dict(judged=False)
            continue
        out[case] = dict(judged=True, kind="running" if b["running"] else "stopped", before=b, after=a,
                         changed=b != a)
    return out


def absent_verdict(cases):
    """Refuted when, within each kind (stopped, running) with a judged case, every judged case gives the same outcome
    (the state is determined by the call); confirmed when two judged cases of one kind differ; inconclusive with no
    judged case."""
    by = defaultdict(set)
    for c in cases.values():
        if c["judged"]:
            by[c["kind"]].add((c["changed"], json.dumps(c["after"], sort_keys=True) if c["changed"] else ""))
    outcomes = {k: {o[0] for o in v} for k, v in by.items()}
    if not by:
        return "inconclusive"
    if any(len(v) > 1 for v in outcomes.values()):
        return "confirmed"
    return "refuted"


def checks(found, reads, inputs):
    """The revision 2 reads on their known case, the native distances between placed statics against their record
    positions, the player's cell per phase."""
    k = defaultdict(dict)
    out = dict(queststate_known=None, distance_known=None, statics_offline=[], cells={})
    for r in reads:
        got = items(found, r)
        if r.get("question") == "known":
            k["old"].update(got or {})
        elif r.get("question") == "qs" and r.get("known"):
            k["new"] = got
        elif r.get("question") == "dist" and r.get("offline") is not None:
            row = dict(pair=r.get("pair") or "known", read=None if got is None else got["distance"],
                       offline=r["offline"])
            row["agrees"] = row["read"] is not None and abs(row["read"] - row["offline"]) <= D.POS_TOL
            if r.get("known"):
                out["distance_known"] = row
            elif r.get("side") == "before":
                out["statics_offline"].append(row)
        elif r.get("question") == "pref" and got:
            out["cells"][r["phase"]] = got["cell"]
    if k.get("new") is not None and len(k["old"]) == 3:
        out["queststate_known"] = dict(agrees=k["new"] == k["old"], new=k["new"], old=k["old"])
    i = inputs
    want = dict(start=i["start"]["cell"], far=D.load_order_id(i, *i["far"]["cell"]),
                den=D.load_order_id(i, *i["den"]["cell"]))
    out["cells_as_planned"] = {p: out["cells"].get(p) == c for p, c in want.items()}
    out["cells"] = None     # form IDs are not reported
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc, revision 2): QuestState, Stage, StageDone, Running, "
                  "the objective reads, RefInfo, Distance, Ask and Player after console setstage, disable, enable, "
                  "moveto and setpos; the scratch global after the console's set (C1's route); predictions and "
                  "decision criteria in docs/cf16-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf16.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads, inputs = e["reads"], e["inputs"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    gate = gates(found, reads, inputs)
    rep = checks(found, reads, inputs)
    # Revision 2's reads are trusted only when their known case agreed (docs/cf16-preregistration.md).
    trusted = tuple(f for f, k in (("QuestState", "queststate_known"), ("Distance", "distance_known"))
                    if (rep.get(k) or {}).get("agrees"))
    jc = judged_cases(found, reads, gate, trusted)
    cc = cond_cases(found, reads, trusted)
    ab = absent_cases(found, reads, trusted)
    V = {}
    for key, rule in D.RULES.items():
        if key == "absent":
            V[rule] = dict(cases=len(ab), judged=sum(c["judged"] for c in ab.values()),
                           changed=sum(1 for c in ab.values() if c.get("changed")),
                           outcomes={c: (("changed" if x["changed"] else "unchanged") + " " + x["kind"])
                                     if x["judged"] else "not judged" for c, x in sorted(ab.items())},
                           after_changed={c: x["after"] for c, x in sorted(ab.items()) if x.get("changed")},
                           verdict=absent_verdict(ab))
            continue
        if key in cc:
            cs = cc[key]
            judged = [c for c in cs.values() if c["judged"]]
            bad = {k: c for k, c in cs.items() if c["judged"] and not c["agree"]}
            V[rule] = dict(cases=len(cs), judged=len(judged), disagree=len(bad),
                           sentinel_left=sum(c["sentinel_left"] for c in cs.values()),
                           by_subject=dict(Counter(c["subject"] for c in judged)),
                           disagreeing=bad, verdict=_protocol(len(judged), len(bad), key))
            if key == "fn56":
                V[rule]["partial_winners"] = {k: c["console"] for k, c in cs.items() if k.startswith("fn56:p")}
            if key == "fn1":
                V[rule]["values"] = {k: [c["console"], c["native_before"], c["native_after"]] for k, c in cs.items()}
            continue
        cs = jc.get(key, {})
        judged = {k: c for k, c in cs.items() if c["gated"] and c["answered"]}
        bad = {k: c["items"] for k, c in judged.items() if not c["agree"]}
        V[rule] = dict(cases=len(cs), judged=len(judged), disagree=len(bad), gated_out=sum(not c["gated"] for c in cs.values()),
                       unanswered=sum(c["gated"] and not c["answered"] for c in cs.values()), disagreeing=bad,
                       verdict=_protocol(len(judged), len(bad), key))
    rep["trusted_revision_2"] = list(trusted)
    result.update(verdicts=V, reported=rep,
                  cond_against_expectation={k: dict(Counter(("agrees" if c["console"] == c["expect"] else "differs")
                                                            for c in cs.values() if c["judged"] and c["expect"] is not None))
                                            for k, cs in cc.items() if k != "fn1"})
    write_json(run / "analysis-cf16.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf16.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF16 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
