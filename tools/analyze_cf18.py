# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF18's analysis (docs/cf18-preregistration.md), one run: the natives judged step by step by IT1's analysis
(tools/analyze_it1.py, natives, unchanged); each weight row's change of the player's GetInventoryWeight against count x
record weight; each row's count after the console's additem against its count before plus the count added; each Draws
call's draws against the outcomes the engine's reading of the list can give at the level the call read (IT1's
evaluator under its H0, unchanged); Running of the quests with and without DNAM bit 0. Verdicts by the
pre-registered protocol. Records appear by role, never by form ID or name.
usage: analyze_cf18.py RUN"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

import analyze_it1 as I
from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json
import cf18_design as D


def line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def inventory_weight(words):
    """GetInventoryWeight of an `inventory ACTOR WEIGHT VALUE N ...` line, or None."""
    if not words or len(words) < 4 or words[0] not in ("0", "1") or not NUMBER.fullmatch(words[1]):
        return None
    return None if I.inventory_words(words[3:], words[0] == "1") is None else float(words[1])


def _verdict(judged, wrong, minimum):
    return "refuted" if wrong else "confirmed" if judged >= minimum else "inconclusive"


def natives_rule(verdicts, names):
    got = {k: verdicts.get(k) for k in names}
    v = ("refuted" if any(x == "corrected" for x in got.values()) else
         "confirmed" if all(x == "confirmed" for x in got.values()) else "inconclusive")
    return dict(natives=got, verdict=v)


def weights(found, reads, inputs):
    rows = {w["role"]: w for w in inputs["weights"]}
    inv, holds = {}, {}
    for r in reads:
        if r.get("question") == "inv":
            inv[r["at"]] = inventory_weight(line(found, r, "inventory"))
        elif r.get("question") == "holds":
            v = line(found, r, "holds")
            holds[(r["role"], r["at"])] = int(v[0]) if v and INTEGER.fullmatch(v[0]) else None
    weight = dict(judged=0, disagree=0, unanswered=0, rows=[])
    setc = dict(judged=0, disagree=0, unanswered=0, rows=[])
    prev = inv.get("natives")
    for role, w in rows.items():
        it = inputs["items"][w["item"]]
        now = inv.get(role)
        if prev is None or now is None:
            weight["unanswered"] += 1
        else:
            want = w["count"] * it["weight"]
            ok = abs((now - prev) - want) <= D.WEIGHT_ABS + D.WEIGHT_REL * abs(now)
            weight["judged"] += 1
            weight["disagree"] += not ok
            weight["rows"].append(dict(role=role, kind=it["type"], change=round(now - prev, 4), predicted=round(want, 4),
                                       agrees=ok))
        prev = now
        a, b = holds.get((role, "start")), holds.get((role, "added"))
        if a is None or b is None:
            setc["unanswered"] += 1
        else:
            setc["judged"] += 1
            setc["disagree"] += b != a + w["count"]
            setc["rows"].append(dict(role=role, before=a, after=b, added=w["count"], agrees=b == a + w["count"]))
    weight["verdict"] = _verdict(weight["judged"], weight["disagree"], D.MIN["weight"])
    setc["verdict"] = _verdict(setc["judged"], setc["disagree"], D.MIN["set"])
    setc["scope"] = "the additem half: the console's removeitem is not on the closed command list"
    return weight, setc


def lists(found, reads, inputs):
    roles, cases = I.form_roles(inputs), {c["role"]: c for c in inputs["cases"]}
    rows, judged, bad = [], 0, 0
    for r in reads:
        if r.get("question") != "draws":
            continue
        s = I.draw_series(found.get(r["tag"], []), roles)
        row = dict(case=r["case"], phase=r["phase"], planned=r["draws"], valid=len(s["draws"]), invalid=s["invalid"],
                   left_not_empty=s["left_not_empty"], unknown_forms=s["unknown_forms"])
        if not s["start"] or len(s["draws"]) < D.MIN["draws"] or (s["end"] and s["end"]["level"] != s["start"]["level"]):
            row["judged"] = False
            rows.append(row)
            continue
        level = s["start"]["level"]
        dist = I.Evaluator(inputs, {}, level).give(cases[r["case"]]["list"], cases[r["case"]]["count"])
        support = {o for o, p in dist.items() if p}
        observed = Counter(s["draws"])
        outside = sum(n for o, n in observed.items() if o not in support)
        ok, p, _ = I.goodness(observed, dist)
        row.update(judged=True, level=level, outcomes_possible=len(support), outcomes_seen=len(observed),
                   outside=outside, agrees=outside == 0, even_choice_consistent=ok, even_choice_p=p)
        judged += 1
        bad += outside > 0
        rows.append(row)
    return dict(calls=len(rows), judged=judged, disagree=bad, cases=rows, verdict=_verdict(judged, bad, D.MIN["lists"]))


def start_quests(found, reads):
    out = dict(judged=0, running=0, unanswered=0, controls=0, controls_running=0)
    for r in reads:
        if r.get("question") != "running":
            continue
        w = line(found, r, "running")
        if not w or w[0] not in ("0", "1"):
            out["unanswered"] += 1
        elif r["flagged"]:
            out["judged"] += 1
            out["running"] += w[0] == "1"
        else:
            out["controls"] += 1
            out["controls_running"] += w[0] == "1"
    out["not_running"] = out["judged"] - out["running"]
    out["verdict"] = ("confirmed" if out["judged"] >= D.MIN["start"] and out["running"] == out["judged"]
                      else "inconclusive")
    return out


def levels(found, reads):
    out = {}
    for r in reads:
        if r.get("question") == "level":
            w = line(found, r, "player")
            out[r["at"]] = int(float(w[6])) if w and len(w) == 7 and NUMBER.fullmatch(w[6]) else None
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): Player, Inventory, Holds and Running (reads), IT1's "
                  "NativesItems, NativesEquip and Draws, after the console's player.additem and player.setlevel; "
                  "predictions and decision criteria in docs/cf18-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf18.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads, inputs = e["reads"], e["inputs"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    nat = I.natives(found, reads)
    nv = nat.get("verdicts") or {}
    weight, setc = weights(found, reads, inputs)
    V = {D.RULES["items"]: natives_rule(nv, D.ITEM_NATIVES), D.RULES["equip"]: natives_rule(nv, D.EQUIP_NATIVES),
         D.RULES["weight"]: weight, D.RULES["set"]: setc, D.RULES["lists"]: lists(found, reads, inputs),
         D.RULES["start"]: start_quests(found, reads)}
    result.update(verdicts=V, reported=dict(natives_read=nat.get("read"), drop={k: nv.get(k) for k in ("Drop", "DropObject")},
                                            natives_steps=nat.get("steps"), player_level=levels(found, reads)))
    write_json(run / "analysis-cf18.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf18.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF18 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
