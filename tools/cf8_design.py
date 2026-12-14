# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF8 (docs/cf8.md): confirmation batch 8. Part A confirms, at land points no earlier input named, the land readings
of EX1's tour (B1T and B1U, design 2; Windows and macOS): the engine's decode of the stored heights (units of 8, row
accumulation, south-west origin, 128-unit spacing) against every alternative family, each 128-unit quad split along
its south-west to north-east diagonal, and GetParentCell switching at the multiple of 4,096; two launches, the tour
in the input's order (AT) and reversed (AU). Part B confirms, at
container bases no earlier input named, the two container readings CF7 observed (template drawn per reference,
fixed-only copies), and reports the ammunition of a base whose weapons carry an ammunition list (AM1's rule, at a
new base). The predictions and criteria are fixed in docs/cf8-preregistration.md, whose SHA-256 is pinned here
(PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF8 plan when
either differs. Records, places and heights come from a private input under build/ (`cf8.json`), never from this
file. Nothing new in the plugin or the probe.

- AT and AU (cell loads and console positions; EX1's B1 route, design 2): the player's health raised (DM1's), each
  listed cell loaded and read, then at each point a console batch (health restored, the player set LIFT above the
  higher of the engine's two diagonal heights, or at the listed height at a border point) and a probe batch (Player,
  the health, and at a border point Ask cell). AT tours the cells and points in the input's order, AU in reverse.
- B (placed copies only; CF7's route): COPIES copies of each templated base, CONTROL_COPIES of each fixed-only base
  and of the listed base, each placed at the player, read after one second and deleted, one a batch.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 2                  # 2: the wait after a load and the snapshot after it (docs/cf8-preregistration.md)
PARTS = ("AT", "AU", "B")
LAND_PARTS = ("AT", "AU")
PREREGISTRATION = "docs/cf8-preregistration.md"
PREREGISTRATION_SHA256 = "6ca86851f94b14b4cf9ec316b803b4c3ca687aedee85e7e3f1bc945afd7fcbd1"
INPUTS_SHA256 = "cc7cac3c0469bf0613fcffce8b91267750b45cdc6858cd3f2ae5f168f0393d43"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8
WAIT_PER_CALL = 2500         # EX1's: the slowest probe call seen on the benches, per call of a block
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # version 2: a load took about 90 s on the Windows bench (confirm-8); EX1's was 30 s
LOAD_GATE = "snapshot"       # version 2: after the wait, the plugin's snapshot, confirmed with the harness's retries
WAIT_AFTER_CONSOLE = 3000
WAIT_SETTLE = 5000           # EX1's: after the console's last position (a fall of at most LIFT)
WAIT_PER_COPY = cf7_design.WAIT_PER_COPY
WAIT_PER_READ = cf7_design.WAIT_PER_READ
WAIT_AT_END = 10000
CELL_HEALTH = 5000           # DM1's and EX1's: the player's health raised before the loads (no god mode)
LIFT = 128.0                 # EX1 design 2's: above the higher of the engine's two diagonal heights
Z_TOL = 4.0                  # EX1's: a settled height agrees with a candidate within this
Z_SEP = 16.0                 # EX1's: the two diagonals are told apart at a point when they differ by at least this
XY_TOL = 2.0                 # EX1's: the read x and y of a judged point are within this of the console's
COPIES = cf7_design.COPIES
CONTROL_COPIES = 3           # placed copies of each fixed-only base and of the listed base (CF7: 4)
ROLES_B = ("n1", "n2", "n3", "c1", "c2", "c3", "a1")
WEIGHT_TOL = cf7_design.WEIGHT_TOL
MIN = dict(vertices=24, spacing=8, quads=12, borders=6, copies=6, control=8)
LAND_CANDIDATES = ("swne", "nwse", "units4", "units16", "north", "east", "colfirst", "stream", "spacing124")
# rule, point kind, the engine's candidate, the alternatives it is judged against (EX1's LAND_RULES, e96fecf)
LAND_RULES = (
    ("land_vhgt_units_8_v1", "vertex", "swne", ("units4", "units16")),
    ("land_vhgt_row_accumulation_v1", "vertex", "swne", ("colfirst", "stream")),
    ("land_grid_origin_southwest_v1", "vertex", "swne", ("north", "east")),
    ("land_grid_spacing_128_v1", "vertex", "swne", ("spacing124",)),
    ("land_quad_diagonal_sw_ne_v1", "quad", "swne", ("nwse",)),
    ("land_quad_diagonal_nw_se_v1", "quad", "nwse", ("swne",)),
)
RULES_A = dict(units="land_vhgt_units_8_v1", accumulation="land_vhgt_row_accumulation_v1",
               origin="land_grid_origin_southwest_v1", spacing="land_grid_spacing_128_v1",
               diagonal="land_quad_diagonal_sw_ne_v1", other="land_quad_diagonal_nw_se_v1",
               cells="world_cell_natives_v1")
RULES_B = dict(copies=cf7_design.RULES_B["copies"], control=cf7_design.RULES_B["control"])
REPORTED_B = "inventory_weapon_ammo_direct_one_draw_am1_v1"
SAFE_A = ("open", "mark", "player", "values", "ask")
SAFE_B = cf7_design.SAFE_B
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
SETPOS = re.compile(r"player\.setpos [xyz] -?[0-9]+(?:\.[0-9]+)?")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_SETTLE, WAIT_PER_COPY, WAIT_PER_READ, WAIT_AT_END],
        load_gate=LOAD_GATE, cell_health=CELL_HEALTH, lift=LIFT, tolerances=[Z_TOL, Z_SEP, XY_TOL, WEIGHT_TOL], copies=COPIES,
        control_copies=CONTROL_COPIES, roles_b=ROLES_B, minimums=MIN, land=LAND_CANDIDATES, land_rules=LAND_RULES,
        rules_a=RULES_A, rules_b=RULES_B,
        reported_b=REPORTED_B, safe_a=SAFE_A, safe_b=SAFE_B,
        routes=["ex1 B1 design 2 land tour", "probe InventoryPlaced"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the land

def grid_index(cell, x, y):
    """(u, v): the point's place in the cell's vertex grid (columns from the west edge, rows from the south)."""
    gx, gy = cell["grid"]
    return (x - 4096.0 * gx) / 128.0, (y - 4096.0 * gy) / 128.0


def height(h, r, c):
    """The engine's height of vertex (row r, column c); rows and columns -1 and 33 are the neighbours' ring."""
    return h[r + 1][c + 1]


def tri(h, u, v, diagonal):
    """The height at (u, v) of the quad holding it, split along the named diagonal (EX1's)."""
    i, j = min(int(math.floor(u)), 31), min(int(math.floor(v)), 31)
    fu, fv = u - i, v - j
    h00, h10, h01, h11 = h(j, i), h(j, i + 1), h(j + 1, i), h(j + 1, i + 1)
    if diagonal == "swne":
        if fu >= fv:
            return h00 + fu * (h10 - h00) + fv * (h11 - h10)
        return h00 + fv * (h01 - h00) + fu * (h11 - h01)
    if fu + fv <= 1.0:
        return h00 + fu * (h10 - h00) + fv * (h01 - h00)
    return h11 + (1.0 - fu) * (h01 - h11) + (1.0 - fv) * (h10 - h11)


def raw_bytes(cell):
    """(offset, b): the stored offset (with the first byte) and the 33 x 33 signed bytes the engine's heights imply
    under row accumulation and units of 8 (b[0][0] folded into the offset). EX1's."""
    h = lambda r, c: height(cell["heights"], r, c) / 8.0
    b = [[0.0] * 33 for _ in range(33)]
    for r in range(33):
        for c in range(33):
            if c:
                b[r][c] = h(r, c) - h(r, c - 1)
            elif r:
                b[r][0] = h(r, 0) - h(r - 1, 0)
    return h(0, 0), b


def alternative_grid(cell, name):
    """A 33 x 33 height function (row, column) for an alternative reading of the same stored bytes (EX1's)."""
    base = lambda r, c: height(cell["heights"], r, c)
    if name in ("swne", "nwse", "spacing124"):
        return base
    if name == "units4":
        return lambda r, c: base(r, c) / 2.0
    if name == "units16":
        return lambda r, c: base(r, c) * 2.0
    if name == "north":
        return lambda r, c: base(32 - r, c)
    if name == "east":
        return lambda r, c: base(r, 32 - c)
    off, b = raw_bytes(cell)
    if name == "colfirst":
        top = [off + sum(b[0][1:k + 1]) for k in range(33)]
        return lambda r, c: 8.0 * (top[c] + sum(b[m][c] for m in range(1, r + 1)))
    if name == "stream":
        flat, acc = [], off
        for r in range(33):
            for c in range(33):
                if r or c:
                    acc += b[r][c]
                flat.append(acc)
        return lambda r, c: 8.0 * flat[33 * r + c]
    raise ValueError(name)


def land_candidates(cell, x, y):
    """Every candidate height at (x, y) of a point inside the cell: the two splits of the engine's heights and, for
    each alternative reading, the nearer of its two splits' heights as a pair (EX1's, e96fecf)."""
    u, v = grid_index(cell, x, y)
    if not (0.0 <= u <= 32.0 and 0.0 <= v <= 32.0):
        raise ValueError("a land point outside its cell")
    out = {}
    for name in LAND_CANDIDATES:
        g = alternative_grid(cell, name)
        if name in ("swne", "nwse"):
            out[name] = tri(g, u, v, name)
            continue
        uu, vv = (u * 128.0 / (4096.0 / 33.0), v * 128.0 / (4096.0 / 33.0)) if name == "spacing124" else (u, v)
        uu, vv = min(uu, 32.0), min(vv, 32.0)
        out[name] = (tri(g, uu, vv, "swne"), tri(g, uu, vv, "nwse"))
    return out


def separates(cand, key, alts):
    """Whether every alternative named is at least Z_SEP from the key candidate (both of a pair's splits)."""
    k = cand[key]
    return all(min(abs(k - v) for v in (cand[a] if isinstance(cand[a], tuple) else (cand[a],))) >= Z_SEP for a in alts)


def diagonals(cell, x, y):
    """{"swne": height, "nwse": height} of a point inside the cell under the engine's heights."""
    c = land_candidates(cell, x, y)
    return dict(swne=c["swne"], nwse=c["nwse"])


def lift_height(cell, x, y):
    d = diagonals(cell, x, y)
    return max(d.values()) + LIFT


# ---------------------------------------------------------------------------------------------------- inputs

_ident, _number, _roles = cf7_design._ident, cf7_design._number, cf7_design._roles


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf8.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    return check_a(inputs) if part in LAND_PARTS else check_b(inputs)


def check_a(inputs):
    if inputs.get("plugin") != "Fallout4.esm" or not EDID.fullmatch(str(inputs.get("health", ""))):
        raise ValueError("cf8.json: the cells' plugin and the health value's console name")
    _ident(inputs.get("health_av"), "health")
    s = inputs.get("land") or {}
    cells, points = s.get("cells", []), s.get("points", [])
    _roles(cells, "land cells"); _roles(points, "land points")
    by = {c["role"]: c for c in cells}
    for c in cells:
        if not EDID.fullmatch(c.get("coc", "")) or len(c.get("grid") or []) != 2:
            raise ValueError(f"cf8.json: {c['role']}: its console name and grid square")
        _ident(c.get("cell"), c["role"])
        h = c.get("heights")
        if not (isinstance(h, list) and len(h) == 35 and all(isinstance(row, list) and len(row) == 35 and
                                                               all(map(_number, row)) for row in h)):
            raise ValueError(f"cf8.json: {c['role']}: 35 x 35 heights (the cell's vertices and the neighbours' ring)")
    for p in points:
        c = by.get(p.get("cell"))
        if c is None or p.get("kind") not in ("vertex", "quad", "border") or not all(map(_number, (p.get("x"), p.get("y")))):
            raise ValueError(f"cf8.json: {p.get('role')}: a cell, a kind and a position")
        if p["kind"] == "border":
            _ident(p.get("expect_cell"), p["role"])
            if not _number(p.get("z")) or p.get("inside") not in (0, 1):
                raise ValueError(f"cf8.json: {p['role']}: a border point names its console height and its side")
            continue
        cand = land_candidates(c, p["x"], p["y"])
        if p["kind"] == "quad" and not separates(cand, "swne", ("nwse",)):
            raise ValueError(f"cf8.json: {p['role']}: a centre whose two splits are not told apart")
        if p["kind"] == "vertex":
            u, v = grid_index(c, p["x"], p["y"])
            if u != int(u) or v != int(v) or p.get("spacing") not in (0, 1):
                raise ValueError(f"cf8.json: {p['role']}: a vertex point sits on a vertex and says whether it is a spacing point")
            if not separates(cand, "swne", ("spacing124",) if p["spacing"] else
                             ("units4", "units16", "colfirst", "stream", "north", "east")):
                raise ValueError(f"cf8.json: {p['role']}: a vertex point whose alternatives are not told apart")
    count = lambda kind, sp=None: sum(1 for p in points if p["kind"] == kind and (sp is None or p.get("spacing") == sp))
    if (count("vertex", 0) < MIN["vertices"] or count("vertex", 1) < MIN["spacing"] or count("quad") < MIN["quads"]
            or count("border") < MIN["borders"]):
        raise ValueError("cf8.json: too few land points of a kind")
    return inputs


def check_b(inputs):
    cs = inputs.get("containers")
    if not isinstance(cs, list) or [c.get("role") for c in cs] != list(ROLES_B):
        raise ValueError("cf8.json: containers names " + ", ".join(ROLES_B) + " in this order")
    for c in cs:
        if c.get("plugin") not in inputs["plugins"]:
            raise ValueError(f"cf8.json: container {c['role']} needs its plugin")
        _ident(c.get("base"), c["role"])
        if not c.get("fixed"):
            raise ValueError(f"cf8.json: container {c['role']} lists its record's entries")
        for e in c["fixed"]:
            if not (type(e.get("id")) is int and type(e.get("count")) is int and e["count"] > 0 and
                    isinstance(e.get("templated"), bool)):
                raise ValueError(f"cf8.json: an entry of {c['role']} needs id, count and templated")
        templated = any(e["templated"] for e in c["fixed"])
        lists = c.get("lists", [])
        if c["role"].startswith("n") and (not templated or lists):
            raise ValueError(f"cf8.json: {c['role']}: an n role holds a templated entry and no ammunition list")
        if c["role"].startswith("c") and (templated or lists or not all(
                _number(e.get("weight")) and type(e.get("value")) is int for e in c["fixed"])):
            raise ValueError(f"cf8.json: fixed-only {c['role']} needs every entry's weight and value, no template")
        if c["role"].startswith("a"):
            ids = {e["id"] for e in c["fixed"]}
            if not lists or not all(type(x.get(k)) is int for x in lists for k in ("weapon", "ammo", "low", "high", "entries")) \
                    or not all(x["weapon"] in ids and x["ammo"] not in ids and 0 < x["low"] <= x["high"] for x in lists):
                raise ValueError(f"cf8.json: {c['role']}: its weapons' ammunition lists (ammo the record does not hold)")
    return inputs


def fixed_sums(c):
    return cf7_design.fixed_sums(c)


def copies_of(role):
    return COPIES if role.startswith("n") else CONTROL_COPIES


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def read_health(self, **meaning):
        """The player's health (value, base, percentage): recorded, never judged."""
        return self.read("Values", ["player", 0, self.inputs["plugin"], self.inputs["health_av"]], question="health",
                         **meaning)


def _fmt(v):
    return f"{v:.1f}"


def part_a(b, reverse=False):
    i, s = b.inputs, b.inputs["land"]
    by = {c["role"]: c for c in s["cells"]}
    h = i["health"]
    b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000")
    for c in (list(reversed(s["cells"])) if reverse else s["cells"]):
        b.console(f"coc {c['coc']}", wait=WAIT_AFTER_LOAD)
        # The console's state is confirmed before any probe call: a load longer than the wait would otherwise leave
        # the console key out of step and every later batch typed outside it (confirm-8, version 1).
        b.text.append(f"snapshot load-{c['role']}")
        b.read("Ask", ["player", i["plugin"], 0, "cell", c["cell"]], question="tour_cell", cell=c["role"],
               expect_cell=load_order_id(i, i["plugin"], c["cell"]))
        b.read_health(at=c["role"])
        b.flush()
        pts = [p for p in s["points"] if p["cell"] == c["role"]]
        for p in (reversed(pts) if reverse else pts):
            z = p["z"] if p["kind"] == "border" else lift_height(by[p["cell"]], p["x"], p["y"])
            b.console(f"player.restoreav {h} 1000000", f"player.setpos z {_fmt(z)}", f"player.setpos x {_fmt(p['x'])}",
                      f"player.setpos y {_fmt(p['y'])}", f"player.setpos z {_fmt(z)}", wait=WAIT_SETTLE)
            b.read("Player", [], question="land", role=p["role"], cell=p["cell"], kind=p["kind"],
                   spacing=p.get("spacing", 0), x=float(_fmt(p["x"])), y=float(_fmt(p["y"])), z_set=float(_fmt(z)))
            b.read_health(at=p["role"])
            if p["kind"] == "border":
                b.read("Ask", ["player", i["plugin"], 0, "cell", p["expect_cell"]], question="border", role=p["role"],
                       expect_cell=load_order_id(i, i["plugin"], p["expect_cell"]), inside=p["inside"])
            b.flush()


def part_b(b):
    for c in b.inputs["containers"]:
        w, v = fixed_sums(c)
        for k in range(copies_of(c["role"])):
            b.call("InventoryPlaced", [c["plugin"], c["base"]], question="copy", container=c["role"], copy=k,
                   w_fixed=w, v_fixed=v, entries=len(c["fixed"]))
            b.flush(WAIT_PER_COPY + WAIT_PER_READ)


def safety(step_list, part, inputs=None):
    """Every console command is the plugin's snapshot or a probe call on the part's safe list (Ask only for a cell);
    part A may also load a cell the input lists, set the player's position, and raise and restore the player's health
    (DM1's); part B places one copy of a container's base at the player, reads it and deletes it. Nothing places an
    actor, moves or harms one other than the player, saves, fires or equips."""
    i = inputs or {}
    land = part in LAND_PARTS
    safe = SAFE_A if land else SAFE_B
    allowed = {"ospsnap", "qqq"}
    cocs = set()
    if land:
        cocs = {c["coc"].casefold() for c in (i.get("land") or {}).get("cells", [])}
        h = str(i.get("health", "")).casefold()
        if h:
            allowed |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            if land and SETPOS.fullmatch(low):
                continue
            if land and low.startswith("coc "):
                if low[4:] not in cocs:
                    out.append(f"step {n}: a cell load the input does not list")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and '"cell"' not in m.group(2):
                out.append(f"step {n}: an Ask that is not a cell read")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF8 part is AT, AU or B")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    if part in LAND_PARTS:
        part_a(b, reverse=part == "AU")
    else:
        part_b(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF8 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names): reads, the waits' minutes, and with PK1's per-batch overhead
    (console typing, opening and closing)."""
    import pk1_design
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "wait_ms" in s)
        over = pk1_design.BATCH_OVERHEAD_S * batches
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60), batches=batches,
                      expected_minutes=math.ceil((wait_seconds(st) + over) / 60))
    return out
