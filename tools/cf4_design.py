# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF4 (docs/cf4.md): confirmation batch 4. Two rules of the engine's registry written after looking at DM1's and
EF1's data (status `observed`) are set as predictions before this run, at points no earlier run read; and two first
measurements are made with their analysis and decision criteria fixed beforehand (their outcome is `observed` at
best). Everything goes through probe routes earlier experiments already used (no change to the probe, the hit
counter script or the plugin). The predictions and criteria are fixed in docs/cf4-preregistration.md, whose SHA-256
is pinned here (PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF4
plan when either file differs. The records the design names come from a private input under build/ (`cf4.json`),
never from this file.

Two parts, each a separate run from the level-1 test save, never saved:

- A (reads and the console's cell loads; DM1's tour): first, at the save's place, persistent containers of the first
  master whose records hold leveled lists and whose places the run never loads are read by reference ID (the probe's
  `Inventory`, CF2's route). Then the player's health is raised (DM1's cell tour) and the player is taken by the
  console to each of 17 interior cells in a fixed order, 30 s after each load: the player's parent cell and current
  location are read (the probe's `Ask`), then each placed actor the design lists (IsDead, IsDisabled, Is3DLoaded:
  `DeadRef`, DM1's route) and its current location, then up to two containers of the cell whose records hold leveled
  lists (found by base and record position: `InventoryNear`, IT1's and CF2's route), each alone in its batch.
- B (doses; EF1's route): at the save's place, EF1's hit counter script is attached to the player and given the odds
  actor values and the addiction count; then, for each of six addictive items over five odds values, the probe's
  `EfDose` three times: fresh (the cure before each of two doses), plain (two doses stacked) and fresh again (the cure
  from the stacked value, then one dose).

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...), each with what was fixed before the run. `safety(steps, inputs)` returns
every reason the steps could harm the player or the save (empty for a safe design); `steps` refuses a design it does
not pass.
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
# docs/cf4-preregistration.md, fixed before the run sheet existed.
PREREGISTRATION = "docs/cf4-preregistration.md"
PREREGISTRATION_SHA256 = "11ce2f20234541ea608f94fd1c80c37c6efd6ba3f68c68f297a23a68cfbb942f"
# The private input build/experiments/cf4.json, fixed with the pre-registration (it names its SHA-256).
INPUTS_SHA256 = "b20b49b1c09b6ffca1615a0c2f00a6047535c905507cf1768a420734052ea82f"
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 30000     # CF1's and DM1's wait after a cell load
WAIT_PER_READ = 6000        # one container read, alone in its batch (CF2's)
WAIT_AFTER_CONSOLE = 3000
WAIT_AT_END = 10000
CELL_HEALTH = 5000          # DM1's cell tour: the player's health raised before the loads (no god mode)
# EF1's EfDose timings (tools/ef1_design.py) and its slots of the hit counter's actor values.
DOSE_MS = 1700
FRESH_DOSE_MS = 2200
DOSE_MARGIN_MS = 10000
COUNT_SLOT = 9
ODDS_SLOTS = (12, 13, 14, 15, 16)
# Part B's calls for each item: (mode, N). Mode 1 fresh (the cure before each dose), mode 2 plain.
DOSE_CALLS = ((1, 2), (2, 2), (1, 1))
ODDS_CAP = 100.0            # a dose line is judged when the odds before it plus the magnitude stay at or under this
ODDS_TOL = 0.01
# Part A's tolerance on a weight (CF2's); values are whole numbers and compared exactly.
WEIGHT_ABS = 0.01
WEIGHT_REL = 1e-5
# Decision minimums (docs/cf4-preregistration.md).
MIN_FLAGGED = 6             # judged flagged actors (of 7)
MIN_ITEMS = 5               # judged items (of 6)
MIN_MAGNITUDES = 4          # distinct magnitudes among the judged items
MIN_STACKED_CURES = 2       # judged cures from a stacked value (at least two doses above the rest)
MIN_PLACES = 12             # judged cells (of 17) for the current-location readings
MIN_UNLOADED = 7            # judged containers read where they stand (of 10)
MIN_LOADED = 10             # judged containers of the toured cells (of 15)
WHY = ("dead", "place", "control", "replication")
LOCATION_CANDIDATES = ("own", "own_or_previous", "lcsr_or_parent", "radius_parent")
LOCATION_OUTCOMES = ("own", "parent", "grandparent", "higher", "none", "previous", "other")
CONTAINER_READINGS = ("fixed_sums", "units_off", "entries_off", "listing_sums", "listing_sums_zero")
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
SAFE_FUNCTIONS = ("open", "player", "mark", "ask", "deadref", "inventory", "inventorynear", "hitsarm", "hitsav",
                  "efdose")
SAFE_ASK = ("cell", "location")
RULES = {
    "dead": "damage_dead_at_start_flag_dm1_v1",
    "alive": "damage_alive_at_start_v1",
    "odds": "effect_addiction_odds_ef1_v1",
    "location": "world_location_native_v1",
    "sums": "inventory_unopened_container_sums_it1_v1",
    "counts": "inventory_unopened_container_counts_v1",
}
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf4.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def load_order_id(inputs, plugin, ident):
    """The form ID the game writes for a record of `plugin` (its load-order index in the top byte)."""
    return (inputs["plugins"][plugin] << 24) | ident


def fixed_sums(c, skip_zero=False):
    """(weight, value) of a container's record's fixed entries: count times the record's weight and value; with
    skip_zero the weight leaves out the zero class (ammunition and one consumable a default object names: CF2's finding)."""
    w = sum(e["count"] * e["weight"] for e in c["fixed"] if not (skip_zero and e["zero"]))
    v = sum(e["count"] * e["value"] for e in c["fixed"])
    return w, v


def predicted_location(cand, cell, previous):
    """The current location (a load-order ID, 0 for none) candidate `cand` gives for a toured cell; `previous` the
    one read at the cell before."""
    chain, f = cell["chain"], cell["features"]
    own = chain[0] if chain else 0
    parent = chain[1] if len(chain) > 1 else None
    if cand == "own":
        return own
    if cand == "own_or_previous":
        return own if own else previous
    if cand == "lcsr_or_parent":
        return parent if own and parent is not None and not f["lcsr"] else own
    if cand == "radius_parent":
        return parent if own and parent is not None and f["parent_radius"] else own
    raise ValueError(cand)


def location_outcome(read, cell, previous):
    chain = cell["chain"]
    if read == 0:
        return "none"
    for n, name in enumerate(("own", "parent", "grandparent")):
        if len(chain) > n and read == chain[n]:
            return name
    if read in chain:
        return "higher"
    if previous and read == previous:
        return "previous"
    return "other"


def check_inputs(inputs, part="A"):
    """The private input's shape and the facts the predictions rest on; raises ValueError."""
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf4.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("cf4.json: the records named are in the first master")
    return check_a(inputs) if part == "A" else check_b(inputs)


def check_a(inputs):
    if not EDID.fullmatch(inputs.get("health", "")):
        raise ValueError("cf4.json: health names the health actor value for the console")
    _ident(inputs.get("root_location"), "root_location")
    tour = inputs.get("tour", [])
    if len(tour) < MIN_PLACES:
        raise ValueError(f"cf4.json: at least {MIN_PLACES} cells in the tour")
    roles, actors = set(), set()
    for n, t in enumerate(tour):
        role = t.get("role", "")
        if not ROLE.fullmatch(role) or role in roles or not EDID.fullmatch(t.get("coc", "")) or t.get("why") not in WHY:
            raise ValueError("cf4.json: each tour cell has its own role, a coc name and a reason")
        roles.add(role)
        _ident(t.get("cell"), role + " cell")
        chain = t.get("chain")
        if not isinstance(chain, list) or any(type(x) is not int or not 0 < x <= 0xFFFFFF for x in chain):
            raise ValueError(f"cf4.json: {role}: the location chain is a list of IDs (own first)")
        if (t.get("location") is None) != (not chain) or (chain and chain[0] != t["location"]):
            raise ValueError(f"cf4.json: {role}: the chain starts at the cell's own location")
        f = t.get("features", {})
        if set(f) != {"xlcn", "lcsr", "depth", "parent_radius"} or f["depth"] != len(chain) or f["xlcn"] != bool(chain):
            raise ValueError(f"cf4.json: {role}: features xlcn, lcsr, depth, parent_radius as the chain gives them")
        if not chain and n > 0 and not tour[n - 1].get("chain"):
            raise ValueError(f"cf4.json: {role}: a cell without a location follows one that has one")
        for k in ("flagged", "controls"):
            for a in t.get(k, []):
                _ident(a, role + " actor")
                if a in actors:
                    raise ValueError("cf4.json: an actor is listed once")
                actors.add(a)
        if t["why"] == "dead" and not t.get("flagged"):
            raise ValueError(f"cf4.json: {role}: a dead cell lists flagged actors")
    if not tour[0].get("chain"):
        raise ValueError("cf4.json: the first cell of the tour has a location")
    if sum(len(t.get("flagged", [])) for t in tour) < MIN_FLAGGED:
        raise ValueError(f"cf4.json: at least {MIN_FLAGGED} flagged actors")
    cs = inputs.get("containers", [])
    seen = set()
    for c in cs:
        role = c.get("role", "")
        if not ROLE.fullmatch(role) or role in seen:
            raise ValueError("cf4.json: each container has its own role")
        seen.add(role)
        _ident(c.get("base"), role + " base")
        _ident(c.get("ref"), role + " reference")
        if c.get("loaded"):
            if c.get("cell") not in roles:
                raise ValueError(f"cf4.json: {role}: a loaded container names its tour cell")
            if not (isinstance(c.get("pos"), list) and len(c["pos"]) == 3 and all(type(v) is int for v in c["pos"])):
                raise ValueError(f"cf4.json: {role}: a loaded container needs a whole position")
        elif c.get("cell") is not None or not c.get("persistent"):
            raise ValueError(f"cf4.json: {role}: a container read where it stands is persistent and in no toured cell")
        if type(c.get("list_units")) is not int or type(c.get("list_entries")) is not int or not (
                1 <= c["list_entries"] <= c["list_units"]):
            raise ValueError(f"cf4.json: {role}: its record holds leveled lists (entries and units)")
        for e in c.get("fixed", []):
            if type(e.get("id")) is not int or type(e.get("count")) is not int or e["count"] < 1 or not _number(
                    e.get("weight")) or type(e.get("value")) is not int or e["weight"] < 0 or type(e.get("zero")) is not bool:
                raise ValueError(f"cf4.json: {role}: a fixed entry has an ID, a count, a weight, a value, a zero class")
        lv = c.get("leaves")
        if not isinstance(lv, dict) or not lv or any(
                not k.isdigit() or not (isinstance(x, list) and len(x) == 3 and _number(x[0]) and type(x[1]) is int
                                        and type(x[2]) is bool) for k, x in lv.items()):
            raise ValueError(f"cf4.json: {role}: the items its lists can give, with weight, value and zero class")
    if sum(1 for c in cs if not c.get("loaded")) < MIN_UNLOADED or sum(1 for c in cs if c.get("loaded")) < MIN_LOADED:
        raise ValueError("cf4.json: enough containers of each group")
    return inputs


def check_b(inputs):
    odds = inputs.get("odds", {})
    if not odds or len(odds) > len(ODDS_SLOTS) or any(not ROLE.fullmatch(k) for k in odds):
        raise ValueError(f"cf4.json: one to {len(ODDS_SLOTS)} odds actor values")
    for k, o in odds.items():
        _ident(o.get("id"), k)
    _ident(inputs.get("count_av"), "count_av")
    doses = inputs.get("doses", [])
    if len(doses) < MIN_ITEMS:
        raise ValueError(f"cf4.json: at least {MIN_ITEMS} dose items")
    for d in doses:
        if not ROLE.fullmatch(d.get("role", "")) or d.get("odds") not in odds:
            raise ValueError("cf4.json: a dose item has a role and names an odds role")
        for k in ("item", "spell", "cure"):
            _ident(d.get(k), d["role"] + " " + k)
        if not _number(d.get("magnitude")) or d["magnitude"] <= 0 or not _number(d.get("cure_magnitude")):
            raise ValueError(f"cf4.json: {d['role']}: a magnitude above 0 and the cure's")
        if d["cure_magnitude"] < 4 * d["magnitude"]:
            raise ValueError(f"cf4.json: {d['role']}: the cure's magnitude covers the most a case stacks")
    if len({d["magnitude"] for d in doses}) < MIN_MAGNITUDES:
        raise ValueError(f"cf4.json: at least {MIN_MAGNITUDES} distinct magnitudes")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_PER_READ,
        WAIT_AFTER_CONSOLE, WAIT_AT_END, DOSE_MS, FRESH_DOSE_MS, DOSE_MARGIN_MS], cell_health=CELL_HEALTH,
        slots=[COUNT_SLOT, list(ODDS_SLOTS)], dose_calls=DOSE_CALLS, odds_cap=ODDS_CAP, odds_tol=ODDS_TOL,
        weight_tolerance=[WEIGHT_ABS, WEIGHT_REL], minimums=[MIN_FLAGGED, MIN_ITEMS, MIN_MAGNITUDES, MIN_STACKED_CURES,
        MIN_PLACES, MIN_UNLOADED, MIN_LOADED], candidates=LOCATION_CANDIDATES, outcomes=LOCATION_OUTCOMES,
        readings=CONTAINER_READINGS, safe=SAFE_FUNCTIONS, safe_ask=SAFE_ASK, rules=RULES,
        routes=["probe Ask", "probe DeadRef", "probe Inventory", "probe InventoryNear", "probe EfDose"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log, self.plugin = inputs, log, inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0

    def call(self, function, arguments, **meaning):
        tag = f"k{len(self.reads)}"
        self.text.append(probe_command(function, self.log, tag, arguments))
        self.reads.append(dict(tag=tag, function=function, **meaning))
        self.pending += 1
        return tag

    def wait(self, milliseconds):
        while milliseconds > 0:
            self.text.append(f"wait {min(60000, milliseconds)}")
            milliseconds -= 60000

    def flush(self, wait=None):
        if not self.pending:
            return
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else probe_wait(self.pending + 1))
        self.pending = 0

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def container(self, c):
        i = self.inputs
        w, v = fixed_sums(c)
        wz, _ = fixed_sums(c, skip_zero=True)
        meaning = dict(question="container", container=c["role"], loaded=bool(c["loaded"]), cell=c.get("cell"),
                       expect_ref=load_order_id(i, i["plugin"], c["ref"]), w_fixed=round(w, 6),
                       w_fixed_nonzero=round(wz, 6), v_fixed=v, units=c["list_units"], entries=c["list_entries"],
                       rule=RULES["sums"])
        if c["loaded"]:
            self.call("InventoryNear", [i["plugin"], c["base"]] + list(c["pos"]), **meaning)
        else:
            self.call("Inventory", [i["plugin"], c["ref"]], **meaning)
        self.flush(WAIT_PER_READ)


def part_a(b):
    i = b.inputs
    for c in i["containers"]:
        if not c["loaded"]:
            b.container(c)
    b.console(f"player.setav {i['health']} {CELL_HEALTH}", f"player.restoreav {i['health']} 1000000")
    prev_role = None
    for t in i["tour"]:
        b.console(f"coc {t['coc']}", wait=WAIT_AFTER_LOAD)
        loc = t["chain"][0] if t["chain"] else i["root_location"]
        b.call("Ask", ["player", i["plugin"], 0, "cell", t["cell"]], question="cell", cell=t["role"],
               expect_cell=load_order_id(i, i["plugin"], t["cell"]))
        b.call("Ask", ["player", i["plugin"], 0, "location", loc], question="location", cell=t["role"],
               previous_cell=prev_role, chain=[load_order_id(i, i["plugin"], x) for x in t["chain"]],
               features=t["features"], why=t["why"], rule=RULES["location"])
        b.flush()
        for k, rule, expect in (("flagged", RULES["dead"], 1), ("controls", RULES["alive"], 0)):
            for a in t[k]:
                b.call("DeadRef", [i["plugin"], a], question="dead", cell=t["role"], actor_class=k,
                       expect_ref=load_order_id(i, i["plugin"], a), expect_dead=expect, rule=rule)
                b.call("Ask", ["ref", i["plugin"], a, "location", loc], question="actor_location", cell=t["role"],
                       actor_class=k)
        b.flush()
        for c in i["containers"]:
            if c["loaded"] and c["cell"] == t["role"]:
                b.container(c)
        prev_role = t["role"]


def plan_word(mode, n, odds_slot):
    """EfDose's plan: MODE + 10 * N + 100000 * ODDS + 10000000 * COUNT (papyrus/osp_probe.psc)."""
    return mode + 10 * n + 100000 * odds_slot + 10000000 * COUNT_SLOT


def part_b(b):
    i = b.inputs
    slots = {k: ODDS_SLOTS[n] for n, k in enumerate(sorted(i["odds"]))}
    b.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
    b.call("HitsArm", [], question="arm")
    b.flush()  # the instance is started before any actor value is put in it (EF1's order)
    for k, slot in slots.items():
        b.call("HitsAv", [slot, i["plugin"], i["odds"][k]["id"]], question="av", av=k)
    b.call("HitsAv", [COUNT_SLOT, i["plugin"], i["count_av"]], question="av", av="count")
    b.flush()
    for d in i["doses"]:
        for n_call, (mode, n) in enumerate(DOSE_CALLS):
            b.call("EfDose", [i["plugin"], d["item"], d["cure"], d["spell"], 0, plan_word(mode, n, slots[d["odds"]])],
                   question="dose", item=d["role"], odds=d["odds"], magnitude=d["magnitude"], call=n_call, mode=mode,
                   n=n, rule=RULES["odds"])
            b.flush(n * (FRESH_DOSE_MS if mode == 1 else DOSE_MS) + DOSE_MARGIN_MS)


PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def safety(step_list, inputs=None):
    """Every reason the steps could harm the player or the save; empty when none. Every console command is the
    plugin's snapshot (reads only), a probe call of a function on SAFE_FUNCTIONS (Ask only for a cell or a location),
    a load of a cell the private input lists (part A), the player's health raised to CELL_HEALTH and restored (part
    A, DM1's), or the hit counter attached to the player (part B, EF1's). Nothing places or kills an actor, saves,
    fires or equips a weapon."""
    cocs = {t["coc"].casefold() for t in (inputs or {}).get("tour", [])}
    health = (inputs or {}).get("health", "").casefold()
    allowed = {"ospsnap", "qqq", "player.aps osp_hits"}
    if health:
        allowed |= {f"player.setav {health} {CELL_HEALTH}", f"player.restoreav {health} 1000000"}
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            if low.startswith("coc "):
                if low[4:] not in cocs:
                    out.append(f"step {n}: a cell load the input does not list")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE_FUNCTIONS:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and not any(f'"{w}"' in m.group(2) for w in SAFE_ASK):
                out.append(f"step {n}: an Ask that is not a cell or location read")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF4 part is A or B")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b) if part == "A" else part_b(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("snapshot end")
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("CF4 design refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60))
    return out
