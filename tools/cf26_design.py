# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF26 (docs/cf26.md): confirmation batch 26, the four pending rules the probe's revision 4 reaches
(docs/probe-reads.md), first on Linux under Proton (observations, labelled by platform), then on native Windows, which
decides. One launch from the level-1 test save, never saved. Rules, rows and decisions are fixed in
docs/cf26-preregistration.md, pinned here by its SHA-256 with the private input's (`cf26.json`, never this file).

- K4, the known cases, first: at the save's place, the probe's refusals (ActivationSet and KeywordRemove on the
  player) and its answer for a form ID with no record (Activation, Furniture); in the first cell, SitState of a
  reference that is not an actor. Inside each cell, the known halves of the rule reads: a reference read in a cell
  that landed is loaded (Activation), and the first KeywordRemove's `before` and `base` are the base's own keywords
  (vm_keyword_records_v1, supported).
- R, K4 and then the rules in one launch: `vm_activation_blocked_state_v1`, `vm_furniture_in_use_v1`,
  `vm_sit_state_v2` (seats and wall leans), `vm_sit_state_sleep_v1` (sleeping furniture, suggested by explore-33: judged
  on new rows only) and `vm_keyword_runtime_v1` (its RemoveKeyword half), at interior cells only, the player's rads
  read (Values) when each cell lands and when its reads end, its health when each cell lands and when its reads end. Empty cells (no placed actor): Activation of the listed
  references, Furniture of every furniture reference, KeywordRemove of a keyword the base lacks (controls) and of one
  it carries (targets); then BlockActivation(true) of the listed targets, Activation again, the targets' KeywordRemove
  again; then BlockActivation(false) of the same targets (the restore, in the same cell), Activation again.
  Inhabited cells (version 2): each listed actor's pose (Angle names its cell) with its SitState; Furniture and the pose
  of every listed furniture reference; each actor's SitState again with its pose; each actor's combat state (Combat,
  reported: which actors fight the player).
- K4 alone is a short launch of the save's place reads (a check of the probe's new calls before R).

What changes the game: ActivationSet (BlockActivation on listed targets, each blocked then unblocked in its cell) and
KeywordRemove (RemoveKeyword on listed targets of a keyword named by no condition and no script property in the
master); the player's health raised for the run. The run never saves (no save command passes the safety check), so
every change ends with the game process and the next run loads the same test save.
"""
import hashlib
import json
import math
import re

import cf7_design
import cf21_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 2
PARTS = ("R", "K4")
PREREGISTRATION = "docs/cf26-preregistration.md"
PREREGISTRATION_SHA256 = "ac010822872644a92b35dea16ee09d04a52bec85ab5fa65e5aa3cfa7f970be7c"
INPUTS_SHA256 = "d6df7fa53a8837f12d0b312bd9c11c3ac0b25b68bb4a123135edef6dc6acaa24"
PLUGIN = "Fallout4.esm"
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_LOAD = 120000     # CF21's: a cell load, then the plugin's snapshot
WAIT_AT_END = 10000
WAIT_AFTER_SET = 5000        # CF21's lock change wait, for a block or a keyword change
CELL_HEALTH = 100000         # CF21 part W's: the player's health base for the run
HEALTH_AV = 0x2D4            # the health actor value's form ID in the first master
RADS_AV = 0x2E1              # the rads actor value's form ID in the first master
MIN_ROWS = 8                 # judged targets and judged controls per rule
MIN_SIT = 3                  # judged sitting and judged standing actors (SitState), occupied furniture
MIN_SLEEP = 3                # judged new actors in sleeping furniture (vm_sit_state_sleep_v1)
IN_IT = 64                   # an actor is in a furniture reference it names when both its poses are this close (units)
CLASSES = ("seat", "lean", "sleep", "other")
BATCH_COST_S = 8
LAUNCH_S = 300
SAFE = ("open", "mark", "player", "angle", "values", "activation", "furniture", "sitstate", "activationset",
        "keywordremove", "combat")
PROBE_CALL = cf7_design.PROBE_CALL
EDID = re.compile(r"[A-Za-z0-9_]{1,64}")
ROLE = dict(activation="a", furniture="f", actors="s", keywords="k")


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CONSOLE,
        WAIT_AFTER_LOAD, WAIT_AT_END, WAIT_AFTER_SET], cost=[BATCH_COST_S, LAUNCH_S], health=[CELL_HEALTH, HEALTH_AV],
        rads=RADS_AV, min_rows=MIN_ROWS, min_sit=MIN_SIT, min_sleep=MIN_SLEEP, in_it=IN_IT, classes=CLASSES,
        safe=SAFE), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _id(x):
    return type(x) is int and 0 < x < 0x01000000


def check_inputs(inputs):
    if inputs.get("plugin") != PLUGIN or (inputs.get("plugins") or {}).get(PLUGIN) != 0:
        raise ValueError("cf26.json: the first master at load order 0")
    if not EDID.fullmatch(inputs.get("health") or ""):
        raise ValueError("cf26.json: the health actor value's name")
    if not _id(inputs.get("missing")) or not _id(inputs.get("nonactor")):
        raise ValueError("cf26.json: a form ID with no record and a reference that is not an actor")
    cells = inputs.get("cells")
    if not cells:
        raise ValueError("cf26.json: the cells")
    roles, ids, places = set(), set(), set()
    for c in cells:
        if not _id(c.get("cell")) or c["cell"] in places or not EDID.fullmatch(c.get("coc") or "") \
                or c.get("kind") not in ("empty", "inhabited"):
            raise ValueError("cf26.json: a cell has a unique ID, its editor ID and its kind (empty or inhabited)")
        places.add(c["cell"])
        for section, prefix in ROLE.items():
            for r in c.get(section) or []:
                if r.get("role") in roles or not re.fullmatch(prefix + r"[0-9]{2,3}", r.get("role", "")) or not _id(r.get("id")):
                    raise ValueError(f"cf26.json: a {section} row has a unique role {prefix}NN or {prefix}NNN and a reference")
                roles.add(r["role"])
        if c["kind"] == "empty":
            if c.get("actors"):
                raise ValueError("cf26.json: an empty cell lists no actor")
            for r in c.get("activation") or []:
                if type(r.get("set")) is not bool:
                    raise ValueError("cf26.json: an activation row says whether it is a target")
            for r in c.get("keywords") or []:
                if not (_id(r.get("kw")) and _id(r.get("control"))) or r["kw"] == r["control"]:
                    raise ValueError("cf26.json: a keyword row has its keyword and a control keyword, distinct")
            mine = [r["id"] for s in ("activation", "keywords") for r in c.get(s) or []]
            if len(set(mine)) != len(mine) or ids & set(mine):
                raise ValueError("cf26.json: a changed or read reference is listed once (activation or keywords)")
            ids |= set(mine)
        elif c.get("activation") or c.get("keywords") or not c.get("actors"):
            raise ValueError("cf26.json: an inhabited cell lists actors only, with its furniture")
        elif type(c.get("new")) is not bool or any(type(r.get("new")) is not bool for s in ("actors", "furniture")
                                                   for r in c.get(s) or []) \
                or any(r.get("class") not in CLASSES for r in c.get("furniture") or []):
            raise ValueError("cf26.json: an inhabited cell, its actors and its furniture say whether they are new (not "
                             "read in explore-33), and each furniture row its class")
    first = cells[0]
    if first["kind"] != "empty" or not first.get("keywords") or inputs["nonactor"] not in [r["id"] for r in first.get("furniture") or []]:
        raise ValueError("cf26.json: the first cell is empty, has keyword rows and holds the reference that is not an actor")


class _Builder(cf21_design._Builder):
    pass


def rads(b, at, cell=None):
    b.read("Values", ["player", 0, PLUGIN, RADS_AV], question="rads", at=at, cell=cell)


def k4_save(b):
    """K4's reads at the save's place, the first answered before anything else is sent."""
    i = b.inputs
    first = i["cells"][0]["keywords"][0]
    b.read("Player", [], question="level", at="start")
    tag = b.read("ActivationSet", ["player", 0, 0], question="k4", what="refuse_activationset")
    b.assert_answered([tag])
    b.read("KeywordRemove", ["player", 0, PLUGIN, first["kw"]], question="k4", what="refuse_kwremove")
    b.read("Activation", [PLUGIN, i["missing"]], question="k4", what="missing_activation")
    b.read("Furniture", [PLUGIN, i["missing"]], question="k4", what="missing_furniture")
    b.read("SitState", ["player", 0], question="sit", role="player", sweep=0)
    rads(b, "start")


def empty_cell(b, c, first):
    acts, kws = c.get("activation") or [], c.get("keywords") or []
    targets = [r for r in acts if r["set"]]
    if first:
        b.read("SitState", [PLUGIN, b.inputs["nonactor"]], question="k4", what="nonactor_sitstate", cell=c["cell"])

    def activation(phase):
        for r in acts:
            b.read("Activation", [PLUGIN, r["id"]], question="activation", role=r["role"], set=r["set"], phase=phase,
                   cell=c["cell"])

    activation(0)
    for r in c.get("furniture") or []:
        b.read("Furniture", [PLUGIN, r["id"]], question="furniture", role=r["role"], kind="empty", cell=c["cell"])
    for r in kws:
        b.read("KeywordRemove", [PLUGIN, r["id"], PLUGIN, r["control"]], question="kwremove", role=r["role"],
               what="control", step=0, cell=c["cell"])
    for r in kws:
        b.read("KeywordRemove", [PLUGIN, r["id"], PLUGIN, r["kw"]], question="kwremove", role=r["role"],
               what="target", step=0, cell=c["cell"])
    b.flush(WAIT_AFTER_SET)
    for block in (1, 0):
        for r in targets:
            b.read("ActivationSet", [PLUGIN, r["id"], block], question="activationset", role=r["role"], block=block,
                   cell=c["cell"])
        b.flush(WAIT_AFTER_SET)
        activation(1 if block else 2)
        if block:
            for r in kws:
                b.read("KeywordRemove", [PLUGIN, r["id"], PLUGIN, r["kw"]], question="kwremove", role=r["role"],
                       what="target", step=1, cell=c["cell"])
        b.flush()


def inhabited_cell(b, c):
    """Each actor's pose and SitState side by side (sweep 0), every furniture reference's Furniture and pose, each
    actor's SitState and pose again (sweep 1), then each actor's combat state."""
    actors, new = c["actors"], c["new"]
    for r in actors:
        b.read("Angle", [PLUGIN, r["id"]], question="actorcell", role=r["role"], sweep=0, cell=c["cell"])
        b.read("SitState", [PLUGIN, r["id"]], question="sit", role=r["role"], sweep=0, new=r["new"], cell=c["cell"])
    for r in c.get("furniture") or []:
        b.read("Furniture", [PLUGIN, r["id"]], question="furniture", role=r["role"], kind="inhabited",
               klass=r["class"], new=r["new"], cell=c["cell"])
        b.read("Angle", [PLUGIN, r["id"]], question="furnpose", role=r["role"], cell=c["cell"])
    for r in actors:
        b.read("SitState", [PLUGIN, r["id"]], question="sit", role=r["role"], sweep=1, new=r["new"], cell=c["cell"])
        b.read("Angle", [PLUGIN, r["id"]], question="pose", role=r["role"], sweep=1, cell=c["cell"])
    for r in actors:
        b.read("Combat", [PLUGIN, r["id"]], question="combat", role=r["role"], cell=c["cell"], new=new)
    b.flush()


def part_k4(b):
    k4_save(b)
    b.read("Player", [], question="level", at="end")


def part_r(b):
    h = b.inputs["health"]
    k4_save(b)
    b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000")
    b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="raised")
    b.flush()
    for n, c in enumerate(b.inputs["cells"]):
        b.console(f"player.restoreav {h} 1000000")
        b.load(f"coc {c['coc']}")
        tag = b.read("Angle", ["player", 0], question="landed", cell=c["cell"])
        if n == 0:
            b.assert_answered([tag])
        rads(b, "landed", c["cell"])
        b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="landed", cell=c["cell"])
        if c["kind"] == "empty":
            empty_cell(b, c, n == 0)
        else:
            inhabited_cell(b, c)
        rads(b, "cell_end", c["cell"])
        b.read("Values", ["player", 0, PLUGIN, HEALTH_AV], question="health", at="cell_end", cell=c["cell"])
    b.read("Player", [], question="level", at="end")


def _allowed(inputs, part):
    """(console lines, ActivationSet argument strings, KeywordRemove argument strings, Values argument strings) the
    part may send, case folded."""
    i, q = inputs, f'"{PLUGIN.casefold()}"'
    h = (i.get("health") or "health").casefold()
    cells = i.get("cells") or []
    console = {"ospsnap", "qqq"}
    sets, kws = {' "player" 0 0'}, set()
    first = ((cells[0].get("keywords") or [{}])[0] if cells else {}).get("kw")
    kws.add(f' "player" 0 {q} {first}')
    values = {f' "player" 0 {q} {RADS_AV}'}
    if part == "R":
        console |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"} | {
            f"coc {c['coc']}".casefold() for c in cells}
        values.add(f' "player" 0 {q} {HEALTH_AV}')
        for c in cells:
            sets |= {f" {q} {r['id']} {n}" for r in c.get("activation") or [] if r["set"] for n in (0, 1)}
            kws |= {f" {q} {r['id']} {q} {r[k]}" for r in c.get("keywords") or [] for k in ("kw", "control")}
    return console, sets, kws, values


def safety(step_list, part="R", inputs=None):
    """Every console command is the plugin's snapshot, `qqq`, the player's health set to CELL_HEALTH or restored, a
    load of a cell the input names, or a probe call on the safe list: ActivationSet only of a listed target (block 1 or
    0) or the player's refusal row (0); KeywordRemove only of a listed reference with its listed keyword or control, or
    the player's refusal row; Values only of the player's rads or health."""
    console, sets, kws, values = _allowed(inputs or {}, part)
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in console:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "activationset" and m.group(2) not in sets:
                out.append(f"step {n}: ActivationSet of a reference or a value the input does not list")
            elif m.group(1) == "keywordremove" and m.group(2) not in kws:
                out.append(f"step {n}: KeywordRemove of a reference or a keyword the input does not list")
            elif m.group(1) == "values" and m.group(2) not in values:
                out.append(f"step {n}: Values other than the player's rads or health")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF26 part is R or K4 (design version 2)")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    dict(R=part_r, K4=part_k4)[part](b)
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
        raise ValueError(f"CF26 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts (no names), as CF21's."""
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
