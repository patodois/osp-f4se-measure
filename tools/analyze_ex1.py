#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""EX1 analysis (docs/ex1.md): the probe's log of one part against the readings and decision rules fixed in the
protocols (docs/ex1-b1.md, -b2, -b3, -b6) before any run.

    python3 tools/analyze_ex1.py RUN
    python3 tools/analyze_ex1.py --across OUT.json RUN [RUN...]

The first form writes RUN/analysis-ex1.json (one part). The second combines runs of the same design: the B6S
samples across loads (both B6 rules are judged only there) and the agreement of repeated parts (B2R, B3R, B1T with
B1U). Every outcome is `supports`, `contradicts` or `open`, at best `observed` on the platform that ran it; records
appear by their roles in the private input, never by form ID or name. Standard library only.
"""
from collections import Counter, defaultdict
import hashlib
import json
import math
import re
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, inventory_words, probe_lines
from experiment_core import write_json
import ex1_design as D


def _outcome(n, minimum, wrong, alternative=None):
    """contradicts when an alternative explains at least two judged cases and more than the rule does, or (when no
    alternative is named) when any judged case disagrees; supports when none disagrees and enough were judged. A
    rule with a named alternative that explains no case stays open (design 2 code read that as no alternative)."""
    if alternative is not None:
        return "contradicts" if alternative >= 2 and alternative > n - wrong else "supports" if not wrong and n >= minimum else "open"
    return "contradicts" if wrong else "supports" if n >= minimum else "open"


def _nums(words, n):
    if len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


def line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def ref_words(words):
    """dict of a `ref` line, None when unanswered or not a reference."""
    if not words or words == ["0"] or len(words) != 8:
        return None
    v = _nums(words, 8)
    return None if v is None else dict(form=int(v[0]), base=int(v[1]), cell=int(v[2]), disabled=int(v[3]),
                                       loaded=int(v[4]), pos=v[5:8])


def inventory(words):
    """(actor, weight, value, [(form, count[, equipped])]) of an `inventory` line, or None."""
    if not words or words == ["none"] or len(words) < 4 or words[0] not in ("0", "1"):
        return None
    head = _nums(words[1:3], 2)
    items = inventory_words(words[3:], words[0] == "1")
    return None if head is None or items is None else (int(words[0]), head[0], head[1], items)


def weight_agrees(read, predicted):
    return abs(read - predicted) <= D.WEIGHT_ABS + D.WEIGHT_REL * abs(predicted)


# ---------------------------------------------------------------------------------------------------- B3R

def part_b3(found, reads, inputs):
    flags, pos, xesp, globs = [], [], {}, []
    for r in reads:
        q = r.get("question")
        if q in ("flag", "parent", "child"):
            w = ref_words(line(found, r, "ref"))
            if w is None or w["form"] != r.get("expect_ref"):
                continue
            if r.get("pos"):
                pos.append(max(abs(a - b) for a, b in zip(w["pos"], r["pos"])) <= D.POS_TOL)
            if q == "flag":
                flags.append((r["flag"], w["disabled"]))
            else:
                xesp.setdefault(r["role"], {})[q] = (r, w)
        elif q == "global":
            v = _nums(line(found, r, "global") or [], 1)
            if v is not None:
                ok = abs(v[0] - r["fltv"]) <= D.GLOBAL_ABS + D.GLOBAL_REL * abs(r["fltv"])
                globs.append((r["constant"], ok, r["role"]))
    out = {}
    wrong = sum(1 for f, d in flags if f != d)
    classes_ok = min(sum(1 for f, _ in flags if f == 1), sum(1 for f, _ in flags if f == 0)) >= D.MIN["flag_class"]
    out["vm_host_is_disabled_flag_v1"] = dict(judged=len(flags), disagree=wrong,
        outcome=_outcome(len(flags) if classes_ok else 0, D.MIN["flags"], wrong))
    n, bad = len(pos), sum(1 for ok in pos if not ok)
    for rule in ("world_placed_position_v1", "world_position_natives_v1"):
        out[rule] = dict(judged=n, disagree=bad, outcome=_outcome(n, D.MIN["positions"], bad))
    rows = []
    for role, d in sorted(xesp.items()):
        if "parent" in d and "child" in d:
            r, child = d["child"]
            parent = d["parent"][1]
            rows.append(dict(read=child["disabled"], chain=parent["disabled"] ^ r["opposite"],
                             initial=r["parent_flag"] ^ r["opposite"], own=r["own_flag"], opposite=r["opposite"]))
    sep = [x for x in rows if x["initial"] != x["own"]]
    opp = [x for x in rows if x["opposite"]]
    w_chain = sum(1 for x in rows if x["read"] != x["chain"])
    enough = len(rows) if len(sep) >= D.MIN["xesp_separating"] else 0
    for rule in ("vm_host_is_disabled_chain_v1", "xesp_child_follows_parent_v1"):
        out[rule] = dict(judged=len(rows), separating=len(sep), disagree=w_chain, outcome=_outcome(enough, D.MIN["xesp"], w_chain))
    w_init = sum(1 for x in rows if x["read"] != x["initial"])
    out["xesp_initial_state_chain_v1"] = dict(judged=len(rows), disagree=w_init, outcome=_outcome(enough, D.MIN["xesp"], w_init))
    w_opp = sum(1 for x in opp if x["read"] != x["chain"])
    out["xesp_flag_bit0_opposite_v1"] = dict(judged=len(opp), disagree=w_opp, outcome=_outcome(len(opp), D.MIN["xesp_opposite"], w_opp))
    own = sum(1 for x in sep if x["read"] == x["own"])
    out["xesp_child_own_flag_ignored_v1"] = dict(judged=len(sep), follows_own_flag=own,
        outcome=_outcome(len(sep), D.MIN["xesp_separating"], own, alternative=own))
    const_bad = [g for g in globs if g[0] and not g[1]]
    var_bad = [g for g in globs if not g[0] and not g[1]]
    n_var = sum(1 for g in globs if not g[0])
    oc = "contradicts" if const_bad or (n_var and len(var_bad) * 2 > n_var) else "supports" if not var_bad and len(globs) >= D.MIN["globals"] else "open"
    out["vm_host_global_fltv_v1"] = dict(judged=len(globs), constant_disagree=len(const_bad), other_disagree=len(var_bad),
                                         disagreeing_roles=sorted(g[2] for g in const_bad + var_bad), outcome=oc)
    return out


# ---------------------------------------------------------------------------------------------------- B2R

def carried(inv, weights):
    """The read weight against the sum over the listed items, or None when an item's weight is not in the table."""
    total = 0.0
    for item in inv[3]:
        w = weights.get(str(item[0] & 0xFFFFFF)) if item[0] >> 24 == 0 else None
        if w is None:
            return None
        total += item[1] * w
    return weight_agrees(inv[1], total)


def _value_reads(found, reads, question):
    """{role: {av: (value, base, listed, attribute, flag, level)}} of the answered Values reads of one question."""
    out = defaultdict(dict)
    for r in reads:
        if r.get("question") == question:
            v = _nums(line(found, r, "values") or [], 3)
            if v is not None:
                out[r["role"]][r["av"]] = (v[0], v[1], r["listed"], r["attribute"], r["flag"], r["level"])
    return out


def value_hypotheses(per, ap_minimum):
    """Protocol B2X's value rules over {role: {av: read}} (shared by B2X and B2L). Bases are compared within 1e-3."""
    eq = lambda a, b: abs(a - b) <= 1e-3
    out = {}
    at = [(base, listed) for avs in per.values() for av, (val, base, listed, attr, flag, lv) in avs.items() if attr and flag]
    plus4 = sum(1 for base, listed in at if eq(base, listed + 4))
    plain = sum(1 for base, listed in at if eq(base, listed))
    out["av_npc_attributes_plus_four_v1"] = dict(judged=len(at), plus_four=plus4, listed_only=plain,
        neither=len(at) - plus4 - plain, outcome=_outcome(len(at), D.MIN["b2x_attributes"], len(at) - plus4, alternative=plain))
    cl = [(base, listed) for avs in per.values() for av, (val, base, listed, attr, flag, lv) in avs.items() if attr and not flag]
    cands = dict(floor_one=lambda l: max(l, 1.0), listed=lambda l: l, plus_one=lambda l: l + 1, plus_four=lambda l: l + 4)
    counts = {k: sum(1 for base, listed in cl if eq(base, f(listed))) for k, f in cands.items()}
    alt = max((counts[k] for k in cands if k != "floor_one"), default=0)
    out["hyp_attr_flag_clear_floor_one"] = dict(judged=len(cl), **{"agree_" + k: n for k, n in counts.items()},
        outcome=_outcome(len(cl), D.MIN["b2x_clear_attributes"], len(cl) - counts["floor_one"], alternative=alt))
    ap = []
    for role, avs in per.items():
        if D.ACTION_POINTS in avs and D.AGILITY in avs:
            base, listed, agility = avs[D.ACTION_POINTS][1], avs[D.ACTION_POINTS][2], avs[D.AGILITY][1]
            ap.append(eq(base, listed + 60 + 10 * agility))
    out["hyp_action_points_agility"] = dict(judged=len(ap), disagree=ap.count(False),
        outcome=_outcome(len(ap), ap_minimum, ap.count(False)))
    hc = [eq(avs[D.HEALTH_AV][1], avs[D.HEALTH_AV][2]) for avs in per.values() if D.HEALTH_AV in avs and not avs[D.HEALTH_AV][4]]
    out["hyp_health_flag_clear_listed"] = dict(judged=len(hc), disagree=hc.count(False), outcome=_outcome(len(hc), 1, hc.count(False)))
    groups = defaultdict(list)
    for avs in per.values():
        if D.HEALTH_AV in avs and avs[D.HEALTH_AV][4] and D.ENDURANCE in avs:
            h = avs[D.HEALTH_AV]
            groups[(h[5], avs[D.ENDURANCE][1])].append(round(h[1] - h[2], 3))
    multi = {k: v for k, v in groups.items() if len(v) >= 2}
    bad = sum(1 for v in multi.values() if len(set(v)) > 1)
    out["hyp_health_same_level_endurance"] = dict(groups=len(groups), compared=len(multi), differing=bad,
        differences=[dict(level=k[0], endurance=k[1], minus_listed=v) for k, v in sorted(groups.items())],
        outcome="contradicts" if bad else "supports" if multi else "open")
    return out


def collection_read(found, read):
    """(running, count, [member forms], end count, complete) of an AliasCollection answer, or a state string."""
    rows = found.get(read["tag"], [])
    head = [w for k, w in rows if k == "collection"]
    if not head:
        return "no answer"
    w = head[0]
    if w == ["none"]:
        return "no quest"
    if len(w) != 3 or w[0] not in ("0", "1") or not INTEGER.fullmatch(w[2]):
        return "malformed"
    count = int(w[2])
    if count == -1:
        return "not a collection alias"
    members = []
    for k, ww in rows:
        if k == "member":
            ref = ref_words(ww[1:]) if len(ww) == 9 else None
            members.append(ref["form"] if ref else None)
    end = [int(ww[0]) for k, ww in rows if k == "collectionend" and ww and INTEGER.fullmatch(ww[0])]
    end = end[0] if end else None
    complete = len(members) == min(count, 200) and end == count and None not in members
    return dict(running=w[0] == "1", count=count, members=members, end=end, complete=complete)


def part_aqc(found, reads, inputs):
    judged, agree, same_set, running, states = 0, 0, 0, 0, Counter()
    for r in reads:
        if r.get("question") != "collection":
            continue
        c = collection_read(found, r)
        if isinstance(c, str):
            states[c] += 1
            continue
        if not c["running"]:
            states["quest not running"] += 1
            continue
        running += 1
        if not c["complete"]:
            states["incomplete read"] += 1
            continue
        judged += 1
        agree += c["members"] == r["expect"]
        same_set += sorted(c["members"]) == sorted(r["expect"])
    rule = "quest_collection_alias_location_refs_v1"
    return {rule: dict(running=running, judged=judged, agree=agree, same_members=same_set,
                       other_order=same_set - agree, not_judged=dict(states),
                       outcome=_outcome(judged, D.MIN["collections"], judged - agree))}


def part_apr(found, reads, inputs):
    judged, bad, absent, worst = 0, 0, 0, 0.0
    for r in reads:
        if r.get("question") != "placed_actor":
            continue
        w = ref_words(line(found, r, "ref"))
        if w is None or w["form"] != r["expect_ref"]:
            absent += 1
            continue
        judged += 1
        d = max(abs(a - b) for a, b in zip(w["pos"], r["pos"]))
        worst = max(worst, d)
        bad += d > D.POS_TOL
    return {"world_actor_placed_position_v1": dict(judged=judged, disagree=bad, not_found=absent,
            largest_difference=round(worst, 3), outcome=_outcome(judged, D.MIN["actor_positions"], bad))}


def part_mlt(found, reads, inputs):
    """MLT and MLR: the player against each stop's marker after the console's move, and its current location."""
    stops = defaultdict(dict)
    for r in reads:
        q = r.get("question")
        if q == "m_player":
            stops[r["role"]][r["at"]] = ref_words(line(found, r, "ref"))
        elif q == "m_target":
            stops[r["role"]]["target"] = (r, ref_words(line(found, r, "ref")))
        elif q == "m_location":
            stops[r["role"]]["location"] = (r, line(found, r, "ask"))
    judged, agree, z_only, wrong, off, absent, held, worst_z = 0, 0, 0, 0, 0, 0, 0, 0.0
    for s in stops.values():
        r, t = s.get("target", (None, None))
        p = s.get("first")
        if r is None or t is None or t["form"] != r["expect_ref"] or p is None:
            absent += 1
            continue
        if max(abs(a - b) for a, b in zip(t["pos"], r["pos"])) > D.POS_TOL:
            off += 1        # the marker is not at its stored position: the rule leaves the receiver open
            continue
        judged += 1
        same = p["cell"] == t["cell"] and max(abs(p["pos"][k] - t["pos"][k]) for k in (0, 1)) <= D.XY_TOL
        dz = abs(p["pos"][2] - t["pos"][2])
        worst_z = max(worst_z, dz)
        agree += same and dz <= D.Z_TOL
        z_only += same and dz > D.Z_TOL
        wrong += not same
        q = s.get("second")
        held += bool(q and q["cell"] == p["cell"] and max(abs(a - b) for a, b in zip(q["pos"], p["pos"])) <= D.XY_TOL)
    mv = dict(judged=judged, agree=agree, height_only=z_only, disagree=wrong, target_not_at_record=off, not_found=absent,
              held_at_second_read=held, largest_height_difference=round(worst_z, 3),
              outcome="contradicts" if wrong else _outcome(judged, D.MIN["mlt_targets"], z_only, alternative=z_only))
    n, bad, cell_off, unanswered = 0, 0, 0, 0
    kinds, where = Counter(), Counter()
    for s in stops.values():
        r, w = s.get("location", (None, None))
        p = s.get("first")
        if r is None or not w or len(w) != 3 or not all(INTEGER.fullmatch(x) for x in w):
            unanswered += 1
            continue
        loc = int(w[2])
        if r["xlcn"] is None:
            kinds["none" if loc == 0 else "previous" if loc == r["previous"] else "world" if loc == r["world"] else "other"] += 1
            continue
        if p is None or p["cell"] != r["cell"]:
            cell_off += 1   # the player's cell is not the marker's cell: not this rule's case
            continue
        n += 1
        bad += loc != r["xlcn"]
        where["interior" if r["interior"] else "exterior"] += loc == r["xlcn"]
    loc_rule = dict(judged=n, disagree=bad, other_cell=cell_off, unanswered=unanswered, agree_by_kind=dict(where),
                    cells_without_location=dict(kinds), outcome=_outcome(n, D.MIN["loc_cells"], bad))
    return {"world_moveto_target_v1": mv, "world_location_native_v1": loc_rule}


COND_RULES = {47: "cond_fn_47_item_count_v1", 56: "cond_fn_56_quest_running_v1", 58: "cond_fn_58_quest_stage_v1",
              59: "cond_fn_59_stage_done_v1", 72: "cond_fn_72_reference_base_v1", 14: "cond_fn_14_actor_value_v1"}


def native_value(found, r):
    """The probe's native answer of one B4C row as a number, or None."""
    fn = r["fn"]
    kind = {56: "running", 58: "stage", 59: "stagedone", 47: "holds", 72: "ref", 14: "values"}[fn]
    w = line(found, r, kind)
    if not w or w == ["none"]:
        return None
    if fn == 72:
        ref = ref_words(w)
        return None if ref is None else float(ref["base"] == r["expect_base"])
    v = _nums(w[:1], 1)
    return None if v is None else float(v[0])


def part_b4c(found, reads, inputs):
    native = defaultdict(dict)
    for r in reads:
        if r.get("question") == "native":
            native[r["role"]][r["at"]] = native_value(found, r)
    rows = defaultdict(lambda: dict(read=0, answered=0, unstable=0, judged=0, disagree=0, values=set(), prefixed=0,
                                    prefixed_disagree=0))
    for r in reads:
        if r.get("question") != "console":
            continue
        row = rows[r["fn"]]
        row["read"] += 1
        w = line(found, r, "global")
        v = _nums(w[:1], 1) if w and w != ["none"] else None
        if v is None or abs(v[0] - r["sentinel"]) < 1e-6:
            continue
        row["answered"] += 1
        n = native.get(r["role"], {})
        if n.get("before") is None or n.get("before") != n.get("after"):
            row["unstable"] += 1
            continue
        ok = abs(v[0] - n["before"]) <= 1e-3
        row["values"].add(n["before"])
        if r["prefix"]:
            row["prefixed"] += 1
            row["prefixed_disagree"] += not ok
        row["judged"] += 1
        row["disagree"] += not ok
    out = {}
    for fn, rule in COND_RULES.items():
        row = dict(rows[fn])
        row["values"] = len(row.get("values", ()))
        row["outcome"] = _outcome(row.get("judged", 0), D.MIN[f"cond_{fn}"], row.get("disagree", 0))
        out[rule] = row
    return out


def part_b2x(found, reads, inputs):
    ok = {r["role"] for r in reads if r.get("question") == "x_ref"
          and (lambda w: w is not None and w["form"] == r["expect_ref"] and not w["disabled"])(ref_words(line(found, r, "ref")))}
    per = {role: avs for role, avs in _value_reads(found, reads, "x_av").items() if role in ok}
    out = value_hypotheses(per, D.MIN["b2x_actors"])
    lv = [r for r in reads if r.get("question") == "x_level" and r["role"] in ok]
    got = [(lambda v: v and INTEGER.fullmatch(v[0]) and int(v[0]) == r["expect_level"])(line(found, r, "level")) for r in lv]
    out["level_read"] = dict(judged=len(got), disagree=got.count(False), outcome="report")
    return out


def part_b2l(found, reads, inputs):
    weights = inputs["b2r"]["weights"]
    loaded = {}
    for r in reads:
        if r.get("question") == "l_ref":
            w = ref_words(line(found, r, "ref"))
            loaded[r["role"]] = bool(w and w["form"] == r["expect_ref"] and not w["disabled"] and w["loaded"])
    per = {role: avs for role, avs in _value_reads(found, reads, "l_av").items() if loaded.get(role)}
    out = value_hypotheses(per, D.MIN["b2l_actors"])
    worn = defaultdict(list)
    for r in reads:
        if r.get("question") == "l_outfit" and loaded.get(r["role"]):
            v = line(found, r, "holds")
            if v and len(v) == 2 and all(INTEGER.fullmatch(x) for x in v):
                worn[r["role"]].append(int(v[0]) >= 1 and v[1] == "1")
    full = [role for role, xs in worn.items() if xs]
    bad = sum(1 for role in full if not all(worn[role]))
    for rule in ("inventory_outfit_worn_v1", "npc_default_outfit_worn_v1"):
        out[rule] = dict(judged=len(full), disagree=bad, outcome=_outcome(len(full), D.MIN["b2l_actors"], bad))
    cw, unjudged = [], 0
    for r in reads:
        if r.get("question") == "l_inventory" and loaded.get(r["role"]):
            inv = inventory(line(found, r, "inventory"))
            c = carried(inv, weights) if inv is not None and inv[3] else None
            if c is None:
                unjudged += 1
            else:
                cw.append(c)
    out["inventory_carried_weight_v1"] = dict(judged=len(cw), disagree=cw.count(False), unjudged=unjudged,
        outcome=_outcome(len(cw), D.MIN["b2l_carried"], cw.count(False)))
    out["loaded"] = dict(actors=len(loaded), loaded=sum(loaded.values()), outcome="report")
    return out


def part_b2(found, reads, inputs):
    s = inputs["b2r"]
    weights = s["weights"]
    actor = {a["role"]: a for a in s["actors"]}
    out, per = {}, defaultdict(lambda: defaultdict(list))
    for r in reads:
        q, role = r.get("question"), r.get("role", "player")
        if q == "player_ref":
            w = ref_words(line(found, r, "ref"))
            per[role]["base"].append(None if w is None else w["base"] == r["expect_base"])
        elif q in ("player_level", "actor_level"):
            v = line(found, r, "level")
            if v and INTEGER.fullmatch(v[0]) and r.get("expect_level") is not None:
                per[role]["level"].append(int(v[0]) == r["expect_level"])
        elif q == "av":
            v = _nums(line(found, r, "values") or [], 3)
            if v is not None:
                per[role]["attr" if r["attribute"] else "av"].append((v[1], r["listed"]))
        elif q in ("container_entry", "container_absent", "actor_entry"):
            v = line(found, r, "holds")
            if v and len(v) == 2 and INTEGER.fullmatch(v[0]):
                want = r["count"]
                if q == "actor_entry" and r["item"] in {o["id"] for o in actor[role]["outfit"]}:
                    want += 1
                per[role]["entries"].append(int(v[0]) == want)
        elif q in ("actor_outfit", "player_outfit"):
            v = line(found, r, "holds")
            if v and len(v) == 2 and all(INTEGER.fullmatch(x) for x in v):
                per[role]["outfit"].append(int(v[0]) >= 1 and v[1] == "1")
        elif q in ("player_inventory", "container_inventory", "actor_inventory"):
            inv = inventory(line(found, r, "inventory"))
            if inv is not None:
                per[role]["carried"].append(carried(inv, weights))
        elif q == "keyword":
            v = line(found, r, "ask")
            if v and len(v) == 3 and all(INTEGER.fullmatch(x) for x in v):
                per[role]["keyword"].append(int(v[1]) == r["expect"])
    roles_c = [c["role"] for c in s["containers"]]
    roles_a = list(actor)
    def complete(role, key, n):
        got = per[role][key]
        return len(got) == n and all(x is not None for x in got)
    base = per["player"]["base"]
    out["vm_player_base_object_v1"] = dict(judged=sum(1 for x in base if x is not None),
        outcome="open" if not base or base[0] is None else "supports" if base[0] else "contradicts")
    lv = [x for role in ["player"] + roles_a for x in per[role]["level"]]
    out["av_level_record_v1"] = dict(judged=len(lv), disagree=lv.count(False),
        outcome=_outcome(len(lv) - 1 if per["player"]["level"] else len(lv), D.MIN["actors"], lv.count(False)))
    av = [x for role in roles_a for x in per[role]["av"]]
    bad = sum(1 for got, listed in av if abs(got - listed) > 1e-3)
    out["av_base_records_v1"] = dict(judged=len(av), disagree=bad, outcome=_outcome(len(av), D.MIN["av_pairs"], bad))
    at = [x for role in roles_a for x in per[role]["attr"]]
    plus4 = sum(1 for got, listed in at if abs(got - listed - 4) <= 1e-3)
    plain = sum(1 for got, listed in at if abs(got - listed) <= 1e-3)
    out["av_npc_attributes_plus_four_v1"] = dict(judged=len(at), plus_four=plus4, listed_only=plain,
        outcome=_outcome(len(at), D.MIN["attributes"], len(at) - plus4, alternative=plain))
    cont = [role for role in roles_c if per[role]["entries"]]
    cont_bad = sum(1 for role in cont if not all(per[role]["entries"]))
    out["inventory_unopened_container_counts_v1"] = dict(judged=len(cont), disagree=cont_bad,
        outcome=_outcome(len(cont), D.MIN["containers"], cont_bad))
    holders = cont + [role for role in roles_a if per[role]["entries"]]
    start_bad = sum(1 for role in holders if not all(per[role]["entries"]))
    out["inventory_start_records_v1"] = dict(judged=len(holders), disagree=start_bad,
        outcome=_outcome(len(holders), D.MIN["containers"], start_bad))
    worn = [role for role in roles_a if complete(role, "outfit", len(actor[role]["outfit"]))]
    worn_bad = sum(1 for role in worn if not all(per[role]["outfit"]))
    player_worn = per["player"]["outfit"]
    for rule in ("inventory_outfit_worn_v1", "npc_default_outfit_worn_v1"):
        out[rule] = dict(judged=len(worn), disagree=worn_bad, player_items=len(player_worn),
                         player_disagree=player_worn.count(False), outcome=_outcome(len(worn), D.MIN["actors"], worn_bad))
    cw = [x for role in ["player"] + roles_c + roles_a for x in per[role]["carried"] if x is not None]
    out["inventory_carried_weight_v1"] = dict(judged=len(cw), disagree=cw.count(False),
        unjudged=sum(1 for role in ["player"] + roles_c + roles_a for x in per[role]["carried"] if x is None),
        outcome=_outcome(len(cw), 3, cw.count(False)))
    kw = [role for role in roles_a if per[role]["keyword"]]
    kw_bad = sum(1 for role in kw if not all(per[role]["keyword"]))
    out["vm_keyword_records_v1"] = dict(judged=len(kw), disagree=kw_bad, outcome=_outcome(len(kw), D.MIN["actors"], kw_bad))
    return out


# ---------------------------------------------------------------------------------------------------- B6S

def _judge(n, wrong, minimum):
    """The B3C protocol's outcome: contradicts when at least two judged cases disagree; supports when none does and
    enough were judged; open otherwise."""
    return "contradicts" if wrong >= 2 else "supports" if not wrong and n >= minimum else "open"


def part_aqr(found, reads, inputs):
    rows = defaultdict(lambda: dict(read=0, running=0, agree=0, disagree=0, read_empty=0, predicted_empty=0))
    for r in reads:
        if r.get("question") != "alias":
            continue
        rule = D.ALIAS_RULES[r["rule"]]
        row = rows[rule]
        w = line(found, r, "aliasref")
        if not w or w == ["none"] or len(w) < 3 or w[0] not in ("0", "1"):
            continue
        row["read"] += 1
        if w[2:] == ["-1"]:
            # the alias is not a reference alias (a collection): not judged (design 4b; design 3 counted it as empty)
            row["not_reference_alias"] = row.get("not_reference_alias", 0) + 1
            continue
        if w[0] != "1":
            continue
        row["running"] += 1
        ref = ref_words(w[2:]) if w[2:] != ["0"] else None
        got = ref["form"] if ref else 0
        row["read_empty"] += got == 0
        row["predicted_empty"] += r["expect_ref"] == 0
        if got == r["expect_ref"]:
            row["agree"] += 1
        else:
            row["disagree"] += 1
    out = {}
    for k, rule in D.ALIAS_RULES.items():
        row = dict(rows[rule])
        minimum = D.MIN["alias_one_row"] if k == 1 else D.MIN["alias_other"]
        row["outcome"] = _judge(row["running"], row["disagree"], minimum)
        out[rule] = row
    return out


def part_xgc(found, reads, inputs):
    sets = dict(judged=0, agree=0, disagree=0, before_is_stored=0)
    parents, toggles = {}, dict(judged=0, agree=0, disagree=0, parent_not_toggled=0)
    for r in reads:
        q = r.get("question")
        if q == "setglobal":
            v = _nums(line(found, r, "setglobal") or [], 2)
            if v is not None:
                sets["before_is_stored"] += abs(v[0] - r["fltv"]) <= D.GLOBAL_ABS + D.GLOBAL_REL * abs(r["fltv"])
        elif q == "global_after":
            v = _nums(line(found, r, "global") or [], 1)
            if v is not None:
                sets["judged"] += 1
                ok = abs(v[0] - r["new"]) <= D.GLOBAL_ABS + D.GLOBAL_REL * abs(r["new"])
                sets["agree" if ok else "disagree"] += 1
        elif q == "toggled_parent":
            w = ref_words(line(found, r, "ref"))
            parents[(r["role"], r["state"])] = None if w is None or w["form"] != r["expect_ref"] else w["disabled"]
        elif q == "toggled_child":
            w = ref_words(line(found, r, "ref"))
            p = parents.get((r["role"], r["state"]))
            if w is None or w["form"] != r["expect_ref"] or p is None:
                continue
            if p != (r["state"] == "disable"):
                toggles["parent_not_toggled"] += 1
                continue
            toggles["judged"] += 1
            toggles["agree" if w["disabled"] == (p != bool(r["opposite"])) else "disagree"] += 1
    sets["outcome"] = _judge(sets["judged"], sets["disagree"], D.MIN["global_sets"])
    toggles["outcome"] = _judge(toggles["judged"], toggles["disagree"], D.MIN["toggles"])
    return {"vm_global_runtime_value_v1": sets, "xesp_script_change_propagates_v1": toggles}


def health(found, reads):
    """The player's health reads (design 2): recorded, never judged. Counts, the lowest percentage, and how many
    reads were under full health."""
    got = []
    for r in reads:
        if r.get("question") == "health":
            v = _nums(line(found, r, "values") or [], 3)
            if v is not None:
                got.append(v[2])
    return dict(reads=sum(1 for r in reads if r.get("question") == "health"), answered=len(got),
                lowest_fraction=min(got) if got else None, under_full=sum(1 for g in got if g < 1.0))


def part_b6(found, reads, inputs):
    """Per actor of this load: answered, level, sex, inventory (the across form judges the rules)."""
    rows = defaultdict(dict)
    cell = None
    for r in reads:
        q = r.get("question")
        if q == "cell":
            v = line(found, r, "ask")
            cell = v[1] == "1" if v and len(v) == 3 else None
        elif q == "s_ref":
            w = ref_words(line(found, r, "ref"))
            rows[r["role"]]["ref"] = w is not None and w["form"] == r["expect_ref"] and not w["disabled"]
        elif q == "s_level":
            v = line(found, r, "level")
            rows[r["role"]]["level"] = int(v[0]) if v and INTEGER.fullmatch(v[0]) else None
        elif q == "s_sex":
            v = line(found, r, "ask")
            rows[r["role"]]["sex"] = int(v[1]) if v and len(v) == 2 and INTEGER.fullmatch(v[1]) else None
        elif q == "s_inventory":
            inv = inventory(line(found, r, "inventory"))
            rows[r["role"]]["items"] = None if inv is None else [list(i) for i in inv[3]]
    return dict(cell_loaded=cell, actors=dict(rows), health=health(found, reads))


def entry_matches(actor, level):
    """Indexes of the list's entries whose own level (bit 7 clear) equals the read level; when none does, the entries
    scaled by the player's level (bit 7 set), which no read level rules out (counted apart as unresolved)."""
    fixed = [k for k, e in enumerate(actor["entries"]) if not e.get("pc_mult") and e.get("npc_level") == level]
    return fixed or [k for k, e in enumerate(actor["entries"]) if e.get("pc_mult")]


def chance_trials(actor, items):
    """(lvld, present) per chance list of the actor's outfit whose leaves no other list of it shares."""
    held = {i[0] & 0xFFFFFF for i in items if i[0] >> 24 == 0 and i[1] > 0}
    lists = actor.get("chance", [])
    out = []
    for c in lists:
        others = {x for d in lists if d is not c for x in d["leaves"]}
        if not c["leaves"] or set(c["leaves"]) & others or c.get("certain", 1) == 0:
            continue
        out.append((c["lvld"], bool(held & set(c["leaves"]))))
    return out


def b6_across(samples, inputs, key="b6s"):
    acts = {a["role"]: a for a in inputs[key]["actors"]}
    loads = [s for s in samples if s.get("cell_loaded")]
    picks, nomatch, scaled, per_actor = 0, 0, 0, defaultdict(Counter)
    trials = defaultdict(list)
    for s in loads:
        for role, row in s["actors"].items():
            a = acts.get(role)
            if not a or not row.get("ref"):
                continue
            if a["entries"] and row.get("level") is not None:
                m = entry_matches(a, row["level"])
                picks += 1
                nomatch += not m
                scaled += bool(m) and all(a["entries"][k].get("pc_mult") for k in m)
                per_actor[role][tuple(m)] += 1
            if row.get("items") is not None:
                for lvld, present in chance_trials(a, row["items"]):
                    trials[lvld].append(present)
    out = {}
    n_loads = len(loads)
    oc = "contradicts" if nomatch else "supports" if picks >= D.MIN["entry_reads"] and n_loads >= D.MIN["entry_loads"] else "open"
    varies = sum(1 for c in per_actor.values() if len(c) > 1)
    out["npc_leveled_entry_seeded_pick_v1"] = dict(loads=n_loads, judged=picks, no_entry=nomatch, unresolved=scaled,
        actors=len(per_actor), actors_varying=varies,
        first_entry_only=sum(1 for c in per_actor.values() if set(c) == {(0,)}), outcome=oc)
    groups = {}
    worst = "supports"
    total = 0
    for lvld, xs in sorted(trials.items()):
        n = len(xs); total += n
        p = 1 - lvld / 100
        f = sum(xs) / n
        band = D.CHANCE_Z * math.sqrt(p * (1 - p) / n) if 0 < p < 1 else 0.0
        inside = abs(f - p) <= band
        groups[str(lvld)] = dict(trials=n, present=sum(xs), fraction=round(f, 4), expected=p, band=round(band, 4), inside=inside)
        if n >= D.MIN["chance_trials"] and not inside:
            worst = "contradicts"
        elif n < D.MIN["chance_trials"] and worst == "supports":
            worst = "open"
    out["npc_leveled_item_chance_none_seeded_v1"] = dict(loads=n_loads, judged=total, groups=groups,
        outcome=worst if total else "open")
    return out


# ---------------------------------------------------------------------------------------------------- B1T, B1U

def _agrees(value, z):
    return any(abs(z - v) <= D.Z_TOL for v in (value if isinstance(value, tuple) else (value,)))


def _sep(c, key, alts):
    k = c[key]
    return all(min(abs(k - v) for v in (c[a] if isinstance(c[a], tuple) else (c[a],))) >= D.Z_SEP for a in alts)


LAND_RULES = (
    ("land_vhgt_units_8_v1", "vertex", "swne", ("units4", "units16")),
    ("land_vhgt_row_accumulation_v1", "vertex", "swne", ("colfirst", "stream")),
    ("land_grid_origin_southwest_v1", "vertex", "swne", ("north", "east")),
    ("land_grid_spacing_128_v1", "vertex", "swne", ("spacing124",)),
    ("land_quad_diagonal_sw_ne_v1", "quad", "swne", ("nwse",)),
    ("land_quad_diagonal_nw_se_v1", "quad", "nwse", ("swne",)),
)


def land_points(found, reads, inputs):
    cells = {c["role"]: c for c in inputs["b1t"]["cells"]}
    pts, borders = [], []
    for r in reads:
        q = r.get("question")
        if q == "land":
            w = line(found, r, "player")
            v = _nums(w or [], 3) if w and len(w) == 7 else None
            if v is None or abs(v[0] - r["x"]) > D.XY_TOL or abs(v[1] - r["y"]) > D.XY_TOL:
                continue
            if r["kind"] != "border":
                pts.append(dict(role=r["role"], kind=r["kind"], z=v[2], c=D.land_candidates(cells[r["cell"]], r["x"], r["y"])))
            else:
                borders.append(dict(role=r["role"], placed=True))
        elif q == "border":
            v = line(found, r, "ask")
            if v and len(v) == 3 and borders and borders[-1]["role"] == r["role"]:
                borders[-1]["inside_read"] = v[1] == "1"
    return pts, borders


def part_b1(found, reads, inputs):
    pts, borders = land_points(found, reads, inputs)
    out = {}
    for rule, kind, key, alts in LAND_RULES:
        judged = [p for p in pts if p["kind"] == kind and _sep(p["c"], key, alts)]
        ok = sum(1 for p in judged if _agrees(p["c"][key], p["z"]))
        alt = sum(1 for p in judged if not _agrees(p["c"][key], p["z"]) and any(_agrees(p["c"][a], p["z"]) for a in alts))
        # protocol B1: contradicts only through an alternative (at least 2, more than agree); a point that agrees
        # with no candidate leaves the rule open, never contradicted (design 1 and 2 code sent it to the rule
        # without alternatives, a mismatch with the protocol fixed in design 3)
        oc = ("contradicts" if alt >= 2 and alt > ok else "supports" if ok == len(judged) and len(judged) >= D.MIN["land_points"]
              else "open")
        out[rule] = dict(judged=len(judged), agree=ok, alternative=alt, neither=len(judged) - ok - alt, outcome=oc)
    ground = [p for p in pts if min(p["c"]["swne"], p["c"]["nwse"]) - D.Z_TOL <= p["z"] <= max(p["c"]["swne"], p["c"]["nwse"]) + D.Z_TOL]
    far = [p for p in pts if p["z"] > max(p["c"]["swne"], p["c"]["nwse"]) + 32 or p["z"] < min(p["c"]["swne"], p["c"]["nwse"]) - 64]
    out["play_cast_settles_on_ground_v1"] = dict(judged=len(pts), on_ground=len(ground), outside_band=len(far),
        outcome="contradicts" if len(far) >= 2 else "supports" if len(ground) == len(pts) and len(pts) >= D.MIN["land_quads"] else "open")
    b = [x for x in borders if "inside_read" in x]
    bad = sum(1 for x in b if not x["inside_read"])
    out["world_cell_natives_v1"] = dict(judged=len(b), disagree=bad, outcome=_outcome(len(b), D.MIN["borders"], bad))
    return out


# ---------------------------------------------------------------------------------------------------- entry points

LOAD_COMMAND = re.compile(r"(coc |player\.moveto )", re.IGNORECASE)
CALL_TAG = re.compile(r'cgf "osp_probe\.[A-Za-z]+" "[^"]*" "([a-z][a-z0-9]*)"')


def load_reads(steps, reads, found):
    """Each load (a cell load or a move of the player, in step order) with the probe reads planned after it, up to the
    next load, and how many answered. A load is lost when reads follow it and none answers, there or after it, to the
    end of the run: the console went out of step at the load (Linux's B6M, design 5: loads of 31 to 36 s against the
    30-second wait lost every read; the run still ended well). A run with a lost load is not OK."""
    after, loads = {}, []
    for st in steps:
        for c in st.get("commands", []):
            if LOAD_COMMAND.match(c):
                loads.append(dict(reads=0, answered=0))
            m = CALL_TAG.match(c)
            if m and loads:
                after[m.group(1)] = len(loads) - 1
    for r in reads:
        k = after.get(r["tag"])
        if k is not None:
            loads[k]["reads"] += 1
            loads[k]["answered"] += bool(found.get(r["tag"]))
    lost = next((k for k in range(len(loads)) if sum(x["reads"] for x in loads[k:]) and
                 not sum(x["answered"] for x in loads[k:])), None)
    return dict(count=len(loads), without_answer=sum(1 for x in loads if x["reads"] and not x["answered"]),
                lost_from=None if lost is None else lost + 1, ok=lost is None,
                per_load=[[x["answered"], x["reads"]] for x in loads])


def part_qsr(found, reads, inputs):
    """QSR: Running of quests with DNAM bit 0 (the rule: started at a new game's start) and without (reported: the save
    is two minutes into a new game, so a script may have started or stopped any quest since)."""
    judged, running, unanswered, controls, controls_running = 0, 0, 0, 0, 0
    for r in reads:
        if r.get("question") != "q_running":
            continue
        w = line(found, r, "running")
        if not w or w[0] not in ("0", "1"):
            unanswered += 1
            continue
        if r["flagged"]:
            judged += 1; running += w[0] == "1"
        else:
            controls += 1; controls_running += w[0] == "1"
    outcome = "supports" if judged >= D.MIN["start_quests"] and running == judged else "open"
    return {"quest_start_game_enabled_v1": dict(judged=judged, running=running, not_running=judged - running,
            unanswered=unanswered, controls=controls, controls_running=controls_running, outcome=outcome,
            note="never contradicts here: a flagged quest not running two minutes in may have been stopped by a script")}


def part_sas(found, reads, inputs):
    """SAS (design 12). Alive at the start: DeadRef of placed actors without header flag 0x200 read at the save's place
    (two minutes into a new game); a disabled one is not judged; those with the flag are reported. Persistent
    references: after B1's first cell is loaded, each enabled persistent reference whose stored square lies within the
    window (half-width N=2 at uGridsToLoad=5) of the player's read square is judged (agrees when read 3D loaded and
    enabled); an initially disabled one there agrees when read disabled and not 3D loaded; those 3 to 4 squares away
    are reported."""
    alive = dict(judged=0, dead=0, disabled=0, unanswered=0, flagged=0, flagged_dead=0, flagged_unanswered=0)
    for r in reads:
        if r.get("question") != "s_dead":
            continue
        w = line(found, r, "deadref")
        v = _nums(w[:3], 3) if w and w != ["none"] else None
        if v is None:
            alive["flagged_unanswered" if r["dead_flag"] else "unanswered"] += 1
            continue
        if r["dead_flag"]:
            alive["flagged"] += 1; alive["flagged_dead"] += v[0] == 1
        elif v[1] == 1:
            alive["disabled"] += 1
        else:
            alive["judged"] += 1; alive["dead"] += v[0] == 1
    alive["outcome"] = _outcome(alive["judged"], D.MIN["start_alive"], alive["dead"])
    alive["note"] = "a judged actor read dead contradicts; a script may have killed it in the save's first two minutes (check its record before reading it so)"
    player = None
    for r in reads:
        if r.get("question") == "s_player" and r.get("at") == "loaded":
            w = ref_words(line(found, r, "ref"))
            player = [math.floor(w["pos"][0] / D.SQUARE), math.floor(w["pos"][1] / D.SQUARE)] if w else None
    pers = dict(player_square=player, judged=0, wrong=0, unanswered=0, disabled_judged=0, disabled_wrong=0,
                ring=0, ring_loaded=0, outside_by_read=0)
    for r in reads:
        if r.get("question") != "s_pers":
            continue
        w = ref_words(line(found, r, "ref"))
        if w is None or w["form"] != r["expect_ref"] or player is None:
            pers["unanswered"] += 1
            continue
        d = max(abs(r["square"][0] - player[0]), abs(r["square"][1] - player[1]))
        if r["kind"] == "ring" or d > 2:
            if d <= 2:
                pers["outside_by_read"] += 1
            pers["ring"] += 1; pers["ring_loaded"] += w["loaded"] == 1
            continue
        if r["disabled"]:
            pers["disabled_judged"] += 1; pers["disabled_wrong"] += not (w["disabled"] == 1 and w["loaded"] == 0)
        else:
            pers["judged"] += 1; pers["wrong"] += not (w["disabled"] == 0 and w["loaded"] == 1)
    pers["outcome"] = _outcome(pers["judged"], D.MIN["start_persistent_in"], pers["wrong"] + pers["disabled_wrong"])
    pers["note"] = "the initially disabled half needs more cases than the window holds; supports covers the enabled half"
    return {"damage_alive_at_start_v1": alive, "world_persistent_refs_drawn_in_square_v1": pers}


def part_lvl(found, reads, inputs):
    """LVL (design 14). Each Draws call's valid draws (IT1's parser) against the engine's reading of the list at the
    level the call read: the outcomes it can give (IT1's evaluator under its H0, the rule as written). A case agrees
    when every draw is one of them; the rule does not say how a choice is made, so the frequencies are reported (IT1's
    goodness test against an even choice), never judged. supports when every judged case agrees, at least LVL's
    minimum of cases were judged with at least its minimum of draws each; contradicts when any judged case holds a
    draw outside; otherwise open."""
    import analyze_it1 as I
    s = inputs["lvl"]
    roles, cases = I.form_roles(s), {c["role"]: c for c in s["cases"]}
    rows, judged, wrong = [], 0, 0
    for r in reads:
        if r.get("question") != "draws":
            continue
        ser = I.draw_series(found.get(r["tag"], []), roles)
        row = dict(case=r["case"], phase=r["phase"], planned=r["draws"], valid=len(ser["draws"]), invalid=ser["invalid"],
                   left_not_empty=ser["left_not_empty"], unknown_forms=ser["unknown_forms"])
        if not ser["start"] or len(ser["draws"]) < D.MIN["lvl_draws"] or (ser["end"] and ser["end"]["level"] != ser["start"]["level"]):
            row["judged"] = False
            rows.append(row)
            continue
        level = ser["start"]["level"]
        dist = I.Evaluator(s, {}, level).give(cases[r["case"]]["list"], cases[r["case"]]["count"])
        support = {o for o, p in dist.items() if p}
        observed = Counter(ser["draws"])
        outside = sum(n for o, n in observed.items() if o not in support)
        ok, p, _ = I.goodness(observed, dist)
        row.update(judged=True, level=level, outcomes_possible=len(support), outcomes_seen=len(observed), outside=outside,
                   agrees=outside == 0, even_choice_consistent=ok)
        judged += 1; wrong += outside > 0
        rows.append(row)
    return {"inventory_leveled_list_v1": dict(judged=judged, wrong=wrong, cases=rows,
                                              outcome=_outcome(judged, D.MIN["lvl_cases"], wrong))}


def part_efs(found, reads, inputs):
    """EFS (design 16): each row's HasMagicEffect, read back from the scratch global, against the engine's start state
    (1 for an effect of a start spell's entry without conditions, 0 for a control in none of the actor's start
    spells). A row is judged when the global no longer holds the sentinel and, for an actor's row, the player's read
    after its cell's load names that cell (design 17). supports when every judged row agrees and at least the minimum
    of each kind was judged; contradicts when any disagrees; otherwise open."""
    out = dict(judged=0, wrong=0, unanswered=0, not_in_cell=0, has_judged=0, controls_judged=0, wrong_rows=[], at={})
    landed = set()
    for r in reads:
        if r.get("question") == "efs_player" and r.get("cell") is not None:
            ref = ref_words(line(found, r, "ref"))
            if ref is not None and ref["cell"] == r["cell"]:
                landed.add(r["cell"])
    for r in reads:
        if r.get("question") != "efs":
            continue
        if r["at"] == "cell" and r.get("cell") not in landed:
            out["not_in_cell"] += 1
            continue
        w = line(found, r, "global")
        v = _nums(w[:1], 1) if w and w != ["none"] else None
        if v is None or abs(v[0] - r["sentinel"]) < 1e-6:
            out["unanswered"] += 1
            continue
        out["judged"] += 1
        out["has_judged" if r["expect"] else "controls_judged"] += 1
        a = out["at"].setdefault(r["at"], dict(judged=0, wrong=0)); a["judged"] += 1
        if round(v[0]) != r["expect"]:
            out["wrong"] += 1; a["wrong"] += 1
            out["wrong_rows"].append(dict(role=r["role"], expect=r["expect"], read=v[0], at=r["at"]))
    enough = out["has_judged"] >= D.MIN["efs_has"] and out["controls_judged"] >= D.MIN["efs_controls"]
    out["outcome"] = "contradicts" if out["wrong"] else "supports" if enough else "open"
    return {"effect_start_effects_v1": out}


def _am_rule(verdict):
    return {"confirmed": "supports", "corrected": "contradicts", "unexplained": "contradicts"}.get(verdict, "open")


def part_amd(found, reads, inputs):
    """AMD (design 15): AM2's decision rules (docs/am2.md, tools/analyze_am2.py, unchanged) on its draws.
    - inventory_weapon_ammo_use_all_untemplated_v1 (the rule leaves the ammunition open; AM2 asks the cause): AM2's
      claim on direct_7's cause, its verdict and cause reported as the reading (decided, unexplained or inconclusive),
      with its claim that untemplated use-all weapons bring none.
    - inventory_weapon_ammo_two_draws_v1: the single-weapon list of count 1 and flags 0, expected `k=2`: supports when
      confirmed, contradicts when corrected or unexplained, otherwise open; AM2's whole list-count claim reported.
    - inventory_leveled_max_count_first_forms_v1: AM2's `first_forms` claim over its ten lists: supports when
      confirmed, contradicts when corrected or unexplained, otherwise open."""
    import analyze_am2 as M
    s = inputs["am2"]
    rows = M.ammo_rows(found, [r for r in reads if r.get("question") == "ammo"], s)
    claims = M.ammo_claims(rows)
    lists = M.list_rows(found, [r for r in reads if r.get("question") == "lvlm"], s)
    lclaims = M.list_claims(lists)
    cause = claims["direct_7's cause (templated use-all against untemplated flags 3)"]
    none = claims["untemplated use-all weapons bring none (AM1's seventh again)"]
    two = next((r for r in rows if r["group"] == "list_count" and r["count"] == 1), None)
    slim = lambda r: {k: v for k, v in r.items() if k not in ("models", "variants", "tag")}
    return {
        "inventory_weapon_ammo_use_all_untemplated_v1": dict(
            outcome=cause["verdict"], cause=cause.get("cause"), untemplated_use_all_none=none["verdict"],
            note="the rule leaves this ammunition open; the outcome is AM2's reading of the cause, not a support",
            cases=[slim(r) for r in rows if r["group"] in ("templated_use_all", "untemplated_flags3",
                                                            "untemplated_use_all")]),
        "inventory_weapon_ammo_two_draws_v1": dict(
            outcome=_am_rule(two.get("verdict")) if two else "open", case=slim(two) if two else None,
            list_count_claim=claims["a weapon a list gives: two draws per weapon (count 1 and 2, flags 0 and 3)"]["verdict"],
            cases=[slim(r) for r in rows if r["group"] == "list_count"]),
        "inventory_leveled_max_count_first_forms_v1": dict(
            outcome=_am_rule(lclaims["lvlm first_forms"]["verdict"]), claim=lclaims["lvlm first_forms"],
            first_gave_in_scope=lclaims["lvlm first_gave in the engine's scope"]["verdict"],
            cases=[slim(r) for r in lists]),
    }


def part_amo(found, reads, inputs):
    """AMO (design 15): AM2's claim on an actor's own directly held weapon (the larger of two draws), its rule
    unchanged: supports when confirmed, contradicts when corrected or unexplained, otherwise open."""
    import analyze_am2 as M
    rows = M.ammo_rows(found, [r for r in reads if r.get("question") == "ammo"], inputs["am2"])
    claim = M.ammo_claims(rows)["an actor's own directly held weapon: the larger of two draws"]
    return {"inventory_weapon_ammo_actor_own_v1": dict(
        outcome=_am_rule(claim["verdict"]), claim=claim,
        cases=[{k: v for k, v in r.items() if k not in ("models", "tag")} for r in rows])}


ITEM_NATIVES = ("AddItem", "RemoveItem", "RemoveAllItems", "GetContainer")
EQUIP_NATIVES = ("EquipItem", "UnequipItem")


def part_inv(found, reads, inputs):
    """INV (design 13). The natives judged step by step by IT1's analysis (tools/analyze_it1.py, natives): a native
    is confirmed when each of its steps agrees with the engine's rules. Item natives: supports when AddItem,
    RemoveItem, RemoveAllItems and GetContainer are all confirmed, contradicts when any is corrected; Drop and
    DropObject (the public wiki's words, no engine rule) are reported. Equip natives: the same over EquipItem and
    UnequipItem. Carried weight: each weight row's change of the player's GetInventoryWeight against count x record
    weight. Set by caller (additem half): each row's count after the console's additem against its count before plus
    the count added."""
    import analyze_it1
    nat = analyze_it1.natives(found, reads)
    verdicts = nat.get("verdicts") or {}
    def natives_rule(names):
        got = {k: verdicts.get(k) for k in names}
        outcome = ("contradicts" if any(v == "corrected" for v in got.values()) else
                   "supports" if all(v == "confirmed" for v in got.values()) else "open")
        return dict(verdicts=got, outcome=outcome)
    out = {"inventory_item_natives_v1": dict(natives_rule(ITEM_NATIVES), reported={k: verdicts.get(k) for k in ("Drop", "DropObject")}),
           "inventory_equip_natives_v1": natives_rule(EQUIP_NATIVES)}
    rows = {w["role"]: w for w in inputs["inv"]["weights"]}
    inv, holds = {}, {}
    for r in reads:
        if r.get("question") == "i_inv":
            got = inventory(line(found, r, "inventory"))
            inv[r["at"]] = got[1] if got else None
        elif r.get("question") == "i_holds":
            v = line(found, r, "holds")
            holds[(r["role"], r["at"])] = int(v[0]) if v and INTEGER.fullmatch(v[0]) else None
    weight = dict(judged=0, wrong=0, unanswered=0, rows=[])
    setc = dict(judged=0, wrong=0, unanswered=0)
    prev = inv.get("natives")
    for role, w in rows.items():
        now = inv.get(role)
        if prev is None or now is None:
            weight["unanswered"] += 1
        else:
            want = w["count"] * w["weight"]
            ok = abs((now - prev) - want) <= max(D.WEIGHT_ABS, D.WEIGHT_REL * abs(now))
            weight["judged"] += 1; weight["wrong"] += not ok
            weight["rows"].append(dict(role=role, kind=w["kind"], change=round(now - prev, 4), want=round(want, 4)))
        prev = now
        a, b = holds.get((role, "start")), holds.get((role, "added"))
        if a is None or b is None:
            setc["unanswered"] += 1
        else:
            setc["judged"] += 1; setc["wrong"] += b != a + w["count"]
    weight["outcome"] = _outcome(weight["judged"], D.MIN["inv_weights"], weight["wrong"])
    setc["outcome"] = _outcome(setc["judged"], D.MIN["inv_weights"], setc["wrong"])
    setc["note"] = "the additem half only: removeitem is not on the closed command list"
    out["inventory_carried_weight_v1"], out["inventory_set_by_caller_v1"] = weight, setc
    out["inventory_item_natives_v1"]["natives_read"] = nat.get("read")
    return out


def _grid_state(words, kind):
    """1 drawn, 0 not drawn (a temporary reference not found counts as not drawn), None unanswered."""
    if words is None:
        return None
    w = ref_words(words)
    if w is None:
        return 0 if words == ["0"] and kind == "temporary" else None
    return w


def part_grd(found, reads, inputs):
    """GRD and GRU: at each stop the targets' Is3DLoaded against a load window of N squares each way (the grid rule's
    caller's N), for every candidate N and two shapes (square: both axes within N; disc: within N of the stop's square
    centre); a target is judged at a stop when inside the window (it must be drawn) or never yet within the window of
    any judged stop or of a square of the way there (it must not be); targets the window left behind are reported, not judged."""
    s = inputs["grd"]
    stops, order, route = {}, [], []
    for r in reads:
        if r.get("question") == "g_route":
            w = ref_words(line(found, r, "ref"))
            if w:   # every square the player stood on before the stops counts as passed over (design 11)
                route.append([math.floor(w["pos"][0] / D.SQUARE), math.floor(w["pos"][1] / D.SQUARE)])
        q = r.get("question")
        if q in ("g_player", "g_target"):
            if r["stop"] not in stops:
                stops[r["stop"]] = dict(square=r["square"], player=None, cell=None, targets=[]); order.append(r["stop"])
            if q == "g_player":
                stops[r["stop"]]["player"] = ref_words(line(found, r, "ref")); stops[r["stop"]]["cell"] = r["cell"]
            else:
                stops[r["stop"]]["targets"].append((r, _grid_state(line(found, r, "ref"), r["kind"])))
    judged_stops = [k for k in order if stops[k]["player"] is not None and
                    [math.floor(stops[k]["player"]["pos"][0] / D.SQUARE), math.floor(stops[k]["player"]["pos"][1] / D.SQUARE)]
                    == stops[k]["square"]]
    def dist(a, b, shape):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        return max(dx, dy) if shape == "square" else math.hypot(dx, dy)
    fits = {}
    for shape in ("square", "disc"):
        for n in D.GRID_CANDIDATES:
            seen, judged, wrong, near, far, behind = list(route), 0, 0, 0, 0, 0
            for k in judged_stops:
                st = stops[k]; seen.append(st["square"])
                for r, v in st["targets"]:
                    if v is None or r["kind"] != "temporary":
                        continue
                    loaded = v if isinstance(v, int) else int(v["loaded"])
                    d = dist(r["at"], st["square"], shape)
                    if d <= n:
                        judged += 1; wrong += loaded != 1; near += d > n - 1
                    elif all(dist(r["at"], q, shape) > n for q in seen):
                        judged += 1; wrong += loaded != 0; far += d <= n + 1
                    else:
                        behind += loaded
            fits[f"{shape}{n}"] = dict(judged=judged, wrong=wrong, edge_in=near, edge_out=far, behind_still_drawn=behind)
    clean = [k for k, v in fits.items() if v["wrong"] == 0 and v["judged"]]
    square = [k for k in clean if k.startswith("square")]
    best = square[0] if square else None
    if len(judged_stops) < D.MIN["grid_stops"]:
        grid = "open"
    elif best:
        f = fits[best]
        grid = "supports" if f["edge_in"] >= D.MIN["grid_near"] and f["edge_out"] >= D.MIN["grid_far"] and \
            f["judged"] >= D.MIN["grid_reads"] else "open"
    else:
        grid = "contradicts"
    n = int(best[6:]) if best else s["grid_n"]
    pj, pw, pin = 0, 0, 0
    seen = list(route)
    for k in judged_stops:
        st = stops[k]; seen.append(st["square"])
        for r, v in st["targets"]:
            if r["kind"] != "persistent" or not isinstance(v, dict):
                continue
            d = dist(r["at"], st["square"], "square")
            if r["disabled"]:
                pj += 1; pw += not (v["disabled"] == 1 and v["loaded"] == 0)
            elif d <= n:
                pj += 1; pin += 1; pw += v["loaded"] != 1
            elif all(dist(r["at"], q, "square") > n for q in seen):
                pj += 1; pw += v["loaded"] != 0
    pers = "contradicts" if pw else "supports" if pj >= D.MIN["persistent_reads"] and pin >= D.MIN["persistent_in"] else "open"
    return {"world_load_exterior_grid_v1": dict(stops=len(order), judged_stops=len(judged_stops), window=best, route=len(route),
                                                ini_n=s["grid_n"], fits=fits, outcome=grid),
            "world_persistent_refs_drawn_in_square_v1": dict(n=n, judged=pj, inside=pin, wrong=pw, outcome=pers)}


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    reads, inputs, part = e["reads"], e["inputs"], e["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); readings and decision rules in docs/ex1-b1.md, "
                  "docs/ex1-b2.md, docs/ex1-b3.md and docs/ex1-b6.md", part=part, design_sha256=e["design_sha256"],
                  design_version=e["design_version"], protocols_sha256=e.get("protocols_sha256"),
                  inputs_sha256=e.get("inputs_sha256"), platform=plan.get("profile", {}).get("platform")
                  if isinstance(plan.get("profile"), dict) else None, status_ceiling="observed")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-ex1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")))
    result["loads"] = load_reads(plan.get("steps") or [], reads, found)
    if part in ("B6S", "B6M"):
        result["sample"] = part_b6(found, reads, inputs)
    else:
        result["rules"] = dict(B2R=part_b2, B3R=part_b3, B1T=part_b1, B1U=part_b1, AQR=part_aqr,
                               XGC=part_xgc, B2X=part_b2x, B2L=part_b2l, AQC=part_aqc,
                               APR=part_apr, B4C=part_b4c, MLT=part_mlt, MLR=part_mlt, QSR=part_qsr,
                               SAS=part_sas, INV=part_inv, LVL=part_lvl, AMD=part_amd, AMO=part_amo, EFS=part_efs, GRD=part_grd, GRU=part_grd)[part](found, reads, inputs)
        if part in ("B1T", "B1U", "B2L", "MLT", "MLR", "GRD", "GRU", "SAS"):
            result["health"] = health(found, reads)
    write_json(run / "analysis-ex1.json", result)
    return result


def across(out, runs):
    """B6 judged over the B6S samples; repeated parts compared outcome by outcome."""
    got = [json.loads((Path(r) / "analysis-ex1.json").read_text()) for r in runs]
    plans = [json.loads((Path(r) / "plan.json").read_text())["experiment"] for r in runs]
    if len({p["inputs_sha256"] for p in plans}) != 1 or len({p["design_sha256"] for p in plans}) != 1:
        raise ValueError("the runs do not share one design and input")
    inputs = plans[0]["inputs"]
    result = dict(runs=len(runs), parts=dict(Counter(g["part"] for g in got)), status_ceiling="observed")
    b6 = {g["part"] for g in got if g["part"] in ("B6S", "B6M") and "sample" in g}
    if len(b6) > 1:
        raise ValueError("B6S and B6M samples are judged apart (different cells)")
    if b6:
        part = b6.pop()
        result["b6"] = b6_across([g["sample"] for g in got if g["part"] == part], inputs, "b6m" if part == "B6M" else "b6s")
    repeated = defaultdict(list)
    for g in got:
        for rule, v in (g.get("rules") or {}).items():
            repeated[rule].append(v["outcome"])
    result["repeated"] = {rule: dict(outcomes=v, same=len(set(v)) == 1) for rule, v in sorted(repeated.items())}
    write_json(Path(out), result)
    return result


def main(argv):
    if len(argv) >= 3 and argv[0] == "--across":
        a = across(argv[1], argv[2:])
        print(f"EX1 across {a['runs']} runs: " + json.dumps({k: v["outcome"] for k, v in (a.get("b6") or {}).items()}))
        return 0
    if len(argv) != 1:
        raise SystemExit("usage: analyze_ex1.py RUN | --across OUT.json RUN [RUN...]")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["outcome"] for k, x in (a.get("rules") or {}).items()}
    loads = a.get("loads") or {}
    if loads and not loads["ok"]:
        # Not OK: the harness fails the run (its analysis call checks the exit), and the kit's step with it.
        print(f"EX1 part {a['part']}: NOT OK: no probe call answered after load {loads['lost_from']} of "
              f"{loads['count']} ({p.get('answered')} of {p.get('calls')} answered, all before it)")
        return 3
    print(f"EX1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; outcomes {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
