#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM1 analysis (docs/am1.md): the probe's log of one part read into numbers and the verdicts of the decision rules
fixed in docs/am1.md before any run.

    python3 tools/analyze_am1.py RUN

Writes RUN/analysis-am1.json. Items, lists, actors, containers and cases appear by their roles in the private input;
the form IDs the probe writes are mapped back to roles (an ID the input does not name is counted as `unknown`).
"""
from collections import Counter
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import random
import sys

from analyze_it1 import (EMPTY, INTEGER, MIN_EXPECTED, NUMBER, P_MIN, Evaluator, _add, chi_square_p, convolve,
                         goodness, inventory_words, mix, probe_lines)
from experiment_core import write_json
import am1_design

IT1_RULES = dict(b10="chance_none_to_100", lvlg="replaces")


# ---------------------------------------------------------------------------- the list evaluator, two LVLM variants more

class Lists(Evaluator):
    """IT1's evaluator (analyze_it1.Evaluator) with:
    - lvlm `first_gave`: entries in record order, each with its chance of nothing (byte 10) rolled; the first M that
      gave something are kept (C1's model found after its data, fixed here before AM1's runs);
    - lvlm `first_passed`: the same, but an entry takes a place among the M when its own roll passes, even if the
      list it names then gives nothing;
    - lvlg `record`: the global's record value replaces LVLD (not its value at run time)."""

    def chance_none(self, lst):
        if self.v["lvlg"] == "record" and lst.get("lvlg"):
            value = lst["lvlg"].get("record_value")
            return Fraction(min(100, max(0, int(round(value))))) / 100
        return super().chance_none(lst)

    def round(self, role, depth):
        lst = self.inputs["lists"][role]
        m = lst.get("lvlm") or 0
        if self.v["lvlm"] == "first_forms" and lst["lvlf"] & 4 and m:
            return self.round_forms(role, depth, lst, m)
        if self.v["lvlm"] not in ("first_gave", "first_passed") or not (lst["lvlf"] & 4) or not m:
            return super().round(role, depth)
        eligible = self.eligible(lst)
        if len(eligible) <= m:
            return super().round(role, depth)
        key = (role, depth)
        if key in self.memo:
            return self.memo[key]
        states = {((), 0): Fraction(1)}
        for e in eligible:
            q = self.entry_none(e)
            if "item" in e:
                sub = {((e["item"], e["count"]),): Fraction(1)} if e["count"] > 0 else EMPTY
            else:
                sub = self.give(e["list"], e["count"], depth + 1)
            new = {}
            for (o, k), p in states.items():
                if k >= m:
                    new[(o, k)] = new.get((o, k), 0) + p
                    continue
                if q:
                    new[(o, k)] = new.get((o, k), 0) + p * q
                for so, sp in sub.items():
                    if so:
                        nk = (_add(o, so), k + 1)
                    else:
                        nk = (o, k + 1 if self.v["lvlm"] == "first_passed" else k)
                    new[nk] = new.get(nk, 0) + p * (1 - q) * sp
            states = new
        result = {}
        for (o, _), p in states.items():
            result[o] = result.get(o, 0) + p
        none = self.chance_none(lst)
        if none:
            result = mix([(1 - none, result), (none, EMPTY)])
        self.memo[key] = result
        return result

    def round_forms(self, role, depth, lst, m):
        """lvlm `first_forms`, found after AM1's part B (reported, not judged): entries in record order, each with its
        chance of nothing rolled, until the result holds M distinct forms (later entries are not reached); a nested
        list's entry of count N is N rounds of that list; within the entry each form given joins the result when it
        is already there (its count grows) or when fewer than M forms are there, else it is dropped. M caps the
        distinct forms, not the entries; with single-form entries it is `first_gave`."""
        key = (role, depth, "forms")
        if key in self.memo:
            return self.memo[key]

        def put(o, form, count):
            held = dict(o)
            if form in held:
                held[form] += count
            elif len(held) < m:
                held[form] = count
            return tuple(sorted(held.items()))

        states = {(): Fraction(1)}
        for e in self.eligible(lst):
            q = self.entry_none(e)
            if "item" in e:
                rounds, sub = 1, {((e["item"], e["count"]),): Fraction(1)} if e["count"] > 0 else EMPTY
            else:
                rounds, sub = e["count"], self.give(e["list"], 1, depth + 1)
            full = {o: p for o, p in states.items() if len(o) >= m}
            states = {o: p for o, p in states.items() if len(o) < m}
            after = dict(states)
            for _ in range(rounds):
                nxt = {}
                for o, p in after.items():
                    for so, sp in sub.items():
                        n = o
                        for form, count in so:
                            n = put(n, form, count)
                        nxt[n] = nxt.get(n, 0) + p * sp
                after = nxt
            new = {o: p * q for o, p in states.items()} if q else {}
            for o, p in after.items():
                new[o] = new.get(o, 0) + p * (1 - q)
            for o, p in full.items():
                new[o] = new.get(o, 0) + p
            states = new
        result = dict(states)
        none = self.chance_none(lst)
        if none:
            result = mix([(1 - none, result), (none, EMPTY)])
        self.memo[key] = result
        return result


def times(d, k):
    out = EMPTY
    for _ in range(k):
        out = convolve(out, d)
    return out


def rename(d, mapping):
    out = {}
    for o, p in d.items():
        n = ()
        for role, c in o:
            n = _add(n, ((mapping.get(role, role), c),))
        out[n] = out.get(n, 0) + p
    return out


# ---------------------------------------------------------------------------- the ammunition models (row 4)

def ammo_models(inputs, case, level=1, globals_read=None):
    """name -> exact distribution of the ammunition outcome of one gift or start, before any run (docs/am1.md, row 4):
    `k=K`, K independent draws of the weapon's ammunition list (LNAM) under IT1's corrected rules, K in MODELS_K (the
    count of a gift of 2 is part of K); `k=1 doubled`, one draw counted twice; for a weapon whose DNAM ammunition is not
    the one its LNAM list gives, each again with the ammunition renamed to DNAM's (`..., DNAM kind`). A weapon without
    LNAM has the one model `k=0`."""
    w = inputs["items"][case["weapon"]]
    if not w.get("lnam"):
        return {"k=0": EMPTY}
    one = Lists(inputs, IT1_RULES, level, globals_read or {}).give(w["lnam"], 1)
    models = {f"k={k}": times(one, k) for k in am1_design.MODELS_K}
    models["k=1 doubled"] = {tuple((r, 2 * c) for r, c in o): p for o, p in one.items()}
    lnam_ammo = {r for o in one for r, _ in o}
    dnam = w.get("dnam_ammo")
    if dnam and lnam_ammo and lnam_ammo != {dnam}:
        for name, d in list(models.items()):
            if name != "k=0":
                models[name + ", DNAM kind"] = rename(d, {r: dnam for r in lnam_ammo})
    return models


def larger_of_two(inputs, case, level=1):
    """Found after AM1's part A (reported, not judged): the larger (by total count) of two independent draws of the
    weapon's ammunition list. None for a weapon without a list."""
    w = inputs["items"][case["weapon"]]
    if not w.get("lnam"):
        return None
    one = Lists(inputs, IT1_RULES, level, {}).give(w["lnam"], 1)
    out = {}
    for a, pa in one.items():
        for b, pb in one.items():
            o = a if sum(c for _, c in a) >= sum(c for _, c in b) else b
            out[o] = out.get(o, 0) + pa * pb
    return out


def ammo_outcome(entries, inputs, ids, start=None):
    """The ammunition in an inventory as a sorted tuple of (role, count): AMMO forms only, less the start counts
    (GiveRead's holder); and the number of forms the input does not name."""
    start = start or {}
    out, unknown = Counter(), 0
    for form, count in entries:
        if form == 0:
            continue
        role = ids.get(form)
        if role is None:
            unknown += 1
            continue
        if inputs["items"][role].get("type") == "AMMO":
            extra = count - start.get(form, 0)
            if extra > 0:
                out[role] += extra
    return tuple(sorted(out.items())), unknown


def ammo_series(lines, inputs, kind):
    """The valid draws of one ammo call: dict(level, outcomes, with_weapon, invalid, unknown, now=...)."""
    ids = {it["id"]: role for role, it in inputs["items"].items()}
    res = dict(level=None, outcomes=[], invalid=0, unknown=0, weapon_held=[], now=[], start=None, end=None)
    start = {}
    for k, words in lines:
        if k in ("drawstart", "gstart", "pstart"):
            if words == ["none"] or not words or not NUMBER.fullmatch(words[0]):
                res["start"] = "over" if words and words[0] == "over" else "none"
                continue
            res["level"] = int(float(words[0]))
            res["start"] = dict(level=res["level"], time=float(words[1]) if len(words) > 1 and NUMBER.fullmatch(
                words[1]) else None)
            if k == "gstart":
                ent = inventory_words(words[2:], False)
                start = {f: c for f, c in (ent or []) if f}
                res["start_forms"] = len(start)
        elif k in ("drawend", "gend", "pend") and len(words) >= 3:
            res["end"] = dict(draws=int(words[0]), level=int(float(words[1])), time=float(words[2]))
        elif k in ("draw", "give", "pdraw", "pnow"):
            if len(words) < 2 or words[1] == "none" or not INTEGER.fullmatch(words[0]):
                res["invalid"] += 1
                continue
            if k == "draw":
                if len(words) < 4 or not INTEGER.fullmatch(words[1]) or int(words[1]) > 0:
                    res["invalid"] += 1
                    continue
                ent = inventory_words(words[3:], False)
            elif k == "pdraw":
                ent = inventory_words(words[2:], False)
            else:
                ent = inventory_words(words[1:], False)
            if ent is None or any(c <= 0 for f, c in ent if f):
                res["invalid"] += 1
                continue
            o, unknown = ammo_outcome(ent, inputs, ids, start if k == "give" else None)
            if k == "pnow":
                res["now"].append(o)
                continue
            if k == "pdraw":
                res["actor_level"] = int(words[1])
            res["unknown"] += unknown
            res["outcomes"].append(o)
            weapon = inputs["items"][inputs["_case"]["weapon"]]["id"]
            held = sum(c for f, c in ent if f == weapon) - (start.get(weapon, 0) if k == "give" else 0)
            res["weapon_held"].append(held)
    return res


def ordered_goodness(observed, dist):
    """(consistent, p, reason) of ammunition outcomes against an exact distribution, binned in order of the total
    count: IT1's goodness pools every outcome below 5 expected into one bin, which makes a wide count range (a sum of
    many uniform draws) one bin and the test empty. Here outcomes are sorted by (total count, outcome) and cut into
    contiguous bins of at least 5 expected each (the remainder joins the last bin); an outcome of probability 0 rejects,
    as in IT1; P_MIN is IT1's."""
    n = sum(observed.values())
    impossible = [o for o in observed if not dist.get(o)]
    if impossible:
        return False, 0.0, f"{sum(observed[o] for o in impossible)} draws have probability 0"
    support = sorted((o for o, p in dist.items() if p), key=lambda o: (sum(c for _, c in o), o))
    if len(support) == 1:
        return True, 1.0, "one possible outcome, every draw is it"
    bins, cur, e = [], [], 0.0
    for o in support:
        cur.append(o)
        e += float(dist[o]) * n
        if e >= MIN_EXPECTED:
            bins.append(cur)
            cur, e = [], 0.0
    if cur:
        if bins:
            bins[-1].extend(cur)
        else:
            bins.append(cur)
    if len(bins) < 2:
        return True, 1.0, "one bin after binning in count order"
    chi2 = 0.0
    for b in bins:
        ex = sum(float(dist[o]) * n for o in b)
        x = sum(observed.get(o, 0) for o in b)
        chi2 += (x - ex) ** 2 / ex
    p = chi_square_p(chi2, len(bins) - 1)
    return p >= P_MIN, p, f"chi-square {chi2:.3f} on {len(bins) - 1} degrees of freedom, bins in count order"


def judge_ammo(inputs, case, observed, n_valid, level):
    models = ammo_models(inputs, case, level)
    rows = []
    for name, d in models.items():
        ok, p, reason = ordered_goodness(observed, d)
        rows.append(dict(model=name, consistent=ok, p=p, reason=reason))
    consistent = [r["model"] for r in rows if r["consistent"]]
    expect = case.get("expect")
    if n_valid < am1_design.MIN_VALID:
        verdict = "inconclusive"
    elif not consistent:
        verdict = "unexplained"
    elif expect is None:
        verdict = "decided" if len(consistent) == 1 else "several"
    elif expect in consistent:
        verdict = "confirmed" if len(consistent) == 1 else "several"
    else:
        verdict = "corrected"
    return dict(verdict=verdict, expect=expect, consistent=consistent, models=rows)


def ammo_rows(found, reads, inputs):
    out = []
    for r in reads:
        if r.get("question") != "ammo":
            continue
        case = next(c for c in inputs["ammo_cases"] if c["role"] == r["case"])
        s = ammo_series(found.get(r["tag"], []), dict(inputs, _case=case), case["kind"])
        observed = Counter(s["outcomes"])
        level = s["level"] or 1
        if case["kind"] == "start_actor":
            level = s.get("actor_level") or level
        row = dict(tag=r["tag"], case=case["role"], kind=case["kind"], count=case.get("count", 1),
                   planned=r["draws"], valid=len(s["outcomes"]), invalid=s["invalid"], unknown_forms=s["unknown"],
                   level=level, weapon_has_lnam=bool(inputs["items"][case["weapon"]].get("lnam")),
                   with_weapon=sum(1 for h in s["weapon_held"] if h > 0),
                   with_ammo=sum(1 for o in s["outcomes"] if o),
                   ammo_totals={str(k): v for k, v in sorted(Counter(sum(c for _, c in o) for o in s["outcomes"]).items())},
                   ammo_kinds=sorted({role for o in s["outcomes"] for role, _ in o}))
        if s["now"]:
            row["at_once"] = dict(reads=len(s["now"]), with_ammo=sum(1 for o in s["now"] if o),
                                  same_as_one_second_later=sum(1 for a, b in zip(s["now"], s["outcomes"]) if a == b))
        if s["start"] in (None, "none", "over"):
            row.update(verdict="no answer", reason={None: "no start line", "none": "holder or form missing",
                                                    "over": "the holder started with more than 256 forms"}[s["start"]])
        else:
            row.update(judge_ammo(inputs, case, observed, len(s["outcomes"]), level))
            larger = larger_of_two(inputs, case, level)
            if larger is not None and len(s["outcomes"]) >= am1_design.MIN_VALID:
                ok, p, reason = ordered_goodness(observed, larger)
                row["after_the_run"] = {"larger of two draws": dict(consistent=ok, p=p, reason=reason)}
        out.append(row)
    return out


def ammo_claims(rows):
    """Row 4's four claims (docs/am1.md): each confirmed when every case of its kind is confirmed with the expected
    model, corrected when any case is corrected (numbers published), inconclusive otherwise."""
    def claim(sel):
        rs = [r for r in rows if sel(r)]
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
    return {
        "direct gift to a container: one draw of LNAM": claim(lambda r: r["kind"] == "direct" and r["count"] == 1
                                                              and r["weapon_has_lnam"]),
        "weapon without LNAM: no ammunition": claim(lambda r: not r["weapon_has_lnam"]),
        "weapon from a list: two draws of LNAM": claim(lambda r: r["kind"] == "listed" and r["weapon_has_lnam"]),
        "open cases (gift of 2, player, actor, starts)": claim(lambda r: r.get("expect") is None
                                                               and r["weapon_has_lnam"]),
    }


# ---------------------------------------------------------------------------- the lists (row 7)

def draws_of(lines, inputs):
    """Outcomes (sorted (role, count) tuples over every form) of one Draws call, IT1's validity rules."""
    ids = {it["id"]: role for role, it in inputs["items"].items()}
    res = dict(level=None, outcomes=[], invalid=0, unknown=0)
    for k, words in lines:
        if k == "drawstart" and words and words != ["none"] and NUMBER.fullmatch(words[0]):
            res["level"] = int(float(words[0]))
        elif k == "draw":
            if len(words) < 4 or not INTEGER.fullmatch(words[1]) or int(words[1]) > 0:
                res["invalid"] += 1
                continue
            ent = inventory_words(words[3:], False)
            if ent is None or any(c <= 0 for _, c in ent):
                res["invalid"] += 1
                continue
            out = Counter()
            for f, c in ent:
                if f:
                    out[ids.get(f, "unknown")] += c
                    res["unknown"] += f not in ids
            res["outcomes"].append(tuple(sorted(out.items())))
    return res


def judge_list(inputs, role, observed, level, globals_read, lvlg_variants=("replaces",)):
    rows = []
    for g in lvlg_variants:
        for m in am1_design.LVLM_VARIANTS:
            d = Lists(inputs, dict(b10="chance_none_to_100", lvlg=g, lvlm=m), level, globals_read).give(role, 1)
            ok, p, reason = goodness(observed, d)
            rows.append(dict(lvlg=g, lvlm=m, consistent=ok, p=p, reason=reason))
    return rows


def global_values(found, reads):
    """case -> [(read index, value)] of every GlobalValue read."""
    out = {}
    for n, r in enumerate(reads):
        if r.get("question") == "global":
            lines = found.get(r["tag"], [])
            v = float(lines[0][1][0]) if lines and lines[0][0] == "global" and lines[0][1] and NUMBER.fullmatch(
                lines[0][1][0]) else None
            out.setdefault(r["case"], []).append((n, r["phase"], v))
    return out


def list_rows(found, reads, inputs):
    gv = global_values(found, reads)
    gcase = {g["role"]: g for g in inputs.get("global_cases", [])}
    start_globals = {}
    for role, vals in gv.items():
        first = next((v for _, ph, v in vals if ph == "start" and v is not None), None)
        if first is not None:
            start_globals[gcase[role]["global"]] = first
    out = []
    for n, r in enumerate(reads):
        if r.get("question") not in ("lvlm", "global_draws"):
            continue
        s = draws_of(found.get(r["tag"], []), inputs)
        observed = Counter(s["outcomes"])
        level = s["level"] or 1
        globals_read = dict(start_globals)
        row = dict(tag=r["tag"], question=r["question"], case=r["case"], list=r["list"], planned=r["draws"],
                   valid=len(s["outcomes"]), invalid=s["invalid"], unknown_forms=s["unknown"], level=level,
                   empty=sum(1 for o in s["outcomes"] if not o),
                   items_per_draw={str(k): v for k, v in sorted(Counter(sum(c for _, c in o)
                                                                       for o in s["outcomes"]).items())})
        lvlg_variants = ("replaces",)
        if r["question"] == "global_draws":
            g = gcase[r["case"]]
            before = [v for i, ph, v in gv.get(r["case"], []) if i < n]
            value = before[-1] if before else None
            row.update(asked=r.get("value"), read_back=value, record_value=g.get("record_value"))
            if value is None:
                row.update(verdict="not judged", reason="the global was not read before the draws")
                out.append(row)
                continue
            globals_read[g["global"]] = value
            row["changed"] = value != g.get("record_value")
            lvlg_variants = am1_design.LVLG_VARIANTS
        if len(s["outcomes"]) < am1_design.MIN_VALID:
            row.update(verdict="inconclusive", reason="fewer valid draws than the minimum")
            out.append(row)
            continue
        judged = judge_list(inputs, r["list"], observed, level, globals_read, lvlg_variants)
        row["variants"] = judged
        after = {}
        for g in lvlg_variants:
            d = Lists(inputs, dict(b10="chance_none_to_100", lvlg=g, lvlm="first_forms"), level,
                      globals_read).give(r["list"], 1)
            ok, p, reason = goodness(observed, d)
            after[f"lvlg={g}, lvlm=first_forms"] = dict(consistent=ok, p=round(p, 6), reason=reason)
        row["after_the_run"] = after
        row["consistent"] = [f"lvlg={x['lvlg']}, lvlm={x['lvlm']}" for x in judged if x["consistent"]]
        lst = inputs["lists"][r["list"]]
        row["has_lvlm"] = bool(lst.get("lvlm")) and bool(lst["lvlf"] & 4)
        out.append(row)
    return out


def list_claims(rows):
    """Row 7's verdicts (docs/am1.md):
    - LVLM: over every judged draw case of a use-all list with LVLM (with LVLG at the runtime value), each variant is
      consistent everywhere or rejected somewhere; `first_gave` confirmed when it alone is consistent everywhere,
      corrected when another alone is, unexplained when none is, inconclusive when several are.
    - LVLG: over every judged case at a changed value, `replaces` (the runtime value) confirmed when it is consistent
      everywhere (with some LVLM variant) and `record` and `ignored` are each rejected somewhere."""
    judged = [r for r in rows if r.get("variants")]
    lvlm = [r for r in judged if r.get("has_lvlm")]
    out = {}
    if lvlm:
        ok = {m: all(any(x["consistent"] for x in r["variants"] if x["lvlm"] == m and x["lvlg"] == "replaces")
                     for r in lvlm) for m in am1_design.LVLM_VARIANTS}
        everywhere = [m for m, v in ok.items() if v]
        if everywhere == ["first_gave"]:
            v = "confirmed"
        elif len(everywhere) == 1:
            v = "corrected"
        elif not everywhere:
            v = "unexplained"
        else:
            v = "inconclusive"
        out["lvlm first_gave"] = dict(verdict=v, consistent_everywhere=everywhere, cases=len(lvlm))
    if lvlm:
        out["after the run: lvlm first_forms (reported, not judged)"] = dict(
            consistent_everywhere=all(r["after_the_run"]["lvlg=replaces, lvlm=first_forms"]["consistent"]
                                      for r in lvlm), cases=len(lvlm))
    changed = [r for r in judged if r["question"] == "global_draws" and r.get("changed")]
    if changed:
        ok = {g: all(any(x["consistent"] for x in r["variants"] if x["lvlg"] == g) for r in changed)
              for g in am1_design.LVLG_VARIANTS}
        if ok["replaces"] and not ok["record"] and not ok["ignored"]:
            v = "confirmed"
        elif not ok["replaces"] and (ok["record"] or ok["ignored"]):
            v = "corrected"
        elif not any(ok.values()):
            v = "unexplained"
        else:
            v = "inconclusive"
        out["lvlg runtime value replaces LVLD"] = dict(verdict=v, consistent_everywhere=[g for g, x in ok.items() if x],
                                                       cases=len(changed))
        after = {g: all(r["after_the_run"][f"lvlg={g}, lvlm=first_forms"]["consistent"] for r in changed)
                 for g in am1_design.LVLG_VARIANTS}
        out["after the run: lvlg with lvlm first_forms (reported, not judged)"] = dict(
            consistent_everywhere=[g for g, x in after.items() if x], cases=len(changed))
    else:
        out["lvlg runtime value replaces LVLD"] = dict(verdict="not judged",
                                                       reason="no draws at a global value other than the record's")
    return out


# ---------------------------------------------------------------------------- power (docs/am1.md), before the runs

def _sample(d, n, rng):
    os_, ps = zip(*[(o, float(p)) for o, p in d.items() if p])
    return Counter(rng.choices(os_, ps, k=n))


def power(models, n, sims=40, seed=1, test=None):
    """(truth, other) -> share of simulated samples of n draws from `truth` in which the test (IT1's goodness for the
    lists, ordered_goodness for the ammunition) rejects `other`."""
    test = test or goodness
    rng = random.Random(seed)
    out = {}
    for t, dt in models.items():
        for a, da in models.items():
            if a == t:
                continue
            out[(t, a)] = sum(not test(_sample(dt, n, rng), da)[0] for _ in range(sims)) / sims
    return out


# ---------------------------------------------------------------------------- the run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag; decision rules in docs/am1.md",
                  part=experiment["part"], design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=experiment["part"] == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-am1.json", result)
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
    changes = []
    for r in reads:
        if r.get("question") == "change":
            lines = found.get(r["tag"], [])
            changes.append(dict(case=r["case"], value=r["value"], line=[lines[0][0]] + lines[0][1] if lines else None))
    if changes:
        result["changes"] = changes
    gv = global_values(found, reads)
    if gv:
        result["globals"] = {role: [dict(phase=ph, value=v) for _, ph, v in vals] for role, vals in gv.items()}
    ammo = ammo_rows(found, reads, inputs)
    if ammo:
        result["ammo"] = ammo
        result["ammo_claims"] = ammo_claims(ammo)
    lists = list_rows(found, reads, inputs)
    if lists:
        for row in lists:
            for x in row.get("variants", []):
                x["p"] = round(x["p"], 6)
        result["lists"] = lists
        result["list_claims"] = list_claims(lists)
    write_json(run / "analysis-am1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_am1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    ammo = {r["case"]: r["verdict"] for r in a.get("ammo", [])}
    lists = {f"{r['case']}{'' if r.get('read_back') is None else '@' + format(r['read_back'], 'g')}": r.get("verdict") or
             ",".join(x.split("lvlm=")[1] for x in r.get("consistent", []) if "lvlg=replaces" in x) or "none"
             for r in a.get("lists", [])}
    claims = {k: v["verdict"] for k, v in {**a.get("ammo_claims", {}), **a.get("list_claims", {})}.items()
              if "verdict" in v}
    print(f"AM1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; ammo {ammo}; "
          f"lists {lists}; claims {claims}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
