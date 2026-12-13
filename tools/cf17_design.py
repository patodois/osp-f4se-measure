# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF17 (docs/cf17.md): confirmation batch 17, quest aliases read at the level-1 save at new points, then the start
state block SAS. One part (A), one launch from the level-1 save, never saved. The predictions and criteria are fixed in
docs/cf17-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF17 plan when either differs. Records come from a private input under
build/ (`cf17.json`), never from this file. Nothing new in the plugin or the probe (revision 1 reads only).

Part A, in order, at the save's place (the player not moved):
- the one-row location aliases (AliasRef), each read in one block with RefInfo of the reference the engine predicts
  (reported: whether it is there, enabled and loaded); the harness stops the run when the first block's lines are
  missing (assert_answered);
- the control: CF15's empty one-row alias read as a reference alias and as a collection alias, with RefInfo of its
  predicted reference (reported, never judged);
- the created aliases read at the start;
- the collection aliases filled from a forced location by a ref type of which the location has no row
  (AliasCollection);
- the created aliases read again;
- SAS, alive at the start: DeadRef of placed persistent actors of the first master.
Then the console raises the player's health, loads the input's cell, the platform's wait and the plugin's snapshot
(the harness's post-load gate), the player's reference (the harness stops the run when it did not move,
assert_moved), and SAS's persistent references (RefInfo), then the player's reference again.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 1
PARTS = ("A",)
PREREGISTRATION = "docs/cf17-preregistration.md"
PREREGISTRATION_SHA256 = "311b008dc6439de108c1874b8a98fbf926ae64e7b4384aa2bda47e95bf7b4198"
INPUTS_SHA256 = "d5725d0048f6790cb4c40843d02e159db5630bc8b17540b6c6befdaa3cd99181"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8                    # EX1's: probe calls in one block
WAIT_PER_CALL = 2500         # EX1's: the slowest probe call seen on the benches, per call of a block
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # EX1's Windows wait after a cell load (design 8, LOAD_WAITS)
WAIT_AT_END = 10000
EARLY_TIMEOUT_MS = 60000     # EX1's: how long an early check waits for the probe's lines
BATCH_COST_S = 8             # the console's cost per batch on the Windows bench
LAUNCH_S = 300               # start, save load with its post-load gate, and quit
PLAYER_REF = 0x14            # the player's reference (Fallout4.esm)
CREATED_INDEX = 0xFF         # load-order byte of a reference the game creates at run time
CELL_HEALTH = 5000           # DM1's: the player's health raised before the load (no god mode)
SQUARE = 4096                # units of a grid square
WINDOW = 2                   # the load window's half width (uGridsToLoad=5)
MOVED_MIN = 2048             # EX1 design 11: units the player's read must move after the load, or the run stops
MIN = dict(location=20, created=6, created_base=12, created_base_leveled=3, collections=8, alive=40, persistent=20)
RULES = dict(location="quest_alias_location_ref_v1", created="quest_alias_created_reference_v1",
             created_base="quest_alias_created_reference_base_v1",
             collection="quest_collection_alias_location_placed_v1", alive="damage_alive_at_start_v1",
             persistent="world_persistent_refs_drawn_in_square_v1")
SAFE = ("open", "mark", "player", "aliasref", "aliascollection", "deadref", "refinfo")
SECTIONS = ("location", "control", "created", "collections")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_CONSOLE, WAIT_AFTER_LOAD, WAIT_AT_END, EARLY_TIMEOUT_MS], player_ref=PLAYER_REF,
        created_index=CREATED_INDEX, health=CELL_HEALTH, square=SQUARE, window=WINDOW, moved=MOVED_MIN, minimums=MIN,
        rules=RULES, safe=SAFE, sections=SECTIONS,
        route="level-1 save, AliasRef, AliasCollection, RefInfo, DeadRef; then one cell load, RefInfo; never saved"),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf17.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _alias(value, what):
    if type(value) is not int or not 0 <= value <= 0xFFFF:
        raise ValueError(f"cf17.json: {what} needs an alias ID (0 to 0xFFFF)")


def _key(inputs, k, what):
    if not (isinstance(k, list) and len(k) == 2 and k[0] in inputs["plugins"]):
        raise ValueError(f"cf17.json: {what}: a record as [plugin, ID] of the load order")
    _ident(k[1], what)


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def form_of(inputs, k):
    """The load-order form ID of a [plugin, ID] record."""
    return load_order_id(inputs, k[0], k[1])


def _square(v, what):
    if not (isinstance(v, list) and len(v) == 2 and all(type(x) is int and -128 <= x < 128 for x in v)):
        raise ValueError(f"cf17.json: {what}: a grid square as [x, y]")


def check_inputs(inputs, part="A"):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf17.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    s = inputs.get("save")
    if not isinstance(s, dict) or set(s) != set(SECTIONS):
        raise ValueError("cf17.json: save holds the sections " + ", ".join(SECTIONS))
    roles = []
    for name in SECTIONS:
        for r in s[name]:
            roles.append(r.get("role"))
            if r.get("plugin") not in order:
                raise ValueError(f"cf17.json: {name}: a quest of the load order")
            _ident(r.get("quest"), name); _alias(r.get("alias"), name)
            if name in ("location", "control"):
                _key(inputs, r.get("predict"), f"{name} {r.get('role')}")
            elif name == "created":
                _key(inputs, r.get("object"), f"created {r.get('role')}")
                if type(r.get("leveled")) is not bool or (r["leveled"] and not r.get("gives")):
                    raise ValueError(f"cf17.json: created {r.get('role')}: leveled, and for a list the records it gives")
                for k in r.get("gives") or []:
                    _key(inputs, k, f"created {r.get('role')} gives")
            else:
                for field in ("predict", "own_no_type", "child_type"):
                    if not isinstance(r.get(field), list):
                        raise ValueError(f"cf17.json: collections {r.get('role')}: {field} is a list")
                    for k in r[field]:
                        _key(inputs, k, f"collections {r.get('role')} {field}")
                if not r["predict"]:
                    raise ValueError(f"cf17.json: collections {r.get('role')}: at least one predicted member")
    a = inputs.get("sas")
    if not isinstance(a, dict) or set(a) != {"actors", "coc", "coc_cell", "coc_square", "persistent", "health"}:
        raise ValueError("cf17.json: sas holds actors, coc, coc_cell, coc_square, persistent and health")
    if not EDID.fullmatch(a["coc"] or "") or not EDID.fullmatch(a["health"] or ""):
        raise ValueError("cf17.json: sas names its cell and the health value by their console names")
    _ident(a["coc_cell"], "sas cell"); _square(a["coc_square"], "sas cell square")
    for x in a["actors"]:
        roles.append(x.get("role")); _ident(x.get("ref"), "sas actor")
        if type(x.get("dead_flag")) is not bool:
            raise ValueError("cf17.json: sas actor: dead_flag")
    for x in a["persistent"]:
        roles.append(x.get("role")); _ident(x.get("ref"), "sas reference"); _square(x.get("square"), "sas reference")
        if type(x.get("disabled")) is not bool or x.get("kind") not in ("in", "ring"):
            raise ValueError("cf17.json: sas reference: disabled and kind (in, ring)")
    refs = [x["ref"] for x in a["actors"] + a["persistent"]]
    if len(set(refs)) != len(refs) or sum(not x["dead_flag"] for x in a["actors"]) < MIN["alive"] or \
            sum(x["kind"] == "in" and not x["disabled"] for x in a["persistent"]) < MIN["persistent"]:
        raise ValueError("cf17.json: sas names distinct references, at least the minimum of each kind")
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError("cf17.json: distinct short roles")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def group(self, n):
        """Room for n calls in the current block (so they are read together)."""
        if self.pending + n > BLOCK:
            self.flush()

    def alias(self, r, question, **meaning):
        return self.read("AliasRef", [r["plugin"], r["quest"], r["alias"]], question=question, role=r["role"], **meaning)

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def check(self, **step):
        """An early check (run_experiment.py): after the block before it."""
        self.flush()
        self.text.append(step)


def part_a(b):
    i, s, a = b.inputs, b.inputs["save"], b.inputs["sas"]
    first, checked = [], False
    for r in s["location"]:
        b.group(2)
        tags = [b.alias(r, "location", expect=form_of(i, r["predict"]), fnam=r["fnam"]),
                b.read("RefInfo", [r["predict"][0], r["predict"][1]], question="location_ref", role=r["role"],
                       expect_ref=form_of(i, r["predict"]))]
        if not checked:
            first += tags
            if len(first) >= BLOCK:
                b.check(assert_answered=dict(tags=list(first), timeout_ms=EARLY_TIMEOUT_MS))
                checked = True
    for r in s["control"]:
        b.group(3)
        b.alias(r, "control_ref")
        b.read("AliasCollection", [r["plugin"], r["quest"], r["alias"]], question="control_collection",
               role=r["role"], expect=[form_of(i, r["predict"])])
        b.read("RefInfo", [r["predict"][0], r["predict"][1]], question="control_place", role=r["role"],
               expect_ref=form_of(i, r["predict"]))
    for r in s["created"]:
        b.alias(r, "created", phase="start", object=form_of(i, r["object"]), leveled=r["leveled"],
                gives=sorted(form_of(i, k) for k in r.get("gives") or []))
    for r in s["collections"]:
        b.read("AliasCollection", [r["plugin"], r["quest"], r["alias"]], question="collection", role=r["role"],
               expect=sorted(form_of(i, k) for k in r["predict"]),
               own_no_type=sorted(form_of(i, k) for k in r["own_no_type"]),
               child_type=sorted(form_of(i, k) for k in r["child_type"]))
    for r in s["created"]:
        b.alias(r, "created", phase="end", object=form_of(i, r["object"]), leveled=r["leveled"],
                gives=sorted(form_of(i, k) for k in r.get("gives") or []))
    for x in a["actors"]:
        b.read("DeadRef", ["Fallout4.esm", x["ref"]], question="alive", role=x["role"], dead_flag=x["dead_flag"],
               expect_ref=x["ref"])
    b.flush()
    b.console(f"player.setav {a['health']} {CELL_HEALTH}", f"player.restoreav {a['health']} 1000000")
    b.console(f"coc {a['coc']}", wait=WAIT_AFTER_LOAD)
    b.text.append("snapshot load-1")
    tag = b.read("RefInfo", ["Fallout4.esm", PLAYER_REF], question="player_ref", at="loaded", square=a["coc_square"])
    b.check(assert_moved=dict(start="k0", tag=tag, min_units=MOVED_MIN, timeout_ms=EARLY_TIMEOUT_MS))
    for x in a["persistent"]:
        b.read("RefInfo", ["Fallout4.esm", x["ref"]], question="persistent", role=x["role"], kind=x["kind"],
               disabled=x["disabled"], square=x["square"], expect_ref=x["ref"])
    b.read("RefInfo", ["Fallout4.esm", PLAYER_REF], question="player_ref", at="after")
    b.flush()


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, the quit, a probe call on the safe list, the player's health
    raised and restored (DM1's), or the load of the input's one cell. Nothing places, kills, saves, starts or stops
    a quest or changes a record's value."""
    a = (inputs or {}).get("sas") or {}
    allowed = {"ospsnap", "qqq"}
    if a.get("health"):
        h = a["health"].casefold()
        allowed |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    if a.get("coc"):
        allowed.add(f"coc {a['coc'].casefold()}")
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    loads = [n for n, st in enumerate(step_list) for c in st.get("commands", []) if c.casefold().startswith("coc ")]
    if len(loads) > 1:
        out.append("more than one cell load")
    return out


def assemble(items):
    """Steps from the builder's lines and early-check steps, in order (EX1 design 12's splice)."""
    st, seg = [], []
    for t in items + [None]:
        if isinstance(t, str):
            seg.append(t)
            continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n")
            seg = []
        if t is not None:
            st.append(t)
    if [k for k, x in enumerate(st) if x.get("quit")] != [len(st) - 1] or \
            len({x["tag"] for x in st if "tag" in x}) != sum("tag" in x for x in st):
        raise ValueError("CF17: one quit at the end and unique snapshot tags")
    return st


def steps(part, inputs, log):
    """(steps, reads) of part A; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF17 part is A")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = assemble(b.text)
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF17 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, and the run's expected
    seconds = waits + batches x the per-batch console cost + the launch (the time-limit formula); budget = expected
    minutes + 4, timeout = 60 x (budget + 4) seconds. An early check that holds costs no time."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    expected = wait_seconds(st) + batch_cost * batches + launch
    minutes = math.ceil(expected / 60)
    return dict(A=dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                       expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                       timeout_seconds=60 * (minutes + 8)))
