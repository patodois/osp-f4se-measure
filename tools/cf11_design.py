# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF11 (docs/cf11.md): confirmation batch 11. It decides, at land points no earlier input named, the four land
readings CF8 left open (units of 8, south-west origin, 128-unit spacing, the quads' split), and judges CF8's narrowed
template reading at a new container base and again at a base already read.

- P, LT and LU (cell loads and console positions; CF8's route, design version 2, without border points): the same
  tour three times, P and LT in the input's order, LU reversed. P is the pre-pass fixed before any run: a point where
  the player rests within Z_TOL of no candidate of any family in P is left out of LT's and LU's judgement, and nothing
  else is (docs/cf11-preregistration.md).
- B (placed copies only; CF7's route): COPIES_M copies of the new base `m1`, whose other entries include leveled
  lists, judged on the templated item's share of the value (the copy's value less the record values of every other
  form its listing holds); COPIES_R copies of `r1`, a base CF7 read, judged on its totals as CF7 judged it.

The predictions and criteria are fixed in docs/cf11-preregistration.md, whose SHA-256 is pinned here
(PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF11 plan when
either differs. Records, places and heights come from a private input under build/ (`cf11.json`), never from this
file. Nothing new in the plugin or the probe.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math

import cf7_design
import cf8_design as C8
from experiment_core import parse_sequence

VERSION = 1
PARTS = ("P", "LT", "LU", "B")
LAND_PARTS = ("P", "LT", "LU")
PREREGISTRATION = "docs/cf11-preregistration.md"
PREREGISTRATION_SHA256 = "0" * 64
INPUTS_SHA256 = "0" * 64
PLUGINS = cf7_design.PLUGINS
COPIES_M = 24                # placed copies of the new base (a copy whose listing holds a form without a record value is not valid)
COPIES_R = 8                 # placed copies of the base CF7 read (CF7's COPIES)
ROLES_B = ("m1", "r1")
VALUE_TOL = 0                # the value share is exact (integers)
MIN = dict(vertices=24, spacing=8, quads=12, copies=6)
LAND_RULES = tuple(r for r in C8.LAND_RULES if r[0] != "land_vhgt_row_accumulation_v1")
REPORTED_LAND = ("land_vhgt_row_accumulation_v1", "vertex", "swne", ("colfirst", "stream"))
RULE_B = "inventory_container_template_unkeyed_modification_drawn_cf8_v1"
FAMILIES = C8.LAND_CANDIDATES

load_order_id = C8.load_order_id
land_candidates, separates, lift_height, grid_index = C8.land_candidates, C8.separates, C8.lift_height, C8.grid_index
_ident, _number, _roles = cf7_design._ident, cf7_design._number, cf7_design._roles


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, cf8=C8.design_digest(), copies=[COPIES_M, COPIES_R],
                           roles_b=ROLES_B, value_tol=VALUE_TOL, minimums=MIN, land_rules=LAND_RULES,
                           reported_land=REPORTED_LAND, rule_b=RULE_B, families=FAMILIES,
                           routes=["cf8 land tour design 2, no border points", "pre-pass P: no candidate leaves a point out",
                                   "probe InventoryPlaced"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def at_any_candidate(cand, z):
    """Whether z is within Z_TOL of any candidate of any family (both splits of each)."""
    vals = []
    for v in cand.values():
        vals += list(v) if isinstance(v, tuple) else [v]
    return any(abs(z - v) <= C8.Z_TOL for v in vals)


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf11.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    return check_land(inputs) if part in LAND_PARTS else check_b(inputs)


def check_land(inputs):
    if inputs.get("plugin") != "Fallout4.esm" or not C8.EDID.fullmatch(str(inputs.get("health", ""))):
        raise ValueError("cf11.json: the cells' plugin and the health value's console name")
    _ident(inputs.get("health_av"), "health")
    s = inputs.get("land") or {}
    cells, points = s.get("cells", []), s.get("points", [])
    _roles(cells, "land cells"); _roles(points, "land points")
    by = {c["role"]: c for c in cells}
    for c in cells:
        if not C8.EDID.fullmatch(c.get("coc", "")) or len(c.get("grid") or []) != 2:
            raise ValueError(f"cf11.json: {c['role']}: its console name and grid square")
        _ident(c.get("cell"), c["role"])
        h = c.get("heights")
        if not (isinstance(h, list) and len(h) == 35 and all(isinstance(row, list) and len(row) == 35 and
                                                               all(map(_number, row)) for row in h)):
            raise ValueError(f"cf11.json: {c['role']}: 35 x 35 heights (the cell's vertices and the neighbours' ring)")
    for p in points:
        c = by.get(p.get("cell"))
        if c is None or p.get("kind") not in ("vertex", "quad") or not all(map(_number, (p.get("x"), p.get("y")))):
            raise ValueError(f"cf11.json: {p.get('role')}: a cell, a kind (vertex or quad) and a position")
        cand = land_candidates(c, p["x"], p["y"])
        if p["kind"] == "quad" and not separates(cand, "swne", ("nwse",)):
            raise ValueError(f"cf11.json: {p['role']}: a centre whose two splits are not told apart")
        if p["kind"] == "vertex":
            u, v = grid_index(c, p["x"], p["y"])
            if u != int(u) or v != int(v) or p.get("spacing") not in (0, 1):
                raise ValueError(f"cf11.json: {p['role']}: a vertex point sits on a vertex and says whether it is a spacing point")
            if not separates(cand, "swne", ("spacing124",) if p["spacing"] else
                             ("units4", "units16", "colfirst", "stream", "north", "east")):
                raise ValueError(f"cf11.json: {p['role']}: a vertex point whose alternatives are not told apart")
    count = lambda kind, sp=None: sum(1 for p in points if p["kind"] == kind and (sp is None or p.get("spacing") == sp))
    if count("vertex", 0) < MIN["vertices"] or count("vertex", 1) < MIN["spacing"] or count("quad") < MIN["quads"]:
        raise ValueError("cf11.json: too few land points of a kind")
    return inputs


def check_b(inputs):
    cs = inputs.get("containers")
    if not isinstance(cs, list) or [c.get("role") for c in cs] != list(ROLES_B):
        raise ValueError("cf11.json: containers names " + ", ".join(ROLES_B) + " in this order")
    for c in cs:
        if c.get("plugin") not in inputs["plugins"]:
            raise ValueError(f"cf11.json: container {c['role']} needs its plugin")
        _ident(c.get("base"), c["role"])
    m, r = cs
    t = m.get("templated") or {}
    if type(t.get("id")) is not int or type(t.get("count")) is not int or t["count"] <= 0:
        raise ValueError("cf11.json: m1 names its templated entry (load-order form ID) and its count")
    known = m.get("known")
    if not isinstance(known, list) or not known or not all(
            type(k.get("id")) is int and _number(k.get("weight")) and type(k.get("value")) is int for k in known):
        raise ValueError("cf11.json: m1 lists every other form it can hold with its record weight and value")
    if t["id"] in {k["id"] for k in known}:
        raise ValueError("cf11.json: m1's templated form is not one of its known forms")
    if not r.get("fixed") or not any(e.get("templated") for e in r["fixed"]) or not all(
            type(e.get("id")) is int and type(e.get("count")) is int and e["count"] > 0 for e in r["fixed"]):
        raise ValueError("cf11.json: r1 lists its record's entries, at least one templated")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

def part_b(b):
    m, r = b.inputs["containers"]
    for k in range(COPIES_M):
        b.call("InventoryPlaced", [m["plugin"], m["base"]], question="copy", container="m1", copy=k)
        b.flush(C8.WAIT_PER_COPY + C8.WAIT_PER_READ)
    for k in range(COPIES_R):
        b.call("InventoryPlaced", [r["plugin"], r["base"]], question="copy", container="r1", copy=k)
        b.flush(C8.WAIT_PER_COPY + C8.WAIT_PER_READ)


def safety(step_list, part, inputs=None):
    """CF8's check: land parts may load a listed cell, set the player's position and raise and restore the player's
    health; part B places one copy of a container's base at the player, reads it and deletes it."""
    return C8.safety(step_list, "AT" if part in LAND_PARTS else "B", inputs)


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF11 part is P, LT, LU or B")
    check_inputs(inputs, part)
    b = C8._Builder(inputs, log)
    b.text += [C8.probe_command("Open", log, "open"), f"wait {C8.WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    if part in LAND_PARTS:
        C8.part_a(b, reverse=part == "LU")
    else:
        part_b(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(C8.WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF11 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, and with PK1's per-batch
    overhead (console typing, opening and closing; 7.3 s measured on CF8's Windows runs)."""
    import pk1_design
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "wait_ms" in s)
        out[p] = dict(reads=len(reads), batches=batches, minutes=math.ceil(wait_seconds(st) / 60),
                      expected_minutes=math.ceil((wait_seconds(st) + pk1_design.BATCH_OVERHEAD_S * batches) / 60))
    return out
