#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM2 analysis (docs/am2.md): the probe's log of one part read into numbers and the verdicts of the decision rules
fixed in docs/am2.md before any run.

    python3 tools/analyze_am2.py RUN

Writes RUN/analysis-am2.json. Records appear by their roles in the private input; the form IDs the probe writes
(load-order IDs) are mapped back to roles through the input's plugin indices (an ID the input does not name is
counted as `unknown`).
"""
from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import random
import sys

from analyze_am1 import ammo_series, draws_of, ordered_goodness, times
from analyze_it1 import EMPTY, NUMBER, probe_lines
from experiment_core import write_json
import am2_design
import am2_lists
from am2_lists import Lists2, list_test

IT1_RULES = dict(b10="chance_none_to_100", lvlg="replaces", lvlm="first_forms")


def runtime_inputs(inputs):
    """A copy whose item IDs are the load-order IDs the probe writes (plugin index in the top byte)."""
    out = copy.deepcopy(inputs)
    for it in out["items"].values():
        it["id"] = (inputs["plugins"][it.get("plugin", "Fallout4.esm")] << 24) | it["id"]
    return out


# ---------------------------------------------------------------------------- the ammunition (row 9)

def one_draw(inputs, weapon, level=1):
    w = inputs["items"][weapon]
    if not w.get("lnam"):
        return None
    return Lists2(inputs, IT1_RULES, level, {}).give(w["lnam"], 1)


def larger_of_two(one):
    out = {}
    for a, pa in one.items():
        for b, pb in one.items():
            o = a if sum(c for _, c in a) >= sum(c for _, c in b) else b
            out[o] = out.get(o, 0) + pa * pb
    return out


def ammo_models(inputs, case, level=1):
    """label -> exact distribution of the ammunition one case's draw brings, fixed before the run (docs/am2.md):
    `k=K`, K independent draws of the weapon's ammunition list (LNAM), K in MODELS_K; `k=1 doubled`; `larger of two`
    (the larger by total count of two draws). Models with the same distribution are one label, joined by ` = `. A
    weapon without LNAM has the one model `k=0`."""
    one = one_draw(inputs, case["weapon"], level)
    if one is None:
        return {"k=0": EMPTY}
    named = [(f"k={k}", times(one, k)) for k in am2_design.MODELS_K]
    named.append(("k=1 doubled", {tuple((r, 2 * c) for r, c in o): p for o, p in one.items()}))
    named.append(("larger of two", larger_of_two(one)))
    groups = []
    for name, d in named:
        for g in groups:
            if g[1] == d:
                g[0].append(name)
                break
        else:
            groups.append(([name], d))
    return {" = ".join(names): d for names, d in groups}


def judge_ammo(inputs, case, observed, n_valid, level):
    models = ammo_models(inputs, case, level)
    rows = []
    for label, d in models.items():
        ok, p, reason = ordered_goodness(observed, d)
        rows.append(dict(model=label, consistent=ok, p=round(p, 6), reason=reason))
    consistent = [r["model"] for r in rows if r["consistent"]]
    expect = case.get("expect")
    if n_valid < am2_design.MIN_VALID:
        verdict = "inconclusive"
    elif not consistent:
        verdict = "unexplained"
    elif expect is None:
        verdict = "decided" if len(consistent) == 1 else "several"
    elif any(expect in label.split(" = ") for label in consistent):
        verdict = "confirmed" if len(consistent) == 1 else "several"
    else:
        verdict = "corrected"
    return dict(verdict=verdict, expect=expect, consistent=consistent, models=rows)


def ammo_rows(found, reads, inputs):
    rt = runtime_inputs(inputs)
    out = []
    for r in reads:
        if r.get("question") != "ammo":
            continue
        case = next(c for c in inputs["ammo_cases"] if c["role"] == r["case"])
        s = ammo_series(found.get(r["tag"], []), dict(rt, _case=case), case["kind"])
        observed = Counter(s["outcomes"])
        level = s["level"] or 1
        if case["kind"] == "start_actor":
            level = s.get("actor_level") or level
        w = inputs["items"][case["weapon"]]
        row = dict(tag=r["tag"], case=case["role"], kind=case["kind"], group=case["group"], count=case.get("count", 1),
                   planned=r["draws"], valid=len(s["outcomes"]), invalid=s["invalid"], unknown_forms=s["unknown"],
                   level=level, weapon_has_lnam=bool(w.get("lnam")), weapon_templated=w.get("templated"),
                   with_weapon=sum(1 for h in s["weapon_held"] if h > 0),
                   weapon_counts={str(k): v for k, v in sorted(Counter(s["weapon_held"]).items())},
                   with_ammo=sum(1 for o in s["outcomes"] if o),
                   ammo_totals={str(k): v for k, v in sorted(Counter(sum(c for _, c in o)
                                                                     for o in s["outcomes"]).items())},
                   ammo_kinds=sorted({role for o in s["outcomes"] for role, _ in o}))
        if s["now"]:
            row["at_once"] = dict(reads=len(s["now"]), with_ammo=sum(1 for o in s["now"] if o),
                                  same_as_one_second_later=sum(1 for a, b in zip(s["now"], s["outcomes"]) if a == b))
        if s["start"] in (None, "none", "over"):
            row.update(verdict="no answer", reason={None: "no start line", "none": "holder or form missing",
                                                    "over": "the holder started with more than 256 forms"}[s["start"]])
        else:
            row.update(judge_ammo(inputs, case, observed, len(s["outcomes"]), level))
        out.append(row)
    return out


def _outcome(row):
    """'none', 'one draw' or None (not decided) of a case: the label it decides, if that label holds k=0 or k=1."""
    if row.get("verdict") not in ("decided", "confirmed", "corrected") or len(row.get("consistent", [])) != 1:
        return None
    names = row["consistent"][0].split(" = ")
    return "none" if "k=0" in names else "one draw" if "k=1" in names else "other: " + row["consistent"][0]


def _expect_claim(rs):
    if not rs:
        return dict(verdict="not run", cases=[])
    vs = [r["verdict"] for r in rs]
    if all(v == "confirmed" for v in vs):
        v = "confirmed"
    elif any(v in ("corrected", "unexplained") for v in vs):
        v = "corrected"
    else:
        v = "inconclusive"
    return dict(verdict=v, cases=[dict(case=r["case"], verdict=r["verdict"], consistent=r.get("consistent"))
                                  for r in rs])


CAUSES = {("none", "one draw"): "the use-all flag alone stops the ammunition",
          ("one draw", "none"): "a weapon without an object template brings none",
          ("none", "none"): "either alone stops the ammunition",
          ("one draw", "one draw"): "only the two together stop it"}


def ammo_claims(rows):
    """Row 9's claims (docs/am2.md)."""
    out = {}
    a = [r for r in rows if r["group"] == "templated_use_all"]
    b = [r for r in rows if r["group"] == "untemplated_flags3"]
    if a and b:
        oa, ob = {_outcome(r) for r in a}, {_outcome(r) for r in b}
        if None in oa or None in ob or len(oa) > 1 or len(ob) > 1:
            if any(r.get("verdict") == "unexplained" for r in a + b) or len(oa - {None}) > 1 or len(ob - {None}) > 1:
                v, cause = "unexplained", None
            else:
                v, cause = "inconclusive", None
        else:
            key = (oa.pop(), ob.pop())
            cause = CAUSES.get(key)
            v = "decided" if cause else "unexplained"
        out["direct_7's cause (templated use-all against untemplated flags 3)"] = dict(
            verdict=v, cause=cause, templated_use_all=[dict(case=r["case"], outcome=_outcome(r)) for r in a],
            untemplated_flags3=[dict(case=r["case"], outcome=_outcome(r)) for r in b])
    else:
        out["direct_7's cause (templated use-all against untemplated flags 3)"] = dict(verdict="not run")
    out["untemplated use-all weapons bring none (AM1's seventh again)"] = _expect_claim(
        [r for r in rows if r["group"] == "untemplated_use_all"])
    own = [r for r in rows if r["group"] == "actor_own"]
    if own:
        # By model name over the cases (a label may join several names): a model holds when it is consistent in
        # every case. Confirmed when `larger of two` holds and every other model is rejected in at least one case.
        names = [f"k={k}" for k in am2_design.MODELS_K] + list(am2_design.AFTER_MODELS)
        judged = [r for r in own if r.get("models")]
        holds = {m: bool(judged) and len(judged) == len(own) and all(
            any(m in x.split(" = ") for x in r["consistent"]) for r in judged) for m in names}
        everywhere = [m for m, x in holds.items() if x]
        if len(judged) < len(own) or any(r.get("verdict") == "inconclusive" for r in own):
            v = "inconclusive"
        elif everywhere == ["larger of two"]:
            v = "confirmed"
        elif not everywhere:
            v = "unexplained"
        elif "larger of two" not in everywhere and len(everywhere) == 1:
            v = "corrected"
        else:
            v = "inconclusive"
        out["an actor's own directly held weapon: the larger of two draws"] = dict(
            verdict=v, consistent_everywhere=everywhere,
            cases=[dict(case=r["case"], templated=r["weapon_templated"], verdict=r.get("verdict"),
                        consistent=r.get("consistent")) for r in own])
    else:
        out["an actor's own directly held weapon: the larger of two draws"] = dict(verdict="not run")
    lc = [r for r in rows if r["group"] == "list_count"]
    out["a weapon a list gives: two draws per weapon (count 1 and 2, flags 0 and 3)"] = _expect_claim(lc)
    out["IT1's melee weapon given to the player: none"] = _expect_claim([r for r in rows if r["group"] == "it1_melee"])
    return out


# ---------------------------------------------------------------------------- the lists (row 7)

def judge_list(inputs, role, observed, level):
    rows = []
    for v, d in am2_lists.distributions(inputs, role, level).items():
        ok, p, reason = list_test(observed, d)
        rows.append(dict(lvlm=v, consistent=ok, p=round(p, 6), reason=reason))
    return rows


def list_rows(found, reads, inputs):
    rt = runtime_inputs(inputs)
    out = []
    for r in reads:
        if r.get("question") != "lvlm":
            continue
        case = next(c for c in inputs["lvlm_cases"] if c["role"] == r["case"])
        s = draws_of(found.get(r["tag"], []), rt)
        observed = Counter(s["outcomes"])
        level = s["level"] or 1
        row = dict(tag=r["tag"], case=r["case"], list=r["list"], scope=case["scope"], planned=r["draws"],
                   valid=len(s["outcomes"]), invalid=s["invalid"], unknown_forms=s["unknown"], level=level,
                   empty=sum(1 for o in s["outcomes"] if not o),
                   distinct_forms={str(k): v for k, v in sorted(Counter(len(o) for o in s["outcomes"]).items())},
                   items_per_draw={str(k): v for k, v in sorted(Counter(sum(c for _, c in o)
                                                                       for o in s["outcomes"]).items())})
        if s["level"] is None:
            row.update(verdict="no answer", reason="no start line")
        elif len(s["outcomes"]) < am2_design.MIN_VALID:
            row.update(verdict="inconclusive", reason="fewer valid draws than the minimum")
        else:
            row["variants"] = judge_list(inputs, r["list"], observed, level)
            row["consistent"] = [x["lvlm"] for x in row["variants"] if x["consistent"]]
        out.append(row)
    return out


def list_claims(rows):
    """Row 7's claims (docs/am2.md):
    - `first_forms`: confirmed when it is consistent in every judged case and every other variant is rejected in at
      least one; corrected when it is rejected somewhere and exactly one other variant is consistent everywhere;
      unexplained when no variant is consistent everywhere; inconclusive otherwise.
    - `first_gave` in the engine's measured scope (the cases marked `scope`): confirmed when it is consistent in every
      such case and `ignored`, `first`, `pick_first` and `cap_after` are each rejected in at least one; corrected
      when it is rejected in one; inconclusive otherwise."""
    judged = [r for r in rows if r.get("variants")]
    out = {}
    if not judged:
        return {"lvlm first_forms": dict(verdict="not run"), "lvlm first_gave in the engine's scope":
                dict(verdict="not run")}
    every = {v: all(v in r["consistent"] for r in judged) for v in am2_design.LVLM_VARIANTS}
    everywhere = [v for v, x in every.items() if x]
    if everywhere == ["first_forms"]:
        v = "confirmed"
    elif not everywhere:
        v = "unexplained"
    elif "first_forms" not in everywhere and len(everywhere) == 1:
        v = "corrected"
    else:
        v = "inconclusive"
    out["lvlm first_forms"] = dict(verdict=v, consistent_everywhere=everywhere, cases=len(judged),
                                   rejected_in={x: [r["case"] for r in judged if x not in r["consistent"]]
                                                for x in am2_design.LVLM_VARIANTS})
    scoped = [r for r in judged if r["scope"]]
    if scoped:
        ok = all("first_gave" in r["consistent"] for r in scoped)
        others = {x: any(x not in r["consistent"] for r in scoped) for x in ("ignored", "first", "pick_first",
                                                                              "cap_after")}
        v = "confirmed" if ok and all(others.values()) else "corrected" if not ok else "inconclusive"
        out["lvlm first_gave in the engine's scope"] = dict(verdict=v, cases=len(scoped), others_rejected=others)
    else:
        out["lvlm first_gave in the engine's scope"] = dict(verdict="not run")
    return out


# ---------------------------------------------------------------------------- power (docs/am2.md), before the runs

def _sample(d, n, rng):
    os_, ps = zip(*[(o, float(p)) for o, p in d.items() if p])
    return Counter(rng.choices(os_, ps, k=n))


def ammo_power(inputs, n_for, sims=40, seed=1):
    """case -> (truth, other) -> share of simulated samples in which `other` is rejected when `truth` is true."""
    rng = random.Random(seed)
    out = {}
    for c in inputs["ammo_cases"]:
        models = ammo_models(inputs, c)
        n = n_for(c)
        out[c["role"]] = {(t, a): sum(not ordered_goodness(_sample(models[t], n, rng), models[a])[0]
                                      for _ in range(sims)) / sims
                          for t in models for a in models if a != t}
    return out


def list_power(inputs, n=None, sims=20, seed=1):
    """truth variant -> share of simulated part B runs whose `first_forms` claim is right: `confirmed` when
    first_forms is true, any other verdict when another is."""
    n = n or am2_design.DRAWS
    rng = random.Random(seed)
    dists = {c["role"]: am2_lists.distributions(inputs, c["list"]) for c in inputs["lvlm_cases"]}
    out = {}
    for truth in am2_design.LVLM_VARIANTS:
        right = 0
        for _ in range(sims):
            rows = []
            for c in inputs["lvlm_cases"]:
                obs = _sample(dists[c["role"]][truth], n, rng)
                rows.append(dict(case=c["role"], scope=c["scope"], consistent=[
                    v for v, d in dists[c["role"]].items() if list_test(obs, d)[0]], variants=True))
            v = list_claims(rows)["lvlm first_forms"]["verdict"]
            right += (v == "confirmed") == (truth == "first_forms")
        out[truth] = right / sims
    return out


# ---------------------------------------------------------------------------- the run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag; decision rules in docs/am2.md",
                  part=experiment["part"], design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=experiment["part"] == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-am2.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    where = []
    for r in reads:
        if r.get("question") == "where":
            lines = found.get(r["tag"], [])
            w = lines[0][1] if lines and lines[0][0] == "player" else None
            where.append(dict(phase=r["phase"], level=int(float(w[6])) if w and len(w) >= 7 and NUMBER.fullmatch(
                w[6]) else None))
    result["player"] = where
    ammo = ammo_rows(found, reads, inputs)
    if ammo:
        result["ammo"] = ammo
        claims = ammo_claims(ammo)
        result["ammo_claims"] = claims
    lists = list_rows(found, reads, inputs)
    if lists:
        result["lists"] = lists
        result["list_claims"] = list_claims(lists)
    if result["reported_only"]:
        for key in ("ammo_claims", "list_claims"):
            for c in result.get(key, {}).values():
                if "verdict" in c:
                    c["verdict_if_judged"] = c.pop("verdict")
    write_json(run / "analysis-am2.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_am2.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    ammo = {r["case"]: r["verdict"] for r in a.get("ammo", [])}
    lists = {r["case"]: r.get("verdict") or ",".join(r.get("consistent", [])) or "none" for r in a.get("lists", [])}
    claims = {k: v.get("verdict", v.get("verdict_if_judged")) + (f" ({v['cause']})" if v.get("cause") else "")
              for k, v in {**a.get("ammo_claims", {}), **a.get("list_claims", {})}.items()
              if v.get("verdict", v.get("verdict_if_judged"))}
    head = "pilot, reported only; " if a.get("reported_only") else ""
    print(f"AM2 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; {head}ammo {ammo}; "
          f"lists {lists}; claims {claims}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
