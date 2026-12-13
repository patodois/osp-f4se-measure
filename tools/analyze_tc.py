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
