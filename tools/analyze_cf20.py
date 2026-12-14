# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF20's analysis (docs/cf20-preregistration.md). Part K: each of the probe's revision 3 calls and closed-list changes
against its known case. No rule of the engine is judged: `checks` holds one entry per call or change, `pass`, `fail`
(answered, not as the known case requires) or `unread` (no answer). The
lock state read in the cell and the movable reference's pose are checked as answered only; what they say against the
records is reported (that is the rules' question, not a known case); `revision_3` is `pass` when every check passes,
`fail` when any fails, else `unread`. Lock events our second script wrote are reported, never checked.

Part W (design version 4): part K's checks as above, the Windows gate of the probe's revision 3, and three rules:

- `inventory_set_by_caller_v1`, its removeitem half: each row's count after each removeitem against the count before
  less the count removed, never below 0. A step is judged when both counts answered. `supports` when every judged
  removal agrees with at least MIN_R_ROWS rows judged at each removal step, `contradicts` when one disagrees, `open`
  otherwise. The additem steps are reported.
- the ammunition, by AM2's tests (tools/analyze_am2.py, docs/am2.md, unchanged): `inventory_weapon_ammo_two_draws_v1`
  supports when every listed case is `confirmed` at `k=2` and every direct case at `k=1`, contradicts when one is
  `corrected` or `unexplained`, otherwise open; `inventory_weapon_ammo_actor_own_v1` is AM2's actor claim (the larger
  of two draws), `confirmed` read as supports, `corrected` or `unexplained` as contradicts, else open.
- `inventory_leveled_max_count_first_forms_v1` over the maximum-count lists, each judged by AM2's list test: a variant
  is separated from `first_forms` when its exact distribution differs from `first_forms`' by a total variation of at
  least SEPARATION_TV on one of the lists. `supports` when `first_forms` is consistent in every judged list and each
  separated variant is rejected in at least one; `contradicts` when `first_forms` is rejected in a judged list; `open`
  otherwise. Variants not separated at these lists are reported as such.
Writes analysis-cf20.json in the run folder."""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json
import cf20_design as D
import probe_reads


def first(found, tag):
    lines = found.get(tag)
    return lines[0] if lines else None


def parsed(found, read):
    x = first(found, read["tag"])
    return probe_reads.parse(*x) if x else None


def angle_diff(a, b):
    d = abs(a - b) % 360
    return min(d, 360 - d)


def pose_is(p, pos, rot, pos_tol, angle_tol):
    return (max(abs(p[c] - v) for c, v in zip(("x", "y", "z"), pos)) <= pos_tol
            and max(angle_diff(p[c], v) for c, v in zip(("ax", "ay", "az"), rot)) <= angle_tol)


def verdict(cond):
    return "pass" if cond else "fail"


def checks(found, reads, inputs, log_text):
    k, T = inputs["k"], D.TOL
    out = {}
    by = {}
    for r in reads:
        by.setdefault(r["question"], []).append(r)

    def put(name, value, detail=None):
        out[name] = dict(result=value, **({"detail": detail} if detail is not None else {}))

    # HasEffect beside the console's own read through the scratch global
    console = {}
    for r in by.get("console_effect", []):
        x = first(found, r["tag"])
        if x and x[0] == "global" and x[1] and NUMBER.fullmatch(x[1][-1]):
            console[r["role"]] = float(x[1][-1])
    for r in by.get("haseffect", []):
        p = parsed(found, r)
        name = f"haseffect:{r['role']}"
        if p is None:
            put(name, "unread")
        elif r["role"] == "not_effect":
            put(name, verdict(p == dict(found=False)))
        else:
            c = console.get(r["role"])
            if c is None or c == k["sentinel"]:
                put(name, "unread", "the console's read did not answer")
            else:
                put(name, verdict(p.get("found") and p["actor"] == D.PLAYER_ID and int(p["has"]) == int(c)),
                    dict(probe=int(p["has"]) if p.get("found") else None, console=c))
    # ScriptState
    for r in by.get("sstate", []):
        p = parsed(found, r)
        name = f"sstate:{r['role']}"
        put(name, "unread" if p is None else verdict(p.get("found") and p["script"] is r["attached"]),
            None if p is None else p.get("state"))
    # getiscurrentweather in the console's set
    values = {}
    for r in by.get("weather", []):
        x = first(found, r["tag"])
        if x and x[1] and NUMBER.fullmatch(x[1][-1]):
            values[r["role"]] = float(x[1][-1])
    if not by.get("weather"):
        pass                                  # a part without the weather reads (part F)
    elif len(values) < len(by.get("weather", [])):
        put("set_getiscurrentweather", "unread")
    else:
        ok = all(v in (0.0, 1.0) for v in values.values()) and sum(values.values()) <= 1
        put("set_getiscurrentweather", verdict(ok), values)
    # removeitem: the count after the add and after each removal
    holds = {}
    for r in by.get("holds", []):
        x = first(found, r["tag"])
        holds[r["at"]] = int(x[1][0]) if x and x[1] and INTEGER.fullmatch(x[1][0]) else None
    want = [("added", D.ADD)]
    left = D.ADD
    for n in D.REMOVE:
        left -= n
        want.append((f"removed{n}", left))
    if not by.get("holds"):
        pass                                  # a part without the count reads (part F)
    elif holds.get("start") is None or any(holds.get(a) is None for a, _ in want):
        put("removeitem", "unread", holds)
    else:
        put("removeitem", verdict(all(holds[a] == holds["start"] + v for a, v in want)), holds)
    # Angle and LockState in the cell, against the records
    for r in by.get("angle", []):
        p = parsed(found, r)
        name = f"angle:{r['role']}:{r['at']}"
        if p is None:
            put(name, "unread")
        elif r["role"] == "player":
            put(name, verdict(p.get("found") and p["id"] == D.PLAYER_ID))
        else:
            ref = k[r["role"]]
            agrees = p.get("found") and pose_is(p, ref["pos"], ref["rot"], T["record_pos"], T["angle"])
            if r["role"] == "target":      # a static does not move: its record's pose is the known case
                put(name, verdict(p.get("found") and p["id"] == ref["id"] and agrees))
            else:                          # a movable item may settle after the load: answered, record agreement reported
                put(name, verdict(p.get("found") and p["id"] == ref["id"]), dict(record_pose=bool(agrees)))
    for r in by.get("lockstate", []):
        p = parsed(found, r)
        ref = k[r["role"]]
        name = f"lockstate:{r['role']}"
        if p is None:
            put(name, "unread")
        else:  # answered for its reference; what it says against the lock record is the rule's (reported)
            put(name, verdict(p.get("found") and p["id"] == ref["id"]),
                dict(locked=p.get("locked"), level=p.get("level"), record_lock=ref["lock"]))
    for r in by.get("lockwatch", []):
        p = parsed(found, r)
        put(f"lockwatch:{r['role']}", "unread" if p is None else verdict(p.get("found") and p["registered"]))
    for r in by.get("lockset", []):
        p = parsed(found, r)
        put(f"lockset:{r['role']}:{r['lock']}", "unread" if p is None else
            verdict(p.get("found") and p["after"]["locked"] == bool(r["lock"])))
    # MoveRef: onto the target's position; with the target's rotation asked, its rotation (the known case); without,
    # reported only (the rule's question)
    tgt = k["target"]
    moved = {}
    for r in by.get("moveref", []):
        p = parsed(found, r)
        name = f"moveref:{r['match']}"
        if p is None or not p.get("found"):
            put(name, "unread" if p is None else "fail")
            continue
        a = p["after"]
        at = max(abs(a[c] - v) for c, v in zip(("x", "y", "z"), tgt["pos"])) <= D.TOL["pos"]
        moved[r["match"]] = dict(kept_own=max(angle_diff(a[c], p["before"][c]) for c in ("ax", "ay", "az")),
                                 to_target=max(angle_diff(a[c], v) for c, v in zip(("ax", "ay", "az"), tgt["rot"])))
        if r["match"]:
            put(name, verdict(at and moved[1]["to_target"] <= T["angle"]), moved[1])
        else:
            put(name, verdict(at), moved[0])
    events = probe_reads.lock_events(log_text)
    return out, dict(lock_events=events, moved=moved)


SEPARATION_TV = 0.15


def first_forms_rule(lists, am):
    import am2_lists
    variants = am2_lists.LVLM_VARIANTS
    tv = lambda a, b: float(sum(abs(a.get(o, 0) - b.get(o, 0)) for o in set(a) | set(b)) / 2)
    far = {v: 0.0 for v in variants}
    for c in am["lvlm_cases"]:
        d = am2_lists.distributions(am, c["list"])
        for v in variants:
            far[v] = max(far[v], tv(d[v], d["first_forms"]))
    separated = [v for v in variants if v != "first_forms" and far[v] >= SEPARATION_TV]
    judged = [r for r in lists if r.get("variants")]
    ff = all("first_forms" in r["consistent"] for r in judged)
    rejected = {v: any(v not in r["consistent"] for r in judged) for v in separated}
    outcome = ("contradicts" if judged and not ff else
               "supports" if judged and ff and all(rejected.values()) and len(judged) == len(am["lvlm_cases"]) else "open")
    return dict(outcome=outcome, judged=len(judged), separated=separated, not_separated=[v for v in variants
                if v != "first_forms" and v not in separated], separated_rejected=rejected,
                largest_tv={v: round(x, 4) for v, x in far.items()})


def _am_rule(verdict):
    return {"confirmed": "supports", "corrected": "contradicts", "unexplained": "contradicts"}.get(verdict, "open")


def part_w(found, reads, inputs):
    import analyze_am2 as M
    # the removeitem rows
    counts = {}
    for r in reads:
        if r["question"] == "r_holds":
            x = first(found, r["tag"])
            counts[(r["role"], r["step"])] = int(x[1][0]) if x and x[0] == "holds" and x[1] and INTEGER.fullmatch(x[1][0]) else None
    changes = [("add", D.R_ADD)] + [("remove", n) for n in D.R_REMOVE] + [("add", D.R_READD), ("remove", D.R_OVER)]
    rows, judged_per_step, wrong = [], {}, []
    for row in inputs["r"]["rows"]:
        out = dict(role=row["role"], kind=row["kind"], steps=[])
        for n, (kind, x) in enumerate(changes, 1):
            a, b = counts.get((row["role"], n - 1)), counts.get((row["role"], n))
            if a is None or b is None:
                out["steps"].append(dict(step=n, change=kind, by=x, judged=False))
                continue
            want = a + x if kind == "add" else max(0, a - x)
            ok = b == want
            out["steps"].append(dict(step=n, change=kind, by=x, judged=True, agrees=ok, before=a, after=b))
            if kind == "remove":
                judged_per_step[n] = judged_per_step.get(n, 0) + 1
                if not ok:
                    wrong.append(f"{row['role']}:{n}")
        rows.append(out)
    removal_steps = [n for n, (kind, _) in enumerate(changes, 1) if kind == "remove"]
    enough = all(judged_per_step.get(n, 0) >= D.MIN_R_ROWS for n in removal_steps)
    setc = dict(outcome="contradicts" if wrong else "supports" if enough else "open", disagreeing=wrong,
                judged_per_removal=judged_per_step, rows=rows,
                additem_agrees=all(x["agrees"] for r in rows for x in r["steps"] if x["judged"] and x["change"] == "add"),
                note="the removeitem half; the additem half was EX1's (explore-19)")
    # the ammunition
    am = inputs["am"]
    shape = json.loads(json.dumps(am))
    ammo = M.ammo_rows(found, [r for r in reads if r.get("question") == "ammo"], shape)
    lists = M.list_rows(found, [r for r in reads if r.get("question") == "lvlm"], shape)
    slim = lambda r: {k: v for k, v in r.items() if k not in ("models", "variants", "tag")}
    two = [r for r in ammo if r["group"] in ("two_draws_listed", "two_draws_direct")]
    vs = [r.get("verdict") for r in two]
    two_out = ("contradicts" if any(v in ("corrected", "unexplained") for v in vs) else
               "supports" if two and all(v == "confirmed" for v in vs) else "open")
    ffr = first_forms_rule(lists, shape)
    own = M.ammo_claims(ammo)["an actor's own directly held weapon: the larger of two draws"]
    verdicts = {"inventory_set_by_caller_v1": setc["outcome"], "inventory_weapon_ammo_two_draws_v1": two_out,
                "inventory_leveled_max_count_first_forms_v1": ffr["outcome"],
                "inventory_weapon_ammo_actor_own_v1": _am_rule(own["verdict"])}
    detail = dict(set_by_caller=setc, two_draws=dict(cases=[slim(r) for r in two]),
                  first_forms=dict(rule=ffr, cases=[slim(r) for r in lists]),
                  actor_own=dict(claim=own, cases=[slim(r) for r in ammo if r["group"] == "actor_own"]))
    return detail, verdicts


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc, revision 3) and our second script's lock events; "
                  "known cases in docs/cf20-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"),
                  verdicts={})
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf20.json", result)
        return result
    data = log.read_bytes()
    text = data.decode("latin-1")
    found = probe_lines(text)
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    c, reported = checks(found, reads, e["inputs"], text)
    states = {x["result"] for x in c.values()}
    result.update(checks=c, revision_3="fail" if "fail" in states else "pass" if states == {"pass"} else "unread",
                  reported=reported)
    if e["part"] == "W":
        detail, verdicts = part_w(found, reads, e["inputs"])
        result.update(w=detail, verdicts=verdicts)
    write_json(run / "analysis-cf20.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf20.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    bad = sorted(k for k, x in (a.get("checks") or {}).items() if x["result"] != "pass")
    print(f"CF20 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; revision 3 "
          f"{a.get('revision_3')}; not passed {bad}" + (f"; verdicts {a['verdicts']}" if a.get("verdicts") else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
