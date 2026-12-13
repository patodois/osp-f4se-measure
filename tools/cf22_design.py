# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF22 (docs/cf22.md): confirmation batch 22. Four rules of the engine read at the level-1 save with nothing changed:
the quests a new game starts (`quest_start_game_enabled_v1`, the judged set narrowed by CF18's run), what an unopened
container holds (`inventory_start_records_v1`, `inventory_unopened_container_counts_v1`) and where a placed actor
stands (`world_actor_placed_position_v1`), at points no earlier input named (docs/cf22-preregistration.md). The
predictions and criteria are fixed in docs/cf22-preregistration.md, whose SHA-256 is pinned here
(PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF22 plan when
either differs. Records come from a private input under build/ (`cf22.json`), never from this file.

One part, one launch (A), at the save's place, reads only: nothing moves the player, sets a stage, opens, places or
saves. In order (the actors first, so that the least time passes before their positions are read): RefInfo of each
persistent actor (an early check: the run stops when the first block is not answered); per container, Holds of each
fixed entry of its record and of a control item no record of the batch holds, then Inventory (the listing); QuestState
of each quest at its lowest start-up stage (0 when it has none). No new plugin, probe function or console verb.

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
PREREGISTRATION = "docs/cf22-preregistration.md"
PREREGISTRATION_SHA256 = "4cd5ab6d92a7591b3b0a1011d3c188267a30262249320d9839d67871a61ee58c"
INPUTS_SHA256 = "018dc50ad569e3d144a228c04455b0bdc23a4422fed9d1c6f8757c37f4b403db"
MASTERS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
PLUGIN = "Fallout4.esm"      # the holders, the actors and the items are the first master's
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AT_END = 10000
EARLY_TIMEOUT_MS = 60000
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
POS_TOL = (0.5, 1.0)         # an actor agrees within 0.5 units on every axis; within 1 it is reported apart
RULES = dict(start="quest_start_game_enabled_v1", records="inventory_start_records_v1",
             unopened="inventory_unopened_container_counts_v1", position="world_actor_placed_position_v1")
KINDS = ("judged", "self", "control")
# Judged cases a rule needs to be confirmed, and the disagreements that refute it (None: never refuted).
MIN = dict(start=30, records=20, unopened=12, position=20)
REFUTE_AT = dict(start=None, records=2, unopened=2, position=None)
SAFE = ("open", "mark", "refinfo", "holds", "inventory", "queststate")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,15}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AT_END],
        early=EARLY_TIMEOUT_MS, masters=MASTERS, tolerance=POS_TOL, rules=RULES, kinds=KINDS, minimums=MIN,
        refute_at=REFUTE_AT, safe=SAFE,
        routes=["probe RefInfo, Holds, Inventory, QuestState (reads only)"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def _ident(value, what):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 < value < 1 << 24:
        raise ValueError(f"cf22.json: {what}: a form ID within its plugin")
    return value


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"cf22.json: {what}: distinct roles")


def check_inputs(inputs):
    """The private input's shape; a ValueError names the first fault."""
    i = inputs
    if i.get("plugins") != {p: n for n, p in enumerate(MASTERS)} or i.get("plugin") != PLUGIN:
        raise ValueError("cf22.json: the seven masters in load order, the holders' plugin the first")
    q, c, a = i.get("quests") or [], i.get("containers") or [], i.get("actors") or []
    _roles(q + c + a, "quests, containers and actors")
    for r in q:
        if r.get("plugin") not in MASTERS or r.get("kind") not in KINDS:
            raise ValueError(f"cf22.json: {r['role']}: a master and a kind ({', '.join(KINDS)})")
        _ident(r.get("quest"), r["role"])
        if r["flagged"] is not (r["kind"] != "control") or not isinstance(r.get("startup"), bool) or \
                not isinstance(r.get("stage"), int) or not 0 <= r["stage"] < 1 << 16 or \
                (not r["startup"] and r["stage"] != 0):
            raise ValueError(f"cf22.json: {r['role']}: flagged unless a control; its lowest start-up stage or 0")
    if len({(r["plugin"], r["quest"]) for r in q}) != len(q):
        raise ValueError("cf22.json: distinct quests")
    if sum(r["kind"] == "judged" for r in q) < MIN["start"]:
        raise ValueError("cf22.json: at least the minimum of judged quests")
    ctrl = _ident(i.get("control_item"), "control_item")
    for r in c:
        _ident(r.get("ref"), r["role"])
        fixed = r.get("fixed") or []
        if not fixed or len({e["item"] for e in fixed}) != len(fixed) or \
                not all(isinstance(e.get("count"), int) and 0 < e["count"] < 1000 for e in fixed):
            raise ValueError(f"cf22.json: {r['role']}: distinct fixed entries with positive counts")
        for e in fixed:
            if _ident(e["item"], r["role"]) == ctrl:
                raise ValueError(f"cf22.json: {r['role']}: a record holds the control item")
        if not isinstance(r.get("lists"), int) or r["lists"] < 0:
            raise ValueError(f"cf22.json: {r['role']}: the count of its record's leveled entries")
    if len({r["ref"] for r in c}) != len(c) or sum(len(r["fixed"]) for r in c) < MIN["records"] or len(c) < MIN["unopened"]:
        raise ValueError("cf22.json: distinct containers, enough fixed entries and containers for the minimums")
    for r in a:
        _ident(r.get("ref"), r["role"])
        p = r.get("pos")
        if not (isinstance(p, list) and len(p) == 3 and all(isinstance(x, (int, float)) and abs(x) < 1e6 for x in p)):
            raise ValueError(f"cf22.json: {r['role']}: its record's position")
    if len({r["ref"] for r in a}) != len(a) or len(a) < MIN["position"]:
        raise ValueError("cf22.json: distinct actors, at least the minimum")
    if {r["ref"] for r in a} & {r["ref"] for r in c}:
        raise ValueError("cf22.json: an actor is not a container")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def check(self, **step):
        """An early check (run_experiment.py): after the block before it."""
        self.flush()
        self.text.append(step)


def phase_actors(b):
    i = b.inputs
    first = []
    for r in i["actors"]:
        tag = b.read("RefInfo", [PLUGIN, r["ref"]], question="actor", role=r["role"],
                     expect_ref=load_order_id(i, PLUGIN, r["ref"]), pos=r["pos"])
        if len(first) < BLOCK:
            first.append(tag)
        if len(first) == BLOCK and not b.pending:
            b.check(assert_answered=dict(tags=list(first), timeout_ms=EARLY_TIMEOUT_MS))
            first.append(None)
    b.flush()


def phase_containers(b):
    i = b.inputs
    for c in i["containers"]:
        for e in c["fixed"]:
            b.read("Holds", [PLUGIN, c["ref"], PLUGIN, e["item"]], question="holds", container=c["role"],
                   item=load_order_id(i, PLUGIN, e["item"]), count=e["count"])
        b.read("Holds", [PLUGIN, c["ref"], PLUGIN, i["control_item"]], question="holds", container=c["role"],
               item=load_order_id(i, PLUGIN, i["control_item"]), count=0, control=True)
        b.read("Inventory", [PLUGIN, c["ref"]], question="listing", container=c["role"],
               fixed=[load_order_id(i, PLUGIN, e["item"]) for e in c["fixed"]])
    b.flush()


def phase_quests(b):
    for q in b.inputs["quests"]:
        b.read("QuestState", [q["plugin"], q["quest"], q["stage"]], question="quest", role=q["role"], kind=q["kind"],
               startup=q["startup"])
    b.flush()


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, the quit or a probe call on the safe list (reads only): nothing
    moves the player, loads a place, sets a stage or a value, opens, places, fires, equips or saves."""
    out = []
    for k, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in ("ospsnap", "qqq"):
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {k}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {k}: probe function {m.group(1)} is not on the safe list")
    return out


def assemble(items):
    """Steps from the builder's lines and early-check steps, in order (CF17's splice)."""
    st, seg = [], []
    for t in items + [None]:
        if isinstance(t, str):
            seg.append(t)
            continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n")
            seg = []
        if t is not None:
            st.append(t)
    if [k for k, x in enumerate(st) if x.get("quit")] != [len(st) - 1]:
        raise ValueError("CF22: one quit at the end")
    return st


def steps(part, inputs, log):
    """(steps, reads) of part A; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF22 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    phase_actors(b)
    phase_containers(b)
    phase_quests(b)
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = assemble(b.text)
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF22 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, cases per rule, batches, the waits' minutes, the run's
    expected seconds = waits + batches x the per-batch console cost + the launch, and the time limits: budget =
    expected minutes + 4, timeout = 60 x (budget + 4) seconds. An early check that holds costs no time."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    expected = wait_seconds(st) + batch_cost * batches + launch
    minutes = math.ceil(expected / 60)
    q = inputs["quests"]
    cases = dict(start=sum(r["kind"] == "judged" for r in q), records=sum(len(c["fixed"]) + 1 for c in inputs["containers"]),
                 unopened=len(inputs["containers"]), position=len(inputs["actors"]),
                 self=sum(r["kind"] == "self" for r in q), controls=sum(r["kind"] == "control" for r in q))
    return dict(A=dict(reads=len(reads), cases=cases, batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                       expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                       timeout_seconds=60 * (minutes + 8)))
