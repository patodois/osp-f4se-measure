# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF15 (docs/cf15.md): confirmation batch 15, quest aliases filled when a quest starts. One part (A), one launch from
the level-1 save, never saved, the player never moved. The predictions and criteria are fixed in
docs/cf15-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF15 plan when either differs. Records come from a private input under
build/ (`cf15.json`), never from this file. Nothing new in the plugin or the probe (revision 1 reads only).

Part A, in order:
- the reference aliases of quests that start with the game read once (AliasRef): filled from one location-ref row,
  from several rows naming one reference, by aliases of one quest that share a location and a ref type, from the
  placed references of the location's cells, by a unique actor, by a forced reference, and (quests that do not start
  with the game) a forced reference of a quest not running; CF9's open alias read both as a reference alias and as a
  collection alias (a control, reported);
- aliases that create their reference read at the start and again at the end;
- aliases that borrow another quest's alias, each read in one block with the alias it names;
- collection aliases filled from a forced location by a ref type (AliasCollection);
- aliases filled by conditions on the voice type (function 426);
- quests that start safely (AL1's criteria): their reference aliases read, the quest started by StartQuest (restart 0)
  with the aliases read in the same call right after Start, an inventory read before and after when an alias adds
  items, and the aliases read again at the end.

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
PREREGISTRATION = "docs/cf15-preregistration.md"
PREREGISTRATION_SHA256 = "68db0a2e371c15f45b858e0257d7d0a7755565c89b54ab122b1c3d08e7559d55"
INPUTS_SHA256 = "fb7d08a4b58cbd7e3659c6106b82f4798d85d08c74390d82d1bfd1d3213b4a89"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8                    # EX1's: probe calls in one block
WAIT_PER_CALL = 2500         # EX1's: the slowest probe call seen on the benches, per call of a block
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_START = 10000     # AL1's: after a StartQuest call
WAIT_AT_END = 10000
BATCH_COST_S = 8             # the console's cost per batch on the Windows bench (brief: 8 s)
LAUNCH_S = 300               # start, save load with its post-load gate, and quit
PLAYER_REF = 0x14            # the player's reference (the caller's assumption, engine --player-base)
CREATED_INDEX = 0xFF         # load-order byte of a reference the game creates at run time
MIN = dict(location=20, shared_aliases=12, shared_groups=4, placed=10, unique=20, forced=10, created=6,
           external=8, external_with_ref=3, collections=8, voice=2, distinct=4)
RULES = dict(location="quest_alias_location_ref_v1", distinct="quest_alias_location_ref_distinct_v1",
             shared="quest_alias_location_ref_shared_v1", placed="quest_alias_location_ref_placed_v1",
             unique="quest_alias_unique_actor_ref_v1", forced="quest_alias_forced_reference_v1",
             created="quest_alias_created_reference_v1", external="quest_alias_external_live_v1",
             collection="quest_collection_alias_location_refs_v1", voice="cond_fn_426_voice_type_v1")
DROPPED = dict(quest_alias_match_conditions_v1="no case a start-safe quest fills by conditions the engine evaluates",
               cond_fn_561_ref_type_v1="every alias carrying it is in an event or scripted quest")
SAFE = ("open", "mark", "player", "aliasref", "aliascollection", "startquest", "inventory")
SECTIONS = ("location", "distinct", "shared", "placed", "unique", "forced", "stopped", "created", "external",
            "sources", "collections", "voice", "control")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_START, WAIT_AT_END], player_ref=PLAYER_REF, created_index=CREATED_INDEX, minimums=MIN,
        rules=RULES, dropped=sorted(DROPPED), safe=SAFE, sections=SECTIONS,
        route="level-1 save, AliasRef, AliasCollection, StartQuest restart 0, Inventory; never saved, never moved"),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf15.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _alias(value, what):
    if type(value) is not int or not 0 <= value <= 0xFFFF:
        raise ValueError(f"cf15.json: {what} needs an alias ID (0 to 0xFFFF)")


def _key(inputs, k, what):
    if not (isinstance(k, list) and len(k) == 2 and k[0] in inputs["plugins"]):
        raise ValueError(f"cf15.json: {what}: a record as [plugin, ID] of the load order")
    _ident(k[1], what)


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def form_of(inputs, k):
    """The load-order form ID of a [plugin, ID] record (the player's reference stays 0x14)."""
    return load_order_id(inputs, k[0], k[1])


def check_inputs(inputs, part="A"):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("cf15.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    s = inputs.get("save")
    if not isinstance(s, dict) or set(s) != set(SECTIONS):
        raise ValueError("cf15.json: save holds the sections " + ", ".join(SECTIONS))
    roles = []
    for name in SECTIONS:
        for r in s[name]:
            roles.append(r.get("role"))
            if r.get("plugin") not in order:
                raise ValueError(f"cf15.json: {name}: a quest of the load order")
            _ident(r.get("quest"), name); _alias(r.get("alias"), name)
            for k in ("predict", "predict_running", "object"):
                if k in r and not (name == "collections" and k == "predict"):
                    _key(inputs, r[k], f"{name} {r.get('role')}")
            if name == "collections":
                for m in r.get("predict") or []:
                    _key(inputs, m, f"{name} {r.get('role')}")
            if name == "shared":
                for m in r.get("members") or []:
                    _key(inputs, m, f"shared {r.get('role')}")
            if name == "voice":
                for k in r.get("accept", []) + r.get("reject", []):
                    _key(inputs, k, f"voice {r.get('role')}")
                if not r.get("accept") or set(map(tuple, r["accept"])) & set(map(tuple, r.get("reject", []))):
                    raise ValueError(f"cf15.json: voice {r.get('role')}: accepted and refused bases, apart")
    srcs = {r["role"] for r in s["sources"]}
    if any(r.get("source") not in srcs for r in s["external"]):
        raise ValueError("cf15.json: each borrowing alias names a source of the input")
    for st in inputs.get("starts") or []:
        roles.append(st.get("role"))
        if st.get("plugin") not in order:
            raise ValueError("cf15.json: a started quest of the load order")
        _ident(st.get("quest"), "start"); _alias(st.get("first"), "start")
        if type(st.get("count")) is not int or not 1 <= st["count"] <= 10:
            raise ValueError("cf15.json: a start reads 1 to 10 aliases")
        for a in st.get("aliases") or []:
            if not st["first"] <= a.get("alias", -1) < st["first"] + st["count"] or \
                    a.get("rule") not in ("location", "unique", "forced"):
                raise ValueError("cf15.json: a started quest's alias within its read range, with its rule")
            _key(inputs, a.get("predict"), "start alias")
        if st.get("inventory") is not None:
            _key(inputs, st["inventory"], "start inventory")
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError("cf15.json: distinct short roles")
    if not inputs.get("starts"):
        raise ValueError("cf15.json: at least one quest to start")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def group(self, n):
        """Room for n calls in the current block (so they are read together)."""
        if self.pending + n > BLOCK:
            self.flush()

    def alias(self, r, question, **meaning):
        return self.read("AliasRef", [r["plugin"], r["quest"], r["alias"]], question=question, role=r["role"], **meaning)


def part_a(b):
    i, s = b.inputs, b.inputs["save"]
    for r in s["control"]:
        b.group(2)
        b.read("AliasRef", [r["plugin"], r["quest"], r["alias"]], question="control_ref", role=r["role"])
        b.read("AliasCollection", [r["plugin"], r["quest"], r["alias"]], question="control_collection",
               role=r["role"], expect=[form_of(i, r["predict"])])
    for name in ("location", "placed", "forced"):
        for r in s[name]:
            b.alias(r, name, expect=form_of(i, r["predict"]))
    for r in s["distinct"]:
        b.alias(r, "distinct", expect=form_of(i, r["predict"]), judged=r["judged"])
    for r in s["shared"]:
        b.alias(r, "shared", expect=form_of(i, r["predict"]), group=r["group"],
                members=sorted(form_of(i, m) for m in r["members"]))
    for r in s["unique"]:
        b.alias(r, "unique", expect=PLAYER_REF if r["player"] else form_of(i, r["predict"]), player=r["player"])
    for r in s["stopped"]:
        b.alias(r, "stopped", expect=0)
    for r in s["created"]:
        b.alias(r, "created", phase="start", object=form_of(i, r["object"]))
    by_source = {}
    for r in s["external"]:
        by_source.setdefault(r["source"], []).append(r)
    for src in s["sources"]:
        rows = by_source.get(src["role"], [])
        b.group(1 + len(rows))
        b.alias(src, "source")
        for r in rows:
            b.alias(r, "external", source=src["role"])
    for r in s["collections"]:
        b.read("AliasCollection", [r["plugin"], r["quest"], r["alias"]], question="collection", role=r["role"],
               expect=[form_of(i, m) for m in r["predict"]])
    for r in s["voice"]:
        b.alias(r, "voice")         # the accepted and refused bases stay in the input (analyze_cf15.py)
    b.flush()
    for st in i["starts"]:
        for a in st["aliases"]:
            b.read("AliasRef", [st["plugin"], st["quest"], a["alias"]], question="before", role=st["role"],
                   alias=a["alias"])
        if st.get("inventory"):
            b.read("Inventory", st["inventory"], question="items", role=st["role"], phase="before")
        b.flush()
        b.call("StartQuest", [st["plugin"], st["quest"], 0, st["first"], st["count"]], question="start",
               role=st["role"], aliases=[dict(alias=a["alias"], rule=a["rule"], expect=form_of(i, a["predict"]),
                                              judged=a["judged"]) for a in st["aliases"]])
        b.flush(WAIT_AFTER_START)
        if st.get("inventory"):
            b.read("Inventory", st["inventory"], question="items", role=st["role"], phase="after")
    for r in s["created"]:
        b.alias(r, "created", phase="end", object=form_of(i, r["object"]))
    for st in i["starts"]:
        for a in st["aliases"]:
            b.read("AliasRef", [st["plugin"], st["quest"], a["alias"]], question="after", role=st["role"],
                   alias=a["alias"])
    b.flush()


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, the quit, or a probe call on the safe list: reads, StartQuest
    (restart 0) of a quest the input lists to start with its own read range, and Inventory of a reference the input
    lists. Nothing moves the player, places, saves, stops a quest or changes a value."""
    i = inputs or {}
    starts = {f' "{st["plugin"]}" {st["quest"]} 0 {st["first"]} {st["count"]}'.casefold() for st in i.get("starts", [])}
    items = {f' "{st["inventory"][0]}" {st["inventory"][1]}'.casefold() for st in i.get("starts", []) if st.get("inventory")}
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in ("ospsnap", "qqq"):
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "startquest" and m.group(2) not in starts:
                out.append(f"step {n}: StartQuest other than a listed quest with restart 0 and its read range")
            elif m.group(1) == "inventory" and m.group(2) not in items:
                out.append(f"step {n}: Inventory of a reference the input does not list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of part A; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF15 part is A")
    check_inputs(inputs, part)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF15 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, and the run's expected
    seconds = waits + batches x the per-batch console cost + the launch (the time-limit formula); budget = expected
    minutes + 4, timeout = 60 x (budget + 4) seconds."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    expected = wait_seconds(st) + batch_cost * batches + launch
    minutes = math.ceil(expected / 60)
    return dict(A=dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                       expected_seconds=math.ceil(expected), expected_minutes=minutes, budget_minutes=minutes + 4,
                       timeout_seconds=60 * (minutes + 8)))
