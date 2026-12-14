# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF20 (docs/cf20.md): confirmation batch 20. Design version 1 is part K only: the known cases of the probe's revision
3 (docs/probe-reads.md), read once each before any rule depends on them. Design version 3 drops the
falls: Fall was removed from the probe after versions 1 and 2 on Linux never saw the player rise (docs/probe-reads.md);
part K reads the other calls as before. Part K judges no rule of the engine; it says
whether each new call and each closed-list change answers as its known case requires (docs/cf20-preregistration.md,
pinned here by its SHA-256 with the private input's, `cf20.json`, never this file). Design version 4 adds part W, the
Windows launch: part K's reads and changes, and between its reads at the save's place and its cell load three more
groups at the save's place:

- the removeitem half of `inventory_set_by_caller_v1`: items of several kinds added by the console and removed in
  steps, the last asking more than is held, each count read (`Holds`);
- the ammunition (AM2's models and tests, docs/am2.md): single-weapon lists given with a count of 1 and their weapons
  given directly (`inventory_weapon_ammo_two_draws_v1`), use-all lists with a maximum count
  (`inventory_leveled_max_count_first_forms_v1`), each by the probe's `Draws` into an empty container of the record's
  plugin placed disabled at the player;
- actors of EX1's four bases placed at the player one at a time and deleted (`PlacedMany`,
  `inventory_weapon_ammo_actor_own_v1`, a Windows replication of EX1's points).

One launch. At the save's place, reads first (the probe's silence guard stops the run when they do not answer): the
player's level and pose (Angle), HasEffect of two magic effects on the player each beside the console's own
`player.hasmagiceffect` through the scratch global (the global set to a sentinel first), HasEffect of a form that is not
a magic effect, ScriptState of two quests' attached scripts and of a name no script has, the console's
`getiscurrentweather` of three weathers through the scratch global, and one item's count. Then the console adds 3 of
the item and removes 2, then 1 (`removeitem`), the count read after each. Then one cell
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

VERSION = 4
PARTS = ("K", "W")
PREREGISTRATION = "docs/cf20-preregistration.md"
PREREGISTRATION_SHA256 = "7242818e432ad1933be51f3afe5e0e20be7b6f4b61319c655d7bb43ebb3cd676"
INPUTS_SHA256 = "24c15f3c500e98aebe9bc21918d2dbf0ae2fce9bb22f942505b7b800c4d0683e"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's, as CF16's: a cell load, then the plugin's snapshot
WAIT_AFTER_LOCK = 5000       # a lock change, then time for the game's event to reach our script
WAIT_AFTER_MOVE = 8000       # MoveRef waits one second of game time inside the call
WAIT_AT_END = 10000
BATCH_COST_S = 8
LAUNCH_S = 300
PLAYER_ID = 20               # the player's reference, 0x14
SENTINEL_CHECK = True
TOL = dict(pos=2.0, angle=0.5, record_pos=1.0)
ADD, REMOVE = 3, (2, 1)
SAFE = ("open", "mark", "player", "holds", "globalvalue", "running", "haseffect", "lockstate", "angle", "scriptstate",
        "lockwatch", "hitsarm")
# Part W (design version 4). The removeitem rows: each item added R_ADD, then removed by each of R_REMOVE in turn (the
# last asks more than the row holds by then), then R_READD added and R_OVER removed.
R_ADD, R_REMOVE, R_READD, R_OVER = 5, (2, 3), 2, 9
MIN_R_ROWS = 8
# The ammunition on Windows: AM1's Windows logs took about 85 to 100 ms a draw (200 draws in 13 to 20 s) and 1.25 s a
# placed actor (40 in 49 to 50 s); the waits are those times x 1.5 and x 1.36, plus AM2's margin.
AM_MS_PER_DRAW, AM_MS_PER_PLACED, AM_MARGIN_MS, AM_DRAWS, AM_PLACED = 150, 1700, 6000, 200, 100
AM_GROUPS = ("two_draws_listed", "two_draws_direct", "actor_own")
SAFE_W = SAFE + ("draws", "placedmany")
NO_SCRIPT = "ospnoscript"    # a script name no form has
PROBE_CALL = cf7_design.PROBE_CALL
FORM8 = re.compile(r"[0-9a-f]{8}")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AFTER_LOCK, WAIT_AFTER_MOVE, WAIT_AT_END], cost=[BATCH_COST_S, LAUNCH_S],
        tol=TOL, add=ADD, remove=REMOVE, safe=SAFE, no_script=NO_SCRIPT,
        w=dict(r=[R_ADD, R_REMOVE, R_READD, R_OVER, MIN_R_ROWS], am=[AM_MS_PER_DRAW, AM_MS_PER_PLACED, AM_MARGIN_MS,
                                                                 AM_DRAWS, AM_PLACED], groups=AM_GROUPS, safe=SAFE_W)),
        sort_keys=True)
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


def check_w(inputs):
    """Part W's sections: `r` (the removeitem rows: role, item of the first master, kind) and `am` (AM2's shape,
    docs/am2.md: plugins, holders, items, lists, actors; its ammo cases of the groups AM_GROUPS and its LVLM cases)."""
    import am2_design
    rows = (inputs.get("r") or {}).get("rows") or []
    if len(rows) < MIN_R_ROWS or len({r.get("role") for r in rows}) != len(rows) or len({r.get("item") for r in rows}) != len(rows):
        raise ValueError("cf20.json: part W's removeitem rows, at least MIN_R_ROWS, each a role and an item")
    for r in rows:
        if not re.fullmatch(r"r[0-9]{2}", r.get("role", "")) or not isinstance(r.get("item"), int) or not 0 < r["item"] <= 0xFFFFFF:
            raise ValueError("cf20.json: a removeitem row's role and item")
    am = inputs.get("am")
    if not isinstance(am, dict):
        raise ValueError("cf20.json: part W's ammunition section")
    shape = json.loads(json.dumps(am))
    for c in shape.get("ammo_cases", []):
        if c.get("group") not in AM_GROUPS:
            raise ValueError("cf20.json: an ammo case's group is one of part W's")
        c["group"] = "actor_own" if c["group"] == "actor_own" else "list_count"
    am2_design.check_inputs(shape)
    for c in am["ammo_cases"]:
        want = dict(two_draws_listed=("listed", "k=2"), two_draws_direct=("direct", "k=1"), actor_own=("start_actor", None))[c["group"]]
        if (c["kind"], c.get("expect")) != want or c.get("count", 1) != 1:
            raise ValueError("cf20.json: " + c["role"] + "'s kind, count and expectation are its group's")
    listed = [c for c in am["ammo_cases"] if c["group"] == "two_draws_listed"]
    direct = {c["weapon"] for c in am["ammo_cases"] if c["group"] == "two_draws_direct"}
    if not listed or {c["weapon"] for c in listed} != direct:
        raise ValueError("cf20.json: each listed weapon is also given directly, and only those")
    if not am.get("lvlm_cases") or not any(c["group"] == "actor_own" for c in am["ammo_cases"]):
        raise ValueError("cf20.json: part W's maximum-count lists and actor bases")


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


def part_k(b, between=None):
    """Part K; with `between`, part W's groups run at the save's place before the cell load."""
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
    if between:
        between(b)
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


def part_w_between(b):
    """Part W at the save's place: the removeitem rows (every row's change in one console batch, then every row read),
    then the ammunition draws, the maximum-count lists and the placed actors."""
    i = b.inputs
    rows = i["r"]["rows"]
    def read_all(at, step):
        for r in rows:
            b.read("Holds", ["player", 0, PLUGIN, r["item"]], question="r_holds", role=r["role"], at=at, step=step)
        b.flush()
    read_all("start", 0)
    b.console(*(f"player.additem {form8(i, r['item'])} {R_ADD}" for r in rows))
    read_all("added", 1)
    for n, x in enumerate(R_REMOVE, 2):
        b.console(*(f"player.removeitem {form8(i, r['item'])} {x}" for r in rows))
        read_all(f"removed{x}", n)
    b.console(*(f"player.additem {form8(i, r['item'])} {R_READD}" for r in rows))
    read_all("readded", len(R_REMOVE) + 2)
    b.console(*(f"player.removeitem {form8(i, r['item'])} {R_OVER}" for r in rows))
    read_all(f"removed{R_OVER}", len(R_REMOVE) + 3)
    am = i["am"]
    def draws(rec, n, **meaning):
        plugin = rec.get("plugin", PLUGIN)
        b.call("Draws", [plugin, am["holders"][plugin], rec["id"], 1, n], draws=n, count=1, **meaning)
        b.flush(n * AM_MS_PER_DRAW + AM_MARGIN_MS)
    for c in am["ammo_cases"]:
        if c["kind"] == "listed":
            draws(am["lists"][c["list"]], AM_DRAWS, question="ammo", case=c["role"], kind=c["kind"])
        elif c["kind"] == "direct":
            draws(am["items"][c["weapon"]], AM_DRAWS, question="ammo", case=c["role"], kind=c["kind"])
    for c in am["lvlm_cases"]:
        draws(am["lists"][c["list"]], AM_DRAWS, question="lvlm", case=c["role"], list=c["list"])
    for c in am["ammo_cases"]:
        if c["kind"] == "start_actor":
            a = am["actors"][c["actor"]]
            b.call("PlacedMany", [a.get("plugin", PLUGIN), a["id"], AM_PLACED], question="ammo", case=c["role"],
                   kind=c["kind"], draws=AM_PLACED, actor=c["actor"])
            b.flush(AM_PLACED * AM_MS_PER_PLACED + AM_MARGIN_MS)


def safety(step_list, part="K", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, a probe call on the safe list or one of the input's own
    changes: the item added and removed by the input's counts, the input's cell loaded, our second script attached to
    the player, the scratch global set to the sentinel or to one listed read, LockSet of the two containers, MoveRef of
    the movable reference onto the target (the input's `fall` entries, from versions 1 and 2, are not used).
    Part W adds the removeitem rows' own additem and removeitem counts, Draws of the input's lists and weapons into
    their plugin's listed holder, and AM2's own check of PlacedMany (docs/am2.md)."""
    i = inputs or {}
    k = i.get("k") or {}
    out = []
    if not k:
        allowed = {"ospsnap", "qqq"}
        sets, locks, moves = set(), set(), set()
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
    safe = SAFE
    if part == "W" and k:
        import am2_design
        rows = (i.get("r") or {}).get("rows") or []
        allowed |= {f"player.additem {form8(i, r['item'])} {x}" for r in rows for x in (R_ADD, R_READD)} | {
            f"player.removeitem {form8(i, r['item'])} {x}" for r in rows for x in R_REMOVE + (R_OVER,)}
        safe = SAFE_W
        # AM2's own safety check over the steps that draw or place: every PlacedMany of a base the input names and
        # declares unaggressive, in no faction hostile to the player's, without script or template flags, at most 100
        ammo = [dict(commands=[c for c in st.get("commands", []) if (PROBE_CALL.fullmatch(c.casefold()) or [None, ""])[1]
                               in ("draws", "placedmany")]) for st in step_list]
        out += am2_design.safety(ammo, i["am"])
        am = i["am"]
        recs = [am["lists"][c["list"]] for c in am["ammo_cases"] if c["kind"] == "listed"] + [
            am["items"][c["weapon"]] for c in am["ammo_cases"] if c["kind"] == "direct"] + [
            am["lists"][c["list"]] for c in am["lvlm_cases"]]
        draws = {f' "{r.get("plugin", PLUGIN).casefold()}" {am["holders"][r.get("plugin", PLUGIN)]} {r["id"]} 1 {AM_DRAWS}'
                 for r in recs}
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
            elif m.group(1) == "draws" and safe is SAFE_W and m.group(2) not in draws:
                out.append(f"step {n}: Draws of a record or into a holder the input does not list")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF20 part is K or W (design version 4)")
    check_inputs(inputs)
    if part == "W":
        check_w(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    part_k(b, part_w_between if part == "W" else None)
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
