#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF2 analysis (docs/cf2.md): the probe's log of one part against the predictions fixed in
docs/cf2-preregistration.md before the run, and the decision rules fixed there.

    python3 tools/analyze_cf2.py RUN

Writes RUN/analysis-cf2.json. Records appear by their roles in the private input (containers near_1..., ref_1...,
weapons w000..., lists l000..., cases w1_c1..., lvlm_1...), never by form ID or name.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import random
import sys

from analyze_am1 import IT1_RULES, Lists, ammo_series, draws_of, ordered_goodness, times
from analyze_it1 import NUMBER, goodness, inventory_words, probe_lines
from experiment_core import write_json
import cf2_design

# Decision thresholds, fixed in docs/cf2-preregistration.md.
MIN_NEAR = 15            # judged save-place containers (of 19) for a verdict on the sums rule
MIN_REF = 5              # judged persistent containers with lists (of 7) for a verdict on the lists reading
MIN_AMMO = 4             # judged weapon cases (of 6), at least MIN_AMMO_THREE of them gifts of three
MIN_AMMO_THREE = 2
MIN_LVLM = 4             # judged LVLM lists (of 5)


def _verdict(n, enough, wrong, separated=True):
    """refuted when any judged case disagrees; confirmed when none does, enough were judged and the run told the
    prediction from its alternatives; else inconclusive."""
    return "refuted" if wrong else "confirmed" if n >= enough and separated else "inconclusive"


# ---------------------------------------------------------------------------------------------------- part A

def container_read(lines):
    """found (InventoryNear's form ID, or None) and the inventory line's weight, value and listing."""
    out = dict(found=None, answered=False)
    for kind, words in lines:
        if kind == "found":
            out["found"] = int(words[0]) if words and words[0].isdigit() else None
        elif kind == "inventory" and words and words != ["none"]:
            if len(words) < 3 or not NUMBER.fullmatch(words[1]) or not NUMBER.fullmatch(words[2]):
                continue
            ent = inventory_words(words[3:], words[0] == "1")
            out.update(answered=True, weight=float(words[1]), value=int(round(float(words[2]))),
                       listing=None if ent is None else {f: c for f, c, *_ in ent if f})
    return out


def weight_agrees(read, predicted):
    return abs(read - predicted) <= cf2_design.WEIGHT_ABS + cf2_design.WEIGHT_REL * abs(predicted)


def leaf_ids(inputs, role, seen=None):
    """Load-order IDs of every item a list can give (its tree's leaves)."""
    seen = set() if seen is None else seen
    out = set()
    if role in seen:
        return out
    seen.add(role)
    for e in inputs["lists"][role]["entries"]:
        if "item" in e:
            out.add(inputs["items"][e["item"]]["id"])
        else:
            out |= leaf_ids(inputs, e["list"], seen)
    return out


def most_given(inputs, role, key, seen=()):
    """An upper bound of the weight or value (`key`) one draw of a list can give: a use-all list every entry, another
    its largest entry; an entry its count times the item's, or its count times its list's bound (whatever the count
    means); every entry counted whatever its level and chance of none."""
    if role in seen:
        raise ValueError("a list contains itself")
    lst = inputs["lists"][role]
    sizes = [e["count"] * (inputs["items"][e["item"]][key] if "item" in e else
                           most_given(inputs, e["list"], key, seen + (role,))) for e in lst["entries"]]
    return (sum(sizes) if lst["lvlf"] & 4 else max(sizes)) if sizes else 0


def drawn_reading(inputs, c, r):
    """The engine's model (lists drawn when first asked, `inventory_unopened_container_counts_v1`). With a listing:
    it holds the fixed entries with their counts and, besides, only items the container's lists can give, at least
    one; and the weight and value read are the listing's sums of count times the record's weight and value. With no
    listing (IT1: the script extender listed no form for containers never opened): the value read is above the fixed
    sum and within the fixed sum plus the most the lists can give, and the weight within the same bounds (every leaf
    of these lists is worth more than 0, and the lists give nothing with probability under 0.01)."""
    listing = r.get("listing")
    if not listing:
        vmax = sum(e["count"] * most_given(inputs, e["list"], "value") for e in c["lists"])
        wmax = sum(e["count"] * most_given(inputs, e["list"], "weight") for e in c["lists"])
        tol = cf2_design.WEIGHT_ABS + cf2_design.WEIGHT_REL * (c["w_fixed"] + wmax)
        if not c["v_fixed"] < r["value"] <= c["v_fixed"] + vmax:
            return False, "no listing; the value read is not within the drawn bounds"
        if not c["w_fixed"] - tol <= r["weight"] <= c["w_fixed"] + wmax + tol:
            return False, "no listing; the weight read is not within the drawn bounds"
        return True, "no listing; weight and value within the drawn bounds"
    stats = {it["id"]: it for it in inputs["items"].values() if "weight" in it}
    fixed = Counter()
    for e in c["fixed"]:
        fixed[e["id"]] += e["count"]
        stats.setdefault(e["id"], dict(weight=e["weight"], value=e["value"]))
    if any(listing.get(f, 0) < n for f, n in fixed.items()):
        return False, "a fixed entry is missing from the listing"
    leaves = set().union(*[leaf_ids(inputs, e["list"]) for e in c["lists"]])
    extra = {f: n - fixed.get(f, 0) for f, n in listing.items() if n > fixed.get(f, 0)}
    if not extra:
        return False, "no item beyond the fixed entries"
    if any(f not in leaves for f in extra):
        return False, "an item the lists cannot give"
    if any(f not in stats for f in listing):
        return False, "an item whose weight and value are not in the input"
    w = sum(n * stats[f]["weight"] for f, n in listing.items())
    v = sum(n * stats[f]["value"] for f, n in listing.items())
    if not weight_agrees(r["weight"], w) or r["value"] != v:
        return False, "the weight or value read is not the listing's sums"
    return True, "the lists drawn: the listing's sums"


def part_a(found, reads, inputs):
    cs = {c["role"]: c for c in inputs["containers"]}
    near, ref = [], []
    for rd in reads:
        if rd.get("question") != "container":
            continue
        c = cs[rd["container"]]
        r = container_read(found.get(rd["tag"], []))
        row = dict(container=c["role"], route=c["route"], entries=len(c["fixed"]), lists=len(c.get("lists", [])),
                   w_fixed=rd["w_fixed"], v_fixed=rd["v_fixed"], answered=r["answered"],
                   weight=r.get("weight"), value=r.get("value"),
                   listed=None if r.get("listing") is None else len(r["listing"]))
        if c["route"] == "near":
            row["found_own"] = r["found"] == rd["expect_ref"]
            row["judged"] = r["answered"] and row["found_own"]
            row["agrees"] = row["judged"] and weight_agrees(r["weight"], rd["w_fixed"]) and r["value"] == rd["v_fixed"]
            near.append(row)
        else:
            row["judged"] = r["answered"] and r.get("listing") is not None
            fixed_only = row["judged"] and weight_agrees(r["weight"], rd["w_fixed"]) and r["value"] == rd["v_fixed"]
            drawn, why = drawn_reading(inputs, c, r) if row["judged"] else (False, "not judged")
            row.update(fixed_sums=fixed_only, drawn=drawn, drawn_reason=why,
                       reading="fixed sums" if fixed_only and not drawn else "lists drawn" if drawn and not fixed_only
                       else "neither" if row["judged"] else "not judged")
            ref.append(row)
    judged = [r for r in near if r["judged"]]
    out = {cf2_design.RULES["sums"]: dict(
        verdict=_verdict(len(judged), MIN_NEAR, [r for r in judged if not r["agrees"]]), judged=len(judged),
        disagree=[r for r in judged if not r["agrees"]], listed=dict(Counter(
            "nothing listed" if not r["listed"] else "listed" for r in judged)), containers=near)}
    jr = [r for r in ref if r["judged"]]
    readings = Counter(r["reading"] for r in jr)
    if len(jr) < MIN_REF:
        v = "inconclusive"
    elif readings.get("fixed sums") == len(jr):
        v = "fixed sums"
    elif readings.get("lists drawn") == len(jr):
        v = "lists drawn"
    else:
        v = "mixed or neither"
    out[cf2_design.RULES["sums"] + " with leveled lists"] = dict(
        verdict=v, judged=len(jr), readings=dict(readings), containers=ref,
        meaning={"fixed sums": "the rule as written holds with lists (they add nothing to the first read)",
                 "lists drawn": "the rule as written does not hold with lists: they were drawn at the first read "
                                "(the engine's model); its scope is the fixed-only containers",
                 "mixed or neither": "no reading fixed before the run explains every container",
                 "inconclusive": "fewer judged containers than the minimum"}[v])
    return out


# ---------------------------------------------------------------------------------------------------- part B

def ammo_models(inputs, case):
    """name -> exact distribution of the ammunition one call of `count` units brings: `k=K`, K independent draws of
    the weapon's list (IT1's corrected rules); `k=1 times C`, one draw counted C times."""
    w = inputs["items"][case["weapon"]]
    one = Lists(inputs, IT1_RULES, 1, {}).give(w["lnam"], 1)
    models = {f"k={k}": times(one, k) for k in cf2_design.MODELS_K}
    for c in cf2_design.TIMES:
        models[f"k=1 times {c}"] = {tuple((r, c * n) for r, n in o): p for o, p in one.items()}
    return models


def list_models(inputs, role):
    """variant -> exact distribution of one draw of a use-all LVLM list (AM1's evaluator and variants)."""
    return {m: Lists(inputs, dict(b10="chance_none_to_100", lvlg="replaces", lvlm=m), 1, {}).give(role, 1)
            for m in cf2_design.LVLM_VARIANTS}


def same(d1, d2):
    return all(d1.get(o, 0) == d2.get(o, 0) for o in set(d1) | set(d2))


def judge(models, expect, observed, test):
    rows = {name: dict(zip(("consistent", "p", "reason"), test(observed, d))) for name, d in models.items()}
    twins = [n for n in models if n != expect and same(models[n], models[expect])]
    return rows, twins


def ammo_rows(found, reads, inputs):
    out = []
    for r in reads:
        if r.get("question") != "ammo":
            continue
        case = next(c for c in inputs["ammo_cases"] if c["role"] == r["case"])
        s = ammo_series(found.get(r["tag"], []), dict(inputs, _case=case), "direct")
        observed = Counter(s["outcomes"])
        level_ok = s["level"] == 1 and (s.get("end") or {}).get("level") == 1
        row = dict(case=case["role"], count=case["count"], expect=r["expect"], planned=r["draws"],
                   valid=len(s["outcomes"]), invalid=s["invalid"], unknown_forms=s["unknown"], level_1=level_ok,
                   with_weapon=sum(1 for h in s["weapon_held"] if h == case["count"]),
                   ammo_totals={str(k): v for k, v in sorted(Counter(sum(c for _, c in o) for o in s["outcomes"]).items())})
        row["judged"] = len(s["outcomes"]) >= cf2_design.MIN_VALID and not s["unknown"] and level_ok
        if row["judged"]:
            rows, twins = judge(ammo_models(inputs, case), r["expect"], observed, ordered_goodness)
            row.update(models=rows, same_as_expected=twins, agrees=rows[r["expect"]]["consistent"],
                       rejected=sorted(n for n, x in rows.items() if not x["consistent"]))
        out.append(row)
    return out


def ammo_verdict(rows):
    judged = [r for r in rows if r["judged"]]
    three = [r for r in judged if r["count"] == 3]
    wrong = [r for r in judged if not r["agrees"]]
    # Separation: each other model is rejected in at least one judged case of each count (a model with the same
    # distribution as the expected one in a case cannot be, and is listed).
    unseparated = []
    for count in cf2_design.COUNTS:
        mine = [r for r in judged if r["count"] == count]
        for name in (mine[0]["models"] if mine else {}):
            if name == f"k={count}" or any(name in r["same_as_expected"] for r in mine):
                continue
            if not any(name in r["rejected"] for r in mine):
                unseparated.append(f"{name} (count {count})")
    v = _verdict(len(judged), _min_ammo(three), wrong, not unseparated)
    return dict(verdict=v, judged=len(judged), judged_three=len(three), disagree=[r["case"] for r in wrong],
                not_separated=unseparated, cases=rows)


def _min_ammo(three):
    """The minimum judged: MIN_AMMO cases, MIN_AMMO_THREE of them gifts of three (fails the minimum otherwise)."""
    return MIN_AMMO if len(three) >= MIN_AMMO_THREE else float("inf")


def lvlm_rows(found, reads, inputs):
    out = []
    for r in reads:
        if r.get("question") != "lvlm":
            continue
        s = draws_of(found.get(r["tag"], []), inputs)
        observed = Counter(s["outcomes"])
        row = dict(case=r["case"], list=r["list"], planned=r["draws"], valid=len(s["outcomes"]), invalid=s["invalid"],
                   unknown_forms=s["unknown"], level=s["level"], empty=sum(1 for o in s["outcomes"] if not o))
        row["judged"] = len(s["outcomes"]) >= cf2_design.MIN_VALID and not s["unknown"] and s["level"] == 1
        if row["judged"]:
            rows, twins = judge(list_models(inputs, r["list"]), "first_gave", observed, goodness)
            row.update(models=rows, same_as_expected=twins, agrees=rows["first_gave"]["consistent"],
                       rejected=sorted(n for n, x in rows.items() if not x["consistent"]))
        out.append(row)
    return out


def lvlm_verdict(rows):
    judged = [r for r in rows if r["judged"]]
    wrong = [r for r in judged if not r["agrees"]]
    unseparated = [a for a in cf2_design.ALTERNATIVES
                   if not any(a in r["rejected"] for r in judged) and not all(a in r["same_as_expected"] for r in judged)]
    v = _verdict(len(judged), MIN_LVLM, wrong, not unseparated)
    return dict(verdict=v, judged=len(judged), disagree=[r["case"] for r in wrong], not_separated=unseparated,
                first_passed_rejected=sum(1 for r in judged if "first_passed" in r["rejected"]), cases=rows)


def part_b(found, reads, inputs):
    return {cf2_design.RULES["direct"]: ammo_verdict(ammo_rows(found, reads, inputs)),
            cf2_design.RULES["first_gave"]: lvlm_verdict(lvlm_rows(found, reads, inputs))}


# ---------------------------------------------------------------------------------------------------- power

def sample(dist, n, rng):
    outcomes = sorted(dist, key=repr)
    weights = [float(dist[o]) for o in outcomes]
    return Counter(rng.choices(outcomes, weights, k=n))


def power(inputs, runs=200, seed=12, draws=cf2_design.DRAWS, ammo_truth=None, lvlm_truth="first_gave"):
    """Before the run: with the prediction true (or, to measure the power to refute, with another model true:
    `ammo_truth` a model name with {count} for the units, `lvlm_truth` a variant), how often (of `runs` simulated
    samples of `draws`) each case keeps the prediction and rejects each other model; and the verdicts the decision
    rules then give."""
    rng = random.Random(seed)
    out = dict(ammo={}, lvlm={}, verdicts=Counter())
    ammo = {c["role"]: (ammo_models(inputs, c), f"k={c['count']}") for c in inputs["ammo_cases"]}
    lists = {c["role"]: list_models(inputs, c["list"]) for c in inputs["lvlm_cases"]}
    keep, reject = Counter(), Counter()
    for _ in range(runs):
        arows = []
        for c in inputs["ammo_cases"]:
            models, expect = ammo[c["role"]]
            truth = ammo_truth.format(count=c["count"]).replace("k=1 times 1", "k=1") if ammo_truth else expect
            obs = sample(models[truth], draws, rng)
            rows, twins = judge(models, expect, obs, ordered_goodness)
            keep[c["role"]] += rows[expect]["consistent"]
            for n, x in rows.items():
                reject[(c["role"], n)] += not x["consistent"]
            arows.append(dict(case=c["role"], count=c["count"], judged=True, models=rows, same_as_expected=twins,
                              agrees=rows[expect]["consistent"],
                              rejected=sorted(n for n, x in rows.items() if not x["consistent"])))
        lrows = []
        for c in inputs["lvlm_cases"]:
            models = lists[c["role"]]
            obs = sample(models[lvlm_truth], draws, rng)
            rows, twins = judge(models, "first_gave", obs, goodness)
            keep[c["role"]] += rows["first_gave"]["consistent"]
            for n, x in rows.items():
                reject[(c["role"], n)] += not x["consistent"]
            lrows.append(dict(case=c["role"], judged=True, models=rows, same_as_expected=twins,
                              agrees=rows["first_gave"]["consistent"],
                              rejected=sorted(n for n, x in rows.items() if not x["consistent"])))
        out["verdicts"]["ammo " + ammo_verdict(arows)["verdict"]] += 1
        out["verdicts"]["lvlm " + lvlm_verdict(lrows)["verdict"]] += 1
    for role, (models, expect) in ammo.items():
        out["ammo"][role] = dict(keeps=keep[role] / runs, rejects={n: reject[(role, n)] / runs for n in models
                                                                   if n != expect})
    for role, models in lists.items():
        out["lvlm"][role] = dict(keeps=keep[role] / runs, rejects={n: reject[(role, n)] / runs for n in models
                                                                   if n != "first_gave"})
    out["verdicts"] = dict(out["verdicts"])
    return out


# ---------------------------------------------------------------------------------------------------- run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    reads, inputs, part = e["reads"], e["inputs"], e["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision rules in "
                  "docs/cf2-preregistration.md", part=part, design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf2.json", result)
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
    result["verdicts"] = part_a(found, reads, inputs) if part == "A" else part_b(found, reads, inputs)
    write_json(run / "analysis-cf2.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf2.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items() if isinstance(x, dict) and "verdict" in x}
    print(f"CF2 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
