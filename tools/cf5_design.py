# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF5 (docs/cf5.md): confirmation batch 5. Five rules of the engine's registry that are `observed` (their model
written after the data of CF3 and CF4) are set as predictions before this run, at points no earlier run read. The
predictions and decision criteria are fixed in docs/cf5-preregistration.md, whose SHA-256 is pinned here
(PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF5 plan when
either file differs. The records part A names come from a private input under build/ (`cf5.json`), never from this
file; part B names no record.

Two parts, each a separate run from the level-1 test save, never saved:

- A (probe reads and the console's cell loads; CF4's part A routes, no actor read): first, at the save's place,
  persistent containers whose records hold leveled lists and whose places the run never loads are read by reference
  ID (`Inventory`), ordinary ones and vendor chests. Then the player's health is raised (DM1's cell tour) and the
  player is taken by the console to each of 10 interior cells in a fixed order, 30 s after each load: the player's
  parent cell and current location (`Ask`), then up to two containers of the cell whose records hold leveled lists
  (found by base and record position: `InventoryNear`), each alone in its batch.
- B (movement; CF3's routes, no probe): node dumps with the console open, timed key holds with it closed, Caps Lock
  and left Ctrl taps. Three diagonal key pairs CF3 never held, walking and running; then sneaking, the four keys each
  alone, running and walking, with three camera dumps at rest.

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and, for part A, the list of reads (one
dict per probe call keyed by its tag, with what was fixed before the run). `safety(steps, inputs)` returns every
reason part A's steps could harm the player or the save; `steps` refuses a design it does not pass. Part B's design
is `make_design()`, digested by `movement_digest()`.
"""
import hashlib
import json
import math

from experiment_core import parse_sequence
from situation import probe_command
import cf3_design as M
import cf4_design as P4

VERSION = 1
PARTS = ("A", "B")
# docs/cf5-preregistration.md, fixed before the run sheet existed.
PREREGISTRATION = "docs/cf5-preregistration.md"
PREREGISTRATION_SHA256 = "45b081b67261a73f5f9b583a1a2a4d8fc51c745324ca31d190f745fe5e093c80"
# The private input build/experiments/cf5.json (part A), fixed with the pre-registration (it names its SHA-256).
INPUTS_SHA256 = "e0b799ac44266fe0e4abac8480c8bd9ce76b349277db531d76028d5731c432c5"

# ---------------------------------------------------------------------------------------------------- part A
WAIT_AFTER_LOAD = P4.WAIT_AFTER_LOAD
WAIT_PER_READ = P4.WAIT_PER_READ
WAIT_AT_END = P4.WAIT_AT_END
CELL_HEALTH = P4.CELL_HEALTH
WEIGHT_ABS, WEIGHT_REL = P4.WEIGHT_ABS, P4.WEIGHT_REL
WHY = ("lcsr", "none", "radius")   # what a tour cell tells apart (docs/cf5-preregistration.md)
GROUPS = ("u", "v", "l")           # read where they stand: ordinary (u), vendor chests (v); in a loaded cell (l)
MIN_PLACES = 8                     # judged tour cells (of 10), the radius cell among them
MIN_PLAIN = 6                      # judged ordinary containers read where they stand (of 8)
MIN_VENDOR = 6                     # judged vendor chests read where they stand (of 8)
MIN_UNITS_APART = 4                # judged containers read where they stand whose list units differ from entries
MIN_FIXED_NONZERO = 2              # judged containers read where they stand with a fixed part above 0
MIN_LOADED = 14                    # judged containers of the toured cells (of 20)
MIN_LISTED = 3                     # of them, listing at least one item
SAFE_FUNCTIONS = ("open", "player", "mark", "ask", "inventory", "inventorynear")

# ---------------------------------------------------------------------------------------------------- part B
PLAYER = M.PLAYER
W, A, S, D = M.W, M.A, M.S, M.D
CAPS_LOCK, LEFT_CTRL = M.CAPS_LOCK, M.LEFT_CTRL
KEYS = {"forward": [W], "back": [S], "left": [A], "right": [D],
        "forward_left": [W, A], "back_right": [S, D], "back_left": [S, A]}
# Where the rule expects a key set to move the player relative to the heading (clockwise degrees).
OFFSET = {"forward": 0, "back": 180, "left": 270, "right": 90, "forward_left": 315, "back_right": 135,
          "back_left": 225}
DIAGONALS = ("forward_left", "back_right", "back_left")    # CF3 held forward_right only
DIRECTIONS = M.DIRECTIONS
# Hold times no earlier run used for these key sets (CF3: diagonal and sneaking 1.5 and 2.5 s), four a key set so that
# a key set's slope standard error at a 33 ms frame is at most 0.76 % (docs/cf5-preregistration.md). The longest run
# (diagonal, 2.7 s, about 967 units) stays within the 1,087 units M1 version 2 ran unblocked away from the save's spot
# along bearings 180 and 270.
HOLDS = {"diagonal_run": (1.0, 1.7, 2.2, 2.7), "diagonal_walk": (1.2, 2.2, 3.4, 4.4),
         "sneak_run": (1.2, 2.1, 3.0, 3.9), "sneak_walk": (1.3, 2.4, 3.6, 4.6)}
OUT_BEARINGS = M.OUT_BEARINGS
BEFORE_MS, AFTER_MS, REST_MS, TAP = M.BEFORE_MS, M.AFTER_MS, M.REST_MS, M.TAP
REST_HEADINGS = dict(rest_start=70, rest_a=160, rest_b=250, sneak_a=340, sneak_b=110, sneak_c=290, rest_end=30)
SNEAK_DUMPS = ("sneak_a", "sneak_b", "sneak_c")
# The predictions: the default movement-type record's walk and run words for the diagonal (normalised: one key's
# speed); the sneaking movement-type record's walk and run words, the same in its four directions, for sneaking;
# CF3's one sneaking camera dump for the eye.
PREDICTED = dict(walk=M.PREDICTED["walk"], run=M.PREDICTED["run"], sneak_walk=90.0, sneak_run=205.0,
                 sneak_eye=80.48597)
# CF3's tolerances, fixed before CF3 ran (none set from CF3's data); the bearing's, new.
TOLERANCE = dict(per_keys=M.TOLERANCE["per_keys"], pooled=M.TOLERANCE["pooled"], eye=M.TOLERANCE["eye"],
                 eye_horizontal=M.TOLERANCE["eye_horizontal"], bearing_deg=3.0)
MIN_DIAGONALS = 2           # of 3 diagonal key sets judged, per gait
MIN_SNEAK_DIRECTIONS = 3    # of 4 keys judged while sneaking, per gait
MIN_SNEAK_DUMPS = 2         # of 3 sneaking camera dumps judged
WALK_TAKEN = M.WALK_TAKEN   # the default walk block is judged only below half the run prediction (CF3's)
SNEAK_WALK_TAKEN = 147.5    # the sneaking walk block is judged only below the mean of the sneaking words
SNEAK_TAKEN_EYE = 100.5     # a sneaking block is judged only when its dumps put the camera below this (80.5 / 120.5)
RULES = dict(location="world_current_location_radius_parent_cf4_v1",
             unloaded="inventory_unopened_container_units_off_cf4_v1",
             loaded="inventory_loaded_container_listing_sums_cf4_v1",
             diagonal="walk_diagonal_one_key_speed_cf3_v1", sneak="walk_sneak_speed_cf3_v1")


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_LOAD, WAIT_PER_READ, WAIT_AT_END],
                           cell_health=CELL_HEALTH, weight_tolerance=[WEIGHT_ABS, WEIGHT_REL], why=WHY, groups=GROUPS,
                           minimums=[MIN_PLACES, MIN_PLAIN, MIN_VENDOR, MIN_UNITS_APART, MIN_FIXED_NONZERO, MIN_LOADED,
                                     MIN_LISTED, MIN_DIAGONALS, MIN_SNEAK_DIRECTIONS, MIN_SNEAK_DUMPS],
                           candidates=P4.LOCATION_CANDIDATES, safe=SAFE_FUNCTIONS, rules=RULES,
                           movement=movement_digest(),
                           routes=["probe Ask", "probe Inventory", "probe InventoryNear", "node dumps", "key holds"]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- part A

def check_inputs(inputs):
    """The private input's shape and the facts the predictions rest on; raises ValueError."""
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in P4.PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf5.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("cf5.json: the records named are in the first master")
    if not P4.EDID.fullmatch(inputs.get("health", "")):
        raise ValueError("cf5.json: health names the health actor value for the console")
    P4._ident(inputs.get("root_location"), "root_location")
    tour = inputs.get("tour", [])
    if len(tour) < MIN_PLACES:
        raise ValueError(f"cf5.json: at least {MIN_PLACES} cells in the tour")
    roles = set()
    for n, t in enumerate(tour):
        role = t.get("role", "")
        if not P4.ROLE.fullmatch(role) or role in roles or not P4.EDID.fullmatch(t.get("coc", "")) or t.get("why") not in WHY:
            raise ValueError("cf5.json: each tour cell has its own role, a coc name and a reason")
        roles.add(role)
        P4._ident(t.get("cell"), role + " cell")
        chain = t.get("chain")
        if not isinstance(chain, list) or any(type(x) is not int or not 0 < x <= 0xFFFFFF for x in chain):
            raise ValueError(f"cf5.json: {role}: the location chain is a list of IDs (own first)")
        if (t.get("location") is None) != (not chain) or (chain and chain[0] != t["location"]):
            raise ValueError(f"cf5.json: {role}: the chain starts at the cell's own location")
        f = t.get("features", {})
        if set(f) != {"xlcn", "lcsr", "depth", "parent_radius"} or f["depth"] != len(chain) or f["xlcn"] != bool(chain):
            raise ValueError(f"cf5.json: {role}: features xlcn, lcsr, depth, parent_radius as the chain gives them")
        # What the cell was chosen to tell apart must hold of its features.
        if t["why"] == "radius" and not (len(chain) > 1 and f["parent_radius"]):
            raise ValueError(f"cf5.json: {role}: a radius cell's location has a parent with a world location radius")
        if t["why"] == "lcsr" and not (len(chain) > 1 and not f["lcsr"] and not f["parent_radius"]):
            raise ValueError(f"cf5.json: {role}: an lcsr cell's location has a parent, no LCSR and no parent radius")
        if t["why"] == "none" and (chain or n == 0 or not tour[n - 1].get("chain")):
            raise ValueError(f"cf5.json: {role}: a cell without a location follows one that has one")
        for k in ("flagged", "controls"):
            if t.get(k):
                raise ValueError("cf5.json: CF5 reads no actor")
    if not any(t["why"] == "radius" for t in tour):
        raise ValueError("cf5.json: the tour holds a radius cell")
    cs = inputs.get("containers", [])
    seen = set()
    for c in cs:
        role = c.get("role", "")
        if not P4.ROLE.fullmatch(role) or role in seen or role[0] not in GROUPS:
            raise ValueError("cf5.json: each container has its own role, u, v or l first")
        seen.add(role)
        P4._ident(c.get("base"), role + " base")
        P4._ident(c.get("ref"), role + " reference")
        if type(c.get("vendor")) is not bool or c["vendor"] != (role[0] == "v"):
            raise ValueError(f"cf5.json: {role}: vendor chests are the v group")
        if c.get("loaded"):
            if role[0] != "l" or c.get("cell") not in roles:
                raise ValueError(f"cf5.json: {role}: a loaded container names its tour cell")
            if not (isinstance(c.get("pos"), list) and len(c["pos"]) == 3 and all(type(v) is int for v in c["pos"])):
                raise ValueError(f"cf5.json: {role}: a loaded container needs a whole position")
        elif role[0] == "l" or c.get("cell") is not None or not c.get("persistent"):
            raise ValueError(f"cf5.json: {role}: a container read where it stands is persistent and in no toured cell")
        if type(c.get("list_units")) is not int or type(c.get("list_entries")) is not int or not (
                1 <= c["list_entries"] <= c["list_units"]):
            raise ValueError(f"cf5.json: {role}: its record holds leveled lists (entries and units)")
        for e in c.get("fixed", []):
            if type(e.get("id")) is not int or type(e.get("count")) is not int or e["count"] < 1 or not P4._number(
                    e.get("weight")) or type(e.get("value")) is not int or e["weight"] < 0 or type(e.get("zero")) is not bool:
                raise ValueError(f"cf5.json: {role}: a fixed entry has an ID, a count, a weight, a value, a zero class")
        lv = c.get("leaves")
        if not isinstance(lv, dict) or not lv or any(
                not k.isdigit() or not (isinstance(x, list) and len(x) == 3 and P4._number(x[0]) and type(x[1]) is int
                                        and type(x[2]) is bool) for k, x in lv.items()):
            raise ValueError(f"cf5.json: {role}: the items its lists can give, with weight, value and zero class")
    count = lambda g: sum(1 for c in cs if c["role"][0] == g)
    if count("u") < MIN_PLAIN or count("v") < MIN_VENDOR or count("l") < MIN_LOADED:
        raise ValueError("cf5.json: enough containers of each group")
    standing = [c for c in cs if not c["loaded"]]
    if sum(c["list_units"] != c["list_entries"] for c in standing) < MIN_UNITS_APART or sum(
            fixed_nonzero(c) for c in standing) < MIN_FIXED_NONZERO:
        raise ValueError("cf5.json: enough containers whose units differ from entries, and with a fixed part above 0")
    return inputs


def fixed_nonzero(c):
    """True when the record's fixed entries outside the zero class weigh and are worth more than 0."""
    w, v = P4.fixed_sums(c, skip_zero=True)
    return w > 0 and v > 0


def predicted_units_off(c):
    """(weight, value) the rule `inventory_unopened_container_units_off_cf4_v1` gives a container read where it
    stands: the fixed sums (the zero class weighed 0) less the list units, nothing listed."""
    w, v = P4.fixed_sums(c, skip_zero=True)
    _, v_all = P4.fixed_sums(c)
    return round(w - c["list_units"], 6), v_all - c["list_units"]


class _Builder(P4._Builder):
    def container(self, c):
        i = self.inputs
        w, v = P4.fixed_sums(c)
        wz, _ = P4.fixed_sums(c, skip_zero=True)
        pw, pv = predicted_units_off(c)
        meaning = dict(question="container", container=c["role"], group=c["role"][0], loaded=bool(c["loaded"]),
                       cell=c.get("cell"), expect_ref=P4.load_order_id(i, i["plugin"], c["ref"]), w_fixed=round(w, 6),
                       w_fixed_nonzero=round(wz, 6), v_fixed=v, units=c["list_units"], entries=c["list_entries"],
                       rule=RULES["loaded" if c["loaded"] else "unloaded"])
        if not c["loaded"]:
            meaning.update(predicted_weight=pw, predicted_value=pv)
            self.call("Inventory", [i["plugin"], c["ref"]], **meaning)
        else:
            self.call("InventoryNear", [i["plugin"], c["base"]] + list(c["pos"]), **meaning)
        self.flush(WAIT_PER_READ)


def part_a(b):
    i = b.inputs
    for g in ("u", "v"):
        for c in i["containers"]:
            if c["role"][0] == g:
                b.container(c)
    b.console(f"player.setav {i['health']} {CELL_HEALTH}", f"player.restoreav {i['health']} 1000000")
    previous = 0
    prev_role = None
    for t in i["tour"]:
        b.console(f"coc {t['coc']}", wait=WAIT_AFTER_LOAD)
        loc = t["chain"][0] if t["chain"] else i["root_location"]
        chain = [P4.load_order_id(i, i["plugin"], x) for x in t["chain"]]
        tt = dict(t, chain=chain)
        b.call("Ask", ["player", i["plugin"], 0, "cell", t["cell"]], question="cell", cell=t["role"],
               expect_cell=P4.load_order_id(i, i["plugin"], t["cell"]))
        b.call("Ask", ["player", i["plugin"], 0, "location", loc], question="location", cell=t["role"],
               previous_cell=prev_role, chain=chain, features=t["features"], why=t["why"], rule=RULES["location"],
               predicted={k: P4.predicted_location(k, tt, previous) for k in P4.LOCATION_CANDIDATES})
        b.flush()
        for c in i["containers"]:
            if c["loaded"] and c["cell"] == t["role"]:
                b.container(c)
        # The table's previous location is the one radius_parent predicts at the cell before; the analysis uses the
        # location read there (tools/analyze_cf5.py).
        previous = P4.predicted_location("radius_parent", tt, previous)
        prev_role = t["role"]


def safety(step_list, inputs=None):
    """CF4's safety check (tools/cf4_design.py), narrowed: only the probe functions on SAFE_FUNCTIONS and no script
    attached to the player. Empty when the steps cannot harm the player or the save."""
    out = list(P4.safety(step_list, inputs))
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            m = P4.PROBE_CALL.fullmatch(low)
            if m and m.group(1) not in SAFE_FUNCTIONS:
                out.append(f"step {n}: probe function {m.group(1)} is not on CF5's list")
            if low.startswith("player.aps"):
                out.append(f"step {n}: CF5 attaches no script")
    return out


# ---------------------------------------------------------------------------------------------------- part B

def _pairs(gait, key, holds, block):
    out = []
    for i, seconds in enumerate(holds):
        bearing = OUT_BEARINGS[i % 2]
        for leg, b in (("out", bearing), ("back", (bearing + 180) % 360)):
            out.append(dict(block=block, gait=gait, keys_name=key, keys=KEYS[key], seconds=seconds, leg=leg,
                            bearing_deg=b, heading_deg=(b - OFFSET[key]) % 360))
    return out


def make_design():
    """Part B's fixed design, in CF3's shape (tools/analyze_cf3.py reads its segments)."""
    blocks = []
    for gait in ("run", "walk"):
        segs = []
        for key in DIAGONALS:
            segs += _pairs(gait, key, HOLDS["diagonal_" + gait], "diagonal_" + gait)
        blocks.append(dict(name="diagonal_" + gait, sneak=False, segments=segs))
    for gait in ("run", "walk"):
        segs = []
        for key in DIRECTIONS:
            segs += _pairs(gait, key, HOLDS["sneak_" + gait], "sneak_" + gait)
        blocks.append(dict(name="sneak_" + gait, sneak=True, segments=segs))
    n = 0
    for b in blocks:
        for s in b["segments"]:
            s["id"] = f"s{n:03d}"
            n += 1
    design = dict(experiment="CF5", part="B", version=VERSION, player_form_id=PLAYER, blocks=blocks, keys=KEYS,
                  offsets=OFFSET, before_ms=BEFORE_MS, after_ms=AFTER_MS, rest_ms=REST_MS, tap=TAP,
                  rest_headings=REST_HEADINGS, predicted=PREDICTED, tolerance=TOLERANCE, min_diagonals=MIN_DIAGONALS,
                  min_sneak_directions=MIN_SNEAK_DIRECTIONS, min_sneak_dumps=MIN_SNEAK_DUMPS,
                  sneak_dumps=list(SNEAK_DUMPS), walk_taken=WALK_TAKEN, sneak_walk_taken=SNEAK_WALK_TAKEN,
                  sneak_taken_eye=SNEAK_TAKEN_EYE, rules=dict(diagonal=RULES["diagonal"], sneak=RULES["sneak"]),
                  toggle=dict(key=CAPS_LOCK, **TAP), sneak_key=LEFT_CTRL,
                  position_source="third_person root world translation of the player (node dumps)")
    design["sha256"] = M.design_digest(design)
    return design


def speed_tolerance_simulation(trials=2000, seed=1, frame=0.033, hitch=0.01, truth=1.0):
    """CF3's tolerance argument (cf3_design.speed_tolerance_simulation) for CF5's blocks, in plain Python: each hold's
    effective length is off by the frame phase at each end and now and then by a hitch; each key set is fitted as the
    analysis does and the per-key-set and pooled errors compared with CF3's tolerances. `truth` scales the game's true
    speed against the prediction. Returns, per block, the share of runs refuted and the share inconclusive."""
    import random
    rng = random.Random(seed)
    out = {}
    blocks = dict(diagonal_run=("run", DIAGONALS, MIN_DIAGONALS, -38.3),
                  diagonal_walk=("walk", DIAGONALS, MIN_DIAGONALS, -2.0),
                  sneak_run=("sneak_run", DIRECTIONS, MIN_SNEAK_DIRECTIONS, -7.2),
                  sneak_walk=("sneak_walk", DIRECTIONS, MIN_SNEAK_DIRECTIONS, -0.6))
    for name, (pred, keys, minimum, intercept) in blocks.items():
        v = PREDICTED[pred]
        x = [h for h in HOLDS[name] for _ in (0, 1)]
        refuted = inconclusive = 0
        for _ in range(trials):
            xs, ys, fits = [], [], []
            for _k in keys:
                y = []
                for h in x:
                    e = rng.uniform(0, frame) - rng.uniform(0, frame)
                    if rng.random() < hitch:
                        e += rng.uniform(-0.15, 0.15)
                    y.append(v * truth * (h + e) + intercept)
                b, _ = M.least_squares([[1.0, h] for h in x], y)
                if all(abs(t - b[0] - b[1] * h) <= max(0.03 * t, 10.0) for h, t in zip(x, y)):
                    xs.append(x); ys.append(y); fits.append(b[1])
            if len(fits) < minimum:
                inconclusive += 1
                continue
            pooled = M.pooled_slope(xs, ys)
            if any(abs(f / v - 1) > TOLERANCE["per_keys"] for f in fits) or abs(pooled / v - 1) > TOLERANCE["pooled"]:
                refuted += 1
        out[name] = dict(refuted=refuted / trials, inconclusive=inconclusive / trials)
    return out


def movement_digest():
    return make_design()["sha256"]


def movement_steps(design):
    """Harness steps of part B (CF3's format): node dumps with the console open, holds and taps with it closed."""
    player = design["player_form_id"]
    out = []

    def scene(name, kind="nodes", commands=("ospnodes",)):
        out.append(dict(scene=name, kind=kind, form_id=player, commands=list(commands)))

    def rest(name):
        out.append(dict(commands=[f"player.setangle z {design['rest_headings'][name]}"]))
        out.append(dict(wait_ms=design["rest_ms"]))
        scene(name, "scene")

    def tap(key, name):
        t = design["tap"]
        out.append(dict(hold=[key], seconds=t["press_s"], name=name, before_ms=t["before_ms"], after_ms=t["after_ms"]))

    def block(b):
        for s in b["segments"]:
            scene(s["id"] + "_before", "nodes", (f"player.setangle z {s['heading_deg']}", "ospnodes"))
            out.append(dict(hold=list(s["keys"]), seconds=s["seconds"], name=s["id"], before_ms=design["before_ms"],
                            after_ms=design["after_ms"]))
        scene(b["name"] + "_end")

    blocks = {b["name"]: b for b in design["blocks"]}
    rest("rest_start")
    block(blocks["diagonal_run"])
    rest("rest_a")
    tap(design["toggle"]["key"], "caps_on")
    block(blocks["diagonal_walk"])
    tap(design["toggle"]["key"], "caps_off")
    rest("rest_b")
    tap(design["sneak_key"], "sneak_on")
    rest("sneak_a")
    block(blocks["sneak_run"])
    rest("sneak_b")
    tap(design["toggle"]["key"], "sneak_caps_on")
    block(blocks["sneak_walk"])
    tap(design["toggle"]["key"], "sneak_caps_off")
    rest("sneak_c")
    tap(design["sneak_key"], "sneak_off")
    rest("rest_end")
    out.append(dict(quit=True))
    return out


# ---------------------------------------------------------------------------------------------------- both

def steps(part, inputs, log):
    """(steps, reads) of one part; part A refuses a design that safety() does not pass. Part B has no reads."""
    if part not in PARTS:
        raise ValueError("CF5 part is A or B")
    if part == "B":
        return movement_steps(make_design()), []
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {P4.WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("snapshot end")
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("CF5 design refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def describe(inputs):
    """Counts and expected minutes of each part for this input (no names)."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    design = make_design()
    sb = movement_steps(design)
    return dict(A=dict(reads=len(reads), minutes=math.ceil(P4.wait_seconds(st) / 60)),
                B=dict(segments=sum(len(b["segments"]) for b in design["blocks"]),
                       holds=sum("hold" in s for s in sb), minutes=math.ceil(M.expected_seconds(sb) / 60)))

