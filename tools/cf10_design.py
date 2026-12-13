# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF10 (docs/cf10.md): confirmation batch 10. EX1's explorations on macOS and Linux supported, with the same counts on
both, the derived actor values of placed actors read loaded (part B2L) and one leveled pick and one chance roll per
load (part B6M). CF10 reads them again on the Windows bench at points no earlier input named. The predictions and
criteria are fixed in docs/cf10-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the
private input's (INPUTS_SHA256); the harness refuses to prepare a CF10 plan when either differs. Records and places
come from a private input under build/ (`cf10.json`), never from this file. Nothing new in the plugin or the probe.

- A (player moves; EX1's B2L route): the player's health raised (DM1's); for each listed actor the health restored,
  the player moved to it (its cell loads), 120 seconds, the plugin's snapshot (CF9 version 2's gate), then its
  reference, level, listed values and default-outfit armours (count and equipped) read, and the player's health.
- B (one cell load per launch; EX1's B6M route): the health raised, the listed cell loaded, 120 seconds, the
  snapshot, then for each listed leveled actor its reference, level and inventory. Run once per launch; the rules
  are judged across launches (analyze_cf10.py across).

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
PREREGISTRATION = "docs/cf10-preregistration.md"
PREREGISTRATION_SHA256 = "2629cca9fb5f58a570dbdd2079ed49faab9a4d7003d4c7607a457b8ea069beeb"
INPUTS_SHA256 = "345eb660a1d679254660cfda57dd059ca9329d360f75a572f64d627a3cefeebe"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8
WAIT_PER_CALL = 2500
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CONSOLE = 3000
WAIT_AT_END = 10000
CELL_HEALTH = 5000           # DM1's: the player's health raised before the loads (no god mode)
BATCH_COST_S = 7             # the console's cost per batch assumed on Windows until measured (macOS 5.7, Linux 8.0)
LAUNCH_S = 300               # start, save load and quit, assumed
AUTO_STATS, PC_LEVEL = 0x10, 0x80   # ACBS flag bits: the plus-four split (EX1 design 4) and the player-level flag
ATTRIBUTES = tuple(range(0x2C2, 0x2C9))
AGILITY, ENDURANCE, HEALTH_AV, ACTION_POINTS = 0x2C7, 0x2C4, 0x2D4, 0x2D5
BASE_ABS = 1e-3              # EX1's: base values compared within 0.001
CHANCE_Z = 2.576             # EX1's: the two-sided 99% band of a binomial fraction (normal approximation)
MIN = dict(actors=4, attributes=28, loads=5, entry_reads=30, chance_trials=40)
RULES_A = dict(plus_four="av_npc_attributes_plus_four_v1", level="av_level_record_v1",
               outfit=("inventory_outfit_worn_v1", "npc_default_outfit_worn_v1"),
               action_points="hyp_action_points_agility", health="hyp_health_same_level_endurance")
RULES_B = dict(entry="npc_leveled_entry_seeded_pick_v1", chance="npc_leveled_item_chance_none_seeded_v1")
SAFE_A = ("open", "mark", "player", "refinfo", "level", "values", "holds")
SAFE_B = ("open", "mark", "player", "refinfo", "level", "inventory", "ask", "values")
MOVETO = re.compile(r"player\.moveto ([0-9a-f]{8})")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_AT_END], load_gate=LOAD_GATE, cell_health=CELL_HEALTH,
        flags=[AUTO_STATS, PC_LEVEL], avs=[list(ATTRIBUTES), AGILITY, ENDURANCE, HEALTH_AV, ACTION_POINTS],
        base_abs=BASE_ABS, chance_z=CHANCE_Z, minimums=MIN, rules_a=RULES_A, rules_b=RULES_B, safe_a=SAFE_A,
        safe_b=SAFE_B, routes=["ex1 B2L moveto, Level, Values, Holds", "ex1 B6M one load per launch, Level, Inventory"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf10.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"cf10.json: {what} need distinct short roles")


def _actor(inputs, row):
    if row.get("plugin") not in inputs["plugins"]:
        raise ValueError(f"cf10.json: {row.get('role')}: a plugin of the load order")
    _ident(row.get("ref"), row["role"]); _ident(row.get("base"), row["role"])
    if len(row.get("pos") or []) != 3 or not all(map(_number, row["pos"])):
        raise ValueError(f"cf10.json: {row['role']}: its record's position")


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf10.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if not EDID.fullmatch(str(inputs.get("health", ""))):
        raise ValueError("cf10.json: health names the health actor value for the console")
    if inputs.get("health_av") != HEALTH_AV:
        raise ValueError("cf10.json: health_av is the health actor value")
    return check_a(inputs) if part == "A" else check_b(inputs)


def check_a(inputs):
    actors = (inputs.get("a") or {}).get("actors") or []
    _roles(actors, "part A actors")
    for a in actors:
        _actor(inputs, a)
        f = a.get("acbs_flags")
        if type(f) is not int or not f & AUTO_STATS or f & PC_LEVEL or type(a.get("level")) is not int or \
                not 1 <= a["level"] <= 0xFFFF:
            raise ValueError(f"cf10.json: {a['role']}: a base with ACBS bit 0x10 set, bit 7 clear and its level")
        avs = {v.get("av"): v for v in a.get("values") or []}
        if set(avs) != set(ATTRIBUTES) | {HEALTH_AV, ACTION_POINTS} or not all(
                _number(v.get("listed")) and v.get("attribute") == int(k in ATTRIBUTES) for k, v in avs.items()):
            raise ValueError(f"cf10.json: {a['role']}: the seven attributes, health and action points with their "
                             "listed sums")
        if not a.get("outfit") or not all(type(o) is int and 0 < o <= 0xFFFFFF for o in a["outfit"]):
            raise ValueError(f"cf10.json: {a['role']}: its default outfit's armours")
    if len({a["ref"] for a in actors}) != len(actors) or len(actors) < MIN["actors"]:
        raise ValueError("cf10.json: enough distinct part A actors")
    return inputs


def check_b(inputs):
    s = inputs.get("b") or {}
    if not EDID.fullmatch(str(s.get("coc", ""))):
        raise ValueError("cf10.json: part B loads one cell by its editor ID")
    _ident(s.get("cell"), "cell")
    actors = s.get("actors") or []
    _roles(actors, "part B actors")
    trials = 0
    for a in actors:
        _actor(inputs, a)
        _ident(a.get("list"), a["role"])
        es = a.get("entries") or []
        if not es or not all(type(e.get("level")) is int and (e.get("npc_level") is None or type(e["npc_level"]) is int)
                             and e.get("pc_mult") in (0, 1, None) for e in es):
            raise ValueError(f"cf10.json: {a['role']}: its leveled list's entries")
        leaves = [x for c in a.get("chance") or [] for x in c.get("leaves") or []]
        if len(leaves) != len(set(leaves)) or not all(
                type(c.get("lvld")) is int and 0 < c["lvld"] < 100 and c.get("leaves") and c.get("certain") == 1
                for c in a.get("chance") or []):
            raise ValueError(f"cf10.json: {a['role']}: chance lists with LVLD 1 to 99, certain below, leaves not shared")
        trials += len(a.get("chance") or [])
    if len(actors) < MIN["actors"] or not trials:
        raise ValueError("cf10.json: enough part B actors and at least one chance list")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def health(self):
        h = self.inputs["health"]
        self.console(f"player.setav {h} {CELL_HEALTH}", self.refill())

    def refill(self):
        return f"player.restoreav {self.inputs['health']} 1000000"

    def loaded(self, tag):
        """The load's wait, then the plugin's snapshot (confirmed by the harness, or the run stops)."""
        self.text.append(f"snapshot load-{tag}")

    def read_health(self, **meaning):
        """The player's health (value, base, percentage): recorded, never judged."""
        return self.read("Values", ["player", 0, "Fallout4.esm", HEALTH_AV], question="health", **meaning)


def part_a(b):
    i = b.inputs
    b.health()
    for a in i["a"]["actors"]:
        form = load_order_id(i, a["plugin"], a["ref"])
        b.console(b.refill(), f"player.moveto {form:08x}", wait=WAIT_AFTER_LOAD)
        b.loaded(a["role"])
        b.read("RefInfo", [a["plugin"], a["ref"]], question="ref", role=a["role"], expect_ref=form)
        b.read("Level", [a["plugin"], a["ref"]], question="level", role=a["role"], expect_level=a["level"])
        for v in a["values"]:
            b.read("Values", [a["plugin"], a["ref"], "Fallout4.esm", v["av"]], question="value", role=a["role"],
                   av=v["av"], attribute=v["attribute"], listed=v["listed"], level=a["level"])
        for o in a["outfit"]:
            b.read("Holds", [a["plugin"], a["ref"], "Fallout4.esm", o], question="outfit", role=a["role"], item=o)
        b.read_health(at=a["role"])
        b.flush()


def part_b(b):
    i, s = b.inputs, b.inputs["b"]
    b.health()
    b.console(f"coc {s['coc']}", wait=WAIT_AFTER_LOAD)
    b.loaded("b")
    b.read("Ask", ["player", "Fallout4.esm", 0, "cell", s["cell"]], question="cell",
           expect_cell=load_order_id(i, "Fallout4.esm", s["cell"]))
    b.read_health(at="load")
    b.flush()
    for a in s["actors"]:
        form = load_order_id(i, a["plugin"], a["ref"])
        b.read("RefInfo", [a["plugin"], a["ref"]], question="ref", role=a["role"], expect_ref=form)
        b.read("Level", [a["plugin"], a["ref"]], question="level", role=a["role"])
        b.read("Inventory", [a["plugin"], a["ref"]], question="inventory", role=a["role"])
    b.flush()


def safety(step_list, part, inputs=None):
    """Every console command is the plugin's snapshot, a probe call on the part's safe list (Ask only for the
    player's cell), the player's health raised and restored (DM1's), and (part A) the player moved to an actor part
    A lists or (part B) the load of the cell part B lists. Nothing places, moves or harms an actor other than the
    player, saves, fires, equips or changes a value but the player's health."""
    i = inputs or {}
    safe = SAFE_A if part == "A" else SAFE_B
    allowed = {"ospsnap", "qqq"}
    h = str(i.get("health", "")).casefold()
    if h:
        allowed |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    targets, cocs = set(), set()
    if part == "A":
        targets = {f"{load_order_id(i, a['plugin'], a['ref']):08x}" for a in (i.get("a") or {}).get("actors", [])}
    elif (i.get("b") or {}).get("coc"):
        cocs = {i["b"]["coc"].casefold()}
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
            m = MOVETO.fullmatch(low)
            if m:
                if m.group(1) not in targets:
                    out.append(f"step {n}: a move to a reference the input does not list")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and not m.group(2).startswith(' "player" "fallout4.esm" 0 "cell" '):
                out.append(f"step {n}: Ask other than the player's cell")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF10 part is A or B")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    (part_a if part == "A" else part_b)(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF10 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, and the run's expected
    seconds = waits + batches x the per-batch console cost + the launch (the time-limit formula)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        out[p] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                      expected_seconds=math.ceil(expected))
    return out
