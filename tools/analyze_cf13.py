# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF13's analysis (docs/cf13-preregistration.md). One run of part V or part E: the probe's log read into numbers and
the verdicts of the decision rules fixed before the run. Records appear by role, never by form ID or name.
usage: analyze_cf13.py RUN"""
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_ef1 import act_time, doses2_of, track
from experiment_core import write_json
import cf13_design as D

TOL_VALUE = 0.001     # a base or value read back (AV1's)
TOL_DERIVED = 0.01    # a derived value (E1's halves)
TOL_LEVEL = 0.01      # a condition or an ability's modifier on a track (EF1's)
TOL_HEALTH = 2.0      # EF1's: a rate's total (polls every 0.05 s; a part-second at either end)
P_BIN = 0.001         # addiction: a dose-odds bin whose exact two-sided binomial p-value is below this disagrees
MIN_BIN = 5           # ... when it has at least this many doses
LOGISTIC = (33.0, 11.0)   # EF1's fitted alternative (centre, scale), reported
MIN = dict(default=6, relative=12, natives=8, derived=12, caller=12, layer=4, ability=2, others=2, stack=2,
           cycles=25, inner=40)
INDEX_ROLE = {v: k for k, v in D.E_INDEX.items()}


def _protocol(judged, disagree, enough):
    """EX1's protocol, as CF9's and CF10's: refuted when at least two judged cases disagree; confirmed when none does
    and enough were judged; inconclusive otherwise (one disagreeing case is reported)."""
    return "refuted" if disagree >= 2 else "confirmed" if not disagree and enough else "inconclusive"


def _verdict(rule, cases, minimum):
    judged = [c for c in cases if c.get("agree") is not None]
    disagree = sum(1 for c in judged if not c["agree"])
    return dict(rule=rule, judged=len(judged), disagree=disagree, cases=cases,
                verdict=_protocol(len(judged), disagree, len(judged) >= minimum))


def _line(found, read, kind, n):
    for k, words in found.get(read["tag"], []):
        if k == kind and len(words) >= n and all(NUMBER.fullmatch(w) for w in words[:n]):
            return [float(w) for w in words[:n]]
    return None


# ------------------------------------------------------------------------------------------------------ part V

def xp_total(level):
    """AV1's curve: the XP a level needs."""
    return 200 * (level - 1) + 75 * (level - 1) * (level - 2) / 2


def level_for_xp(xp):
    level = 1
    while level < 101 and xp_total(level + 1) <= xp:
        level += 1
    return level


def relative_level(level, w6, w8, w10):
    """av_level_relative_v1: the player's level times w6 in thousandths (None when not whole), at least w8 as
    written, at most w10 when not zero."""
    product = level * w6
    if product % 1000:
        return None
    x = max(product // 1000, w8)
    return min(x, w10) if w10 else x


def health_e1(level, e):
    return 80 + 5 * e + (level - 1) * (2.5 + 0.5 * e)


def part_v(found, reads, inputs):
    V, rep = {}, {}
    levels = {}
    for r in reads:
        if r["question"] == "level":
            x = _line(found, r, "level", 1)
            key = r["design_level"] if r["design_level"] is not None else "after_rewards"
            levels[key] = None if x is None else int(x[0])
    rep["levels"] = levels
    # av_base_avif_default_v1
    cases = []
    for r in reads:
        if r["question"] == "values" and r.get("case") in ("default", "resist"):
            x = _line(found, r, "values", 3)
            c = dict(av=r["av"], kind=r["case"], nam0=r["nam0"], read=x)
            if x is None:
                c["agree"] = None
            elif r["case"] == "resist" and abs(x[1] - r["nam0"]) > TOL_VALUE:
                c.update(agree=None, left_out="a source of the base not removed with the inventory (reported)")
            else:
                c["agree"] = abs(x[1] - r["nam0"]) <= TOL_VALUE
            cases.append(c)
    V[D.RULES_V["default"]] = _verdict(D.RULES_V["default"], cases, MIN["default"])
    # av_level_relative_v1
    cases = []
    for r in reads:
        if r["question"] != "placed":
            continue
        x = _line(found, r, "placed", 1)
        player = levels.get(r["design_level"])
        pred = None if player is None else relative_level(player, r["w6"], r["w8"], r["w10"])
        c = dict(role=r["role"], player_level=player, design_level=r["design_level"], predicted=pred,
                 read=None if x is None else int(x[0]))
        c["agree"] = None if x is None or pred is None else int(x[0]) == pred
        cases.append(c)
    V[D.RULES_V["relative"]] = _verdict(D.RULES_V["relative"], cases, MIN["relative"])
    # av_natives_store_v1: Change in order per actor value, then RewardXP
    cases, state = [], {}
    for r in reads:
        if r["question"] != "change":
            continue
        x = _line(found, r, "change", 6)
        c = dict(case=r["case"], av=r["av"], op=r["op"], amount=r["amount"], read=x)
        if x is None:
            c["agree"] = None
            cases.append(c)
            continue
        v0, b0 = x[0], x[1]
        s = state.get(r["av"])
        if s is None:
            s = dict(b=b0, m=v0 - b0, d=0.0, known=abs(v0 - b0) <= TOL_VALUE)
        else:
            c["before_as_modelled"] = abs(s["b"] + s["m"] - s["d"] - v0) <= TOL_VALUE and abs(s["b"] - b0) <= TOL_VALUE
        op, n = r["op"], float(r["amount"])
        open_ = False
        if op == "set":
            s["b"] = n
        elif op == "damage":
            s["d"] += n
        elif op == "mod":
            s["m"] += n
        elif op == "restore":
            open_ = not s["known"]
            s["d"] = max(0.0, s["d"] - n)
        state[r["av"]] = s
        pv, pb = s["b"] + s["m"] - s["d"], s["b"]
        c["predicted"] = [pv, pb]
        c["agree"] = None if open_ else abs(x[3] - pv) <= TOL_VALUE and abs(x[4] - pb) <= TOL_VALUE
        if open_:
            c["left_out"] = "the start's value differs from its base: the damage is unknown"
        cases.append(c)
    intel = None
    for r in reads:
        if r["question"] == "values" and r.get("case") == "intelligence":
            x = _line(found, r, "values", 3)
            intel = None if x is None else x[0]
    for r in reads:
        if r["question"] != "reward":
            continue
        x = _line(found, r, "reward", 4)
        c = dict(case=r["case"], amount=r["amount"], direct=r["direct"], intelligence=intel, read=x)
        if x is None or (not r["direct"] and intel is None):
            c["agree"] = None
        else:
            gain = r["amount"] if r["direct"] else r["amount"] * (1 + 0.03 * intel)
            xp = x[0] + gain
            lv = max(int(x[1]), level_for_xp(xp))
            c["predicted"] = [xp, lv]
            c["agree"] = abs(x[2] - xp) <= TOL_DERIVED and int(x[3]) == lv
        cases.append(c)
    V[D.RULES_V["natives"]] = _verdict(D.RULES_V["natives"], cases, MIN["natives"])
    # av_player_derived_outside_e1_v1 and av_set_by_caller_v1, per level point
    derived, caller = [], []
    for level, e, a, s in D.LEVEL_POINTS:
        got = {}
        for r in reads:
            if r["question"] == "values" and r.get("case") == f"p{level}":
                got[r["av"]] = _line(found, r, "values", 3)
        player = levels.get(level)
        caller.append(dict(point=level, what="level", predicted=level, read=player,
                           agree=None if player is None else player == level))
        for role, value in (("endurance", e), ("agility", a), ("strength", s)):
            x = got.get(role)
            caller.append(dict(point=level, what=role, predicted=value, read=x,
                               agree=None if x is None else abs(x[1] - value) <= TOL_VALUE))
        E = got.get("endurance"); A = got.get("agility"); S = got.get("strength")
        for role, attr, f in (("health", E, lambda x: health_e1(player, x)), ("ap", A, lambda x: 60 + 10 * x),
                              ("cw", S, lambda x: 200 + 10 * x)):
            x = got.get(role)
            c = dict(point=level, what=role, read=x)
            if x is None or attr is None or player is None:
                c["agree"] = None
            else:
                c["predicted"] = f(attr[1])
                c["agree"] = abs(x[1] - c["predicted"]) <= TOL_DERIVED
                c["attribute_value_is_base"] = abs(attr[0] - attr[1]) <= TOL_VALUE
            derived.append(c)
    V[D.RULES_V["derived"]] = _verdict(D.RULES_V["derived"], derived, MIN["derived"])
    V[D.RULES_V["caller"]] = _verdict(D.RULES_V["caller"], caller, MIN["caller"])
    return V, rep


# ------------------------------------------------------------------------------------------------------ part E

def _ends(tr, role):
    pts = [p for p in tr["points"] if role in p["avs"]]
    if not pts:
        return None, None
    return pts[0]["avs"][role], pts[-1]["avs"][role]


def _held_before(tr, role, t):
    best = None
    for p in tr["points"]:
        if role in p["avs"] and p["t"] < t:
            best = p["avs"][role]
    return best


def _consumed(tr, n=1):
    for a in tr["acts"]:
        if a["n"] == n and len(a["result"]) == 4 and a["result"][0] == "1":
            c1, c2 = float(a["result"][2]), float(a["result"][3])
            return c2 < c1
    return False


def _mag(inputs, role, av):
    for e in inputs["forms"][role]["entries"]:
        if e["av"] == av and e["arch"] == 0:
            return e["mag"], e["dur"]
    return None, None


def binomial_p(k, n, p):
    """The exact two-sided binomial p-value (the probabilities no larger than the observed one)."""
    probs = [math.comb(n, i) * p ** i * (1 - p) ** (n - i) for i in range(n + 1)]
    return min(1.0, sum(q for q in probs if q <= probs[k] * (1 + 1e-9)))


def part_e(found, reads, inputs):
    V, rep = {}, {}
    tracks = {r["case"]: track(found.get(r["tag"], []), INDEX_ROLE) for r in reads if r["question"] == "track"}
    rep["tracks"] = {k: (None if v is None else dict(points=len(v["points"]), acts=v["acts"], end=v["end"]))
                     for k, v in tracks.items()}
    # the layer of an instant entry on the body conditions
    start, drift, cast = tracks.get("start"), tracks.get("layer_drift"), tracks.get("layer_cast")
    dmg, mod = [], []
    for c_role, d in zip(D.CONDITIONS, D.LAYER_DAMAGE):
        mag, _ = _mag(inputs, "heal_limbs", c_role)
        c = dict(av=c_role, damage=d, magnitude=mag)
        full = _ends(start, c_role)[0] if start else None
        moved = None
        if drift:
            first, last = _ends(drift, c_role)
            moved = None if first is None else abs(last["v"] - first["v"]) > TOL_LEVEL
        before, after = _ends(cast, c_role) if cast else (None, None)
        if full is None or before is None or moved is None or mag is None:
            c["agree"] = None
            dmg.append(c); mod.append(dict(c))
            continue
        c.update(full=full["v"], before=before["v"], after=after["v"], drift=moved)
        pd = min(full["v"], before["v"] + mag)
        pm = before["v"] + mag
        a = dict(c, predicted=pd, agree=None if moved else abs(after["v"] - pd) <= TOL_LEVEL)
        b = dict(c, predicted=pm, agree=None if moved else abs(after["v"] - pm) <= TOL_LEVEL)
        dmg.append(a); mod.append(b)
    V[D.RULES_E["damage"]] = _verdict(D.RULES_E["damage"], dmg, MIN["layer"])
    V[D.RULES_E["modifier"]] = _verdict(D.RULES_E["modifier"], mod, MIN["layer"])
    # an ability added, held, removed
    cases = []
    mag, _ = _mag(inputs, "ability", "knockdown")
    for case in ("ability_1", "ability_2"):
        tr = tracks.get(case)
        c = dict(case=case)
        t2 = act_time(tr, 2) if tr else None
        if not tr or t2 is None or mag is None:
            c["agree"] = None
        else:
            v0 = _ends(tr, "knockdown")[0]
            held = _held_before(tr, "knockdown", t2)
            after = _ends(tr, "knockdown")[1]
            c.update(start=v0, held=held, after=after, predicted_held=v0["v"] + mag, predicted_after=v0["v"])
            c["agree"] = held is not None and abs(held["v"] - (v0["v"] + mag)) <= TOL_VALUE and \
                abs(held["b"] - v0["b"]) <= TOL_VALUE and abs(after["v"] - v0["v"]) <= TOL_VALUE
        cases.append(c)
    V[D.RULES_E["ability"]] = _verdict(D.RULES_E["ability"], cases, MIN["ability"])
    # two items of one magic effect from two sources
    def total(role):
        m, d = _mag(inputs, role, "health")
        return None if m is None else m * d
    controls = {}
    for role in ("stack_a", "stack_b"):
        tr = tracks.get(role)
        if tr:
            first, last = _ends(tr, "health")
            pred = min(first["b"], first["v"] + total(role))
            controls[role] = dict(consumed=_consumed(tr), before=first["v"], after=last["v"], predicted=pred,
                                  agree=_consumed(tr) and abs(last["v"] - pred) <= TOL_HEALTH)
        else:
            controls[role] = None
    rep["stack_controls"] = controls
    cases = []
    for case in ("stack_ab", "stack_ba"):
        tr = tracks.get(case)
        c = dict(case=case)
        ok = all(controls.get(r) and controls[r]["agree"] for r in ("stack_a", "stack_b"))
        if not tr or not ok or not _consumed(tr, 1) or not _consumed(tr, 2):
            c.update(agree=None, left_out="an item not consumed or a control off its prediction")
        else:
            first, last = _ends(tr, "health")
            add = min(first["b"], first["v"] + total("stack_a") + total("stack_b"))
            c.update(before=first["v"], after=last["v"], predicted=add,
                     alternatives=dict(first_only=first["v"] + total("stack_a" if case == "stack_ab" else "stack_b"),
                                       larger_only=first["v"] + max(total("stack_a"), total("stack_b"))))
            c["agree"] = abs(last["v"] - add) <= TOL_HEALTH
        cases.append(c)
    V[D.RULES_E["stack"]] = _verdict(D.RULES_E["stack"], cases, MIN["stack"])
    # another actor
    adopt = [r for r in reads if r["question"] == "adopt"]
    adopted = bool(adopt) and any(k == "adopt" and w and w[0] != "none" for k, w in found.get(adopt[0]["tag"], []))
    dr = tracks.get("other_drift")
    still = None
    if dr:
        first, last = _ends(dr, "health")
        still = first is not None and abs(last["v"] - first["v"]) <= TOL_HEALTH
    rep["other"] = dict(adopted=adopted, still=still)
    cases = []
    for case, role, kind in (("other_rate_item", "food_a", "rate"), ("other_rate_spell", "curie_heal", "rate"),
                             ("other_instant", "heal_limbs", "instant")):
        tr = tracks.get(case)
        c = dict(case=case, kind=kind)
        if not tr or not adopted or not still or (tr["end"] or {}).get("dead"):
            c["agree"] = None
        elif role == "food_a" and not _consumed(tr):
            c.update(agree=None, left_out="the item not consumed by the actor")
        else:
            first, last = _ends(tr, "health")
            m, d = _mag(inputs, role, "health")
            pred = min(first["b"], first["v"] + (m * d if d else m))
            c.update(before=first["v"], after=last["v"], predicted=pred, agree=abs(last["v"] - pred) <= TOL_HEALTH)
        cases.append(c)
    V[D.RULES_E["others"]] = _verdict(D.RULES_E["others"], cases, MIN["others"])
    # addiction cycles from the cure
    calls = doses2_of(found, reads)
    rows, cycles, impossible, count_only = [], 0, [], []
    for name, call in sorted(calls.items()):
        cured = {c["c"]: c["hs"] == 0 and c["hm"] == 0 for c in call["cures"]}
        for cyc in sorted(cured):
            if not cured[cyc]:
                continue
            these = [r for r in call["rows"] if r["c"] == cyc]
            if not these:
                continue
            cycles += 1
            for r in these:
                p = min(1.0, max(0.0, r["before"] / 65.0))
                hit = r["hm"] == 1 or r["hs"] == 1
                if not hit and r["count_after"] > r["count_before"] + 0.5:
                    count_only.append(dict(call=name, cycle=cyc, dose=r["i"], odds=r["before"]))
                    continue   # the count may rise at the end of an earlier dose's effects: left out
                rows.append(dict(call=name, cycle=cyc, dose=r["i"], odds=r["before"], p=p, addicted=hit))
                if (p == 0 and hit) or (p == 1 and not hit):
                    impossible.append(rows[-1])
    bins = {}
    for r in rows:
        if 0 < r["p"] < 1:
            b = bins.setdefault(round(r["p"], 4), dict(n=0, k=0))
            b["n"] += 1
            b["k"] += int(r["addicted"])
    off = []
    for p, b in bins.items():
        b["p_value"] = binomial_p(b["k"], b["n"], p)
        b["off"] = b["n"] >= MIN_BIN and b["p_value"] < P_BIN
        if b["off"]:
            off.append(p)
    inner = sum(b["n"] for b in bins.values())
    ll_model = sum(math.log(max(1e-12, r["p"] if r["addicted"] else 1 - r["p"])) for r in rows)
    c0, s0 = LOGISTIC
    ll_logistic = sum(math.log(max(1e-12, (lambda q: q if r["addicted"] else 1 - q)(
        1 / (1 + math.exp(-(r["odds"] - c0) / s0))))) for r in rows)
    disagree = len(impossible) + len(off)
    enough = cycles >= MIN["cycles"] and inner >= MIN["inner"]
    V[D.RULES_E["addiction"]] = dict(rule=D.RULES_E["addiction"], cycles=cycles, doses=len(rows), inner=inner,
                                     impossible=impossible, count_only=count_only, bins={str(k): v for k, v in sorted(bins.items())},
                                     off_bins=off, log_likelihood=dict(model=ll_model, logistic=ll_logistic),
                                     judged=cycles, disagree=disagree,
                                     verdict=_protocol(cycles, disagree, enough))
    return V, rep


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf13-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"), dropped=list(D.DROPPED))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
    else:
        data = log.read_bytes()
        found = probe_lines(data.decode("latin-1"))
        reads = e["reads"]
        result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                                   answered=sum(1 for r in reads if found.get(r["tag"])))
        V, rep = (part_v if e["part"] == "V" else part_e)(found, reads, e["inputs"])
        result.update(verdicts=V, reported=rep)
    write_json(run / "analysis-cf13.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf13.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF13 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
