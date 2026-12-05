#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""C1 analysis (docs/c1.md): the probe's log of one part read into numbers and
the verdicts of the decision rules fixed in docs/c1.md.

    python3 tools/analyze_c1.py RUN

Writes RUN/analysis-c1.json. Records appear by their roles in the private
input (subjects, cases, list and item roles); form IDs the probe writes are
compared with the input's, never published.
"""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from fractions import Fraction

from analyze_it1 import (INTEGER, NUMBER, Evaluator, _add, draw_series, goodness, homogeneity, inventory_words,
                         judge_case, probe_lines)
from experiment_core import write_json
import c1_design

PLAYER_FORM = 0x14
ROWS = {67: "in a place", 359: "in a location", 70: "sex", 71: "in a faction", 73: "faction rank",
        448: "has a perk", 560: "has a keyword", 46: "dead", 74: "global value"}


def _num(word):
    return float(word) if NUMBER.fullmatch(word) else None


def _int_or_float(v):
    return int(v) if v is not None and float(v).is_integer() else v


# ---------------------------------------------------------------------------- part P and A: the two routes

def console_value(lines):
    """(value, reason): the scratch global the probe read after the console's set; the sentinel means the
    set of the function's value did not take."""
    if not lines:
        return None, "no probe line"
    kind, words = lines[0]
    if kind != "global" or not words or _num(words[0]) is None:
        return None, "the global was not read"
    v = _num(words[0])
    if v == c1_design.SENTINEL:
        return None, "the console's set left the sentinel (the line did not run)"
    return _int_or_float(v), None


def ask_values(lines):
    """(subject form ID, [numbers]) of an Ask line, or (None, reason)."""
    if not lines:
        return None, "no probe line"
    kind, words = lines[0]
    if kind != "ask" or not words or words == ["none"]:
        return None, "no subject or no form of the kind (ask none)"
    if not all(INTEGER.fullmatch(w) for w in words):
        return None, "malformed"
    return int(words[0]), [int(w) for w in words[1:]]


def expected_subject(inputs, subject):
    if subject == "player":
        return PLAYER_FORM
    if subject in inputs.get("records", {}):
        return inputs["records"][subject]["ref"]
    return None  # a placed actor: any reference of its base near the player


def cond_reads(found, reads, inputs):
    """One row per probe read of the two routes, with its value(s) and the expectation."""
    out = []
    for r in reads:
        if r["question"] != "cond":
            continue
        lines = found.get(r["tag"], [])
        row = {k: r.get(k) for k in ("tag", "row", "route", "subject", "case", "expect", "listed_rank", "on_base",
                                     "expect_rank", "cond_function", "what", "parameter", "placed")}
        if r["route"] == "console" or r.get("what") == "global":
            v, reason = console_value(lines) if r["route"] == "console" else (
                (_int_or_float(_num(lines[0][1][0])), None) if lines and lines[0][0] == "global" and lines[0][1]
                and _num(lines[0][1][0]) is not None else (None, "the global was not read"))
            row.update(value=v, reason=reason)
        else:
            subject_id, values = ask_values(lines)
            if subject_id is None:
                row.update(value=None, reason=values)
            else:
                want = expected_subject(inputs, r["subject"])
                row["subject_is_expected"] = None if want is None else subject_id == want
                row["values"] = values
                what = r["what"]
                if what == "faction" and len(values) == 2:
                    row.update(value=values[0], rank=values[1])
                elif what in ("sex", "perk", "dead") and len(values) == 1:
                    row["value"] = values[0]
                elif what == "keyword" and len(values) == 2:
                    row.update(value=values[0], base_value=values[1])
                elif what == "cell" and len(values) == 2:
                    row.update(value=values[0], parent_is_place=values[1] == inputs["place"]["id"],
                               parent_role="place" if values[1] == inputs["place"]["id"] else
                               "other place" if values[1] == inputs["place"]["other_id"] else
                               "none" if values[1] == 0 else "another")
                elif what == "location" and len(values) == 2:
                    locs = {v: k for k, v in inputs["locations"].items()}
                    row.update(value=values[0], current_location=locs.get(values[1], "none" if values[1] == 0
                                                                         else "another"))
                else:
                    row.update(value=None, reason="malformed")
        out.append(row)
    return out


def resolve_parent(c):
    """The expectation of a record actor's 67 or 359 (own) case from the probe's read of the same actor in the
    same batch: 67 is 1 when its parent is the case's place; 359 (own) is 1 when its current location is the own
    location, 0 when it is a listed other one or none; otherwise (two reads differ, another location) none."""
    if c["row"] == 67:
        seen = {r.get("parent_role") for r in c["papyrus"] if r.get("parent_role")}
        return int(seen.pop() == c["case"].replace(" at the end", "")) if len(seen) == 1 else None
    seen = {r.get("current_location") for r in c["papyrus"] if r.get("current_location")}
    if len(seen) != 1:
        return None
    where = seen.pop()
    return 1 if where == "own" else 0 if where in ("parent", "grandparent", "unrelated", "none") else None


def judge_rows(rows, inputs):
    """Cases per (row, subject, case), both routes side by side; the verdicts of docs/c1.md."""
    # Console reads of a placed actor count only when the console's pick was that actor (row 0 check).
    pick = {}
    current = None
    for r in rows:
        if r["row"] == 0 and r["route"] == "console" and r.get("placed"):
            current = r["placed"] if r.get("value") == 1 else None
            pick[r["placed"]] = r.get("value")
        elif r["route"] == "console" and r["subject"] == "selected":
            r["subject"] = current or "unpicked"
    cases = {}
    for r in rows:
        if r["row"] == 0:
            continue
        key = (r["row"], r["subject"], r["case"])
        c = cases.setdefault(key, dict(row=r["row"], subject=r["subject"], case=r["case"], expect=r.get("expect"),
                                       listed_rank=r.get("listed_rank"), console=[], papyrus=[]))
        c[r["route"]].append(r)
        if r["route"] == "papyrus" and r.get("what") == "faction" and r["row"] == 71:
            k73 = (73, r["subject"], r["case"])
            c73 = cases.setdefault(k73, dict(row=73, subject=r["subject"], case=r["case"],
                                             expect=r["expect_rank"] if r.get("expect_rank") is not None else (
                                                 r["listed_rank"] if r.get("listed_rank") is not None
                                                 and r["listed_rank"] >= 0 else None),
                                             listed_rank=r.get("listed_rank"), console=[], papyrus=[]))
            c73["papyrus"].append(dict(r, value=r.get("rank")))
    out = []
    for key in sorted(cases, key=lambda k: (k[0], str(k[1]), str(k[2]))):
        c = cases[key]
        cv = [r.get("value") for r in c["console"]]
        pv = [r.get("value") for r in c["papyrus"]]
        moved = any(r.get("what") == "cell" and r.get("parent_is_place") is False for r in c["papyrus"])
        wrong = any(r.get("subject_is_expected") is False for r in c["papyrus"])
        resolved = c["expect"] == "parent"
        if resolved:  # a record actor (docs/c1.md, version 3): where the probe's own read finds it
            c["expect"] = resolve_parent(c)
        row = dict(row=c["row"], subject=c["subject"], case=c["case"], expect=c["expect"],
                   expect_from="the probe's GetParentCell or GetCurrentLocation of the same actor" if resolved
                   else "the record and the request",
                   listed_rank=c["listed_rank"], console=cv, papyrus=pv,
                   console_reasons=sorted({r["reason"] for r in c["console"] if r.get("reason")}),
                   papyrus_reasons=sorted({r["reason"] for r in c["papyrus"] if r.get("reason")}))
        for extra in ("base_value", "current_location", "parent_role"):
            vals = [r[extra] for r in c["papyrus"] if extra in r]
            if vals:
                row["papyrus_" + extra] = vals
        answered_c = [v for v in cv if v is not None]
        answered_p = [v for v in pv if v is not None]
        row["routes_agree"] = (None if not (answered_c and answered_p) else
                               all(v == answered_c[0] for v in answered_c + answered_p))
        primary, route = (answered_c, "console") if answered_c else (answered_p, "papyrus")
        row["judged_by"] = route if primary else None
        if wrong:
            row["outcome"] = "not judged: the probe found another reference"
        elif c["subject"] == "unpicked":
            row["outcome"] = "not judged: the console's pick was not the placed actor"
        elif not primary:
            row["outcome"] = "no answer"
        elif c["expect"] is None:
            row["outcome"] = "noted"
        elif moved and c["row"] in (67, 359) and not resolved:
            row["outcome"] = "not judged: the subject is not in the place"
        else:
            row["outcome"] = "agrees" if all(v == c["expect"] for v in primary) else "differs"
        out.append(row)
    verdicts = {}
    for number in ROWS:
        mine = [r for r in out if r["row"] == number]
        judged = [r for r in mine if r["outcome"] in ("agrees", "differs")]
        routes = sorted({r["judged_by"] for r in judged if r["judged_by"]})
        if not judged:
            verdict = "open" if not any(r["outcome"] == "noted" for r in mine) else "noted only"
        elif any(r["outcome"] == "differs" for r in judged):
            verdict = "corrected"
        else:
            verdict = "confirmed"
        verdicts[str(number)] = dict(verdict=verdict, judged=len(judged), agrees=sum(r["outcome"] == "agrees"
                                                                                       for r in judged),
                                     routes=routes, routes_disagree=sum(r["routes_agree"] is False for r in mine),
                                     noted=[dict(subject=r["subject"], case=r["case"], console=r["console"],
                                                 papyrus=r["papyrus"]) for r in mine if r["outcome"] == "noted"])
    return out, verdicts, pick


def changes(found, reads):
    out = []
    for r in reads:
        if r["question"] != "change":
            continue
        lines = found.get(r["tag"], [])
        out.append(dict(tag=r["tag"], change=r["change"], row=r.get("row"), subject=r.get("subject"),
                        value=r.get("value"), line=[lines[0][0]] + lines[0][1] if lines else None))
    return out


# ---------------------------------------------------------------------------- part B: IT1's open cases

def raw_draws(lines):
    """Each valid draw as a Counter of form -> count (draw_series's validity rules)."""
    out = []
    for kind, words in lines:
        if kind != "draw" or len(words) < 4 or not INTEGER.fullmatch(words[1]) or int(words[1]) > 0:
            continue
        entries = inventory_words(words[3:], False)
        if entries is None or any(c <= 0 for _, c in entries):
            continue
        out.append(Counter({f: c for f, c in entries if f}))
    return out


def ammo_rows(found, reads, b):
    ids = {it["id"]: role for role, it in b["items"].items()}
    rows = []
    for r in reads:
        if r["question"] != "ammo":
            continue
        lines = found.get(r["tag"], [])
        s = draw_series(lines, ids)
        draws = raw_draws(lines)
        weapon = b["items"][r["item"]] if r.get("item") else None
        if weapon is None:
            lst = b["lists"][r["list"]]
            weapon = next((b["items"][e["item"]] for e in lst["entries"] if "item" in e), None)
        own_ammo = b["items"].get(weapon.get("ammo")) if weapon and weapon.get("ammo") else None
        counts, other = Counter(), Counter()
        with_weapon = 0
        for d in draws:
            with_weapon += bool(weapon and d.get(weapon["id"]))
            a = sum(c for f, c in d.items() if own_ammo and f == own_ammo["id"])
            counts[a] += 1
            other[sum(1 for f in d if f != (weapon or {}).get("id") and f != (own_ammo or {}).get("id"))] += 1
        given = [k for k, n in counts.items() for _ in range(n) if k]
        step = 0
        for k in given:
            step = math.gcd(step, k)
        rows.append(dict(tag=r["tag"], case=r["case"], level_planned=r["level"],
                         level=(s["start"] or {}).get("level"), planned=r["draws"], valid=len(draws),
                         with_weapon=with_weapon, weapon_has_ammo_record=own_ammo is not None,
                         with_ammo=sum(n for k, n in counts.items() if k),
                         ammo_counts={str(k): n for k, n in sorted(counts.items())},
                         ammo_min=min(given) if given else None, ammo_max=max(given) if given else None,
                         ammo_mean=sum(given) / len(given) if given else None, ammo_step=step or None,
                         draws_with_other_forms=sum(n for k, n in other.items() if k),
                         _counts=counts, _read=r))
    # Pre-set comparisons (docs/c1.md, part B): the same list at the two levels; two weapons at level 1.
    comparisons = []
    by = {(x["case"], x["level_planned"]): x for x in rows}
    for (case, level), x in by.items():
        other = by.get((case, c1_design.LEVELS_B[1])) if level == c1_design.LEVELS_B[0] else None
        if other and x["with_ammo"] and other["with_ammo"]:
            same, p = homogeneity(x["_counts"], other["_counts"])
            comparisons.append(dict(what=f"{case}: level {level} against {c1_design.LEVELS_B[1]}", same=same, p=p))
    firsts = [x for x in rows if "item" not in x["_read"] and x["level_planned"] == c1_design.LEVELS_B[0]
              and x["with_ammo"]][:2]
    if len(firsts) == 2:
        same, p = homogeneity(firsts[0]["_counts"], firsts[1]["_counts"])
        comparisons.append(dict(what=f"{firsts[0]['case']} against {firsts[1]['case']} at level "
                                     f"{c1_design.LEVELS_B[0]} (ammo counts)", same=same, p=p))
    # Added after part B (reported, not judged): a listed weapon's ammunition against the sum of two independent
    # draws, each uniform over the range and step its direct gift showed.
    for x in rows:
        if "item" in x["_read"] or not x["with_ammo"]:
            continue
        direct = next((d for d in rows if "item" in d["_read"] and d["_read"]["item"] == next(
            (e["item"] for e in b["lists"][x["_read"]["list"]]["entries"] if "item" in e), None) and d["with_ammo"]), None)
        if not direct or not direct["ammo_step"]:
            continue
        values = range(direct["ammo_min"], direct["ammo_max"] + 1, direct["ammo_step"])
        two = {}
        for u in values:
            for v in values:
                two[u + v] = two.get(u + v, 0) + Fraction(1, len(values) ** 2)
        ok, p, reason = goodness(Counter({k: n for k, n in x["_counts"].items() if k}), two)
        x["added_after_the_run"] = dict(model=f"two draws, each uniform from {direct['ammo_min']} to "
                                        f"{direct['ammo_max']} by {direct['ammo_step']} (the direct gift's range)",
                                        consistent=ok, p=p, reason=reason)
    for x in rows:
        del x["_counts"], x["_read"]
    return rows, comparisons


def templated_rows(found, reads, b):
    out = []
    spec = {t["role"]: t for t in b.get("templated", [])}
    for r in reads:
        if r["question"] != "templated":
            continue
        t = spec[r["actor"]]
        lines = dict((k, w) for k, w in found.get(r["tag"], []))
        inv = lines.get("inventory")
        row = dict(actor=r["actor"], template_flags=t["template_flags"], own_only=len(t["own_only"]),
                   template_only=len(t["template_only"]), both=len(t["both"]))
        if not inv or len(inv) < 4:
            row.update(verdict="no answer", reason="no inventory line")
            out.append(row)
            continue
        entries = inventory_words(inv[3:], inv[0] == "1") or []
        forms = {e[0] for e in entries if e[0]}
        hits = dict(own_only=len(forms & set(t["own_only"])), template_only=len(forms & set(t["template_only"])),
                    both=len(forms & set(t["both"])),
                    neither=len(forms - set(t["own_only"]) - set(t["template_only"]) - set(t["both"])))
        row.update(read_forms=len(forms), hits=hits)
        if hits["template_only"] and not hits["own_only"]:
            row["verdict"] = "from the template"
        elif hits["own_only"] and not hits["template_only"]:
            row["verdict"] = "from its own record"
        elif hits["own_only"] and hits["template_only"]:
            row["verdict"] = "both"
        else:
            row["verdict"] = "undecided (no item only one side can give)"
        out.append(row)
    return out


def judge_draws(found, r, b, globals_read):
    """IT1's evaluator and goodness test on one Draws call; the LVLM variants under IT1's corrected rules (byte 10
    a chance of nothing; LVLG, where the tree has one, replacing LVLD)."""
    inputs = dict(items=b["items"], lists=b["lists"], cases=[])
    roles = {it["id"]: role for role, it in b["items"].items()}
    s = draw_series(found.get(r["tag"], []), roles)
    level = (s["start"] or {}).get("level") or 1
    judged = judge_case(inputs, dict(role=r["case"], list=r["list"], count=1), level, Counter(s["draws"]),
                        globals_read, len(s["draws"]))
    names = [v["variant"] for v in judged["variants"]]
    has = {k: any(k + "=" in n for n in names) for k in ("b10", "lvlg")}
    want = dict(b10="chance_none_to_100" if has["b10"] else None, lvlg="replaces" if has["lvlg"] else None)
    lvlm = {}
    for v in judged["variants"]:
        parts = dict(p.split("=") for p in v["variant"].split(", ") if "=" in p)
        if all(parts.get(k) == x for k, x in want.items()) and set(parts) <= {"lvlg", "b10", "lvlm"}:
            lvlm[parts.get("lvlm", "ignored")] = dict(consistent=v["consistent"], p=v["p"])
    sizes = Counter(sum(c for _, c in d) for d in s["draws"])
    return dict(tag=r["tag"], case=r["case"], level=level, valid=len(s["draws"]), invalid=s["invalid"],
                unknown_forms=s["unknown_forms"], empty=sum(1 for d in s["draws"] if not d),
                items_per_draw={str(k): n for k, n in sorted(sizes.items())}, verdict=judged["verdict"],
                consistent=judged["consistent"], lvlm_under_it1_rules=lvlm,
                distribution=judged["distribution"] if len(judged["distribution"]) <= 60 else None)


def first_givers(b, role, globals_read):
    """Added after part C (reported, not judged): each entry's chance of nothing rolled (IT1's rules), then the
    first M entries that gave something kept, in record order; at the top list only."""
    inputs = dict(items=b["items"], lists=b["lists"], cases=[])
    ev = Evaluator(inputs, dict(b10="chance_none_to_100", lvlg="replaces"), 1, globals_read)
    lst = b["lists"][role]
    states = {((), 0): Fraction(1)}
    for e in lst["entries"]:
        q = ev.entry_none(e)
        sub = ev.give(e["list"], e["count"]) if "list" in e else {((e["item"], e["count"]),): Fraction(1)}
        new = {}
        for (o, k), p in states.items():
            if k >= lst["lvlm"]:
                new[(o, k)] = new.get((o, k), 0) + p
                continue
            new[(o, k)] = new.get((o, k), 0) + p * q
            for so, sp in sub.items():
                key = (_add(o, so), k + 1) if so else (o, k)
                new[key] = new.get(key, 0) + p * (1 - q) * sp
        states = new
    out = {}
    for (o, _), p in states.items():
        out[o] = out.get(o, 0) + p
    return out


def lvlm_rows(found, reads, b):
    record = {l["lvlg"]["id"]: l["lvlg"]["record_value"] for l in b["lists"].values() if l.get("lvlg")}
    rows = [judge_draws(found, r, b, record) for r in reads if r["question"] == "lvlm_draws"]
    roles = {it["id"]: role for role, it in b["items"].items()}
    for row, r in zip(rows, [r for r in reads if r["question"] == "lvlm_draws"]):
        observed = Counter(draw_series(found.get(r["tag"], []), roles)["draws"])
        ok, p, reason = goodness(observed, first_givers(b, r["list"], record))
        row["added_after_the_run"] = dict(model="each entry's chance rolled, then the first M entries that gave "
                                          "something kept in record order", consistent=ok, p=p, reason=reason)
    return rows


def global_rows(found, reads, b):
    inputs = dict(items=b["items"], lists=b["lists"], cases=[])
    roles = {it["id"]: role for role, it in b["items"].items()}
    out = []
    for r in reads:
        if r["question"] != "global_draws":
            continue
        s = draw_series(found.get(r["tag"], []), roles)
        case = dict(role=r["case"], list=r["list"], count=1)
        gid = next(c["global"] for c in b["global_cases"] if c["list"] == r["list"])
        level = (s["start"] or {}).get("level") or 1
        # The global's runtime value: what the SetGlobal just before read back (after the run: the list's global
        # is a constant and stayed at its record value; docs/c1.md, version 4).
        before = [x for x in reads[:reads.index(r)] if x["question"] == "change" and x.get("change") == "list global"]
        line = found.get(before[-1]["tag"], []) if before else []
        runtime = float(line[0][1][1]) if line and line[0][0] == "setglobal" and len(line[0][1]) == 2 and \
            _num(line[0][1][1]) is not None else float(r["global_value"])
        judged = judge_case(inputs, case, level, Counter(s["draws"]), {gid: runtime}, len(s["draws"]))
        # The lvlm candidates under IT1's corrected rules (b10 = chance of nothing, LVLG replaces LVLD).
        # (When the tree has no entry with byte 10 set, b10 has no variant and its rule is moot.)
        has_b10 = any("b10=" in v["variant"] for v in judged["variants"])
        lvlm = {}
        for v in judged["variants"]:
            parts = dict(p.split("=") for p in v["variant"].split(", ") if "=" in p)
            if parts.get("lvlg") == "replaces" and parts.get("b10") == ("chance_none_to_100" if has_b10 else None) \
                    and set(parts) <= {"lvlg", "b10", "lvlm"}:
                lvlm[parts.get("lvlm", "ignored")] = dict(consistent=v["consistent"], p=v["p"])
        out.append(dict(tag=r["tag"], case=r["case"], global_value=r["global_value"], global_read_back=runtime,
                        global_changed=runtime == float(r["global_value"]), valid=len(s["draws"]),
                        invalid=s["invalid"], unknown_forms=s["unknown_forms"], empty=sum(1 for d in s["draws"] if not d),
                        verdict=judged["verdict"], consistent=judged["consistent"],
                        lvlm_under_it1_rules=lvlm,
                        distribution=judged["distribution"] if len(judged["distribution"]) <= 60 else None))
    return out


# ---------------------------------------------------------------------------- part Q: where the record actors are

def part_q(found, reads, inputs):
    """Reported only: the game hour, and per candidate place the actors the scan saw and each candidate actor as
    found by its reference and by its base, with the console's two picks."""
    cands = {c["role"]: c for c in inputs.get("candidates", [])}
    out = dict(hour=[], places={})
    for r in reads:
        lines = found.get(r["tag"], [])
        if r["question"] == "hour":
            w = lines[0][1] if lines and lines[0][0] == "global" else None
            out["hour"].append(dict(phase=r["phase"], value=_int_or_float(_num(w[0])) if w and _num(w[0]) is not None
                                    else None))
            continue
        if r["question"] not in ("scan", "find", "pick"):
            continue
        c = cands[r["place"]]
        place = out["places"].setdefault(r["place"], dict(actors={}))
        if r["question"] == "scan":
            seen = [w for k, w in lines if k == "seen" and len(w) >= 8]
            total = next((w[0] for k, w in lines if k == "scan"), None)
            in_place = [w for w in seen if INTEGER.fullmatch(w[2]) and int(w[2]) == c["id"]]
            bases = {x["base"]: x["role"] for x in c["refs"]}
            place.update(scan_count=int(total) if total and INTEGER.fullmatch(total) else total,
                         seen_in_place=len(in_place), seen_alive_in_place=sum(w[3] == "0" for w in in_place),
                         candidates_seen=sorted({bases[int(w[1])] for w in in_place
                                                 if INTEGER.fullmatch(w[1]) and int(w[1]) in bases}))
            continue
        a = place["actors"].setdefault(r["actor"], {})
        if r["question"] == "find":
            if not lines or lines[0][0] != "ask" or lines[0][1] == ["none"] or len(lines[0][1]) < 7:
                a[r["route"]] = dict(found=False)
                continue
            w = lines[0][1]
            ref = next(x for x in c["refs"] if x["role"] == r["actor"])
            pos = [float(v) for v in w[2:5]]
            moved = math.dist(pos, ref["pos"]) if ref.get("pos") else None
            a[r["route"]] = dict(found=True, is_the_record=int(w[0]) == ref["ref"], in_place=int(w[1]) == c["id"],
                                 distance_from_record=round(moved, 1) if moved is not None else None,
                                 dead=int(w[5]), disabled=int(w[6]))
        else:
            v, reason = console_value(lines)
            a["console_" + r["route"]] = v if v is not None else reason
    return out


# ---------------------------------------------------------------------------- the run

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag; decision rules in docs/c1.md",
                  part=experiment["part"], design_sha256=experiment["design_sha256"],
                  design_version=experiment["design_version"], reported_only=experiment["part"] in ("P", "Q"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-c1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    where = []
    for r in reads:
        if r["question"] in ("where", "level"):
            lines = found.get(r["tag"], [])
            w = lines[0][1] if lines and lines[0][0] == "player" else None
            where.append(dict(phase=r.get("phase") or f"level {r.get('level')}",
                              level=int(float(w[6])) if w and len(w) >= 7 and _num(w[6]) is not None else None))
    result["player"] = where
    if experiment["part"] == "Q":
        result["reported_only"] = True
        result["q"] = part_q(found, reads, inputs)
    rows = cond_reads(found, reads, inputs)
    if rows:
        cases, verdicts, pick = judge_rows(rows, inputs)
        result["console_route"] = dict(reads=sum(r["route"] == "console" for r in rows),
                                       answered=sum(r["route"] == "console" and r.get("value") is not None
                                                    for r in rows),
                                       sentinel_left=sum(r["route"] == "console" and (r.get("reason") or "").startswith(
                                           "the console's set left") for r in rows))
        result["papyrus_route"] = dict(reads=sum(r["route"] == "papyrus" for r in rows),
                                       answered=sum(r["route"] == "papyrus" and r.get("value") is not None
                                                    for r in rows))
        result["console_pick"] = pick
        number = next((r for r in rows if r["row"] == 0 and not r.get("placed")), None)
        if number:
            result["console_number_test"] = dict(expect=number.get("expect"), value=number.get("value"),
                                                 reason=number.get("reason"))
        result["cases"] = cases
        result["verdicts"] = verdicts
    ch = changes(found, reads)
    if ch:
        result["changes"] = ch
    b = inputs.get("b")
    if b:
        ammo, comparisons = ammo_rows(found, reads, b)
        if ammo:
            result["ammo"] = dict(rows=ammo, comparisons=comparisons)
        t = templated_rows(found, reads, b)
        if t:
            result["templated"] = t
        g = global_rows(found, reads, b)
        if g:
            result["global_draws"] = g
        m = lvlm_rows(found, reads, b)
        if m:
            result["lvlm_draws"] = m
    write_json(run / "analysis-c1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_c1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"C1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; console "
          f"{a.get('console_route')}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
