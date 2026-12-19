# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF26's analysis (docs/cf26-preregistration.md).

K4, the known cases: the probe's refusals and its answer for a missing form are `none`; SitState of a reference that
is not an actor is `none`; every Activation read in a cell that landed reads the reference loaded; the first
KeywordRemove of each row reads `before` and `base` as the base's own keywords (1 for a target, 0 for a control). K4
`agrees` when every answered known case agrees and the save's place rows all answered; `disagrees` when one does not;
`incomplete` otherwise. The four rules are judged only when K4 agrees; else each is `open` with the reason.

`vm_activation_blocked_state_v1`: a target is judged when its five reads answered in a cell that landed (Activation
before, the block's before and after, Activation, the unblock's before and after, Activation); it agrees when it
reads unblocked, then blocked right after the block and later, then unblocked right after the unblock and later. A
control is judged when its three Activation reads answered; it agrees when all read unblocked. `supports` when every
judged row agrees with at least MIN_ROWS targets and MIN_ROWS controls judged, `contradicts` when one disagrees,
`open` otherwise.

`vm_keyword_runtime_v1` (its RemoveKeyword half): a target is judged when its two KeywordRemove calls answered in a
cell that landed; it agrees when the reference reads without the keyword right after the first and before and after
the second. A control is judged when its call answered; it agrees when it reads without the keyword after. The base's
own answer after the change is reported, not judged. Outcome as above.

`vm_sit_state_v1`: an actor is judged when both SitState reads answered with the same state and the same furniture
and, for a placed actor, its pose names the cell; the player's row when it answered. It agrees when the state is 3
with a furniture reference named and 0 without one. `supports` when every judged row agrees with at least MIN_SIT
sitting and MIN_SIT not sitting, `contradicts` when one disagrees, `open` otherwise.

`vm_furniture_in_use_v1`: a furniture row of an empty cell is judged when it answered loaded in a cell that landed and
agrees when both IsFurnitureInUse reads are 0; a furniture row of an inhabited cell is judged when a judged sitting
actor of that cell names it and agrees when both reads are 1. The cell's other furniture is reported (how many read in
use), not judged. `supports` when every judged row agrees with at least MIN_ROWS empty rows and MIN_SIT occupied rows,
`contradicts` when one disagrees, `open` otherwise.

The player's rads and health reads are reported. When a cell's first rads read (on landing) is above RADS_MARK, that
read and every later row of the run are marked `under_radiation` in the report (rads lower the health maximum, so a
lost load after it is explained at once); the mark changes no judgement. On Linux an outcome is an observation labelled by platform; native
Windows decides. Writes analysis-cf26.json in the run folder; rows appear by role only."""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import probe_lines
from experiment_core import write_json
import cf26_design as D
import probe_reads

RULE_A = "vm_activation_blocked_state_v1"
RULE_F = "vm_furniture_in_use_v1"
RULE_S = "vm_sit_state_v2"
RULE_Z = "vm_sit_state_sleep_v1"
RULE_K = "vm_keyword_runtime_v1"
RULES = (RULE_A, RULE_F, RULE_S, RULE_Z, RULE_K)
RADS_MARK = 50


def parsed(found, tag):
    lines = found.get(tag)
    return probe_reads.parse(*lines[0]) if lines else None


def outcome(rows, *groups):
    """`contradicts` when a judged row disagrees, `supports` when each (predicate, minimum) group has enough judged
    rows, `open` otherwise."""
    judged = [r for r in rows if r["judged"]]
    if any(not r["agrees"] for r in judged):
        return "contradicts"
    return "supports" if all(sum(1 for r in judged if pick(r)) >= least for pick, least in groups) else "open"


def landed(found, reads):
    out = {}
    for r in reads:
        if r["question"] == "landed":
            p = parsed(found, r["tag"])
            out[r["cell"]] = None if p is None else bool(p.get("found") and p["cell"] == r["cell"])
    return out


def part_k4(found, reads, cells_landed):
    rows = []
    for r in reads:
        if r["question"] == "k4":
            p = parsed(found, r["tag"])
            rows.append(dict(what=r["what"], answered=p is not None, agrees=None if p is None else not p.get("found")))
        elif r["question"] == "activation" and r["phase"] == 0 and cells_landed.get(r["cell"]):
            p = parsed(found, r["tag"])
            if p is not None:
                rows.append(dict(what="activation_loaded", role=r["role"], answered=True,
                                 agrees=bool(p.get("found") and p["loaded"])))
        elif r["question"] == "kwremove" and r["step"] == 0 and cells_landed.get(r["cell"]):
            p = parsed(found, r["tag"])
            if p is not None:
                want = r["what"] == "target"
                rows.append(dict(what="kwremove_records_" + r["what"], role=r["role"], answered=True,
                                 agrees=bool(p.get("found") and p["before"] == want and p["base"] == want)))
    save = [x for x in rows if x["what"].startswith(("refuse_", "missing_"))]
    if any(x["answered"] and not x["agrees"] for x in rows):
        verdict = "disagrees"
    elif save and all(x["answered"] for x in save):
        verdict = "agrees"
    else:
        verdict = "incomplete"
    return dict(rows=rows, verdict=verdict, answered=sum(1 for x in rows if x["answered"]),
                disagreeing=[x.get("role") or x["what"] for x in rows if x["answered"] and not x["agrees"]])


def by_role(found, reads, question):
    out = {}
    for r in reads:
        if r["question"] == question:
            out.setdefault(r["role"], []).append((r, parsed(found, r["tag"])))
    return out


def rule_a(found, reads, cells_landed):
    acts, sets = by_role(found, reads, "activation"), by_role(found, reads, "activationset")
    rows = []
    for role, items in acts.items():
        r0 = items[0][0]
        row = dict(role=role, target=r0["set"])
        phases = {r["phase"]: p for r, p in items}
        if not cells_landed.get(r0["cell"]):
            row.update(judged=False, why="cell not landed")
        elif any(phases.get(k) is None or not phases[k].get("found") for k in (0, 1, 2)):
            row.update(judged=False, why="an Activation read did not answer")
        elif r0["set"]:
            ch = {r["block"]: p for r, p in sets.get(role, [])}
            if any(ch.get(k) is None or not ch[k].get("found") for k in (0, 1)):
                row.update(judged=False, why="a block or unblock did not answer")
            else:
                seen = [phases[0]["blocked"], ch[1]["before"]["blocked"], ch[1]["after"]["blocked"], phases[1]["blocked"],
                        ch[0]["before"]["blocked"], ch[0]["after"]["blocked"], phases[2]["blocked"]]
                row.update(judged=True, read=[int(x) for x in seen],
                           agrees=seen == [False, False, True, True, True, False, False], restored=not phases[2]["blocked"])
        else:
            seen = [phases[k]["blocked"] for k in (0, 1, 2)]
            row.update(judged=True, read=[int(x) for x in seen], agrees=not any(seen))
        rows.append(row)
    v = outcome(rows, (lambda r: r["target"], D.MIN_ROWS), (lambda r: not r["target"], D.MIN_ROWS))
    j = [r for r in rows if r["judged"]]
    return dict(rows=rows, judged_targets=sum(1 for r in j if r["target"]), judged_controls=sum(1 for r in j if not r["target"]),
                restored=sum(1 for r in j if r.get("restored")), disagreeing=[r["role"] for r in j if not r["agrees"]]), v


def rule_k(found, reads, cells_landed):
    rows = []
    for role, items in by_role(found, reads, "kwremove").items():
        cell = items[0][0]["cell"]
        ctl = [p for r, p in items if r["what"] == "control"]
        tgt = {r["step"]: p for r, p in items if r["what"] == "target"}
        for what, ok in (("control", bool(ctl) and ctl[0] is not None and ctl[0].get("found")),
                         ("target", all(tgt.get(k) is not None and tgt[k].get("found") for k in (0, 1)))):
            row = dict(role=role, target=what == "target")
            if not cells_landed.get(cell):
                row.update(judged=False, why="cell not landed")
            elif not ok:
                row.update(judged=False, why="a KeywordRemove did not answer")
            elif what == "control":
                row.update(judged=True, agrees=not ctl[0]["after"], base_after=int(ctl[0]["base"]))
            else:
                seen = [tgt[0]["after"], tgt[1]["before"], tgt[1]["after"]]
                row.update(judged=True, read=[int(x) for x in seen], agrees=not any(seen),
                           base_after=[int(tgt[0]["base"]), int(tgt[1]["base"])])
            rows.append(row)
    v = outcome(rows, (lambda r: r["target"], D.MIN_ROWS), (lambda r: not r["target"], D.MIN_ROWS))
    j = [r for r in rows if r["judged"]]
    return dict(rows=rows, judged_targets=sum(1 for r in j if r["target"]), judged_controls=sum(1 for r in j if not r["target"]),
                base_kept=sum(1 for r in j if r["target"] and r["base_after"] == [1, 1]),
                disagreeing=[r["role"] for r in j if not r["agrees"]]), v


PLAYER_ID = 0x14


def _xyz(p):
    return (p["x"], p["y"], p["z"]) if p and p.get("found") else None


def _furniture(found, reads, cells_landed):
    """Each inhabited cell's listed furniture by form ID: role, class, new, pose, the two IsFurnitureInUse reads."""
    out = {}
    pose = {r["role"]: _xyz(parsed(found, r["tag"])) for r in reads if r["question"] == "furnpose"}
    for r in reads:
        if r["question"] == "furniture" and r["kind"] == "inhabited":
            p = parsed(found, r["tag"])
            ok = bool(cells_landed.get(r["cell"]) and p and p.get("found") and p["loaded"])
            out[(r["cell"], p["id"] if p and p.get("found") else None)] = dict(
                role=r["role"], klass=r["klass"], new=r["new"], pose=pose.get(r["role"]),
                read=[int(p["in_use"]), int(p["in_use_unreserved"])] if ok else None)
    return out


def actors(found, reads, cells_landed, furn):
    """One row per actor (and the player): judged when both SitState reads and both poses answered, the reads name the
    same state and furniture, and its first pose names a cell that landed (the player: its one read answered).
    `in_it` when the named furniture is listed in the cell and both poses lie within IN_IT units of its pose."""
    poses = {}
    for r in reads:
        if r["question"] in ("actorcell", "pose"):
            poses.setdefault(r["role"], {})[r["sweep"]] = parsed(found, r["tag"])
    rows = []
    for role, items in by_role(found, reads, "sit").items():
        r0 = items[0][0]
        ps = [p for r, p in items]
        row = dict(role=role, player=role == "player", new=r0.get("new"), cell=r0.get("cell"))
        if any(p is None or not p.get("found") for p in ps):
            row.update(judged=False, why="a SitState read did not answer")
            rows.append(row)
            continue
        fs = [furn.get((r0.get("cell"), p["furniture"])) for p in ps]
        named = ["none" if p["furniture"] == 0 else f["klass"] if f else "unlisted" for p, f in zip(ps, fs)]
        if len({(p["state"], p["furniture"]) for p in ps}) != 1:
            row.update(judged=False, why="the two reads differ", read=[[p["state"], n] for p, n in zip(ps, named)])
        elif role == "player":
            row.update(judged=True, state=ps[0]["state"], furniture=ps[0]["furniture"], named="none" if ps[0]["furniture"] == 0 else "unlisted",
                       in_it=False)
        else:
            q = poses.get(role, {})
            if not (cells_landed.get(r0["cell"]) and all(q.get(k) and q[k].get("found") for k in (0, 1))
                    and q[0]["cell"] == r0["cell"]):
                row.update(judged=False, why="the actor or the cell is elsewhere")
            else:
                f = fs[0]
                dist = None
                if f and f["pose"]:
                    dist = round(max(sum((a - b) ** 2 for a, b in zip(_xyz(q[k]), f["pose"])) ** 0.5 for k in (0, 1)), 1)
                row.update(judged=True, state=ps[0]["state"], furniture=ps[0]["furniture"], named=named[0],
                           distance=dist, in_it=dist is not None and dist <= D.IN_IT)
        rows.append(row)
    return rows


def rule_s(rows):
    """vm_sit_state_v2: standing rows (no furniture named, the player's included) agree when the state is 0; rows in a
    seat or a wall lean agree when it is 3. Other judged actors are reported."""
    out = []
    for a in rows:
        row = {k: a[k] for k in ("role", "player", "new") if k in a}
        if not a["judged"]:
            row.update(judged=False, why=a["why"], **({"read": a["read"]} if "read" in a else {}))
        elif a["named"] == "none":
            row.update(judged=True, sitting=False, state=a["state"], agrees=a["state"] == 0)
        elif a["named"] in ("seat", "lean") and a["in_it"]:
            row.update(judged=True, sitting=True, named=a["named"], state=a["state"], distance=a["distance"],
                       agrees=a["state"] == 3)
        else:
            row.update(judged=False, why="names " + a["named"] + " furniture" + ("" if a["named"] in ("other", "unlisted")
                       else " but is not in it" if a["named"] != "sleep" else " (vm_sit_state_sleep_v1)"),
                       state=a["state"], distance=a.get("distance"))
        out.append(row)
    v = outcome(out, (lambda r: r["sitting"], D.MIN_SIT), (lambda r: not r["sitting"], D.MIN_SIT))
    j = [r for r in out if r["judged"]]
    states = {}
    for r in j:
        states[str(r["state"])] = states.get(str(r["state"]), 0) + 1
    return dict(rows=out, judged_sitting=sum(1 for r in j if r["sitting"]), judged_standing=sum(1 for r in j if not r["sitting"]),
                states=states, disagreeing=[r["role"] for r in j if not r["agrees"]]), v


def rule_sleep(rows, furn):
    """vm_sit_state_sleep_v1, suggested by explore-33: a new actor in sleeping furniture that reads in use (the read
    that counts reservations) is judged, and agrees when its state is 0. Repeat rows (read in explore-33) are
    reported."""
    by_cell = {(c, f["role"]): f for (c, i), f in furn.items()}
    out = []
    for a in rows:
        if not a["judged"] or a["named"] != "sleep" or not a["in_it"]:
            continue
        f = next((f for (c, i), f in furn.items() if c == a["cell"] and i == a["furniture"]), None)
        row = dict(role=a["role"], new=a["new"], state=a["state"], distance=a["distance"], furniture_read=f and f["read"])
        if not (f and f["read"] and f["read"][0] == 1):
            row.update(judged=False, why="the furniture does not read in use")
        elif not a["new"]:
            row.update(judged=False, why="a repeat row (read in explore-33)")
        else:
            row.update(judged=True, agrees=a["state"] == 0)
        out.append(row)
    del by_cell
    v = outcome(out, (lambda r: True, D.MIN_SLEEP))
    j = [r for r in out if r["judged"]]
    return dict(rows=out, judged=len(j), repeat_rows=sum(1 for r in out if r.get("why", "").startswith("a repeat")),
                states={str(s): sum(1 for r in out if r["state"] == s) for s in sorted({r["state"] for r in out})},
                disagreeing=[r["role"] for r in j if not r["agrees"]]), v


def rule_f(found, reads, cells_landed, rows):
    """vm_furniture_in_use_v1: empty cells' furniture as version 1; an inhabited cell's furniture is occupied when a
    judged actor of the cell names it with state 3, or names it in sleeping furniture and is in it (by its poses)."""
    occupied, named = set(), set()
    for a in rows:
        if a["judged"] and not a["player"] and a["furniture"]:
            named.add((a["cell"], a["furniture"]))
            if a["state"] == 3 or (a["named"] == "sleep" and a["in_it"]):
                occupied.add((a["cell"], a["furniture"]))
    out, unexplained, other, named_only = [], 0, 0, 0
    for r in reads:
        if r["question"] != "furniture":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], kind=r["kind"])
        if r["kind"] == "inhabited":
            row.update(klass=r["klass"], new=r["new"])
        if not cells_landed.get(r["cell"]):
            row.update(judged=False, why="cell not landed")
        elif p is None or not p.get("found") or not p["loaded"]:
            row.update(judged=False, why="no answer or not loaded")
        else:
            read = [int(p["in_use"]), int(p["in_use_unreserved"])]
            if r["kind"] == "empty":
                row.update(judged=True, occupied=False, agrees=read == [0, 0], read=read)
            elif (r["cell"], p["id"]) in occupied:
                row.update(judged=True, occupied=True, agrees=read == [1, 1], read=read)
            elif (r["cell"], p["id"]) in named:
                row.update(judged=False, why="named by an actor not in it", read=read)
                named_only += 1
            else:
                row.update(judged=False, why="no judged actor named it", read=read)
                other += 1
                unexplained += bool(read[0] or read[1])
        out.append(row)
    v = outcome(out, (lambda r: not r["occupied"], D.MIN_ROWS), (lambda r: r["occupied"], D.MIN_SIT))
    j = [r for r in out if r["judged"]]
    return dict(rows=out, judged_empty=sum(1 for r in j if not r["occupied"]), judged_occupied=sum(1 for r in j if r["occupied"]),
                named_not_in_it=named_only, unoccupied_inhabited=other, unoccupied_in_use=unexplained,
                reserved_differs=[dict(role=r["role"], klass=r.get("klass"), read=r["read"]) for r in out
                                  if "read" in r and r["read"][0] != r["read"][1]],
                disagreeing=[r["role"] for r in j if not r["agrees"]]), v


def report(found, reads, rows):
    """Reported, never judged: the actors whose two SitState reads differ (state and the class named, the transitions),
    and each inhabited cell's combat reads (who is in combat, who targets the player) beside the player's health."""
    transitions = [dict(role=a["role"], read=a["read"]) for a in rows if a.get("why") == "the two reads differ"]
    combat = {}
    for r in reads:
        if r["question"] == "combat":
            p = parsed(found, r["tag"])
            c = combat.setdefault(r["cell"], dict(asked=0, answered=0, in_combat=[], targets_player=[], dead=[]))
            c["asked"] += 1
            if p and p.get("found"):
                c["answered"] += 1
                if p["in_combat"]:
                    c["in_combat"].append(r["role"])
                if p["target"] == PLAYER_ID:
                    c["targets_player"].append(r["role"])
                if p["dead"]:
                    c["dead"].append(r["role"])
    return dict(transitions=transitions, combat=[dict(cell=k, **v) for k, v in combat.items()])


def values(found, reads, question):
    out = []
    for r in reads:
        if r["question"] == question:
            x = (found.get(r["tag"]) or [None])[0]
            nums = x[1] if x and x[0] == "values" and len(x[1]) == 3 else None
            out.append(dict(at=r["at"], cell=r.get("cell"), value=float(nums[0]) if nums else None))
    known = [h["value"] for h in out if h["value"] is not None]
    return dict(reads=out, answered=len(known), asked=len(out), lowest=min(known) if known else None,
                highest=max(known) if known else None)


def radiation(found, reads):
    """The roles read at or after the first landing whose rads read is above RADS_MARK: (cell, set of roles), or
    (None, empty set)."""
    start = None
    for n, r in enumerate(reads):
        if r["question"] == "rads" and r["at"] == "landed":
            x = (found.get(r["tag"]) or [None])[0]
            if x and x[0] == "values" and len(x[1]) == 3 and float(x[1][0]) > RADS_MARK:
                start = n
                break
    if start is None:
        return None, set()
    return reads[start]["cell"], {r.get("role") or r.get("what") or r["tag"] for r in reads[start:]}


def mark(detail, marked):
    for row in detail.get("rows") or []:
        if (row.get("role") or row.get("what")) in marked:
            row["under_radiation"] = True


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc, revision 4); rules and rows in "
                  "docs/cf26-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"), platform=plan.get("profile", {}).get("platform")
                  if isinstance(plan.get("profile"), dict) else None, verdicts={})
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf26.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    cl = landed(found, reads)
    k4 = part_k4(found, reads, cl)
    result.update(k4=k4, cells=len(cl), cells_landed=sum(1 for v in cl.values() if v),
                  rads=values(found, reads, "rads"), health=values(found, reads, "health"))
    if e["part"] == "R":
        da, va = rule_a(found, reads, cl)
        dk, vk = rule_k(found, reads, cl)
        furn = _furniture(found, reads, cl)
        rows = actors(found, reads, cl, furn)
        ds, vs = rule_s(rows)
        dz, vz = rule_sleep(rows, furn)
        df, vf = rule_f(found, reads, cl, rows)
        result.update(a=da, k=dk, s=ds, sleep=dz, f=df, reported=report(found, reads, rows))
        cell, marked = radiation(found, reads)
        if cell is not None:
            for d in (k4, da, dk, ds, dz, df):
                mark(d, marked)
            result["radiation"] = dict(mark=RADS_MARK, from_cell=cell, rows_marked=sum(
                1 for d in (k4, da, dk, ds, dz, df) for row in d["rows"] if row.get("under_radiation")))
        got = {RULE_A: va, RULE_F: vf, RULE_S: vs, RULE_Z: vz, RULE_K: vk}
        if k4["verdict"] != "agrees":
            result["verdicts_if_known_cases_held"] = got
            got = {r: "open" for r in RULES}
            result["reason"] = "the known cases (K4) " + k4["verdict"]
        result["verdicts"] = got
    write_json(run / "analysis-cf26.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf26.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    print(f"CF26 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; cells landed "
          f"{a.get('cells_landed')} of {a.get('cells')}; K4 {(a.get('k4') or {}).get('verdict')}; {a['verdicts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
