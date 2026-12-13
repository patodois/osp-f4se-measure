# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF6 (docs/cf6.md): confirmation batch 6. Part A judges the perk rank rule that PK1 left unjudged (every rank point
had one missed shot of three), with a decision rule that does not need every shot to hit; part B is a first
measurement that separates what a never-opened container's record fixes from what is drawn for it, at the
containers CF2 read on two platforms with totals that changed between the runs. The predictions and criteria are
fixed in docs/cf6-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private
input's (INPUTS_SHA256); the harness refuses to prepare a CF6 plan when either file differs. Records come from a
private input under build/ (`cf6.json`): PK1's private input as is (part A) and four containers by role (part B),
never from this file. Nothing new in the plugin or the probe.

- A (PK1's part C route: the probe's FireAt, Spawn, Setv, EfTrack and Remove, the hits script): the player's shots
  at a placed actor at resistance 0, SHOTS a point; a perk with one damage-dealt entry per rank given 1 to 5 times
  by the probe, taken once and read, taken to none; given twice by the console, read after each, removed once and
  read; controls at the start, after the takes and at the end.
- B (reads and placed copies): the four containers read where they stand (the probe's InventoryNear, CF2's route),
  then COPIES placed copies of each templated container's base and CONTROL_COPIES of the control's (the probe's
  InventoryPlaced: placed at the player, read after one second, deleted), then the four read again.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import pk1_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
# docs/cf6-preregistration.md, fixed before the run sheet existed.
PREREGISTRATION = "docs/cf6-preregistration.md"
PREREGISTRATION_SHA256 = "27bd9421f6907e22823be279710a223e9a052ac2079cbcdd91ab0bd850236a39"
# The private input build/experiments/cf6.json, fixed with the pre-registration (it names its SHA-256).
INPUTS_SHA256 = "934f616e6decaf3c734f093f39e2eee11e851335e6c6d5db3f8d75e61111ffaa"
SHOTS = 5                    # a point's shots (PK1: 3, and one miss left the point out)
MIN_HITS = 2                 # a point is judged with at least this many hits, which must agree
MISS_BELOW = 1.0             # a shot whose loss is below this missed (every candidate's loss is above 25)
RANK_GIVES = 5               # AddPerk by the probe, read after each (PK1: 3)
CONSOLE_GIVES = 2
COPIES = 8                   # placed copies of each templated container's base
CONTROL_COPIES = 3
WAIT_AFTER_OPEN = 2000
WAIT_PER_READ = 6000         # one container read, alone in its batch (CF2's)
WAIT_PER_LONG_READ = 12000   # a listing of more than LONG_LISTING entries
LONG_LISTING = 100
WAIT_PER_COPY = 4000         # InventoryPlaced waits one second before it reads
WAIT_AT_END = 10000
ROLES_B = ("t1", "t2", "t3", "f1")
RULES = dict(rank="perk_entry_rank_v1", removal="perk_remove_one_takes_all_cf6_v1",
             kept="inventory_container_draw_kept_in_run_cf6_v1", listing="inventory_container_listing_fixed_cf6_v1",
             copies="inventory_container_template_drawn_per_reference_cf6_v1",
             control="inventory_container_fixed_only_copies_cf6_v1")
SAFE_B = ("open", "mark", "player", "inventorynear", "inventoryplaced")


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, shots=SHOTS, min_hits=MIN_HITS, miss_below=MISS_BELOW,
        rank_gives=RANK_GIVES, console_gives=CONSOLE_GIVES, copies=COPIES, control_copies=CONTROL_COPIES,
        waits=[WAIT_AFTER_OPEN, WAIT_PER_READ, WAIT_PER_LONG_READ, LONG_LISTING, WAIT_PER_COPY, WAIT_AT_END],
        roles_b=ROLES_B, rules=RULES, safe_b=SAFE_B, pk1=pk1_design.design_digest(),
        routes=["pk1 part C shots", "probe InventoryNear", "probe InventoryPlaced"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def check_inputs(inputs, part):
    if part == "A":
        pk1_design.check_inputs(inputs)
        r = inputs["perks"]["rank"]
        ranks = sorted(e["rank"] for e in r["entries"] if e["point"] == 35)
        if ranks[:RANK_GIVES] != list(range(RANK_GIVES)) or any(e["fn"] != 3 or e.get("tabs") for e in r["entries"]):
            raise ValueError("cf6.json: the rank perk needs one multiply entry per rank 0 to 4 on damage dealt, no tab")
        return
    cs = inputs.get("containers")
    if not isinstance(cs, list) or sorted(c.get("role") for c in cs) != sorted(ROLES_B):
        raise ValueError("cf6.json: containers names exactly " + ", ".join(ROLES_B))
    for c in cs:
        if c.get("plugin") not in inputs.get("plugins", {}) or type(c.get("base")) is not int:
            raise ValueError(f"cf6.json: container {c.get('role')} needs its plugin and base")
        if not (isinstance(c.get("pos"), list) and len(c["pos"]) == 3 and all(type(x) is int for x in c["pos"])):
            raise ValueError(f"cf6.json: container {c['role']} needs its record position")
        for e in c.get("fixed", []):
            if not (type(e.get("id")) is int and type(e.get("count")) is int and isinstance(e.get("templated"), bool)):
                raise ValueError(f"cf6.json: an entry of {c['role']} needs id, count and templated")
        templated = any(e["templated"] for e in c["fixed"])
        if templated != (c["role"] != "f1"):
            raise ValueError(f"cf6.json: {c['role']} is {'not ' if c['role'] != 'f1' else ''}a templated holder")


def fixed_sums(c):
    """(weight, value) of the record's entries: count times the record's weight and value."""
    return (round(sum(e["count"] * e["weight"] for e in c["fixed"]), 6), sum(e["count"] * e["value"] for e in c["fixed"]))


def entries_by_form(inputs, c):
    """{load-order form ID: count} of the record's entries (CF2's IDs carry the load-order index)."""
    out = {}
    for e in c["fixed"]:
        out[e["id"]] = out.get(e["id"], 0) + e["count"]
    return out


class _ShotsBuilder(pk1_design._Builder):
    """PK1's builder with SHOTS shots a point."""

    def shots(self, case, r):
        w = self.inputs["player_weapon"]
        tags = [self.call("Setv", [2, pk1_design.AV_INDEX["dr"], r], question="setv", slot=2, av="dr", value=r),
                self.call("Setv", [2, pk1_design.AV_INDEX["health"], pk1_design.VICTIM_HEALTH], question="setv",
                          slot=2, av="health", value=pk1_design.VICTIM_HEALTH)]
        self.flush()
        self.call("FireAt", [self.plugin, w["id"], w["ammo"], SHOTS, 2], question="shots", case=case, resist=r,
                  setv=tags, shots=SHOTS, held=list(self.held[0]))
        self.cases.append(case)
        self.flush(SHOTS * pk1_design.SHOT_MS + 5000)


def part_a(b):
    b.start(pk1_design.HEALTH_B, face=True)
    b.victim()
    b.shots("control_start", 0)
    for n in range(1, RANK_GIVES + 1):
        b.give(f"rank+{n}", "rank")
        b.shots(f"rank_{n}", 0)
    b.take("rank-1", "rank")
    b.shots("rank_removed_once", 0)
    for n in range(2, RANK_GIVES + 1):
        b.take(f"rank-{n}", "rank")      # as many takes as gives: none held under any reading after these
    b.shots("control_after_takes", 0)
    for n in range(1, CONSOLE_GIVES + 1):
        b.console_perk(f"rank_console+{n}", "rank", True)
        b.shots(f"rank_console_{n}", 0)
    b.console_perk("rank_console-1", "rank", False)
    b.shots("rank_console_removed_once", 0)
    b.console_perk("rank_console-2", "rank", False)
    b.shots("control_end", 0)
    b.remove(2)
    b.end()


class _ReadBuilder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0

    call = pk1_design._Builder.call
    wait = pk1_design._Builder.wait
    flush = pk1_design._Builder.flush


def part_b(b):
    i = b.inputs
    order = sorted(i["containers"], key=lambda c: ROLES_B.index(c["role"]))

    def stand(c, phase):
        w, v = fixed_sums(c)
        b.call("InventoryNear", [c["plugin"], c["base"]] + list(c["pos"]), question="stand", container=c["role"],
               phase=phase, w_fixed=w, v_fixed=v, entries=len(c["fixed"]))
        b.flush(WAIT_PER_LONG_READ if len(c["fixed"]) > LONG_LISTING else WAIT_PER_READ)

    for c in order:
        stand(c, "start")
    for c in order:
        w, v = fixed_sums(c)
        for k in range(CONTROL_COPIES if c["role"] == "f1" else COPIES):
            b.call("InventoryPlaced", [c["plugin"], c["base"]], question="copy", container=c["role"], copy=k,
                   w_fixed=w, v_fixed=v, entries=len(c["fixed"]))
            b.flush(WAIT_PER_COPY + (WAIT_PER_LONG_READ if len(c["fixed"]) > LONG_LISTING else WAIT_PER_READ))
    for c in order:
        stand(c, "end")


PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def safety_b(step_list):
    """Part B: every console command is the plugin's snapshot or a probe call on SAFE_B (reads, and InventoryPlaced,
    which places one copy of a container's base at the player, reads it and deletes it). Nothing sets an actor
    value, places an actor, moves the player, loads a place, fires or equips."""
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            if c == "ospsnap":
                continue
            m = PROBE_CALL.fullmatch(c.casefold())
            if not m:
                out.append(f"step {n}: a console command that is not a probe call: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE_B:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; part A passes PK1's safety check, part B safety_b."""
    if part not in PARTS:
        raise ValueError("CF6 part is A or B")
    check_inputs(inputs, part)
    if part == "A":
        b = _ShotsBuilder(inputs, log)
        part_a(b)
        st = b.end_text()
        problems = pk1_design.safety(st, inputs)
        if problems:
            raise ValueError("CF6 part A can kill the player: " + "; ".join(problems))
        return st, b.reads
    b = _ReadBuilder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_b(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety_b(st)
    if refused:
        raise ValueError("CF6 part B refused by the safety check: " + "; ".join(refused))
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
