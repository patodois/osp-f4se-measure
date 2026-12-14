# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21's analysis (docs/cf21-preregistration.md). Part E: `effect_start_effects_v1` from the probe's HasEffect rows.
A row is judged when HasEffect answered for its holder, the holder is not dead and, for a placed actor, the player's
pose after its cell's load names that cell; it agrees when the read equals the expected value. The rule's outcome:
`supports` when every judged row agrees with at least MIN_ROWS effects and MIN_ROWS controls judged, `contradicts`
when any judged row disagrees, `open` otherwise. On Linux an outcome is an observation labelled by platform; native
Windows decides.

Part L: LockState rows are judged when answered for a loaded reference in a cell that landed. `vm_lock_state_v1`:
its record half agrees when a reference with a lock record reads locked and one without reads unlocked; its change half
agrees when each LockSet's state right after equals the lock asked and its state before equals the one the run left.
`supports` when every judged row and change agrees, at least MIN_ROWS of each record kind and every listed change
judged; `contradicts` when any disagrees; `open` otherwise. `walk_door_lock_record_closed_v1` (its record half only):
the doors with a lock record, the same way, at least MIN_DOORS judged. `vm_lock_state_event_v1`: our second script's
`ev lock` lines for each changed reference equal its changes in number and in order of the lock asked; `supports` when
every changed reference's do and every change was judged, `contradicts` when a reference has fewer events than judged
changes, `open` otherwise.

Part S: `pex_auto_state_inherited_v1`. A row is judged when ScriptState found its script on the form (`sstate 1`); it
agrees when the state read equals the expected one, case ignored (the ancestor's auto state for an inherited row, the
script's own for an own row, the empty name for a row with none). `supports` when every judged row agrees with at least
MIN_ROWS inherited rows and MIN_ROWS controls judged, `contradicts` when any judged row disagrees, `open` otherwise.

Part M: each MoveRef is judged when it answered and its cell landed. It kept its rotation when its rotation right after
the move is within TOL of its rotation right before (every axis for a reference, the Z axis for an actor); it took the
target's when within TOL of the target's as read in the run (the record's when that read did not answer).
`timeline_move_stored_rotation_v1` (references) and `timeline_actor_stored_rotation_v1` (actors): `supports` when every
judged move kept its rotation with at least MIN_MOVES judged for each match value, `contradicts` when one did not,
`open` otherwise. `timeline_actor_target_rotation_v1`: the same with took. Each is also reported by match value.
Writes analysis-cf21.json in the run folder; rows appear by role only."""
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import probe_lines
from experiment_core import write_json
import cf21_design as D
import probe_reads

RULE_E = "effect_start_effects_v1"
RULES_L = ("vm_lock_state_v1", "walk_door_lock_record_closed_v1", "vm_lock_state_event_v1")
MIN_DOORS = 3
RULE_S = "pex_auto_state_inherited_v1"
RULES_M = ("timeline_move_stored_rotation_v1", "timeline_actor_stored_rotation_v1", "timeline_actor_target_rotation_v1")
RULE_M2 = "timeline_move_match_rotation_v1"    # part M's second version (design version 6)
AXES = ("ax", "ay", "az")


def angle_diff(a, b):
    d = abs(a - b) % 360.0
    return min(d, 360.0 - d)


def parsed(found, tag):
    lines = found.get(tag)
    return probe_reads.parse(*lines[0]) if lines else None


def part_e(found, reads):
    landed = {}
    for r in reads:
        if r["question"] == "landed":
            p = parsed(found, r["tag"])
            landed[r["cell"]] = None if p is None else bool(p.get("found") and p["cell"] == r["cell"])
    rows = []
    for r in reads:
        if r["question"] != "effect":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], at=r["at"], expect=r["expect"])
        if p is None:
            row.update(judged=False, why="no answer")
        elif not p.get("found"):
            row.update(judged=False, why="holder or effect not found")
        elif p["dead"]:
            row.update(judged=False, why="holder dead", read=int(p["has"]))
        elif r["at"] == "cell" and not landed.get(r["cell"]):
            row.update(judged=False, why="cell not landed" if landed.get(r["cell"]) is False else "landing not read",
                       read=int(p["has"]))
        else:
            row.update(judged=True, read=int(p["has"]), agrees=int(p["has"]) == r["expect"], loaded=p["loaded"])
        rows.append(row)
    judged = [x for x in rows if x["judged"]]
    effects = sum(1 for x in judged if x["expect"] == 1)
    controls = sum(1 for x in judged if x["expect"] == 0)
    if any(not x["agrees"] for x in judged):
        outcome = "contradicts"
    elif effects >= D.MIN_ROWS and controls >= D.MIN_ROWS:
        outcome = "supports"
    else:
        outcome = "open"
    return dict(rows=rows, cells_landed=sum(1 for v in landed.values() if v), cells=len(landed),
                judged_effects=effects, judged_controls=controls,
                disagreeing=[x["role"] for x in judged if not x["agrees"]]), {RULE_E: outcome}


def health_reads(found, reads):
    """Part W: the player's health (GetValue, GetBaseValue, GetValuePercentage) after it was raised and after each
    cell's rows; reported, not judged."""
    out = []
    for r in reads:
        if r["question"] != "health":
            continue
        x = (found.get(r["tag"]) or [None])[0]
        nums = x[1] if x and x[0] == "values" and len(x[1]) == 3 else None
        out.append(dict(at=r["at"], cell=r.get("cell"), value=float(nums[0]) if nums else None,
                        base=float(nums[1]) if nums else None))
    known = [h["value"] for h in out if h["value"] is not None]
    return dict(reads=out, lowest=min(known) if known else None, answered=len(known), asked=len(out))


def landed_cells(found, reads):
    out = {}
    for r in reads:
        if r["question"] == "landed":
            p = parsed(found, r["tag"])
            out[r["cell"]] = None if p is None else bool(p.get("found") and p["cell"] == r["cell"])
    return out


def outcome(agree, enough):
    return "contradicts" if not all(agree) else "supports" if enough else "open"


def part_l(found, reads, log_text):
    landed = landed_cells(found, reads)
    rows, state = [], {}
    for r in reads:
        if r["question"] != "lockstate":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], kind=r["kind"], record_lock=r["record_lock"] is not None)
        if p is None or not p.get("found"):
            row.update(judged=False, why="no answer" if p is None else "not found")
        elif not p["loaded"]:
            row.update(judged=False, why="not loaded")
        elif not landed.get(r["cell"]):
            row.update(judged=False, why="cell not landed")
        else:
            row.update(judged=True, locked=p["locked"], level=p["level"], record_level=r["record_lock"],
                       agrees=p["locked"] == (r["record_lock"] is not None))
            state[r["role"]] = p["locked"]
        rows.append(row)
    changes = []
    for r in reads:
        if r["question"] != "lockset":
            continue
        p = parsed(found, r["tag"])
        ch = dict(role=r["role"], lock=r["lock"], step=r["step"])
        if p is None or not p.get("found"):
            ch.update(judged=False, why="no answer" if p is None else "refused")
        else:
            before = state.get(r["role"])
            ch.update(judged=True, before=p["before"]["locked"], after=p["after"]["locked"],
                      agrees=p["after"]["locked"] == bool(r["lock"]) and (before is None or p["before"]["locked"] == before))
            state[r["role"]] = p["after"]["locked"]
        changes.append(ch)
    judged = [x for x in rows if x["judged"]]
    with_lock = sum(1 for x in judged if x["record_lock"])
    without = sum(1 for x in judged if not x["record_lock"])
    jc = [x for x in changes if x["judged"]]
    v = {}
    v[RULES_L[0]] = outcome([x["agrees"] for x in judged + jc],
                            with_lock >= D.MIN_ROWS and without >= D.MIN_ROWS and len(jc) == len(changes) and changes)
    doors = [x for x in judged if x["kind"] == "DOOR" and x["record_lock"]]
    v[RULES_L[1]] = outcome([x["agrees"] for x in doors], len(doors) >= MIN_DOORS)
    events = probe_reads.lock_events(log_text)
    ids = {r["role"]: r["ref"] for r in reads if r["question"] == "lockset"}
    per = {}
    for role, ref in ids.items():
        asked = [x["lock"] for x in changes if x["role"] == role and x["judged"]]
        seen = [int(e["locked"]) for e in events if e["ref"] == ref]
        per[role] = dict(asked=asked, events=seen)
    if any(len(x["events"]) < len(x["asked"]) for x in per.values()):
        v[RULES_L[2]] = "contradicts"         # a change our registration saw no event for
    elif per and all(x["judged"] for x in changes) and all(x["events"] == x["asked"] for x in per.values()):
        v[RULES_L[2]] = "supports"
    else:
        v[RULES_L[2]] = "open"                # unread changes, or more or other events than changes (reported)
    detail = dict(rows=rows, changes=changes, events=per, cells=len(landed),
                  cells_landed=sum(1 for x in landed.values() if x), judged_with_lock=with_lock,
                  judged_without_lock=without, judged_locked_doors=len(doors),
                  disagreeing=[x["role"] for x in judged + jc if not x["agrees"]],
                  level_differs=[x["role"] for x in judged if x["record_lock"] and x["level"] != x["record_level"]])
    return detail, v


def part_s(found, reads):
    running = {r["role"]: parsed_running(found, r["tag"]) for r in reads if r["question"] == "running"}
    rows = []
    for r in reads:
        if r["question"] != "sstate":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], kind=r["kind"], quest=r["quest"], running=running.get(r["role"]))
        if p is None:
            row.update(judged=False, why="no answer")
        elif not p.get("found"):
            row.update(judged=False, why="form not found")
        elif not p["script"]:
            row.update(judged=False, why="script not on the form")
        else:
            row.update(judged=True, agrees=p["state"].casefold() == r["expect"].casefold(),
                       state_is=("expected" if p["state"].casefold() == r["expect"].casefold() else
                                 "empty" if not p["state"] else "other"))
        rows.append(row)
    judged = [x for x in rows if x["judged"]]
    inherited = sum(1 for x in judged if x["kind"] == "inherited")
    controls = len(judged) - inherited
    v = {RULE_S: outcome([x["agrees"] for x in judged], inherited >= D.MIN_ROWS and controls >= D.MIN_ROWS)}
    return dict(rows=rows, judged_inherited=inherited, judged_controls=controls,
                disagreeing=[x["role"] for x in judged if not x["agrees"]]), v


def part_m(found, reads, inputs, gate=False):
    """Part M. With `gate` (design version 6), a move is judged only when the reference stands within the position
    tolerance of its target's position right after the call (the run's read of the target, else the record), and
    RULE_M2 is decided; the version 4 rules are computed on the same judged moves and reported."""
    landed = landed_cells(found, reads)
    m = inputs["m"]
    record = {r["role"]: r["target"]["rot"] for r in m["rows"]}
    record.update({f"{a['role']}.{n}": x["target"]["rot"] for a in m["actors"] for n, x in enumerate(a["moves"])})
    seen = {}
    for r in reads:
        if r["question"] == "angle" and r["what"] == "target":
            p = parsed(found, r["tag"])
            seen[r["role"]] = p if p and p.get("found") else None
    rec_pos = {r["role"]: r["target"]["pos"] for r in m["rows"]}
    rec_pos.update({f"{a['role']}.{n}": x["target"]["pos"] for a in m["actors"] for n, x in enumerate(a["moves"])})

    def tpos(role):
        t = seen.get(role)
        return [t["x"], t["y"], t["z"]] if t else rec_pos[role]

    moves = []
    for r in reads:
        if r["question"] != "moveref":
            continue
        p = parsed(found, r["tag"])
        row = dict(role=r["role"], actor=r["actor"], match=r["match"])
        if p is None or not p.get("found"):
            row.update(judged=False, why="no answer" if p is None else "not found")
        elif not landed.get(r["cell"]):
            row.update(judged=False, why="cell not landed")
        elif gate and max(abs(p["after"][c] - tpos(r["role"])[i]) for i, c in enumerate(("x", "y", "z"))) > D.TOL["pos"]:
            before, after, later = ([p[w][c] for c in ("x", "y", "z")] for w in ("before", "after", "later"))
            dist = lambda a, b: round(math.dist(a, b), 1)
            moved = dist(before, after)
            row.update(judged=False, why="not at the target's position", moved=moved, after_from_target=dist(after, tpos(r["role"])),
                       later_from_target=dist(later, tpos(r["role"])), later_moved=dist(after, later),
                       reading=("not moved by the call (the same position right after and one second later)"
                                if moved <= D.TOL["pos"] and dist(after, later) <= D.TOL["pos"] else
                                "not moved right after, moved later" if moved <= D.TOL["pos"] else
                                "moved, not onto the target's position"))
        else:
            t = seen.get(r["role"])
            trot = [t[c] for c in AXES] if t else record[r["role"]]
            axes = ("az",) if r["actor"] else AXES
            kept = max(angle_diff(p["after"][c], p["before"][c]) for c in axes)
            took = max(angle_diff(p["after"][c], trot[AXES.index(c)]) for c in axes)
            row.update(judged=True, kept=kept <= D.TOL["angle"], took=took <= D.TOL["angle"], kept_by=round(kept, 3),
                       took_by=round(took, 3), target_from="run" if t else "record",
                       at_target=bool(t) and max(abs(p["after"][c] - t[c]) for c in ("x", "y", "z")) <= D.TOL["pos"],
                       later_kept=max(angle_diff(p["later"][c], p["after"][c]) for c in axes) <= D.TOL["angle"])
        moves.append(row)
    def verdict(rows, key):
        j = [x for x in rows if x["judged"]]
        enough = all(sum(1 for x in j if x["match"] == mt) >= D.MIN_MOVES for mt in (0, 1))
        by = {str(mt): outcome([x[key] for x in j if x["match"] == mt], sum(1 for x in j if x["match"] == mt)
                               >= D.MIN_MOVES) for mt in (0, 1)}
        return outcome([x[key] for x in j], enough), by
    refs = [x for x in moves if not x["actor"]]
    acts = [x for x in moves if x["actor"]]
    v, by = {}, {}
    for rule, rows, key in zip(RULES_M, (refs, acts, acts), ("kept", "kept", "took")):
        v[rule], by[rule] = verdict(rows, key)
    count = lambda rows, mt, key: sum(1 for x in rows if x["judged"] and x["match"] == mt and x[key])
    summary = {f"{who}:{mt}": dict(judged=sum(1 for x in rows if x["judged"] and x["match"] == mt),
                                   kept=count(rows, mt, "kept"), took=count(rows, mt, "took"))
               for who, rows in (("references", refs), ("actors", acts)) for mt in (0, 1)}
    disagreeing = {rule: [x["role"] for x in rows if x["judged"] and not x[key]]
                   for rule, rows, key in zip(RULES_M, (refs, acts, acts), ("kept", "kept", "took"))}
    if gate:
        for x in moves:
            if x["judged"]:
                x["agrees_match_rule"] = x["took"] if x["match"] == 1 else x["kept"]
        j = [x for x in moves if x["judged"]]
        groups = {f"{who}:{mt}": sum(1 for x in j if x["actor"] == (who == "actors") and x["match"] == mt)
                  for who in ("references", "actors") for mt in (0, 1)}
        bad = [x["role"] for x in j if not x["agrees_match_rule"]]
        v = dict(v, **{RULE_M2: "contradicts" if bad else "supports" if all(n >= D.MIN_MOVES for n in groups.values()) else "open"})
        disagreeing[RULE_M2] = bad
        return dict(moves=moves, by_match=by, summary=summary, judged=groups, disagreeing=disagreeing,
                    not_at_target=[x for x in moves if x.get("why") == "not at the target's position"],
                    health=health_reads(found, reads)), v
    return dict(moves=moves, by_match=by, summary=summary, disagreeing=disagreeing), v


def parsed_running(found, tag):
    lines = found.get(tag)
    if not lines or not lines[0][1]:
        return None
    return lines[0][1][0] == "1"


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc, revision 3); rules and rows in "
                  "docs/cf21-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"), platform=plan.get("profile", {}).get("platform")
                  if isinstance(plan.get("profile"), dict) else None, verdicts={})
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-cf21.json", result)
        return result
    data = log.read_bytes()
    text = data.decode("latin-1")
    found = probe_lines(text)
    reads = e["reads"]
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])))
    if e["part"] == "E":
        detail, verdicts = part_e(found, reads)
        result.update(e=detail, verdicts=verdicts)
    elif e["part"] == "L":
        detail, verdicts = part_l(found, reads, text)
        result.update(l=detail, verdicts=verdicts)
    elif e["part"] == "S":
        detail, verdicts = part_s(found, reads)
        result.update(s=detail, verdicts=verdicts)
    elif e["part"] == "W":
        detail, verdicts = part_e(found, reads)
        detail["health"] = health_reads(found, reads)
        result.update(e=detail, verdicts=verdicts)
    elif e["part"] == "T":
        dl, vl = part_l(found, reads, text)
        ds, vs = part_s(found, reads)
        result.update(l=dl, s=ds, verdicts=dict(vl, **vs))
    else:
        detail, verdicts = part_m(found, reads, e["inputs"], gate=e["design_version"] >= 6)
        result.update(m=detail, verdicts=verdicts)
    write_json(run / "analysis-cf21.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf21.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    d = a.get("e") or a.get("l") or a.get("s") or a.get("m") or {}
    print(f"CF21 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; cells landed "
          f"{d.get('cells_landed')} of {d.get('cells')}; {a['verdicts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
