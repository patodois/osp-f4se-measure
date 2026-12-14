# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14's analysis (docs/cf14-preregistration.md): one run of part A, the hit counter's events and the probe's reads
judged against the engine's damage model with the decision rules fixed before the run. Records appear by role,
weapons by role, actors by slot, never by form ID or name.
usage: analyze_cf14.py RUN"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

import analyze_dm1 as dm1
from analyze_ef1 import track
from analyze_it1 import probe_lines
from experiment_core import write_json
import cf14_design as D

REL_TOL = 0.005          # DM1's: a loss agrees with its prediction within 0.5 %
ABS_TOL = 0.011          # PK1's: and at least this (a read printed with few digits)
MIN_PLAYER = 10          # DM1's: single plain hits in the modal class of an exposure on the player
MIN_ACTOR = 3            # on an actor (DM1's fights gave few hits): single plain hits in the modal class
MIN_SHOT_HITS = 2        # a shot point's value needs at least two hits in its class
SHOT_SHARE = 2 / 3       # the value's class holds at least two thirds of the point's hits
RESTORE_TOL = 0.01       # DM1's restore check
MIN_RESTORES = 5
EVENT_BEFORE, EVENT_AFTER = 0.05, 1.2   # a shot's hit event: from just before the fire to the shot's read (1 s
                                        # after it), before the next shot (1.5 s after it)
EVENT_CONFIRM, EVENT_REFUTE, MIN_EVENTS = 0.9, 0.5, 10
MIN_DEATHS = 3
MIN_DEAD = 3
MIN_LEFT_OUT = 2
LYING_XY, LYING_Z = 64.0, 32.0   # half a standing human's height across, a quarter of it up or down
MIN_LYING = 2
MIN_OUTSIDE, MIN_BOUNDS, MIN_PERKS = 2, 2, 5
ZERO = 1e-4
TRIGGER_WINDOW = 0.25    # version 3: a restore is judged when no hit but the one that triggered it lies this close
SET_TOL = 0.01           # version 3: a value set by Setv reads back within this before the case is used
TOL_HEALTH = 2.0         # CF13 part E's (EF1's): a rate's total on a track
MIN_OTHERS = 2           # CF13 part E's
INDEX_ROLE = {v: k for k, v in D.AV_INDEX.items()}


def _num(w):
    return dm1._num(w)


def tol(pred):
    return max(REL_TOL * abs(pred), ABS_TOL)


def agrees(obs, pred):
    return obs is not None and pred is not None and abs(obs - pred) <= tol(pred)


def separated(a, b):
    return a is not None and b is not None and abs(a - b) > tol(a) + tol(b)


def mult(kind, d, r, s, bounds="multiplier"):
    return dm1.multiplier(kind, d, r, s, bounds)


def formula(kind, d, r, s, bounds="multiplier"):
    """The engine's loss of a hit whose loss at resistance 0 is d (damage_physical_formula_dm1_v1's form)."""
    return d * mult(kind, d, r, s, bounds)


def factor_two(kind, loss0, r, s):
    """The player's shot (damage_player_shot_factor_two_v1, the engine's --damage-player-shot-factor-two): twice the
    formula's loss of half the loss at 0."""
    return 2 * formula(kind, loss0 / 2, r, s)


def fits(obs, preds):
    return sorted(k for k, v in preds.items() if agrees(obs, v))


def _r(x, n=5):
    return None if x is None else round(x, n)


# ------------------------------------------------------------------------------------------------------- reading

def holders(text):
    """Who held each slot when (published after CF14 version 2's run, whose analysis keyed deaths by slot alone: the
    attacker's death in slot 1 was read as the death of the victim the run later spawned into that slot). In log
    order, every Spawn, Adopt or AdoptRef answer starts a new holder of its slot (an epoch, counted from 1 per slot).
    Returns (event seq -> the epoch of its slot when it was written, tag -> {slot: epoch} at the tag's first line).
    An event or read before any hold of its slot has epoch 0."""
    import analyze_it1
    epoch, of_event, of_tag = {}, {}, {}
    for line in text.splitlines():
        m = analyze_it1.PROBE_LINE.search(line)
        if not m:
            continue
        tag, kind, words = m.group(1).casefold(), m.group(2).casefold(), m.group(3).split()
        if tag == "ev":
            w = words
            if kind in ("hit", "dying", "death") and len(w) >= 3 and w[0].lstrip("-").isdigit() and \
                    w[2].lstrip("-").isdigit():
                of_event[int(w[0])] = epoch.get(int(w[2]), 0)
            continue
        if tag not in of_tag:
            of_tag[tag] = dict(epoch)
        slot_word = words[1] if kind == "spawn" and len(words) > 1 else words[0] if kind in ("adopt", "adoptref") \
            and words else None
        if slot_word is not None and slot_word.isdigit():
            s = int(slot_word)
            epoch[s] = epoch.get(s, 0) + 1
            of_tag[tag] = {**of_tag[tag], s: epoch[s]} if kind == "spawn" else of_tag[tag]
    return of_event, of_tag


def _held_then(e, slot, epoch, of_event):
    """Whether event e concerns the holder of `slot` in `epoch` (no holder map: the slot alone, as version 2's)."""
    return of_event is None or of_event.get(e["seq"], 0) == epoch


def _line(found, tag, kind):
    for k, w in found.get(tag, []):
        if k == kind:
            return w
    return None


def exposure(read, found, evs, melee_low):
    """One watch: its drops matched to the attacker's (slot 1) hits on the watched slot with the melee weapon (hits
    from another source counted apart), DM1's classes and modal loss, its restores."""
    w = dm1.watch_lines(found.get(read["tag"], []))
    slot = read["slot"]
    out = dict(case=read["case"], slot=slot, seconds=read["seconds"], asked=read["resist"], perk=read.get("perk"))
    if w is None:
        out.update(state="no answer")
        return out
    t1 = (w["end"] or {}).get("t") or (w["drops"][-1]["t"] if w["drops"] else w["t0"])
    near = [e for e in evs if e["kind"] == "hit" and e["target"] == slot and
            w["t0"] - dm1.WINDOW_BEFORE <= e["t"] <= t1 + dm1.WINDOW_AFTER]
    by = [h for h in near if h["aggressor"] == 1]
    mine = [h for h in by if (h["source"] & 0xFFFFFF) == melee_low]
    per = dm1.match(w["drops"], mine)
    single = [(d, hs[0]) for d, hs in zip(w["drops"], per) if len(hs) == 1]
    plain = [d["loss"] for d, h in single if not h["power"]]
    power = [d["loss"] for d, h in single if h["power"]]
    m = dm1.modal(dm1.classes(plain))
    restores = []
    for r in w["restores"]:
        # version 3: the hit that triggered the restore (matched to the last drop before it that ended at the
        # restore's before) is allowed; another hit within TRIGGER_WINDOW of it, or a drop written inside it (the
        # probe's drop with the restore's own before and after), leaves it out
        trigger = [n for n, d in enumerate(w["drops"]) if d["t"] <= r["t"] and abs(d["after"] - r["before"]) <= ZERO]
        allowed = {h["seq"] for h in per[trigger[-1]]} if trigger else set()
        other = [h for h in near if h["seq"] not in allowed and abs(h["t"] - r["t"]) <= TRIGGER_WINDOW]
        inside = any(d["before"] == r["before"] and d["after"] == r["after"] for d in w["drops"])
        restores.append(dict(before=r["before"], after=r["after"], triggered=bool(trigger), other_hits=len(other),
                             drop_inside=inside, coincident_hit=bool(other) or inside,
                             back_to_maximum=abs(r["after"] - w["maximum"]) <= RESTORE_TOL))
    set_health = D.PLAYER_HEALTH if slot == 0 else D.FIGHT_HEALTH
    asked_dr = (read["resist"] or {}).get("dr")
    read_dr = w["resist"].get("dr")
    settings = dict(base=w["base"], base_set=set_health, dr=read_dr, dr_set=asked_dr,
                    held=abs(w["base"] - set_health) <= SET_TOL and (asked_dr is None or (
                        read_dr is not None and abs(read_dr - asked_dr) <= SET_TOL)))
    back = [e for e in evs if e["kind"] == "hit" and e["target"] == 1 and e["aggressor"] == slot and slot > 1 and
            w["t0"] - dm1.WINDOW_BEFORE <= e["t"] <= t1 + dm1.WINDOW_AFTER]
    end = w["end"] or {}
    out.update(state="answered", read_resist=w["resist"], health_start=w["health"], base=w["base"],
               maximum=w["maximum"], drops=len(w["drops"]), hits=len(near), hits_from_attacker=len(by),
               hits_other_source=len(by) - len(mine), single_hit_drops=len(single),
               drops_without_hit=sum(1 for hs in per if not hs), classes_plain=dm1.classes(plain),
               classes_power=dm1.classes(power), d=m["loss"] if m else None, d_count=m["count"] if m else 0,
               restores=restores, rads_start=w["resist"].get("rads"), dead_at_end=end.get("dead"),
               attacker_distance=[w["attacker_distance"], end.get("attacker_distance")],
               matched=[len(hs) for hs in per], window=read.get("window"), settings=settings,
               victim_hits_on_attacker=len(back), _plain=plain, _power=power)
    return out


def by_case(exposures):
    """Version 3: an exposure is watched in windows; a case's windows whose settings held (the health base and the
    resistance read at the watch's start equal to the values set) are pooled: their single plain hits' classes and
    modal loss, their restores. Windows whose settings did not hold are left out and counted."""
    out = {}
    for e in exposures:
        if e.get("state") != "answered":
            continue
        c = out.setdefault(e["case"], dict(case=e["case"], slot=e["slot"], windows=0, windows_held=0, _plain=[],
                                           _power=[], restores=[], drops=0, hits=0, single_hit_drops=0,
                                           victim_hits_on_attacker=0, rads_start=None))
        c["windows"] += 1
        c["victim_hits_on_attacker"] += e["victim_hits_on_attacker"]
        if not e["settings"]["held"]:
            continue
        c["windows_held"] += 1
        for k in ("drops", "hits", "single_hit_drops"):
            c[k] += e[k]
        c["_plain"] += e["_plain"]
        c["_power"] += e["_power"]
        c["restores"] += e["restores"]
        c["rads_start"] = c["rads_start"] or e.get("rads_start")
        for k in ("base", "maximum"):
            c.setdefault(k, e[k])
    for c in out.values():
        m = dm1.modal(dm1.classes(c["_plain"]))
        c.update(d=m["loss"] if m else None, d_count=m["count"] if m else 0, classes_plain=dm1.classes(c["_plain"]),
                 classes_power=dm1.classes(c["_power"]))
    return out


def shot_point(read, found, evs):
    """One FireAt: per shot its loss and its hit events on the slot (aggressor 0 expected); a shot hit when it
    lowered the health or a hit event names it; the point's value (all hits within the tolerance of their median,
    or a class of at least two thirds of them, at least two); the resistances read back by Setv."""
    shots, slot = [], read["slot"]
    for kind, w in found.get(read["tag"], []):
        if kind == "shot" and len(w) == 4 and None not in [_num(x) for x in w]:
            t, before, after = _num(w[1]), _num(w[2]), _num(w[3])
            ev = [e for e in evs if e["kind"] == "hit" and e["target"] == slot and
                  t - EVENT_BEFORE <= e["t"] <= t + EVENT_AFTER]
            shots.append(dict(t=t, before=before, after=after, loss=before - after, events=len(ev),
                              from_player=sum(1 for e in ev if e["aggressor"] == 0), ev=ev))
    hits = [s for s in shots if s["loss"] > ABS_TOL or s["from_player"]]
    losses = sorted(s["loss"] for s in hits)
    value, how = None, None
    if len(losses) >= MIN_SHOT_HITS:
        med = losses[len(losses) // 2]
        if all(abs(x - med) <= tol(med) for x in losses):
            value, how = med, "all"
        else:
            groups = []
            for x in losses:
                if groups and abs(x - groups[-1][-1]) <= tol(groups[-1][-1]):
                    groups[-1].append(x)
                else:
                    groups.append([x])
            g = max(groups, key=lambda g: (len(g), g[-1]))
            if len(g) >= MIN_SHOT_HITS and len(g) >= SHOT_SHARE * len(losses):
                value, how = g[len(g) // 2], "class"
    back = {}
    for tag in read.get("setv", []):
        w = _line(found, tag, "setv")
        back[tag] = _num(w[1]) if w and len(w) >= 3 else None
    return dict(case=read["case"], slot=slot, weapon=read["weapon"], dr=read["dr"], er=read["er"],
                dealt=read.get("dealt"), shots=len(shots), asked=read["shots"], hits=len(hits),
                losses=[_r(x, 4) for x in losses], value=_r(value), how=how, setv_read=list(back.values()),
                _shots=shots)


def setv_ok(point, reads_by_tag):
    """Setv read back the values asked (DM1's rule 4): every asked value within 0.01."""
    for tag, got in zip(point["_setv_tags"], point["setv_read"]):
        want = reads_by_tag[tag]["value"]
        if got is None or abs(got - want) > 0.01:
            return False
    return True


# ------------------------------------------------------------------------------------------------------- the rules

def verdict(judged, bad, enough):
    return "refuted" if bad else "confirmed" if judged >= enough else "inconclusive"


def rule_outside(ex, s):
    cases = []
    for route, minimum in (("player", MIN_PLAYER), ("actor", MIN_ACTOR)):
        zero = ex.get(f"{route}_r0")
        d0 = zero["d"] if zero and zero.get("d_count", 0) >= minimum else None
        for r in (10, 200):
            e = ex.get(f"{route}_r{r}") or {}
            obs = e.get("d") if e.get("d_count", 0) >= minimum else None
            row = dict(case=f"{route}_r{r}", d0=d0, observed=obs, single=e.get("d_count", 0))
            if d0 is not None:
                preds = dict(formula=formula("physical", d0, r, s), none=d0,
                             reduction=formula("physical", d0, r, s, "reduction"))
                row.update(predictions={k: _r(v) for k, v in preds.items()})
                if obs is not None:
                    row.update(judged=True, fits=fits(obs, preds))
            cases.append(row)
    judged = [c for c in cases if c.get("judged")]
    bad = [c for c in judged if "formula" not in c["fits"]]
    return dict(verdict=verdict(len(judged), bad, MIN_OUTSIDE), judged=len(judged), cases=cases)


def rule_bounds(ex, s):
    zero = ex.get("player_r0") or {}
    d0 = zero["d"] if zero.get("d_count", 0) >= MIN_PLAYER else None
    cases = []
    for r in (1, 10000):
        e = ex.get(f"player_r{r}") or {}
        obs = e.get("d") if e.get("d_count", 0) >= MIN_PLAYER else None
        row = dict(case=f"player_r{r}", d0=d0, observed=obs, single=e.get("d_count", 0))
        if d0 is not None:
            preds = {b: formula("physical", d0, r, s, b) for b in dm1.BOUNDS}
            preds = dict(bounded=preds["multiplier"], none=preds["none"], reduction=preds["reduction"])
            binds = separated(preds["bounded"], preds["none"])
            row.update(predictions={k: _r(v) for k, v in preds.items()}, bound_binds=binds)
            if obs is not None and binds:
                row.update(judged=True, fits=fits(obs, preds))
        cases.append(row)
    judged = [c for c in cases if c.get("judged")]
    bad = [c for c in judged if "bounded" not in c["fits"]]
    return dict(verdict=verdict(len(judged), bad, MIN_BOUNDS), judged=len(judged), cases=cases)


def rule_health(exposures):
    """Version 3: windows whose settings did not hold are not judged (by_case's precondition), so a base the run
    did not keep is reported, not a disagreement."""
    rows, bases = [], []
    for e in exposures:
        if e.get("state") != "answered" or not e["settings"]["held"]:
            continue
        want = D.PLAYER_HEALTH if e["slot"] == 0 else D.FIGHT_HEALTH
        bases.append(dict(case=e["case"], window=e.get("window"), base=e["base"], set=want, maximum=e["maximum"],
                          base_kept=abs(e["base"] - want) <= RESTORE_TOL,
                          maximum_is_base=abs(e["maximum"] - e["base"]) <= RESTORE_TOL or bool(e.get("rads_start"))))
        if e.get("rads_start"):
            continue
        for r in e["restores"]:
            rows.append(dict(case=e["case"], judged=not r["coincident_hit"], back_to_maximum=r["back_to_maximum"]))
    judged = [r for r in rows if r["judged"]]
    bad = [r for r in judged if not r["back_to_maximum"]] + [b for b in bases if not (b["base_kept"] and
                                                                                     b["maximum_is_base"])]
    return dict(verdict=verdict(len(judged), bad, MIN_RESTORES), judged=len(judged),
                back_to_maximum=sum(r["back_to_maximum"] for r in judged),
                coincident=sum(1 for r in rows if not r["judged"]), bases=bases,
                windows_not_held=sum(1 for e in exposures if e.get("state") == "answered" and
                                     not e["settings"]["held"]))


def rule_events(points, exposures, armed):
    """Every loss on an actor other than the player (a shot's or a watched drop) against the counter's hit events on
    that actor naming the expected aggressor. Judged only when the counter's own control holds: armed, and the drops
    on the player (DM1's route, where it counted hits) matched one to one at least as often as the confirmation
    needs."""
    matched, n, args = 0, 0, Counter()
    for p in points:
        for sh in p["_shots"]:
            if sh["loss"] <= ABS_TOL:
                continue
            n += 1
            if sh["events"] == 1 and sh["from_player"] == 1:
                matched += 1
                e = sh["ev"][0]
                args.update(source_known=int(e["source_known"]), projectile_known=int(e["projectile_known"]),
                            power=e["power"], sneak=e["sneak"], bash=e["bash"], blocked=e["blocked"], n=1)
    drops = 0
    control = [0, 0]
    for e in exposures:
        if e.get("state") != "answered":
            continue
        for k in e["matched"]:
            if e["slot"] == 0:
                control[0] += k == 1
                control[1] += 1
                continue
            n += 1
            drops += 1
            matched += k == 1
    share = matched / n if n else None
    control_share = control[0] / control[1] if control[1] else None
    if not armed or control_share is None or control_share < EVENT_CONFIRM:
        v = "inconclusive"
    else:
        v = "inconclusive" if n < MIN_EVENTS else "confirmed" if share >= EVENT_CONFIRM else \
            "refuted" if share < EVENT_REFUTE else "inconclusive"
    return dict(verdict=v, losses=n, shot_losses=n - drops, drops=drops, matched=matched, share=_r(share, 4),
                counter_armed=armed, control_drops=control[1], control_share=_r(control_share, 4),
                arguments_of_matched_shot_events=dict(args))


def deaths(found, reads, evs, points, held=None):
    """Each death case: the route (the attacker's hit, the player's shot, Kill), the hits on the slot, whether a
    hit took the health to 0 or less, the state read after it, the counter's dying and death events. With `held`
    (holders()), only the events of the actor holding the slot at the read count, and each row carries its epoch."""
    of_event, of_tag = held or (None, {})
    out = []
    shot_of = {p["slot"]: p for p in points if p["case"] == "death"}
    for r in reads:
        if r["question"] == "status" and r.get("phase") == "after":
            w = _line(found, r["tag"], "status")
            st = dm1.state_words(w) if w else None
            slot = r["slot"]
            ep = (of_tag.get(r["tag"].casefold()) or {}).get(slot, 0)
            hits = [e for e in evs if e["kind"] == "hit" and e["target"] == slot and _held_then(e, slot, ep, of_event)]
            p = shot_of.get(slot) if r["route"] == "shot" else None
            zero = any(h["health"] <= ZERO for h in hits) or bool(p and any(s["after"] <= ZERO for s in p["_shots"]))
            mine = sorted([e for e in evs if e["kind"] in ("dying", "death") and e["slot"] == slot and
                           _held_then(e, slot, ep, of_event)], key=lambda e: e["seq"])
            out.append(dict(case=r["case"], slot=slot, epoch=ep, route=r["route"], hits=len(hits), hit_to_zero=zero,
                            dead=st and st["dead"], health=st and st["health"],
                            events=[e["kind"] for e in mine], killers=[e["killer"] for e in mine],
                            dying_after_hit=bool(hits and mine and mine[0]["kind"] == "dying" and
                                                 mine[0]["seq"] > min(h["seq"] for h in hits))))
        elif r["question"] == "kill":
            at = {}
            for k, w in found.get(r["tag"], []):
                if k == "killat" and w:
                    at[w[0]] = (dm1.state_words(w[1:]), w[1:])
            ep = (of_tag.get(r["tag"].casefold()) or {}).get(r["slot"], 0)
            mine = sorted([e for e in evs if e["kind"] in ("dying", "death") and e["slot"] == r["slot"] and
                           _held_then(e, r["slot"], ep, of_event)], key=lambda e: e["seq"])
            s3 = (at.get("3") or (None,))[0]
            w0 = (at.get("0") or (None, None))[1]
            pos0 = [_num(x) for x in w0[13:16]] if w0 and len(w0) >= 16 else None
            out.append(dict(case=r["case"], slot=r["slot"], epoch=ep, route="kill", killer_asked=r["killer"],
                            dead=s3 and s3["dead"], events=[e["kind"] for e in mine],
                            killers=[e["killer"] for e in mine], position_at_death=pos0))
    return out


def rule_death(rows):
    cases = [r for r in rows if r["route"] in ("hit", "shot")]
    judged = [r for r in cases if r["hit_to_zero"] or (r["dead"] == 1 and r["hits"])]
    bad = [r for r in judged if r["dead"] != 1]
    return dict(verdict=verdict(len(judged), bad, MIN_DEATHS), judged=len(judged),
                cases=[{k: v for k, v in r.items() if k != "position_at_death"} for r in cases])


def sweep(found, reads, held=None):
    """Version 3: every sweep read, by slot and stage (a slot is read after more than one stage)."""
    of_tag = (held or (None, {}))[1]
    out = []
    for r in reads:
        if r["question"] == "status" and r.get("phase") == "sweep":
            w = _line(found, r["tag"], "status")
            ep = (of_tag.get(r["tag"].casefold()) or {}).get(r["slot"], 0)
            if w is None or w == ["none"] or len(w) < 16:
                out.append(dict(slot=r["slot"], stage=r.get("stage"), epoch=ep, answered=False))
                continue
            st = dm1.state_words(w)
            out.append(dict(slot=r["slot"], stage=r.get("stage"), epoch=ep, answered=True, dead=st["dead"],
                            disabled=dm1._int(w[11]), loaded=dm1._int(w[12]), position=[_num(x) for x in w[13:16]]))
    return out


def dead_reads(rows, evs, held, sw):
    """The sweep reads of an actor with a death read (the counter's OnDeath for the slot's holder, or Kill's state
    at 3 s dead): each sweep read of the same slot and epoch. Deaths no sweep read reaches (an earlier holder of a
    slot, read by no stage) are listed apart."""
    of_event = held[0]
    died = {(e["slot"], of_event.get(e["seq"], 0)) for e in evs if e["kind"] == "death" and e["slot"] > 0}
    died |= {(r["slot"], r.get("epoch")) for r in rows if r["route"] == "kill" and r["dead"] == 1}
    kept = [s for s in sw if (s["slot"], s["epoch"]) in died]
    reached = {(s["slot"], s["epoch"]) for s in kept}
    return kept, sorted({s for s, ep in died if (s, ep) not in reached})


def rule_dead(kept):
    judged = [s for s in kept if s["answered"]]
    bad = [s for s in judged if s["dead"] != 1]
    return dict(verdict=verdict(len(judged), bad, MIN_DEAD), judged=len(judged), alive_at_sweep=len(bad))


def left_out_read(kept):
    """Version 3: timeline_dead_actor_left_out_v1 is settled (refuted by version 2's run); its reads are reported."""
    answered = [s for s in kept if s["answered"]]
    present = [s for s in answered if s["disabled"] == 0 and s["loaded"] == 1]
    return dict(rule=D.LEFT_OUT, settled=D.SETTLED[D.LEFT_OUT], read=len(answered), present=len(present),
                absent=len(answered) - len(present))


def rule_lying(rows, kept, found, reads):
    """Version 3: the lone kills are judged (each killed alone with the player, placed by one shot, its sweep read
    of its own stage), when the player read at the kill is at least NEAR from the body; the other kills are
    reported."""
    where = {}
    for r in reads:
        if r["question"] == "where" and r.get("phase") == "kill":
            w = _line(found, r["tag"], "player")
            where[r["case"]] = [_num(x) for x in w[:3]] if w and len(w) >= 3 else None
    cases = []
    for r in rows:
        if r["route"] != "kill" or not r.get("position_at_death"):
            continue
        lone = r["case"].startswith("lone kill")
        s = next((x for x in kept if x["slot"] == r["slot"] and x["epoch"] == r["epoch"] and
                  (x["stage"] == r["case"] or not lone)), None)
        row = dict(case=r["case"], slot=r["slot"], lone=lone)
        a = r["position_at_death"]
        p = where.get(r["case"])
        if lone and p and None not in p and None not in a:
            row["player_distance"] = _r(math.hypot(a[0] - p[0], a[1] - p[1]), 2)
        if s is None or not s["answered"]:
            cases.append(row)
            continue
        if not (s["disabled"] == 0 and s["loaded"] == 1):
            row.update(present=False, in_place=False)
        else:
            b = s["position"]
            if None in a or None in b:
                cases.append(row)
                continue
            dxy = math.hypot(b[0] - a[0], b[1] - a[1])
            dz = b[2] - a[2]
            row.update(present=True, dxy=_r(dxy, 2), dz=_r(dz, 2), in_place=dxy <= LYING_XY and abs(dz) <= LYING_Z)
        if lone and row.get("player_distance") is not None and row["player_distance"] >= D.NEAR:
            row["judged"] = True
        cases.append(row)
    judged = [c for c in cases if c.get("judged")]
    bad = [c for c in judged if not c["in_place"]]
    return dict(verdict=verdict(len(judged), bad, MIN_LYING), judged=len(judged), cases=cases)


def value(points, case, weapon, dr, er, ok=None):
    for p in points:
        if (p["case"], p["weapon"], p["dr"], p["er"]) == (case, weapon, dr, er) and (ok is None or ok(p)):
            return p["value"]
    return None


def rule_armour(points, inputs):
    """Version 3: the armoured victim (its own resistances, the armour on, its health set after) against the
    controls at 0 and at the armour's own amounts; judged when its health was read back as set and the two controls
    are apart."""
    a = inputs["armour"]
    arm = {p["weapon"]: p for p in points if p["case"] == "armour"}
    ok = lambda p: p.get("setv_ok")
    out = {}
    for w in ("gun", "energy"):
        base = value(points, "control", w, 0, 0, ok)
        summed = value(points, "armour_control", w, a["rating"], a["energy"], ok)
        p = arm.get(w) or {}
        obs = p.get("value") if p.get("setv_ok") else None
        row = dict(armoured=p.get("value"), health_held=p.get("setv_ok"), av_only=base, av_plus_armour=summed)
        if None not in (obs, base, summed) and separated(base, summed):
            row.update(judged=True, fits=fits(obs, dict(sum=summed, av_only=base)))
        out[w] = row
    judged = [r for r in out.values() if r.get("judged")]
    bad = [r for r in judged if "sum" not in r["fits"]]
    return dict(verdict=verdict(len(judged), bad, 2), judged=len(judged), cases=out)


def _ends(tr, role):
    pts = [p for p in tr["points"] if role in p["avs"]]
    return (pts[0]["avs"][role], pts[-1]["avs"][role]) if pts else (None, None)


def _consumed(tr, n=1):
    for a in tr["acts"]:
        if a["n"] == n and len(a["result"]) == 4 and a["result"][0] == "1":
            return float(a["result"][3]) < float(a["result"][2])
    return False


def rule_others(found, reads, inputs):
    """CF13 part E's other actor (its analysis, version 3 here): held by Adopt, its health read as set (base
    OTHER_HEALTH, value OTHER_HEALTH - OTHER_DAMAGE within TOL_HEALTH) and still over the drift track; then each
    case's track ends at min(base, before + magnitude x duration) for a rate, min(base, before + magnitude) for an
    instant entry, within TOL_HEALTH."""
    tracks = {r["case"]: track(found.get(r["tag"], []), INDEX_ROLE) for r in reads if r["question"] == "track"}
    adopt = next((r for r in reads if r["question"] == "adopt" and r.get("case") == "other"), None)
    adopted = bool(adopt) and any(k == "adopt" and w and w[0] != "none" for k, w in found.get(adopt["tag"], []))
    ready = next((r for r in reads if r["question"] == "status" and r.get("case") == "other"), None)
    w = _line(found, ready["tag"], "status") if ready else None
    st = dm1.state_words(w) if w and w != ["none"] and len(w) >= 16 else None
    held = bool(st) and abs(st["health"] - ready["health_set"]) <= TOL_HEALTH and \
        abs(st["base"] - ready["base_set"]) <= TOL_HEALTH
    dr = tracks.get("other_drift")
    still = None
    if dr:
        first, last = _ends(dr, "health")
        still = first is not None and abs(last["v"] - first["v"]) <= TOL_HEALTH
    cases = []
    for case, role, kind in (("other_rate_item", "food_a", "rate"), ("other_rate_spell", "curie_heal", "rate"),
                             ("other_instant", "heal_limbs", "instant")):
        tr = tracks.get(case)
        c = dict(case=case, kind=kind)
        if not tr or not adopted or not held or not still or (tr["end"] or {}).get("dead"):
            c["agree"] = None
        elif role == "food_a" and not _consumed(tr):
            c.update(agree=None, left_out="the item not consumed by the actor")
        else:
            first, last = _ends(tr, "health")
            e = next(x for x in inputs["others"]["forms"][role]["entries"] if x["av"] == "health" and x["arch"] == 0)
            m, d = e["mag"], e["dur"]
            pred = min(first["b"], first["v"] + (m * d if d else m))
            c.update(before=first["v"], after=last["v"], predicted=_r(pred), agree=abs(last["v"] - pred) <= TOL_HEALTH)
        cases.append(c)
    judged = [c for c in cases if c["agree"] is not None]
    bad = [c for c in judged if not c["agree"]]
    return dict(verdict=verdict(len(judged), bad, MIN_OTHERS), judged=len(judged), cases=cases,
                adopted=adopted, health_held=held, health_read=st and [st["health"], st["base"]], still=still,
                tracks={k: (None if v is None else dict(points=len(v["points"]), acts=v["acts"], end=v["end"]))
                        for k, v in tracks.items()})


def rule_perks(points, ex, s, inputs, hasperk):
    m_dealt, m_taken = inputs["perks"]["dealt"]["value"], inputs["perks"]["taken"]["value"]
    ok = lambda p: p.get("setv_ok")
    g0, e0 = value(points, "control", "gun", 0, 0, ok), value(points, "control", "energy", 0, 0, ok)
    cases = []

    def case(name, obs, preds, need=None, note=None):
        row = dict(case=name, observed=obs, predictions={k: _r(v) for k, v in preds.items()} if preds else None)
        if note:
            row["note"] = note
        if obs is not None and preds and None not in preds.values() and need is not False:
            row.update(judged=True, fits=fits(obs, preds))
        cases.append(row)

    def control_follows(kind, weapon, dr, er, l0, r):
        c = value(points, "control", weapon, dr, er, ok)
        if c is None or l0 is None:
            return c, False
        return c, agrees(c, factor_two(kind, l0, r, s))

    perk_ok = hasperk
    if e0 is not None:
        case("dealt_energy_r0", value(points, "dealt", "energy", 0, 0, ok),
             dict(pre=m_dealt * e0, none=e0), need=perk_ok.get("dealt", True))
        c50, follows = control_follows("energy", "energy", 100, 50, e0, 50)
        case("dealt_energy_r50", value(points, "dealt", "energy", 100, 50, ok),
             dict(pre=factor_two("energy", m_dealt * e0, 50, s), post=None if c50 is None else m_dealt * c50,
                  none=c50), need=follows and perk_ok.get("dealt", True),
             note=None if follows else "the control at this point does not follow the player's shot model")
    if g0 is not None:
        case("taken_r0", value(points, "taken", "gun", 0, 0, ok), dict(pre=m_taken * g0, none=g0),
             need=perk_ok.get("taken_target", True))
        for r, dr_ in ((100, 100), (1000, 1000)):
            c, follows = control_follows("physical", "gun", dr_, 50, g0, r)
            case(f"taken_r{r}", value(points, "taken", "gun", dr_, 50, ok),
                 dict(pre=factor_two("physical", m_taken * g0, r, s), post=None if c is None else m_taken * c,
                      none=c), need=follows and perk_ok.get("taken_target", True),
                 note=None if follows else "the control at this point does not follow the player's shot model")
        case("both_multiply_r0", value(points, "both", "gun", 0, 0, ok),
             dict(pre=m_dealt * m_taken * g0, dealt_only=m_dealt * g0, taken_only=m_taken * g0, none=g0),
             need=perk_ok.get("taken_target", True) and perk_ok.get("dealt", True))
        z = next((p for p in points if p["case"] == "zero"), None)
        zobs = None
        if z and z.get("setv_ok"):
            hit = [sh for sh in z["_shots"] if sh["from_player"] == 1]
            zobs = max((sh["loss"] for sh in hit), default=None) if len(hit) >= MIN_SHOT_HITS else None
        case("set_zero_with_multiply_r0", zobs, dict(pre=0.0, target_ignored=m_dealt * g0),
             need=perk_ok.get("zero_target", True),
             note="both orders give 0: the order of the two sides is not separated here")
    fighter = ex.get("actor_taken_r0") or {}
    zero = ex.get("actor_r0") or {}
    d_actor = zero["d"] if zero.get("d_count", 0) >= MIN_ACTOR else None
    obs = fighter.get("d") if fighter.get("d_count", 0) >= MIN_ACTOR else None
    if d_actor is not None:
        case("actor_on_actor_taken_r0", obs, dict(pre=m_taken * d_actor, none=d_actor),
             need=perk_ok.get("taken_fighter", True))
    judged = [c for c in cases if c.get("judged")]
    bad = [c for c in judged if "pre" not in c["fits"]]
    return dict(verdict=verdict(len(judged), bad, MIN_PERKS), judged=len(judged), cases=cases)


BIT_LAND = 0.5   # version 5: a base without the bit lands when at least this share of its shots lowered its health


def rule_bit(points):
    """Version 5, `damage_acbs_bit29_no_shot_hit_v1` (docs/cf14-preregistration.md, Version 5): each base of the bit
    block, its shots answered (every shot read) or left out. A base with the bit agrees when none of its shots lowered
    its health and the counter wrote no hit on it from the player, and disagrees otherwise; a base without it lands
    when at least BIT_LAND of its shots lowered its health. Judged only when the positive control landed at least
    BIT_POSITIVE_MIN times and the pair's base without the bit landed; confirmed when every base with the bit agrees,
    at least three answered, and every base without it landed (three); refuted when a base with the bit disagrees."""
    rows = []
    for p in points:
        if p["case"] != "bit":
            continue
        answered = p["shots"] == p["asked"]
        hit_shots = sum(1 for sh in p["_shots"] if sh["loss"] > ABS_TOL)
        player_events = sum(sh["from_player"] for sh in p["_shots"])
        rows.append(dict(role=p["role"], kind=p["kind"], bit=p["bit"], shots=p["shots"], asked=p["asked"],
                         answered=answered, lowered=hit_shots, player_hit_events=player_events,
                         losses=p["losses"]))
    by = {r["role"]: r for r in rows}
    pos = [r for r in rows if r["kind"] == "positive"]
    pair = [r for r in rows if r["kind"] == "without"][:1]
    out = dict(cases=rows, positive_min=D.BIT_POSITIVE_MIN)
    if not pos or not pos[0]["answered"] or pos[0]["lowered"] < D.BIT_POSITIVE_MIN:
        return dict(out, verdict="inconclusive", reason="the positive control did not land")
    if not pair or not pair[0]["answered"] or pair[0]["lowered"] < BIT_LAND * pair[0]["asked"]:
        return dict(out, verdict="inconclusive", reason="the pair's base without the bit did not land")
    with_bit = [r for r in rows if r["kind"] == "with" and r["answered"]]
    without = [r for r in rows if r["kind"] == "without" and r["answered"]]
    bad = [r["role"] for r in with_bit if r["lowered"] or r["player_hit_events"]]
    landed = [r for r in without if r["lowered"] >= BIT_LAND * r["asked"]]
    out.update(judged_with=len(with_bit), disagree=bad, landed_without=len(landed), answered_without=len(without))
    if bad:
        return dict(out, verdict="refuted")
    if len(with_bit) >= 3 and len(landed) == len(without) >= 3:
        return dict(out, verdict="confirmed")
    return dict(out, verdict="inconclusive", reason="fewer than three answered bases of an arm, or a base without "
                "the bit that did not land")


def containers(found, reads):
    """Version 4: each weapon container's inventory entries before and after the console emptied it (None: the
    probe found no reference by the base and position)."""
    out = {}
    for r in reads:
        if r["question"] == "container":
            w = _line(found, r["tag"], "inventory")
            n = dm1._int(w[3]) if w and len(w) >= 4 else None
            out.setdefault(str(r["ref"]), {})[r["phase"]] = n
    emptied = [v for v in out.values() if v.get("after") == 0]
    return dict(read=out, emptied_read_back=len(emptied), containers=len(out))


def faced(found, reads):
    """Version 3: the player's angles read after each turn to +y (x and z expected 0)."""
    out = []
    for r in reads:
        if r["question"] == "where" and r.get("phase") == "faced":
            w = _line(found, r["tag"], "player")
            out.append([_num(w[3]), _num(w[5])] if w and len(w) >= 6 else None)
    return dict(n=len(out), at_zero=sum(1 for a in out if a and None not in a and abs(a[0]) <= 1 and
                                        min(abs(a[1]), abs(a[1] - 360)) <= 1))


def hasperk_reads(found, reads):
    """Whether each perk was held when asked: dealt (the player, after its addition), taken_fighter, taken_target
    and zero_target (the placed actors)."""
    out, n = {}, Counter()
    for r in reads:
        if r["question"] != "hasperk" or not r["expect"]:
            continue
        w = _line(found, r["tag"], "ask")
        held = bool(w and len(w) >= 2 and w[1] == "1")
        if r["slot"] == 0:
            key = "dealt"
        else:
            n[r["perk"]] += 1
            key = {"taken": ("taken_fighter", "taken_target")[min(n["taken"] - 1, 1)], "zero": "zero_target"}[r["perk"]]
        out[key] = out.get(key, True) and held
    return out


# ------------------------------------------------------------------------------------------------------- the run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) and hit counter (papyrus/osp_hits.psc); predictions "
                  "and decision criteria in docs/cf14-preregistration.md", part=e["part"],
                  design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf14.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads, inputs = e["reads"], e["inputs"]
    evs, bad = dm1.events(found)
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               events=dict(Counter(x["kind"] for x in evs)), malformed_events=bad)
    s = inputs["settings"]
    by_tag = {r["tag"]: r for r in reads}
    exposures = [exposure(r, found, evs, inputs["melee"]["id"]) for r in reads if r["question"] == "watch"]
    ex = by_case(exposures)
    points = []
    for r in reads:
        if r["question"] == "shots":
            p = shot_point(r, found, evs)
            if r["case"] == "bit":
                p.update(role=r["role"], kind=r["kind"], bit=r["bit"])
            p["_setv_tags"] = list(r.get("setv", []))
            p["setv_ok"] = setv_ok(p, by_tag) if p["_setv_tags"] else False
            points.append(p)
    bit_points = [p for p in points if p["case"] == "bit"]
    points = [p for p in points if p["case"] != "bit"]     # version 5: the bit block judges its own rule only
    hasperk = hasperk_reads(found, reads)
    armed = any(r["question"] == "arm" and _line(found, r["tag"], "hitsarm") == ["1"] for r in reads)
    held = holders(data.decode("latin-1"))
    rows = deaths(found, reads, evs, points, held)
    sw = sweep(found, reads, held)
    kept, earlier = dead_reads(rows, evs, held, sw)
    judge = dict(outside=lambda: rule_outside(ex, s), bounds=lambda: rule_bounds(ex, s),
                 health=lambda: rule_health(exposures), events=lambda: rule_events(points, exposures, armed),
                 death=lambda: rule_death(rows), armour=lambda: rule_armour(points, inputs),
                 perks=lambda: rule_perks(points, ex, s, inputs, hasperk), dead=lambda: rule_dead(kept),
                 lying=lambda: rule_lying(rows, kept, found, reads), others=lambda: rule_others(found, reads, inputs),
                 bit=lambda: rule_bit(bit_points))
    # version 4 judges only JUDGED; the rules version 3's run settled are named in the report (D.SETTLED). A run
    # of an earlier version is read as its own version judged it (every rule)
    v4 = e["design_version"] >= 4
    keys = [k for k in D.JUDGED if k != "bit" or e["design_version"] >= 5] if v4 else [k for k in D.RULES if k != "bit"]
    V = {D.RULES[k]: judge[k]() for k in keys}
    player_died = any(x["kind"] in ("dying", "death") and x["slot"] == 0 for x in evs)
    if player_died:   # out of scope: the run is not judged (docs/cf14-preregistration.md, The run)
        V = {k: dict(verdict="inconclusive", reason="the player died: the run is not judged", read=v)
             for k, v in V.items()}
    armour_read = None
    for r in reads:
        if r["question"] == "armour_read":
            w = dm1.watch_lines(found.get(r["tag"], []))
            armour_read = w and dict(dr=w["resist"].get("dr"), er=w["resist"].get("er"))
    fights = []
    for r in reads:
        if r["question"] == "fight":
            w = _line(found, r["tag"], "fight")
            fights.append(dict(target=r["target"], answered=bool(w) and w != ["none"],
                               distance=_num(w[1]) if w and len(w) == 5 else None,
                               in_combat=dm1._int(w[2]) if w and len(w) == 5 else None,
                               combat_target=dm1._int(w[3]) if w and len(w) == 5 else None))
    guards = [x for x in evs if x["kind"] == "guard"]
    result.update(verdicts=V, reported=dict(
        exposures=[{k: v for k, v in x.items() if k != "matched" and not k.startswith("_")} for x in exposures],
        cases={k: {kk: vv for kk, vv in v.items() if not kk.startswith("_")} for k, v in ex.items()},
        victim_hits_on_attacker=sum(x.get("victim_hits_on_attacker", 0) for x in exposures),
        settled=left_out_read(kept), faced=faced(found, reads),
        shot_points=[{k: v for k, v in p.items() if not k.startswith("_")} for p in points],
        deaths=rows, sweep=sw, dead_slots=sorted({x["slot"] for x in kept}),
        dead_slots_earlier_holder=earlier, hasperk=hasperk,
        **(dict(containers=containers(found, reads), settled_rules=D.SETTLED) if v4 else {}),
        armour_read=armour_read, fights=fights,
        guard=dict(n=len(guards), disarmed=sum(g["disarmed"] for g in guards)),
        player_died=player_died,
        dropped=D.DROPPED))
    write_json(run / "analysis-cf14.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf14.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF14 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; events "
          f"{p.get('events')}; player died {(a.get('reported') or {}).get('player_died')}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
