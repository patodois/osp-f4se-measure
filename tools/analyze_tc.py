# SPDX-License-Identifier: MIT OR Apache-2.0
"""The cell check plugin's readings (docs/tp8-protocol.md), called by tools/analyze_tp.py for part C: per visit, the
cell check in report mode, where the player is over the two traces and whether it rests, swims, is in the cell it was
sent to, and whether the floor's 3D is loaded; per cell, the visits' outcome; then the decision rule on the
water-height cause, fixed before the run."""
import json
from pathlib import Path

import tc_design as C
import tp_design as D


def _numbers(words):
    return [D._number(w) for w in words]


def script_logged(run):
    """Our diagnostic scripts the game's script log names (an error or warning about them voids their read)."""
    path = Path(run) / "papyrus.log"
    text = path.read_text(errors="replace").casefold() if path.is_file() else ""
    return sorted(s for s in C.EXTRA_SCRIPTS if s in text)       # version 2's are a subset


def visit(n, role, inputs, reads, own, logged):
    vin = C.visit_inputs(inputs, role)
    mine = [r for r in reads if r.get("visit") == n]
    text = "\n".join(f"osp {r['tag']} {' '.join(l)}" for r in mine for l in own.get(r["tag"], []))
    bad, complete = D.cell_gate(text, vin, mine)
    first = lambda q, t=None: next((own[r["tag"]][0] for r in mine if r["question"] == q and r.get("trace") == t
                                    and r["tag"] in own), None)
    stand = [own[r["tag"]][0][1:4] for r in mine if r["question"] == "stand" and r["tag"] in own]
    want_cell = inputs["load_order_base"] | inputs["cells"][role]["id"]
    out = dict(visit=n, cell=role, check=dict(complete=complete, mismatches=bad), stand=stand, traces=[])
    z_all, missing = [], []
    for t in range(C.TRACES):
        v2 = inputs.get("version") == C.V2_VERSION
        settle, where = first("settle", t), first("wheren" if v2 else "where", t)
        tr = dict(trace=t)
        if settle and settle[0] == "settle" and len(settle) >= 14:
            v = _numbers(settle[1:])
            tr.update(z=v[2:10], start=v[0:3], end=v[10:12], seconds=v[12])
            z_all += v[2:10]
        else:
            missing.append(f"settle {t}")
        if where and where[0] == ("wheren" if v2 else "where") and len(where) >= 26:
            s = _numbers(where[1:25])
            tr.update(where_z=s[0::3], cells=[int(x) & 0xFFFFFFFF if x is not None else None for x in s[1::3]],
                      floors_3d=[int(x) if x is not None else None for x in s[2::3]])
        else:
            missing.append(f"where {t}")
        for kind in ("inside", "attached") if v2 else ("swim", "inside", "attached"):
            line = first(kind, t)
            script = f"osp_cc_{kind}"
            if script in logged or not line or line[0] != kind or len(line) < 10:
                tr[kind] = None
            else:
                tr[kind] = [int(x) if x is not None else None for x in _numbers(line[1:9])]
        out["traces"].append(tr)
    cells = [c for tr in out["traces"] for c in tr.get("cells", [])]
    out["in_cell"] = bool(cells) and all(c == want_cell for c in cells)
    v2 = inputs.get("version") == C.V2_VERSION
    full = inputs["cells"][role]["floors"] if v2 else (1 << C.FLOORS) - 1
    masks = [m for tr in out["traces"] for m in tr.get("floors_3d", [])]
    out["floors_3d_all"] = bool(masks) and all(m == full for m in masks)
    for kind in ("swim", "inside", "attached"):
        values = [v for tr in out["traces"] for v in (tr.get(kind) or [])]
        valid = all(tr.get(kind) is not None for tr in out["traces"])
        out[kind] = (sum(v == 1 for v in values) / len(values)) if valid and values else None
    out["swims"] = None if out["swim"] is None else out["swim"] > C.SWIM_MAJORITY
    if None in z_all:
        missing.append("a height")
    out["missing"] = missing
    out["min_z"] = min(z_all) if z_all and None not in z_all else None
    if not complete or bad or not out["in_cell"] or missing:
        out["outcome"], out["why"] = "void", "; ".join(bad + missing + ([] if out["in_cell"] else ["not in the cell"])
                                                        + ([] if complete else ["the check's lines are missing"]))
        return out
    rests = all(abs(z - C.REST["top"]) <= C.REST["within"] for z in z_all) and all(
        max(tr["z"]) - min(tr["z"]) < C.REST["still"] for tr in out["traces"])
    out["outcome"] = "rests" if rests else "no_rest"
    out["sinks"] = out["min_z"] < C.REST["top"] - C.SINK
    return out


def per_cell(visits, roles=C.CELLS):
    out = {}
    for role in roles:
        mine = [v for v in visits if v["cell"] == role]
        outcomes = {v["outcome"] for v in mine}
        swims = {v["swims"] for v in mine}
        out[role] = dict(visits=len(mine),
                         outcome="void" if not mine or "void" in outcomes else
                         outcomes.pop() if len(outcomes) == 1 else "varies",
                         swims=None if not mine or None in swims else swims.pop() if len(swims) == 1 else "varies",
                         floors_3d_all=all(v["floors_3d_all"] for v in mine) if mine else None,
                         attached=[v["attached"] for v in mine], inside=[v["inside"] for v in mine],
                         min_z=[v["min_z"] for v in mine])
    return out


def decide(cells):
    """Candidate 1 (the water height): refuted when B does not rest; supported when A does not rest, B rests and the
    swim read, where valid, is swimming in A and not in B; else inconclusive."""
    a, b = cells["cell_a"], cells["cell_b"]
    if b["outcome"] == "no_rest":
        return dict(verdict="observed", reading="refuted", why="B, water height 0.0, does not rest")
    if a["outcome"] == "no_rest" and b["outcome"] == "rests":
        if a["swims"] is None or b["swims"] is None:
            return dict(verdict="observed", reading="supported", why="A does not rest, B rests; the swim read is void")
        if a["swims"] is True and b["swims"] is False:
            return dict(verdict="observed", reading="supported", why="A does not rest and swims, B rests and does not")
        return dict(verdict="inconclusive", why="the rest outcomes fit, the swim read does not")
    return dict(verdict="inconclusive", why=f"A {a['outcome']}, B {b['outcome']}")


def predictions(cells):
    """D and E against the builder's predictions (docs/tp8-protocol.md): E swims (with its water at the floor's top);
    D has none. Reported, not judged."""
    e = cells["cell_e"]
    return dict(cell_e=dict(predicted="swims", outcome=e["outcome"], swims=e["swims"], min_z=e["min_z"]),
                cell_d=dict(predicted=None, outcome=cells["cell_d"]["outcome"], swims=cells["cell_d"]["swims"]))


def decide_v2(cells):
    """Version 2 (docs/tp9-protocol.md): the single cause whose pattern of cells that do not rest is the one seen, with
    every cell's visits agreeing; else inconclusive."""
    outcomes = {r: c["outcome"] for r, c in cells.items()}
    if any(o not in ("rests", "no_rest") for o in outcomes.values()):
        return dict(verdict="inconclusive", why="a cell is void or its visits disagree", outcomes=outcomes)
    failing = tuple(r for r in C.V2_CELLS if outcomes[r] == "no_rest")
    for cause, pattern in C.V2_CAUSES.items():
        if failing == pattern:
            return dict(verdict="observed", reading=cause, failing=list(failing), outcomes=outcomes)
    return dict(verdict="inconclusive", why="no single cause has this pattern", failing=list(failing),
                outcomes=outcomes)


def analyse(run, plan, own):
    inputs, reads = plan["experiment"]["inputs"], plan["experiment"]["reads"]
    logged = script_logged(run)
    visits = [visit(n, role, inputs, reads, own, logged) for n, role in enumerate(inputs["visits"])]
    if inputs.get("version") == C.V2_VERSION:
        cells = per_cell(visits, C.V2_CELLS)
        return dict(version=C.V2_VERSION, visits=visits, cells=cells, cause=decide_v2(cells), scripts_logged=logged,
                    prediction="all_hold", profile="test")
    cells = per_cell(visits)
    return dict(visits=visits, cells=cells, water_height=decide(cells), predictions=predictions(cells),
                scripts_logged=logged, profile="test")


def summary(a):
    c = a["cellcheck"]["cells"]
    short = lambda v: v if v is not None else "void"
    if a["cellcheck"].get("version") == C.V2_VERSION:
        w = a["cellcheck"]["cause"]
        return "; ".join(f"{r[-1].upper()} {c[r]['outcome']} (min z {c[r]['min_z']})" for r in C.V2_CELLS) + (
            f"; cause: {w.get('reading', w['verdict'])} (predicted all_hold)")
    parts = [f"{r[-1].upper()} {c[r]['outcome']}/swim {short(c[r]['swims'])}" for r in C.CELLS]
    w = a["cellcheck"]["water_height"]
    return "; ".join(parts) + f"; water height cause: {w.get('reading', w['verdict'])}"


# ------------------------------------------------------------------------------------------- version 3 (tp-11)

def _line_order(run):
    """Each tag's first line's place in the run's user log (the probe writes its lines in the order it runs)."""
    path = Path(run) / "probe.log"
    order = {}
    for n, (tag, _, _) in enumerate(D.log_lines(path.read_text(errors="replace")) if path.is_file() else []):
        order.setdefault(tag, n)
    return order


def visit_v3(n, label, inputs, reads, own, order):
    """One visit by docs/tp11-protocol.md: void when a read is missing, the entry marker is not the row's, the player
    is not in the row's room by the Ask before or after the trace (both taken before the next room's load), the
    trace's line is not before the Ask after it, or the two Player reads are not at the entry point in x and y; else
    holds when every height is within V3_HOLD of the floor's top, fails when any is below V3_FAIL, else unclear."""
    room = inputs["rooms"][label]
    base = room["mod_index"] << 24
    mine = [r for r in reads if r.get("visit") == n]

    def first(question, phase=None):
        r = next((r for r in mine if r["question"] == question and r.get("phase") == phase), None)
        return (r, own[r["tag"]][0]) if r and r["tag"] in own else (r, None)

    problems, z = [], []
    stand = []
    for phase in ("first", "second"):
        _, l = first("stand", phase)
        v = _numbers(l[1:4]) if l and l[0] == "player" and len(l) >= 4 else None
        if v is None or None in v:
            problems.append(f"no {phase} Player read")
            continue
        stand.append(v)
        z.append(v[2])
        if any(abs(a - e) > D.POSITION_TOLERANCE for a, e in zip(v[:2], C.V3_ENTRY[:2])):
            problems.append(f"the player is not at the entry point ({phase} read)")
    _, e = first("entry")
    if not e or e[0] != "ref" or len(e) != 9:
        problems.append("the entry marker was not read")
    else:
        pos = _numbers(e[6:9])
        if int(e[1]) & 0xFFFFFFFF != base | room["entry_id"] or int(e[3]) & 0xFFFFFFFF != base | room["cell_id"]:
            problems.append("the entry marker is not the row's")
        elif None in pos or any(abs(a - b) > D.POSITION_TOLERANCE for a, b in zip(pos, C.V3_ENTRY)):
            problems.append("the entry marker is not at the entry point")
    rooms = {}
    for phase in ("before", "after"):
        r, l = first("room", phase)
        ok = bool(l) and l[0] == "ask" and len(l) == 4 and l[2] == "1" and int(l[3]) & 0xFFFFFFFF == base | room["cell_id"]
        rooms[phase] = ok
        if not ok:
            problems.append(f"not in the row's room ({phase} the trace)")
    tr, s = first("settle")
    settle = None
    if s and s[0] == "settle" and len(s) >= 14:
        v = _numbers(s[1:14])
        settle = dict(z=v[2:10], start=v[0:2], end=v[10:12], seconds=v[12])
        if None in settle["z"]:
            problems.append("a trace height is missing")
        else:
            z += settle["z"]
        after, _ = first("room", "after")
        if after is None or order.get(tr["tag"], 1 << 30) > order.get(after["tag"], -1):
            problems.append("the trace's line is not before the room read after it")
    else:
        problems.append("no Settle trace")
    out = dict(visit=n, room=label, stand=stand, trace=settle, in_room=rooms, problems=problems,
               min_z=min(z) if z else None, max_z=max(z) if z else None)
    if problems:
        out["outcome"] = "void"
    elif all(abs(h - C.REST["top"]) <= C.V3_HOLD for h in z):
        out["outcome"] = "holds"
    elif any(h < C.V3_FAIL for h in z):
        out["outcome"] = "fails"
    else:
        out["outcome"] = "unclear"
    return out


def rows_v3(visits):
    """Each row's outcome by its visit; the walk gym's second visit is row `P0_again`."""
    out = {}
    for v in visits:
        key = v["room"] if v["room"] not in out else v["room"] + "_again"
        out[key] = dict(outcome=v["outcome"], min_z=v["min_z"], max_z=v["max_z"], visit=v["visit"])
    return out


def decide_v3(rows):
    """docs/tp11-protocol.md: the control first (P0 fails: the run; P0 holds and its second visit fails: drift), then
    the first row in table order that does not hold: fails names its change, void or unclear is inconclusive; every
    row holding: no_row_fails."""
    outcomes = {k: v["outcome"] for k, v in rows.items()}
    p0, again = outcomes.get("P0"), outcomes.get("P0_again")
    if p0 == "fails" or (p0 == "holds" and again == "fails"):
        return dict(verdict="observed", reading="run" if p0 == "fails" else "drift", outcomes=outcomes)
    if p0 != "holds" or again != "holds":
        return dict(verdict="inconclusive", why=f"the control: P0 {p0}, again {again}", outcomes=outcomes)
    for label in C.V3_CAUSES:
        o = outcomes.get(label)
        if o == "holds":
            continue
        if o == "fails":
            return dict(verdict="observed", reading=C.V3_CAUSES[label], row=label, outcomes=outcomes)
        return dict(verdict="inconclusive", why=f"{label} {o} before any row fails", outcomes=outcomes)
    return dict(verdict="observed", reading="no_row_fails", outcomes=outcomes)


def decide_v4(rows):
    """docs/tp12-protocol.md: the control (the walk gym, visited last) must hold: fails is `control_fails`, void or
    unclear inconclusive; any room void or unclear is inconclusive; else the reading by which of S1 to S6 hold (all
    six: `named_references` when S7 fails, `all_hold` when it holds; a set not in the table: `other`), the prediction
    supported only by exactly its pattern, and two flags: S6 holds (a disabled reference counts), S7 holds (the
    minimal room holds)."""
    outcomes = {k: v["outcome"] for k, v in rows.items()}
    control = outcomes.get("P0")
    if control == "fails":
        return dict(verdict="observed", reading="control_fails", outcomes=outcomes)
    if control != "holds":
        return dict(verdict="inconclusive", why=f"the control {control}", outcomes=outcomes)
    rooms = [f"S{n}" for n in range(1, 8)]
    bad = [r for r in rooms if outcomes.get(r) not in ("holds", "fails")]
    if bad:
        return dict(verdict="inconclusive", why="void or unclear: " + ", ".join(bad), outcomes=outcomes)
    holding = tuple(r for r in C.V4_GROUPS if outcomes[r] == "holds")
    if holding == C.V4_GROUPS:
        reading = "all_hold" if outcomes["S7"] == "holds" else "named_references"
    else:
        reading = next((name for name, pattern in C.V4_READINGS if pattern == holding), "other")
    supported = all(outcomes[r] == o for r, o in C.V4_PREDICTION.items())
    return dict(verdict="observed", reading=reading, holding=list(holding),
                prediction_check="supported" if supported else "refuted",
                disabled_counts=outcomes["S6"] == "holds", minimal_floor=outcomes["S7"] == "holds", outcomes=outcomes)


def analyse_v3(run, plan, own):
    inputs, reads = plan["experiment"]["inputs"], plan["experiment"]["reads"]
    order = _line_order(run)
    visits = [visit_v3(n, label, inputs, reads, own, order) for n, label in enumerate(inputs["visits"])]
    rows = rows_v3(visits)
    v4 = inputs.get("version") == C.V4_VERSION
    test = plan.get("test_profile") or {}
    probe = plan["experiment"].get("probe") or {}
    # The run's own variables (DIAGNOSIS-2: tp-5 had one loose test script and an older probe), for the P0 branch.
    run_record = dict(probe_pex_sha256=probe.get("pex_sha256"), loose_scripts=len(test.get("scripts", [])),
                      loose_script_names=sorted(s["script"] for s in test.get("scripts", [])),
                      plugins=len(inputs["plugins"]))
    return dict(version=inputs.get("version", C.V3_VERSION), visits=visits, rows=rows,
                cause=decide_v4(rows) if v4 else decide_v3(rows),
                prediction="geometry_height" if v4 else "undecided", run=run_record, profile="test")


def summary_v3(a):
    b = a["bisection"]
    rows = "; ".join(f"{k} {v['outcome']} (min z {v['min_z']})" for k, v in b["rows"].items())
    w = b["cause"]
    if "prediction_check" in w:
        rows += f"; prediction {w['prediction_check']}"
    return (f"{rows}; cause: {w.get('reading', w['verdict'])} (predicted {b['prediction']}); probe "
            f"{(b['run']['probe_pex_sha256'] or '')[:8]}, loose scripts {b['run']['loose_scripts']}")
