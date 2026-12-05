#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""AV1 analysis (docs/av1.md): the probe's log and the snapshots of one part,
read into numbers and the verdicts of the decision rules fixed in docs/av1.md.

    python3 tools/analyze_av1.py RUN

Writes RUN/analysis-av1.json: numbers, role labels of the private input, the
method, counts and hashes. Roles are the operator's own labels; the public
summary (harness_result.py) keeps them only when they are plain words.
"""
import hashlib
import json
import math
from pathlib import Path
import sys

from analysis_common import load_run, numeric_settings
from analyze_jump import NUMBER_WORD, probe_lines
from experiment_core import write_json

TOLERANCE = 1e-3
KINDS = {"XPForLevel": "xpfor", "Player": "player", "Values": "values", "Level": "level", "Change": "change",
         "RewardXP": "reward", "Placed": "placed"}


def numbers(found, read):
    """The numbers of one probe line, or (None, reason)."""
    tag = read["tag"]
    if tag not in found:
        return None, "no line of this read in the probe's log"
    kind, words = found[tag]
    if kind != KINDS[read["function"]]:
        return None, f"the line under this tag is a {kind} line"
    if words == ["none"]:
        return None, "the probe found no form of that kind"
    if not all(NUMBER_WORD.fullmatch(w) for w in words):
        return None, "a word of the line is not a number"
    return [float(w) for w in words], None


def close(a, b, tolerance=TOLERANCE):
    return a is not None and b is not None and abs(a - b) <= tolerance


def maximum(value, percentage):
    """The maximum from GetValue and GetValuePercentage (value / percentage), None at 0."""
    if value is None or percentage is None or abs(percentage) < 1e-9:
        return None
    return value / percentage


def curve_hypothesis(level, base, bump):
    """Total XP to obtain a level under the hypothesis from the two settings:
    (L-1) * base + bump * (L-1)(L-2)/2, so the step from L to L+1 is base + (L-1) * bump."""
    return (level - 1) * base + bump * (level - 1) * (level - 2) / 2


def snapshot_rows(snapshot):
    rows = {}
    for row in (snapshot or {}).get("player", {}).get("actor_values", []):
        if row.get("editor_id"):
            rows[str(row["editor_id"]).casefold()] = row
    return rows


def snapshot_value(snapshot, editor_id, field):
    row = snapshot_rows(snapshot).get(str(editor_id).casefold())
    value = row.get(field) if row else None
    return float(value) if type(value) in (int, float) and math.isfinite(value) else None


def snapshot_level(snapshot):
    level = (snapshot or {}).get("player", {}).get("level")
    return level if type(level) is int else None


def xp_curve(found, reads, settings):
    values = {}
    for r in reads:
        if r["question"] == "xp_curve":
            got, _ = numbers(found, r)
            values[r["level"]] = got[0] if got else None
    base, bump = settings.get("iXPBase"), settings.get("iXPBumpBase")
    rows, checked, agree = [], 0, 0
    for level in sorted(values):
        expected = curve_hypothesis(level, base, bump) if base is not None and bump is not None and level >= 1 else None
        same = close(values[level], expected, 0) if values[level] is not None and expected is not None else None
        if same is not None:
            checked += 1; agree += same
        rows.append(dict(level=level, total_xp=values[level], hypothesis=expected, same=same))
    steps = [dict(level=level, step_to_next=values[level + 1] - values[level])
             for level in sorted(values) if level >= 1 and values.get(level) is not None and values.get(level + 1) is not None]
    read = sum(v is not None for v in values.values())
    verdict = ("confirmed" if checked and agree == checked and read == len(values) else
               "corrected" if checked and agree < checked else "inconclusive")
    return dict(settings=dict(xp_base=base, xp_bump=bump), reads=len(values), read=read, checked=checked,
                agree=agree, verdict=verdict, totals=rows, steps=steps)


def level_from_curve(total, curve):
    """The highest level whose total XP is at most `total` (levels 1 and up), from the measured curve."""
    best = None
    for row in curve["totals"]:
        if row["level"] >= 1 and row["total_xp"] is not None and row["total_xp"] <= total + 1e-6:
            best = row["level"] if best is None or row["level"] > best else best
    return best


def part_a(found, reads, snapshots, inputs, settings, curve):
    values = inputs["actor_values"]
    exp_id = values["experience"]["editor_id"]
    int_id = values["intelligence"]["editor_id"]
    out = {}
    # Question 3: base values.
    expected = inputs.get("base_values", {}).get("expected", {})
    rows = []
    for r in reads:
        if r["question"] != "base_values" or r["function"] == "Player":
            continue
        got, why = numbers(found, r)
        if r["placed"]:
            level, triple = (got[0], got[1:4]) if got and len(got) >= 4 else (None, None)
        else:
            level, triple = None, (got[:3] if got and len(got) >= 3 else None)
        value, base, pct = triple if triple else (None, None, None)
        e = expected.get(r["actor"], {}).get(r["av"], {})
        listed = e.get("listed")
        want = e.get("records") if listed else e.get("default")
        row = dict(actor=r["actor"], av=r["av"], placed=r["placed"], value=value, base=base, percentage=pct,
                   maximum=maximum(value, pct), placed_level=level, listed=listed, derived=bool(e.get("derived")),
                   expected_base=want, base_as_expected=close(base, want) if base is not None and want is not None else None,
                   reason=why)
        if r["actor"] == "player":
            editor = values[r["av"]]["editor_id"]
            start = snapshots.get("start")
            row.update(snapshot_base=snapshot_value(start, editor, "base"),
                       snapshot_current=snapshot_value(start, editor, "current"),
                       snapshot_maximum=snapshot_value(start, editor, "maximum"))
        rows.append(row)
    def tally(selected):
        judged = [x for x in selected if x["base_as_expected"] is not None]
        return dict(rows=len(selected), judged=len(judged), as_expected=sum(x["base_as_expected"] for x in judged))
    plain = [x for x in rows if not x["derived"]]
    out["base_values"] = dict(
        rows=rows,
        listed=tally([x for x in plain if x["listed"] is True]),
        not_listed=tally([x for x in plain if x["listed"] is False]),
        derived=tally([x for x in rows if x["derived"]]),
        verdict_records=_verdict(tally([x for x in plain if x["listed"] is True])),
        verdict_default=_verdict(tally([x for x in plain if x["listed"] is False])))
    # Question 1: XP given through the console.
    steps, total = [], 0
    from av1_design import XP_TOTALS
    start_xp = snapshot_value(snapshots.get("start"), exp_id, "current")
    for i, given in enumerate(XP_TOTALS):
        snap = snapshots.get(f"xp{i}")
        probe = {r["read"]: numbers(found, r)[0] for r in reads if r["question"] == "xp_console" and r["step"] == i}
        xp = snapshot_value(snap, exp_id, "current")
        level = snapshot_level(snap)
        predicted = level_from_curve((start_xp or 0) + given, curve)
        steps.append(dict(step=i, total_given=given, experience=xp, experience_base=snapshot_value(snap, exp_id, "base"),
                          level=level, probe_level=(probe.get("player") or [None] * 7)[6],
                          probe_experience=(probe.get("experience") or [None])[0], level_from_curve=predicted,
                          level_as_curve=level == predicted if level is not None and predicted is not None else None,
                          experience_is_total=close(xp, (start_xp or 0) + given) if xp is not None else None))
    judged = [s for s in steps if s["level_as_curve"] is not None]
    out["xp_console"] = dict(start_experience=start_xp, steps=steps, judged=len(judged),
                             level_as_curve=sum(s["level_as_curve"] for s in judged),
                             experience_is_running_total=all(s["experience_is_total"] for s in steps) if steps else None,
                             verdict=("confirmed" if judged and len(judged) == len(steps) and all(s["level_as_curve"] for s in judged)
                                      else "corrected" if judged and not all(s["level_as_curve"] for s in judged)
                                      else "inconclusive"))
    # Question 1: XP rewards through the game's script function.
    from av1_design import REWARDS
    mod_base, mod_mult = settings.get("fXPModBase"), settings.get("fXPModMult")
    rewards, previous = [], snapshots.get(f"xp{len(XP_TOTALS) - 1}")
    for j, reward in enumerate(REWARDS):
        snap = snapshots.get(f"rw{j}")
        line = next((numbers(found, r)[0] for r in reads if r["question"] == "xp_reward" and r["step"] == j), None)
        before, after = snapshot_value(previous, exp_id, "current"), snapshot_value(snap, exp_id, "current")
        intelligence = snapshot_value(snap, int_id, "current")
        gain = after - before if before is not None and after is not None else None
        n = reward["amount"]
        exact = n if reward["direct"] else (n * (mod_base + mod_mult * intelligence)
                                            if None not in (mod_base, mod_mult, intelligence) else None)
        candidates = {}
        if exact is not None:
            candidates = dict(exact=exact, floor=math.floor(exact + 1e-9), round_half_up=math.floor(exact + 0.5),
                              ceil=math.ceil(exact - 1e-9))
        rewards.append(dict(step=j, amount=n, direct=reward["direct"], intelligence=intelligence, gain=gain,
                            probe_line=line, hypothesis=candidates,
                            matches=sorted(k for k, v in candidates.items() if close(gain, v))))
        previous = snap
    common = None
    for r in rewards:
        common = set(r["matches"]) if common is None else common & set(r["matches"])
    out["xp_reward"] = dict(settings=dict(mod_base=mod_base, mod_mult=mod_mult), steps=rewards,
                            variants_matching_every_step=sorted(common or []),
                            verdict="confirmed" if common else ("corrected" if rewards and all(r["gain"] is not None for r in rewards)
                                                                else "inconclusive"))
    # Question 5: value changes.
    out["changes"] = changes(found, reads, snapshots, values)
    return out


def _verdict(t):
    if not t["judged"]:
        return "inconclusive"
    return "confirmed" if t["as_expected"] == t["judged"] else "corrected"


def _parts(triple):
    value, base, pct = triple
    top = maximum(value, pct)
    return dict(value=value, base=base, maximum=top, damage=None if top is None else value - top)


OPS = ("set", "damage", "restore", "mod")


def changes(found, reads, snapshots, values):
    steps, n = [], 0
    for r in reads:
        if r["question"] != "changes":
            continue
        got, why = numbers(found, r)
        row = dict(actor=r["actor"], av=r["av"], step=r["step"], op=r["op"], amount=r["amount"], reason=why)
        if got and len(got) == 6:
            b, a = _parts(got[:3]), _parts(got[3:])
            row.update(before=b, after=a, delta={k: (None if a[k] is None or b[k] is None else a[k] - b[k])
                                                 for k in ("value", "base", "maximum", "damage")})
        if r["actor"] == "player":
            snap = snapshots.get(f"ch{n}")
            editor = values[r["av"]]["editor_id"]
            row["snapshot"] = {f: snapshot_value(snap, editor, f) for f in ("base", "current", "maximum")}
            n += 1
        steps.append(row)
    rules = {}
    for op in OPS:
        mine = [s for s in steps if s["op"] == op and "delta" in s]
        checks = []
        for s in mine:
            d, b, a, x = s["delta"], s["before"], s["after"], s["amount"]
            if op == "set":
                checks.append(dict(base_is_amount=close(a["base"], x), maximum_moves_with_base=close(d["maximum"], d["base"]),
                                   damage_kept=close(a["damage"], b["damage"])))
            elif op == "damage":
                checks.append(dict(value_down_by_amount=close(d["value"], -x), base_kept=close(d["base"], 0),
                                   maximum_kept=close(d["maximum"], 0)))
            elif op == "restore":
                want = min(x, -b["damage"]) if b["damage"] is not None else None
                checks.append(dict(value_up_to_no_damage=close(d["value"], want), base_kept=close(d["base"], 0),
                                   maximum_kept=close(d["maximum"], 0)))
            else:
                checks.append(dict(maximum_by_amount=close(d["maximum"], x), value_by_amount=close(d["value"], x),
                                   base_kept=close(d["base"], 0), base_by_amount=close(d["base"], x)))
        summary = {}
        for c in checks:
            for k, v in c.items():
                summary.setdefault(k, dict(true=0, false=0))["true" if v else "false"] += 1
        rules[op] = dict(steps=len(mine), checks=summary,
                         holds=sorted(k for k, v in summary.items() if v["false"] == 0 and v["true"] > 0),
                         fails=sorted(k for k, v in summary.items() if v["true"] == 0 and v["false"] > 0),
                         mixed=sorted(k for k, v in summary.items() if v["true"] and v["false"]))
    return dict(steps=steps, per_op=rules)


def part_b(found, reads, snapshots, inputs, curve):
    values = inputs["actor_values"]
    ed = {role: values[role]["editor_id"] for role in values}
    from av1_design import LEVELS
    curve_totals = {row["level"]: row["total_xp"] for row in curve["totals"]}
    points = []
    for level in LEVELS:
        snap = snapshots.get(f"l{level}")
        probe = {r["read"]: numbers(found, r)[0] for r in reads if r["question"] == "levels" and r["level"] == level}
        attr = {k: snapshot_value(snap, ed[k], "current") for k in ("strength", "endurance", "agility") if k in ed}
        model = {}
        if None not in attr.values() and len(attr) == 3:
            model = dict(health=80 + 5 * attr["endurance"] + (level - 1) * (2.5 + 0.5 * attr["endurance"]),
                         action_points=60 + 10 * attr["agility"], carry_weight=200 + 10 * attr["strength"])
        point = dict(level=level, snapshot_level=snapshot_level(snap),
                     probe_level=(probe.get("player") or [None] * 7)[6], attributes=attr,
                     experience=snapshot_value(snap, ed["experience"], "current"),
                     probe_experience=(probe.get("experience") or [None])[0],
                     total_xp_for_level=curve_totals.get(level))
        point["experience_is_total_for_level"] = (close(point["experience"], point["total_xp_for_level"])
                                                  if point["experience"] is not None and point["total_xp_for_level"] is not None else None)
        for role in ("health", "action_points", "carry_weight"):
            triple = probe.get(role)
            point[role] = dict(e1=model.get(role), snapshot_maximum=snapshot_value(snap, ed[role], "maximum"),
                               snapshot_current=snapshot_value(snap, ed[role], "current"),
                               snapshot_base=snapshot_value(snap, ed[role], "base"),
                               probe_value=triple[0] if triple else None, probe_base=triple[1] if triple else None,
                               probe_maximum=maximum(*triple[::2]) if triple else None)
            p = point[role]
            p["snapshot_as_e1"] = close(p["snapshot_maximum"], p["e1"]) if p["e1"] is not None and p["snapshot_maximum"] is not None else None
            p["probe_as_e1"] = close(p["probe_maximum"], p["e1"], 0.01) if p["e1"] is not None and p["probe_maximum"] is not None else None
        points.append(point)
    def count(key, inside):
        rows = [p[r][key] for p in points for r in ("health", "action_points", "carry_weight")
                if inside(p["level"]) and p[r][key] is not None]
        return dict(judged=len(rows), as_e1=sum(rows))
    within = lambda level: level <= 50
    beyond = lambda level: level > 50
    derived = dict(snapshot_within=count("snapshot_as_e1", within), probe_within=count("probe_as_e1", within),
                   snapshot_beyond=count("snapshot_as_e1", beyond), probe_beyond=count("probe_as_e1", beyond))
    derived["verdict_within"] = ("confirmed" if derived["snapshot_within"]["judged"] and
                                 derived["snapshot_within"]["as_e1"] == derived["snapshot_within"]["judged"] and
                                 derived["probe_within"]["as_e1"] == derived["probe_within"]["judged"] else
                                 "corrected" if derived["snapshot_within"]["judged"] else "inconclusive")
    xp_set = [p["experience_is_total_for_level"] for p in points if p["experience_is_total_for_level"] is not None]
    # Question 4: relative levels.
    words = inputs.get("relative", {}).get("words", {})
    rel = {}
    for r in reads:
        if r["question"] != "relative":
            continue
        got, why = numbers(found, r)
        key = ("placed:" if r["placed"] else "reference:") + r["actor"]
        rel.setdefault(key, dict(actor=r["actor"], placed=r["placed"], record=words.get(r["actor"]), points=[]))
        rel[key]["points"].append(dict(player_level=r["level"], level=got[0] if got else None, reason=why))
    for entry in rel.values():
        w = entry["record"] or {}
        names = []
        for p in entry["points"]:
            p["hypotheses"] = relative_candidates(p["player_level"], w) if w else {}
            p["matches"] = sorted(k for k, v in p["hypotheses"].items() if close(p["level"], v))
        judged = [p for p in entry["points"] if p["level"] is not None]
        common = None
        for p in judged:
            common = set(p["matches"]) if common is None else common & set(p["matches"])
        entry["read"] = len(judged)
        entry["variants_matching_every_point"] = sorted(common or [])
        entry["non_whole_points"] = sum(1 for p in judged if w.get("pc_level_mult") and
                                        (p["player_level"] * w["word"]) % 1000)
        # Not a decision rule (added after the first part-B run, see docs/av1.md): the floor held only to the
        # record's own bounds, a lower bound of 0 kept as 0.
        entry["floor_bounds_as_written"] = sum(1 for p in judged if close(p["level"], floor_as_written(
            p["player_level"], w))) if w.get("pc_level_mult") else None
    settling = [e for e in rel.values() if e["non_whole_points"]]
    shared = set.intersection(*(set(e["variants_matching_every_point"]) for e in settling)) if settling else set()
    relative_verdict = ("inconclusive" if not settling else
                        "confirmed" if shared else "corrected")
    xp_diff = [dict(level=p["level"], experience_minus_total=p["experience"] - p["total_xp_for_level"])
               for p in points if p["experience"] is not None and p["total_xp_for_level"] is not None]
    return dict(levels=points, derived=derived,
                experience_after_setlevel=dict(judged=len(xp_set), equals_total_for_level=sum(xp_set),
                                               differences=xp_diff),
                relative=sorted(rel.values(), key=lambda e: (e["placed"], e["actor"])),
                relative_verdict=dict(verdict=relative_verdict, settling_actors=len(settling),
                                      variants_shared_by_settling_actors=sorted(shared)))


def floor_as_written(player_level, record):
    """Post-run observation only: player level x word / 1000 floored, held to [min, max] as the record writes
    them (0 as the lower bound stays 0; 0 as the upper bound is none)."""
    v = math.floor(player_level * record["word"] / 1000 + 1e-9)
    v = max(record.get("min") or 0, v)
    high = record.get("max") or None
    return float(min(high, v) if high else v)


def relative_candidates(player_level, record):
    """Levels the hypotheses give for one actor's record words at a player level: a fixed level is the word;
    a level relative to the player is player level x word / 1000 rounded one of four ways, then held to the
    bounds (a lower bound of 0 read as 1, an upper bound of 0 as none)."""
    if not record.get("pc_level_mult"):
        return dict(fixed=float(record.get("word")))
    x = player_level * record["word"] / 1000
    low = max(1, record.get("min") or 0)
    high = record.get("max") or None
    def hold(v):
        v = max(low, v)
        return float(min(high, v) if high else v)
    def half_even(v):
        return float(round(v))
    return dict(floor=hold(math.floor(x + 1e-9)), round_half_up=hold(math.floor(x + 0.5)),
                round_half_even=hold(half_even(x)), ceil=hold(math.ceil(x - 1e-9)))


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    _, _, snapshots = load_run(run)
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    log = run / "probe.log"
    settings = numeric_settings(snapshots.get("ready", {}))
    result = dict(method="probe user log (papyrus/osp_probe.psc) matched by tag, and the plugin's player snapshots; "
                         "decision rules in docs/av1.md", part=experiment["part"],
                  design_sha256=experiment["design_sha256"], design_version=experiment["design_version"])
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-av1.json", result)
        return result
    data = log.read_bytes()
    found, repeated = probe_lines(data.decode("latin-1"))
    got = sum(1 for r in reads if numbers(found, r)[0] is not None)
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), probe_lines=len(found),
                               repeated_tags=repeated, calls=len(reads), answered=got)
    curve = xp_curve(found, reads, settings)
    result["xp_curve"] = curve
    if experiment["part"] == "A":
        result.update(part_a(found, reads, snapshots, inputs, settings, curve))
    else:
        result.update(part_b(found, reads, snapshots, inputs, curve))
    write_json(run / "analysis-av1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_av1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    print(f"AV1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; "
          f"XP curve {a.get('xp_curve', {}).get('verdict')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
