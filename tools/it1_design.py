# SPDX-License-Identifier: MIT OR Apache-2.0
"""IT1 (docs/it1.md): items, inventories, leveled-list draws, the item natives
and encumbrance, read through the probe, the snapshots and (for movement) the
node dumps M1 uses. The design is fixed here; the records it names come from a
private input under build/ (`it1.json`), never from this file.

Three parts, each a separate run from the same level-1 save:

- P, the pilot (reported only): every read once, with few draws, so the
  timing of the long calls is known before A and B.
- A: start inventories, the globals the lists name, then 200 draws of every
  case at the save's level and 200 placements of each spawn container.
- B: the natives' protocol, encumbrance at three weights with movement, then
  200 draws of every case whose lists have an entry above level 1 at three
  higher player levels.

`steps(part, inputs, log)` returns the harness steps (experiment_core format,
with M1's hold and node-dump steps for part B) and the list of reads: one dict
per probe call, keyed by its tag (`k0`, `k1`, ...).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from m1_design import W
from situation import probe_command, probe_wait

# Version 2 (docs/it1.md, "Version 2"), after the pilot of 2026-12-05: the placed holders are found by base and
# position (GetFormFromFile gave none for them), and the natives' protocol is two calls (the ten-argument call
# never ran). Waits and counts unchanged.
# Version 3 (docs/it1.md, "Version 3"), after part A's first run: the save's place is a test cell with no actor
# and no encounter zone. Its own containers are read, the three actors are placed by the probe from their bases,
# and the start inventories move to the head of part B (part A keeps its reads, reported).
VERSION = 3
PARTS = ("P", "A", "B")
PLAYER = "00000014"
DRAWS = 200
PILOT_DRAWS = 10
LEVELS_B = (10, 20, 30)
OFFSETS = (-1, 0, 1)
# Movement per encumbrance state: M1 version 2's axes (away first, then back),
# its pauses, the forward key alone, three durations.
AXES = ((180, 0), (270, 90))
DURATIONS = (1.5, 2.25, 3.0)
BEFORE_MS, AFTER_MS = 1000, 1500
# Waits (ms). A Draws or Spawns call waits MS_PER_DRAW per draw plus a margin, in
# pieces of at most a minute; the pilot measures the real time per draw.
MS_PER_DRAW = 250
DRAW_MARGIN_MS = 5000
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_NATIVES = 120000
WAIT_AFTER_FILL = 6000
WAIT_AFTER_SETLEVEL = 1500
WAIT_AT_END = 20000
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
HOLDERS = ("actor_untemplated", "actor_templated_a", "actor_templated_b", "container_fixed_a", "container_fixed_b",
           "container_lists")
NATIVE_ITEMS = ("misc", "armour_a", "armour_b", "armour_unheld", "weapon_a", "weapon_b")


def _plugin(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_ .-]{1,128}\.(?:esm|esp|esl)", name, re.I):
        raise ValueError("it1.json: plugin is a plugin file name")
    return name


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"it1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def check_inputs(inputs):
    """The private input's shape (names are the operator's); raises ValueError."""
    _plugin(inputs.get("plugin"))
    items, lists = inputs.get("items"), inputs.get("lists")
    if not isinstance(items, dict) or not isinstance(lists, dict):
        raise ValueError("it1.json: items and lists")
    for role, item in items.items():
        if not ROLE.fullmatch(role):
            raise ValueError(f"it1.json: item role {role!r}")
        _ident(item.get("id"), role)
    for role, lst in lists.items():
        if not ROLE.fullmatch(role):
            raise ValueError(f"it1.json: list role {role!r}")
        _ident(lst.get("id"), role)
        for e in lst.get("entries", []):
            if ("item" in e) == ("list" in e) or e.get("item", e.get("list")) not in (items if "item" in e else lists):
                raise ValueError(f"it1.json: an entry of {role} names neither one item nor one list")
            for k in ("level", "count", "b10"):
                if type(e.get(k)) is not int or e[k] < 0:
                    raise ValueError(f"it1.json: an entry of {role} needs whole {k}")
        for k in ("lvld", "lvlm", "lvlf"):
            if type(lst.get(k)) is not int or not 0 <= lst[k] <= 255:
                raise ValueError(f"it1.json: {role} {k}")
        for g in ([lst["lvlg"]] if lst.get("lvlg") else []) + list(lst.get("lvsg", [])):
            _ident(g.get("id"), role + " global")
    roles = set()
    for case in inputs.get("cases", []):
        if not ROLE.fullmatch(case.get("role", "")) or case["role"] in roles:
            raise ValueError("it1.json: case roles are unique plain words")
        roles.add(case["role"])
        if case.get("list") not in lists or type(case.get("count")) is not int or not 1 <= case["count"] <= 100:
            raise ValueError(f"it1.json: case {case['role']} needs a list role and a count 1 to 100")
    if not roles:
        raise ValueError("it1.json: no case")
    for spawn in inputs.get("spawns", []):
        if spawn.get("case") not in roles:
            raise ValueError("it1.json: a spawn names a case")
        _ident(spawn.get("container"), "spawn container")
    _ident(inputs.get("holder"), "holder")
    holders = inputs.get("start", {}).get("holders", {})
    for role in HOLDERS:
        if role not in holders:
            raise ValueError(f"it1.json: start holder {role}")
        _ident(holders[role].get("base"), role + " base")
        if holders[role].get("placed"):
            continue
        _ident(holders[role].get("id"), role)
        pos = holders[role].get("pos")
        if not isinstance(pos, list) or len(pos) != 3 or not all(type(v) in (int, float) and abs(v) < 1e7 for v in pos):
            raise ValueError(f"it1.json: start holder {role} needs its record's position (three numbers)")
    natives = inputs.get("natives", {})
    _ident(natives.get("holder"), "natives holder")
    for role in NATIVE_ITEMS:
        if natives.get(role) not in items:
            raise ValueError(f"it1.json: natives {role} is an item role")
    if inputs.get("encumbrance", {}).get("fill") not in items:
        raise ValueError("it1.json: encumbrance fill is an item role")
    _ident(inputs.get("actor_values", {}).get("carry_weight", {}).get("id"), "carry weight")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, natives_calls=2, holders_found_by="base and position",
                           start_inventories_in="P, A and B", actors="placed by the probe", draws=DRAWS, pilot_draws=PILOT_DRAWS, levels_b=LEVELS_B,
                           offsets=OFFSETS, axes=AXES, durations=DURATIONS, before_ms=BEFORE_MS, after_ms=AFTER_MS,
                           ms_per_draw=MS_PER_DRAW, draw_margin_ms=DRAW_MARGIN_MS,
                           waits=[WAIT_AFTER_OPEN, WAIT_AFTER_NATIVES, WAIT_AFTER_FILL, WAIT_AFTER_SETLEVEL,
                                  WAIT_AT_END]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def list_levels(inputs, role, seen=None):
    """Every entry level in a list and the lists it nests."""
    seen = set() if seen is None else seen
    if role in seen:
        return set()
    seen.add(role)
    out = set()
    for e in inputs["lists"][role]["entries"]:
        out.add(e["level"])
        if "list" in e:
            out |= list_levels(inputs, e["list"], seen)
    return out


def level_cases(inputs):
    """The cases whose list or a list it nests has an entry above level 1 (drawn again in part B)."""
    return [c["role"] for c in inputs["cases"] if max(list_levels(inputs, c["list"])) > 1]


def globals_named(inputs):
    """Every global the lists name (LVLG and LVSG), by ID, sorted."""
    ids = set()
    for lst in inputs["lists"].values():
        if lst.get("lvlg"):
            ids.add(lst["lvlg"]["id"])
        ids |= {g["id"] for g in lst.get("lvsg", [])}
    return sorted(ids)


def segments(offset_index):
    """The movement segments of one encumbrance state (M1's segment shape)."""
    out = []
    for axis in AXES:
        for seconds in DURATIONS:
            for heading in axis:
                out.append(dict(id=f"e{offset_index}s{len(out):02d}", gait=f"state{offset_index}", keys=[W],
                                heading_deg=heading, seconds=seconds))
    return out


def movement_design():
    """M1-shaped design of every movement segment of part B (for analyze_m1.segments)."""
    return dict(segments=[s for k in range(len(OFFSETS)) for s in segments(k)])


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.steps, self.text, self.reads, self.pending, self.marks = [], [], [], 0, 0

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
        """A mark after a block of calls, then the wait the block needs."""
        if not self.pending:
            return
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else probe_wait(self.pending + 1))
        self.pending = 0

    def console(self, *commands, wait):
        self.text += list(commands)
        self.wait(wait)

    def snapshot(self, tag):
        self.text.append(f"snapshot {tag}")

    def end_text(self):
        """Turns the text so far into steps."""
        if self.text:
            self.steps += parse_sequence("\n".join(self.text) + "\n")
            self.text = []

    def step(self, value):
        self.end_text()
        self.steps.append(value)

    def item(self, role):
        return self.inputs["items"][role]["id"]

    def draws(self, case, draws, phase):
        lst = self.inputs["lists"][case["list"]]
        self.call("Draws", [self.plugin, self.inputs["holder"], lst["id"], case["count"], draws], question="draws",
                  case=case["role"], draws=draws, phase=phase)
        self.flush(draws * MS_PER_DRAW + DRAW_MARGIN_MS)

    def spawns(self, spawn, draws, phase):
        self.call("Spawns", [self.plugin, spawn["container"], draws], question="spawns", case=spawn["case"],
                  draws=draws, phase=phase)
        self.flush(draws * MS_PER_DRAW + DRAW_MARGIN_MS)

    def start_inventories(self):
        self.call("Inventory", ["player", 0], question="start", holder="player")
        for role in HOLDERS:
            h = self.inputs["start"]["holders"][role]
            if h.get("placed"):
                self.call("InventoryPlaced", [self.plugin, h["base"]], question="start", holder=role)
            else:
                self.call("InventoryNear", [self.plugin, h["base"]] + [int(round(v)) for v in h["pos"]],
                          question="start", holder=role)
        for ident in globals_named(self.inputs):
            self.call("GlobalValue", [self.plugin, ident], question="globals", id=ident)
        self.call("Player", [], question="start", read="player")
        self.flush()

    def natives(self):
        n = self.inputs["natives"]
        self.call("NativesItems", [self.plugin, n["holder"], self.item(n["misc"])], question="natives", call="items")
        self.flush(WAIT_AFTER_NATIVES // 2)
        self.call("NativesEquip", [self.plugin] + [self.item(n[r]) for r in NATIVE_ITEMS[1:]], question="natives",
                  call="equip")
        self.flush(WAIT_AFTER_NATIVES // 2)
        self.call("Inventory", ["player", 0], question="after_natives", holder="player")
        self.flush()

    def fill(self, offset, k):
        enc = self.inputs["encumbrance"]
        self.call("FillTo", [self.plugin, self.item(enc["fill"]), self.inputs["actor_values"]["carry_weight"]["id"],
                             offset], question="encumbrance", offset=offset, state=k)
        self.flush(WAIT_AFTER_FILL)
        self.snapshot(f"enc{k}")
        self.call("Inventory", ["player", 0], question="encumbrance_inventory", offset=offset, state=k)
        self.flush()

    def movement(self, k):
        for segment in segments(k):
            self.step(dict(scene=segment["id"] + "_before", kind="nodes", form_id=PLAYER,
                           commands=[f"player.setangle z {segment['heading_deg']}", "ospnodes"]))
            self.step(dict(hold=list(segment["keys"]), seconds=segment["seconds"], name=segment["id"],
                           before_ms=BEFORE_MS, after_ms=AFTER_MS))
        self.step(dict(scene=f"e{k}_end", kind="nodes", form_id=PLAYER, commands=["ospnodes"]))


def steps(part, inputs, log):
    """(steps, reads) of one part: the harness steps and what each probe call reads."""
    if part not in PARTS:
        raise ValueError("IT1 part is P, A or B")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}"]
    b.snapshot("start")
    cases = {c["role"]: c for c in inputs["cases"]}
    if part in ("P", "A"):
        b.start_inventories()
        draws = PILOT_DRAWS if part == "P" else DRAWS
        for case in inputs["cases"]:
            b.draws(case, draws, part)
        for spawn in inputs.get("spawns", []):
            b.spawns(spawn, draws, part)
    if part == "P":
        b.natives()
        b.fill(1, 0)
    if part == "B":
        b.start_inventories()
        b.natives()
        for k, offset in enumerate(OFFSETS):
            b.fill(offset, k)
            b.end_text()
            b.movement(k)
        for level in LEVELS_B:
            b.console(f"player.setlevel {level}", wait=WAIT_AFTER_SETLEVEL)
            b.snapshot(f"l{level}")
            b.call("Player", [], question="level", level=level, read="player")
            b.flush()
            for role in level_cases(inputs):
                b.draws(cases[role], DRAWS, f"B{level}")
    b.call("Player", [], question="end", read="player")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    b.end_text()
    return b.steps, b.reads


def scene_count(step_list):
    return sum("scene" in s for s in step_list)


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000 + sum(
        s["seconds"] + (s["before_ms"] + s["after_ms"]) / 1000 for s in step_list if "hold" in s)


def describe(inputs):
    """Counts of the design for this input (no names)."""
    return dict(cases=len(inputs["cases"]), spawns=len(inputs.get("spawns", [])), level_cases=level_cases(inputs),
                globals=len(globals_named(inputs)), draws=DRAWS, levels_b=list(LEVELS_B),
                part_minutes={p: math.ceil(wait_seconds(steps(p, inputs, "osp_" + "0" * 32)[0]) / 60) for p in PARTS})
