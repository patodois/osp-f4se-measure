#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""EF1 analysis (docs/ef1.md): the probe's log of one part read into numbers and the verdicts of the decision rules
fixed in docs/ef1.md before any run.

    python3 tools/analyze_ef1.py RUN

Writes RUN/analysis-ef1.json. Items, spells and actor values appear by their roles in the private input; the
magnitudes and durations the predictions use are the records' (from the input). Part P is reported, never judged.

Design 2 (after the pilot): the percentage the probe reads is the value over the base and the permanent modifiers
(the pilot: a spell's +1 on speed read 101 / 100 = 1.01; an actor value of base 0 always reads 1), not over the
maximum; so the maximum is not read, and the layer of a change is told by the value and the base from a start with no
damage (restored by the console before the case): a rise from no damage is a modifier (a rise on the damage layer
only restores damage). The percentage's denominator (value / percentage, where the base is not 0) is reported.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import NUMBER, P_MIN, probe_lines
from experiment_core import write_json
import ef1_design

TOL_T = 0.75        # seconds: an end or a start found within this of the prediction
TOL_HEALTH = 2.0    # health or AP units on a total (polls every 0.05 s; a rate's part-second at either end)
TOL_LEVEL = 0.01    # a level (a modifier of 1, a read-back)
CHANCE_WIDTH = 0.15  # addiction: a 99.9 % interval no wider than this decides
CI_LEVEL = 0.999
INDEX_ROLE = {v: k for k, v in ef1_design.AV_INDEX.items()}


# ---------------------------------------------------------------------------- reading

def _num(w):
    return float(w) if NUMBER.fullmatch(w) else None


def _avs(words, index_role=None):
    index_role = INDEX_ROLE if index_role is None else index_role
    out = {}
    for w in words:
        parts = w.split(":")
        if len(parts) == 4 and parts[0].isdigit() and all(NUMBER.fullmatch(p) for p in parts[1:]):
            v, b, p = (float(x) for x in parts[1:])
            # den: the percentage's denominator (base and permanent modifiers; design 2), unknown at base 0
            out[index_role.get(int(parts[0]), parts[0])] = dict(
                v=v, b=b, p=p, den=v / p if p != 0 and b != 0 else None)
    return out


def _has(words):
    """(kind, value, fs) from `me|xs|xp|x V fs F`."""
    if len(words) >= 4 and words[2] == "fs":
        return words[0], int(float(words[1])), int(float(words[3]))
    return None, None, None


def track(lines, index_role=None):
    """One EfTrack call's lines: begin, actions, points (t, has, avs), end; None when absent or `none`. The actor
    values are named by `index_role` (index -> role; EF1's by default)."""
    t = dict(points=[], acts=[], end=None, t0=None)
    for kind, words in lines:
        if kind == "trk" and words == ["none"]:
            return None
        if kind == "trkbegin" and words:
            bar = words.index("|") if "|" in words else len(words)
            k, v, fs = _has(words[1:bar])
            t["t0"] = _num(words[0])
            t["points"].append(dict(t=0.0, kind=k, has=v, fs=fs, avs=_avs(words[bar + 1:], index_role)))
        elif kind == "act" and len(words) >= 3:
            t["acts"].append(dict(n=int(words[0]), t=_num(words[1]), result=words[2:]))
        elif kind == "trk" and len(words) >= 2:
            bar = words.index("|") if "|" in words else len(words)
            k, v, fs = _has(words[2:bar])
            ta, tb = _num(words[0]), _num(words[1])
            if ta is None or tb is None:
                continue
            t["points"].append(dict(t=(ta + tb) / 2, kind=k, has=v, fs=fs, avs=_avs(words[bar + 1:], index_role)))
        elif kind == "trkend" and len(words) >= 4:
            t["end"] = dict(lines=int(words[0]), t=_num(words[1]), count=int(words[2]), dead=int(words[3]))
    return t if t["points"] else None


def series(tr, role, key="v"):
    return [(p["t"], p["avs"][role][key]) for p in tr["points"] if role in p["avs"] and p["avs"][role][key] is not None]


def at(s, time):
    """The last value read at or before `time` (the first one when none)."""
    best = s[0][1]
    for t, v in s:
        if t <= time:
            best = v
    return best


def slope(s, a, b):
    pts = [(t, v) for t, v in s if a <= t <= b]
    if len(pts) < 3:
        return None
    mt = sum(t for t, _ in pts) / len(pts)
    mv = sum(v for _, v in pts) / len(pts)
    den = sum((t - mt) ** 2 for t, _ in pts)
    return sum((t - mt) * (v - mv) for t, v in pts) / den if den else None


def last_change(s, eps=TOL_LEVEL):
    """The time of the last read that differs from the one before it."""
    out = None
    for (t0, v0), (t1, v1) in zip(s, s[1:]):
        if abs(v1 - v0) > eps:
            out = t1
    return out


def first_change(s, eps=TOL_LEVEL):
    for (t0, v0), (t1, v1) in zip(s, s[1:]):
        if abs(v1 - v0) > eps:
            return t1
    return None


def act_time(tr, n):
    for a in tr["acts"]:
        if a["n"] == n:
            return a["t"]
    return None


def entry(inputs, form, av):
    for e in inputs["forms"][form]["entries"]:
        if e["av"] == av and e["arch"] == 0:
            return e
    return None


# ---------------------------------------------------------------------------- shapes

def shape_rate(tr, role, m, d):
    """The candidates of a rate entry of magnitude m for d seconds, from a damaged value."""
    s = series(tr, role)
    if len(s) < 5:
        return dict(model=None, reason="too few reads")
    v0 = s[0][1]
    jump = at(s, 0.5) - v0
    total = s[-1][1] - v0
    sl = slope(s, 1.0, d - 1.0)
    end = last_change(s)
    out = dict(jump_0_5s=round(jump, 3), total=round(total, 3), slope=None if sl is None else round(sl, 4),
               end=end, base_change=round(series(tr, role, "b")[-1][1] - series(tr, role, "b")[0][1], 4))
    mx = series(tr, role, "den")
    out["den_change"] = round(mx[-1][1] - mx[0][1], 4) if len(mx) >= 2 else None
    fits = []
    if (sl is not None and abs(sl - m) <= 0.1 * abs(m) and abs(total - m * d) <= max(TOL_HEALTH, 0.05 * abs(m * d))
            and abs(jump) < abs(m)):
        fits.append("rate")
    if abs(jump - m * d) <= max(TOL_HEALTH, 0.05 * abs(m * d)) and abs(total - m * d) <= max(TOL_HEALTH, 0.05 * abs(m * d)):
        fits.append("instant_total")
    if abs(jump - m) <= TOL_HEALTH and abs(total - m) <= TOL_HEALTH:
        fits.append("instant_one")
    if abs(total) < 0.2 * abs(m * d) and abs(jump) < abs(m):
        fits.append("slow_or_none")
    out["fits"] = fits
    out["model"] = fits[0] if len(fits) == 1 else None
    return out


def shape_instant(tr, role, m):
    s = series(tr, role)
    if len(s) < 3:
        return dict(model=None, reason="too few reads")
    v0 = s[0][1]
    jump = at(s, 0.5) - v0
    total = s[-1][1] - v0
    tol = max(0.5, 0.02 * abs(m))
    fits = []
    if abs(jump - m) <= tol and abs(total - m) <= tol:
        fits.append("instant")
    if abs(jump) < abs(m) / 2 and abs(total - m) <= tol:
        fits.append("spread")
    if abs(total) <= tol and abs(jump) <= tol:
        fits.append("none")
    b = series(tr, role, "b")
    mx = series(tr, role, "den")
    return dict(jump_0_5s=round(jump, 3), total=round(total, 3), fits=fits, model=fits[0] if len(fits) == 1 else None,
                base_change=round(b[-1][1] - b[0][1], 4),
                den_change=round(mx[-1][1] - mx[0][1], 4) if len(mx) >= 2 else None)


def layers(tr, role):
    """The change of value, base and the percentage's denominator (reported) from the first read to the largest change
    of the value; `start_above_base`: the first value less the base (no damage at the start when the case restored
    the value)."""
    s, b, mx = series(tr, role), series(tr, role, "b"), series(tr, role, "den")
    if len(s) < 2:
        return None
    i = max(range(len(s)), key=lambda k: abs(s[k][1] - s[0][1]))
    t = s[i][0]
    return dict(value=round(s[i][1] - s[0][1], 4), base=round(at(b, t) - b[0][1], 4),
                den=round(at(mx, t) - mx[0][1], 4) if mx else None, at=round(t, 2),
                start_above_base=round(s[0][1] - b[0][1], 4), pct_first=tr["points"][0]["avs"].get(role, {}).get("p"))


def layer_of(lay, m):
    """Design 2: the layer of a change of signed magnitude m from a start with no damage: `base` (the base moves by
    m), `modifier` (the value rises by m, the base does not: a rise from no damage is not the damage layer's),
    `damage_or_none` (the value does not move: a rise on the damage layer from no damage is nothing). A fall by m with
    the base fixed is a modifier or damage: undecided."""
    if lay is None:
        return None
    tol = TOL_LEVEL * max(1, abs(m))
    fits = []
    if abs(lay["base"] - m) <= tol and abs(lay["value"] - m) <= tol:
        fits.append("base")
    if abs(lay["value"] - m) <= tol and abs(lay["base"]) <= tol:
        fits.append("modifier" if m > 0 else "modifier_or_damage")
    if abs(lay["value"]) <= tol and abs(lay["base"]) <= tol:
        fits.append("damage_or_none")
    return fits


def level_window(tr, role, a, b):
    """The value's change from the first read, (min, max) over reads with a <= t <= b."""
    s = series(tr, role)
    vals = [v - s[0][1] for t, v in s if a <= t <= b]
    return (round(min(vals), 4), round(max(vals), 4)) if vals else None


def has_window(tr, field, a, b):
    vals = {p[field] for p in tr["points"] if a <= p["t"] <= b and p[field] is not None}
    return sorted(vals)


# ---------------------------------------------------------------------------- verdicts

def _verdict(models, expected, others=()):
    """confirmed when every case is the expected model; corrected when every case is one other named model;
    unexplained when a case fits none; inconclusive otherwise (several fit, or the cases disagree)."""
    if not models:
        return "inconclusive"
    if any(m == () for m in models.values()):
        return "unexplained"
    if any(m is None for m in models.values()):
        return "inconclusive"
    vals = set(models.values())
    if vals == {expected}:
        return "confirmed"
    if len(vals) == 1 and (not others or vals <= set(others)):
        return "corrected"
    return "inconclusive"


def _model(x):
    """A case's model: its single fit, () when it fits none, None when several or no data."""
    if x is None or "fits" not in x:
        return None
    if not x["fits"]:
        return ()
    return x["model"]


def judge(tracks, conds, spells, doses, inputs, part):
    rows = {}
    get = tracks.get
    # rate per second
    rate = {}
    for case, form, role in (("heal_rate", "heal", "health"), ("ap_hurt", "ap_instant", "health")):
        if get(case):
            e = entry(inputs, form, role)
            rate[case] = shape_rate(get(case), role, e["mag"], e["dur"])
    rows["effect_rate_per_second_v1"] = dict(cases=rate, verdict=_verdict({k: _model(v) for k, v in rate.items()},
                                                                         "rate"))
    # duration in real seconds
    dur = {}
    for case, form, role in (("heal_rate", "heal", "health"), ("heal_ts40", "heal", "health"),
                             ("spell_cast", "spell_short", "speed")):
        if get(case):
            e = entry(inputs, form, role)
            end = last_change(series(get(case), role))
            dur[case] = dict(end=end, record=e["dur"],
                             fits=["real"] if end is not None and abs(end - e["dur"]) <= TOL_T else [])
            dur[case]["model"] = dur[case]["fits"][0] if dur[case]["fits"] else None
    if get("harm_attr") and get("harm_attr_end") and get("harm_attr")["t0"] is not None and get("harm_attr_end")["t0"] is not None:
        dr = dict(during=level_window(get("harm_attr"), "perception", 1.0, 11.0),
                  after=round(series(get("harm_attr_end"), "perception")[0][1] - series(get("harm_attr"), "perception")[0][1], 4),
                  elapsed=round(get("harm_attr_end")["t0"] - get("harm_attr")["t0"], 2))
        dur["harm_attr_perception (reported)"] = dr
    judged = {k: _model(v) for k, v in dur.items() if "fits" in v}
    verdict = _verdict(judged, "real")
    e20, e40 = (dur.get(c, {}).get("end") for c in ("heal_rate", "heal_ts40"))
    ratio = e20 / e40 if e20 and e40 else None
    if verdict != "confirmed" and ratio is not None and abs(ratio - 2) <= 0.3:
        verdict = "corrected"  # the end follows the timescale (half as long at twice the timescale)
    elif verdict == "corrected":
        verdict = "unexplained"
    rows["effect_duration_real_seconds_v1"] = dict(cases=dur, end_ratio_20_40=ratio, verdict=verdict)
    # recover moves the modifier and back
    rec = {}
    for case, form, role, back in (("spell_cast", "spell_short", "speed", True), ("fortify", "fortify", "poison", False)):
        if get(case):
            e = entry(inputs, form, role)
            tr = get(case)
            lay = layers(tr, role)
            during = level_window(tr, role, 1.0, min(e["dur"], tr["end"]["t"] if tr["end"] else 3) - 1.0)
            after = level_window(tr, role, e["dur"] + 1.0, 1e9) if back else None
            tol = TOL_LEVEL * max(1, abs(e["mag"]))
            fits = layer_of(lay, e["mag"]) or []
            held = during is not None and abs(during[0] - e["mag"]) <= tol and abs(during[1] - e["mag"]) <= tol
            gone = not back or (after is not None and abs(after[0]) <= TOL_LEVEL and abs(after[1]) <= TOL_LEVEL)
            if "modifier" in fits and not (held and gone):
                fits.remove("modifier")
            rec[case] = dict(layers=lay, during=during, after=after, magnitude=e["mag"], fits=fits,
                             model=fits[0] if len(fits) == 1 else None)
    rows["effect_recover_modifier_layer_v1"] = dict(cases=rec, verdict=_verdict(
        {k: _model(v) for k, v in rec.items()}, "modifier", ("base", "damage_or_none")))
    # instant once
    inst = {}
    if get("instant"):
        e = entry(inputs, "instant", "health")
        inst["instant"] = shape_instant(get("instant"), "health", e["mag"])
    rows["effect_instant_once_v1"] = dict(cases=inst, verdict=_verdict({k: _model(v) for k, v in inst.items()},
                                                                      "instant", ("spread", "none")))
    if get("ap_hurt"):
        e = entry(inputs, "ap_instant", "ap")
        rows["effect_instant_once_v1"]["reported"] = dict(ap_hurt_ap=shape_instant(get("ap_hurt"), "ap",
                                                                                        e["mag"]))
    # change layers: health and AP by the damage layer, judged at full (restored by the console just before): the
    # damage layer cannot rise above the start, a modifier rises by the entry's total; a heal from damage fits both
    # (design 2: reported only)
    dmg = {}
    for case, role, form in (("heal_full", "health", "heal"), ("ap_full", "ap", "ap_instant")):
        if get(case):
            tr = get(case)
            e = entry(inputs, form, role)
            lay = layers(tr, role)
            s = series(tr, role)
            over = max(v for _, v in s) - s[0][1]
            total = e["mag"] * (e["dur"] or 1)
            fits = []
            if lay is not None and abs(lay["base"]) <= TOL_LEVEL and over <= TOL_LEVEL:
                fits.append("damage")
            if lay is not None and abs(lay["base"]) <= TOL_LEVEL and abs(over - total) <= max(TOL_HEALTH, 0.05 * total):
                fits.append("modifier")
            dmg[case] = dict(layers=lay, above_start=round(over, 4), total=total, fits=fits,
                             model=fits[0] if len(fits) == 1 else None)
    rows["effect_change_damage_layer_v1"] = dict(cases=dmg, verdict=_verdict(
        {k: _model(v) for k, v in dmg.items()}, "damage", ("modifier",)))
    if get("heal_rate"):
        rows["effect_change_damage_layer_v1"]["reported"] = dict(heal_rate=layers(get("heal_rate"), "health"))
    # change layers: rads by the modifier layer (the rads entries of three items)
    mod = {}
    for case, form in (("instant", "instant"), ("harm_attr", "harm_attr"), ("cond_add", "cond_rate")):
        if get(case):
            tr = get(case)
            e = entry(inputs, form, "rads")
            lay = layers(tr, "rads")
            if lay is None:
                continue
            m = abs(e["mag"])
            up = lay["value"] >= 0
            fits = layer_of(lay, m if up else -m) or []
            if lay["start_above_base"] < -TOL_LEVEL:
                fits = []  # damage at the start: the rise could restore it (the case did not start restored)
            mod[case] = dict(layers=lay, magnitude=e["mag"], fits=fits, model=fits[0] if len(fits) == 1 else None,
                             direction="up" if up else "down")
    rows["effect_change_modifier_layer_v1"] = dict(cases=mod, verdict=_verdict(
        {k: _model(v) for k, v in mod.items()}, "modifier", ("base", "damage_or_none")))
    # detrimental: negative on health and attributes
    det = {}
    if get("harm"):
        e = entry(inputs, "harm", "health")
        x = shape_instant(get("harm"), "health", -e["mag"])
        y = shape_instant(get("harm"), "health", e["mag"])
        det["harm"] = dict(total=x["total"], fits=(["negated"] if x["model"] == "instant" else []) +
                                (["positive"] if y["model"] == "instant" else []))
    if get("harm_attr"):
        e = entry(inputs, "harm_attr", "perception")
        w = level_window(get("harm_attr"), "perception", 1.0, 11.0)
        det["harm_attr"] = dict(during=w, fits=(["negated"] if w and abs(w[0] + e["mag"]) <= TOL_LEVEL and
                                              abs(w[1] + e["mag"]) <= TOL_LEVEL else []) +
                              (["positive"] if w and abs(w[0] - e["mag"]) <= TOL_LEVEL and abs(w[1] - e["mag"]) <= TOL_LEVEL else []))
    for v in det.values():
        v["model"] = v["fits"][0] if len(v["fits"]) == 1 else None
    rows["effect_detrimental_negative_v1"] = dict(cases=det, verdict=_verdict(
        {k: _model(v) for k, v in det.items()}, "negated", ("positive",)),
        reported=dict(rads={k: v["direction"] for k, v in mod.items()},
                      addiction_odds=_odds(get("addictive_one"))))
    # stacking of the same effect
    st = {}
    if get("heal_twice"):
        tr = get("heal_twice")
        e = entry(inputs, "heal", "health")
        t2 = act_time(tr, 2) or 2.0
        s = series(tr, "health")
        total = s[-1][1] - s[0][1]
        sl = slope(s, t2 + 0.5, e["dur"] - 0.5)
        end = last_change(s)
        pred = dict(add=(2 * e["mag"] * e["dur"], 2 * e["mag"], t2 + e["dur"]),
                    refresh=(e["mag"] * t2 + e["mag"] * e["dur"], e["mag"], t2 + e["dur"]),
                    ignore=(e["mag"] * e["dur"], e["mag"], e["dur"]))
        fits = [k for k, (tot, slp, en) in pred.items() if abs(total - tot) <= max(TOL_HEALTH, 0.05 * tot)
                and sl is not None and abs(sl - slp) <= 0.15 * slp and end is not None and abs(end - en) <= TOL_T]
        st["heal_twice"] = dict(total=round(total, 3), slope=None if sl is None else round(sl, 4), end=end,
                                 second_at=t2, predictions=pred, fits=fits, model=fits[0] if len(fits) == 1 else None)
    if get("spell_twice"):
        tr = get("spell_twice")
        e = entry(inputs, "spell_short", "speed")
        t2 = act_time(tr, 2) or 3.0
        s = series(tr, "speed")
        mid = level_window(tr, "speed", t2 + 0.5, e["dur"] - 0.5)
        late = level_window(tr, "speed", e["dur"] + 0.5, t2 + e["dur"] - 0.5)
        after = level_window(tr, "speed", t2 + e["dur"] + 0.75, 1e9)
        m = e["mag"]
        def lv(w, x):
            return w is not None and abs(w[0] - x) <= TOL_LEVEL and abs(w[1] - x) <= TOL_LEVEL
        fits = []
        if lv(mid, 2 * m) and lv(late, m) and lv(after, 0):
            fits.append("add")
        if lv(mid, m) and lv(late, m) and lv(after, 0):
            fits.append("refresh")
        if lv(mid, m) and lv(late, 0) and lv(after, 0):
            fits.append("ignore")
        st["spell_twice"] = dict(mid=mid, late=late, after=after, second_at=t2, fits=fits,
                                   model=fits[0] if len(fits) == 1 else None)
    models = {k: _model(v) for k, v in st.items()}
    rows["effect_stack_add_v1"] = dict(cases=st, verdict=_verdict(models, "add", ("refresh", "ignore")))
    rows["effect_stack_refresh_v1"] = dict(cases=st, verdict=_verdict(models, "refresh", ("add", "ignore")))
    if get("heal_two_items"):
        tr = get("heal_two_items")
        s = series(tr, "health")
        w, k = entry(inputs, "heal", "health"), entry(inputs, "heal_big", "health")
        t2 = act_time(tr, 2) or 2.0
        total = s[-1][1] - s[0][1]
        pred = dict(both=w["mag"] * w["dur"] + k["mag"] * k["dur"], replaced=w["mag"] * t2 + k["mag"] * k["dur"],
                    first_only=w["mag"] * w["dur"])
        rows["effect_stack_add_v1"]["reported"] = dict(heal_two_items=dict(
            total=round(total, 3), second_at=t2, predictions=pred,
            fits=[x for x, v in pred.items() if abs(total - v) <= max(TOL_HEALTH, 0.05 * v)]))
    # entry conditions at the start
    cond = {}
    for case, before, after in (("cond_add", 0, 1), ("cond_remove", 1, 0)):
        if get(case):
            tr = get(case)
            s = series(tr, "health")
            t2 = act_time(tr, 2) or 3.0
            e0, e1 = inputs["forms"]["cond_rate"]["entries"][:2]
            held_before = has_window(tr, "has", 0.0, t2 - 0.1)
            held_after = has_window(tr, "has", t2 + 0.3, 1e9)
            readback = held_before == [before] and held_after == [after]
            first = e1["mag"] if before else e0["mag"]
            then = e1["mag"] if after else e0["mag"]
            total = s[-1][1] - s[0][1]
            pred = dict(at_start=first * e0["dur"], continuous=first * t2 + then * (e0["dur"] - t2),
                        both_entries=(e0["mag"] + e1["mag"]) * e0["dur"], none=0.0)
            fits = [k for k, v in pred.items() if abs(total - v) <= TOL_HEALTH]
            cond[case] = dict(total=round(total, 3), second_at=t2, perk_read=[held_before, held_after],
                              read_back=readback, slope_before=slope(s, 0.5, t2 - 0.2),
                              slope_after=slope(s, t2 + 0.5, e0["dur"] - 0.5), predictions=pred, fits=fits,
                              model=(fits[0] if len(fits) == 1 else None) if readback else None)
    rows["effect_conditions_at_start_v1"] = dict(cases=cond, verdict=_verdict(
        {k: _model(v) for k, v in cond.items()}, "at_start", ("continuous", "both_entries", "none")))
    # rads cut the maximum health
    rc = {}
    if get("rads_0_full"):
        h0 = series(get("rads_0_full"), "health")[-1][1]
        for case in ("rads_100_full", "rads_100_hurt", "rads_500_full", "rads_500_hurt", "rads_back"):
            if get(case):
                tr = get(case)
                h = series(tr, "health")[-1][1]
                r = series(tr, "rads")[-1][1]
                pct = tr["points"][-1]["avs"]["health"]["p"]
                hurt = 50 if case.endswith("hurt") else 0
                pred = dict(cut=h0 - r - hurt, no_cut=h0 - hurt)
                fits = [k for k, v in pred.items() if abs(h - v) <= 0.5]
                rc[case] = dict(health=h, rads=r, pct=pct, first_full=h0, predictions=pred, fits=fits,
                                model=fits[0] if len(fits) == 1 else (() if not fits else None))
    judged = {k: v["model"] for k, v in rc.items() if k != "rads_back" and v["rads"] > 0.5}
    rows["effect_rads_cut_max_health_v1"] = dict(cases=rc, verdict=_verdict(judged, "cut", ("no_cut",)))
    # natives
    nat = {}
    if get("spell_cast"):
        tr = get("spell_cast")
        d = entry(inputs, "spell_short", "speed")["dur"]
        nat["cast_has_magic_effect"] = dict(before=tr["points"][0]["has"], during=has_window(tr, "has", 0.5, d - 0.5),
                                            after=has_window(tr, "has", d + 0.75, 1e9),
                                            has_spell=has_window(tr, "fs", 0, 1e9))
        nat["cast_has_magic_effect"]["ok"] = (nat["cast_has_magic_effect"]["before"] == 0 and
                                              nat["cast_has_magic_effect"]["during"] == [1] and
                                              nat["cast_has_magic_effect"]["after"] == [0])
        nat["cast_not_held"] = dict(has_spell=has_window(tr, "fs", 0, 1e9))
        nat["cast_not_held"]["ok"] = nat["cast_not_held"]["has_spell"] == [0]
    if get("spell_dispel"):
        tr = get("spell_dispel")
        t2 = act_time(tr, 2) or 2.0
        res = [a["result"] for a in tr["acts"] if a["n"] == 2]
        nat["dispel"] = dict(result=res, during=has_window(tr, "has", 0.5, t2 - 0.1),
                             after=has_window(tr, "has", t2 + 0.5, 1e9),
                             speed_after=level_window(tr, "speed", t2 + 0.5, 1e9))
        nat["dispel"]["ok"] = nat["dispel"]["during"] == [1] and nat["dispel"]["after"] == [0] and \
            nat["dispel"]["speed_after"] is not None and abs(nat["dispel"]["speed_after"][1]) <= TOL_LEVEL
    addspell = "addspell_short" if get("addspell_short") else "addspell_pilot"
    if get(addspell):
        tr = get(addspell)
        t2 = act_time(tr, 2) or 30.0
        nat["add_remove_spell"] = dict(held=has_window(tr, "fs", 0.3, t2 - 0.1), removed=has_window(tr, "fs", t2 + 0.3, 1e9))
        nat["add_remove_spell"]["ok"] = nat["add_remove_spell"]["held"] == [1] and nat["add_remove_spell"]["removed"] == [0]
    if nat:
        oks = [v["ok"] for v in nat.values()]
        verdict = "confirmed" if all(oks) and len(oks) == 4 else ("corrected" if not all(oks) else "inconclusive")
    else:
        verdict = "inconclusive"
    rows["effect_natives_v1"] = dict(cases=nat, verdict=verdict)
    # AddSpell holds the spell's entries until RemoveSpell
    asc = {}
    if get(addspell):
        tr = get(addspell)
        e = entry(inputs, "spell_short", "speed")
        t2 = act_time(tr, 2) or 30.0
        held = level_window(tr, "speed", 1.0, t2 - 0.2)
        late = level_window(tr, "speed", e["dur"] + 1.0, t2 - 0.2)
        after = level_window(tr, "speed", t2 + 0.75, 1e9)
        end = last_change(series(tr, "speed"))
        fits = []
        if held and abs(held[0] - e["mag"]) <= TOL_LEVEL and abs(held[1] - e["mag"]) <= TOL_LEVEL and after and \
                abs(after[1]) <= TOL_LEVEL:
            fits.append("constant")
        if late and abs(late[0]) <= TOL_LEVEL and abs(late[1]) <= TOL_LEVEL and end is not None and abs(end - e["dur"]) <= TOL_T:
            fits.append("duration")
        if held and abs(held[0]) <= TOL_LEVEL and abs(held[1]) <= TOL_LEVEL:
            fits.append("none")
        asc["addspell_short"] = dict(held=held, after=after, end=end, removed_at=t2, fits=fits,
                                       model=fits[0] if len(fits) == 1 else None)
    if get("ability_held"):
        tr = get("ability_held")
        e = entry(inputs, "ability_count", "addictioncount")
        t2 = act_time(tr, 2) or 5.0
        held = level_window(tr, "addictioncount", 0.5, t2 - 0.2)
        after = level_window(tr, "addictioncount", t2 + 0.75, 1e9)
        fits = []
        if held and abs(held[0] - e["mag"]) <= TOL_LEVEL and abs(held[1] - e["mag"]) <= TOL_LEVEL and after and abs(after[1]) <= TOL_LEVEL:
            fits.append("constant")
        if held and abs(held[1]) <= TOL_LEVEL:
            fits.append("none")
        asc["ability_held"] = dict(held=held, after=after, layers=layers(tr, "addictioncount"), fits=fits,
                                        model=fits[0] if len(fits) == 1 else None)
    am = {k: _model(v) for k, v in asc.items()}
    if am == {"addspell_short": "none", "ability_held": "constant"}:
        # design 2: AddSpell holds the entries of an addiction (or ability) but applies none of a spell's (spell type
        # 0), a candidate named after the pilot, before part A
        rows["effect_addspell_constant_v1"] = dict(cases=asc, verdict="corrected", model="by_type")
    else:
        rows["effect_addspell_constant_v1"] = dict(cases=asc, verdict=_verdict(am, "constant", ("duration", "none")))
    rep = {}
    for case, role in (("ability_held", "strength"), ("ability_held", "endurance"),
                       ("ability_attr_held", "charisma"), ("addictive_one", "intelligence"), ("addictive_one", "perception")):
        if get(case):
            rep[f"{case} {role}"] = layers(get(case), role)
    rows["effect_addspell_constant_v1"]["reported_archetype_34"] = rep
    # start spell lists
    sp = {}
    for role, lines in spells.items():
        sp[role] = lines
    rows["effect_start_spell_lists_v1"] = dict(cases=sp, verdict=_spell_verdict(sp))
    # condition functions 214 and 264 by the console
    for rule, case, expect in (("cond_fn_214_magic_effect_v1", "fn214", dict(before=0, during=1)),
                               ("cond_fn_264_spell_v1", "fn264", dict(before=0, held=1, removed=0))):
        got = conds.get(case, {})
        ok_sentinel = all(got.get(ph + " sentinel") == ef1_design.SENTINEL for ph in expect)
        values = {ph: got.get(ph) for ph in expect}
        if not got or not ok_sentinel or any(v is None for v in values.values()):
            verdict = "inconclusive"
        elif values == expect:
            verdict = "confirmed"
        else:
            verdict = "corrected"
        rows[rule] = dict(cases=dict(values=values, sentinels_read=ok_sentinel), verdict=verdict)
    # model apply: the records' magnitudes reached, in any shape; consumption
    ap = {}
    for case, form, role, total in (("heal_rate", "heal", "health", "md"), ("instant", "instant", "health", "m"),
                                    ("spell_cast", "spell_short", "speed", "level"), ("fortify", "fortify", "poison", "level")):
        if get(case):
            tr = get(case)
            e = entry(inputs, form, role)
            want = e["mag"] * e["dur"] if total == "md" else e["mag"]
            lay = layers(tr, role)
            got = lay["value"] if lay else None
            consumed = [a["result"] for a in tr["acts"] if a["n"] == 1]
            ok_consume = form not in ef1_design.FORM_ROLES["item"] or (consumed and len(consumed[0]) == 4 and
                                                                       consumed[0][2] != consumed[0][3])
            ap[case] = dict(change=got, record=want, act=consumed,
                            fits=["records"] if got is not None and ok_consume and
                            abs(got - want) <= max(TOL_HEALTH if total != "level" else TOL_LEVEL, 0.02 * abs(want)) else [])
            ap[case]["model"] = ap[case]["fits"][0] if ap[case]["fits"] else None
    rows["effect_model_apply_records_v1"] = dict(cases=ap, verdict=_verdict({k: _model(v) for k, v in ap.items()},
                                                                           "records"))
    dose2 = doses.get("design 2") or {}
    rows["effect_addiction_chance_v1"] = (_addiction2(dose2, tracks, inputs) if dose2 else
                                          _addiction({k: v for k, v in doses.items() if k != "design 2"}, inputs))
    rows["effect_list_record_order_v1"] = dict(verdict="not measured",
                                               reason="no game record has two entries whose order changes a result")
    # reported: cell change and death
    other = {}
    for case in ("cell_other", "cell_back", "death_cast", "death_after"):
        if get(case):
            tr = get(case)
            other[case] = dict(has=has_window(tr, "has", 0, 1e9), avs=tr["points"][-1]["avs"], end=tr["end"])
    rows["reported_cell_and_death"] = dict(cases=other, verdict="reported")
    if part == "P":
        for r in rows.values():
            if r.get("verdict") not in ("not measured", "reported"):
                r["verdict_if_judged"] = r["verdict"]
                r["verdict"] = "pilot (reported)"
    return rows


def _odds(tr):
    if not tr:
        return None
    lay = layers(tr, "addiction")
    return dict(layers=lay)


def _spell_verdict(sp):
    """confirmed when every actor read holds its listed spells (1) and not its controls (0) one second after it is
    placed; corrected when the player or an actor with a listed spell read 1 shows a listed spell 0 or a control 1;
    inconclusive when the placed actors read 0 for every spell (a disabled actor's list may not be built)."""
    if not sp or any(v is None for v in sp.values()):
        return "inconclusive"
    placed_all_zero = all(all(h == 0 for h in v["listed_after"]) for k, v in sp.items() if k != "player")
    bad = []
    for k, v in sp.items():
        if k != "player" and placed_all_zero:
            continue
        if any(h != 1 for h in v["listed_after"]) or any(h != 0 for h in v["controls_after"]):
            bad.append(k)
    if bad:
        return "corrected"
    if placed_all_zero:
        return "inconclusive"
    return "confirmed"


def spells_of(found, reads):
    out = {}
    for r in reads:
        if r.get("question") != "spells":
            continue
        lines = [w for k, w in found.get(r["tag"], []) if k == "spells"]
        if len(lines) != 2 or len(lines[0]) != 6 or len(lines[1]) != 6:
            out[r["case"]] = None
            continue
        n, c = r["listed"], r["controls"]
        now = [int(x) for x in lines[0][2:]]
        later = [int(x) for x in lines[1][2:]]
        out[r["case"]] = dict(listed_now=now[:n], controls_now=now[n:n + c], listed_after=later[:n],
                              controls_after=later[n:n + c])
    return out


def doses_of(found, reads):
    out = {}
    for r in reads:
        if r.get("question") != "addict":
            continue
        rows = []
        for k, w in found.get(r["tag"], []):
            if k == "dose" and len(w) == 6 and all(NUMBER.fullmatch(x) for x in w):
                rows.append(dict(i=int(w[0]), held=int(w[1]), before=float(w[2]), after=float(w[3]),
                                 count=int(float(w[4])), t=float(w[5])))
        out[r["case"]] = dict(mode=r["mode"], doses=r["doses"], rows=rows)
    return out


def doses2_of(found, reads):
    """EfDose's lines (design 2): `dose C I HS HM COUNT0 COUNT1 ODDS0 ODDS1 T`, `cure C O0 O1 OSET HS HM COUNT T`."""
    out = {}
    for r in reads:
        if r.get("question") != "dose":
            continue
        rows, cures = [], []
        for k, w in found.get(r["tag"], []):
            if not all(NUMBER.fullmatch(x) for x in w):
                continue
            if k == "dose" and len(w) == 9:
                c, i, hs, hm = (int(float(x)) for x in w[:4])
                c0, c1, o0, o1, t = (float(x) for x in w[4:])
                rows.append(dict(c=c, i=i, hs=hs, hm=hm, count_before=c0, count_after=c1, before=o0, after=o1, t=t,
                                 seen=hs == 1 or hm == 1 or c1 > c0 + 0.5))
            elif k == "cure" and len(w) == 8:
                cures.append(dict(c=int(float(w[0])), odds_before=float(w[1]), odds_cured=float(w[2]),
                                  odds_set=float(w[3]), hs=int(float(w[4])), hm=int(float(w[5])), count=float(w[6]),
                                  t=float(w[7])))
        out[r["case"]] = dict(mode=r["mode"], n=r["n"], rows=rows, cures=cures)
    return out


def _upper_tail(k, n, p):
    """P(X >= k) for X binomial(n, p), summed exactly."""
    return sum(math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(k, n + 1))


def clopper_pearson(k, n, level=CI_LEVEL):
    """The exact (Clopper-Pearson) interval of a binomial rate, by bisection on the binomial tails."""
    a = (1 - level) / 2

    def solve(f):
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if f(mid):
                hi = mid
            else:
                lo = mid
        return (lo + hi) / 2
    low = 0.0 if k == 0 else solve(lambda p: _upper_tail(k, n, p) >= a)
    high = 1.0 if k == n else solve(lambda p: 1 - _upper_tail(k + 1, n, p) <= a)
    return low, high


def two_proportion_p(k1, n1, k2, n2):
    p = (k1 + k2) / (n1 + n2)
    if p in (0, 1):
        return 1.0
    z = (k1 / n1 - k2 / n2) / math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    return math.erfc(abs(z) / math.sqrt(2))


def _addiction(doses, inputs):
    """Fresh doses count when the odds read before the dose equal the first fresh dose's (the reset held); the
    record's chance is judged by a 99.9 % Clopper-Pearson interval; the repeated rate against the fresh one by a
    two-proportion test at P_MIN."""
    chance = inputs["forms"]["addictive"]["chance"]
    out = dict(record_chance=chance)
    fresh, rep = doses.get("addict_fresh"), doses.get("addict_repeated")
    for name, d in (("fresh", fresh), ("repeated", rep), ("pilot", doses.get("addict_pilot"))):
        if d:
            rows = d["rows"]
            if name == "fresh" and rows:
                ref = rows[0]["before"]
                valid = [r for r in rows if abs(r["before"] - ref) <= TOL_LEVEL]
            else:
                valid = rows
            k = sum(r["held"] for r in valid)
            lo, hi = clopper_pearson(k, len(valid)) if valid else (None, None)
            out[name] = dict(doses=len(rows), valid=len(valid), held=k, rate=k / len(valid) if valid else None,
                             interval=[lo, hi], consumed=sum(1 for r in rows if r["count"] == 0),
                             odds_before=[r["before"] for r in rows[:5]], odds_after=[r["after"] for r in rows[:5]])
    if not fresh or not out.get("fresh", {}).get("valid"):
        out["verdict"] = "inconclusive"
        return out
    f = out["fresh"]
    lo, hi = f["interval"]
    if not lo <= chance <= hi:
        out["verdict"] = "corrected"
    elif hi - lo > CHANCE_WIDTH:
        out["verdict"] = "inconclusive"
    elif rep and out["repeated"]["valid"]:
        p = two_proportion_p(f["held"], f["valid"], out["repeated"]["held"], out["repeated"]["valid"])
        out["independence_p"] = p
        out["verdict"] = "corrected" if p < P_MIN else "confirmed"
    else:
        out["verdict"] = "inconclusive"
    return out


def _addiction2(d2, tracks, inputs):
    """Design 2 (part B, docs/ef1.md): a dose's addiction is read by HasSpell of the addiction spell, HasMagicEffect of
    its script effect or a rise of the addiction count, one second after it. Inconclusive when no read in the whole
    part ever sees an addiction. Fresh doses (the game's cure before each) count when the odds before the dose equal
    the first fresh dose's. `threshold` (corrected): no fresh dose addicts and every cycle addicts at one same dose;
    then the record's chance by the 99.9 % interval of the fresh rate (corrected outside it, inconclusive wider than
    0.15); then the cycles' rate per dose at risk against the fresh rate (corrected when P < 0.001), confirmed
    otherwise."""
    chance = inputs["forms"]["addictive"]["chance"]
    out = dict(record_chance=chance, design=2)
    walk, fresh, cyc = (d2.get(c) for c in ("addict_walk", "addict_fresh", "addict_cycles"))

    def reads(rows):
        return dict(doses=len(rows), seen=sum(r["seen"] for r in rows), has_spell=sum(r["hs"] == 1 for r in rows),
                    has_effect=sum(r["hm"] == 1 for r in rows),
                    count_rise=sum(r["count_after"] > r["count_before"] + 0.5 for r in rows))
    seen_tracks = {}
    for case in ("addict_control", "addict_walk_reads", "addict_cure"):
        tr = tracks.get(case)
        if tr:
            cnt = series(tr, "addictioncount")
            seen_tracks[case] = dict(has=has_window(tr, "has", 0, 1e9), fs=has_window(tr, "fs", 0, 1e9),
                                     count=sorted({v for _, v in cnt}),
                                     first_seen=next((p["t"] for p in tr["points"] if p["has"] == 1 or p["fs"] == 1 or
                                                      p["avs"].get("addictioncount", {}).get("v", 0) > 0.5), None))
    out["tracks"] = seen_tracks
    if walk:
        out["walk"] = dict(reads=reads(walk["rows"]), rows=[[r["i"], int(r["seen"]), r["before"], r["after"]]
                                                           for r in walk["rows"]])
    seen_any = any(r["seen"] for d in (walk, fresh, cyc) if d for r in d["rows"]) or any(
        v["first_seen"] is not None for k, v in seen_tracks.items() if k != "addict_control")
    out["seen_any"] = seen_any
    if fresh:
        rows = fresh["rows"]
        ref = rows[0]["before"] if rows else None
        valid = [r for r in rows if abs(r["before"] - ref) <= TOL_LEVEL]
        k = sum(r["seen"] for r in valid)
        lo, hi = clopper_pearson(k, len(valid)) if valid else (None, None)
        out["fresh"] = dict(reads=reads(rows), valid=len(valid), seen=k, rate=k / len(valid) if valid else None,
                            interval=[lo, hi], odds_before=ref,
                            set_back=sum(1 for c in fresh["cures"] if abs(c["odds_set"] - c["odds_cured"]) > TOL_LEVEL))
    if cyc:
        first = {}
        for r in cyc["rows"]:
            if r["seen"] and r["c"] not in first:
                first[r["c"]] = r
        cycles = sorted({r["c"] for r in cyc["rows"]})
        at_risk = sum(first[c]["i"] + 1 if c in first else sum(1 for r in cyc["rows"] if r["c"] == c) for c in cycles)
        idx = sorted({first[c]["i"] for c in first})
        out["cycles"] = dict(reads=reads(cyc["rows"]), cycles=len(cycles), seen=len(first), at_risk=at_risk,
                             rate=len(first) / at_risk if at_risk else None, seen_at=[first[c]["i"] for c in sorted(first)],
                             odds_after_seen=sorted({first[c]["after"] for c in first}))
    if not seen_any:
        out.update(verdict="inconclusive", reason="no read saw an addiction")
        return out
    if not fresh or not out["fresh"]["valid"]:
        out.update(verdict="inconclusive", reason="no fresh dose with the odds of the first")
        return out
    f = out["fresh"]
    c = out.get("cycles")
    if f["seen"] == 0 and c and c["seen"] >= 2 and c["seen"] == c["cycles"] and len(set(c["seen_at"])) == 1:
        out.update(verdict="corrected", model="threshold")
        return out
    lo, hi = f["interval"]
    if not lo <= chance <= hi:
        out.update(verdict="corrected", model="other_chance")
    elif hi - lo > CHANCE_WIDTH:
        out["verdict"] = "inconclusive"
    elif c and c["at_risk"]:
        p = two_proportion_p(f["seen"], f["valid"], c["seen"], c["at_risk"])
        out["independence_p"] = p
        out.update(verdict="corrected", model="dose_dependent") if p < P_MIN else out.update(verdict="confirmed")
    else:
        out["verdict"] = "inconclusive"
    return out


def conditions_of(found, reads):
    out = {}
    for r in reads:
        if r.get("question") == "global" and r.get("global_role") == "scratch":
            lines = found.get(r["tag"], [])
            v = None
            if lines and lines[0][0] == "global" and lines[0][1] and NUMBER.fullmatch(lines[0][1][-1]):
                v = float(lines[0][1][-1])
            out.setdefault(r["case"], {})[r["phase"]] = None if v is None else int(round(v))
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag; decision rules in docs/ef1.md",
                  part=experiment["part"], design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=experiment["part"] == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-ef1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    tracks = {}
    for r in reads:
        if r.get("question") == "track":
            tracks[r["case"]] = track(found.get(r["tag"], []))
    result["tracks"] = {k: (None if v is None else dict(points=len(v["points"]), acts=v["acts"], end=v["end"]))
                        for k, v in tracks.items()}
    result["globals"] = conditions_of(found, reads)
    result["timescale"] = [dict(case=r["case"], phase=r["phase"], line=found.get(r["tag"], [None])[0])
                           for r in reads if r.get("question") == "global" and r.get("global_role") == "timescale"]
    if tracks.get("start"):
        result["start"] = tracks["start"]["points"][0]["avs"]
    tracks = {k: v for k, v in tracks.items() if v is not None}
    doses = doses_of(found, reads)
    d2 = doses2_of(found, reads)
    if d2:
        doses["design 2"] = d2
    result["rules"] = judge(tracks, result["globals"], spells_of(found, reads), doses, inputs,
                            experiment["part"])
    write_json(run / "analysis-ef1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_ef1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    verdicts = {k: v.get("verdict_if_judged", v.get("verdict")) for k, v in a.get("rules", {}).items()}
    print(f"EF1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; "
          f"{'pilot, reported only; ' if a.get('reported_only') else ''}rules {verdicts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
