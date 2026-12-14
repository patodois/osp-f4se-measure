# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF21 (docs/cf21.md): confirmation batch 21, the pending rules the probe's revision 3 reaches (docs/probe-reads.md),
first on Linux under Proton (observations, labelled by platform), then on native Windows, which decides. Design
version 1 is part E; the parts for the lock state, the script state and the move's rotation follow in later design
versions. Design version 2 adds part L, version 3 part S, version 4 part M, version 5 the Windows launches T and W, version 6 part M's second version, version 7 that version at interior cells only. Each part is one launch from the level-1 test save, never saved. Rules, rows and decisions are fixed in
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
- M, the rotation after a script's MoveTo (`timeline_move_stored_rotation_v1`, `timeline_actor_stored_rotation_v1`,
  `timeline_actor_target_rotation_v1`): in one interior cell with no placed actor, unscripted references each moved
  once onto its own target, half with the target's rotation asked and half without (MoveRef); part E's placed actors,
  each moved in its cell onto one target without and then onto another with it.
- M, version 2 (design version 6): pre-registered on `timeline_move_match_rotation_v1` (the rotation after the move is
  the target's when the call asks to match it, its own otherwise); the references the call did not move on Linux
  replaced by others of the kinds that moved, ten per match value; part E's actors but the one whose cell the game
  reloaded the save in, twice; the player's health raised as in part W; a move is judged only when the reference
  stands at the target's position right after the call. Design version 7: the same, with the one actor whose cell is an
  exterior replaced by an actor of an interior cell (in exteriors the player's rads rose to a lethal level on Linux).
- T (version 5, Windows): part L and then part S in one launch, each unchanged.
- W (version 5, Windows): part E's procedure over the input's section `ew`: the seven cells whose holder Linux judged
  (explore-27's rows), then four more chosen before any run of them; the player's health base raised to
  CELL_HEALTH_W and read (Values) after each cell's rows.
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 7
PARTS = ("E", "L", "S", "M", "T", "W")
PREREGISTRATION = "docs/cf21-preregistration.md"
PREREGISTRATION_SHA256 = "24d25dc874c132333c84e66b082095e795840441387286bbbea2d7c5ecebbacf"
INPUTS_SHA256 = "6ad7b6013d5198ce4594fe60ffecafd10771dab280ff6c23ccccc2da1e4b2e56"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's, as CF16's and CF20's: a cell load, then the plugin's snapshot
WAIT_AT_END = 10000
WAIT_AFTER_LOCK = 5000       # CF20's: a lock change, then time for the game's event to reach our script
WAIT_AFTER_MOVE = 8000       # CF20's: MoveRef waits one second of game time inside the call
TOL = dict(pos=2.0, angle=0.5)   # CF20's: game units, degrees
MIN_MOVES = 6                # judged moves per match value, references and actors each
BATCH_COST_S = 8
LAUNCH_S = 300
CELL_HEALTH = 5000           # EX1's: the player's health base while cells with actors load
CELL_HEALTH_W = 100000       # part W's: explore-27's game reloaded the save during its ninth load at CELL_HEALTH
HEALTH_AV = 0x2D4            # the health actor value's form ID in the first master (part W's Values reads)
PLAYER_ID = 20
MIN_ROWS = 8                 # each of effects and controls judged, for `supports` (EX1 EFS's)
SAFE = ("open", "mark", "player", "angle", "haseffect", "values", "lockstate", "lockwatch", "hitsarm", "scriptstate", "running")
PROBE_CALL = cf7_design.PROBE_CALL
EDID = re.compile(r"[A-Za-z0-9_]{1,64}")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AT_END, WAIT_AFTER_LOCK, WAIT_AFTER_MOVE], cost=[BATCH_COST_S, LAUNCH_S], health=CELL_HEALTH,
        health_w=[CELL_HEALTH_W, HEALTH_AV],
        min_rows=MIN_ROWS, min_moves=MIN_MOVES, tol=TOL, safe=SAFE), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def check_inputs(inputs):
    if inputs.get("plugin") != PLUGIN or (inputs.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf21.json: the first master at load order 0")
    if not EDID.fullmatch(inputs.get("health") or ""):
        raise ValueError("cf21.json: the health actor value's name")
    check_l(inputs.get("l"))
    check_s(inputs.get("s"))
    check_m(inputs.get("m"))
    check_e(inputs.get("e"), "E")
    if inputs.get("ew") is not None:
        check_e(inputs["ew"], "W")


def check_e(e, part):
    rows = (e or {}).get("rows")
    if not rows:
        raise ValueError(f"cf21.json: part {part}'s rows")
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


def _place(x):
    return isinstance(x.get("id"), int) and len(x.get("pos") or []) == 3 and len(x.get("rot") or []) == 3


def check_m(m):
    if not isinstance(m, dict) or not isinstance(m.get("cell"), int) or not EDID.fullmatch(m.get("coc") or "") \
            or not m.get("rows") or not m.get("actors"):
        raise ValueError("cf21.json: part M's cell, its editor ID, its rows and its actors")
    roles, ids = set(), set()
    for r in m["rows"]:
        if r.get("role") in roles or not re.fullmatch(r"m[0-9]{2}", r.get("role", "")) or not _place(r) \
                or not _place(r.get("target") or {}) or r.get("match") not in (0, 1):
            raise ValueError("cf21.json: an M row has a unique role, its reference, its target and its match")
        roles.add(r["role"]); ids |= {r["id"], r["target"]["id"]}
    for a in m["actors"]:
        if a.get("role") in roles or not re.fullmatch(r"a[0-9]{2}", a.get("role", "")) or not _place(a) \
                or not isinstance(a.get("cell"), int) or not EDID.fullmatch(a.get("coc") or "") \
                or [x.get("match") for x in a.get("moves") or []] != [0, 1] \
                or not all(_place(x.get("target") or {}) for x in a["moves"]):
            raise ValueError("cf21.json: an M actor has a unique role, its placement, its cell and two moves (0, then 1)")
        roles.add(a["role"])
    if len(ids) != 2 * len(m["rows"]):
        raise ValueError("cf21.json: part M's references and targets are all distinct")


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


def part_e(b, section="e", health=CELL_HEALTH, read_health=False):
    i = b.inputs
    rows = i[section]["rows"]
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
    b.console(f"player.setav {h} {health}", f"player.restoreav {h} 1000000")
    if read_health:
        b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="raised")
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
        if read_health:
            b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="cell", cell=c)
    b.read("Player", [], question="level", at="end")


def part_w(b):
    part_e(b, "ew", CELL_HEALTH_W, True)


def part_t(b):
    part_l(b)
    part_s(b)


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


def part_m(b):
    m = b.inputs["m"]
    h = b.inputs["health"]
    b.read("Player", [], question="level", at="start")
    b.console(f"player.setav {h} {CELL_HEALTH_W}", f"player.restoreav {h} 1000000")
    b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="raised")
    b.flush()
    b.load(f"coc {m['coc']}")
    tag = b.read("Angle", ["player", 0], question="landed", cell=m["cell"])
    b.assert_answered([tag])
    for r in m["rows"]:
        b.read("Angle", [PLUGIN, r["id"]], question="angle", role=r["role"], what="moved", cell=m["cell"])
        b.read("Angle", [PLUGIN, r["target"]["id"]], question="angle", role=r["role"], what="target", cell=m["cell"])
    b.flush()
    for r in m["rows"]:
        b.call("MoveRef", [PLUGIN, r["id"], PLUGIN, r["target"]["id"], r["match"]], question="moveref", role=r["role"],
               actor=False, match=r["match"], cell=m["cell"])
        b.flush(WAIT_AFTER_MOVE)
    for a in m["actors"]:
        b.console(f"player.restoreav {h} 1000000")
        b.load(f"coc {a['coc']}")
        b.read("Angle", ["player", 0], question="landed", cell=a["cell"])
        b.read("Angle", [PLUGIN, a["id"]], question="angle", role=a["role"], what="moved", cell=a["cell"])
        for n, x in enumerate(a["moves"]):
            b.read("Angle", [PLUGIN, x["target"]["id"]], question="angle", role=f"{a['role']}.{n}", what="target",
                   cell=a["cell"])
        b.flush()
        for n, x in enumerate(a["moves"]):
            b.call("MoveRef", [PLUGIN, a["id"], PLUGIN, x["target"]["id"], x["match"]], question="moveref",
                   role=f"{a['role']}.{n}", actor=True, match=x["match"], cell=a["cell"])
            b.flush(WAIT_AFTER_MOVE)
        b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="cell", cell=a["cell"])
    b.read("Player", [], question="level", at="end")


def safety(step_list, part="E", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, a probe call on the safe list, the player's health set
    to CELL_HEALTH or restored, or a load of a cell the input names."""
    i = inputs or {}
    h = (i.get("health") or "health").casefold()
    rows = (i.get("ew" if part == "W" else "e") or {}).get("rows") or []
    lcells = (i.get("l") or {}).get("cells") or []
    if part in ("E", "W"):
        allowed = {"ospsnap", "qqq", f"player.setav {h} {CELL_HEALTH if part == 'E' else CELL_HEALTH_W}",
                   f"player.restoreav {h} 1000000"} | {f"coc {r['coc']}".casefold() for r in rows if r.get("at") == "cell"}
        locks = set()
    elif part == "S":
        allowed, locks = {"ospsnap", "qqq"}, set()
    elif part == "M":
        m = i.get("m") or {}
        allowed, locks = {"ospsnap", "qqq", f"coc {m.get('coc')}".casefold(), f"player.setav {h} {CELL_HEALTH_W}",
                          f"player.restoreav {h} 1000000"} | {f"coc {a['coc']}".casefold() for a in m.get("actors") or []}, set()
        moves = {f' "{PLUGIN.casefold()}" {r["id"]} "{PLUGIN.casefold()}" {r["target"]["id"]} {r["match"]}'
                 for r in m.get("rows") or []} | {
            f' "{PLUGIN.casefold()}" {a["id"]} "{PLUGIN.casefold()}" {x["target"]["id"]} {x["match"]}'
            for a in m.get("actors") or [] for x in a["moves"]}
    else:
        allowed = {"ospsnap", "qqq", "player.aps osp_hits"} | {f"coc {c['coc']}".casefold() for c in lcells}
        ids = {r["role"]: r["id"] for c in lcells for r in c["refs"]}
        locks = {f' "{PLUGIN.casefold()}" {ids[x["role"]]} {n}' for c in lcells for x in c.get("sets") or [] for n in x["seq"]}
    if part != "M":
        moves = set()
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
            elif m.group(1) == "moveref":
                if m.group(2) not in moves:
                    out.append(f"step {n}: MoveRef other than a listed reference onto its listed target")
            elif m.group(1) == "values" and (part not in ("W", "M") or m.group(2) != f' "player" 0 "{PLUGIN.casefold()}" {HEALTH_AV}'):
                out.append(f"step {n}: Values other than part W's read of the player's health")
            elif m.group(1) not in SAFE or (part in ("E", "W") and m.group(1) in ("lockstate", "lockwatch", "hitsarm", "scriptstate", "running")) \
                    or (part in ("S", "M") and m.group(1) in ("lockstate", "lockwatch", "hitsarm", "haseffect")) or (part in ("L", "T") and m.group(1) == "haseffect") \
                    or (part == "M" and m.group(1) in ("scriptstate", "running")):
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF21 part is E, L, S, M, T or W (design version 7)")
    check_inputs(inputs)
    if part == "W" and inputs.get("ew") is None:
        raise ValueError("cf21.json: part W's rows (section ew)")
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    dict(E=part_e, L=part_l, S=part_s, M=part_m, T=part_t, W=part_w)[part](b)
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
