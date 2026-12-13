# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF19's analysis (docs/cf19-preregistration.md), one run: every read's items parsed from the probe log; each case's
gates checked on the reads that carry them; each judged case compared with the value the design wrote before the run;
the absent-stage cases judged against the reading they test; the reported reads (the script's SetStage answer, the
probe's starts, the one-row separation, the collection) counted apart. Records appear by role, never by form ID.
usage: analyze_cf19.py RUN"""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import INTEGER, probe_lines
from analyze_cf15 import _line, _lines, collection, held, ref_text
import analyze_cf16
from experiment_core import write_json
import cf19_design as D


def items(found, read):
    """The read's answer as a dict of items, or None when unanswered or malformed."""
    f = read["function"]
    if f == "AliasRef":
        h = held(_line(found, read, "aliasref"))
        return h if h["state"] in ("empty", "ref") else None
    if f == "StageSet":
        w = _line(found, read, "stageset")
        if not w or len(w) != 8 or not all(INTEGER.fullmatch(x) for x in w[:7]):
            return None
        v = [int(x) for x in w[:7]]
        return dict(stage_before=v[0], done_before=v[1], running_before=v[2], set=v[3], stage=v[4], done=v[5],
                    running=v[6], called=_line(found, read, "stagecall") is not None)
    if f == "StartQuest":
        w = _line(found, read, "start")
        if not w or len(w) < 3 or not all(INTEGER.fullmatch(x) for x in w[:3]):
            return None
        return dict(before=int(w[0]), stopped=int(w[1]), started=int(w[2]),
                    refs=len(_lines(found, read, "startref")))
    if f == "Values":
        w = _line(found, read, "values")
        try:
            return dict(zip(("value", "base", "pct"), [float(x) for x in w])) if w and len(w) == 3 else None
        except ValueError:
            return None
    return analyze_cf16.items(found, read)


def _gate_ok(inputs, read, got, g):
    if got is None:
        return False
    op = g["op"]
    if op == "at":
        box = next((b for b in inputs["boxes"] if b["role"] == read.get("box")), None)
        x, y = g["value"][:2]
        return box is not None and math.hypot(got["x"] - x, got["y"] - y) <= D.POS_TOL and \
            D.z_holds(box, [got["x"], got["y"], got["z"]])
    if op == "point":
        box = next(b for b in inputs["boxes"] if b["role"] == g["value"][0])
        return D.point_holds(box, g["value"][1], [got["x"], got["y"], got["z"]], slack=D.CAPSULE)
    v = got.get(g["item"])
    if v is None:
        return False
    return dict(eq=v == g["value"], ne=v != g["value"], lt=v < g["value"])[op]


def gates(found, reads, inputs):
    """case -> True when every gate item of the case holds (a case with no gate holds)."""
    out = defaultdict(lambda: True)
    for r in reads:
        got = items(found, r) if r.get("gate") else None
        for g in r.get("gate") or []:
            out[g["case"]] = out[g["case"]] and _gate_ok(inputs, r, got, g)
    return out


def _protocol(judged, disagree, key):
    if disagree >= D.REFUTE_AT[key]:
        return "refuted"
    return "confirmed" if not disagree and judged >= D.MIN[key] else "inconclusive"


def judged_cases(found, reads, gate, trusted):
    """rule -> case -> dict(answered, agree, gated, items) over the judge items. A QuestState read counts as
    unanswered unless its known case agreed (`trusted`)."""
    out = defaultdict(dict)
    for r in reads:
        if not r.get("judge"):
            continue
        got = items(found, r) if r["function"] != "QuestState" or trusted else None
        for j in r["judge"]:
            c = out[j["rule"]].setdefault(j["case"], dict(answered=True, agree=True, items=[]))
            v = None if got is None else got.get(j["item"])
            c["answered"] = c["answered"] and v is not None
            c["agree"] = c["agree"] and v == j["value"]
            c["items"].append(dict(item=j["item"], expect=j["value"], read=v))
    for cs in out.values():
        for case, c in cs.items():
            c["gated"] = gate[case]
    return out


def absent_cases(found, reads, gate, trusted):
    """Each absent-stage case: QuestState of the absent stage before and after the set, judged when both are answered
    and its gates hold. The reading (quest_set_stage_absent_state_cf16_v1): after the set the quest runs and the stage
    is not done; a running quest's current stage is unchanged."""
    by = defaultdict(dict)
    for r in reads:
        if r.get("absent") and r["function"] == "QuestState" and r.get("side") in ("before", "after"):
            by[r["absent"]][r["side"]] = (r, items(found, r) if trusted else None)
        elif r.get("absent") and r.get("side") == "startup":
            by[r["absent"]].setdefault("startup", []).append(items(found, r) if trusted else None)
        elif r.get("question") == "stageset":
            by[r["absent"]]["call"] = items(found, r)
    out = {}
    for case, p in by.items():
        (rb, b), (ra, a) = p.get("before", (None, None)), p.get("after", (None, None))
        kind, via = (rb or ra)["kind"], (rb or ra)["via"]
        call = p.get("call")
        row = dict(kind=kind, via=via, event=(rb or ra).get("event"), judged=b is not None and a is not None and gate[case])
        if via == "script":
            row["call"] = None if call is None else dict(set=call["set"], called=call["called"],
                                                         stage_changed=call["stage"] != call["stage_before"],
                                                         running_after=call["running"], done_after=call["done"])
        if row["judged"]:
            want = dict(running=1, done=0)
            if kind == "running":
                want["stage"] = b["stage"]
            row.update(agree=all(a.get(k) == v for k, v in want.items()),
                       after=dict(running=a["running"], done=a["done"], stage_changed=a["stage"] != b["stage"]))
            if kind == "stopped":
                ups = p.get("startup") or []
                row["startup_done"] = [None if u is None else u["done"] for u in ups]
        out[case] = row
    return out


def checks(found, reads, trusted_flag):
    """The known case (revision 2's QuestState against revision 1's reads), the probe's starts, the player's moves."""
    old, new = {}, None
    out = dict(starts=[], moves={}, where_unanswered=0)
    for r in reads:
        got = items(found, r)
        if r.get("question") == "known":
            old.update(got or {})
        elif r.get("question") == "qs" and r.get("known"):
            new = got
        elif r.get("question") == "start":
            out["starts"].append(None if got is None else {k: got[k] for k in ("before", "started", "refs")})
        elif r.get("question") == "ask":
            out["moves"][r["phase"]] = None if got is None else dict(location_as_planned=got["loc"] == r["expect"],
                                                                     in_location=got["in"])
        elif r.get("question") == "where" and got is None:
            out["where_unanswered"] += 1
    out["queststate_known"] = None if new is None or len(old) != 3 else dict(
        agrees=new == old, new=new, old=old)
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): QuestState, Stage, StageDone, Running, StageSet, "
                  "StartQuest, AliasRef, AliasCollection, RefInfo, Ask location, Player and Values after console setstage, "
                  "disable, enable, moveto and setpos; predictions and decision criteria in "
                  "docs/cf19-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf19.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads, inputs = e["reads"], e["inputs"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    rep = checks(found, reads, None)
    trusted = bool((rep.get("queststate_known") or {}).get("agrees"))
    gate = gates(found, reads, inputs)
    jc = judged_cases(found, reads, gate, trusted)
    ab = absent_cases(found, reads, gate, trusted)
    V = {}
    for key, rule in D.RULES.items():
        if key == "absent":
            judged = {k: c for k, c in ab.items() if c["judged"]}
            bad = {k: c["after"] for k, c in judged.items() if not c["agree"]}
            V[rule] = dict(cases=len(ab), judged=len(judged), disagree=len(bad), disagreeing=bad,
                           by_kind=dict(Counter(f"{c['kind']} {c['via']}" for c in judged.values())),
                           startup_done=[c.get("startup_done") for c in judged.values() if c["kind"] == "stopped"],
                           verdict=_protocol(len(judged), len(bad), key))
            continue
        cs = jc.get(key, {})
        judged = {k: c for k, c in cs.items() if c["gated"] and c["answered"]}
        bad = {k: c["items"] for k, c in judged.items() if not c["agree"]}
        V[rule] = dict(cases=len(cs), judged=len(judged), disagree=len(bad),
                       gated_out=sum(not c["gated"] for c in cs.values()),
                       unanswered=sum(c["gated"] and not c["answered"] for c in cs.values()), disagreeing=bad,
                       verdict=_protocol(len(judged), len(bad), key))
    # reported: the script's SetStage answer, the one-row separation, the collection, the box control
    # version 2: the stopped quests by event (a story manager event in the record) and route, judged and agreeing
    cells = defaultdict(lambda: dict(judged=0, agree=0, running_after=0))
    for c in ab.values():
        if c["kind"] == "stopped" and c["judged"]:
            cell = cells[f"event {c['event']} {c['via']}"]
            cell["judged"] += 1
            cell["agree"] += bool(c["agree"])
            cell["running_after"] += c["after"]["running"] == 1
    rep["absent_event_route"] = {k: cells[k] for k in sorted(cells)}
    # version 2: the player's health and radiation at every place (Values: value, base, share)
    vit = defaultdict(dict)
    for r in reads:
        if r.get("question") == "vitals":
            got = items(found, r)
            vit[r["phase"]][r["item"]] = got
    rep["vitals"] = dict(vit)
    rep["stageset_answer"] = dict(Counter(f"{c['kind']} set {c['call']['set']}" if c.get("call") else
                                          f"{c['kind']} unanswered" for c in ab.values() if c["via"] == "script"))
    sep = []
    for r in reads:
        if r.get("question") == "separation":
            got = items(found, r)
            sep.append(dict(start=r["start"], fnam_0x80=bool(r["fnam"] & 0x80),
                            state=None if got is None else got["state"], running=None if got is None else got["running"],
                            holds_predicted=None if got is None else got.get("form") == r["expect"]))
        elif r.get("question") == "collection":
            c = collection(found, r)
            got = set(c.get("members") or [])
            want = set(r["expect"])
            rep["collection"] = dict(state=c["state"], running=c.get("running"), count=c.get("count"),
                                     equal=got == want, missing=len(want - got), extra=len(got - want))
        elif r.get("control"):
            got = items(found, r)
            rep["box_control"] = None if got is None else dict(done=got["done"], gate=gate[r["control"]])
    rep["separation"] = sep
    rep["trusted_queststate"] = trusted
    result.update(verdicts=V, reported=rep)
    write_json(run / "analysis-cf19.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf19.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF19 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
