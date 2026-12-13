# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF9 (docs/cf9.md): confirmation batch 9. Part O reads, at every reference of the seven masters that can tell
them apart and that no script, alias, script property or later override names, whether a child whose own
initially-disabled flag says disabled while its enable chain says enabled takes the chain (CF7 read the other
direction only). Part X confirms, at points no earlier input named, three rules EX1's design 3 supported on macOS: a
reference alias filled from one location-ref row of its location, a global set at run time and read back, and a
parent's console disable or enable reaching its children. The predictions and criteria are fixed in
docs/cf9-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF9 plan when either differs. Records and places come from a
private input under build/ (`cf9.json`), never from this file. Nothing new in the plugin or the probe.

- O (cell loads and console toggles; EX1's B3R and XGC routes): the persistent pairs read at the save's place, their
  parents disabled and enabled by the console and read; the player's health raised (DM1's); each other place loaded
  by the console and read 30 seconds later, then its pairs read, disabled, enabled and read.
- X (probe calls and console toggles): the aliases read; the enable parents and children read; each global set to
  its stored value (whole part) plus GLOBAL_STEP and read back; the parents disabled by the console and every pair
  read, then enabled and read.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 2                  # 2: CF8's version 2 load wait and snapshot, before any CF9 run
PARTS = ("O", "X")
PREREGISTRATION = "docs/cf9-preregistration.md"
PREREGISTRATION_SHA256 = "c66c364db7d1681d84dda3769a6a70a63297bb911a16c368967e03cc406e34c9"
INPUTS_SHA256 = "9a4408c9c44e786e228bdf21fa7bc45a30d38e659a9c4b83754d1273a0c6c848"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8
WAIT_PER_CALL = 2500
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # CF8 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF8 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CONSOLE = 3000    # after a console batch (health, toggles), before the next probe batch
WAIT_AT_END = 10000
CELL_HEALTH = 5000           # DM1's: the player's health raised before the loads (no god mode)
GLOBAL_STEP = 7              # EX1's XGC: a global is set to its stored value (whole part) plus this
GLOBAL_ABS, GLOBAL_REL = 1e-3, 1e-5
MIN = dict(own=6, own_parents=3, aliases=20, global_sets=12, toggles=32, toggles_separating=16, toggle_children=16)
RULES_O = dict(own="xesp_child_own_flag_ignored_v1")
RULES_X = dict(alias="quest_alias_location_ref_v1", globals="vm_global_runtime_value_v1",
               toggles="xesp_script_change_propagates_v1")
SAFE_O = ("open", "mark", "player", "values", "refinfo")
SAFE_X = ("open", "mark", "player", "refinfo", "globalvalue", "setglobal", "aliasref")
TOGGLE = re.compile(r"([0-9a-f]{8})\.(disable|enable)")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_AT_END], load_gate=LOAD_GATE, cell_health=CELL_HEALTH, global_step=GLOBAL_STEP,
        tolerances=[GLOBAL_ABS, GLOBAL_REL], minimums=MIN, rules_o=RULES_O, rules_x=RULES_X, safe_o=SAFE_O,
        safe_x=SAFE_X, routes=["ex1 B3R RefInfo", "ex1 XGC SetGlobal and console toggles", "ex1 AQR AliasRef",
                               "ex1 B1 cell loads"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf9.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"cf9.json: {what} need distinct short roles")


def _ref(inputs, row):
    if row.get("plugin") not in inputs["plugins"]:
        raise ValueError(f"cf9.json: {row.get('role')}: a plugin of the load order")
    _ident(row.get("ref"), row["role"])
    if len(row.get("pos") or []) != 3 or not all(map(_number, row["pos"])):
        raise ValueError(f"cf9.json: {row['role']}: its record's position")


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def _pairs(inputs, s, what):
    _roles(s.get("parents", []), what + " parents")
    _roles(s.get("children", []), what + " children")
    par = {p["role"]: p for p in s["parents"]}
    for p in s["parents"]:
        _ref(inputs, p)
        if p.get("flag") not in (0, 1):
            raise ValueError(f"cf9.json: {p['role']}: its record flag 0 or 1")
    for c in s["children"]:
        _ref(inputs, c)
        p = par.get(c.get("parent"))
        if p is None or p["plugin"] != c["plugin"] or any(c.get(k) not in (0, 1) for k in ("opposite", "own_flag")) \
                or type(c.get("xesp_flags")) is not int or (c["xesp_flags"] & 1) != c["opposite"]:
            raise ValueError(f"cf9.json: {c['role']}: a listed parent, bit 0 of its stored flags and its own flag")
    return par


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf9.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if part == "O":
        return check_o(inputs)
    return check_x(inputs)


def check_o(inputs):
    s = inputs.get("own") or {}
    if not EDID.fullmatch(str(inputs.get("health", ""))):
        raise ValueError("cf9.json: health names the health actor value for the console")
    _ident(inputs.get("health_av"), "health_av")
    places = s.get("places") or []
    _roles(places, "places")
    coc = {p["role"]: p.get("coc") for p in places}
    if any(c != "" and not (isinstance(c, str) and EDID.fullmatch(c)) for c in coc.values()):
        raise ValueError("cf9.json: a place loads an editor ID or nothing (the save's place)")
    par = _pairs(inputs, s, "own")
    for p in s["parents"]:
        if p.get("place") not in coc:
            raise ValueError(f"cf9.json: {p['role']}: a listed place")
    for c in s["children"]:
        p = par[c["parent"]]
        if c["own_flag"] != 1 or p["flag"] ^ c["opposite"] != 0:
            raise ValueError(f"cf9.json: {c['role']}: its own flag set and its chain starting enabled")
        if c.get("persistent") not in (0, 1) or (not c["persistent"] and not coc[p["place"]]):
            raise ValueError(f"cf9.json: {c['role']}: a reference not persistent needs its place loaded")
    if len(s["children"]) < MIN["own"] or len(s["parents"]) < MIN["own_parents"]:
        raise ValueError("cf9.json: too few own-flag children or parents")
    return inputs


def check_x(inputs):
    s = inputs.get("x") or {}
    _pairs(inputs, s, "x")
    if any(c["own_flag"] for c in s["children"]) or len(s["children"]) < MIN["toggle_children"]:
        raise ValueError("cf9.json: enough toggled children, each with its own flag clear")
    globs, aliases = s.get("globals") or [], s.get("aliases") or []
    _roles(globs, "globals"); _roles(aliases, "aliases")
    for g in globs:
        if g.get("plugin") not in inputs["plugins"] or not _number(g.get("fltv")) or abs(g["fltv"]) > 1e6:
            raise ValueError(f"cf9.json: {g.get('role')}: its plugin and stored value")
        _ident(g.get("id"), g["role"])
    for a in aliases:
        _ident(a.get("quest"), a["role"]); _ident(a.get("predict"), a["role"])
        if type(a.get("alias")) is not int or not 0 <= a["alias"] < 1 << 16 or a.get("rule") != 1:
            raise ValueError(f"cf9.json: {a['role']}: an alias ID of the first master and rule 1")
    if len(globs) < MIN["global_sets"] or len(aliases) < MIN["aliases"]:
        raise ValueError("cf9.json: too few globals or aliases")
    return inputs


def new_value(g):
    return int(g["fltv"]) + GLOBAL_STEP


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)


def _toggles(b, s, parents, phase):
    """The parents disabled by the console and each pair read, then enabled and read."""
    i = b.inputs
    for state in ("disable", "enable"):
        b.console(*[f"{load_order_id(i, p['plugin'], p['ref']):08x}.{state}" for p in parents])
        _read_pairs(b, s, parents, phase, state)


def _read_pairs(b, s, parents, phase, state=None):
    i = b.inputs
    q = "toggled_" if state else ""
    for p in parents:
        b.read("RefInfo", [p["plugin"], p["ref"]], question=q + "parent", role=p["role"], phase=phase, state=state,
               expect_ref=load_order_id(i, p["plugin"], p["ref"]), flag=p["flag"])
        for c in s["children"]:
            if c["parent"] == p["role"]:
                b.read("RefInfo", [c["plugin"], c["ref"]], question=q + "child", role=c["role"], parent=p["role"],
                       phase=phase, state=state, expect_ref=load_order_id(i, c["plugin"], c["ref"]),
                       parent_flag=p["flag"], opposite=c["opposite"], own_flag=c["own_flag"])
    b.flush()


def part_o(b):
    i, s = b.inputs, b.inputs["own"]
    h = i["health"]
    for place in s["places"]:
        parents = [p for p in s["parents"] if p["place"] == place["role"]]
        if place["coc"]:
            b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000", f"coc {place['coc']}",
                      wait=WAIT_AFTER_LOAD)
            # The console's state is confirmed before any probe call (CF8's confirm-8: a load longer than the wait).
            b.text.append(f"snapshot load-{place['role']}")
            b.read("Player", [], question="where", phase=place["role"])
            b.read("Values", ["player", 0, "Fallout4.esm", i["health_av"]], question="health", phase=place["role"])
            b.flush()
        _read_pairs(b, s, parents, place["role"])
        _toggles(b, s, parents, place["role"])


def part_x(b):
    i, s = b.inputs, b.inputs["x"]
    for a in s["aliases"]:
        b.read("AliasRef", ["Fallout4.esm", a["quest"], a["alias"]], question="alias", role=a["role"],
               expect_ref=load_order_id(i, "Fallout4.esm", a["predict"]))
    b.flush()
    _read_pairs(b, s, s["parents"], "initial")
    for g in s["globals"]:
        b.read("SetGlobal", [g["plugin"], g["id"], new_value(g)], question="setglobal", role=g["role"], fltv=g["fltv"],
               new=new_value(g))
        b.read("GlobalValue", [g["plugin"], g["id"]], question="global_after", role=g["role"], new=new_value(g))
    b.flush()
    _toggles(b, s, s["parents"], "toggled")


def safety(step_list, part, inputs=None):
    """Every console command is the plugin's snapshot, a probe call on the part's safe list, a console disable or
    enable of an enable parent the part lists, or (part O) a load of a place the input lists and the player's health
    raised and restored (DM1's); SetGlobal only of a global part X lists, to its stored value plus GLOBAL_STEP.
    Nothing places, moves or harms an actor other than the player, saves, fires or equips."""
    i = inputs or {}
    s = (i.get("own") if part == "O" else i.get("x")) or {}
    safe = SAFE_O if part == "O" else SAFE_X
    allowed = {"ospsnap", "qqq"}
    cocs = set()
    if part == "O":
        cocs = {p["coc"].casefold() for p in s.get("places", []) if p.get("coc")}
        h = str(i.get("health", "")).casefold()
        if h:
            allowed |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    parents = {f"{load_order_id(i, p['plugin'], p['ref']):08x}" for p in s.get("parents", [])}
    sets = {f'"{g["plugin"].casefold()}" {g["id"]} {new_value(g)}' for g in s.get("globals", [])}
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            if low.startswith("coc "):
                if low[4:] not in cocs:
                    out.append(f"step {n}: a cell load the input does not list")
                continue
            t = TOGGLE.fullmatch(low)
            if t:
                if t.group(1) not in parents:
                    out.append(f"step {n}: a disable or enable of a reference that is not a listed enable parent")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "setglobal" and m.group(2).strip() not in sets:
                out.append(f"step {n}: a global set that the input does not list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF9 part is O or X")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    (part_o if part == "O" else part_x)(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF9 part {part} refused by the safety check: " + "; ".join(refused))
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
