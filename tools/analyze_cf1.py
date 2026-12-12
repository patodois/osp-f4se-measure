#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF1 analysis (docs/cf1.md): the probe's log of one part against the predictions fixed in
docs/cf1-preregistration.md before the run, and the decision rules fixed there.

    python3 tools/analyze_cf1.py RUN

Writes RUN/analysis-cf1.json. Records appear by their roles in the private input (subjects s1..., places p1...,
relative bases r1..., weapons energy and energy_alt), never by form ID or name.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from analyze_dm1 import REL_TOL, agrees, classes, shots
from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json
import cf1_design

# Decision thresholds, fixed in docs/cf1-preregistration.md.
MIN_359_PARENTS = 12     # judged parent and grandparent cases (of 28) for a verdict on rule 682
MIN_73 = 15              # answered cases (of 20) for rule 683
MIN_560_BASE_OWN = 4     # answered base reads of the own keyword (of 5) for rule 684
MIN_ZERO = 9             # answered level-1 points (of 11) for rule 238
MIN_FLOOR = 27           # answered points at levels 13, 17 and 26 (of 33) for the floor rule
MIN_HITS = 4             # hits at a shot point for it to be judged
MIN_SHOT_POINTS = 8      # judged non-reference shot points (of 10) for rule 647


def _num(word):
    return float(word) if NUMBER.fullmatch(word) else None


def _value(v):
    return int(v) if v is not None and float(v).is_integer() else v


def _verdict(n, enough, wrong):
    """refuted when any judged case disagrees; confirmed when none does and enough were judged; else inconclusive."""
    return "refuted" if wrong else "confirmed" if n >= enough else "inconclusive"


# ---------------------------------------------------------------------------------------------------- part A

def read_row(r, lines):
    """The answer of one read: console (the scratch global), Ask, Player or Placed."""
    if not lines:
        return dict(answered=False, reason="no probe line")
    kind, words = lines[0]
    if r["function"] == "GlobalValue":
        v = _num(words[0]) if kind == "global" and words else None
        if v is None:
            return dict(answered=False, reason="the global was not read")
        if v == cf1_design.SENTINEL:
            return dict(answered=False, reason="the console's set left the sentinel")
        return dict(answered=True, value=_value(v))
    if r["function"] == "Ask":
        if kind != "ask" or not words or words == ["none"] or not all(INTEGER.fullmatch(w) for w in words):
            return dict(answered=False, reason="no subject or malformed")
        return dict(answered=True, values=[int(w) for w in words[1:]])
    if r["function"] == "Player":
        if kind != "player" or len(words) != 7 or _num(words[6]) is None:
            return dict(answered=False, reason="malformed")
        return dict(answered=True, level_read=int(_num(words[6])))
    if r["function"] == "Placed":
        if kind != "placed" or not words or words == ["none"] or _num(words[0]) is None:
            return dict(answered=False, reason="no actor placed")
        return dict(answered=True, value=_value(_num(words[0])))
    return dict(answered=False, reason="not a read of this analysis")


def part_a(found, reads, inputs):
    places = {p["role"]: p for p in inputs["places"]}
    rows = []
    for r in reads:
        a = read_row(r, found.get(r["tag"], []))
        rows.append(dict(r, **a))
    # The console's pick: a placed subject's console reads count only when getisid gave 1.
    pick = {r["subject"]: r.get("value") == 1 for r in rows if r.get("row") == 0}
    # Where each subject is, per place, from the Papyrus route: its parent cell (67) and current location (359).
    where = {}
    for r in rows:
        if r.get("route") != "papyrus" or not r["answered"] or len(r.get("values", [])) != 2:
            continue
        key = (r["place"], r["subject"])
        w = where.setdefault(key, dict(in_place=set(), current=set()))
        if r["row"] == 67:
            w["in_place"].add(r["values"][0])
        elif r["row"] == 359:
            own = places[r["place"]]["locations"]["own"]
            w["current"].add("own" if r["values"][1] == own else "none" if r["values"][1] == 0 else "another")
    located = {k: v["in_place"] == {1} and v["current"] == {"own"} for k, v in where.items()}

    def usable(r):
        if not r["answered"]:
            return False
        return r["route"] == "papyrus" or r["subject"] == "player" or pick.get(r["subject"]) is True

    out = {}
    # Rule 682: function 359 (console) and IsInLocation (Papyrus).
    cases = []
    for r in rows:
        if r.get("row") != 359:
            continue
        got = r.get("value") if r["route"] == "console" else (r["values"][0] if r.get("values") else None)
        judged = usable(r) and located.get((r["place"], r["subject"]), False)
        cases.append(dict(place=r["place"], subject=r["subject"], route=r["route"], case=r["case"],
                          expect=r["expect"], value=got if r["answered"] else None, judged=judged,
                          agrees=judged and got == r["expect"]))
    judged = [c for c in cases if c["judged"]]
    up = [c for c in judged if c["case"] in ("parent", "grandparent")]
    out[cf1_design.RULES[359]] = dict(
        verdict=_verdict(len(up), MIN_359_PARENTS, [c for c in judged if not c["agrees"]]),
        judged=len(judged), judged_parent_grandparent=len(up), disagree=[c for c in judged if not c["agrees"]],
        not_located=sorted({f"{p}/{s}" for (p, s), ok in located.items() if not ok}), cases=cases)
    # Cell reads (67) are reported: they are where-the-subject-is, not a rule of this batch.
    out["cell_reads"] = [dict(place=r["place"], subject=r["subject"], route=r["route"],
                              value=r.get("value") if r["route"] == "console" else (r.get("values") or [None])[0])
                         for r in rows if r.get("row") == 67]
    # Rule 683: function 73 (console) and GetFactionRank (Papyrus) for a faction the base does not list.
    cases = []
    for r in rows:
        if r.get("row") != 73:
            continue
        got = r.get("value") if r["route"] == "console" else (r["values"][1] if len(r.get("values", [])) == 2 else None)
        member = r["values"][0] if r["route"] == "papyrus" and len(r.get("values", [])) == 2 else None
        ok = usable(r) and got is not None
        cases.append(dict(subject=r["subject"], route=r["route"], case=r["case"], expect=-2, value=got,
                          in_faction=member, judged=ok, agrees=ok and got == -2))
    judged = [c for c in cases if c["judged"]]
    out[cf1_design.RULES[73]] = dict(verdict=_verdict(len(judged), MIN_73, [c for c in judged if not c["agrees"]]),
                                     judged=len(judged), disagree=[c for c in judged if not c["agrees"]],
                                     in_faction=dict(Counter(c["in_faction"] for c in cases if c["route"] == "papyrus")),
                                     cases=cases)
    # Rule 684: Form.HasKeyword on the base (the rule) and HasKeyword / 560 on the reference (unchanged).
    cases = []
    for r in rows:
        if r.get("row") != 560:
            continue
        if r["route"] == "console":
            cases.append(dict(subject=r["subject"], on="reference", route="console", case=r["case"],
                              expect=r["expect"], value=r.get("value"), judged=usable(r),
                              agrees=usable(r) and r.get("value") == r["expect"]))
            continue
        v = r.get("values") if r["answered"] and len(r.get("values", [])) == 2 else None
        for on, i, want in (("reference", 0, r["expect"]), ("base", 1, r["expect_base"])):
            cases.append(dict(subject=r["subject"], on=on, route="papyrus", case=r["case"], expect=want,
                              value=v[i] if v else None, judged=v is not None, agrees=v is not None and v[i] == want))
    judged = [c for c in cases if c["judged"]]
    base_own = [c for c in judged if c["on"] == "base" and c["case"] == "own"]
    out[cf1_design.RULES[560]] = dict(
        verdict=_verdict(len(base_own), MIN_560_BASE_OWN, [c for c in judged if not c["agrees"]]),
        judged=len(judged), judged_base_own=len(base_own), disagree=[c for c in judged if not c["agrees"]],
        cases=cases)
    # Rules 238 and the floor: the level of a placed relative-level actor at each player level.
    levels = {r["level"]: r.get("level_read") for r in rows if r.get("question") == "level"}
    cases = []
    for r in rows:
        if r.get("question") != "relative":
            continue
        set_ok = levels.get(r["level"]) == r["level"]
        ok = r["answered"] and set_ok
        cases.append(dict(base=r["base"], player_level=r["level"], word=r["word"], expect=r["expect"],
                          value=r.get("value"), player_level_read=levels.get(r["level"]), judged=ok,
                          agrees=ok and r.get("value") == r["expect"], rule=r["rule"]))
    for name in (cf1_design.RULES["relative"], cf1_design.RULES["relative_floor"]):
        mine = [c for c in cases if c["rule"] == name]
        judged = [c for c in mine if c["judged"]]
        enough = MIN_ZERO if name == cf1_design.RULES["relative"] else MIN_FLOOR
        out[name] = dict(verdict=_verdict(len(judged), enough, [c for c in judged if not c["agrees"]]),
                         judged=len(judged), disagree=[c for c in judged if not c["agrees"]], cases=mine)
    out["pick"] = pick
    out["located"] = {f"{p}/{s}": ok for (p, s), ok in located.items()}
    return out


# ---------------------------------------------------------------------------------------------------- part B

def part_b(found, reads, inputs):
    """Rule 647 from the run's own loss at energy resistance 0 of each weapon (its loss classes: head and body hits
    may differ), and the factor-two rule's 2T reported against that loss."""
    pts = shots(found, reads)
    typed = {t["role"]: t["typed_damage"] for t in inputs["b"]["typed"]}
    hit = lambda ls: [l for l in ls if l > 1e-4]
    out, weapons = [], {}
    for w in typed:
        mine = [p for p in pts if p.get("weapon") == w]
        ref = next((p for p in mine if p["resist"] == 0 and p["er"] == 0 and p["set"]), None)
        d = classes(hit(ref["losses"])) if ref else []
        weapons[w] = dict(typed_damage=typed[w], reference_classes=d,
                          reference_hits=len(hit(ref["losses"])) if ref else 0,
                          factor_two=dict(predicted=2 * typed[w],
                                          agrees=bool(d) and all(agrees(c["loss"], 2 * typed[w]) for c in d)))
        for p in mine:
            if p is ref:
                continue
            m = cf1_design.energy_multiplier(typed[w], p["er"])
            cls = classes(hit(p["losses"]))
            n = sum(c["count"] for c in cls)
            judged = bool(d) and p["set"] and n >= MIN_HITS
            row = dict(weapon=w, dr=p["resist"], er=p["er"], multiplier=round(m, 6), shots=len(p["losses"]),
                       hits=n, set=p["set"], classes=cls, judged=judged,
                       predicted=[round(x["loss"] * m, 4) for x in d],
                       factor_two_predicted=round(2 * typed[w] * m, 4))
            row["agrees"] = judged and all(any(agrees(c["loss"], x["loss"] * m) for x in d) for c in cls)
            out.append(row)
    judged = [r for r in out if r["judged"]]
    v = "inconclusive" if not all(w["reference_classes"] for w in weapons.values()) else _verdict(
        len(judged), MIN_SHOT_POINTS, [r for r in judged if not r["agrees"]])
    return {cf1_design.RULES["energy"]: dict(verdict=v, judged=len(judged), tolerance=REL_TOL,
                                             disagree=[r for r in judged if not r["agrees"]], points=out,
                                             weapons=weapons),
            cf1_design.RULES["factor_two"] + " (reported)": {w: x["factor_two"] for w, x in weapons.items()}}


def setup_b(found, reads):
    out = Counter()
    for r in reads:
        lines = found.get(r["tag"], [])
        if r["question"] in ("arm", "av", "spawn", "remove", "setv"):
            out[r["question"] + (" answered" if lines and lines[0][1] != ["none"] else " unanswered")] += 1
    return dict(out)


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    reads, inputs, part = e["reads"], e["inputs"], e["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc)" + (" and hit counter (papyrus/osp_hits.psc)"
                  if part == "B" else "") + "; predictions and decision rules in docs/cf1-preregistration.md",
                  part=part, design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")))
    if part == "A":
        result["verdicts"] = part_a(found, reads, inputs)
    else:
        result["setup"] = setup_b(found, reads)
        result["verdicts"] = part_b(found, reads, inputs)
    write_json(run / "analysis-cf1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items() if isinstance(x, dict) and "verdict" in x}
    print(f"CF1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
