# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF2 (docs/cf2.md): confirmation batch 2. Three rules of the engine's registry written after looking at IT1's and
AM1's data (status `observed`) are set as predictions before this run, at points no earlier run read, with the probe
routes those experiments already used (no change to the probe or the plugin). The predictions are fixed in
docs/cf2-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF2 plan when either file differs. The records the design names
come from a private input under build/ (`cf2.json`), never from this file.

Two parts, each a separate run from the level-1 test save, never saved; the player is never moved:

- A (reads only): containers never opened, read once each: those of the save's own place that IT1 did not read,
  whose records hold only fixed entries (found by base and record position, the probe's `InventoryNear`, as IT1
  did), and persistent containers of the first master whose records hold leveled lists, read where they stand
  (the probe's `Inventory`, by reference ID; their place is not loaded). Each read gives the weight
  (GetInventoryWeight), the value (GetInventoryValue) and the script extender's listing.
- B (draws into an empty container placed disabled at the player, the probe's `Draws`, as AM1 did): weapons given
  directly, one unit and three units a gift, 200 gifts a case; use-all lists with a maximum count (LVLM) within the
  engine's first-gave scope, 200 draws a list.

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...), each with what was fixed before the run. `safety(steps)` returns every
reason the steps could harm the player (empty for a safe design); `steps` refuses a design it does not pass.
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
# docs/cf2-preregistration.md, fixed before the run sheet existed.
PREREGISTRATION = "docs/cf2-preregistration.md"
PREREGISTRATION_SHA256 = "ce599d4414729c5660432a14a0730c8c731e5c7fccd459aeb50f3b0c29387e51"
# The private input build/experiments/cf2.json, fixed with the pre-registration (it names its SHA-256).
INPUTS_SHA256 = "8d5f8bdb8b6ff07bab586f59e5a62098ec4a1427947642ba9f1a4e2e5ab7924b"
WAIT_AFTER_OPEN = 2000
WAIT_PER_READ = 6000        # one container read (a long listing takes a few seconds), alone in its batch
WAIT_AT_END = 10000
MS_PER_DRAW = 250           # AM1's: a Draws call waits 250 ms a draw plus the margin
DRAW_MARGIN_MS = 6000
DRAWS = 200                 # a weapon case and a list case of part B
MIN_VALID = 30              # analysis: a case with fewer valid draws is not judged (AM1's)
COUNTS = (1, 3)             # units given a gift, part B
MODELS_K = (0, 1, 2, 3, 4, 5, 6)   # k independent draws of the weapon's ammunition list
TIMES = (2, 3)              # one draw counted 2 or 3 times (a draw per call, scaled by the count)
LVLM_VARIANTS = ("ignored", "first", "pick_first", "cap_after", "first_gave", "first_passed")
ALTERNATIVES = ("ignored", "first", "pick_first", "cap_after")
# Part A's tolerance on a weight (a sum of single-precision weights); values are whole numbers and compared exactly.
WEIGHT_ABS = 0.01
WEIGHT_REL = 1e-5
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
SAFE_FUNCTIONS = ("open", "player", "mark", "inventory", "inventorynear", "draws")
RULES = {
    "sums": "inventory_unopened_container_sums_it1_v1",
    "direct": "inventory_weapon_ammo_direct_one_draw_am1_v1",
    "first_gave": "inventory_leveled_max_count_first_gave_am1_v1",
    "counts": "inventory_unopened_container_counts_v1",
}
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf2.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def load_order_id(inputs, plugin, ident):
    """The form ID the game writes for a record of `plugin` (its load-order index in the top byte)."""
    return (inputs["plugins"][plugin] << 24) | ident


def fixed_sums(inputs, c):
    """(weight, value) a container's record's fixed entries sum to: count times the record's weight and value (the
    rule's prediction; the engine's Inventories::carried_weight and held_value over the same entries)."""
    w = sum(e["count"] * e["weight"] for e in c["fixed"])
    v = sum(e["count"] * e["value"] for e in c["fixed"])
    return w, v


def check_inputs(inputs, part="A"):
    """The private input's shape and the facts the predictions rest on; raises ValueError."""
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf2.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    items, lists = inputs.get("items", {}), inputs.get("lists", {})
    for role, it in items.items():
        if not ROLE.fullmatch(role):
            raise ValueError("cf2.json: an item role is a short word")
        _ident(it.get("id"), role)
        if it.get("lnam") is not None and it["lnam"] not in lists:
            raise ValueError(f"cf2.json: {role}'s lnam names no list role")
    for role, lst in lists.items():
        if not ROLE.fullmatch(role) or role in items:
            raise ValueError("cf2.json: a list role is a short word, apart from the item roles")
        _ident(lst.get("id"), role)
        for e in lst.get("entries", []):
            if ("item" in e) == ("list" in e) or e.get("item", e.get("list")) not in (items if "item" in e else lists):
                raise ValueError(f"cf2.json: an entry of {role} names one item or one list role")
    if part == "A":
        return check_a(inputs)
    return check_b(inputs)


def _leaves(inputs, role, seen=None):
    seen = set() if seen is None else seen
    if role in seen:
        return []
    seen.add(role)
    out = []
    for e in inputs["lists"][role]["entries"]:
        out += [inputs["items"][e["item"]]] if "item" in e else _leaves(inputs, e["list"], seen)
    return out


def check_a(inputs):
    cs = inputs.get("containers", [])
    if len(cs) < 3:
        raise ValueError("cf2.json: at least three containers")
    roles = set()
    for c in cs:
        role = c.get("role", "")
        if not ROLE.fullmatch(role) or role in roles:
            raise ValueError("cf2.json: each container has its own role")
        roles.add(role)
        if c.get("plugin") not in inputs["plugins"]:
            raise ValueError(f"cf2.json: {role}'s plugin is in the load order")
        _ident(c.get("base"), role + " base")
        _ident(c.get("ref"), role + " reference")
        if c.get("route") == "near":
            if not (isinstance(c.get("pos"), list) and len(c["pos"]) == 3 and all(type(v) is int for v in c["pos"])):
                raise ValueError(f"cf2.json: {role} (found near its record position) needs a whole position")
            if c.get("lists"):
                raise ValueError(f"cf2.json: {role}: the save place's containers read are those with fixed entries only")
        elif c.get("route") == "ref":
            if c["plugin"] != "Fallout4.esm" or not c.get("persistent") or not c.get("lists"):
                raise ValueError(f"cf2.json: {role}: a container read by reference is a persistent one of the first "
                                 "master whose record holds leveled lists")
            for e in c["lists"]:
                if e.get("list") not in inputs.get("lists", {}) or type(e.get("count")) is not int or e["count"] < 1:
                    raise ValueError(f"cf2.json: {role}: a list entry names a list role and a count")
            for e in c["lists"]:
                for it in _leaves(inputs, e["list"]):
                    if not isinstance(it.get("weight"), (int, float)) or type(it.get("value")) is not int or it[
                            "value"] <= 0 or it["weight"] < 0:
                        raise ValueError(f"cf2.json: {role}: every item its lists can give has a weight and a value "
                                         "above 0")
            if not 0 <= c.get("p_lists_empty", -1) < 0.01:
                raise ValueError(f"cf2.json: {role}: its lists give nothing with probability under 0.01")
        else:
            raise ValueError(f"cf2.json: {role}'s route is near or ref")
        if not c.get("fixed") and not c.get("lists"):
            raise ValueError(f"cf2.json: {role} holds entries")
        for e in c.get("fixed", []):
            if type(e.get("id")) is not int or type(e.get("count")) is not int or e["count"] < 1 or not isinstance(
                    e.get("weight"), (int, float)) or type(e.get("value")) is not int or e["weight"] < 0:
                raise ValueError(f"cf2.json: {role}: a fixed entry has a load-order ID, a count, a weight and a value")
        w, v = fixed_sums(inputs, c)
        if abs(w - c.get("w_fixed", math.nan)) > 1e-6 * max(1.0, w) or v != c.get("v_fixed"):
            raise ValueError(f"cf2.json: {role}: the fixed sums stated are not the entries' sums")
    return inputs


def check_b(inputs):
    items, lists = inputs["items"], inputs["lists"]
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("cf2.json: part B's records and holder are in the first master")
    _ident(inputs.get("holder"), "holder")
    cases = inputs.get("ammo_cases", [])
    if not cases:
        raise ValueError("cf2.json: part B needs ammo cases")
    for c in cases:
        if not ROLE.fullmatch(c.get("role", "")) or c.get("count") not in COUNTS:
            raise ValueError("cf2.json: an ammo case has a role and a count of 1 or 3")
        w = items.get(c.get("weapon"), {})
        if w.get("type") != "WEAP" or not w.get("lnam") or w.get("templated") is not True:
            raise ValueError(f"cf2.json: {c['role']}: a weapon with an object template and an ammunition list")
        lst = lists[w["lnam"]]
        if lst["lvlf"] != 3 or lst.get("lvlm") or lst.get("lvlg") or lst.get("lvsg"):
            raise ValueError(f"cf2.json: {c['role']}: its ammunition list has flags 3, no maximum count, no global "
                             "(the scope AM1 measured)")
    for c in inputs.get("lvlm_cases", []):
        if not ROLE.fullmatch(c.get("role", "")) or c.get("list") not in lists:
            raise ValueError("cf2.json: an LVLM case names a list role")
        lst = lists[c["list"]]
        if not (lst["lvlf"] & 4 and lst.get("lvlm")) or c.get("scope") is not True:
            raise ValueError("cf2.json: an LVLM case is a use-all list with LVLM within the engine's first-gave scope")
    if len(inputs.get("lvlm_cases", [])) < 2:
        raise ValueError("cf2.json: at least two LVLM cases")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_OPEN, WAIT_PER_READ, WAIT_AT_END,
        MS_PER_DRAW, DRAW_MARGIN_MS], draws=DRAWS, min_valid=MIN_VALID, counts=COUNTS, models_k=MODELS_K,
        times=TIMES, lvlm_variants=LVLM_VARIANTS, alternatives=ALTERNATIVES, weight_tolerance=[WEIGHT_ABS, WEIGHT_REL],
        safe=SAFE_FUNCTIONS, rules=RULES, routes=["probe InventoryNear", "probe Inventory", "probe Draws"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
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


def part_a(b):
    i = b.inputs
    for c in i["containers"]:
        w, v = fixed_sums(i, c)
        meaning = dict(question="container", container=c["role"], route=c["route"], with_lists=bool(c.get("lists")),
                       expect_ref=load_order_id(i, c["plugin"], c["ref"]), w_fixed=round(w, 6), v_fixed=v,
                       rule=RULES["sums"])
        if c["route"] == "near":
            b.call("InventoryNear", [c["plugin"], c["base"]] + list(c["pos"]), **meaning)
        else:
            b.call("Inventory", [c["plugin"], c["ref"]], **meaning)
        b.flush(WAIT_PER_READ)


def part_b(b):
    i = b.inputs
    for c in i["ammo_cases"]:
        w = i["items"][c["weapon"]]
        b.call("Draws", [i["plugin"], i["holder"], w["id"], c["count"], DRAWS], question="ammo", case=c["role"],
               weapon=c["weapon"], count=c["count"], draws=DRAWS, expect=f"k={c['count']}", rule=RULES["direct"])
        b.flush(DRAWS * MS_PER_DRAW + DRAW_MARGIN_MS)
    for c in i["lvlm_cases"]:
        lst = i["lists"][c["list"]]
        b.call("Draws", [i["plugin"], i["holder"], lst["id"], 1, DRAWS], question="lvlm", case=c["role"],
               list=c["list"], draws=DRAWS, expect="first_gave", rule=RULES["first_gave"])
        b.flush(DRAWS * MS_PER_DRAW + DRAW_MARGIN_MS)


PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def safety(step_list):
    """Every reason the steps could harm or move the player; empty when none. Every console command is the plugin's
    snapshot (reads only) or a probe call of a function on SAFE_FUNCTIONS: reads of the player and of containers,
    and Draws, which places one container initially disabled at the player, gives into it and deletes it. Nothing
    sets an actor value, places an actor, moves the player, loads a place, fires or equips."""
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            if c == "ospsnap":
                continue
            m = PROBE_CALL.fullmatch(c.casefold())
            if not m:
                out.append(f"step {n}: a console command that is not a probe call: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE_FUNCTIONS:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF2 part is A or B")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b) if part == "A" else part_b(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st)
    if refused:
        raise ValueError("CF2 design refused by the safety check: " + "; ".join(refused))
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
