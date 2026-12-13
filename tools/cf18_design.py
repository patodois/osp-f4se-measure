# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF18 (docs/cf18.md): confirmation batch 18. Six pending rules of the engine about inventories (the item and equip
natives, the weight a holder carries, a caller's set count), leveled item lists and the quests a new game starts,
read at points no earlier input named (the exceptions are listed in docs/cf18-preregistration.md). The predictions and
criteria are fixed in docs/cf18-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the
private input's (INPUTS_SHA256); the harness refuses to prepare a CF18 plan when either differs. Records come from a
private input under build/ (`cf18.json`), never from this file.

One part, one launch (A), at the save's place, nothing moves the player. First the reads that change nothing: the
player's level and inventory, each weight row's count on the player, and `Running` of each selected quest (the probe's
silence guard stops the run at once when this first block does not answer). Then IT1's two natives calls (a container
placed at the player and emptied; AddItem, RemoveItem, RemoveAllItems, Drop, DropObject and GetContainer on it and on
the player; two armours of one body slot and a third of it not held, two weapons, added, equipped and unequipped on the
player; every test item removed at the end) and the player's inventory again. Then per weight row the console adds its
count to the player (`player.additem`), and the row's count and the player's inventory are read. Then IT1's Draws of
each leveled list case (a container of the holder base placed disabled at the player; per draw the list added N times,
the container's inventory written and emptied; the container deleted at the end), at the save's level; then the
console sets the player's level and the cases with an entry above level 1 are drawn again. No new plugin, probe
function or console verb.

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
PREREGISTRATION = "docs/cf18-preregistration.md"
PREREGISTRATION_SHA256 = "461772d6393b980d23af63127f1d43919ce98b2027335ce285c54326128a8843"
INPUTS_SHA256 = "afe5be0354bf5fdb96d2426328478c4fd5cf5f3097b17fea99f31cb1739b7814"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_NATIVES = 60000   # IT1's: each natives call, alone in its batch (half of IT1's 120 s for both)
MS_PER_DRAW = 250            # IT1's: a draw's time on the Windows bench, and a margin per call
DRAW_MARGIN_MS = 5000
WAIT_AFTER_SETLEVEL = 1500   # IT1's
WAIT_AT_END = 10000
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
WEIGHT_ABS, WEIGHT_REL = 0.01, 1e-5
NATIVE_ROLES = ("misc", "armour_a", "armour_b", "armour_unheld", "weapon_a", "weapon_b")
WEIGHT_KINDS = ("MISC", "ARMO", "ALCH")
RULES = dict(items="inventory_item_natives_v1", equip="inventory_equip_natives_v1",
             weight="inventory_carried_weight_v1", set="inventory_set_by_caller_v1",
             lists="inventory_leveled_list_v1", start="quest_start_game_enabled_v1")
ITEM_NATIVES = ("AddItem", "RemoveItem", "RemoveAllItems", "GetContainer")
EQUIP_NATIVES = ("EquipItem", "UnequipItem")
# Judged cases a rule needs to be confirmed (fixed before the run); a natives rule needs each of its natives read.
MIN = dict(weight=5, set=5, lists=6, draws=50, start=30)
SAFE = ("open", "mark", "player", "inventory", "holds", "running")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,15}")
ADDITEM = re.compile(r"player\.additem ([0-9a-f]{8}) ([0-9]{1,3})")
SETLEVEL = re.compile(r"player\.setlevel ([0-9]{1,3})")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_NATIVES, MS_PER_DRAW, DRAW_MARGIN_MS, WAIT_AFTER_SETLEVEL, WAIT_AT_END],
        weight_tolerance=[WEIGHT_ABS, WEIGHT_REL], native_roles=NATIVE_ROLES, weight_kinds=WEIGHT_KINDS, rules=RULES,
        item_natives=ITEM_NATIVES, equip_natives=EQUIP_NATIVES, minimums=MIN, safe=SAFE,
        routes=["probe Player, Inventory, Holds, Running (reads)",
                "probe NativesItems, NativesEquip, Draws (IT1's, version 2)",
                "console player.additem of the weight rows, player.setlevel of the second level"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, ident):
    return (inputs["plugins"][PLUGIN] << 24) | ident


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf18.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _roles(rows, what):
    roles = [r.get("role") for r in rows if isinstance(r, dict)]
    if len(roles) != len(rows) or not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) \
            or len(set(roles)) != len(roles):
        raise ValueError(f"cf18.json: {what} need distinct short roles")


def _in_scope(lists, role, seen=()):
    """The rule's determined scope (docs/cf18-preregistration.md): no list in the tree with a chance of nothing, a
    maximum count, a global, a keyword chance, an epic chance or an override name, no unknown flag bit and no
    entry whose byte 10 is set; at most 16 lists deep."""
    if role in seen or len(seen) > 16:
        return False
    l = lists[role]
    if l.get("lvld") or l.get("lvlm") or l.get("lvlg") or l.get("llkc") or l.get("lvsg") or l.get("onam") \
            or l["lvlf"] & ~7 or not l["entries"]:
        return False
    return all(not e.get("b10") and e["count"] > 0 and ("item" in e or _in_scope(lists, e["list"], seen + (role,)))
               for e in l["entries"])


def check_inputs(inputs):
    i = inputs
    if i.get("plugin") != PLUGIN or (i.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf18.json: the first master at load-order index 0")
    items, lists = i.get("items") or {}, i.get("lists") or {}
    for role, it in items.items():
        if not ROLE.fullmatch(role):
            raise ValueError("cf18.json: item roles are short words")
        _ident(it.get("id"), f"item {role}")
    n = i.get("natives") or {}
    _ident(n.get("holder"), "the natives' holder")
    if any(n.get(r) not in items for r in NATIVE_ROLES):
        raise ValueError("cf18.json: the natives name six items of the input")
    if len({items[n[r]]["id"] for r in NATIVE_ROLES}) != len(NATIVE_ROLES):
        raise ValueError("cf18.json: the natives' items are distinct")
    a, b, u = (items[n[r]] for r in ("armour_a", "armour_b", "armour_unheld"))
    if not (a.get("bod2") and a["bod2"] & b.get("bod2", 0) and a["bod2"] & u.get("bod2", 0)):
        raise ValueError("cf18.json: the three armours share a body slot bit")
    w = i.get("weights") or []
    _roles(w, "weight rows")
    for r in w:
        it = items.get(r.get("item"))
        if not it or it.get("type") not in WEIGHT_KINDS or not isinstance(it.get("weight"), (int, float)) \
                or not it["weight"] > 0 or type(r.get("count")) is not int or not 1 <= r["count"] <= 9:
            raise ValueError(f"cf18.json: {r['role']}: an item of a weighed kind with its weight, and a count of 1 to 9")
    if len(w) < MIN["weight"] or len({r["item"] for r in w}) != len(w) or {r["item"] for r in w} & {n[x] for x in NATIVE_ROLES}:
        raise ValueError("cf18.json: enough weight rows, distinct items, none of the natives'")
    _ident(i.get("holder"), "the draws' holder")
    for role, l in lists.items():
        if not ROLE.fullmatch(role):
            raise ValueError("cf18.json: list roles are short words")
        _ident(l.get("id"), f"list {role}")
        for e in l.get("entries") or []:
            if (e.get("item") not in items) if "item" in e else (e.get("list") not in lists):
                raise ValueError(f"cf18.json: list {role} names an entry the input does not hold")
    cases = i.get("cases") or []
    _roles(cases, "list cases")
    for c in cases:
        if c.get("list") not in lists or type(c.get("count")) is not int or not 1 <= c["count"] <= 10:
            raise ValueError("cf18.json: a list case names a list of the input and a count of 1 to 10")
        if not _in_scope(lists, c["list"]):
            raise ValueError(f"cf18.json: case {c['role']} lies outside the rule's determined scope")
    if len(cases) < MIN["lists"] or not set(i.get("level_cases") or []) <= {c["role"] for c in cases} \
            or type(i.get("draws")) is not int or not MIN["draws"] <= i["draws"] <= 200 \
            or type(i.get("level")) is not int or not 2 <= i["level"] <= 100:
        raise ValueError("cf18.json: the list cases, the level cases, the draws per call and the second level")
    q = i.get("qsr") or []
    _roles(q, "quests")
    for r in q:
        _ident(r.get("quest"), r["role"])
        if not isinstance(r.get("flagged"), bool):
            raise ValueError(f"cf18.json: {r['role']}: whether the quest's DNAM carries bit 0")
    if sum(r["flagged"] for r in q) < MIN["start"] or len({r["quest"] for r in q}) != len(q):
        raise ValueError("cf18.json: distinct quests, at least the minimum of them flagged")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)


def phase_start(b):
    """Reads only: the player's level and inventory, each weight row's count, Running of each quest."""
    i = b.inputs
    b.read("Player", [], question="level", at="start")
    b.read("Inventory", ["player", 0], question="inv", at="start")
    for w in i["weights"]:
        b.read("Holds", ["player", 0, PLUGIN, i["items"][w["item"]]["id"]], question="holds", role=w["role"], at="start")
    b.flush()
    for q in i["qsr"]:
        b.read("Running", [PLUGIN, q["quest"]], question="running", role=q["role"], flagged=q["flagged"])
    b.flush()


def phase_natives(b):
    i, n = b.inputs, b.inputs["natives"]
    ids = {r: i["items"][n[r]]["id"] for r in NATIVE_ROLES}
    b.call("NativesItems", [PLUGIN, n["holder"], ids["misc"]], question="natives", call="items")
    b.flush(WAIT_AFTER_NATIVES)
    b.call("NativesEquip", [PLUGIN] + [ids[r] for r in NATIVE_ROLES[1:]], question="natives", call="equip")
    b.flush(WAIT_AFTER_NATIVES)
    b.read("Inventory", ["player", 0], question="inv", at="natives")
    b.flush()


def phase_weights(b):
    i = b.inputs
    for w in i["weights"]:
        ident = i["items"][w["item"]]["id"]
        b.console(f"player.additem {load_order_id(i, ident):08x} {w['count']}")
        b.read("Holds", ["player", 0, PLUGIN, ident], question="holds", role=w["role"], at="added")
        b.read("Inventory", ["player", 0], question="inv", at=w["role"])
        b.flush()


def phase_lists(b):
    i = b.inputs
    cases = {c["role"]: c for c in i["cases"]}

    def draw(c, phase):
        b.call("Draws", [PLUGIN, i["holder"], i["lists"][c["list"]]["id"], c["count"], i["draws"]], question="draws",
               case=c["role"], draws=i["draws"], phase=phase)
        b.flush(i["draws"] * MS_PER_DRAW + DRAW_MARGIN_MS)

    for c in i["cases"]:
        draw(c, "save")
    b.console(f"player.setlevel {i['level']}", wait=WAIT_AFTER_SETLEVEL)
    b.read("Player", [], question="level", at="set")
    b.flush()
    for role in i["level_cases"]:
        draw(cases[role], f"level{i['level']}")


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, a probe call on the safe list, a natives call of the input's
    items, a Draws call of one of the input's cases, `player.additem` of a weight row's item and count, or
    `player.setlevel` to the input's second level. Nothing moves the player, loads a place, sets a stage, fires,
    places an actor or saves."""
    i = inputs or {}
    out = []
    items = i.get("items") or {}
    n = i.get("natives") or {}
    ids = {r: (items.get(n.get(r)) or {}).get("id") for r in NATIVE_ROLES}
    nat = {"nativesitems": f' "{PLUGIN.casefold()}" {n.get("holder")} {ids["misc"]}',
           "nativesequip": f' "{PLUGIN.casefold()}" ' + " ".join(str(ids[r]) for r in NATIVE_ROLES[1:])}
    draws = {f' "{PLUGIN.casefold()}" {i.get("holder")} {(i.get("lists") or {}).get(c["list"], {}).get("id")} '
             f'{c["count"]} {i.get("draws")}' for c in i.get("cases") or []}
    adds = {(f"{load_order_id(i, items[w['item']]['id']):08x}", str(w["count"])) for w in i.get("weights") or []} if i else set()
    for k, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in ("ospsnap", "qqq"):
                continue
            m = ADDITEM.fullmatch(low)
            if m:
                if m.groups() not in adds:
                    out.append(f"step {k}: an additem that is not a weight row's")
                continue
            m = SETLEVEL.fullmatch(low)
            if m:
                if int(m.group(1)) != i.get("level"):
                    out.append(f"step {k}: a level set that is not the input's second level")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {k}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) in nat:
                if m.group(2) != nat[m.group(1)]:
                    out.append(f"step {k}: a natives call that is not the input's")
            elif m.group(1) == "draws":
                if m.group(2) not in draws:
                    out.append(f"step {k}: a Draws call that is not one of the input's cases")
            elif m.group(1) not in SAFE:
                out.append(f"step {k}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF18 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    phase_start(b)
    phase_natives(b)
    phase_weights(b)
    phase_lists(b)
    b.read("Player", [], question="level", at="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF18 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, the run's expected seconds
    = waits + batches x the per-batch console cost + the launch, and the time limits: budget = expected minutes + 4,
    timeout = 60 x (budget + 4) seconds."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        minutes = math.ceil(expected / 60)
        out[p] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                      expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                      timeout_seconds=60 * (minutes + 8),
                      cases=dict(weight=len(inputs["weights"]), lists=len(inputs["cases"]) + len(inputs["level_cases"]),
                                 start=sum(q["flagged"] for q in inputs["qsr"]),
                                 controls=sum(not q["flagged"] for q in inputs["qsr"])))
    return out
