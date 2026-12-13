# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21 (docs/cf21.md): confirmation batch 21, the pending rules the probe's revision 3 reaches (docs/probe-reads.md),
first on Linux under Proton (observations, labelled by platform), then on native Windows, which decides. Design
version 1 is part E; the parts for the lock state, the script state and the move's rotation follow in later design
versions. Design version 2 adds part L, version 3 part S. Each part is one launch from the level-1 test save, never saved. Rules, rows and decisions are fixed in
docs/cf21-preregistration.md, pinned here by its SHA-256 with the private input's (`cf21.json`, never this file).

- E, `effect_start_effects_v1`: an actor's active magic effects at the start are those of its start spells' entries
  without conditions. EX1's EFS rows (its design 17, chosen before explore-24, whose console route could not read a
  placed actor), read with the probe's HasEffect. At the save's place the player's rows (the run stops at once when
  the first does not answer); then the player's health raised and, per cell in the rows' order, the health restored,
  the console's load, the wait and the plugin's snapshot, the player's pose (Angle names the cell) and that cell's
  rows. The player's health and level are read at the end.
- L, `vm_lock_state_v1`, `walk_door_lock_record_closed_v1` (its record half) and `vm_lock_state_event_v1`: per cell
  (an interior with no placed actor), the console's load, the wait and the plugin's snapshot, the player's pose, then
  LockState of the cell's listed containers and doors, with and without a lock record, as first loaded. In the first
  cell our second script is attached to the player and armed, registered for the lock events of four containers
  (LockWatch), and each is locked and unlocked by script (LockSet) in the input's order, each change read.
- S, `pex_auto_state_inherited_v1`: at the save's place, reads only, ScriptState of quests' and persistent references'
  own attached scripts whose chain calls GotoState in no load-time event: scripts that declare no auto state below an
  ancestor that does, controls that declare their own, and controls with none in their chain; Running of each quest.
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 3
PARTS = ("E", "L", "S")
PREREGISTRATION = "docs/cf21-preregistration.md"
PREREGISTRATION_SHA256 = "d6488b3ea1ddca428b7751b9ba0257f2c6786dbbc2d1adbcd69d45222696826e"
INPUTS_SHA256 = "20eeeb4746b5b7a1f09ece39c603e25fb0a8f8f2e1754bc655e28359ab2b28c5"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's, as CF16's and CF20's: a cell load, then the plugin's snapshot
WAIT_AT_END = 10000
WAIT_AFTER_LOCK = 5000       # CF20's: a lock change, then time for the game's event to reach our script
BATCH_COST_S = 8
LAUNCH_S = 300
CELL_HEALTH = 5000           # EX1's: the player's health base while cells with actors load
PLAYER_ID = 20
MIN_ROWS = 8                 # each of effects and controls judged, for `supports` (EX1 EFS's)
SAFE = ("open", "mark", "player", "angle", "haseffect", "values", "lockstate", "lockwatch", "hitsarm", "scriptstate", "running")
PROBE_CALL = cf7_design.PROBE_CALL
EDID = re.compile(r"[A-Za-z0-9_]{1,64}")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AT_END, WAIT_AFTER_LOCK], cost=[BATCH_COST_S, LAUNCH_S], health=CELL_HEALTH, min_rows=MIN_ROWS,
        safe=SAFE), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def check_inputs(inputs):
    if inputs.get("plugin") != PLUGIN or (inputs.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf21.json: the first master at load order 0")
    if not EDID.fullmatch(inputs.get("health") or ""):
        raise ValueError("cf21.json: the health actor value's name")
    check_l(inputs.get("l"))
    check_s(inputs.get("s"))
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


def check_l(l):
    if not isinstance(l, dict) or not l.get("cells"):
        raise ValueError("cf21.json: part L's cells")
    roles, sets = set(), 0
    for c in l["cells"]:
        if not (isinstance(c.get("cell"), int) and EDID.fullmatch(c.get("coc") or "") and c.get("refs")):
            raise ValueError("cf21.json: an L cell needs its ID, its editor ID and its references")
        mine = {}
        for r in c["refs"]:
            if r.get("role") in roles or not re.fullmatch(r"[a-z][0-9]{2}", r.get("role", "")) or not isinstance(r.get("id"), int) \
                    or r.get("kind") not in ("CONT", "DOOR") or not (r.get("lock") is None or 0 <= r["lock"] <= 255):
                raise ValueError("cf21.json: an L reference has a unique role, an ID, its kind and its record's lock level")
            roles.add(r["role"])
            mine[r["role"]] = r
        for x in c.get("sets") or []:
            r = mine.get(x.get("role"))
            if r is None or r["kind"] != "CONT" or x.get("seq") not in ([0, 1], [1, 0]) or \
                    x["seq"][0] != (1 if r["lock"] is None else 0):
                raise ValueError("cf21.json: a LockSet target is a container of its cell, changed away from its record and back")
            sets += 1
    if sets and l["cells"][0].get("sets") != [x for c in l["cells"] for x in c.get("sets") or []]:
        raise ValueError("cf21.json: the LockSet targets are in the first cell")


def check_s(s):
    rows = (s or {}).get("rows")
    if not rows:
        raise ValueError("cf21.json: part S's rows")
    roles, forms = set(), set()
    for r in rows:
        if r.get("role") in roles or not re.fullmatch(r"[a-z][0-9]{2}", r.get("role", "")) or r.get("form") in forms \
                or not isinstance(r.get("form"), int) or r.get("kind") not in ("inherited", "own", "none") \
                or not isinstance(r.get("expect"), str) or (r["kind"] == "none") != (r["expect"] == "") \
                or not isinstance(r.get("quest"), bool):
            raise ValueError("cf21.json: an S row has a unique role and form, its kind, its expected state and whether it is a quest")
        parts = (r.get("script") or "").split(":")
        if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"[A-Za-z0-9_]{1,128}", x) for x in parts):
            raise ValueError("cf21.json: an S row's script name")
        roles.add(r["role"]); forms.add(r["form"])


def script_args(name):
    parts = name.split(":")
    return ["-"] * (3 - len(parts)) + parts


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


def part_l(b):
    cells = b.inputs["l"]["cells"]
    b.read("Player", [], question="level", at="start")
    b.flush()
    for c in cells:
        b.load(f"coc {c['coc']}")
        b.read("Angle", ["player", 0], question="landed", cell=c["cell"])
        for r in c["refs"]:
            b.read("LockState", [PLUGIN, r["id"]], question="lockstate", role=r["role"], kind=r["kind"],
                   record_lock=r["lock"], cell=c["cell"])
        b.flush()
        if c.get("sets"):
            b.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
            b.call("HitsArm", [], question="arm")
            b.flush()
            ids = {r["role"]: r["id"] for r in c["refs"]}
            for x in c["sets"]:
                b.read("LockWatch", [PLUGIN, ids[x["role"]]], question="lockwatch", role=x["role"])
            b.flush()
            for x in c["sets"]:
                for n, lock in enumerate(x["seq"]):
                    b.call("LockSet", [PLUGIN, ids[x["role"]], lock], question="lockset", role=x["role"], lock=lock,
                           step=n, ref=ids[x["role"]])
                    b.flush(WAIT_AFTER_LOCK)
    b.read("Player", [], question="level", at="end")


def part_s(b):
    rows = b.inputs["s"]["rows"]
    b.read("Player", [], question="level", at="start")
    for n, r in enumerate(rows):
        tag = b.read("ScriptState", [PLUGIN, r["form"], -1] + script_args(r["script"]), question="sstate",
                     role=r["role"], kind=r["kind"], expect=r["expect"], quest=r["quest"])
        if n == 0:
            b.assert_answered([tag])
        if r["quest"]:
            b.read("Running", [PLUGIN, r["form"]], question="running", role=r["role"])
    b.read("Player", [], question="level", at="end")


def safety(step_list, part="E", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, a probe call on the safe list, the player's health set
    to CELL_HEALTH or restored, or a load of a cell the input names."""
    i = inputs or {}
    h = (i.get("health") or "health").casefold()
    rows = (i.get("e") or {}).get("rows") or []
    lcells = (i.get("l") or {}).get("cells") or []
    if part == "E":
        allowed = {"ospsnap", "qqq", f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"} | {
            f"coc {r['coc']}".casefold() for r in rows if r.get("at") == "cell"}
        locks = set()
    elif part == "S":
        allowed, locks = {"ospsnap", "qqq"}, set()
    else:
        allowed = {"ospsnap", "qqq", "player.aps osp_hits"} | {f"coc {c['coc']}".casefold() for c in lcells}
        ids = {r["role"]: r["id"] for c in lcells for r in c["refs"]}
        locks = {f' "{PLUGIN.casefold()}" {ids[x["role"]]} {n}' for c in lcells for x in c.get("sets") or [] for n in x["seq"]}
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) == "lockset":
                if m.group(2) not in locks:
                    out.append(f"step {n}: LockSet of a reference or a lock the input does not list")
            elif m.group(1) not in SAFE or (part == "E" and m.group(1) in ("lockstate", "lockwatch", "hitsarm")) \
                    or (part == "S" and m.group(1) in ("lockstate", "lockwatch", "hitsarm", "haseffect")):
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF21 part is E, L or S (design version 3)")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    dict(E=part_e, L=part_l, S=part_s)[part](b)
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
