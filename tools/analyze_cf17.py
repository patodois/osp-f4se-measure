# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF17's analysis (docs/cf17-preregistration.md): one run of part A from the level-1 save. Each read is judged
against the engine's prediction fixed in the private input; records appear by role, never by form ID or name.
usage: analyze_cf17.py RUN"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import INTEGER, probe_lines
from analyze_cf15 import _line, _protocol, collection, held
from experiment_core import write_json
import cf17_design as D


def ref_info(words):
    """A RefText answer (RefInfo's `ref` line, or DeadRef's tail): dict(form, base, cell, disabled, loaded, pos);
    None when there is no reference or the line is malformed."""
    if not words or words == ["0"] or len(words) != 8 or not all(INTEGER.fullmatch(w) for w in words[:5]):
        return None
    try:
        pos = [float(w) for w in words[5:8]]
    except ValueError:
        return None
    return dict(form=int(words[0]) & 0xFFFFFFFF, base=int(words[1]) & 0xFFFFFFFF, cell=int(words[2]) & 0xFFFFFFFF,
                disabled=int(words[3]), loaded=int(words[4]), pos=pos)


def dead_ref(words):
    """A DeadRef answer: dict(dead, disabled, loaded, ref) or None (no actor, or malformed)."""
    if not words or words == ["none"] or len(words) != 11 or not all(INTEGER.fullmatch(w) for w in words[:3]):
        return None
    r = ref_info(words[3:])
    return None if r is None else dict(dead=int(words[0]), disabled=int(words[1]), loaded=int(words[2]), ref=r)


def _tally(cases, minimum):
    judged = [c for c in cases if c["judged"]]
    bad = sum(1 for c in judged if not c["agree"])
    return dict(read=len(cases), judged=len(judged), agree=len(judged) - bad, disagree=bad,
                states=dict(Counter(c["state"] for c in cases)), verdict=_protocol(bad, len(judged) >= minimum))


def square(pos):
    return [math.floor(pos[0] / D.SQUARE), math.floor(pos[1] / D.SQUARE)]


def analyse_reads(found, reads, inputs):
    by_q = {}
    for r in reads:
        by_q.setdefault(r.get("question"), []).append(r)
    V, rep = {}, {}
    # one-row location fills, each with its predicted reference read apart (reported)
    place = {r["role"]: ref_info(_line(found, r, "ref")) for r in by_q.get("location_ref", [])}
    cases = []
    for r in by_q.get("location", []):
        h = held(_line(found, r, "aliasref"))
        judged = h["state"] in ("empty", "ref") and h.get("running") == 1
        p = place.get(r["role"])
        cases.append(dict(role=r["role"], state=h["state"] if h.get("running", 1) == 1 else "quest_not_running",
                          judged=judged, agree=judged and h["form"] == r["expect"],
                          predicted=None if p is None or p["form"] != r["expect"] else
                          dict(disabled=p["disabled"], loaded=p["loaded"])))
    t = _tally(cases, D.MIN["location"])
    t["disagreeing"] = [dict(state=c["state"], predicted_reference=c["predicted"]) for c in cases
                        if c["judged"] and not c["agree"]]
    t["predicted_references"] = dict(Counter("unanswered" if c["predicted"] is None else
                                             f"disabled {c['predicted']['disabled']} loaded {c['predicted']['loaded']}"
                                             for c in cases))
    V[D.RULES["location"]] = t
    # created references: run-time references, the same at both reads; their base
    first = {r["role"]: held(_line(found, r, "aliasref")) for r in by_q.get("created", []) if r["phase"] == "start"}
    cases, bases = [], []
    for r in by_q.get("created", []):
        if r["phase"] != "end":
            continue
        a, b = first.get(r["role"], dict(state="malformed")), held(_line(found, r, "aliasref"))
        judged = a["state"] in ("empty", "ref") and b["state"] in ("empty", "ref") and \
            a.get("running") == b.get("running") == 1
        made = judged and a["state"] == "ref" and a["form"] >> 24 == D.CREATED_INDEX
        cases.append(dict(role=r["role"], state=a["state"], judged=judged, agree=made and b["form"] == a["form"]))
        base_judged = made
        agree = base_judged and (a["base"] in r["gives"] if r["leveled"] else a["base"] == r["object"])
        bases.append(dict(role=r["role"], state=a["state"], judged=base_judged, agree=agree, leveled=r["leveled"],
                          base_is_list=base_judged and a["base"] == r["object"]))
    V[D.RULES["created"]] = _tally(cases, D.MIN["created"])
    t = _tally(bases, D.MIN["created_base"])
    t["leveled_judged"] = sum(c["judged"] and c["leveled"] for c in bases)
    t["leveled_agree"] = sum(c["agree"] and c["leveled"] for c in bases)
    t["leveled_base_is_the_list"] = sum(c["base_is_list"] and c["leveled"] for c in bases)
    if t["leveled_judged"] < D.MIN["created_base_leveled"] and t["verdict"] == "confirmed":
        t["verdict"] = "inconclusive"
    V[D.RULES["created_base"]] = t
    # collections: the predicted set; a disagreement's kinds counted apart, never folded into the reading
    cases = []
    for r in by_q.get("collection", []):
        c = collection(found, r)
        judged = c["state"] == "collection" and c["running"] == 1
        got = set(c.get("members") or [])
        want = set(r["expect"])
        extra = got - want
        cases.append(dict(role=r["role"], state=c["state"], judged=judged, agree=judged and got == want,
                          count=c.get("count"), missing=len(want - got) if judged else None,
                          extra_child_location=len(extra & set(r["child_type"])) if judged else None,
                          extra_without_type=len(extra & set(r["own_no_type"])) if judged else None,
                          extra_other=len(extra - set(r["child_type"]) - set(r["own_no_type"])) if judged else None,
                          same_order=judged and c["members"] == r["expect"]))
    t = _tally(cases, D.MIN["collections"])
    t["kinds"] = {k: sum((c[k] or 0) > 0 for c in cases if c["judged"]) for k in
                  ("missing", "extra_child_location", "extra_without_type", "extra_other")}
    t["sorted_order"] = sum(c["same_order"] for c in cases)
    t["cases"] = [{k: c[k] for k in ("count", "missing", "extra_child_location", "extra_without_type", "extra_other",
                                     "agree")} for c in cases if c["judged"]]
    V[D.RULES["collection"]] = t
    # SAS: alive at the start
    alive = dict(judged=0, dead=0, disabled=0, unanswered=0, flagged=0, flagged_dead=0, flagged_unanswered=0)
    cases = []
    for r in by_q.get("alive", []):
        d = dead_ref(_line(found, r, "deadref"))
        if d is None or d["ref"]["form"] != r["expect_ref"]:
            alive["flagged_unanswered" if r["dead_flag"] else "unanswered"] += 1
            continue
        if r["dead_flag"]:
            alive["flagged"] += 1
            alive["flagged_dead"] += d["dead"] == 1
        elif d["disabled"] == 1:
            alive["disabled"] += 1
        else:
            cases.append(dict(state="read", judged=True, agree=d["dead"] == 0))
    t = _tally(cases, D.MIN["alive"])
    t.update({k: v for k, v in alive.items() if k not in ("judged", "dead")})
    V[D.RULES["alive"]] = t
    # SAS: persistent references after the load, the window on the player's square as read after it
    player = None
    for r in by_q.get("player_ref", []):
        p = ref_info(_line(found, r, "ref"))
        if r.get("at") == "loaded" and p is not None:
            player = square(p["pos"])
    pers = dict(player_square_as_input=None, ring=0, ring_loaded=0, outside_by_read=0, unanswered=0,
                disabled_judged=0, disabled_agree=0)
    cases = []
    for r in by_q.get("persistent", []):
        p = ref_info(_line(found, r, "ref"))
        if p is None or p["form"] != r["expect_ref"] or player is None:
            pers["unanswered"] += 1
            continue
        d = max(abs(r["square"][0] - player[0]), abs(r["square"][1] - player[1]))
        if r["kind"] == "ring" or d > D.WINDOW:
            pers["outside_by_read"] += r["kind"] == "in"
            pers["ring"] += 1
            pers["ring_loaded"] += p["loaded"] == 1
            continue
        if r["disabled"]:
            ok = p["disabled"] == 1 and p["loaded"] == 0
            pers["disabled_judged"] += 1
            pers["disabled_agree"] += ok
            cases.append(dict(state="disabled", judged=True, agree=ok, enabled=False))
        else:
            cases.append(dict(state="enabled", judged=True, agree=p["disabled"] == 0 and p["loaded"] == 1,
                              enabled=True))
    t = _tally(cases, 0)
    enabled = sum(c["enabled"] for c in cases)
    t["enabled_judged"] = enabled
    if enabled < D.MIN["persistent"] and t["verdict"] == "confirmed":
        t["verdict"] = "inconclusive"
    sq = [r for r in by_q.get("player_ref", []) if r.get("at") == "loaded"]
    pers["player_square_as_input"] = bool(sq) and player == sq[0]["square"]
    t.update(pers)
    V[D.RULES["persistent"]] = t
    # reported, never judged: the control, the player
    ctl = {}
    for r in by_q.get("control_ref", []):
        ctl["as_reference_alias"] = held(_line(found, r, "aliasref"))["state"]
    for r in by_q.get("control_collection", []):
        c = collection(found, r)
        ctl.update(as_collection=c["state"], count=c.get("count"), members_as_predicted=c.get("members") == r["expect"])
    for r in by_q.get("control_place", []):
        p = ref_info(_line(found, r, "ref"))
        ctl["predicted_reference"] = None if p is None or p["form"] != r["expect_ref"] else \
            dict(disabled=p["disabled"], loaded=p["loaded"])
    rep["control"] = ctl
    rep["player"] = [(_line(found, r, "player") or [])[:1] for r in by_q.get("where", [])]
    return V, rep


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf17-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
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
        V, rep = analyse_reads(found, reads, e["inputs"])
        result.update(verdicts=V, reported=rep)
    write_json(run / "analysis-cf17.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf17.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF17 part A: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
