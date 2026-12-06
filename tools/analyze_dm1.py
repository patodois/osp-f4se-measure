#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""DM1 analysis (docs/dm1.md): hit events matched to health drops, loss classes per exposure, and the rows' decision
rules, fixed before the first run. Writes analysis-dm1.json into the run.

Actors are named by their slot and case, weapons by role, never by form ID, in every field the summary takes.

Version 3 (after the second pilot, before parts A and B): an exposure counts only the hits whose source is its weapon
(the pilot's attacker kept its own weapon); rows 4 and 5 (energy) are judged on the player's shots, class by class
(a shot's loss falls in one of a few classes, as head and body hits differ), at the resistances the probe read back.

Version 2 (after the first pilot; reported, not judged): the hit event's rads and the guard's events, the attacker's
distance in Watch and Fight, the weapon each Gear and Fight finds equipped, the per-hit losses and rads read from
consecutive hit events (`event_losses`), and whether the player died."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from analysis_common import fit
from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json

E2_D = 6.6              # E2's one-hit reading at R 0 (results/e2-windows-2026-12-05.json)
E2_LOSS = {10: 2.8376, 50: 1.5770, 100: 1.2245}
E2_RATIO = 6.6 / 8      # E2's D against its weapon record's base damage
ONE_HIT_TOL = 0.005     # row 1: the modal single-hit loss against E2's numbers
CLASS_GAP = 0.01        # losses closer than this belong to one class
REL_TOL = 0.005         # rows 3 to 6: a predicted loss agrees within 0.5 %
RATIO_TOL = 0.01        # row 2: D / base within 1 % of E2's ratio
MIN_SINGLE = 10         # rows 1 to 3, 5, 6: single-hit drops needed for a verdict
WINDOW_BEFORE = 0.25    # a hit event belongs to a drop from 0.25 s before it ...
WINDOW_AFTER = 1.0      # ... to 1 s after it
E2_WINDOW = 0.5         # E2's window length, for the two-hits-in-a-window count
VALUE_TOL = 0.01        # rows 7 and the restore check
ATTACKER = 1            # the attacker's slot in the exposures


def _num(word):
    return float(word) if NUMBER.fullmatch(word) else None


def _int(word):
    return int(word) if INTEGER.fullmatch(word) else None


# ------------------------------------------------------------------------------------------------------- parsing

def events(found):
    """The instance's events in log order: dicts with kind, seq, t and their fields; malformed ones counted apart."""
    out, bad = [], 0
    for kind, w in found.get("ev", []):
        if kind == "hit" and len(w) in (12, 13):
            v = [_num(x) for x in w]
            if None in v:
                bad += 1
                continue
            out.append(dict(kind="hit", seq=int(v[0]), t=v[1], target=int(v[2]), aggressor=int(v[3]),
                            aggressor_known=v[4] != 0, source_known=v[5] != 0, projectile_known=v[6] != 0,
                            power=int(v[7]), sneak=int(v[8]), bash=int(v[9]), blocked=int(v[10]), health=v[11],
                            rads=v[12] if len(v) == 13 else None, source=int(v[5])))
        elif kind == "guard" and len(w) == 7:
            v = [_num(x) for x in w]
            if None in v:
                bad += 1
                continue
            out.append(dict(kind="guard", seq=int(v[0]), t=v[1], health=v[2], rads=v[3], health_after=v[4],
                            rads_after=v[5], disarmed=int(v[6])))
        elif kind in ("dying", "death") and len(w) == 6:
            v = [_num(x) for x in w]
            if None in v:
                bad += 1
                continue
            out.append(dict(kind=kind, seq=int(v[0]), t=v[1], slot=int(v[2]), killer=int(v[3]),
                            killer_known=v[4] != 0, dead=int(v[5])))
        else:
            bad += 1
    return out, bad


def watch_lines(lines):
    """One Watch call: start, drops, restores, end (None when it did not answer as written)."""
    if not lines or lines[0][0] != "watch" or len(lines[0][1]) not in (9, 10):
        return None
    s = [_num(x) for x in lines[0][1]]
    if None in s[:4]:
        return None
    w = dict(t0=s[0], health=s[1], base=s[2], maximum=s[3],
             resist=dict(zip(("dr", "er", "pr", "rr", "rads"), s[4:9])), drops=[], restores=[], end=None,
             attacker_distance=s[9] if len(s) == 10 else None)
    for kind, words in lines[1:]:
        v = [_num(x) for x in words]
        if kind == "drop" and len(v) == 4 and None not in v:
            w["drops"].append(dict(t=v[1], before=v[2], after=v[3], loss=v[2] - v[3]))
        elif kind == "restore" and len(v) == 3 and None not in v:
            w["restores"].append(dict(t=v[0], before=v[1], after=v[2]))
        elif kind == "watchend" and len(words) in (6, 7):
            w["end"] = dict(polls=_int(words[0]), drops=_int(words[1]), t=_num(words[2]), health=_num(words[3]),
                            rads=_num(words[4]), dead=_int(words[5]),
                            attacker_distance=_num(words[6]) if len(words) == 7 else None)
    return w


def state_words(words):
    """StateText's words: slot dead bleeding essential health base killerslot killerid + RefText (8 words)."""
    if len(words) < 8:
        return None
    v = [_num(x) for x in words[:8]]
    if None in v:
        return None
    return dict(slot=int(v[0]), dead=int(v[1]), bleeding=int(v[2]), essential=int(v[3]), health=v[4], base=v[5],
                killer=int(v[6]), killer_known=v[7] != 0, loaded=_int(words[12]) if len(words) >= 13 else None)


# ------------------------------------------------------------------------------------------------------ the losses

def classes(losses):
    """Loss classes: sorted losses split where neighbours differ by more than CLASS_GAP; each class with its count,
    median, min and max."""
    out, group = [], []
    for x in sorted(losses):
        if group and x - group[-1] > CLASS_GAP:
            out.append(group)
            group = []
        group.append(x)
    if group:
        out.append(group)
    return [dict(loss=round(g[len(g) // 2], 4), count=len(g), low=round(g[0], 4), high=round(g[-1], 4)) for g in out]


def modal(cls):
    """The class with the most members (ties: the smallest loss)."""
    return max(cls, key=lambda c: (c["count"], -c["loss"])) if cls else None


def match(drops, hits):
    """Each hit goes to the drop closest in time within [drop - WINDOW_BEFORE, drop + WINDOW_AFTER]; returns, per drop,
    its hits."""
    per = [[] for _ in drops]
    for h in hits:
        best = None
        for i, d in enumerate(drops):
            if d["t"] - WINDOW_BEFORE <= h["t"] <= d["t"] + WINDOW_AFTER:
                gap = abs(h["t"] - d["t"])
                if best is None or gap < best[0]:
                    best = (gap, i)
        if best is not None:
            per[best[1]].append(h)
    return per


def exposure(read, lines, evs, weapon_id=None):
    """One exposure: its drops matched to the attacker's hits on the player with the exposure's weapon (version 3;
    hits from another source are counted apart)."""
    w = watch_lines(lines)
    out = dict(case=read["case"], weapon=read["weapon"], seconds=read["seconds"], asked=read["resist"],
               armour=read.get("armour", []))
    if w is None:
        out.update(state="no answer")
        return out
    t1 = (w["end"] or {}).get("t") or (w["drops"][-1]["t"] if w["drops"] else w["t0"])
    hits = [e for e in evs if e["kind"] == "hit" and e["target"] == 0 and w["t0"] - WINDOW_BEFORE <= e["t"] <= t1 +
            WINDOW_AFTER]
    by_attacker = [h for h in hits if h["aggressor"] == ATTACKER]
    from_attacker = [h for h in by_attacker if weapon_id is None or h.get("source") == weapon_id]
    per = match(w["drops"], from_attacker)
    single = [(d, hs[0]) for d, hs in zip(w["drops"], per) if len(hs) == 1]
    plain = [d["loss"] for d, h in single if not h["power"]]
    power = [d["loss"] for d, h in single if h["power"]]
    gaps = [b["t"] - a["t"] for a, b in zip(from_attacker, from_attacker[1:])]
    out.update(state="answered", read_resist=w["resist"], health_start=w["health"], maximum=w["maximum"],
               polls=(w["end"] or {}).get("polls"), drops=len(w["drops"]), hits=len(hits),
               hits_from_attacker=len(from_attacker), hits_other_weapon=len(by_attacker) - len(from_attacker),
               hits_from_others=len(hits) - len(by_attacker),
               power_hits=sum(h["power"] for h in from_attacker), blocked_hits=sum(h["blocked"] for h in from_attacker),
               single_hit_drops=len(single), drops_without_hit=sum(1 for hs in per if not hs),
               drops_with_several_hits=sum(1 for hs in per if len(hs) > 1),
               hits_without_drop=len(from_attacker) - sum(len(hs) for hs in per),
               two_hits_within_e2_window=sum(1 for g in gaps if g < E2_WINDOW),
               classes_plain=classes(plain), classes_power=classes(power),
               classes_all_drops=classes([d["loss"] for d in w["drops"]]),
               restores=[dict(before=r["before"], after=r["after"],
                              back_to_maximum=abs(r["after"] - w["maximum"]) <= VALUE_TOL) for r in w["restores"]],
               rads_start=w["resist"].get("rads"), rads_end=(w["end"] or {}).get("rads"),
               dead_at_end=(w["end"] or {}).get("dead"))
    span = (w["end"] or {}).get("t")
    out.update(attacker_distance=[w["attacker_distance"], (w["end"] or {}).get("attacker_distance")],
               seconds_per_poll=round((span - w["t0"]) / out["polls"], 4) if span and out["polls"] else None,
               event_losses=event_losses(from_attacker, w))
    m = modal(out["classes_plain"])
    out["d"] = m["loss"] if m else None
    out["d_count"] = m["count"] if m else 0
    mp = modal(out["classes_power"])
    out["power_loss"] = mp["loss"] if mp else None
    return out


def event_losses(hits, w):
    """Reported only (version 2): each hit's loss read from the hit events alone, the health of the event before it
    (or the exposure's start, or a restore's read after, whichever is latest before the hit) minus its own; and the
    rads each hit added (consecutive events). The first pilot's radiation hits merged in the drops; these did not."""
    marks = [(w["t0"], w["health"])] + [(r["t"], r["after"]) for r in w["restores"]]
    losses, rads = [], []
    prev = None
    for h in sorted(hits, key=lambda e: e["t"]):
        before = max([m for m in marks if m[0] <= h["t"]], default=None)
        ref = before
        if prev is not None and (before is None or prev["t"] >= before[0]):
            ref = (prev["t"], prev["health"])
        if ref is not None and h["health"] >= 0:
            losses.append(round(ref[1] - h["health"], 4))
        if prev is not None and h.get("rads") is not None and prev.get("rads") is not None:
            rads.append(round(h["rads"] - prev["rads"], 4))
        prev = h
    return dict(n=len(losses), classes=classes(losses), rads_per_hit=classes(rads))


# ------------------------------------------------------------------------------------------------- the predictions

def multiplier(kind, d, r, s, bounds):
    """The loss / D at resistance r for damage type kind: (f·D/R)^e, R 0 giving 1; bounds 'none', 'multiplier' (the
    multiplier held to [min, max] of the settings; the engine's) or 'reduction' (1 - multiplier held there)."""
    if r <= 0:
        return 1.0
    m = (s["factor"][kind] * d / r) ** s["exponent"][kind]
    lo, hi = s["min_reduction"][kind], s["max_reduction"][kind]
    if bounds == "multiplier":
        m = min(max(m, lo if lo >= 0 else m), hi if hi >= 0 else m)
    elif bounds == "reduction":
        if hi >= 0:
            m = max(m, 1 - hi)
        if lo >= 0:
            m = min(m, 1 - lo)
    return m


BOUNDS = ("none", "multiplier", "reduction")


def agrees(observed, predicted):
    return observed is not None and predicted is not None and abs(observed - predicted) <= REL_TOL * max(
        abs(predicted), 1e-9)


def predictions(kind, d, r, s, observed):
    return {b: dict(predicted=round(d * multiplier(kind, d, r, s, b), 5),
                    agrees=agrees(observed, d * multiplier(kind, d, r, s, b))) for b in BOUNDS}


def by_case(exposures):
    return {e["case"]: e for e in exposures if e.get("state") == "answered"}


def enough(e):
    return e is not None and e.get("d_count", 0) >= MIN_SINGLE


# ------------------------------------------------------------------------------------------------------- the rows

def row1(ex):
    """E2's one-hit reading: the modal plain single-hit loss at R 0 equals 6.6 and at E2's other R its number."""
    points = []
    for r, want in [(0, E2_D)] + sorted(E2_LOSS.items()):
        e = ex.get(f"e2_r{r}")
        if e is None:
            continue
        points.append(dict(r=r, e2=want, d=e["d"], single=e["d_count"], power_loss=e["power_loss"],
                           agrees=e["d"] is not None and abs(e["d"] - want) <= ONE_HIT_TOL, judged=enough(e)))
    any_hits = any(e.get("hits", 0) for e in ex.values())
    if not points or not points[0]["judged"]:
        v = "inconclusive"
    elif all(p["agrees"] for p in points if p["judged"]):
        v = "confirmed"
    else:
        v = "corrected"
    return dict(verdict=v, points=points, route="hit events" if any_hits else "drops only",
                two_hits_within_e2_window=sum(e.get("two_hits_within_e2_window", 0) for k, e in ex.items()
                                              if k.startswith("e2_r")))


def row2(ex, inputs):
    """D from the weapon record: D / base equal to E2's 0.825 within 1 % for every weapon at R 0."""
    base = {"e2": inputs["attacker"]["base_damage"]}
    base.update({w["role"]: w["base_damage"] for w in inputs["weapons"]})
    rows = []
    for role, b in base.items():
        e = ex.get("e2_r0" if role == "e2" else f"{role}_r0")
        if e is None:
            continue
        ratio = e["d"] / b if e["d"] is not None and b else None
        rows.append(dict(weapon=role, base_damage=b, d=e["d"], single=e["d_count"], ratio=round(ratio, 5) if ratio
                         else None, agrees=ratio is not None and abs(ratio - E2_RATIO) <= RATIO_TOL * E2_RATIO,
                         judged=enough(e), power_loss=e["power_loss"]))
    judged = [r for r in rows if r["judged"]]
    v = "inconclusive" if len(judged) < 2 else "confirmed" if all(r["agrees"] for r in judged) else "corrected"
    return dict(verdict=v, weapons=rows)


def row3(ex, s):
    """Losses outside E2's range (R 1, 200, 10000 and E2's 10, 50, 100) against the formula from this run's D."""
    d0 = ex.get("e2_r0")
    if not enough(d0):
        return dict(verdict="inconclusive", reason="no judged D at R 0", points=[])
    pts = []
    for case, e in sorted(ex.items()):
        if not case.startswith("e2_r") or case == "e2_r0":
            continue
        r = e["asked"].get("dr")
        pts.append(dict(r=r, loss=e["d"], single=e["d_count"], judged=enough(e),
                        **predictions("physical", d0["d"], r, s, e["d"])))
    judged = [p for p in pts if p["judged"]]
    engine = [p for p in judged if p["r"] in (1, 10000)]
    if not judged:
        v = "inconclusive"
    elif all(p["multiplier"]["agrees"] for p in judged):
        v = "confirmed"
    else:
        v = "corrected"
    bounds = None
    if engine:
        bounds = [b for b in BOUNDS if all(p[b]["agrees"] for p in engine)]
    return dict(verdict=v, d=d0["d"], points=pts, bounds_agreeing=bounds,
                bounds_verdict=None if not engine else "confirmed" if bounds == ["multiplier"] else
                "inconclusive" if not bounds or "multiplier" in bounds else "corrected")


def shot_rule(points, kind, s):
    """Rows 4 and 5 from version 3: `points` are the player's shot points of one weapon, each with the victim's
    resistance of `kind` (r), whether the probe read back what it set (set), and the losses. The reference is the point
    at r 0 with the other resistance 0; its loss classes are the D values (one per class: head and body hits differ).
    At every other judged point each class must agree with the formula from some reference class (engine bounds)."""
    hit = lambda ls: [l for l in ls if l > 1e-4]
    if not any(p["losses"] for p in points):
        return dict(verdict="inconclusive", reason="no shot answered", points=[])
    if not any(hit(p["losses"]) for p in points):
        return dict(verdict="does not fit", reason="no shot lowered the victim's health", points=[])
    ref = next((p for p in points if p["r"] == 0 and p["other"] == 0 and p["set"]), None)
    d = classes(hit(ref["losses"])) if ref else []
    if not d:
        return dict(verdict="inconclusive", reason="no loss at resistance 0", points=[])
    out = []
    for p in points:
        if p is ref:
            continue
        cls = classes(hit(p["losses"]))
        row = dict(r=p["r"], other=p["other"], set=p["set"], shots=len(p["losses"]), hits=len(hit(p["losses"])),
                   classes=cls, judged=p["set"] and bool(cls))
        if p["r"] == 0:  # the control: the other resistance only
            row["equals_d"] = all(any(agrees(c["loss"], x["loss"]) for x in d) for c in cls)
        else:
            for c in cls:
                c["agrees_from"] = {b: [x["loss"] for x in d if agrees(c["loss"], x["loss"] * multiplier(
                    kind, x["loss"], p["r"], s, b))] for b in BOUNDS}
            row["agrees"] = all(c["agrees_from"]["multiplier"] for c in cls)
        out.append(row)
    judged = [r for r in out if r["judged"]]
    ok = lambda r: r["agrees"] if r["r"] else r["equals_d"]
    v = "inconclusive" if not any(r["r"] for r in judged) else "confirmed" if all(ok(r) for r in judged) else "corrected"
    return dict(verdict=v, d_classes=d, points=out)


def shot_points(shots, weapon, kind):
    out = []
    for x in shots:
        if x.get("weapon", "player_weapon") != weapon:
            continue
        r, other = (x["resist"], x.get("er", 0)) if kind == "physical" else (x.get("er", 0), x["resist"])
        out.append(dict(r=r, other=other, set=x.get("set", True), losses=x["losses"]))
    return out


def row4(shots, s):
    """The player attacking: losses of the victim per shot; D at R 0; the formula at R 10 and 200."""
    if any("set" in x for x in shots):  # version 3
        return shot_rule(shot_points(shots, "player_weapon", "physical"), "physical", s)
    by_r = {}
    for x in shots:
        by_r.setdefault(x["resist"], []).extend(x["losses"])
    hit = {r: [l for l in ls if l > 1e-4] for r, ls in by_r.items()}
    if not any(by_r.values()):
        return dict(verdict="inconclusive", reason="no shot answered", shots=by_r)
    if not any(hit.values()):
        return dict(verdict="does not fit", reason="no shot lowered the victim's health", shots=by_r)
    d = modal(classes(hit.get(0, [])))
    if d is None:
        return dict(verdict="inconclusive", reason="no loss at R 0", shots=by_r)
    pts = []
    for r, ls in sorted(hit.items()):
        if r == 0:
            continue
        m = modal(classes(ls))
        pts.append(dict(r=r, loss=m["loss"] if m else None, **predictions("physical", d["loss"], r, s,
                                                                          m["loss"] if m else None)))
    v = "inconclusive" if not pts or any(p["loss"] is None for p in pts) else "confirmed" if all(
        p["multiplier"]["agrees"] for p in pts) else "corrected"
    return dict(verdict=v, d=d["loss"], d_count=d["count"], points=pts, shots={r: len(ls) for r, ls in by_r.items()},
                hits={r: len(ls) for r, ls in hit.items()})


def row5(ex, inputs, s, shots=()):
    """Each damage type: energy at its resistance 0, 10, 50, 100 against the formula with the type's settings, a
    power fit of the exponent, and the control (physical resistance 50 with energy resistance 0); radiation reported."""
    out = {}
    for t in inputs.get("typed", []):
        kind, res = t["type"], {"energy": "er", "poison": "pr", "radiation": "rr"}[t["type"]]
        mine = shot_points(shots, t["role"], kind)
        if mine:  # version 3: by the player's shots
            entry = dict(weapon=t["role"], typed_damage=t["typed_damage"], route="player's shots",
                         **shot_rule(mine, kind, s))
            out[kind if kind not in out else t["role"]] = entry
            continue
        cases = {c: e for c, e in ex.items() if e["weapon"] == t["role"] and "control" not in c}
        rows = []
        for c, e in sorted(cases.items(), key=lambda kv: kv[1]["asked"].get(res, 0)):
            rows.append(dict(r=e["asked"].get(res), loss=e["d"], single=e["d_count"], judged=enough(e),
                             rads_change=None if e["rads_start"] is None or e["rads_end"] is None else
                             round(e["rads_end"] - e["rads_start"], 4), hits=e["hits_from_attacker"]))
        entry = dict(weapon=t["role"], typed_damage=t["typed_damage"], rows=rows)
        zero = next((r for r in rows if r["r"] == 0 and r["judged"]), None)
        if kind == "radiation":
            entry["verdict"] = "reported"
        elif zero is None:
            entry["verdict"] = "inconclusive"
        else:
            d = zero["loss"]
            entry["d"], entry["ratio_to_typed"] = d, round(d / t["typed_damage"], 5)
            for r in rows:
                if r["r"]:
                    r.update(predictions(kind, d, r["r"], s, r["loss"]))
            judged = [r for r in rows if r["r"] and r["judged"]]
            fitted = [r for r in judged if r["loss"] and r["loss"] < d]
            if len(fitted) >= 2:
                f = fit([[1.0, math.log(r["r"])] for r in fitted], [math.log(r["loss"] / d) for r in fitted])
                entry["power_fit"] = dict(exponent=round(-f["coefficients"][1], 5),
                                          max_abs_residual=round(f["max_abs_residual"], 6))
            entry["verdict"] = "inconclusive" if not judged else "confirmed" if all(
                r["multiplier"]["agrees"] for r in judged) else "corrected"
            control = ex.get(f"{kind}_control_dr50")
            if enough(control):
                entry["control_dr50"] = dict(loss=control["d"], equals_d=agrees(control["d"], d))
        out[kind if kind not in out else t["role"]] = entry  # a second weapon of a type: by its role
    return out


def row6(ex, inputs, s):
    """Armour: the physical resistance read with none, one and two pieces worn, and the loss against the formula at
    that read value (adds) and at the naked value (not counted)."""
    naked = ex.get("naked")
    if not enough(naked):
        return dict(verdict="inconclusive", reason="no judged loss without armour")
    rating = {a["role"]: a["rating"] for a in inputs["armour"]}
    d = naked["d"]
    r0 = naked["read_resist"].get("dr") or 0.0
    # With R 0 read, D is the naked loss; else D from E2's ratio is not assumed: the formula is solved for D.
    rows = []
    for case in ("armour_1", "armour_2"):
        e = ex.get(case)
        if e is None:
            continue
        read = e["read_resist"].get("dr")
        sum_r = r0 + sum(rating[p] for p in e["armour"])
        rows.append(dict(case=case, worn=e["armour"], rating_sum=sum_r, read_dr=read, loss=e["d"], single=e["d_count"],
                         judged=enough(e), read_rises_by_rating=read is not None and abs(read - sum_r) <= VALUE_TOL,
                         at_rating_sum=predictions("physical", d, sum_r, s, e["d"])["multiplier"] if r0 == 0 else None,
                         equals_naked=agrees(e["d"], d)))
    judged = [r for r in rows if r["judged"]]
    if r0 != 0:
        v = "inconclusive"
    elif judged and all(r["read_rises_by_rating"] and r["at_rating_sum"]["agrees"] for r in judged):
        v = "confirmed"
    elif judged:
        v = "corrected"
    else:
        v = "inconclusive"
    return dict(verdict=v, naked_dr=r0, naked_loss=d, rows=rows)


def stats_rows(found, reads, inputs):
    """Row 7: level, health, AP and carry weight of each placed actor against M0 (the listed sum) and M1."""
    cases = {s["role"]: s for s in inputs.get("stats", [])}
    rows = []
    for r in reads:
        if r["question"] != "stats":
            continue
        lines = found.get(r["tag"], [])
        s = cases[r["case"]]
        if not lines or lines[0][0] != "stats" or len(lines[0][1]) != 13:
            rows.append(dict(case=r["case"], state="no answer"))
            continue
        v = [_num(x) for x in lines[0][1]]
        if None in v[:10]:
            rows.append(dict(case=r["case"], state="malformed"))
            continue
        level, (h, hb, _), (ap, apb, _), (cw, cwb, _) = v[0], v[1:4], v[4:7], v[7:10]
        st, en, ag = v[10], v[11], v[12]
        lst = s["listed"]
        m1 = None
        if None not in (st, en, ag):
            m1 = dict(health=lst["health"] + 5 * en + (level - 1) * (2.5 + 0.5 * en), ap=lst["ap"] + 60 + 10 * ag,
                      cw=lst["cw"] + 200 + 10 * st)
        read = dict(health=h, ap=ap, cw=cw)
        rows.append(dict(case=r["case"], creature=s["creature"], state="answered", level=level, record_level=s["level"],
                         read=read, base=dict(health=hb, ap=apb, cw=cwb), attributes=dict(strength=st, endurance=en,
                         agility=ag), listed={k: lst[k] for k in ("health", "ap", "cw")},
                         m0={k: abs(read[k] - lst[k]) <= VALUE_TOL for k in read},
                         m1=None if m1 is None else {k: abs(read[k] - m1[k]) <= VALUE_TOL for k in read},
                         m1_values=m1))
    judged = [x for x in rows if x["state"] == "answered" and not x["creature"]]
    verdict = {}
    for k in ("health", "ap", "cw"):
        if not judged:
            verdict[k] = "inconclusive"
        elif all(x["m1"] and x["m1"][k] for x in judged):
            verdict[k] = "M1 confirmed"
        elif all(x["m0"][k] for x in judged):
            verdict[k] = "M0 confirmed"
        else:
            verdict[k] = "corrected"
    seen = [x for x in judged if x["attributes"]["endurance"] is not None]
    health_fit = None
    if len(seen) >= 4:
        try:
            f = fit([[1.0, x["attributes"]["endurance"], x["level"] - 1, (x["level"] - 1) * x["attributes"]["endurance"]]
                     for x in seen], [x["read"]["health"] - x["listed"]["health"] for x in seen])
            health_fit = dict(coefficients=[round(c, 4) for c in f["coefficients"]],
                              max_abs_residual=round(f["max_abs_residual"], 4), reported_only=True)
        except ValueError as error:
            health_fit = dict(reason=str(error))
    return dict(rows=rows, verdicts=verdict, health_fit=health_fit)


def deaths(found, reads, evs):
    """Rows 8, 9 and 11: each hurt, Kill and fight, its states at 0, 1 and 3 s, and the events of its slot."""
    out = []
    for r in reads:
        if r["question"] not in ("hurt", "kill"):
            continue
        lines = found.get(r["tag"], [])
        if not lines or lines[0][1] == ["none"]:
            out.append(dict(case=r["case"], action=r["question"], group=r["group"], state="no answer"))
            continue
        t = _num(lines[0][1][0]) if lines[0][1] else None
        at = {}
        for kind, words in lines[1:]:
            if kind == r["question"] + "at" and words:
                at[words[0]] = state_words(words[1:])
        mine = [e for e in evs if e["kind"] in ("dying", "death") and e["slot"] == r["slot"] and t is not None and
                e["t"] >= t - 0.01]
        hits = [e for e in evs if e["kind"] == "hit" and e["target"] == r["slot"]]
        end = at.get("3")
        if end is None:
            out.append(dict(case=r["case"], action=r["question"], group=r["group"], state="no state at 3 s"))
            continue
        out.append(dict(case=r["case"], action=r["question"], group=r["group"], killer_asked=r.get("killer"),
                        state="answered", dead=end.get("dead"), bleeding=end.get("bleeding"),
                        essential=end.get("essential"), health_end=end.get("health"), killer=end.get("killer"),
                        killer_known=end.get("killer_known"), states={k: v and {x: v[x] for x in ("dead", "bleeding")}
                                                                      for k, v in at.items()},
                        events=[e["kind"] for e in sorted(mine, key=lambda e: e["seq"])],
                        event_killers=[e["killer"] for e in sorted(mine, key=lambda e: e["seq"])],
                        hits_before=len(hits)))
    return out


def fights(found, reads, evs):
    out = []
    for r in reads:
        if r["question"] == "status" and r["case"] == "fight victim":
            lines = found.get(r["tag"], [])
            s = state_words(lines[0][1]) if lines and lines[0][0] == "status" else None
            seq = sorted([e for e in evs if (e["kind"] == "hit" and e["target"] == r["slot"]) or
                          (e["kind"] in ("dying", "death") and e["slot"] == r["slot"])], key=lambda e: e["seq"])
            kinds = [e["kind"] for e in seq]
            out.append(dict(case="fight", dead=s and s["dead"], killer=s and s["killer"], events=kinds,
                            hits_before_dying=kinds.index("dying") if "dying" in kinds else len(kinds)))
    return out


def judge_deaths(rows, fight):
    answered = [r for r in rows if r["state"] == "answered"]
    plain_hurt = [r for r in answered if r["action"] == "hurt" and r["group"] == "plain"]
    other_hurt = [r for r in answered if r["action"] == "hurt" and r["group"] != "plain"]
    plain_kill = [r for r in answered if r["action"] == "kill" and r["group"] == "plain"]
    r8 = dict(verdict="inconclusive" if not plain_hurt else "confirmed" if all(r["dead"] == 1 for r in plain_hurt)
              else "corrected", aliased=[dict(case=r["case"], group=r["group"], dead=r["dead"], bleeding=r["bleeding"],
                                              essential=r["essential"]) for r in other_hurt])

    def killer_ok(r):
        return (r["killer_asked"] == -1 and not r["killer_known"]) or (r["killer_asked"] == r["killer"])
    r9 = dict(verdict="inconclusive" if not plain_kill else "confirmed" if all(
        r["dead"] == 1 and killer_ok(r) for r in plain_kill) else "corrected",
        rows=[dict(case=r["case"], dead=r["dead"], killer_as_asked=killer_ok(r), group=r["group"],
                   bleeding=r["bleeding"], essential=r["essential"]) for r in answered if r["action"] == "kill"])
    died = [r for r in answered if r["dead"] == 1]
    seqs = [r["events"] for r in died] + [f["events"][f["hits_before_dying"]:] for f in fight if f["dead"] == 1]
    ok = all(s[:2] == ["dying", "death"] for s in seqs)
    fight_ok = all(f["hits_before_dying"] >= 1 for f in fight if f["dead"] == 1)
    r11 = dict(verdict="inconclusive" if not seqs else "confirmed" if ok and fight_ok else "corrected",
               sequences=[dict(case=r["case"], action=r["action"], events=r["events"]) for r in answered] +
               [dict(case="fight", action="hits", events=f["events"]) for f in fight])
    return r8, r9, r11


def dead_at_start(found, reads):
    rows = []
    for r in reads:
        if r["question"] != "deadref":
            continue
        lines = found.get(r["tag"], [])
        if not lines or lines[0][0] != "deadref" or lines[0][1] == ["none"] or len(lines[0][1]) < 3:
            rows.append(dict(case=r["case"], flagged=r["flagged"], state="no answer"))
            continue
        w = lines[0][1]
        rows.append(dict(case=r["case"], flagged=r["flagged"], state="answered", dead=_int(w[0]), disabled=_int(w[1]),
                         loaded=_int(w[2])))
    judged = [x for x in rows if x["state"] == "answered" and x["loaded"] == 1 and x["disabled"] == 0]
    v = "inconclusive" if not judged else "confirmed" if all(x["dead"] == x["flagged"] for x in judged) else "corrected"
    counts = Counter((x["flagged"], x.get("dead"), x.get("loaded")) for x in rows)
    return dict(verdict=v, judged=len(judged), rows=len(rows),
                counts=[dict(flagged=k[0], dead=k[1], loaded=k[2], n=n) for k, n in sorted(counts.items(), key=str)])


def shots(found, reads):
    out = []
    asked = {r["tag"]: r for r in reads if r["question"] == "setv"}
    for r in reads:
        if r["question"] != "shots":
            continue
        losses = []
        for kind, w in found.get(r["tag"], []):
            if kind == "shot" and len(w) == 4 and None not in [_num(x) for x in w]:
                losses.append(_num(w[2]) - _num(w[3]))
        x = dict(resist=r["resist"], losses=losses, asked=r["shots"])
        if "setv" in r:  # version 3: the resistances the probe read back after setting them
            back = {}
            for tag in r["setv"]:
                lines = found.get(tag, [])
                w = lines[0][1] if lines and lines[0][0] == "setv" else []
                back[asked[tag]["av"]] = dict(asked=asked[tag]["value"], read=_num(w[1]) if len(w) >= 3 else None,
                                              method=_int(w[3]) if len(w) >= 4 else None)
            x.update(weapon=r["weapon"], er=r.get("er", 0), resist_read=back,
                     set=all(v["read"] is not None and abs(v["read"] - v["asked"]) <= VALUE_TOL
                             for k, v in back.items() if k in ("dr", "er")))
        out.append(x)
    return out


def weapon_roles(inputs):
    """Load-order form ID -> weapon role (the input's plugin is at index 0)."""
    out = {inputs["attacker"]["weapon"]: "e2"}
    out.update({w["id"]: w["role"] for w in inputs.get("weapons", []) + inputs.get("typed", [])})
    out[inputs["player_weapon"]["id"]] = "player_weapon"
    return out


def setup(found, reads, inputs):
    out = {}
    roles = weapon_roles(inputs)
    for r in reads:
        lines = found.get(r["tag"], [])
        if r["question"] == "arm":
            out["armed"] = bool(lines) and lines[0][1] == ["1"]
        elif r["question"] == "av":
            out.setdefault("avs_set", 0)
            out["avs_set"] += bool(lines) and lines[0][1][-1:] == ["1"]
        elif r["question"] in ("adopt", "adoptalias", "adoptref", "spawn", "gear", "wear", "setv", "fight", "remove"):
            w = lines[0][1] if lines else []
            out.setdefault("changes", []).append(dict(question=r["question"], case=r.get("case") or r.get("weapon") or
                                                      r.get("armour") or r.get("av"), slot=r.get("slot"),
                                                      answered=bool(lines) and lines[0][1] != ["none"],
                                                      words=len(lines[-1][1]) if lines else 0))
            if r["question"] == "wear" and lines and len(lines[0][1]) == 5:
                out["changes"][-1]["wear"] = dict(equipped=_int(lines[0][1][0]), dr=[_num(lines[0][1][1]),
                                                  _num(lines[0][1][2])], er=[_num(lines[0][1][3]),
                                                  _num(lines[0][1][4])])
            if r["question"] == "gear" and len(w) == 4:  # version 2
                out["changes"][-1]["gear"] = dict(equipped=_int(w[0]), ammo=_int(w[1]), tries=_int(w[2]),
                                                  holds=roles.get(_int(w[3]), "none" if w[3] == "0" else "other"))
            if r["question"] == "fight" and len(w) == 5:  # version 2
                out["changes"][-1]["fight"] = dict(distance=_num(w[1]), in_combat=_int(w[2]), target_slot=_int(w[3]),
                                                   holds=roles.get(_int(w[4]), "none" if w[4] == "0" else "other"))
            if r["question"] == "adoptalias" and lines:
                w = lines[-1][1]
                out["changes"][-1]["alias"] = dict(running=_int(w[0]) if w and w != ["none"] else None,
                                                   held=len(w) > 3 and w[2] != "-1",
                                                   state=state_words(w[2:]) if len(w) > 3 else None)
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    part = experiment["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) and hit counter (papyrus/osp_hits.psc); decision "
                         "rules in docs/dm1.md", part=part, design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=part == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-dm1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    evs, bad = events(found)
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")),
                               events=dict(Counter(e["kind"] for e in evs)), malformed_events=bad)
    s = inputs["settings"]
    result["setup"] = setup(found, reads, inputs)
    guards = [e for e in evs if e["kind"] == "guard"]
    result["guard"] = dict(n=len(guards), disarmed=sum(g["disarmed"] for g in guards),
                           rads_max=max([g["rads"] for g in guards], default=None))
    result["player_died"] = any(e["kind"] in ("dying", "death") and e["slot"] == 0 for e in evs)
    ids = {"e2": inputs["attacker"]["weapon"]}
    ids.update({w["role"]: w["id"] for w in inputs.get("weapons", []) + inputs.get("typed", [])})
    v3 = experiment.get("design_version", 1) >= 3
    exposures = [exposure(r, found.get(r["tag"], []), evs, ids.get(r["weapon"]) if v3 else None) for r in reads
                 if r["question"] == "watch"]
    result["exposures"] = exposures
    ex = by_case(exposures)
    result["restores"] = dict(n=sum(len(e.get("restores", [])) for e in exposures),
                              back_to_maximum=sum(x["back_to_maximum"] for e in exposures
                                                  for x in e.get("restores", [])))
    rows = deaths(found, reads, evs)
    fight = fights(found, reads, evs)
    r8, r9, r11 = judge_deaths(rows, fight)
    result["rows"] = {
        "1_e2_one_hit": row1(ex),
        "2_weapons": row2(ex, inputs),
        "3_outside_e2": row3(ex, s),
        "4_player_attacking": row4(shots(found, reads), s),
        "5_damage_types": row5(ex, inputs, s, shots(found, reads)),
        "6_armour": row6(ex, inputs, s),
        "7_npc_values": stats_rows(found, reads, inputs),
        "8_death_at_zero": r8,
        "9_kill": r9,
        "10_dead_at_start": dead_at_start(found, reads),
        "11_event_order": r11,
        "hit_damage_restorable": dict(verdict="inconclusive" if not result["restores"]["n"] else "confirmed" if
                                      result["restores"]["n"] == result["restores"]["back_to_maximum"] else "corrected",
                                      **result["restores"]),
    }
    result["deaths"], result["fights"] = rows, fight
    write_json(run / "analysis-dm1.json", result)
    return result


def verdict_of(row):
    if "verdict" in row:
        return row["verdict"]
    if "verdicts" in row:
        return row["verdicts"]
    return {k: v.get("verdict") for k, v in row.items() if isinstance(v, dict)}


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_dm1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: verdict_of(x) for k, x in a.get("rows", {}).items()}
    print(f"DM1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; events "
          f"{p.get('events')}; armed {a.get('setup', {}).get('armed')}; player died {a.get('player_died')}; "
          f"guard {(a.get('guard') or {}).get('n')}; rows {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
