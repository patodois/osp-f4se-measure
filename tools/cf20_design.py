# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF20 (docs/cf20.md): confirmation batch 20. Design version 1 is part K only: the known cases of the probe's revision
3 (docs/probe-reads.md), read once each before any rule depends on them. Design version 2 adds part F, Fall alone
again after the probe's fix (sample 0 read at once after the raise): version 1's Linux run took its first sample 0.53 s
after the raise, when the fall was over, and every other check passed. Part K judges no rule of the engine; it says
whether each new call and each closed-list change answers as its known case requires (docs/cf20-preregistration.md,
pinned here by its SHA-256 with the private input's, `cf20.json`, never this file). The ammunition parts follow in a
later design version.

One launch. At the save's place, reads first (the probe's silence guard stops the run when they do not answer): the
player's level and pose (Angle), HasEffect of two magic effects on the player each beside the console's own
`player.hasmagiceffect` through the scratch global (the global set to a sentinel first), HasEffect of a form that is not
a magic effect, ScriptState of two quests' attached scripts and of a name no script has, the console's
`getiscurrentweather` of three weathers through the scratch global, and one item's count. Then the console adds 3 of
the item and removes 2, then 1 (`removeitem`), the count read after each. Then two timed falls (Fall). Then one cell
load (`coc`, the platform's wait, the plugin's snapshot) into an interior with no placed actor, where the pose of a
movable reference and of a static target, and the lock state of a locked and an unlocked container, are read; our
second script is attached to the player and armed, registered for both containers' lock events (LockWatch); the
unlocked one is locked and unlocked by script and the locked one unlocked and locked again (LockSet), each change read;
the movable reference is moved onto the target without and then with the target's rotation (MoveRef). The test save is
never saved; every change dies with the session.
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 2
PARTS = ("K", "F")
PREREGISTRATION = "docs/cf20-preregistration.md"
PREREGISTRATION_SHA256 = "b5ce2b43ffd3693447ef521d0df16fce8ecfeb5ad39cd357830a15dfdb359fbf"
INPUTS_SHA256 = "1b91a5f06dd35bbf75ab180c979595559e3ef16c4284f161b522be3eac17aba5"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's, as CF16's: a cell load, then the plugin's snapshot
WAIT_AFTER_LOCK = 5000       # a lock change, then time for the game's event to reach our script
WAIT_AFTER_MOVE = 8000       # MoveRef waits one second of game time inside the call
FALL_MARGIN_MS = 6000        # Fall's first wait (0.1 s) and the log's write, past its samples
FALL_SAMPLE_MS = 100         # a wait lasts at least about a frame, about 0.1 s on the Linux bench (version 1's run)
FALLS_F = ((512, 20, 50), (256, 15, 50))   # part F: height, samples, ms (the probe caps the raise at 512)
WAIT_AT_END = 10000
BATCH_COST_S = 8
LAUNCH_S = 300
PLAYER_ID = 20               # the player's reference, 0x14
SENTINEL_CHECK = True
TOL = dict(pos=2.0, angle=0.5, record_pos=1.0, fall_land=16.0, fall_rise=0.5)
ADD, REMOVE = 3, (2, 1)
SAFE = ("open", "mark", "player", "holds", "globalvalue", "running", "haseffect", "lockstate", "angle", "scriptstate",
        "lockwatch", "hitsarm")
NO_SCRIPT = "ospnoscript"    # a script name no form has
PROBE_CALL = cf7_design.PROBE_CALL
FORM8 = re.compile(r"[0-9a-f]{8}")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AFTER_LOCK, WAIT_AFTER_MOVE, FALL_MARGIN_MS, WAIT_AT_END], cost=[BATCH_COST_S, LAUNCH_S],
        tol=TOL, add=ADD, remove=REMOVE, safe=SAFE, no_script=NO_SCRIPT, falls_f=FALLS_F,
        fall_sample_ms=FALL_SAMPLE_MS), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, ident):
    return (inputs["plugins"][PLUGIN] << 24) | ident


def form8(inputs, ident):
    return f"{load_order_id(inputs, ident):08x}"


def check_inputs(inputs):
    if inputs.get("plugin") != PLUGIN or (inputs.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf20.json: the first master at load order 0")
    k = inputs.get("k")
    if not isinstance(k, dict):
        raise ValueError("cf20.json: part K's section is missing")
    for role in ("locked", "unlocked", "moved", "target"):
        r = k.get(role) or {}
        if not (isinstance(r.get("id"), int) and len(r.get("pos") or []) == 3 and len(r.get("rot") or []) == 3):
            raise ValueError(f"cf20.json: the {role} reference needs an ID, a position and a rotation")
    if not (isinstance(k["locked"].get("lock"), int) and 0 <= k["locked"]["lock"] <= 100) or k["unlocked"].get("lock") is not None:
        raise ValueError("cf20.json: the locked container has a lock record of level 0 to 100, the unlocked one none")
    if len({k[r]["id"] for r in ("locked", "unlocked", "moved", "target")}) != 4:
        raise ValueError("cf20.json: four distinct references")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", (k.get("cell") or {}).get("coc", "")):
        raise ValueError("cf20.json: the cell's editor ID")
    if not (1 <= len(k.get("effects") or []) <= 4 and len(k.get("quests") or []) in (1, 2, 3)
            and 1 <= len(k.get("weathers") or []) <= 4 and isinstance(k.get("misc"), int)):
        raise ValueError("cf20.json: effects, quests, weathers and the item")
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", (k.get("scratch") or {}).get("edid", "")) or not isinstance(k.get("sentinel"), int):
        raise ValueError("cf20.json: the scratch global and its sentinel")
    for q in k["quests"]:
        parts = q["script"].split(":")
        if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"[A-Za-z0-9_]{1,128}", p) for p in parts):
            raise ValueError("cf20.json: a quest script's name")
    for f in k.get("fall") or []:
        if not (1 <= f["height"] <= 2048 and 1 <= f["samples"] <= 60 and 10 <= f["ms"] <= 1000):
            raise ValueError("cf20.json: a fall outside the probe's limits")


def script_args(name):
    parts = name.split(":")
    return ["-"] * (3 - len(parts)) + parts


class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def scratch(self, expression, **meaning):
        """The scratch global set to the sentinel, then to the console's expression, read back by the probe."""
        k = self.inputs["k"]
        g = k["scratch"]["edid"]
        self.console(f"set {g} to {k['sentinel']}", f"set {g} to {expression}")
        tag = self.call("GlobalValue", [PLUGIN, k["scratch"]["id"]], **meaning)
        self.flush()
        return tag


def part_k(b):
    i, k = b.inputs, b.inputs["k"]
    b.read("Player", [], question="level", at="start")
    b.read("Angle", ["player", 0], question="angle", role="player", at="start")
    for e in k["effects"]:
        b.read("HasEffect", ["player", 0, PLUGIN, e["mgef"]], question="haseffect", role=e["role"])
    b.read("HasEffect", ["player", 0, PLUGIN, k["misc"]], question="haseffect", role="not_effect")
    for q in k["quests"]:
        b.read("ScriptState", [PLUGIN, q["quest"], -1] + script_args(q["script"]), question="sstate", role=q["role"],
               attached=True)
        b.read("Running", [PLUGIN, q["quest"]], question="running", role=q["role"])
    b.read("ScriptState", [PLUGIN, k["quests"][0]["quest"], -1] + script_args(NO_SCRIPT), question="sstate",
           role="no_script", attached=False)
    b.read("Holds", ["player", 0, PLUGIN, k["misc"]], question="holds", at="start")
    b.flush()
    for e in k["effects"]:
        b.scratch(f"player.hasmagiceffect {form8(i, e['mgef'])}", question="console_effect", role=e["role"])
    for n, w in enumerate(k["weathers"]):
        b.scratch(f"getiscurrentweather {form8(i, w)}", question="weather", role=f"w{n}")
    item = form8(i, k["misc"])
    b.console(f"player.additem {item} {ADD}")
    b.read("Holds", ["player", 0, PLUGIN, k["misc"]], question="holds", at="added")
    b.flush()
    for n in REMOVE:
        b.console(f"player.removeitem {item} {n}")
        b.read("Holds", ["player", 0, PLUGIN, k["misc"]], question="holds", at=f"removed{n}")
        b.flush()
    for n, f in enumerate(k.get("fall") or []):
        b.call("Fall", [f["height"], f["samples"], f["ms"]], question="fall", role=f"f{n}", **f)
        b.flush(100 + f["samples"] * max(f["ms"], FALL_SAMPLE_MS) + FALL_MARGIN_MS)
    b.console(f"coc {k['cell']['coc']}", wait=WAIT_AFTER_LOAD)
    b.text.append("snapshot load-cell")
    b.read("Angle", ["player", 0], question="angle", role="player", at="cell")
    for role in ("moved", "target"):
        b.read("Angle", [PLUGIN, k[role]["id"]], question="angle", role=role, at="cell")
    for role in ("locked", "unlocked"):
        b.read("LockState", [PLUGIN, k[role]["id"]], question="lockstate", role=role, at="cell")
    b.flush()
    b.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
    b.call("HitsArm", [], question="arm")
    b.flush()
    for role in ("locked", "unlocked"):
        b.read("LockWatch", [PLUGIN, k[role]["id"]], question="lockwatch", role=role)
    b.flush()
    for role, lock in (("unlocked", 1), ("unlocked", 0), ("locked", 0), ("locked", 1)):
        b.call("LockSet", [PLUGIN, k[role]["id"], lock], question="lockset", role=role, lock=lock)
        b.flush(WAIT_AFTER_LOCK)
    for match in (0, 1):
        b.call("MoveRef", [PLUGIN, k["moved"]["id"], PLUGIN, k["target"]["id"], match], question="moveref", match=match)
        b.flush(WAIT_AFTER_MOVE)
    b.read("Angle", [PLUGIN, k["target"]["id"]], question="angle", role="target", at="end")
    b.read("Player", [], question="level", at="end")


def part_f(b):
    """Fall alone, after the probe's fix: the player's level and pose, FALLS_F, the player again."""
    b.read("Player", [], question="level", at="start")
    b.read("Angle", ["player", 0], question="angle", role="player", at="start")
    b.flush()
    for n, (h, count, ms) in enumerate(FALLS_F):
        b.call("Fall", [h, count, ms], question="fall", role=f"f{n}", height=h, samples=count, ms=ms)
        b.flush(100 + count * max(ms, FALL_SAMPLE_MS) + FALL_MARGIN_MS)
    b.read("Angle", ["player", 0], question="angle", role="player", at="end")
    b.read("Player", [], question="level", at="end")


def safety(step_list, part="K", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, a probe call on the safe list or one of the input's own
    changes: the item added and removed by the input's counts, the input's cell loaded, our second script attached to
    the player, the scratch global set to the sentinel or to one listed read, LockSet of the two containers, MoveRef of
    the movable reference onto the target, Fall within the input's falls."""
    i = inputs or {}
    k = i.get("k") or {}
    out = []
    if not k:
        allowed = {"ospsnap", "qqq"}
        sets, locks, moves, falls = set(), set(), set(), set()
    else:
        item = form8(i, k["misc"])
        g = k["scratch"]["edid"].casefold()
        allowed = {"ospsnap", "qqq", "player.aps osp_hits", f"coc {k['cell']['coc']}".casefold(),
                   f"player.additem {item} {ADD}", *(f"player.removeitem {item} {n}" for n in REMOVE)}
        sets = {f"set {g} to {k['sentinel']}"} | {f"set {g} to player.hasmagiceffect {form8(i, e['mgef'])}"
                                                   for e in k["effects"]} | {
            f"set {g} to getiscurrentweather {form8(i, w)}" for w in k["weathers"]}
        locks = {f' "{PLUGIN.casefold()}" {k[r]["id"]} {n}' for r in ("locked", "unlocked") for n in (0, 1)}
        moves = {f' "{PLUGIN.casefold()}" {k["moved"]["id"]} "{PLUGIN.casefold()}" {k["target"]["id"]} {m}' for m in (0, 1)}
        falls = {f' {f["height"]} {f["samples"]} {f["ms"]}' for f in k.get("fall") or []} | {
            f" {h} {n} {ms}" for h, n, ms in FALLS_F}
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed or low in sets:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) == "lockset":
                if m.group(2) not in locks:
                    out.append(f"step {n}: LockSet of a reference the input does not list")
            elif m.group(1) == "moveref":
                if m.group(2) not in moves:
                    out.append(f"step {n}: MoveRef other than the input's reference onto its target")
            elif m.group(1) == "fall":
                if m.group(2) not in falls:
                    out.append(f"step {n}: a Fall the input does not list")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF20 part is K or F (design version 2)")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    part_k(b) if part == "K" else part_f(b)
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF20 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts (no names): reads, batches, the waits' minutes, the expected seconds = waits + batches x the per-batch
    console cost + the launch; budget = expected minutes + 4; timeout = 60 x (budget + 4) seconds."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        minutes = math.ceil(expected / 60)
        out[p] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                      expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                      timeout_seconds=60 * (minutes + 8))
    return out
