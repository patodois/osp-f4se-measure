# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF7 (docs/cf7.md): confirmation batch 7. Part A confirms, at points no earlier input named, the nine pending rules
EX1's B3R reads supported on macOS under Wine (initial enable flags, enable-parent chains, globals, placed
positions); part B is the first judged measurement of three container readings CF6 left inconclusive (a parse of
the placed copies' form IDs, repaired after CF6; the probe and the route are CF6's), at container bases no earlier
input named. The predictions and criteria are fixed in docs/cf7-preregistration.md, whose SHA-256 is pinned here
(PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF7 plan when
either differs. Records come from a private input under build/ (`cf7.json`), never from this file. Nothing new in
the plugin or the probe.

- A (reads only, at the save's place, no console change): the probe's RefInfo of persistent references (initially
  disabled or enabled by their record flag), of enable parents each followed by their children, and GlobalValue
  of globals, in blocks of BLOCK calls closed by a mark (EX1's B3R route).
- B (placed copies only): COPIES copies of each templated base and CONTROL_COPIES of each fixed-only base, each
  placed at the player, read after one second and deleted (the probe's InventoryPlaced, CF6's route), one a batch.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import cf6_design
import pk1_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
PREREGISTRATION = "docs/cf7-preregistration.md"
PREREGISTRATION_SHA256 = "f828f92bdf04693b4a2ecd52d425afe3ca00d21c840a9100f26a19a25bb66dff"
INPUTS_SHA256 = "88c3c5dc3702b911e510bff8b2faac50ce7471b6eee76bf1c0cc13acc6c930b6"
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
BLOCK = 8                    # probe calls in one block of part A (EX1's)
WAIT_PER_CALL = 2500         # EX1's: the slowest probe call seen on the benches, per call of a block
WAIT_AFTER_OPEN = 2000
WAIT_PER_COPY = 4000         # CF6's: InventoryPlaced waits one second before it reads
WAIT_PER_READ = 6000         # CF6's: one container read, alone in its batch
WAIT_AT_END = 10000
COPIES = 8                   # placed copies of each templated base (CF6's)
CONTROL_COPIES = 4           # placed copies of each fixed-only base
ROLES_B = ("n1", "n2", "n3", "c1", "c2")
POS_TOL = 0.5                # EX1's: a read position against its record's, on every axis
GLOBAL_ABS, GLOBAL_REL = 1e-3, 1e-5
WEIGHT_TOL = 0.01            # CF6's
MIN = dict(flags=16, flag_class=8, xesp=20, xesp_separating=8, xesp_opposite=6, globals=24, positions=24,
           listings=16, copies=6, control=6)
RULES_A = dict(flag="vm_host_is_disabled_flag_v1", chain="vm_host_is_disabled_chain_v1",
               follows="xesp_child_follows_parent_v1", initial="xesp_initial_state_chain_v1",
               opposite="xesp_flag_bit0_opposite_v1", own="xesp_child_own_flag_ignored_v1",
               globals="vm_host_global_fltv_v1", placed="world_placed_position_v1",
               natives="world_position_natives_v1")
RULES_B = dict(listing=cf6_design.RULES["listing"], copies=cf6_design.RULES["copies"],
               control=cf6_design.RULES["control"])
SAFE_A = ("open", "mark", "player", "refinfo", "globalvalue")
SAFE_B = ("open", "mark", "player", "inventoryplaced")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_PER_COPY, WAIT_PER_READ, WAIT_AT_END], copies=COPIES, control_copies=CONTROL_COPIES, roles_b=ROLES_B,
        tolerances=[POS_TOL, GLOBAL_ABS, GLOBAL_REL, WEIGHT_TOL], minimums=MIN, rules_a=RULES_A, rules_b=RULES_B,
        safe_a=SAFE_A, safe_b=SAFE_B, routes=["ex1 B3R RefInfo and GlobalValue", "probe InventoryPlaced"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- inputs

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf7.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"cf7.json: {what} need distinct short roles")


def _ref(inputs, row):
    if row.get("plugin") not in inputs["plugins"]:
        raise ValueError(f"cf7.json: {row.get('role')}: a plugin of the load order")
    _ident(row.get("ref"), row["role"])
    if len(row.get("pos") or []) != 3 or not all(map(_number, row["pos"])) or not isinstance(row.get("kind"), str):
        raise ValueError(f"cf7.json: {row['role']}: its record's position and its base's kind")


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf7.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if part == "A":
        return check_a(inputs)
    return check_b(inputs)


def check_a(inputs):
    a = inputs.get("a") or {}
    flags, parents, xesp, globs = (a.get(k, []) for k in ("flag_refs", "parents", "xesp", "globals"))
    _roles(flags, "flag references"); _roles(parents, "parents"); _roles(xesp, "children"); _roles(globs, "globals")
    if not isinstance(inputs.get("pos_kinds"), list):
        raise ValueError("cf7.json: pos_kinds lists the base kinds whose positions are judged")
    for f in flags + parents:
        _ref(inputs, f)
        if f.get("flag") not in (0, 1):
            raise ValueError(f"cf7.json: {f['role']}: flag 0 or 1")
    if min(sum(f["flag"] for f in flags), sum(1 - f["flag"] for f in flags)) < MIN["flag_class"]:
        raise ValueError("cf7.json: too few references of one flag class")
    by = {p["role"]: p for p in parents}
    for x in xesp:
        _ref(inputs, x)
        if x.get("parent") not in by or by[x["parent"]]["plugin"] != x["plugin"]:
            raise ValueError(f"cf7.json: {x['role']}: a parent listed, in the child's plugin")
        if any(x.get(k) not in (0, 1) for k in ("opposite", "own_flag")) or (x["xesp_flags"] & 1) != x["opposite"]:
            raise ValueError(f"cf7.json: {x['role']}: opposite is bit 0 of the stored flags, own_flag 0 or 1")
    if {x["parent"] for x in xesp} != set(by):
        raise ValueError("cf7.json: every parent has a child")
    sep = [x for x in xesp if (by[x["parent"]]["flag"] ^ x["opposite"]) != x["own_flag"]]
    if (len(xesp) < MIN["xesp"] or len(sep) < MIN["xesp_separating"] or
            sum(x["opposite"] for x in xesp) < MIN["xesp_opposite"]):
        raise ValueError("cf7.json: too few children, or too few that tell the chain from their own flag")
    for g in globs:
        if g.get("plugin") not in inputs["plugins"]:
            raise ValueError(f"cf7.json: {g.get('role')}: a plugin of the load order")
        _ident(g.get("id"), g["role"])
        if not _number(g.get("fltv")) or g.get("constant") not in (0, 1):
            raise ValueError(f"cf7.json: {g['role']}: its stored value and constant flag")
    if len(globs) < MIN["globals"]:
        raise ValueError("cf7.json: too few globals")
    return inputs


def check_b(inputs):
    cs = inputs.get("containers")
    if not isinstance(cs, list) or [c.get("role") for c in cs] != list(ROLES_B):
        raise ValueError("cf7.json: containers names " + ", ".join(ROLES_B) + " in this order")
    for c in cs:
        if c.get("plugin") not in inputs["plugins"]:
            raise ValueError(f"cf7.json: container {c['role']} needs its plugin")
        _ident(c.get("base"), c["role"])
        if not c.get("fixed"):
            raise ValueError(f"cf7.json: container {c['role']} lists its record's entries")
        for e in c["fixed"]:
            if not (type(e.get("id")) is int and type(e.get("count")) is int and e["count"] > 0 and
                    isinstance(e.get("templated"), bool)):
                raise ValueError(f"cf7.json: an entry of {c['role']} needs id, count and templated")
        templated = any(e["templated"] for e in c["fixed"])
        if templated != c["role"].startswith("n"):
            raise ValueError(f"cf7.json: {c['role']}: n roles hold a templated entry, c roles none")
        if not templated and not all(_number(e.get("weight")) and type(e.get("value")) is int for e in c["fixed"]):
            raise ValueError(f"cf7.json: fixed-only {c['role']} needs every entry's weight and value")
    return inputs


def fixed_sums(c):
    """(weight, value) of the record's entries, or (None, None) when an entry's weight or value is not in the input
    (a templated holder's sums are reported only)."""
    if any(not _number(e.get("weight")) or type(e.get("value")) is not int for e in c["fixed"]):
        return None, None
    return cf6_design.fixed_sums(c)


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0

    call = pk1_design._Builder.call
    wait = pk1_design._Builder.wait

    def flush(self, wait=None):
        if not self.pending:
            return
        n = self.pending
        pk1_design._Builder.flush(self, wait if wait is not None else max(probe_wait(n + 1), WAIT_PER_CALL * (n + 1)))

    def read(self, function, arguments, **meaning):
        tag = self.call(function, arguments, **meaning)
        if self.pending >= BLOCK:
            self.flush()
        return tag


def part_a(b):
    i, a = b.inputs, b.inputs["a"]
    kinds = set(i["pos_kinds"])

    def ref(question, row, **more):
        b.read("RefInfo", [row["plugin"], row["ref"]], question=question, role=row["role"],
               expect_ref=load_order_id(i, row["plugin"], row["ref"]),
               pos=row["pos"] if row["kind"] in kinds else None, **more)

    for f in a["flag_refs"]:
        ref("flag", f, flag=f["flag"])
    for p in a["parents"]:
        ref("parent", p, flag=p["flag"])
        for x in a["xesp"]:
            if x["parent"] == p["role"]:
                ref("child", x, parent=p["role"], parent_flag=p["flag"], opposite=x["opposite"],
                    own_flag=x["own_flag"])
    for g in a["globals"]:
        b.read("GlobalValue", [g["plugin"], g["id"]], question="global", role=g["role"], fltv=g["fltv"],
               constant=g["constant"])
    b.flush()


def part_b(b):
    for c in b.inputs["containers"]:
        w, v = fixed_sums(c)
        for k in range(COPIES if c["role"].startswith("n") else CONTROL_COPIES):
            b.call("InventoryPlaced", [c["plugin"], c["base"]], question="copy", container=c["role"], copy=k,
                   w_fixed=w, v_fixed=v, entries=len(c["fixed"]))
            b.flush(WAIT_PER_COPY + WAIT_PER_READ)


PROBE_CALL = cf6_design.PROBE_CALL


def safety(step_list, part):
    """Every console command is the plugin's snapshot or a probe call on the part's safe list: part A only reads
    (RefInfo, GlobalValue); part B places one copy of a container's base at the player, reads it and deletes it.
    Nothing sets a value, places an actor, moves the player, loads a place, fires, equips or saves."""
    safe = SAFE_A if part == "A" else SAFE_B
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            if c == "ospsnap":
                continue
            m = PROBE_CALL.fullmatch(c.casefold())
            if not m:
                out.append(f"step {n}: a console command that is not a probe call: {c.split(' ')[0]}")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF7 part is A or B")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    (part_a if part == "A" else part_b)(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part)
    if refused:
        raise ValueError(f"CF7 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names): reads, the waits' minutes, and with PK1's per-batch
    overhead (console typing, opening and closing)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "wait_ms" in s)
        over = pk1_design.BATCH_OVERHEAD_S * batches
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60), batches=batches,
                      expected_minutes=math.ceil((wait_seconds(st) + over) / 60))
    return out
