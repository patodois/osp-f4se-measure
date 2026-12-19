# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP's analysis (docs/tp.md, docs/tp1-protocol.md): writes analysis-tp.json in a run folder of the test profile.

TP0: the cell check (the plugin's index in the ready snapshot, the 23 forms' kinds, the six references, the player
at the cell's entry point, no quest of ours running, the globals' defaults; the player's height is reported, not judged) and the two activations of the activator with no model.
TP1: the same cell check, then each group's candidate readings against the rounds, by the protocol's decision rule:
a reading is `observed` when it agrees with every valid round of its group and every other candidate disagrees with
at least one; else the group is `inconclusive` (with why). Nothing is ever better than `observed`, and every verdict
carries `profile: test`. Our records by role; no record of the game is named. usage: analyze_tp.py RUN"""
import json
from pathlib import Path
import sys

from experiment_core import write_json
import tp_design as D

DRIVES = ("round", "stageset", "reset", "stop", "start", "console", "activate", "drive")
MIN_VALID = 0.75   # a group is judged on at least this share of its rounds


def lines_of(run):
    """The run's user log and the game's script log, as (source, tag, kind, words)."""
    out = []
    for source, name in (("probe", "probe.log"), ("papyrus", "papyrus.log")):
        path = Path(run) / name
        if path.is_file():
            out += [(source,) + x for x in D.log_lines(path.read_text(errors="replace"))]
    return out


def attribute(lines, reads):
    """Each read's own lines (by tag) and the `ev` lines of our scripts that follow a drive's first line in the user
    log until the next drive's (the drive they belong to). `ev` lines before any drive go to `before`."""
    by_tag = {r["tag"]: r for r in reads}
    own, events, current = {}, {"before": []}, "before"
    for source, tag, kind, words in lines:
        if source != "probe":
            continue
        if tag == "ev":
            events.setdefault(current, []).append([kind] + words)
            continue
        own.setdefault(tag, []).append([kind] + words)
        read = by_tag.get(tag)
        if read and read["question"] in DRIVES and current != tag:
            current = tag
            events.setdefault(tag, [])
    return own, events


def frags(events, quest):
    """Fragment names (`10_0`) of `quest` (the scripts' short name) in a drive's events, in order."""
    return [e[2] for e in events if e[0] == "frag" and len(e) >= 3 and e[1] == quest]


SHORT = dict(q_entries="entries", q_order="order", q_repeat="repeat", q_norepeat="norepeat", q_start="start",
             q_conditions="cond", q_alias="alias", q_objectives="objectives")


def round_state(read, own):
    """(valid, why, stageset words) of a round or stage set."""
    lines = own.get(read["tag"], [])
    if read["question"] == "round":
        r = next((l for l in lines if l[0] == "round"), None)
        if r is None or r[1:2] == ["none"]:
            return False, "no round line", None
        if len(r) >= 6 and r[4] == "1":
            return False, "stage still done after Reset", None
    s = next((l for l in lines if l[0] == "stageset"), None)
    if s is None or s[1:2] == ["none"]:
        return False, "no stage set line", None
    return True, None, s[1:]


# ------------------------------------------------------------------------------------------- the cell check

def cell(run, plan, own, reads):
    inputs = plan["experiment"]["inputs"]
    text = "\n".join(f"osp {tag} {' '.join(l)}" for tag, ls in own.items() for l in ls)
    # The cell check plugin's visits are checked one by one (tools/analyze_tc.py); here only the load order.
    bad, complete = ([], True) if inputs.get("design") == "tc" else D.cell_gate(text, inputs, reads)
    ready = json.loads((Path(run) / "ready.json").read_text()) if (Path(run) / "ready.json").is_file() else {}
    items = ready.get("plugins", {}).get("items", [])
    # Several test plugins (the bisection, docs/tp11-protocol.md): each at its own index, the last one loaded last.
    rows = inputs.get("plugins") or [dict(file=inputs["plugin"], mod_index=inputs["mod_index"])]
    for n, row in enumerate(rows):
        ours = [p for p in items if str(p.get("name", "")).casefold() == row["file"].casefold()]
        found = ours[0].get("mod_index") if ours else None
        last = bool(items) and bool(ours) and items[-1] is ours[0]
        if n == 0:
            index = found
        if found != row["mod_index"] or last != (n == len(rows) - 1):
            bad.append(f"the plugin's index {found} (expected {row['mod_index']}, last {last})")
    z = [D._number(l[3]) for r in reads if r["question"] == "stand"
         for l in own.get(r["tag"], [])[:1] if l[0] == "player" and len(l) >= 4]
    if plan["experiment"]["part"] in D.TP1_PARTS and plan["experiment"].get("design_version", 1) < 2 and complete and (
            len(z) != 2 or None in z or abs(z[0] - z[1]) >= D.V1_STAND_TOLERANCE):
        bad.append(f"the player's height moved: {z} (version 1's rule)")   # a version 1 run keeps its own rule
    return dict(passed=complete and not bad, complete=complete, mismatches=bad, plugin_index=index,
                design_version=plan["experiment"].get("design_version", 1),
                plugin_last=last, plugins=len(rows), forms=sum(r["question"] == "formkind" for r in reads), stand_z=z,
                stand=[l[1:4] for r in reads if r["question"] == "stand" for l in own.get(r["tag"], [])[:1]],
                traces=[l[1:] for r in reads if r["question"] == "trace" for l in own.get(r["tag"], [])[:1]])


# ------------------------------------------------------------------------------------------- readings

def verdict(name, rounds, readings, total):
    """rounds: [(observed, {reading: expected})]; the decision rule of docs/tp1-protocol.md."""
    valid = [r for r in rounds if r is not None]
    agree = {k: all(obs == exp[k] for obs, exp in valid) for k in readings}
    winners = [k for k, ok in agree.items() if ok]
    out = dict(group=name, rounds=total, valid=len(valid), agree=agree, profile="test")
    if total == 0 or len(valid) < MIN_VALID * total:
        out.update(verdict="inconclusive", why=f"{len(valid)} valid round(s) of {total}")
    elif len(winners) != 1:
        out.update(verdict="inconclusive", why="no candidate agrees" if not winners else "candidates not separated")
    else:
        out.update(verdict="observed", reading=winners[0])
    return out


def ran_first(read, events):
    """Whether the stage's conditioned first entry (`STAGE_0`) ran in the drive."""
    return f"{read['stage']}_0" in frags(events.get(read["tag"], []), SHORT[read["quest"]])


def g1(reads, own, events, every_before=False):
    """G1. TP3 (every_before) adds the reading tp-1 to tp-10 observed: every holding entry, the conditions read before
    the stage is current."""
    entries = {10: [(1, "10_0"), (2, "10_1"), (None, "10_2")], 40: [(1, "40_0"), (2, "40_1")]}
    rounds = []
    for r in reads:
        if r.get("group") != "G1" or r["question"] not in ("round", "stageset"):
            continue
        ok, _, _ = round_state(r, own)
        seen = set(frags(events.get(r["tag"], []), "entries"))
        if not ok:
            rounds.append(None)
            continue
        if r.get("case") == "state":
            if r["stage"] == 20:
                exp = dict(first_after={"20_0"}, every_after={"20_0", "20_1"}, first_before={"20_1"},
                           every={"20_0", "20_1"})
                if every_before:
                    exp["every_before"] = {"20_1"}
            else:
                exp = {k: {"30_0"} for k in ("first_after", "every_after", "first_before", "every")
                       + (("every_before",) if every_before else ())}
            rounds.append((seen, exp))
            continue
        v = r["values"][0]
        hold = [name for cond, name in entries[r["stage"]] if cond is None or cond == v]
        exp = dict(first_after=set(hold[:1]), every_after=set(hold), first_before=set(hold[:1]),
                   every={n for _, n in entries[r["stage"]]})
        if every_before:
            exp["every_before"] = set(hold)
        rounds.append((seen, exp))
    names = ("first_after", "every_after", "first_before") + (("every_before",) if every_before else ()) + ("every",)
    return verdict("G1", rounds, names, len(rounds))


OPS = dict(eq=lambda a, b: a == b, ne=lambda a, b: a != b, gt=lambda a, b: a > b, ge=lambda a, b: a >= b,
           lt=lambda a, b: a < b, le=lambda a, b: a <= b)
STANDARD = ("eq", "ne", "gt", "ge", "lt", "le")


def g2(reads, own, events):
    rounds, table = [], {}
    for r in reads:
        if r.get("group") != "G2" or r["question"] != "round":
            continue
        ok = round_state(r, own)[0]
        if not ok:
            rounds.append(None)
            continue
        op, v = r["stage"] - 100, r["values"][0]
        seen = ran_first(r, events)
        table.setdefault(op, {})[v] = seen
        rounds.append((seen, dict(standard=OPS[STANDARD[op]](v, 1), never=False, always=True)))
    out = verdict("G2", rounds, ("standard", "never", "always"), len(rounds))
    out["by_code"] = {str(op): next((n for n in STANDARD if all(OPS[n](v, 1) == s for v, s in t.items())), "other")
                      for op, t in sorted(table.items())}
    return out


def g3(reads, own, events):
    rounds = []
    for r in reads:
        if r.get("group") != "G3" or r["question"] != "round":
            continue
        if not round_state(r, own)[0]:
            rounds.append(None)
            continue
        a, b, c = (bool(x) for x in r["values"])
        if r["stage"] == 200:   # [A or, B, C]
            exp = dict(and_of_or_groups=(a or b) and c, left_to_right=(a or b) and c, or_of_and_groups=a or (b and c))
        else:                   # [A, B or, C]
            exp = dict(and_of_or_groups=a and (b or c), left_to_right=(a and b) or c, or_of_and_groups=(a and b) or c)
        rounds.append((ran_first(r, events), exp))
    return verdict("G3", rounds, ("and_of_or_groups", "left_to_right", "or_of_and_groups"), len(rounds))


def g4(reads, own, events):
    rounds, control = [], []
    for r in reads:
        if r.get("group") != "G4" or r["question"] != "round":
            continue
        ok = round_state(r, own)[0]
        if r.get("case") == "control":
            control.append(ok and ran_first(r, events) == (r["values"][0] == 1))
            continue
        if not ok:
            rounds.append(None)
            continue
        ops, cmp_ = r["values"]
        rounds.append((ran_first(r, events), dict(global_value=ops == cmp_, never=False, always=True)))
    out = verdict("G4", rounds, ("global_value", "never", "always"), len(rounds))
    out["control"] = control
    if not control or not all(control):
        out.update(verdict="inconclusive", why="the control (stage 50, a value) did not hold as written")
        out.pop("reading", None)
    return out


def g5(reads, own, events):
    out = dict(group="G5", profile="test", functions={})
    for fn in ("fn58", "fn59"):
        rs = [r for r in reads if r.get("group") == "G5" and r.get("case") == fn]
        seen = [(round_state(r, own)[0], ran_first(r, events) == r["holds"]) for r in rs]
        if len(rs) != 2 or not all(ok for ok, _ in seen):
            v = dict(verdict="inconclusive", why="a round is void")
        else:
            v = dict(verdict="observed", reading="as_written" if all(m for _, m in seen) else "not_as_written")
        out["functions"][fn] = v
    return out


def g6(reads, own, events):
    out = dict(group="G6", profile="test", quests={})
    for quest in ("q_repeat", "q_norepeat"):
        rs = [r for r in reads if r.get("group") == "G6" and r.get("quest") == quest and r["question"] in ("stageset", "console")]
        seq = []
        for r in rs:
            ran = "10" in frags(events.get(r["tag"], []), SHORT[quest]) if r.get("stage", 10) == 10 else \
                "20" in frags(events.get(r["tag"], []), SHORT[quest])
            ok, _, words = round_state(r, own) if r["question"] == "stageset" else (True, None, None)
            seq.append(dict(step=r.get("nth", "console"), stage=r.get("stage", 10), valid=ok,
                            result=None if not words else words[3], fragment=ran))
        out["quests"][quest] = seq
    # The candidates: a done stage set again runs its fragment only with the repeat flag (registry), always, never.
    def again(q):
        s = out["quests"][q]
        return [x["fragment"] for x in s if x["stage"] == 10][1:]
    rounds = []
    if all(len(out["quests"][q]) == 5 and all(x["valid"] for x in out["quests"][q]) for q in out["quests"]):
        rounds = [(again("q_repeat") + again("q_norepeat"),
                   dict(flag_only=[True] * 3 + [False] * 3, always=[True] * 6, never=[False] * 6))]
    first = all(x["fragment"] for q in out["quests"] for x in out["quests"][q][:1])
    out.update(verdict("G6", rounds, ("flag_only", "always", "never"), 1))
    out["group"] = "G6"
    if not first:
        out.update(verdict="inconclusive", why="a first set did not run its fragment")
        out.pop("reading", None)
    return out


def order_in(events, a, b):
    """Index of the first event matching each prefix (None when absent)."""
    def at(prefix):
        return next((i for i, e in enumerate(events) if e[:len(prefix)] == prefix), None)
    return at(a), at(b)


def g7(reads, own, events):
    out = dict(group="G7", profile="test", drives={})
    for r in reads:
        if r.get("group") == "G7" and r["question"] in ("start", "console"):
            ev = events.get(r["tag"], [])
            f, q = order_in(ev, ["frag", "start", "5"], ["questinit", "start"])
            out["drives"][r.get("route", "console")] = dict(
                startup_fragment=f is not None, questinit=q is not None,
                order=None if f is None or q is None else ("startup_then_init" if f < q else "init_then_startup"))
    orders = {d["order"] for d in out["drives"].values()}
    if len(out["drives"]) == 2 and len(orders) == 1 and None not in orders:
        out.update(verdict="observed", reading=orders.pop())
    else:
        out.update(verdict="inconclusive", why=f"orders {sorted(map(str, orders))}")
    return out


def g8(reads, own, events):
    out = dict(group="G8", profile="test")
    r10 = next((r for r in reads if r.get("group") == "G8" and r["question"] == "stageset" and r["stage"] == 10), None)
    r30 = next((r for r in reads if r.get("group") == "G8" and r["question"] == "stageset" and r["stage"] == 30), None)
    ev10 = events.get(r10["tag"], []) if r10 else []
    ev30 = events.get(r30["tag"], []) if r30 else []
    idx = {}
    for i, e in enumerate(ev10):
        key = " ".join(e[:3])
        idx.setdefault(key, i)
    before, after, f20 = idx.get("nest order before"), idx.get("nest order after"), idx.get("frag order 20")
    if None in (before, after, f20):
        out["order"] = dict(verdict="inconclusive", why="a line is missing")
    else:
        out["order"] = dict(verdict="observed",
                            reading="nested" if before < f20 < after else "queued" if f20 > after else "other")
    var20 = next((e for e in ev10 if e[:3] == ["var", "order", "20"]), None)
    var30 = next((e for e in ev30 if e[:3] == ["var", "order", "30"]), None)
    if var20 is None or var30 is None:
        out["instance"] = dict(verdict="inconclusive", why="a variable line is missing")
    else:
        kept = var20[3:] == ["7"] and var30[3:] == ["7", "11"]
        out["instance"] = dict(verdict="observed", reading="one_instance_kept" if kept else "not_kept",
                               values=[var20[3:], var30[3:]])
    sets = [e for e in ev10 if e[:2] == ["stageset", "order"]]
    f10 = idx.get("frag order 10")
    first_set = next((i for i, e in enumerate(ev10) if e[:3] == ["stageset", "order", "10"]), None)
    if f10 is None or first_set is None:
        out["stageset"] = dict(verdict="inconclusive", why="a line is missing")
    else:
        out["stageset"] = dict(verdict="observed",
                               reading="after_fragment" if first_set > f10 else "before_fragment",
                               items=[e[3] for e in sets if len(e) > 3])
    remote = [e for e in ev10 + ev30 if e[:2] == ["remote", "start"]]
    registered = any(e[:2] == ["register", "start"] and e[2:3] == ["1"] for es in events.values() for e in es)
    out["remote"] = dict(verdict="observed" if registered else "inconclusive",
                         reading=("received" if remote else "not_received") if registered else None,
                         count=len(remote), **({} if registered else {"why": "the registration was not logged"}))
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    reads, part = plan["experiment"]["reads"], plan["experiment"]["part"]
    lines = lines_of(run)
    own, events = attribute(lines, reads)
    asked = {r["tag"] for r in reads}
    result = dict(part=part, profile="test", test_plugins=plan.get("test_profile", {}).get("plugins"),
                  design_sha256=plan["experiment"].get("design_sha256"),
                  protocol_sha256=plan["experiment"].get("protocol_sha256"),
                  probe_log=dict(calls=len(asked), answered=len(asked & set(own))),
                  cell=cell(run, plan, own, reads),
                  papyrus_events=[[k] + w for s, t, k, w in lines if s == "papyrus" and t == "ev"])
    if part == "T":
        import analyze_tt
        own, events = analyze_tt.attribute(lines, reads)
        result["probe_log"]["answered"] = len(asked & set(own))
        result["cell"] = cell(run, plan, own, reads)
        result["talk"] = analyze_tt.analyse(run, plan, own, events)
        if not result["cell"]["passed"]:
            result["void"] = True
        write_json(run / "analysis-tp.json", result)
        return result
    if part in ("B", "S"):
        import analyze_tc
        result["bisection"] = analyze_tc.analyse_v3(run, plan, own)
        problems = [f"{v['room']} visit {v['visit']}: {m}" for v in result["bisection"]["visits"] for m in v["problems"]]
        result["cell"] = dict(result["cell"], passed=result["cell"]["passed"] and not problems,
                              mismatches=result["cell"]["mismatches"] + problems, mode="report")
        write_json(run / "analysis-tp.json", result)
        return result
    if part == "C":
        import analyze_tc
        result["cellcheck"] = analyze_tc.analyse(run, plan, own)
        checks = [v["check"] for v in result["cellcheck"]["visits"]]
        bad = [m for c in checks for m in c["mismatches"]]
        result["cell"] = dict(result["cell"], passed=all(c["complete"] for c in checks) and not bad, mismatches=bad,
                              mode="report")
        write_json(run / "analysis-tp.json", result)
        return result
    if part == "W":
        import analyze_tw
        result["walk"] = analyze_tw.analyse(run, plan, own)
        if not result["cell"]["passed"]:
            result["void"] = True
            result["walk"]["reading"] = "void"
        write_json(run / "analysis-tp.json", result)
        return result
    if part == "0":
        result["activations"] = {}
        for r in reads:
            if r["question"] == "activate":
                call = next(c for c in reads if c["question"] == "activatecall" and c["role"] == r["role"])
                mine = own.get(call["tag"], [])
                result["activations"][r["role"]] = dict(
                    result=next((l[1] for l in mine if l[0] == "activate"), None),
                    events=[e for e in events.get(r["tag"], []) if e[0] in ("acti", "alias")])
        result["before_events"] = events.get("before", [])
    elif part == "2":
        inputs = plan["experiment"]["inputs"]
        result["groups"] = dict(G9=g9(reads, own, events, inputs), G10=g10(reads, own, events, inputs),
                                G11=g11(reads, own), G12=g12(reads, own, events), G13=g13(reads, own, events))
        if inputs.get("lab", 1) >= 2:
            result["groups"]["G14"] = g14(reads, own)
        result["before_events"] = events.get("before", [])
    elif part == "1":
        result["groups"] = dict(G1=g1(reads, own, events), G2=g2(reads, own, events), G3=g3(reads, own, events),
                                G4=g4(reads, own, events), G5=g5(reads, own, events), G6=g6(reads, own, events),
                                G7=g7(reads, own, events), G8=g8(reads, own, events))
    elif part in D.TP3_PARTS:
        # TP3 (docs/tp3-preregistration.md): both parts' groups, G1 with the reading earlier runs observed, then each
        # rule's reading against the engine's candidate.
        inputs = plan["experiment"]["inputs"]
        result["groups"] = dict(G1=g1(reads, own, events, every_before=True), G2=g2(reads, own, events),
                                G3=g3(reads, own, events), G4=g4(reads, own, events), G5=g5(reads, own, events),
                                G6=g6(reads, own, events), G7=g7(reads, own, events), G8=g8(reads, own, events),
                                G9=g9(reads, own, events, inputs), G10=g10(reads, own, events, inputs),
                                G11=g11(reads, own, hidden=True), G12=g12(reads, own, events),
                                G13=g13(reads, own, events), G14=g14(reads, own))
        result["before_events"] = events.get("before", [])
    if part in D.TP4_PARTS:
        # TP4 (docs/tp4-preregistration.md): groups G15 to G19 on the quest lab version 5.
        import analyze_tp4
        result["groups"] = analyze_tp4.groups(reads, own, events, plan["experiment"]["inputs"])
        result["before_events"] = events.get("before", [])
    if part != "0" and not result["cell"]["passed"]:
        for g in result["groups"].values():
            g["verdict"], g["why"] = "void", "the cell check did not pass"
            g.pop("reading", None)
            for sub in list(g.values()):
                for v in (sub.values() if isinstance(sub, dict) else ()):
                    if isinstance(v, dict) and "verdict" in v:
                        v["verdict"], v["why"] = "void", "the cell check did not pass"
                        v.pop("reading", None)
                if isinstance(sub, dict) and "verdict" in sub:
                    sub["verdict"], sub["why"] = "void", "the cell check did not pass"
                    sub.pop("reading", None)
    if part in D.TP3_PARTS:
        result["rules"] = tp3_rules(result["groups"])
    if part in D.TP4_PARTS:
        import analyze_tp4
        result["rules"] = analyze_tp4.rules(result["groups"])
    write_json(run / "analysis-tp.json", result)
    return result


def tp3_rules(groups):
    """Each TP3 rule's reading (docs/tp3-preregistration.md, Decision): the reading of its group (or of the named
    sub-reading, or every named function's), the same in every group it is read in; `agrees` when that reading is an
    engine candidate, `departs` when it is another, `inconclusive` otherwise. At best observed (test profile)."""
    out = {}
    for rule, (names, key, engine, seen_before) in D.TP3_RULES.items():
        readings, why = [], None
        for name in names:
            g = groups.get(name) or {}
            k = key.get(name) if isinstance(key, dict) else key
            if isinstance(k, tuple):
                xs = [(f"{name}.{f}", (g.get("functions") or {}).get(f) or {}) for f in k]
            else:
                xs = [(f"{name}.{k}" if k else name, (g.get(k) or {}) if k else g)]
            for where, x in xs:
                if x.get("verdict") != "observed":
                    why = why or f"{where}: {x.get('verdict')} ({x.get('why')})"
                readings.append(x.get("reading"))
        row = dict(groups=list(names), engine=list(engine), seen_before=seen_before, readings=readings,
                   profile="test")
        if why:
            row.update(verdict="inconclusive", outcome="inconclusive", why=why)
        elif all(r in engine for r in readings):
            row.update(verdict="observed", outcome="agrees")
        elif len(set(readings)) == 1:
            row.update(verdict="observed", outcome="departs", reading=readings[0])
        else:
            row.update(verdict="inconclusive", outcome="inconclusive", why="the groups read different readings")
        out[rule] = row
    return out


# ------------------------------------------------------------------------------------------- TP2 (part 2)

def _id(inputs, role):
    return str(inputs["load_order_base"] | inputs["forms"][role]["id"])


def _lines(own, read, kind):
    return [l[1:] for l in own.get(read["tag"], []) if l[0] == kind]


def _drive_events(reads, events, group, question, **match):
    """The events of the drive reads of `group` and `question` matching `match`, in order, one list per read."""
    return [events.get(r["tag"], []) for r in reads if r.get("group") == group and r["question"] == question
            and all(r.get(k) == v for k, v in match.items())]


def g9(reads, own, events, inputs):
    """vmad_reference_scripts_v1 on the activator's two references (from their OnActivate lines)."""
    kw = _id(inputs, "kw_lab")
    seen = {}
    for role in ("r_acti_1", "r_acti_2"):
        ev = [e for es in _drive_events(reads, events, "G9", "activate", role=role) for e in es
              if e[:2] == ["acti", "activate"] and len(e) >= 7]
        seen[role] = ev[0][3:7] if ev else None
    base, own_entry = ["1", "10", "99", kw], {"base_then_reference": ["1", "20", "99", kw],
                                             "reference_replaces": ["0", "20", "99", "0"],
                                             "base_only": ["1", "10", "99", kw]}
    out = dict(group="G9", rule=D.TP2_RULES["refscripts"], profile="test",
               values={k: v for k, v in seen.items()}, record_no_variable=[v[2] if v else None for v in seen.values()])
    if None in seen.values():
        out.update(verdict="inconclusive", why="an activation line is missing")
        return out
    agree = {k: seen["r_acti_1"] == base and seen["r_acti_2"] == v for k, v in own_entry.items()}
    winners = [k for k, ok in agree.items() if ok]
    out["agree"] = agree
    if len(winners) == 1:
        out.update(verdict="observed", reading=winners[0])
    else:
        out.update(verdict="inconclusive", why="no candidate agrees" if not winners else "candidates not separated")
    return out


def g10(reads, own, events, inputs):
    out = dict(group="G10", profile="test")
    want = {0: _id(inputs, "r_marker"), 1: _id(inputs, "r_acti_1")}
    refs = {}
    for r in reads:
        if r.get("group") == "G10" and r["question"] == "aliasref":
            l = _lines(own, r, "aliasref")
            refs[(r["phase"], r["alias"])] = l[0][2] if l and len(l[0]) >= 3 else None
    out["aliasref"] = {f"{p} {a}": v for (p, a), v in refs.items()}
    cands = dict(forced_while_running={"before": "0", "running": True, "stopped": "0"},
                 forced_always={"before": True, "running": True, "stopped": True},
                 never={"before": "0", "running": "0", "stopped": "0"})
    if None in refs.values() or len(refs) != 6:
        out["forced"] = dict(rule=D.TP2_RULES["forced"], verdict="inconclusive", why="an alias read is missing")
    else:
        agree = {k: all(refs[(p, a)] == (want[a] if e is True else e) for p, e in c.items() for a in (0, 1))
                 for k, c in cands.items()}
        winners = [k for k, ok in agree.items() if ok]
        out["forced"] = dict(rule=D.TP2_RULES["forced"], agree=agree, **(
            dict(verdict="observed", reading=winners[0]) if len(winners) == 1 else
            dict(verdict="inconclusive", why="no candidate agrees" if not winners else "candidates not separated")))
    props = [e for es in _drive_events(reads, events, "G10", "start") + _drive_events(reads, events, "G10", "reset")
             for e in es if e[:2] == ["props", "alias"] and len(e) >= 6]
    if not props:
        out["alias_value"] = dict(rule=D.TP2_RULES["aliasvalue"], verdict="inconclusive", why="no properties line")
    else:
        got = props[0][2:6]
        exp = [want[0], want[1], _id(inputs, "r_marker2"), "4"]
        out["alias_value"] = dict(rule=D.TP2_RULES["aliasvalue"], values=got, verdict="observed",
                                  reading="alias_values" if got == exp else "other")
    events_by_phase = {}
    for phase in ("running", "stopped"):
        evs = [e for es in _drive_events(reads, events, "G10", "activate", phase=phase) for e in es]
        events_by_phase[phase] = (any(e[:2] == ["alias", "activate"] for e in evs),
                                  any(e[:2] == ["acti", "activate"] for e in evs))
    alias_ran = {p: v[0] for p, v in events_by_phase.items()}
    if not all(v[1] for v in events_by_phase.values()):
        out["alias_event"] = dict(verdict="inconclusive", why="the reference's own OnActivate line is missing",
                                  alias_lines=alias_ran)
    else:
        reading = {(True, False): "while_filled", (False, False): "never", (True, True): "always"}.get(
            (alias_ran["running"], alias_ran["stopped"]), "other")
        out["alias_event"] = dict(verdict="observed", reading=reading, alias_lines=alias_ran)
    return out


def g11(reads, own, hidden=False):
    """G11. TP3 (hidden) adds the reading tp-2 to tp-10 observed: hiding the completed objective reads it not
    completed."""
    rs = [r for r in reads if r.get("group") == "G11" and r["question"] == "objective"]
    got = {}
    for r in rs:
        l = _lines(own, r, "objective")
        got[(r["phase"], r["index"], r["action"], r["value"])] = tuple(l[0][1:4]) if l and len(l[0]) >= 4 else None
    out = dict(group="G11", profile="test", reads={" ".join(map(str, k)): v for k, v in got.items()})
    sets = [got.get(("set", i, a, v)) for i, a, v in D.OBJECTIVE_ACTIONS]
    cands = dict(as_set=[("1", "0", "0"), ("1", "1", "0"), ("0", "0", "1"), ("0", "1", "0")],
                 display_only=[("1", "0", "0"), ("1", "0", "0"), ("0", "0", "0"), ("0", "0", "0")],
                 not_kept=[("0", "0", "0")] * 4)
    if hidden:
        cands["hide_clears_completed"] = [("1", "0", "0"), ("1", "1", "0"), ("0", "0", "1"), ("0", "0", "0")]
    if None in sets:
        out["objectives"] = dict(rule=D.TP2_RULES["objectives"], verdict="inconclusive", why="a read is missing")
    else:
        winners = [k for k, c in cands.items() if c == sets]
        out["objectives"] = dict(rule=D.TP2_RULES["objectives"], **(
            dict(verdict="observed", reading=winners[0]) if winners else dict(verdict="inconclusive",
                                                                              why="no candidate agrees")))
    stopped = [got.get(("stopped", i, 0, 0)) for i in D.OBJECTIVES]
    final = {10: sets[3], 20: sets[2]}
    if None in stopped or None in sets:
        out["stop"] = dict(rule=D.TP2_RULES["stop"], verdict="inconclusive", why="a read is missing")
    else:
        kept = [s[1:] == final[i][1:] for s, i in zip(stopped, D.OBJECTIVES)]
        cleared = [s[1:] == ("0", "0") for s in stopped]
        reading = "kept" if all(kept) else "cleared" if all(cleared) else "other"
        out["stop"] = dict(rule=D.TP2_RULES["stop"], verdict="observed", reading=reading, values=stopped)
    return out


G14_CANDIDATES = dict(
    # steps 2 and 3 (objective 20 hidden after completion, then shown again), as (displayed, completed, failed)
    kept=[("0", "1", "0"), ("1", "1", "0")],
    hide_clears_completed=[("0", "0", "0"), ("1", "0", "0")],
    hide_masks_completed=[("0", "0", "0"), ("1", "1", "0")])


def g14(reads, own):
    """G14 (docs/tp4-protocol.md): which candidate the hide and show again of a completed objective fit; every read
    reported (step 6, a failed objective hidden, is reported only)."""
    rs = sorted((r for r in reads if r.get("group") == "G14" and r["question"] == "objective"), key=lambda r: r["step"])
    got = []
    for r in rs:
        l = _lines(own, r, "objective")
        got.append(tuple(l[0][1:4]) if l and len(l[0]) >= 4 else None)
    out = dict(group="G14", rule=D.G14_RULE, profile="test", reads=[list(g) if g else None for g in got])
    first = [("1", "0", "0"), ("1", "1", "0")]
    if len(got) != len(D.G14_ACTIONS) or None in got[:4]:
        out.update(verdict="inconclusive", why="a read is missing")
    elif got[:2] != first:
        out.update(verdict="inconclusive", why="showing and completing did not read as set")
    else:
        winners = [k for k, c in G14_CANDIDATES.items() if c == got[2:4]]
        out.update(dict(verdict="observed", reading=winners[0]) if winners else
                   dict(verdict="inconclusive", why="no candidate agrees"))
    return out


def g12(reads, own, events):
    out = dict(group="G12", profile="test", functions={})
    for fn in ("fn56", "fn72", "fn47"):
        rs = [r for r in reads if r.get("group") == "G12" and r.get("case") == fn and r["question"] == "round"]
        rows, void = [], False
        for r in rs:
            ok = round_state(r, own)[0]
            if fn == "fn47":
                sc = next((x for x in reads if x["question"] == "setcount" and x["target"] == r["count"]), None)
                l = _lines(own, sc, "setcount") if sc else []
                ok = ok and bool(l) and len(l[0]) >= 2 and l[0][1] == str(r["count"])
            void = void or not ok
            rows.append(dict(stage=r["stage"], holds=r["holds"], valid=ok, first=ran_first(r, events)))
        if not rs or void:
            v = dict(verdict="inconclusive", why="a round is void")
        else:
            v = dict(verdict="observed", reading="as_written" if all(x["first"] == x["holds"] for x in rows)
                     else "not_as_written")
        out["functions"][fn] = dict(rule=D.TP2_RULES[fn], rounds=rows, **v)
    return out


def g13(reads, own, events):
    """tp-1's G1 reading (every holding entry, conditions read before the stage is current) at new stages: every
    TP2 round of a stage with [condition, none] entries, and q_entries 20 again."""
    rounds = []
    for r in reads:
        if r["question"] != "round" or r.get("group") not in ("G12", "G13"):
            continue
        ok = round_state(r, own)[0]
        if not ok:
            rounds.append(None)
            continue
        quest, st = r["quest"], r["stage"]
        seen = set(frags(events.get(r["tag"], []), SHORT[quest]))
        if r.get("case") == "state3":
            # Lab version 4's stage 50, [== 50, < 50, none], after a reset (the stage before it 0): read after the
            # stage is current, == 50 holds; read before, < 50 holds.
            eq, lt, none = f"{st}_0", f"{st}_1", f"{st}_2"
            exp = dict(first_after={eq}, every_after={eq, none}, first_before={lt}, every_before={lt, none},
                       every={eq, lt, none})
            rounds.append((seen, exp))
            continue
        after = before = r.get("holds")
        if r.get("case") == "state":
            after, before = True, False
        first, second = f"{st}_0", f"{st}_1"

        def run(h, every):
            return ({first, second} if every else {first}) if h else {second}
        exp = dict(first_after=run(after, False), every_after=run(after, True), first_before=run(before, False),
                   every_before=run(before, True), every={first, second})
        rounds.append((seen, exp))
    out = verdict("G13", rounds, ("first_after", "every_after", "first_before", "every_before", "every"), len(rounds))
    out["rules"] = [D.TP2_RULES["entries"], D.TP2_RULES["state"]]
    return out


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_tp.py RUN")
    a = analyse(argv[0])
    p = a["probe_log"]
    c = a["cell"]
    head = (f"TP{a['part']}: {p['answered']} of {p['calls']} probe calls answered; cell check "
            f"{'passed' if c['passed'] else 'FAILED'} (index {c['plugin_index']}, {len(c['mismatches'])} mismatch(es))")
    if a["part"] == "C":
        import analyze_tc
        print(f"{head}; {analyze_tc.summary(a)}")
        return 0
    if a["part"] in ("B", "S"):
        import analyze_tc
        print(f"{head}; {analyze_tc.summary_v3(a)}")
        return 0
    if a["part"] == "W":
        import analyze_tw
        print(f"{head}; {analyze_tw.summary(a)}")
        return 0
    if a["part"] == "T":
        import analyze_tt
        print(f"{head}; {analyze_tt.summary(a)}")
        return 0
    if a["part"] == "0":
        acts = {k: v["result"] for k, v in a["activations"].items()}
        print(f"{head}; activations {acts}")
    else:
        v = {}
        for k, g in a["groups"].items():
            if "verdict" in g:
                v[k] = g["verdict"] if "reading" not in g else f"{g['verdict']} {g['reading']}"
            for sk, sub in g.items():
                for name, x in ((sub.items() if sk == "functions" else [(sk, sub)]) if isinstance(sub, dict) else ()):
                    if isinstance(x, dict) and "verdict" in x and k not in ("G9", "G13"):
                        v[f"{k}.{name}"] = x["verdict"] if "reading" not in x else f"{x['verdict']} {x['reading']}"
        if a["part"] in D.TP3_PARTS + D.TP4_PARTS:
            n = {}
            for row in a["rules"].values():
                n[row["outcome"]] = n.get(row["outcome"], 0) + 1
            departs = {k: row["reading"] for k, row in a["rules"].items() if row["outcome"] == "departs"}
            print(f"{head}; verdicts {v}; rules {dict(sorted(n.items()))}; departs {departs}")
            return 0
        print(f"{head}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
