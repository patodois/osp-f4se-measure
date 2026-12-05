#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""IT1 analysis (docs/it1.md): the probe's log, the snapshots and (part B) the
node dumps of one part, read into numbers and the verdicts of the decision
rules fixed in docs/it1.md.

    python3 tools/analyze_it1.py RUN

Writes RUN/analysis-it1.json. Items, lists, cases and holders appear by their
roles in the private input; the form IDs the probe writes are mapped back to
roles (an ID the input does not name is kept as `unknown`, counted).
"""
from collections import Counter
from fractions import Fraction
import hashlib
import itertools
import json
import math
from pathlib import Path
import re
import sys

from analysis_common import load_run
from experiment_core import write_json

MIN_DRAWS = 150
P_MIN = 0.001
MIN_EXPECTED = 5.0
SLOWER = 0.9
PROBE_LINE = re.compile(r"\bosp ([a-z][a-z0-9]{0,15}) ([a-z]+)((?: \S+)*)\s*$", re.I)
INTEGER = re.compile(r"-?[0-9]+")
NUMBER = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?")
PLAYER_FORM = 0x14
MAX_DEPTH = 16


# ---------------------------------------------------------------------------- the probe's lines

def probe_lines(text):
    """tag -> [(kind, words)] in log order (a tag may write many lines)."""
    found = {}
    for line in text.splitlines():
        m = PROBE_LINE.search(line)
        if m:
            found.setdefault(m.group(1).casefold(), []).append((m.group(2).casefold(), m.group(3).split()))
    return found


def inventory_words(words, worn):
    """[(form, count[, equipped])] from `N ID COUNT [EQ]...`, or None when malformed."""
    if words == ["-1"]:
        return []  # no array: the pilot showed GetInventoryItems gives none for a holder that holds nothing
    if not words or not INTEGER.fullmatch(words[0]):
        return None
    n, width = int(words[0]), 3 if worn else 2
    if n < 0 or len(words) != 1 + n * width or not all(INTEGER.fullmatch(w) for w in words[1:]):
        return None
    values = [int(w) for w in words[1:]]
    return [tuple(values[i:i + width]) for i in range(0, len(values), width)]


def form_roles(inputs):
    """Load-order form ID -> item role (the input's plugin is the first master: index 0)."""
    return {it["id"]: role for role, it in inputs["items"].items()}


def outcome_of(entries, roles):
    """The outcome as a sorted tuple of (role, count); unknown forms as `unknown:<n>`
    (an index of the unknown form, never its ID)."""
    out = Counter()
    for form, count in entries:
        if form == 0 or count <= 0:
            continue
        out[roles.get(form, "unknown")] += count
    return tuple(sorted(out.items()))


def draw_series(lines, roles):
    """One Draws or Spawns call's draws: dict(start, end, draws=[outcome], invalid, left_not_empty)."""
    result = dict(start=None, end=None, draws=[], invalid=0, left_not_empty=0, unknown_forms=0, values=[])
    for kind, words in lines:
        if kind == "drawstart" and words != ["none"] and len(words) >= 2:
            result["start"] = dict(level=int(float(words[0])), time=float(words[1]))
        elif kind == "drawend" and len(words) >= 3:
            result["end"] = dict(draws=int(words[0]), level=int(float(words[1])), time=float(words[2]))
        elif kind == "draw":
            if len(words) < 4 or not INTEGER.fullmatch(words[1]):
                result["invalid"] += 1
                continue
            entries = inventory_words(words[3:], False)
            if entries is None or any(c <= 0 for _, c in entries):
                result["invalid"] += 1
                continue
            if int(words[1]) > 0:  # -1: no array (the pilot: an empty container gives none), 0: empty
                result["left_not_empty"] += 1
                continue
            result["unknown_forms"] += sum(1 for f, _ in entries if f not in roles)
            result["draws"].append(outcome_of(entries, roles))
            result["values"].append(float(words[2]) if NUMBER.fullmatch(words[2]) else None)
    return result


# ---------------------------------------------------------------------------- the list evaluator

DEFAULT = dict(level="player", b10="ignored", lvlg="ignored", count="flag", lvlm="ignored")


def _add(a, b):
    out = Counter(dict(a))
    for k, v in b:
        out[k] += v
    return tuple(sorted((k, v) for k, v in out.items() if v))


def _scale(outcome, n):
    return tuple((k, v * n) for k, v in outcome)


def convolve(d1, d2):
    out = {}
    for o1, p1 in d1.items():
        for o2, p2 in d2.items():
            o = _add(o1, o2)
            out[o] = out.get(o, 0) + p1 * p2
    return out


def mix(parts):
    """Sum of (weight, distribution)."""
    out = {}
    for w, d in parts:
        if not w:
            continue
        for o, p in d.items():
            out[o] = out.get(o, 0) + w * p
    return out


EMPTY = {(): Fraction(1)}


class Evaluator:
    """Exact outcome distributions of a list given N times under one variant (docs/it1.md, decision rule 1)."""

    def __init__(self, inputs, variant, level, globals_read=None):
        self.inputs, self.v, self.level = inputs, dict(DEFAULT, **variant), level
        self.globals_read = globals_read or {}
        zone = inputs.get("save_place") or {}
        if self.v["level"] == "zone" and zone:
            self.level = max(zone.get("zone_min_level", 1), min(zone.get("zone_max_level", level) or level, level))
        self.memo = {}

    def chance_none(self, lst):
        if self.v["lvlg"] == "replaces" and lst.get("lvlg"):
            value = self.globals_read.get(lst["lvlg"]["id"], lst["lvlg"].get("record_value"))
            return Fraction(min(100, max(0, int(round(value))))) / 100
        return Fraction(min(100, lst["lvld"])) / 100

    def entry_none(self, e):
        b = e["b10"]
        if not b or self.v["b10"] == "ignored":
            return Fraction(0)
        if b > 100:
            return Fraction(1) if self.v["b10"] == "chance_none" else Fraction(0)
        return Fraction(b, 100)

    def entry(self, e, depth):
        if "item" in e:
            given = {((e["item"], e["count"]),): Fraction(1)} if e["count"] > 0 else EMPTY
        else:
            given = self.give(e["list"], e["count"], depth + 1)
        q = self.entry_none(e)
        return mix([(1 - q, given), (q, EMPTY)]) if q else given

    def eligible(self, lst):
        under = [e for e in lst["entries"] if e["level"] <= self.level]
        if not under:
            return []
        if lst["lvlf"] & 1:
            return under
        top = max(e["level"] for e in under)
        return [e for e in under if e["level"] == top]

    def round(self, role, depth):
        if depth > MAX_DEPTH:
            raise ValueError("lists nest deeper than 16")
        key = (role, depth)
        if key in self.memo:
            return self.memo[key]
        lst = self.inputs["lists"][role]
        eligible = self.eligible(lst)
        if not eligible:
            result = EMPTY
        elif lst["lvlf"] & 4:
            dists = [self.entry(e, depth) for e in eligible]
            m = lst.get("lvlm") or 0
            if m and self.v["lvlm"] == "pick_first" and m < len(dists):
                subsets = list(itertools.combinations(range(len(dists)), m))
                parts = []
                for s in subsets:
                    d = EMPTY
                    for i in s:
                        d = convolve(d, dists[i])
                    parts.append((Fraction(1, len(subsets)), d))
                result = mix(parts)
            elif m and self.v["lvlm"] == "first" and m < len(dists):
                result = EMPTY
                for d in dists[:m]:
                    result = convolve(result, d)
            elif m and self.v["lvlm"] == "cap_after" and m < len(dists):
                result = self.cap_after(dists, m)
            else:
                result = EMPTY
                for d in dists:
                    result = convolve(result, d)
        else:
            n = len(eligible)
            result = mix([(Fraction(1, n), self.entry(e, depth)) for e in eligible])
        none = self.chance_none(lst)
        if none:
            result = mix([(1 - none, result), (none, EMPTY)])
        self.memo[key] = result
        return result

    @staticmethod
    def cap_after(dists, m):
        """Every entry evaluated; when more than m gave something, a uniform m of those kept."""
        out = {}
        for combo in itertools.product(*[list(d.items()) for d in dists]):
            p = Fraction(1)
            for _, q in combo:
                p *= q
            if not p:
                continue
            given = [o for o, _ in combo if o]
            if len(given) <= m:
                subsets = [given]
            else:
                subsets = [list(s) for s in itertools.combinations(given, m)]
            for s in subsets:
                o = ()
                for x in s:
                    o = _add(o, x)
                out[o] = out.get(o, 0) + p / len(subsets)
        return out

    def give(self, role, n, depth=0):
        lst = self.inputs["lists"][role]
        one = self.round(role, depth)
        rounds = bool(lst["lvlf"] & 2) if self.v["count"] == "flag" else self.v["count"] == "rounds"
        if n == 1:
            return one
        if rounds:
            result = EMPTY
            for _ in range(n):
                result = convolve(result, one)
            return result
        return {_scale(o, n): p for o, p in one.items()}


def tree(inputs, role, seen=None):
    """Every list in a list's tree (itself included)."""
    seen = set() if seen is None else seen
    if role in seen:
        return seen
    seen.add(role)
    for e in inputs["lists"][role]["entries"]:
        if "list" in e:
            tree(inputs, e["list"], seen)
    return seen


def variants(inputs, case, level):
    """Every combination of the variants that can matter for a case at a level (H0 first)."""
    lists = [inputs["lists"][r] for r in tree(inputs, case["list"])]
    zone = inputs.get("save_place") or {}
    knobs = {}
    if zone and not (zone.get("zone_min_level", 1) <= level <= (zone.get("zone_max_level") or level)):
        knobs["level"] = ["player", "zone"]
    if any(e["b10"] for l in lists for e in l["entries"]):
        knobs["b10"] = ["ignored", "chance_none", "chance_none_to_100"]
    if any(l.get("lvlg") for l in lists):
        knobs["lvlg"] = ["ignored", "replaces"]
    if case["count"] > 1 or any(e["count"] > 1 and "list" in e for l in lists for e in l["entries"]):
        knobs["count"] = ["flag", "rounds", "multiply"]
    if any(l.get("lvlm") and l["lvlf"] & 4 for l in lists):
        knobs["lvlm"] = ["ignored", "pick_first", "cap_after", "first"]
    names = sorted(knobs)
    out = []
    for values in itertools.product(*[knobs[k] for k in names]):
        out.append(dict(zip(names, values)))
    return out


def variant_name(v):
    changed = {k: x for k, x in v.items() if DEFAULT.get(k) != x}
    return "H0" if not changed else ", ".join(f"{k}={x}" for k, x in sorted(changed.items()))


# ---------------------------------------------------------------------------- statistics

def upper_gamma_regularized(a, x):
    """Q(a, x) = Gamma(a, x) / Gamma(a), by series or continued fraction (Numerical Recipes' method)."""
    if x <= 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:
        term, total, n = 1.0 / a, 1.0 / a, a
        for _ in range(10000):
            n += 1
            term *= x / n
            total += term
            if abs(term) < abs(total) * 1e-15:
                break
        return max(0.0, 1.0 - total * math.exp(-x + a * math.log(x) - gln))
    b, c, d = x + 1 - a, 1e300, 1 / (x + 1 - a)
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return min(1.0, math.exp(-x + a * math.log(x) - gln) * h)


def chi_square_p(chi2, df):
    return 1.0 if df <= 0 else upper_gamma_regularized(df / 2, chi2 / 2)


def pooled_bins(expected):
    """Bins of outcomes: each with expected >= 5 alone, the rest pooled (merged with the
    smallest bin when the pool is still below 5). expected: outcome -> expected count."""
    big = [[o] for o, e in sorted(expected.items(), key=lambda kv: -kv[1]) if e >= MIN_EXPECTED]
    small = [o for o, e in expected.items() if e < MIN_EXPECTED]
    if small:
        if sum(expected[o] for o in small) >= MIN_EXPECTED or not big:
            big.append(small)
        else:
            smallest = min(big, key=lambda b: sum(expected[o] for o in b))
            smallest.extend(small)
    return big


def goodness(observed, dist):
    """(consistent, p, reason) of observed outcomes (Counter) against an exact distribution."""
    n = sum(observed.values())
    impossible = [o for o in observed if not dist.get(o)]
    if impossible:
        return False, 0.0, f"{sum(observed[o] for o in impossible)} draws have probability 0"
    support = [o for o, p in dist.items() if p]
    if len(support) == 1:
        return True, 1.0, "one possible outcome, every draw is it"
    expected = {o: float(dist[o]) * n for o in support}
    bins = pooled_bins(expected)
    if len(bins) < 2:
        return True, 1.0, "one bin after pooling"
    chi2 = 0.0
    for b in bins:
        e = sum(expected[o] for o in b)
        x = sum(observed.get(o, 0) for o in b)
        chi2 += (x - e) ** 2 / e
    p = chi_square_p(chi2, len(bins) - 1)
    return p >= P_MIN, p, f"chi-square {chi2:.3f} on {len(bins) - 1} degrees of freedom"


def homogeneity(a, b):
    """(same, p) of two samples of outcomes, pooled as goodness() pools against their joint frequencies."""
    na, nb = sum(a.values()), sum(b.values())
    if not na or not nb:
        return None, None
    joint = {o: (a.get(o, 0) + b.get(o, 0)) / (na + nb) for o in set(a) | set(b)}
    bins = pooled_bins({o: p * min(na, nb) for o, p in joint.items()})
    if len(bins) < 2:
        return True, 1.0
    chi2 = 0.0
    for bset in bins:
        p = sum(joint[o] for o in bset)
        for sample, n in ((a, na), (b, nb)):
            e = p * n
            x = sum(sample.get(o, 0) for o in bset)
            chi2 += (x - e) ** 2 / e
    p = chi_square_p(chi2, len(bins) - 1)
    return p >= P_MIN, p


# ---------------------------------------------------------------------------- 1. draws

def judge_case(inputs, case, level, observed, globals_read, count_draws):
    rows = []
    for v in variants(inputs, case, level):
        dist = Evaluator(inputs, v, level, globals_read).give(case["list"], case["count"])
        ok, p, reason = goodness(observed, dist)
        rows.append(dict(variant=variant_name(v), consistent=ok, p=p, reason=reason, outcomes=len(dist)))
    h0 = Evaluator(inputs, {}, level, globals_read).give(case["list"], case["count"])
    if count_draws < MIN_DRAWS:
        verdict = "inconclusive"
    elif rows[0]["consistent"]:
        verdict = "confirmed"
    elif any(r["consistent"] for r in rows):
        verdict = "corrected"
    else:
        verdict = "unexplained"
    table = []
    for o in sorted(set(observed) | {o for o, p in h0.items() if p}, key=lambda o: (-observed.get(o, 0), o)):
        table.append(dict(outcome=[list(x) for x in o], observed=observed.get(o, 0),
                          h0_probability=float(h0.get(o, 0))))
    return dict(verdict=verdict, variants=rows, consistent=[r["variant"] for r in rows if r["consistent"]],
                distribution=table)


def draws(found, reads, inputs, globals_read):
    roles = form_roles(inputs)
    cases = {c["role"]: c for c in inputs["cases"]}
    out = []
    for r in reads:
        if r["question"] not in ("draws", "spawns"):
            continue
        s = draw_series(found.get(r["tag"], []), roles)
        case = cases[r["case"]]
        row = dict(tag=r["tag"], question=r["question"], case=r["case"], phase=r["phase"], planned=r["draws"],
                   valid=len(s["draws"]), invalid=s["invalid"], left_not_empty=s["left_not_empty"],
                   unknown_forms=s["unknown_forms"], start=s["start"], end=s["end"])
        if s["start"] and s["end"] and s["end"]["draws"]:
            row["seconds_per_draw"] = (s["end"]["time"] - s["start"]["time"]) / s["end"]["draws"]
        if not s["start"]:
            row.update(verdict="inconclusive", reason="no drawstart line")
        elif s["end"] and s["end"]["level"] != s["start"]["level"]:
            row.update(verdict="not judged", reason="the player's level changed during the draws")
        else:
            level = s["start"]["level"]
            row["level"] = level
            row.update(judge_case(inputs, case, level, Counter(s["draws"]), globals_read, len(s["draws"])))
        row["_observed"] = Counter(s["draws"])
        out.append(row)
    # Spawns against the same case's draws at the same level.
    for row in out:
        if row["question"] != "spawns":
            continue
        twin = next((x for x in out if x["question"] == "draws" and x["case"] == row["case"]
                     and x.get("level") == row.get("level")), None)
        if twin:
            same, p = homogeneity(row["_observed"], twin["_observed"])
            row["same_as_draws"] = dict(tag=twin["tag"], same=same, p=p)
    for row in out:
        del row["_observed"]
    return out


def field_effects(inputs, rows):
    """For each undocumented field: the judged cases whose lists have it, and their verdicts."""
    cases = {c["role"]: c for c in inputs["cases"]}
    has = {"lvlm": lambda l: bool(l.get("lvlm")), "lvlg": lambda l: bool(l.get("lvlg")),
           "llkc": lambda l: bool(l.get("llkc")), "lvsg": lambda l: bool(l.get("lvsg")),
           "onam": lambda l: bool(l.get("onam")), "lvlo_byte10": lambda l: any(e["b10"] for e in l["entries"])}
    out = {}
    for field, test in has.items():
        seen = []
        for row in rows:
            if row["question"] != "draws" or "verdict" not in row:
                continue
            lists = [inputs["lists"][r] for r in tree(inputs, cases[row["case"]]["list"])]
            if any(test(l) for l in lists):
                seen.append(dict(case=row["case"], level=row.get("level"), verdict=row["verdict"],
                                 consistent=row.get("consistent", [])))
        judged = [s for s in seen if s["verdict"] in ("confirmed", "corrected", "unexplained")]
        if not judged:
            effect = "not judged"
        elif all(s["verdict"] == "confirmed" for s in judged):
            effect = "no effect seen on the counts"
        else:
            effect = "changes the draw"
        out[field] = dict(effect=effect, cases=seen)
    return out


# ---------------------------------------------------------------------------- 2. start inventories

def held(entries, roles, worn):
    """role -> (count, equipped or None)."""
    out = {}
    for e in entries:
        role = roles.get(e[0], "unknown")
        count, eq = out.get(role, (0, 0))
        out[role] = (count + e[1], max(eq, e[2]) if worn else None)
    return out


def expected_fixed(spec):
    """role -> (count, worn) of a holder's records without lists; lists listed apart."""
    fixed, lists = {}, []
    for e in spec.get("cnto", []):
        if "item" in e:
            c, w = fixed.get(e["item"], (0, False))
            fixed[e["item"]] = (c + e["count"], w)
        else:
            lists.append(e)
    for e in spec.get("outfit", []):
        if "item" in e:
            c, w = fixed.get(e["item"], (0, False))
            fixed[e["item"]] = (c + 1, True)
        else:
            lists.append(dict(list=e["list"], count=1, worn=True))
    return fixed, lists


def compare_holder(inputs, spec, got, actor, globals_read):
    fixed, lists = expected_fixed(spec)
    reasons = []
    rest = {r: c for r, (c, _) in got.items()}
    for role, (count, worn) in fixed.items():
        c, eq = got.get(role, (0, 0))
        if c < count:
            reasons.append(f"{role}: {c} held, {count} expected")
        if actor and worn and eq != 1:
            reasons.append(f"{role}: not worn")
        rest[role] = rest.get(role, 0) - count
    rest = tuple(sorted((r, c) for r, c in rest.items() if c))
    if lists:
        dist = EMPTY
        for e in lists:
            dist = convolve(dist, Evaluator(inputs, {}, 1, globals_read).give(e["list"], e["count"]))
        if not dist.get(rest):
            reasons.append("what the lists gave is not a possible outcome: " + json.dumps(rest))
    elif rest:
        reasons.append("extra or missing: " + json.dumps(rest))
    if actor:
        for role, (c, eq) in got.items():
            if eq == 1 and not fixed.get(role, (0, False))[1] and not lists:
                reasons.append(f"{role}: worn, not in the outfit")
    return dict(agrees=not reasons, reasons=reasons)


def start(found, reads, inputs, globals_read, snapshots):
    roles = form_roles(inputs)
    out = dict(holders={}, verdicts={})
    for r in reads:
        if r["question"] != "start" or "holder" not in r:
            continue
        lines = found.get(r["tag"], [])
        row = dict(holder=r["holder"])
        spec = inputs["start"]["player"] if r["holder"] == "player" else inputs["start"]["holders"][r["holder"]]
        found_line = next((w for k, w in lines if k == "found"), None)
        if found_line is not None:
            # Found by base and position: the reference must be the record's own (its load-order ID is the
            # record's ID: the input's plugin is the first master).
            row["found_record"] = (found_line != ["none"] and INTEGER.fullmatch(found_line[0]) is not None
                                   and (spec.get("placed") or int(found_line[0]) == spec["id"]))
            row["placed"] = bool(spec.get("placed"))
        inventory = next((w for k, w in lines if k == "inventory"), None)
        if inventory is None or inventory == ["none"] or row.get("found_record") is False:
            row.update(read=False)
            out["holders"][r["holder"]] = row
            out["verdicts"][r["holder"]] = "not read"
            continue
        words = inventory
        actor = words[0] == "1"
        entries = inventory_words(words[3:], actor)
        if entries is None:
            row.update(read=False, reason="malformed line")
            out["holders"][r["holder"]] = row
            continue
        got = held(entries, roles, actor)
        row.update(read=True, actor=actor, weight=float(words[1]), value=float(words[2]),
                   items={k: dict(count=c, equipped=e) for k, (c, e) in sorted(got.items())},
                   unknown_forms=sum(1 for e in entries if e[0] not in roles))
        # Added after part B's run (reported, not judged): a container's weight and value against the sums its
        # record's fixed entries give (count x record weight, count x record value), when every entry's are read;
        # and a listing with no array while weight or value is not zero marks the listing as blind (the script
        # extender's GetInventoryItems listed no form for the containers never opened).
        if not actor and spec.get("cnto"):
            fixed = [(inputs["items"][e["item"]], e["count"]) for e in spec["cnto"] if "item" in e]
            if fixed and all(it.get("weight") is not None and it.get("value") is not None for it, _ in fixed):
                w = sum(it["weight"] * n for it, n in fixed)
                v = sum(it["value"] * n for it, n in fixed)
                row["records_sum"] = dict(weight=w, value=v, weight_agrees=abs(w - row["weight"]) <= 0.01 * max(1, w),
                                          value_agrees=abs(v - row["value"]) < 0.5,
                                          only_fixed_entries=len(fixed) == len(spec["cnto"]))
            if words[3] == "-1" and (row["weight"] or row["value"]):
                row["listing_blind"] = True
        if row.get("listing_blind"):
            row.update(verdict="not listed", reason="no form listed while weight or value is not zero")
        elif spec.get("templated"):
            own = compare_holder(inputs, spec, got, actor, globals_read)
            tpl = compare_holder(inputs, spec["template"], got, actor, globals_read) if spec.get("template") else None
            row.update(own_record=own, template=tpl,
                       verdict="template" if tpl and tpl["agrees"] and not own["agrees"] else
                       "own record" if own["agrees"] and not (tpl and tpl["agrees"]) else
                       "both" if own["agrees"] else "neither")
        else:
            c = compare_holder(inputs, spec, got, actor, globals_read)
            row.update(c, verdict="agrees" if c["agrees"] else "differs")
        if r["holder"] == "player":
            weight = sum(inputs["items"][k]["weight"] * v["count"] for k, v in row["items"].items()
                         if k in inputs["items"] and inputs["items"][k].get("weight") is not None)
            row.update(engine_weight=weight, engine_test=dict(items=2, worn=2, weight=1.0),
                       items_held=len(got), worn=sum(1 for _, e in got.values() if e == 1))
            cw = snapshot_value(snapshots.get("start"), inputs["actor_values"]["carry_weight"])
            row.update(carry_weight_snapshot=cw, carry_weight_engine=210.0)
        out["holders"][r["holder"]] = row
        out["verdicts"][r["holder"]] = row.get("verdict")
    return out


def snapshot_rows(snapshot):
    return [r for r in (snapshot or {}).get("player", {}).get("actor_values", [])]


def snapshot_value(snapshot, av, field="current"):
    for row in snapshot_rows(snapshot):
        fid = row.get("form_id")
        if isinstance(fid, str) and re.fullmatch(r"[0-9A-Fa-f]{1,8}", fid) and int(fid, 16) == av["id"]:
            value = row.get(field)
            return float(value) if type(value) in (int, float) else None
        if row.get("editor_id") and av.get("editor_id") and str(row["editor_id"]).casefold() == av["editor_id"].casefold():
            value = row.get(field)
            return float(value) if type(value) in (int, float) else None
    return None


# ---------------------------------------------------------------------------- 3. encumbrance

def burden(words):
    return dict(weight=float(words[0]), carry=float(words[1]), over=int(float(words[2])))


def encumbrance(found, reads, snapshots, plan, run):
    states = []
    for r in reads:
        if r["question"] != "encumbrance":
            continue
        lines = [w for k, w in found.get(r["tag"], []) if k == "fill"]
        row = dict(state=r["state"], offset=r["offset"])
        if not lines or lines[0] == ["none"] or len(lines[0]) != 11:
            row.update(read=False)
        else:
            w = lines[0]
            row.update(read=True, item_weight=float(w[0]), units=int(w[1]), before=burden(w[2:5]),
                       after=burden(w[5:8]), later=burden(w[8:11]))
            row["weight_minus_carry"] = row["later"]["weight"] - row["later"]["carry"]
        states.append(row)
    out = dict(states=states)
    # Actor values that change between the state snapshots.
    snaps = {s["state"]: snapshots.get(f"enc{s['state']}") for s in states}
    changed = []
    keyed = {}
    for k, snap in snaps.items():
        for row in snapshot_rows(snap):
            key = row.get("form_id") or row.get("editor_id")
            keyed.setdefault(key, {})[k] = row.get("current")
    for key, values in sorted(keyed.items(), key=lambda kv: str(kv[0])):
        if len(set(json.dumps(v) for v in values.values())) > 1:
            changed.append(dict(actor_value=key, values=values))
    out["snapshot_actor_values_changed"] = changed
    movement = (plan["experiment"] or {}).get("movement")
    if movement and run is not None:
        import analyze_m1
        _, events, dumps, _ = analyze_m1.load(run)
        rows = analyze_m1.segments(movement, events, dumps)
        speeds = {}
        for s in states:
            sp = analyze_m1.speed(rows, f"state{s['state']}")
            speeds[s["state"]] = sp
            s["speed"] = sp
        base = speeds.get(0, {})
        for s in states:
            sp = s["speed"]
            s["slows"] = (sp.get("speed_units_per_s") < SLOWER * base["speed_units_per_s"]
                          if sp.get("measured") and base.get("measured") else None)
        out["segments"] = rows
    out["verdict"] = {f"offset_{s['offset']}": dict(over_encumbered=(s["after"]["over"], s["later"]["over"])
                                                     if s.get("read") else None, slows=s.get("slows"),
                                                     speed=(s.get("speed") or {}).get("speed_units_per_s"))
                      for s in states}
    return out


# ---------------------------------------------------------------------------- 4. natives

FIELDS = ("player_misc", "holder_misc", "a_count", "a_worn", "b_count", "b_worn", "u_count", "u_worn",
          "wa_count", "wa_worn", "wb_count", "wb_worn", "container")
# step -> (native, basis, change): the change maps the expected state (starting from the game's read of the step
# before) to the state after the step; `container` is a symbol: untracked, none, player, or C (the placed holder).
def _set(**values):
    return lambda s: dict(s, **values)


STEPS = {
    1: ("AddItem", "engine", lambda s: dict(s, holder_misc=s["holder_misc"] + 5)),
    2: ("RemoveItem", "engine", lambda s: dict(s, holder_misc=max(0, s["holder_misc"] - 2))),
    3: ("RemoveItem", "engine", lambda s: dict(s, holder_misc=max(0, s["holder_misc"] - 2),
                                               player_misc=s["player_misc"] + min(2, s["holder_misc"]))),
    4: ("AddItem", "engine", lambda s: dict(s, holder_misc=s["holder_misc"] + 3)),
    5: ("RemoveAllItems", "engine", lambda s: dict(s, holder_misc=0, player_misc=s["player_misc"] + s["holder_misc"])),
    6: ("RemoveItem", "engine", lambda s: dict(s, player_misc=max(0, s["player_misc"] - 100))),
    7: ("GetContainer", "engine", _set(container="none")),
    8: ("AddItem", "engine", lambda s: dict(s, holder_misc=s["holder_misc"] + 1, container="C")),
    9: ("Drop", "wiki", lambda s: dict(s, holder_misc=max(0, s["holder_misc"] - 1), container="none")),
    10: ("AddItem", "engine", lambda s: dict(s, player_misc=s["player_misc"] + 1, container="player")),
    11: ("DropObject", "wiki", lambda s: dict(s, player_misc=max(0, s["player_misc"] - 1))),
    12: ("AddItem", "engine", lambda s: dict(s, a_count=s["a_count"] + 1)),
    13: ("EquipItem", "engine", _set(a_worn=1)),
    14: ("AddItem", "engine", lambda s: dict(s, b_count=s["b_count"] + 1)),
    15: ("EquipItem", "engine", _set(b_worn=1, a_worn=0)),
    16: ("UnequipItem", "engine", _set(b_worn=0)),
    17: ("EquipItem", "engine", lambda s: dict(s, u_count=max(1, s["u_count"]), u_worn=1)),
    18: ("AddItem", "engine", lambda s: dict(s, wa_count=s["wa_count"] + 1)),
    19: ("EquipItem", "engine", _set(wa_worn=1)),
    20: ("AddItem", "engine", lambda s: dict(s, wb_count=s["wb_count"] + 1)),
    21: ("EquipItem", "engine", _set(wb_worn=1, wa_worn=0)),
    22: ("DropObject", "wiki", lambda s: dict(s, u_count=max(0, s["u_count"] - 1),
                                              u_worn=0 if s["u_count"] <= 1 else s["u_worn"])),
    23: ("RemoveItem", "engine", lambda s: dict(s, b_count=max(0, s["b_count"] - 1),
                                                b_worn=0 if s["b_count"] <= 1 else s["b_worn"])),
    24: ("RemoveItem", "engine", lambda s: dict(s, wb_count=max(0, s["wb_count"] - 1),
                                                wb_worn=0 if s["wb_count"] <= 1 else s["wb_worn"])),
    25: ("RemoveItem", "engine", lambda s: dict(s, player_misc=max(0, s["player_misc"] - 100),
                                                **{k: 0 for k in FIELDS[2:12]})),
}
WHERE_JUDGED_TO = 10


def where_symbol(value):
    if value == -2:
        return "untracked"
    if value == 0:
        return "none"
    if value == PLAYER_FORM:
        return "player"
    return "C"


ITEM_FIELDS = ("player_misc", "holder_misc", "container")
EQUIP_FIELDS = FIELDS[2:12]
EQUIP_START = 100


def native_lines(found, tag):
    lines = {}
    for kind, words in found.get(tag, []) if tag else []:
        if kind == "native" and len(words) == 27 and all(INTEGER.fullmatch(w) for w in words):
            values = [int(w) for w in words]
            read = []
            for x in (values[1:14], values[14:27]):
                d = dict(zip(FIELDS, x))
                d["container"] = where_symbol(d["container"])
                read.append(d)
            lines[values[0]] = tuple(read)
    return lines


def natives(found, reads):
    """Two calls (design version 2): steps 0 to 11 (items: the misc counts and GetContainer judged) and a start
    read plus steps 12 to 25 (equip: the armour and weapon counts and IsEquipped judged)."""
    tags = {r.get("call", "items"): r["tag"] for r in reads if r["question"] == "natives"}
    lines = dict(native_lines(found, tags.get("items")))
    equip = native_lines(found, tags.get("equip"))
    rows, per = [], {}
    starts = {}
    if 0 in lines:
        starts["items"] = lines[0][1]
    if EQUIP_START in equip:
        starts["equip"] = equip[EQUIP_START][1]
    if not starts:
        return dict(read=False, steps=len(lines) + len(equip))
    state = None
    for step in sorted(STEPS):
        native, basis, change = STEPS[step]
        group, judged = (("items", [k for k in ITEM_FIELDS if k != "container" or step <= WHERE_JUDGED_TO])
                         if step <= 11 else ("equip", list(EQUIP_FIELDS)))
        source = lines if group == "items" else equip
        if state is None or (group == "equip" and step == 12):
            state = dict(starts.get(group) or {})
        row = dict(step=step, native=native, basis=basis)
        if not state or step not in source:
            row.update(read=False)
            rows.append(row)
            per.setdefault(native, []).append(None)
            state = None
            continue
        state = change(state)
        now, later = source[step]
        differ = {k: dict(expected=state[k], read=later[k]) for k in judged if later[k] != state[k]}
        row.update(read=True, expected={k: state[k] for k in judged}, now={k: now[k] for k in judged},
                   later={k: later[k] for k in judged}, agrees=not differ, differ=differ,
                   now_differs_from_later=[k for k in judged if now[k] != later[k]])
        rows.append(row)
        per.setdefault(native, []).append(row["agrees"])
        # Later steps start from what the game shows (a wrong step does not cascade).
        state = dict(later)
    verdicts = {n: ("confirmed" if all(x is True for x in v) else "inconclusive" if any(x is None for x in v)
                    else "corrected") for n, v in per.items()}
    after_drop_object = lines[11][1]["container"] if 11 in lines else None
    return dict(read=True, start={g: {k: v for k, v in s.items()} for g, s in starts.items()}, steps=rows,
                verdicts=verdicts, tracked_reference_after_drop_object=after_drop_object)


# ---------------------------------------------------------------------------- the run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    try:
        _, _, snapshots = load_run(run)
    except (OSError, ValueError, KeyError):
        snapshots = {}
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag, the plugin's player snapshots and (part B) "
                         "schema-1 node dumps as M1 reads them; decision rules in docs/it1.md",
                  part=experiment["part"], design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=experiment["part"] == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-it1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    answered = sum(1 for r in reads if found.get(r["tag"]))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads), answered=answered)
    globals_read = {}
    for r in reads:
        if r["question"] == "globals":
            lines = found.get(r["tag"], [])
            if lines and lines[0][0] == "global" and lines[0][1] and NUMBER.fullmatch(lines[0][1][0]):
                globals_read[r["id"]] = float(lines[0][1][0])
    result["globals"] = dict(read=len(globals_read), named=sum(r["question"] == "globals" for r in reads),
                             differ_from_record=sorted(
                                 {i for i, v in globals_read.items()
                                  for l in experiment["inputs"]["lists"].values()
                                  for g in ([l["lvlg"]] if l.get("lvlg") else []) + l.get("lvsg", [])
                                  if g["id"] == i and abs(g["record_value"] - v) > 1e-6}))
    result["global_values"] = [dict(lists=[role for role, l in inputs["lists"].items()
                                           if (l.get("lvlg") or {}).get("id") == i
                                           or any(g["id"] == i for g in l.get("lvsg", []))],
                                    field="lvlg" if any((l.get("lvlg") or {}).get("id") == i
                                                        for l in inputs["lists"].values()) else "lvsg",
                                    value=v) for i, v in sorted(globals_read.items())]
    if any(r["question"] == "start" and "holder" in r for r in reads):
        result["start"] = start(found, reads, inputs, globals_read, snapshots)
    rows = draws(found, reads, inputs, globals_read)
    if rows:
        result["draws"] = rows
        result["fields"] = field_effects(inputs, rows)
    if any(r["question"] == "natives" for r in reads):
        result["natives"] = natives(found, reads)
    if any(r["question"] == "encumbrance" for r in reads):
        result["encumbrance"] = encumbrance(found, reads, snapshots, plan, run)
    write_json(run / "analysis-it1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_it1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    verdicts = Counter(r.get("verdict") for r in a.get("draws", []))
    print(f"IT1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; draws {dict(verdicts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
