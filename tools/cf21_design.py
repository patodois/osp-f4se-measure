# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21 (docs/cf21.md): confirmation batch 21, the pending rules the probe's revision 3 reaches (docs/probe-reads.md),
first on Linux under Proton (observations, labelled by platform), then on native Windows, which decides. Design
version 1 is part E; the parts for the lock state, the script state and the move's rotation follow in later design
versions. Each part is one launch from the level-1 test save, never saved. Rules, rows and decisions are fixed in
docs/cf21-preregistration.md, pinned here by its SHA-256 with the private input's (`cf21.json`, never this file).

- E, `effect_start_effects_v1`: an actor's active magic effects at the start are those of its start spells' entries
  without conditions. EX1's EFS rows (its design 17, chosen before explore-24, whose console route could not read a
  placed actor), read with the probe's HasEffect. At the save's place the player's rows (the run stops at once when
  the first does not answer); then the player's health raised and, per cell in the rows' order, the health restored,
  the console's load, the wait and the plugin's snapshot, the player's pose (Angle names the cell) and that cell's
  rows. The player's health and level are read at the end.
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 1
PARTS = ("E",)
PREREGISTRATION = "docs/cf21-preregistration.md"
PREREGISTRATION_SHA256 = "5f35b23ae64d8964e108b568db729d7614e806070e431a670ebec387144da3a2"
INPUTS_SHA256 = "41394eae4162744f4a63d1c651d128834e328a80438b2c95b74cf2d98e018443"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's, as CF16's and CF20's: a cell load, then the plugin's snapshot
WAIT_AT_END = 10000
BATCH_COST_S = 8
LAUNCH_S = 300
CELL_HEALTH = 5000           # EX1's: the player's health base while cells with actors load
PLAYER_ID = 20
MIN_ROWS = 8                 # each of effects and controls judged, for `supports` (EX1 EFS's)
SAFE = ("open", "mark", "player", "angle", "haseffect", "values")
PROBE_CALL = cf7_design.PROBE_CALL
EDID = re.compile(r"[A-Za-z0-9_]{1,64}")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AT_END], cost=[BATCH_COST_S, LAUNCH_S], health=CELL_HEALTH, min_rows=MIN_ROWS,
        safe=SAFE), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def check_inputs(inputs):
    if inputs.get("plugin") != PLUGIN or (inputs.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf21.json: the first master at load order 0")
    if not EDID.fullmatch(inputs.get("health") or ""):
        raise ValueError("cf21.json: the health actor value's name")
    rows = (inputs.get("e") or {}).get("rows")
    if not rows:
        raise ValueError("cf21.json: part E's rows")
    roles = set()
    for r in rows:
        if r.get("role") in roles or not re.fullmatch(r"e[0-9]{2}", r.get("role", "")):
            raise ValueError("cf21.json: a row's role is eNN, unique")
        roles.add(r["role"])
        if r.get("expect") not in (0, 1) or not isinstance(r.get("mgef"), int) or r.get("at") not in ("save", "cell"):
            raise ValueError(f"cf21.json: {r['role']} needs an effect, an expected 0 or 1 and its place")
        if r["at"] == "save" and r.get("ref") != "player":
            raise ValueError(f"cf21.json: {r['role']} at the save's place is the player's")
        if r["at"] == "cell" and not (isinstance(r.get("ref"), int) and isinstance(r.get("cell"), int)
                                      and EDID.fullmatch(r.get("coc") or "")):
            raise ValueError(f"cf21.json: {r['role']} needs its reference, its cell and the cell's editor ID")
    if rows[0]["at"] != "save":
        raise ValueError("cf21.json: the first row is the player's (the early stop)")


class _Builder(cf7_design._Builder):
    def __init__(self, inputs, log):
        super().__init__(inputs, log)
        self.loads = 0

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def load(self, command):
        self.console(command, wait=WAIT_AFTER_LOAD)
        self.loads += 1
        self.text.append(f"snapshot load-{self.loads}")

    def assert_answered(self, tags):
        self.flush()
        self.text.append(dict(assert_answered=dict(tags=list(tags), timeout_ms=60000)))


def ref_args(r):
    return ["player", 0] if r["ref"] == "player" else [PLUGIN, r["ref"]]


def part_e(b):
    i = b.inputs
    rows = i["e"]["rows"]
    h = i["health"]
    b.read("Player", [], question="level", at="start")
    first = True
    for r in rows:
        if r["at"] == "save":
            tag = b.read("HasEffect", ref_args(r) + [PLUGIN, r["mgef"]], question="effect", role=r["role"],
                         expect=r["expect"], at="save")
            if first:
                b.assert_answered([tag])
                first = False
    b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000")
    cells = []
    for r in rows:
        if r["at"] == "cell" and r["cell"] not in cells:
            cells.append(r["cell"])
    for c in cells:
        group = [r for r in rows if r.get("cell") == c]
        b.console(f"player.restoreav {h} 1000000")
        b.load(f"coc {group[0]['coc']}")
        b.read("Angle", ["player", 0], question="landed", cell=c)
        for r in group:
            b.read("HasEffect", ref_args(r) + [PLUGIN, r["mgef"]], question="effect", role=r["role"],
                   expect=r["expect"], at="cell", cell=c)
    b.read("Player", [], question="level", at="end")


def safety(step_list, part="E", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, a probe call on the safe list, the player's health set
    to CELL_HEALTH or restored, or a load of a cell the input names."""
    i = inputs or {}
    h = (i.get("health") or "health").casefold()
    rows = (i.get("e") or {}).get("rows") or []
    allowed = {"ospsnap", "qqq", f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"} | {
        f"coc {r['coc']}".casefold() for r in rows if r.get("at") == "cell"}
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
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF21 part is E (design version 1)")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    part_e(b)
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st, seg = [], []
    for t in b.text + [None]:          # the early check is a step of its own between parsed blocks (as CF17's)
        if isinstance(t, str):
            seg.append(t)
            continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n")
            seg = []
        if t is not None:
            st.append(t)
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF21 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts (no names), as CF20's."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        minutes = math.ceil(expected / 60)
        out[p] = dict(reads=len(reads), batches=batches, loads=sum(1 for s in st if str(s.get("tag", "")).startswith("load")),
                      wait_minutes=math.ceil(wait_seconds(st) / 60), expected_seconds=math.ceil(expected),
                      expected_minutes=minutes, budget_minutes=minutes + 4, timeout_seconds=60 * (minutes + 8))
    return out
