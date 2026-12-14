# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF25 (docs/cf25.md): confirmation batch 25. Where a placed actor stands at the level-1 save with nothing changed,
by the kind of AI package its records give it (`world_actor_placed_position_v2`, written after CF22's data), at
actors no earlier input named (docs/cf25-preregistration.md); and, reported only, what an actor of a templated base
holds of its own record's fixed entries. The predictions and criteria are fixed in docs/cf25-preregistration.md,
whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to
prepare a CF25 plan when either differs. Records come from a private input under build/ (`cf25.json`), never from
this file.

One part, one launch (A), at the save's place, reads only: nothing moves the player, sets a stage, opens, places or
saves. In order: RefInfo of each actor, the judged ones first (an early check: the run stops when the first block is
not answered); then per holder, Holds of each fixed entry of its base's record and of a control item none holds. No
new plugin, probe function or console verb.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf7_design
from cf22_design import _Builder, assemble, wait_seconds
from situation import probe_command

VERSION = 1
PARTS = ("A",)
PREREGISTRATION = "docs/cf25-preregistration.md"
PREREGISTRATION_SHA256 = "6e00617d9b2d213f248de5789e40faaa297a6a67a71bc17aff722624b2950aa7"
INPUTS_SHA256 = "dbaada34b8b6ac82ad04eb384f420e93599be97af7a6303eef3faa2ba2f4c604"
MASTERS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AT_END = 10000
EARLY_TIMEOUT_MS = 60000
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
POS_TOL = (0.5, 1.0)         # an actor agrees within 0.5 units on every axis; within 1 it is reported apart
RULES = dict(position="world_actor_placed_position_v2")
PACKAGES = ("none", "travel", "master")      # judged: none and travel; master is reported
JUDGED_PACKAGES = ("none", "travel")
MIN = dict(position=8)
REFUTE_AT = dict(position=2)
SAFE = ("open", "mark", "refinfo", "holds")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,15}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AT_END],
        early=EARLY_TIMEOUT_MS, masters=MASTERS, tolerance=POS_TOL, rules=RULES, packages=PACKAGES,
        judged=JUDGED_PACKAGES, minimums=MIN, refute_at=REFUTE_AT, safe=SAFE,
        routes=["probe RefInfo, Holds (reads only)"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def _ident(value, what):
    if not isinstance(value, int) or isinstance(value, bool) or not 0 < value < 1 << 24:
        raise ValueError(f"cf25.json: {what}: a form ID within its plugin")
    return value


def _form(row, key, what):
    if row.get("plugin" if key is None else key) not in MASTERS:
        raise ValueError(f"cf25.json: {what}: one of the seven masters")


def check_inputs(inputs):
    """The private input's shape; a ValueError names the first fault."""
    i = inputs
    if i.get("plugins") != {p: n for n, p in enumerate(MASTERS)}:
        raise ValueError("cf25.json: the seven masters in load order")
    a, h = i.get("actors") or [], i.get("holders") or []
    roles = [r.get("role") for r in a + h]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError("cf25.json: actors and holders: distinct roles")
    for r in a:
        _form(r, None, r["role"])
        _ident(r.get("ref"), r["role"])
        p = r.get("pos")
        if not (isinstance(p, list) and len(p) == 3 and all(isinstance(x, (int, float)) and abs(x) < 1e6 for x in p)):
            raise ValueError(f"cf25.json: {r['role']}: its record's position")
        if r.get("package") not in PACKAGES or r.get("judged") is not (r["package"] in JUDGED_PACKAGES):
            raise ValueError(f"cf25.json: {r['role']}: a package kind ({', '.join(PACKAGES)}), judged unless master")
    if len({(r["plugin"], r["ref"]) for r in a}) != len(a):
        raise ValueError("cf25.json: distinct actors")
    if sum(r["judged"] for r in a) < MIN["position"]:
        raise ValueError("cf25.json: at least the minimum of judged actors")
    order = [r["judged"] for r in a]
    if order != sorted(order, reverse=True):
        raise ValueError("cf25.json: the judged actors first")
    c = i.get("control_item") or {}
    _form(c, None, "control_item")
    _ident(c.get("item"), "control_item")
    for r in h:
        _form(r, None, r["role"])
        _ident(r.get("ref"), r["role"])
        fixed = r.get("fixed") or []
        if not fixed or len({(e.get("plugin"), e.get("item")) for e in fixed}) != len(fixed) or \
                not all(isinstance(e.get("count"), int) and 0 < e["count"] < 1000 for e in fixed):
            raise ValueError(f"cf25.json: {r['role']}: distinct fixed entries with positive counts")
        for e in fixed:
            _form(e, None, r["role"])
            _ident(e["item"], r["role"])
            if (e["plugin"], e["item"]) == (c["plugin"], c["item"]):
                raise ValueError(f"cf25.json: {r['role']}: a record holds the control item")
        if not isinstance(r.get("template_inventory_bit"), bool) or not isinstance(r.get("shared"), int):
            raise ValueError(f"cf25.json: {r['role']}: its template flag and its entries a template holds too")
    if len({(r["plugin"], r["ref"]) for r in h}) != len(h):
        raise ValueError("cf25.json: distinct holders")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

def phase_actors(b):
    i = b.inputs
    first = []
    for r in i["actors"]:
        tag = b.read("RefInfo", [r["plugin"], r["ref"]], question="actor", role=r["role"], package=r["package"],
                     judged=r["judged"], expect_ref=load_order_id(i, r["plugin"], r["ref"]), pos=r["pos"])
        if len(first) < BLOCK:
            first.append(tag)
        if len(first) == BLOCK and not b.pending:
            b.check(assert_answered=dict(tags=list(first), timeout_ms=EARLY_TIMEOUT_MS))
            first.append(None)
    b.flush()


def phase_holders(b):
    i = b.inputs
    c = i["control_item"]
    for h in i["holders"]:
        for e in h["fixed"]:
            b.read("Holds", [h["plugin"], h["ref"], e["plugin"], e["item"]], question="holds", holder=h["role"],
                   item=load_order_id(i, e["plugin"], e["item"]), count=e["count"])
        b.read("Holds", [h["plugin"], h["ref"], c["plugin"], c["item"]], question="holds", holder=h["role"],
               item=load_order_id(i, c["plugin"], c["item"]), count=0, control=True)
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


def steps(part, inputs, log):
    """(steps, reads) of part A; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF25 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    phase_actors(b)
    phase_holders(b)
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = assemble(b.text)
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF25 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, cases, batches, the waits' minutes, the run's expected
    seconds = waits + batches x the per-batch console cost + the launch, and the time limits: budget = expected
    minutes + 4, timeout = 60 x (budget + 4) seconds. An early check that holds costs no time."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    expected = wait_seconds(st) + batch_cost * batches + launch
    minutes = math.ceil(expected / 60)
    a = inputs["actors"]
    cases = dict(position=sum(r["judged"] for r in a), reported_actors=sum(not r["judged"] for r in a),
                 holders=len(inputs["holders"]), entries=sum(len(h["fixed"]) + 1 for h in inputs["holders"]))
    return dict(A=dict(reads=len(reads), cases=cases, batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                       expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                       timeout_seconds=60 * (minutes + 8)))
