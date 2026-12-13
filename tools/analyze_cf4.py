#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF4 analysis (docs/cf4.md): the probe's log of one part against the predictions and decision criteria fixed in
docs/cf4-preregistration.md before the run.

    python3 tools/analyze_cf4.py RUN

Writes RUN/analysis-cf4.json. Records appear by their roles in the private input (tour cells c01..., containers
u01... and l01..., dose items d1..., odds values odds1...), never by form ID or name. Standard library only.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, inventory_words, probe_lines
from experiment_core import write_json
import cf4_design as D


def _verdict(n, enough, wrong, separated=True):
    """refuted when any judged case disagrees; confirmed when none does, enough were judged and the run told the
    prediction from its alternatives; else inconclusive."""
    return "refuted" if wrong else "confirmed" if n >= enough and separated else "inconclusive"


def _floats(words, n):
    if len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


def weight_agrees(read, predicted):
    return abs(read - predicted) <= D.WEIGHT_ABS + D.WEIGHT_REL * abs(predicted)


# ---------------------------------------------------------------------------------------------------- part A

def ask_words(lines):
    """(subject, flag, id) of an Ask line, or None."""
    for kind, words in lines:
        if kind == "ask" and len(words) == 3 and all(INTEGER.fullmatch(w) for w in words):
            return tuple(int(w) for w in words)
    return None


def dead_words(lines):
    for kind, words in lines:
        if kind == "deadref" and len(words) >= 3 and all(w in ("0", "1") for w in words[:3]):
            return dict(dead=int(words[0]), disabled=int(words[1]), loaded=int(words[2]))
    return None


def container_read(lines):
    out = dict(found=None, answered=False, listing=None)
    for kind, words in lines:
        if kind == "found":
            out["found"] = int(words[0]) if words and INTEGER.fullmatch(words[0]) else None
        elif kind == "inventory" and words and words != ["none"]:
            if len(words) < 3 or not NUMBER.fullmatch(words[1]) or not NUMBER.fullmatch(words[2]):
                continue
            ent = inventory_words(words[3:], words[0] == "1")
            out.update(answered=True, weight=float(words[1]), value=int(round(float(words[2]))),
                       listing=None if ent is None else {f: c for f, c, *_ in ent if f})
    return out


def readings(c, rd, r):
    """Which of the readings fixed in the pre-registration hold for one container read."""
    w, v = r["weight"], r["value"]
    u, e = rd["units"], rd["entries"]
    out = dict(
        fixed_sums=weight_agrees(w, rd["w_fixed"]) and v == rd["v_fixed"],
        units_off=weight_agrees(w, rd["w_fixed_nonzero"] - u) and v == rd["v_fixed"] - u,
        entries_off=weight_agrees(w, rd["w_fixed_nonzero"] - e) and v == rd["v_fixed"] - e,
        listing_sums=False, listing_sums_zero=False)
    listing = r.get("listing") or {}
    fixed = Counter()
    stats = {}
    for x in c["fixed"]:
        fixed[x["id"]] += x["count"]
        stats[x["id"]] = (x["weight"], x["value"], x["zero"])
    for k, x in c["leaves"].items():
        stats.setdefault(int(k), tuple(x))
    extra = {f: n - fixed.get(f, 0) for f, n in listing.items() if n > fixed.get(f, 0)}
    if listing and extra and all(listing.get(f, 0) >= n for f, n in fixed.items()) and all(
            str(f) in c["leaves"] for f in extra) and all(f in stats for f in listing):
        lv = sum(n * stats[f][1] for f, n in listing.items())
        lw = sum(n * stats[f][0] for f, n in listing.items())
        lwz = sum(n * stats[f][0] for f, n in listing.items() if not stats[f][2])
        out["listing_sums"] = weight_agrees(w, lw) and v == lv
        out["listing_sums_zero"] = weight_agrees(w, lwz) and v == lv
    return out


def part_a(found, reads, inputs):
    tour = {t["role"]: t for t in inputs["tour"]}
    cs = {c["role"]: c for c in inputs["containers"]}
    cell_ok, cells, previous, player_read = {}, [], 0, {}
    dead, controls, actor_locs, conts = [], [], [], []
    for rd in reads:
        q = rd.get("question")
        lines = found.get(rd["tag"], [])
        if q == "cell":
            a = ask_words(lines)
            cell_ok[rd["cell"]] = bool(a and a[1] == 1 and a[2] == rd["expect_cell"])
        elif q == "location":
            t = tour[rd["cell"]]
            a = ask_words(lines)
            chain = rd["chain"]
            row = dict(cell=rd["cell"], why=rd["why"], features=rd["features"], in_cell=cell_ok.get(rd["cell"], False),
                       answered=a is not None)
            row["judged"] = row["in_cell"] and row["answered"]
            if a is not None:
                read = a[2]
                tt = dict(t, chain=chain)
                row["outcome"] = D.location_outcome(read, tt, previous)
                player_read[rd["cell"]] = read
                row["candidates"] = {k: read == D.predicted_location(k, tt, previous) for k in D.LOCATION_CANDIDATES}
                previous = read
            cells.append(row)
        elif q == "dead":
            d = dead_words(lines)
            row = dict(cell=rd["cell"], answered=d is not None, in_cell=cell_ok.get(rd["cell"], False))
            if d:
                row.update(d)
            row["judged"] = bool(d) and row["in_cell"] and d["disabled"] == 0 and d["loaded"] == 1
            row["agrees"] = row["judged"] and d["dead"] == rd["expect_dead"]
            (dead if rd["actor_class"] == "flagged" else controls).append(row)
        elif q == "actor_location":
            a = ask_words(lines)
            player = player_read.get(rd["cell"])
            actor_locs.append(dict(cell=rd["cell"], actor_class=rd["actor_class"], answered=a is not None,
                                   same_as_player=None if a is None or player is None else a[2] == player))
        elif q == "container":
            c = cs[rd["container"]]
            r = container_read(lines)
            row = dict(container=c["role"], loaded=rd["loaded"], units=rd["units"], entries=rd["entries"],
                       fixed=len(c["fixed"]), answered=r["answered"], weight=r.get("weight"), value=r.get("value"),
                       listed=None if r.get("listing") is None else sum(r["listing"].values()))
            if rd["loaded"]:
                row["found_own"] = r["found"] == rd["expect_ref"]
                row["in_cell"] = cell_ok.get(rd["cell"], False)
                row["judged"] = r["answered"] and row["found_own"] and row["in_cell"]
            else:
                row["judged"] = r["answered"]
            if row["judged"]:
                row["readings"] = readings(c, rd, r)
            conts.append(row)
    out = {}
    # a1: the dead-at-start flag (prediction).
    jd = [r for r in dead if r["judged"]]
    out["dead_flag"] = dict(rule=D.RULES["dead"], listed=len(dead), judged=len(jd),
                            agree=sum(r["agrees"] for r in jd), rows=dead,
                            verdict=_verdict(len(jd), D.MIN_FLAGGED, any(not r["agrees"] for r in jd)))
    jc = [r for r in controls if r["judged"]]
    out["controls_alive"] = dict(rule=D.RULES["alive"], reported=True, listed=len(controls), judged=len(jc),
                                 alive=sum(r["agrees"] for r in jc), rows=controls)
    # b1: the current location (first measurement).
    jl = [r for r in cells if r["judged"] and "candidates" in r]
    holds = {k: sum(r["candidates"][k] for r in jl) for k in D.LOCATION_CANDIDATES}
    every = [k for k, n in holds.items() if n == len(jl)]
    out["current_location"] = dict(
        first_measurement=True, rule_compared=D.RULES["location"], judged=len(jl), cells=cells,
        outcomes=dict(Counter(r["outcome"] for r in jl)), candidates_hold=holds,
        candidates_at_every_cell=every if len(jl) >= D.MIN_PLACES else [],
        verdict=("observed: " + ", ".join(every)) if every and len(jl) >= D.MIN_PLACES else
        "no candidate holds at every judged cell" if len(jl) >= D.MIN_PLACES else "too few cells judged",
        actor_locations=actor_locs)
    # b2: container sums (first measurement), per group.
    for group, loaded, minimum in (("unloaded", False, D.MIN_UNLOADED), ("loaded", True, D.MIN_LOADED)):
        rows = [r for r in conts if r["loaded"] == loaded]
        j = [r for r in rows if r["judged"]]
        hold = {k: sum(r["readings"][k] for r in j) for k in D.CONTAINER_READINGS}
        every = [k for k, n in hold.items() if n == len(j)] if len(j) >= minimum else []
        out["containers_" + group] = dict(
            first_measurement=True, rule_compared=D.RULES["sums"], listed=len(rows), judged=len(j),
            readings_hold=hold, readings_at_every_container=every, rows=rows,
            verdict=("observed: " + ", ".join(every)) if every else
            "no reading holds at every judged container" if len(j) >= minimum else "too few containers judged")
    return out


# ---------------------------------------------------------------------------------------------------- part B

def dose_lines(lines):
    """cure and dose rows of one EfDose call, and whether its end line came."""
    cures, doses, ended = [], [], False
    for kind, words in lines:
        if kind == "cure":
            x = _floats(words, 8)
            if x:
                cures.append(dict(c=int(x[0]), o0=x[1], o1=x[2], set=x[3], hs=int(x[4]), hm=int(x[5]), count=x[6]))
        elif kind == "dose":
            x = _floats(words, 9)
            if x:
                doses.append(dict(c=int(x[0]), i=int(x[1]), hs=int(x[2]), hm=int(x[3]), c0=x[4], c1=x[5], before=x[6],
                                  after=x[7]))
        elif kind == "doseend":
            ended = True
    return cures, doses, ended


def part_b(found, reads, inputs):
    rest, items = {}, {}
    stacked, judged_lines = 0, 0
    for rd in reads:
        if rd.get("question") != "dose":
            continue
        cures, doses, ended = dose_lines(found.get(rd["tag"], []))
        it = items.setdefault(rd["item"], dict(item=rd["item"], odds=rd["odds"], magnitude=rd["magnitude"],
                                                calls=0, ended=0, dose_lines=0, judged_doses=0, cure_lines=0,
                                                stacked_cures=0, wrong=[]))
        it["calls"] += 1
        it["ended"] += ended
        m, k = rd["magnitude"], rd["odds"]
        rows = sorted([("cure", x["c"], 0, x) for x in cures] + [("dose", x["c"], 1 + x["i"], x) for x in doses],
                      key=lambda r: (r[1], r[2]))
        for kind, _, _, x in rows:
            if kind == "cure":
                it["cure_lines"] += 1
                if k not in rest:
                    rest[k] = x["o0"]  # the first cure of this odds value in the run: its value at the save
                r = rest[k]
                bad = []
                if abs(x["o1"] - r) > D.ODDS_TOL:
                    bad.append("the cure did not bring the odds to their rest")
                if abs(x["set"] - x["o1"]) > D.ODDS_TOL:
                    bad.append("the probe had to set the odds back")
                if x["hs"] != 0:
                    bad.append("HasSpell 1 after a cure")
                judged_lines += 1
                if x["o0"] >= r + 2 * m - D.ODDS_TOL and not bad:
                    it["stacked_cures"] += 1
                    stacked += 1
                if bad:
                    it["wrong"] += bad
            else:
                it["dose_lines"] += 1
                if x["before"] + m > D.ODDS_CAP:
                    continue  # reported: above the scope fixed beforehand
                it["judged_doses"] += 1
                judged_lines += 1
                bad = []
                if abs(x["after"] - x["before"] - m) > D.ODDS_TOL:
                    bad.append("a dose did not raise the odds by its magnitude")
                if x["hs"] != 0:
                    bad.append("HasSpell 1 after a dose")
                if bad:
                    it["wrong"] += bad
    calls_per_item = len(D.DOSE_CALLS)
    doses_per_item = sum(n for _, n in D.DOSE_CALLS)
    for it in items.values():
        it["judged"] = it["calls"] == calls_per_item and it["ended"] == calls_per_item and \
            it["dose_lines"] == doses_per_item and it["judged_doses"] >= doses_per_item - 1
    ji = [it for it in items.values() if it["judged"]]
    any_wrong = any(it["wrong"] for it in items.values())
    mags = {it["magnitude"] for it in ji}
    separated = len(mags) >= D.MIN_MAGNITUDES and stacked >= D.MIN_STACKED_CURES
    return {"addiction_odds": dict(
        rule=D.RULES["odds"], items=list(items.values()), judged_items=len(ji), magnitudes=sorted(mags),
        stacked_cures=stacked, judged_lines=judged_lines, rest={k: v for k, v in sorted(rest.items())},
        verdict=_verdict(len(ji), D.MIN_ITEMS, any_wrong, separated))}


# ---------------------------------------------------------------------------------------------------- run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    reads, inputs, part = e["reads"], e["inputs"], e["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf4-preregistration.md", part=part, design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf4.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")))
    players = [found.get(r["tag"], []) for r in reads if r.get("question") == "where"]
    result["player_levels"] = [int(float(w[6])) if l and l[0][0] == "player" and len(w := l[0][1]) == 7
                               and NUMBER.fullmatch(w[6]) else None for l in players]
    if part == "B":
        av = [found.get(r["tag"], []) for r in reads if r.get("question") == "av"]
        result["slots_set"] = sum(1 for l in av if l and l[0][0] == "hitsav" and l[0][1][-1:] == ["1"])
    result["verdicts"] = part_a(found, reads, inputs) if part == "A" else part_b(found, reads, inputs)
    write_json(run / "analysis-cf4.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf4.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items() if isinstance(x, dict) and "verdict" in x}
    print(f"CF4 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
