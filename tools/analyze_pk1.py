#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""PK1 analysis (docs/pk1.md): the probe's log of one part read into numbers, and the verdicts of the decision rules
fixed in docs/pk1.md before any run.

    python3 tools/analyze_pk1.py RUN [RUN ...]

Writes RUN/analysis-pk1.json for the first run; with several runs (the parts of one design) the verdicts are taken
over the cases of all of them (a rule judged in two parts is judged once, on every case). Perks, items and actor
values appear by their roles in the private input; every prediction uses the records' numbers from the input and the
run's own control reads. Part P is reported, never judged.

The decision rule (docs/pk1.md, "Decision rules"): each case of a rule gives, for each named candidate, a prediction;
the case's fits are the candidates within the case's tolerance of what was read. A case that fits none makes the rule
unexplained; otherwise the rule is confirmed when the candidates every case fits are exactly the engine's, corrected
when they are exactly one other, and inconclusive when several remain or the cases disagree. A case whose input did
not move or was not read back (a perk not read as held, a resistance or an actor value not read back, a control
missing) is left out with its reason.
"""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_ef1 import track as ef1_track, series, slope, first_change, last_change
from analyze_dm1 import events, exposure, multiplier
from experiment_core import write_json
import pk1_design

REL_TOL = 0.005       # a loss, a gain or a level against its prediction (DM1's 0.5 %)
ABS_TOL = 0.011       # and at least this (a read printed with few digits)
TOTAL_TOL = 2.0       # an item's total change, plus TOTAL_REL of it (EF1's totals were exact)
TOTAL_REL = 0.002
SLOPE_REL = 0.015     # an item's rate (EF1's slopes within 0.05 %)
MIN_SINGLE = 10       # an exposure's single-hit drops needed (DM1's)
XP_TOL = 0.02         # a reward's gain (AV1: within the stored total's float precision, 0.0003 at 17.51)
SHOT_SPREAD = 0.005   # the shots of one point agree within this
DONE_BEFORE_END = 1.0  # an item's last change at least this long before its track ends
INDEX_ROLE = {v: k for k, v in pk1_design.AV_INDEX.items()}
ORDERS = ("ascending", "descending", "multiply_first", "set_add_first")


def track(lines):
    """EF1's reader of an EfTrack call's lines, with PK1's actor value indices."""
    return ef1_track(lines, INDEX_ROLE)
SETS, ADDS, MULTS = (1,), (2,), (3, 13, 14)


# ---------------------------------------------------------------------------- arithmetic

def tol(pred):
    return max(ABS_TOL, REL_TOL * abs(pred))


def total_tol(pred):
    return TOTAL_TOL + TOTAL_REL * abs(pred)


def key(inputs, role):
    p = inputs["perks"][role]
    return f"{p['plugin']}:{p['id']:06X}"


def entries(inputs, roles, point, tabs="holder", item=False, rank=None):
    """The entries on `point` of the perks held (`roles`, a perk repeated once per give), each with its sort key; a
    tab run on 0 that names a held perk turns its entry off under `tabs` 'holder' (the engine), never under
    'ignored'. Entries whose tab run on 1 does not hold for the item are dropped when `item`. Ranks: `rank` maps a
    role to its rank model ('equal', 'same', 'cumulative', 'none'); default 'equal' with rank = gives - 1."""
    held = set(roles)
    out = []
    for role in dict.fromkeys(roles):
        gives = roles.count(role)
        for i, e in enumerate(inputs["perks"][role]["entries"]):
            if e["point"] != point:
                continue
            if item and not e.get("holds_for_item", True):
                continue
            if tabs == "holder" and e.get("off_with") in held:
                continue
            model = (rank or {}).get(role, "equal")
            r = gives - 1
            if model == "none":
                continue
            if model == "equal" and e["rank"] != r:
                continue
            if model == "same" and e["rank"] != 0:
                continue
            if model == "cumulative" and e["rank"] > r:
                continue
            out.append(dict(e, sort=(e["priority"], key(inputs, role), i), role=role))
    return out


def ordered(es, order):
    cls = {"multiply_first": lambda e: 0 if e["fn"] in MULTS else 1 if e["fn"] in ADDS else 2,
           "set_add_first": lambda e: 0 if e["fn"] in SETS else 1 if e["fn"] in ADDS else 2}
    if order == "ascending":
        return sorted(es, key=lambda e: e["sort"])
    if order == "descending":
        return sorted(es, key=lambda e: e["sort"], reverse=True)
    return sorted(es, key=lambda e: (cls[order](e), e["sort"]))


def apply(value, es, order="ascending", fn=None, av=None):
    """The entries applied to `value` in `order`. `fn` maps a function code to another reading ('add', 'set',
    'multiply', 'times', 'plus', 'one_plus', 'ignore_av', 'set_av'); `av` maps an actor value role to its value."""
    for e in ordered(es, order):
        how = (fn or {}).get(e["fn"]) or {1: "set", 2: "add", 3: "multiply", 13: "times", 14: "one_plus"}[e["fn"]]
        k = e["value"]
        a = (av or {}).get(e.get("av"), 0.0) if e["fn"] in (13, 14) else None
        if how == "set":
            value = k
        elif how == "add":
            value = value + k
        elif how == "multiply":
            value = value * k
        elif how == "times":
            value = value * a * k
        elif how == "one_plus":
            value = value * (1 + a * k)
        elif how == "plus":
            value = value + a * k
        elif how == "ignore_av":
            value = value * k
        elif how == "set_av":
            value = a * k
    return value


def sum_of_excess(value, es):
    """Multiplies combined by adding their excesses over 1 (a candidate for two multiplies)."""
    return value * (1 + sum(e["value"] - 1 for e in es if e["fn"] == 3))


# ---------------------------------------------------------------------------- reading

def _num(w):
    return float(w) if NUMBER.fullmatch(w) else None


def act_result(tr, n=1):
    """HasPerk after a perk action (`act N T 6|7 HASPERK`), or None."""
    for a in (tr or {}).get("acts", []):
        if a["n"] == n and len(a["result"]) == 2 and a["result"][0] in ("6", "7") and NUMBER.fullmatch(a["result"][1]):
            return int(float(a["result"][1]))
    return None


def has_values(tr):
    return sorted({p["has"] for p in (tr or {}).get("points", []) if p.get("kind") == "xp" and p["has"] is not None})


def av_at(tr, role, a, b, key_="v"):
    s = [(t, v) for t, v in series(tr, role, key_) if a <= t <= b] if tr else []
    return [v for _, v in s]


def level(values):
    """The one level of a window (None when the window is empty or moves)."""
    if not values or max(values) - min(values) > 0.0011:
        return None
    return values[len(values) // 2]


def xp_line(lines):
    for kind, w in lines:
        if kind == "reward" and len(w) == 4 and all(NUMBER.fullmatch(x) for x in w):
            return dict(before=float(w[0]), level_before=float(w[1]), after=float(w[2]), level_after=float(w[3]),
                        gain=float(w[2]) - float(w[0]))
    return None


def shot_losses(lines):
    out = []
    for kind, w in lines:
        if kind == "shot" and len(w) == 4 and None not in [_num(x) for x in w]:
            out.append(_num(w[2]) - _num(w[3]))
    return out


def setv_back(lines):
    w = lines[0][1] if lines and lines[0][0] == "setv" else []
    return _num(w[1]) if len(w) >= 3 else None


def status_line(lines):
    """`status none`, `status SLOT DEAD BLEEDING ESSENTIAL HEALTH...` or `removed 1|none` (design 2), or None."""
    for kind, w in lines:
        if kind == "removed" and w:
            return dict(removed=w[0] == "1")
        if kind == "status" and w == ["none"]:
            return dict(present=False)
        if kind == "status" and len(w) >= 4 and all(NUMBER.fullmatch(x) for x in w[:4]):
            return dict(present=True, dead=w[1] == "1", bleeding=w[2] == "1",
                        health=float(w[4]) if len(w) > 4 and NUMBER.fullmatch(w[4]) else None)
    return None


def global_value(lines):
    if lines and lines[0][0] == "global" and lines[0][1] and NUMBER.fullmatch(lines[0][1][-1]):
        return float(lines[0][1][-1])
    return None


class Run:
    """One run's reads, by case, with the perk state the run read before each case."""

    def __init__(self, run):
        run = Path(run)
        self.dir = run
        plan = json.loads((run / "plan.json").read_text())
        e = plan["experiment"]
        self.part, self.reads, self.inputs = e["part"], e["reads"], e["inputs"]
        self.design_sha256, self.design_version = e["design_sha256"], e["design_version"]
        log = run / "probe.log"
        self.log_bytes = log.read_bytes() if log.is_file() else None
        self.found = probe_lines(self.log_bytes.decode("latin-1")) if self.log_bytes is not None else {}
        self.evs, self.bad_events = events(self.found)
        self.tracks, self.xp, self.shots, self.exposures, self.globals, self.status = {}, {}, {}, {}, {}, {}
        self.perk_state = {0: {}, 1: {}}   # role -> HasPerk as last read (by a perk action or a has read)
        self.state_at = {}                 # case -> a copy of perk_state before it
        self.av_last = {}                  # role -> last value read on the player
        self.av_at_case = {}
        ids = {"e2": self.inputs["attacker"]["weapon"]}
        for r in self.reads:
            q, lines = r.get("question"), self.found.get(r["tag"], [])
            case = r.get("case")
            if case is not None and case not in self.state_at:
                self.state_at[case] = {s: dict(v) for s, v in self.perk_state.items()}
                self.av_at_case[case] = dict(self.av_last)
            if q == "track":
                tr = track(lines)
                self.tracks[case] = tr
                if tr:
                    for role, x in tr["points"][-1]["avs"].items():
                        if r.get("slot", 0) == 0:
                            self.av_last[role] = x["v"]
                    if r.get("perk") and r.get("action") in (pk1_design.ADDPERK, pk1_design.REMOVEPERK):
                        after = act_result(tr, 1)
                        if r.get("second") == pk1_design.REMOVEPERK:
                            after = act_result(tr, 2)
                        if after is not None:
                            self.perk_state[r["slot"]][r["perk"]] = after
                    elif r.get("phase") == "has" and r.get("perk"):
                        hv = has_values(tr)
                        if len(hv) == 1:
                            self.perk_state[r["slot"]][r["perk"]] = hv[0]
            elif q == "xp":
                self.xp[case] = xp_line(lines)
            elif q == "shots":
                back = {}
                for tag in r.get("setv", []):
                    sr = next(x for x in self.reads if x["tag"] == tag)
                    back[sr["av"]] = dict(asked=sr["value"], read=setv_back(self.found.get(tag, [])))
                self.shots[case] = dict(losses=shot_losses(lines), resist=r["resist"], back=back, held=r["held"])
            elif q == "watch":
                x = exposure(r, lines, self.evs, ids["e2"])
                x.update(held=r.get("held", []), attacker_held=r.get("attacker_held", []), r=r["resist"]["dr"])
                self.exposures[case] = x
            elif q == "global":
                self.globals.setdefault(case, {})[r["phase"]] = global_value(lines)
            elif q in ("status", "remove"):
                self.status[r["tag"]] = dict(case=case or f"remove_{r['slot']}", slot=r["slot"], question=q,
                                             read=status_line(lines))

    def read_of(self, case):
        return next((r for r in self.reads if r.get("case") == case and r.get("question") in
                     ("track", "xp", "shots", "watch")), None)

    def held_ok(self, case, roles, slot=0):
        """Every distinct role of `roles` read as held (1) before the case; the reason when not."""
        st = self.state_at.get(case, {}).get(slot, {})
        missing = [x for x in dict.fromkeys(roles) if st.get(x) != 1]
        return None if not missing else "not read as held: " + ", ".join(missing)


# ---------------------------------------------------------------------------- one case

def judge_case(observed, preds, tol_fn=tol, note=None, skip=None):
    """A case's record: what was read, each candidate's prediction and whether it fits; `skip` leaves it out."""
    out = dict(observed=None if observed is None else round(observed, 5),
               predictions={k: (None if v is None else round(v, 5)) for k, v in preds.items()})
    if note:
        out["note"] = note
    if skip or observed is None:
        out["left_out"] = skip or "no read"
        return out
    out["fits"] = [k for k, v in preds.items() if v is not None and abs(observed - v) <= tol_fn(v)]
    return out


def separation(preds, tol_fn=tol):
    """For each pair of candidates, their distance in tolerances (the case's power to tell them apart)."""
    names = [k for k, v in preds.items() if v is not None]
    out = {}
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            pa, pb = preds[a], preds[b]
            out[f"{a}|{b}"] = round(abs(pa - pb) / max(tol_fn(pa), tol_fn(pb)), 2)
    return out


def verdict(cases, engine, others):
    """The rule's verdict over its cases (module docstring)."""
    used = {k: c for k, c in cases.items() if "fits" in c}
    out = dict(engine=engine, candidates=[engine] + list(others), cases=cases)
    if not used:
        out.update(verdict="inconclusive", reason="no case could be judged")
        return out
    empty = [k for k, c in used.items() if not c["fits"]]
    if empty:
        out.update(verdict="unexplained", reason="no candidate fits " + ", ".join(empty))
        return out
    common = set.intersection(*[set(c["fits"]) for c in used.values()])
    out["fit_by_every_case"] = sorted(common)
    power = {}
    for c in used.values():
        for pair, v in c.get("separation", {}).items():
            power[pair] = max(power.get(pair, 0), v)
    out["power"] = power
    if common == {engine}:
        out["verdict"] = "confirmed"
    elif len(common) == 1:
        out.update(verdict="corrected", model=next(iter(common)))
    elif not common:
        out.update(verdict="inconclusive", reason="the cases fit different candidates")
    else:
        out.update(verdict="inconclusive", reason="several candidates fit every case: " + ", ".join(sorted(common)))
    return out


def case(observed, preds, tol_fn=tol, note=None, skip=None):
    c = judge_case(observed, preds, tol_fn, note, skip)
    c["separation"] = separation(preds, tol_fn)
    return c


# ---------------------------------------------------------------------------- the measured numbers

def item_read(run, name):
    """An item case: rads at the start, the total removed, the rate, the end; or the reason it cannot be read."""
    tr = run.tracks.get(name)
    r = run.read_of(name)
    if tr is None or r is None:
        return None, "no read"
    s = series(tr, "rads")
    if len(s) < 3:
        return None, "no rads read"
    start, end = s[0][1], s[-1][1]
    a, b = first_change(s), last_change(s)
    out = dict(start=start, end=end, total=start - end, first=a, last=b, seconds=r["seconds"],
               fn14_av=level(av_at(tr, "fn14_av", 0, 1e9)), count=(tr.get("end") or {}).get("count"),
               act=tr["acts"][0]["result"] if tr["acts"] else None)
    if a is not None and b is not None and b - a > 0.6:
        out["slope"] = slope(s, a + 0.2, b - 0.2)
    pre = run.tracks.get(name + "_pre")
    out["pre"] = pre_read(pre)
    h = first(tr, "health")
    out["health_start"] = h and dict(value=h["v"], base=h["b"], max=maximum(h))
    if abs(start - pk1_design.RADS_START) > 1:
        return out, "rads not read at the start value"
    x = out["pre"]
    if x is None or x.get("rads") is None or abs(x["rads"]) > 0.5 or (x.get("max") or 0) < 0.99 * pk1_design.HEALTH_ITEMS:
        return out, "health and rads not read back at the design's values before the rads (design 3)"
    if not h or h["v"] <= 0:
        return out, "health not read above 0 with the rads"
    if b is None:
        return out, "rads never moved"
    if b > r["seconds"] - DONE_BEFORE_END:
        return out, "still moving at the end of the read"
    if r.get("dur_av") is not None and (out["fn14_av"] is None or abs(out["fn14_av"] - r["dur_av"]) > 0.01):
        return out, "function 14's actor value was not read back at the asked value"
    out["cut_at_zero"] = end <= 0.5
    return out, None


def first(tr, role):
    """An actor value's first read of a track ({v, b, p, den}), or None."""
    return ((tr or {}).get("points") or [{}])[0].get("avs", {}).get(role)


def maximum(x):
    """An actor value's current maximum from a read (value over its percentage), or None."""
    return x["v"] / x["p"] if x and x.get("p") else None


def pre_read(tr):
    """A read-back before a harmful case (design 3): health's value, base and maximum, and the rads, at its start."""
    if tr is None:
        return None
    h, r = first(tr, "health"), first(tr, "rads")
    return dict(health=h and h["v"], base=h and h["b"], max=maximum(h), rads=r and r["v"])


def item_predictions(inputs, roles, variants, fn14_av=0.0):
    """Per candidate: (rate, duration, total) of the item under `variants`, a dict name -> dict(tabs, order, fn,
    mag, dur) where mag/dur False drops that point's entries."""
    it = inputs["item"]
    out = {}
    for name, v in variants.items():
        m = entries(inputs, roles, 29, v.get("tabs", "holder"), item=True) if v.get("mag", True) else []
        d = entries(inputs, roles, 30, v.get("tabs", "holder"), item=True) if v.get("dur", True) else []
        av = {"fn14_av": fn14_av}
        rate = apply(it["mag"], m, v.get("order", "ascending"), v.get("fn"), av)
        dur = apply(it["dur"], d, v.get("order", "ascending"), v.get("fn"), av)
        total = min(max(rate, 0) * max(dur, 0), pk1_design.RADS_START)
        out[name] = dict(rate=rate, duration=dur, total=total)
    return out


def item_case(run, name, roles, variants, note=None):
    x, why = item_read(run, name)
    if why is None:
        why = run.held_ok(name, roles)
    preds = item_predictions(run.inputs, roles, variants, (x or {}).get("fn14_av") or 0.0)
    totals = {k: v["total"] for k, v in preds.items()}
    c = case(None if x is None else x["total"], totals, total_tol, note, why)
    c["read"] = x
    c["rates"] = {k: round(v["rate"], 4) for k, v in preds.items()}
    c["durations"] = {k: round(v["duration"], 4) for k, v in preds.items()}
    if "fits" in c and x.get("slope") is not None:
        c["fits"] = [k for k in c["fits"] if preds[k]["duration"] < 1 or
                     abs(-x["slope"] - preds[k]["rate"]) <= SLOPE_REL * max(abs(preds[k]["rate"]), 1)]
    return c


def shots_read(run, name):
    s = run.shots.get(name)
    if not s or len(s["losses"]) < pk1_design.SHOTS:
        return None, "fewer shots than asked"
    ls = sorted(s["losses"])
    mid = ls[len(ls) // 2]
    if ls[-1] <= 0:
        return mid, "no shot lowered the victim's health (the route failed, not the formula)"
    if mid <= 0 or (ls[-1] - ls[0]) > SHOT_SPREAD * mid + ABS_TOL:
        return mid, "the shots of the point disagree: " + ", ".join(f"{x:.4f}" for x in ls)
    dr = s["back"].get("dr", {})
    if dr.get("read") is None or abs(dr["read"] - dr["asked"]) > 0.01:
        return mid, "the victim's resistance was not read back"
    return mid, None


def dealt_control(run):
    """f(R) = L0(R) / (D m(D, R)): the player's factor, from the run's own control shots at R 0 and 200."""
    st = run.inputs["settings"]
    d = run.inputs["player_weapon"]["base_damage"]
    out = {}
    for r in (0, 200):
        l0, why = shots_read(run, f"dealt_control_r{r}")
        if why is None:
            out[r] = dict(loss=l0, factor=l0 / (d * multiplier("physical", d, r, st, "multiplier")))
    return out


def dealt_predictions(run, roles, r, control, variants):
    """Per candidate the loss of a shot at resistance r. Variants: dict name -> dict(site 'pre'|'mid'|'post'|'none',
    fn, order, rank, combine)."""
    st = run.inputs["settings"]
    d = run.inputs["player_weapon"]["base_damage"]
    f, l0 = control[r]["factor"], control[r]["loss"]
    out = {}
    for name, v in variants.items():
        es = entries(run.inputs, roles, 35, rank=v.get("rank"))
        site = v.get("site", "pre")
        def go(x):
            if v.get("combine") == "sum_of_excess":
                return sum_of_excess(x, es)
            return apply(x, es, v.get("order", "ascending"), v.get("fn"))
        if site == "pre":
            dd = go(d)
            out[name] = f * dd * multiplier("physical", dd, r, st, "multiplier")
        elif site == "mid":
            out[name] = f * go(d * multiplier("physical", d, r, st, "multiplier"))
        elif site == "post":
            out[name] = go(l0)
        else:
            out[name] = l0
    return out


def dealt_case(run, name, control, variants, note=None, roles=None):
    s = run.shots.get(name)
    if s is None:
        return case(None, {}, note=note, skip="no read")
    roles = s["held"] if roles is None else roles
    r = s["resist"]
    obs, why = shots_read(run, name)
    if r not in control:
        why = why or f"no control at resistance {r}"
        return case(obs, {}, note=note, skip=why)
    why = why or run.held_ok(name, list(dict.fromkeys(roles)))
    return case(obs, dealt_predictions(run, roles, r, control, variants), note=note, skip=why)


def taken_control(run):
    out = {}
    for r in (0, 50):
        x = run.exposures.get(f"taken_control_r{r}")
        if x and x.get("d") is not None and x.get("d_count", 0) >= MIN_SINGLE and _resist_ok(x, r):
            out[r] = x["d"]
    return out


def _resist_ok(x, r):
    got = (x.get("read_resist") or {}).get("dr")
    return got is not None and abs(got - r) <= 0.01


def taken_predictions(run, roles, r, control, variants, point=36, av=None):
    st = run.inputs["settings"]
    base = run.inputs["attacker"]["base_damage"]
    dn, l0 = control[0], control[r]
    out = {}
    for name, v in variants.items():
        es = entries(run.inputs, roles, point)
        fn, order = v.get("fn"), v.get("order", "ascending")
        site = v.get("site", "post")
        if site == "post":
            out[name] = apply(l0, es, order, fn, av)
        elif site == "pre":
            dd = apply(dn, es, order, fn, av)
            out[name] = dd * multiplier("physical", dd, r, st, "multiplier")
        elif site == "pre_weapon":
            dd = dn / base * apply(base, es, order, fn, av)
            out[name] = dd * multiplier("physical", dd, r, st, "multiplier")
        else:
            out[name] = l0
    return out


def exposure_case(run, name, control, variants, note=None, attacker=False, av=None):
    x = run.exposures.get(name)
    if x is None or x.get("state") != "answered":
        return case(None, {}, note=note, skip="no read")
    r = x["r"]
    why = None
    if x.get("d") is None or x.get("d_count", 0) < MIN_SINGLE:
        why = f"{x.get('d_count', 0)} single-hit drops (fewer than {MIN_SINGLE})"
    elif not _resist_ok(x, r):
        why = "the player's resistance was not read back"
    elif 0 not in control or r not in control:
        why = f"no control at resistance {r}"
    roles = x["attacker_held"] if attacker else x["held"]
    why = why or run.held_ok(name, roles, 1 if attacker else 0)
    if why and (0 not in control or r not in control):
        return case(x.get("d"), {}, note=note, skip=why)
    preds = taken_predictions(run, roles, r, control, variants, 35 if attacker else 36, av)
    c = case(x.get("d"), preds, note=note, skip=why)
    c["single_hit_drops"] = x.get("d_count")
    c["power_hit_loss"] = x.get("power_loss")
    c["pre"] = pre_read(run.tracks.get(name + "_pre"))   # design 3: health and rads read back before (reported)
    return c


# ---------------------------------------------------------------------------- the rules

SITES = {"taken": "post", "dealt": "pre", "xp": "after"}   # the engine's models, the first pass's (analyse)


def rules(run, sites=None):
    """Every rule's cases from one run (a dict rule -> dict case -> record). The damage cases of the other rules are
    predicted at `sites` (the site each site rule settled; None leaves them out)."""
    i, R = run.inputs, {}
    sites = dict(SITES, **(sites or {}))
    ts, ds = sites["taken"], sites["dealt"]

    def hit(name, ctl, variants, need="taken", **kw):
        """A hit case predicted at the settled taken site (or, for the placed attacker, the dealt one)."""
        site = ts if need == "taken" else need
        if site is None:
            return case(None, {}, note=kw.get("note"), skip="the damage site is not settled")
        return exposure_case(run, name, ctl, {k: dict({"site": site}, **v) for k, v in variants.items()}, **kw)

    def shot(name, ctl, variants, **kw):
        """A shot case predicted at the settled dealt site."""
        if ds is None:
            return case(None, {}, note=kw.get("note"), skip="the damage dealt site is not settled")
        return dealt_case(run, name, ctl, {k: dict({"site": ds}, **v) for k, v in variants.items()}, **kw)

    def add(rule, name, c):
        R.setdefault(rule, {})[f"{run.part}:{name}"] = c

    # ---- part A (and the pilot's share)
    for name, role in (("req_mag_4", "mag_4"), ("req_level", "req_level"), ("req_own", "req_own"),
                       ("req_rank_before", "mag_2")):
        tr = run.tracks.get(name)
        if name not in run.tracks:
            continue
        got = act_result(tr, 1)
        before = has_values({"points": (tr or {}).get("points", [])[:1]})
        skip = None if got is not None and before == [0] else "HasPerk not read before and after"
        needs = i["perks"][role]["level"] > 1 or i["perks"][role].get("own", 0) > 0
        add("perk_requirements_conditions_v1", name,
            case(got, {"not_enforced": 1, "enforced": 0 if needs else 1}, lambda v: 0.1, skip=skip,
                 note=f"level {i['perks'][role]['level']}, own conditions {i['perks'][role].get('own', 0)}"))

    sign = lambda a: -1.0 if a["detrimental"] else 1.0
    for name, role in (("ab34_held", "ab34"), ("life_held", "req_own"), ("req_own", "req_own"), ("ab0", "ab0"),
                       ("set_ability", "set_ab")):
        tr = run.tracks.get(name)
        if tr is None:
            continue
        r = run.read_of(name)
        at = r.get("at") or 0.0
        held_until = at - 0.2 if r.get("second") else r["seconds"]
        for a in i["perks"][role]["ability"]:
            v0, b0 = level(av_at(tr, a["av"], 0, 0)), level(av_at(tr, a["av"], 0, 0, "b"))
            vh, bh = level(av_at(tr, a["av"], 0.8, held_until)), level(av_at(tr, a["av"], 0.8, held_until, "b"))
            m = sign(a) * a["mag"]
            preds = {"as_0" if a["arch"] == 34 else "modifier": (m, 0.0), "base": (m, m), "none": (0.0, 0.0)}
            if a["detrimental"]:
                preds["modifier_unsigned"] = (a["mag"], 0.0)
            skip = None if None not in (v0, b0, vh, bh) else "the value moved during a window or was not read"
            obs = None if skip else (round(vh - v0, 4), round(bh - b0, 4))
            c = dict(observed=obs, predictions=preds, note=f"archetype {a['arch']}; (value change, base change)")
            if skip:
                c["left_out"] = skip
            else:
                c["fits"] = [k for k, (dv, db) in preds.items() if abs(obs[0] - dv) <= 0.011 and
                             abs(obs[1] - db) <= 0.011]
            rule = "perk_ability_archetype_34_as_0_v1" if a["arch"] == 34 else "perk_abilities_while_held_v1"
            add(rule, f"{name}:{a['av']}", c)
            if r.get("second") == pk1_design.REMOVEPERK:
                va = level(av_at(tr, a["av"], at + 0.8, 1e9))
                add("perk_abilities_while_held_v1", f"{name}:{a['av']}:removed",
                    case(None if va is None or v0 is None else va - v0, {"gone": 0.0, "stays": m},
                         lambda v: 0.011, note=f"archetype {a['arch']}, after RemovePerk",
                         skip=None if va is not None and v0 is not None and not skip else "not read"))
    tr = run.tracks.get("ab34_removed")
    if tr is not None:
        for a in i["perks"]["ab34"]["ability"]:
            v0 = level(av_at(tr, a["av"], 0, 0))
            va = level(av_at(tr, a["av"], 0.8, 1e9))
            add("perk_abilities_while_held_v1", f"ab34:{a['av']}:removed",
                case(None if None in (v0, va) else va - v0, {"gone": -a["mag"], "stays": 0.0}, lambda v: 0.011,
                     note="archetype 34, after RemovePerk", skip=None if None not in (v0, va) else "not read"))

    g = run.globals.get("fn277", {})
    if g:
        tr = run.tracks.get("ab34_held")
        v = level(av_at(tr, "endurance", 0.8, 1e9)) if tr else None
        b = level(av_at(tr, "endurance", 0.8, 1e9, "b")) if tr else None
        skip = None
        if g.get("held sentinel") != pk1_design.SENTINEL:
            skip = "the sentinel was not read (the console's set was refused?)"
        elif v is None or b is None or abs(v - b) < 0.5:
            skip = "the value and the base were not apart (the input did not move)"
        add("cond_fn_277_base_actor_value_v1", "fn277_held",
            case(g.get("held"), {"base": b, "value": v}, lambda x: 0.011, skip=skip,
                 note=f"getvalue read {g.get('held value')}"))

    if "xp_control" in run.xp:
        n = pk1_design.XP_REWARD
        intel = run.av_at_case.get("xp_control", {}).get("intelligence")
        ctl = run.xp.get("xp_control")
        f = 1 + 0.03 * intel if intel is not None else None
        ctl_ok = ctl and f is not None and abs(ctl["gain"] - n * f) <= XP_TOL
        for name in ("xp_a", "xp_a_direct", "xp_ab"):
            x = run.xp.get(name)
            r = run.read_of(name)
            if r is None:
                continue
            es = entries(i, r["held"], 22)
            k = apply(1.0, es)
            ex = sum(e["value"] - 1 for e in es if e["fn"] == 3)
            if r["direct"]:
                preds = {"after": n * k, "factor": n * (1 + ex), "not_direct": n, "none": n}
            else:
                preds = {"after": n * f * k, "factor": n * (f + ex), "not_direct": n * f * k, "none": n * f} \
                    if f else {}
                if len(es) > 1:
                    preds["sum_of_excess"] = n * f * (1 + ex)
            skip = None if ctl_ok else "the control reward did not follow AV1's formula"
            skip = skip or run.held_ok(name, r["held"]) or (None if x else "no reward line")
            add("perk_xp_gain_after_formula_v1", name, case(x["gain"] if x else None, preds, lambda v: XP_TOL,
                                                            skip=skip))
            if name == "xp_a":
                for rule, eng in (("perk_fn_3_multiply_v1", "multiply"), ("perk_model_records_v1", "records"),
                                  ("perk_entry_point_roles_caller_v1", "caller")):
                    p = {eng: n * f * k, "none": n * f} if f else {}
                    if rule == "perk_fn_3_multiply_v1" and f:
                        p.update(add=n * f + es[0]["value"], set=es[0]["value"])
                    why = None if sites["xp"] == "after" else "the XP rule did not settle on the engine's model"
                    add(rule, "xp_a", case(x["gain"] if x else None, p, lambda v: XP_TOL, skip=skip or why))

    item = lambda name, roles, variants, note=None: item_case(run, name, roles, variants, note) \
        if name in run.tracks else None
    c = item("item_control", [], {"plain": {}})
    if c:
        c.pop("fits", None)
        R.setdefault("reported", {})[f"{run.part}:item_control"] = dict(
            c, note="no perk: the item alone (a control)", left_out="a control, reported")
    for name, roles, rule_cands in (
            ("item_mag_1", ["mag_1"], [("perk_effect_magnitude_consumed_v1", "applied", {"applied": {}, "none": {"mag": False}}),
                                          ("perk_fn_2_add_v1", "add", {"add": {}, "set": {"fn": {2: "set"}},
                                                                       "multiply": {"fn": {2: "multiply"}},
                                                                       "none": {"mag": False}}),
                                          ("perk_model_records_v1", "records", {"records": {}, "none": {"mag": False}}),
                                          ("perk_entry_point_roles_caller_v1", "caller", {"caller": {}, "none": {"mag": False}})]),
            # design 3: no duration rule here (the rads reach 0 before either candidate's duration ends)
            ("item_mag_4", ["mag_4"], [("perk_effect_magnitude_consumed_v1", "applied", {"applied": {}, "none": {"mag": False}}),
                                          ("perk_fn_2_add_v1", "add", {"add": {}, "set": {"fn": {2: "set"}},
                                                                       "none": {"mag": False, "dur": False}})]),
            ("item_dur_1", ["dur_1"], [("perk_effect_duration_consumed_v1", "applied", {"applied": {}, "none": {"dur": False}}),
                                        ("perk_fn_3_multiply_v1", "multiply", {"multiply": {}, "add": {"fn": {3: "add"}},
                                                                              "set": {"fn": {3: "set"}}, "none": {"dur": False}}),
                                        ("perk_model_records_v1", "records", {"records": {}, "none": {"dur": False}}),
                                        ("perk_entry_point_roles_caller_v1", "caller", {"caller": {}, "none": {"dur": False}})]),
            ("item_mag_12", ["mag_1", "mag_2"], [("perk_tab_run_on_0_owner_v1", "holder", {"holder": {}, "ignored": {"tabs": "ignored"}})]),
            ("item_mag_4_mul", ["mag_4", "mag_mul"], [("perk_entry_order_priority_v1", "ascending", {o: {"order": o} for o in ORDERS})]),
            ("item_mag_1_mul", ["mag_1", "mag_mul"], [("perk_entry_order_priority_v1", "ascending", {o: {"order": o} for o in ORDERS})]),
            ("item_dur_av_0", ["dur_av"], [("perk_fn_14_multiply_one_plus_av_mult_v1", "one_plus",
                                             {"one_plus": {}, "times": {"fn": {14: "times"}}, "plus": {"fn": {14: "plus"}},
                                              "none": {"dur": False}})]),
            ("item_dur_av_50", ["dur_av"], [("perk_fn_14_multiply_one_plus_av_mult_v1", "one_plus",
                                              {"one_plus": {}, "times": {"fn": {14: "times"}}, "plus": {"fn": {14: "plus"}},
                                               "none": {"dur": False}})])):
        for rule, _, variants in rule_cands:
            c = item(name, roles, variants)
            if c is not None:
                add(rule, name, c)

    # ---- part B: hits on the player, the placed attacker
    if run.exposures:
        ctl = taken_control(run)
        sites = {"post": {}, "pre": {"site": "pre"}, "pre_weapon": {"site": "pre_weapon"}, "none": {"site": "none"}}
        for name in ("taken_mul_r50", "taken_set_r50"):
            if name in run.exposures:
                add("perk_damage_taken_after_loss_v1", name, exposure_case(run, name, ctl, sites))
        for name in ("taken_mul_r0",):
            if name in run.exposures:
                for rule, eng_name, variants in (
                        ("perk_fn_3_multiply_v1", "multiply", {"multiply": {}, "add": {"fn": {3: "add"}},
                                                              "set": {"fn": {3: "set"}}, "none": {"site": "none"}}),
                        ("perk_model_records_v1", "records", {"records": {}, "none": {"site": "none"}}),
                        ("perk_entry_point_roles_caller_v1", "caller", {"caller": {}, "none": {"site": "none"}})):
                    add(rule, name, hit(name, ctl, variants))
        if "taken_set_r0" in run.exposures:
            add("perk_fn_1_set_v1", "taken_set_r0", hit("taken_set_r0", ctl, {
                "set": {}, "add": {"fn": {1: "add"}}, "multiply": {"fn": {1: "multiply"}}, "none": {"site": "none"}}))
        for name in ("taken_set_mul_r0", "taken_set_mul_late_r0"):
            if name in run.exposures:
                add("perk_entry_order_priority_v1", name,
                    hit(name, ctl, {o: {"order": o} for o in ORDERS}))
        for k, name in enumerate(("taken_av_0", "taken_av_1")):
            if name in run.exposures:
                src = "taken_av+" if k == 0 else "taken_av_read"
                tr = run.tracks.get(src)
                av = level(av_at(tr, "fn13_av", 0, 1e9)) if tr else None
                asked = float(pk1_design.TAKEN_AV[k])
                variants = {"times": {}, "one_plus": {"fn": {13: "one_plus"}}, "ignore_av": {"fn": {13: "ignore_av"}},
                            "set_av": {"fn": {13: "set_av"}}, "none": {"site": "none"}}
                c = hit(name, ctl, variants, av={"fn13_av": av if av is not None else 0.0},
                       note=f"actor value read {av}, asked {asked}")
                if av is None or abs(av - asked) > 0.01:
                    c.pop("fits", None)
                    c["left_out"] = "the actor value was not read back at the asked value"
                add("perk_fn_13_multiply_av_mult_v1", name, c)
        runs_on = {"changes": {"site": "post" if ds in ("mid", "post") else ds}, "no_change": {"site": "none"}}
        for name in ("placed_r0", "placed_r50", "placed_off_r50"):
            if name in run.exposures:
                c = exposure_case(run, name, ctl, {"pre": {"site": "pre"}, "post": {}, "none": {"site": "none"}},
                                  attacker=True)
                if name == "placed_r50":
                    # Speaks to the site only when the perk changed the attacker's hits (perk_run_actors_v1).
                    if "none" in c.get("fits", []):
                        c = dict(c, left_out="the perk did not change the attacker's hits (perk_run_actors_v1)")
                        c.pop("fits")
                    add("perk_damage_dealt_before_resistance_v1", name, c)
                if name == "placed_r0":
                    # At R 0 there is no reduction (DM1), so a multiply gives one number at either site.
                    add("perk_run_actors_v1", name, hit(name, ctl, {"changes": {"site": "pre"},
                                                                    "no_change": {"site": "none"}}, attacker=True,
                                                        need="pre"))
                elif name != "placed_off_r50":
                    add("perk_run_actors_v1", name, hit(name, ctl, runs_on, attacker=True, need=ds))
                else:
                    c.pop("fits", None)
                    c.setdefault("left_out", "reported, not judged (after the console's RemovePerk)")
                    R.setdefault("reported", {})[f"{run.part}:{name}"] = c
        for name, want in (("placed_add", 1), ("placed_remove", 0), ("placed_probe+", 1), ("placed_probe-", 0)):
            tr = run.tracks.get(name)
            if name not in run.tracks:
                continue
            hv = has_values(tr) if name.startswith("placed_add") or name == "placed_remove" else None
            got = act_result(tr, 1) if hv is None else (hv[0] if hv and len(hv) == 1 else None)
            add("perk_run_actors_v1", name, case(got, {"changes": want, "no_change": 0}, lambda v: 0.1,
                                                 skip=None if got is not None else "HasPerk not read"))

    # ---- part C: the player's shots
    if run.shots:
        ctl = dealt_control(run)
        sites = {"pre": {}, "mid": {"site": "mid"}, "post": {"site": "post"}, "none": {"site": "none"}}
        for name in ("dealt_mul_r200", "dealt_mul2_r200", "dealt_both_r200", "dealt_set_r200"):
            if name in run.shots:
                add("perk_damage_dealt_before_resistance_v1", name, dealt_case(run, name, ctl, sites))
        fn3 = {"multiply": {}, "add": {"fn": {3: "add"}}, "set": {"fn": {3: "set"}}, "none": {"site": "none"}}
        for name in ("dealt_mul_r0", "dealt_mul2_r0"):
            if name in run.shots:
                add("perk_fn_3_multiply_v1", name, shot(name, ctl, fn3))
        if "dealt_both_r0" in run.shots:
            add("perk_fn_3_multiply_v1", "dealt_both_r0", shot("dealt_both_r0", ctl, {
                "multiply": {}, "sum_of_excess": {"combine": "sum_of_excess"}, "none": {"site": "none"}}))
        if "dealt_mul_r0" in run.shots:
            for rule, eng_name in (("perk_model_records_v1", "records"), ("perk_entry_point_roles_caller_v1", "caller")):
                add(rule, "dealt_mul_r0", shot("dealt_mul_r0", ctl, {eng_name: {}, "none": {"site": "none"}}))
        if "dealt_set_r0" in run.shots:
            add("perk_fn_1_set_v1", "dealt_set_r0", shot("dealt_set_r0", ctl, {
                "set": {}, "add": {"fn": {1: "add"}}, "multiply": {"fn": {1: "multiply"}}, "none": {"site": "none"}}))
        if "dealt_set_mul_late_r0" in run.shots:
            add("perk_entry_order_priority_v1", "dealt_set_mul_late_r0",
                shot("dealt_set_mul_late_r0", ctl, {o: {"order": o} for o in ORDERS}))
        ranks = {m: {"rank": {"rank": m}} for m in ("equal", "same", "cumulative", "none")}
        for name, n in (("rank_1", 1), ("rank_2", 2), ("rank_3", 3), ("rank_console_1", 1), ("rank_console_2", 2)):
            if name in run.shots:
                add("perk_entry_rank_v1", name, shot(name, ctl, ranks, roles=["rank"] * n))
        removed = {"gone": {"site": "none"}, "rank_down": {"rank": {"rank": "equal"}}}
        for name, n in (("rank_removed_1", 2), ("rank_removed_2", 1), ("rank_console_removed", 1)):
            if name in run.shots:
                c = shot(name, ctl, removed, roles=["rank"] * n, note="reported: one RemovePerk after "
                               "the gives (gone: nothing held; rank_down: one rank fewer)")
                c.pop("fits", None)
                c.setdefault("left_out", "reported, not judged")
                R.setdefault("reported", {})[f"{run.part}:{name}"] = c
        if "dealt_control_end_r0" in run.shots:
            l0, why = shots_read(run, "dealt_control_end_r0")
            R.setdefault("reported", {})[f"{run.part}:dealt_control_end_r0"] = dict(
                observed=l0, control=ctl.get(0, {}).get("loss"), note="the control again at the end (drift)",
                left_out=why or "reported, not judged")
    return R


ENGINE = {"perk_requirements_conditions_v1": ("not_enforced", ("enforced",)),
          "perk_abilities_while_held_v1": ("modifier", ("base", "none", "modifier_unsigned", "gone", "stays")),
          "perk_ability_archetype_34_as_0_v1": ("as_0", ("base", "none")),
          "cond_fn_277_base_actor_value_v1": ("base", ("value",)),
          "perk_xp_gain_after_formula_v1": ("after", ("factor", "not_direct", "none", "sum_of_excess")),
          "perk_fn_3_multiply_v1": ("multiply", ("add", "set", "none", "sum_of_excess")),
          "perk_fn_2_add_v1": ("add", ("set", "multiply", "none")),
          "perk_fn_1_set_v1": ("set", ("add", "multiply", "none")),
          "perk_fn_13_multiply_av_mult_v1": ("times", ("one_plus", "ignore_av", "set_av", "none")),
          "perk_fn_14_multiply_one_plus_av_mult_v1": ("one_plus", ("times", "plus", "none")),
          "perk_effect_magnitude_consumed_v1": ("applied", ("none",)),
          "perk_effect_duration_consumed_v1": ("applied", ("none",)),
          "perk_tab_run_on_0_owner_v1": ("holder", ("ignored",)),
          "perk_entry_order_priority_v1": ("ascending", ORDERS[1:]),
          "perk_damage_taken_after_loss_v1": ("post", ("pre", "pre_weapon", "none")),
          "perk_damage_dealt_before_resistance_v1": ("pre", ("mid", "post", "none")),
          "perk_run_actors_v1": ("changes", ("no_change",)),
          "perk_entry_rank_v1": ("equal", ("same", "cumulative", "none")),
          "perk_model_records_v1": ("records", ("none",)),
          "perk_entry_point_roles_caller_v1": ("caller", ("none",))}
NOT_MEASURED = {
    "perk_fn_5_add_av_mult_v1": "every entry with function 5 on the five numbers PK1 reads has a tab run on 1 naming "
                                "a creature weapon's keyword; only a creature weapon fired by the probe could reach "
                                "it (docs/pk1.md, 'Not measured')",
    "perk_fn_12_set_av_mult_v1": "as function 5: its one entry on these numbers needs a creature weapon",
}


def both(a, b):
    """Two halves of one rule: confirmed only when both are; unexplained or corrected when either is."""
    if a == b == "confirmed":
        return "confirmed"
    for v in ("unexplained", "corrected"):
        if v in (a, b):
            return v
    return "inconclusive"


def judge(cases_by_rule):
    out = {}
    for rule, (engine, others) in ENGINE.items():
        cases = cases_by_rule.get(rule, {})
        if rule == "perk_abilities_while_held_v1":
            held = {k: v for k, v in cases.items() if not k.endswith("removed")}
            gone = {k: v for k, v in cases.items() if k.endswith("removed")}
            a = verdict(held, "modifier", ("base", "none", "modifier_unsigned"))
            b = verdict(gone, "gone", ("stays",))
            out[rule] = dict(verdict=both(a["verdict"], b["verdict"]), while_held=a, after_remove=b,
                             engine="modifier while held, gone after")
            continue
        out[rule] = verdict(cases, engine, others)
    for rule, why in NOT_MEASURED.items():
        out[rule] = dict(verdict="not measured", reason=why)
    out["reported"] = cases_by_rule.get("reported", {})
    return out


# ---------------------------------------------------------------------------- the run

def summary(run):
    p = dict(sha256=hashlib.sha256(run.log_bytes).hexdigest(), bytes=len(run.log_bytes),
             lines=sum(len(v) for v in run.found.values()), calls=len(run.reads),
             answered=sum(1 for r in run.reads if run.found.get(r["tag"])),
             events={k: sum(1 for e in run.evs if e["kind"] == k) for k in ("hit", "guard", "dying", "death")},
             malformed_events=run.bad_events)
    start = run.tracks.get("start")
    return dict(probe_log=p,
                start=start["points"][0]["avs"] if start else None,
                perk_reads={c: dict(acts=[a["result"] for a in (t or {}).get("acts", [])], has=has_values(t))
                            for c, t in run.tracks.items() if run.read_of(c) and run.read_of(c).get("perk")},
                xp=run.xp,
                globals=run.globals,
                exposures={k: {x: v.get(x) for x in ("d", "d_count", "power_loss", "hits_from_attacker",
                                                    "single_hit_drops", "read_resist", "restores", "dead_at_end")}
                           for k, v in run.exposures.items()},
                shots={k: dict(losses=[round(x, 4) for x in v["losses"]], back=v["back"]) for k, v in run.shots.items()},
                player_died=any(e["kind"] in ("dying", "death") and e["slot"] == 0 for e in run.evs),
                status={t: x for t, x in run.status.items()},
                last_answered=last_answered(run))


def last_answered(run):
    """The last read answered and the first one after it that was not (a run cut short: a death or a reload ends the
    probe's log; docs/pk1.md, design 2)."""
    last = None
    for i, r in enumerate(run.reads):
        if run.found.get(r["tag"]):
            last = i
    if last is None:
        return None
    nxt = run.reads[last + 1] if last + 1 < len(run.reads) else None
    return dict(tag=run.reads[last]["tag"], case=run.reads[last].get("case"),
                next_unanswered=None if nxt is None else dict(tag=nxt["tag"], case=nxt.get("case"),
                                                              question=nxt.get("question")))


def run_failed(run):
    """The harness's result.json: None when absent, else whether the run failed and why."""
    f = run.dir / "result.json"
    if not f.is_file():
        return None
    r = json.loads(f.read_text())
    return None if r.get("success", True) else dict(failure=r.get("failure"), cleanup_errors=r.get("cleanup_errors"))


def analyse(dirs, write=True):
    """Every run's reads judged together (a rule judged in two parts is judged once, on every case); written to the
    first run's folder as analysis-pk1.json unless `write` is False (the published summary)."""
    runs = [Run(d) for d in dirs]
    first = runs[0]
    result = dict(method="probe user log (papyrus/osp_probe.psc) and hit counter (papyrus/osp_hits.psc); decision "
                         "rules in docs/pk1.md", part=first.part, parts=[r.part for r in runs],
                  design_sha256=first.design_sha256, design_version=first.design_version,
                  reported_only=all(r.part == "P" for r in runs))
    failed = {r.part: run_failed(r) for r in runs if run_failed(r)}
    if failed:
        # A failed run (design 2: the harness stops at a death or reload) is analysed and reported, never judged.
        result.update(failed_runs=failed, reported_only=True)
    if first.log_bytes is None:
        result.update(probe_log=None, reason="no probe log in the run")
        if write:
            write_json(first.dir / "analysis-pk1.json", result)
        return result
    if len({r.part for r in runs}) != len(runs) or len({r.design_sha256 for r in runs}) != 1:
        raise ValueError("one run per part, of one design")
    result["runs"] = {r.part: summary(r) for r in runs if r.log_bytes is not None}
    result["probe_log"] = result["runs"][first.part]["probe_log"]
    def merge(sites):
        merged = {}
        for r in runs:
            if r.log_bytes is not None:
                for rule, cases in rules(r, sites).items():
                    merged.setdefault(rule, {}).update(cases)
        return judge(merged)
    # First pass at the engine's sites and XP model; the other rules' damage cases are then predicted at the sites the
    # two site rules settled (confirmed: the engine's; corrected: the model; otherwise left out), and the reward case
    # of the other rules is used only when the XP rule confirmed the engine's model. docs/pk1.md, "Decision".
    v = merge(None)
    settled = {}
    for kind, rule in (("taken", "perk_damage_taken_after_loss_v1"), ("dealt", "perk_damage_dealt_before_resistance_v1"),
                       ("xp", "perk_xp_gain_after_formula_v1")):
        x = v[rule]
        settled[kind] = SITES[kind] if x["verdict"] == "confirmed" else x.get("model")
    if settled != SITES:
        v = merge(settled)
    result["sites"] = settled
    if result["reported_only"]:
        def relabel(x):   # every verdict of a reported run, a rule's parts too (while held, after removal)
            if isinstance(x, dict):
                if "verdict" in x:
                    x["verdict_if_judged"] = x.pop("verdict")
                for y in x.values():
                    relabel(y)
        relabel(v)
    result["rules"] = v
    if write:
        write_json(first.dir / "analysis-pk1.json", result)
    return result


def main(argv):
    if not argv:
        raise SystemExit("usage: analyze_pk1.py RUN [RUN ...]")
    a = analyse(argv)
    p = a.get("probe_log") or {}
    verdicts = {k: v.get("verdict_if_judged", v.get("verdict")) for k, v in a.get("rules", {}).items()
                if isinstance(v, dict) and ("verdict" in v or "verdict_if_judged" in v)}
    runs = a.get("runs", {})
    died = [k for k, x in runs.items() if x.get("player_died")]
    note = ""
    if a.get("failed_runs"):
        stops = {k: (x.get("last_answered") or {}).get("next_unanswered") for k, x in runs.items()}
        note = f"FAILED RUN, reported only; player died in {died or 'none'}; stopped before {stops}; "
    elif a.get("reported_only"):
        note = "pilot, reported only; "
    if len(runs) > 1:   # parts judged together: every run's calls
        logs = [x.get("probe_log") or {} for x in runs.values()]
        p = dict(answered=sum(x.get("answered") or 0 for x in logs), calls=sum(x.get("calls") or 0 for x in logs))
    print(f"PK1 part {'+'.join(a.get('parts', [a['part']]))}: {p.get('answered')} of {p.get('calls')} probe calls "
          f"answered; {note}rules {verdicts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
