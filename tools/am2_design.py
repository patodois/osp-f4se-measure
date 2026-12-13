# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM2 (docs/am2.md): what AM1 left on the ammunition that comes with a weapon, and on use-all lists with a maximum
count (LVLM) whose entries name nested lists. The design is fixed here; the records it names come from a private input
under build/ (`am2.json`), never from this file. Records may come from any official plugin of the load order (the
input names each record's plugin; the probe finds a record by plugin and ID within it).

Parts, each a separate run from the level-1 save, never saved:

- P, the pilot (reported only): every route once with few draws: a weapon of each plugin given to an empty container
  of that plugin, a list given with a count of 2, actors placed from each base, a weapon given to the player, and two
  LVLM lists.
- A: the ammunition (row 9). Weapons given directly to an empty container (`Draws`), 200 each: a weapon with an object
  template whose ammunition list has the use-all flag alone, weapons without a template whose list has flags 3, and
  two weapons like AM1's seventh; single-weapon lists given with a count of 1 and 2 (`Draws`); actors placed from
  bases whose own record holds the weapon directly (`PlacedMany`), 100 each; IT1's melee weapon given to the player
  (`GiveRead`), 40 times.
- B: the lists (row 7). Use-all lists with LVLM, 200 draws each.

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads; `safety(steps,
inputs)` returns every reason the design could harm the player (an empty list for a safe design) and `steps` refuses a
design that is not safe.
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait
import am2_lists

VERSION = 1
PARTS = ("P", "A", "B")
WAIT_AT_END = 10000
MS_PER_DRAW = 250
MS_PER_GIVE = 600
MS_PER_PLACED = 2500
DRAW_MARGIN_MS = 6000
GIVE_SETTLE_MS = 1000
PILOT = dict(draws=10, give=5, placed=3, lvlm=20)
DRAWS = 200                 # a Draws case, parts A and B
GIVES = 40                  # a GiveRead case, part A
PLACED = 100                # a PlacedMany case, part A (the engine asked 100 or more)
MIN_VALID = 30              # analysis: fewer valid draws than this give no verdict
MODELS_K = (0, 1, 2, 3, 4, 5, 6)
AFTER_MODELS = ("k=1 doubled", "larger of two")
LVLM_VARIANTS = am2_lists.LVLM_VARIANTS
KINDS = ("direct", "listed", "give_player", "start_actor")
GROUPS = ("templated_use_all", "untemplated_flags3", "untemplated_use_all", "actor_own", "list_count", "it1_melee")
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
SAFE_FUNCTIONS = ("open", "player", "mark", "draws", "giveread", "placedmany")
MAX_PLACED_PER_CALL = 100


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"am2.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _plugin(rec, what, inputs):
    p = rec.get("plugin", "Fallout4.esm")
    if p not in PLUGINS or p not in inputs.get("plugins", {}):
        raise ValueError(f"am2.json: {what}'s plugin is an official plugin of the load order")
    return p


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("am2.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    for p, h in inputs.get("holders", {}).items():
        if p not in order:
            raise ValueError("am2.json: a holder is named by its plugin")
        _ident(h, "holder")
    items, lists = inputs.get("items", {}), inputs.get("lists", {})
    for role, it in items.items():
        if not ROLE.fullmatch(role):
            raise ValueError("am2.json: an item role is a short word")
        _ident(it.get("id"), role)
        _plugin(it, role, inputs)
        if it.get("lnam") is not None and it["lnam"] not in lists:
            raise ValueError(f"am2.json: {role}'s lnam names no list role")
    for role, lst in lists.items():
        if not ROLE.fullmatch(role) or role in items:
            raise ValueError("am2.json: a list role is a short word, apart from the item roles")
        _ident(lst.get("id"), role)
        _plugin(lst, role, inputs)
        for e in lst.get("entries", []):
            if ("item" in e) == ("list" in e) or e.get("item", e.get("list")) not in (items if "item" in e else lists):
                raise ValueError(f"am2.json: an entry of {role} names one item or one list role")
    for role, a in inputs.get("actors", {}).items():
        if not ROLE.fullmatch(role):
            raise ValueError("am2.json: an actor role is a short word")
        _ident(a.get("id"), role)
        _plugin(a, role, inputs)
        for k in ("aggression", "enemy_to_player", "script", "template_flags"):
            if k not in a:
                raise ValueError(f"am2.json: {role} declares {k} (read from its record), for the safety check")
    for c in inputs.get("ammo_cases", []):
        if not ROLE.fullmatch(c.get("role", "")) or c.get("kind") not in KINDS or c.get("group") not in GROUPS:
            raise ValueError("am2.json: an ammo case has a role, a kind and a group")
        if c.get("weapon") not in items or items[c["weapon"]].get("type") != "WEAP":
            raise ValueError(f"am2.json: {c['role']} names its weapon's item role")
        if c["kind"] == "listed" and c.get("list") not in lists:
            raise ValueError(f"am2.json: {c['role']} names its list role")
        if c["kind"] == "start_actor" and c.get("actor") not in inputs.get("actors", {}):
            raise ValueError(f"am2.json: {c['role']} names its actor role")
        if c["kind"] in ("direct", "listed") and _plugin(
                items[c["weapon"]] if c["kind"] == "direct" else lists[c["list"]], c["role"], inputs) not in inputs.get(
                "holders", {}):
            raise ValueError(f"am2.json: {c['role']} needs an empty container of its record's plugin")
        if c.get("count", 1) not in (1, 2) or c.get("part") not in ("A", "P", "AP"):
            raise ValueError(f"am2.json: {c['role']} has count 1 or 2 and its part")
        if c.get("expect") is not None and c["expect"] not in [f"k={k}" for k in MODELS_K] + list(AFTER_MODELS):
            raise ValueError(f"am2.json: {c['role']}'s expectation is one of the models")
    for c in inputs.get("lvlm_cases", []):
        if not ROLE.fullmatch(c.get("role", "")) or c.get("list") not in lists or c.get("part") not in ("B", "PB"):
            raise ValueError("am2.json: an LVLM case names a list role and its part")
        lst = lists[c["list"]]
        if not (lst["lvlf"] & 4 and lst.get("lvlm")) or not isinstance(c.get("scope"), bool):
            raise ValueError("am2.json: an LVLM case is a use-all list with LVLM and says whether it is in the "
                             "engine's measured first-gave scope")
        if _plugin(lst, c["role"], inputs) not in inputs.get("holders", {}):
            raise ValueError(f"am2.json: {c['role']} needs an empty container of its list's plugin")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AT_END, MS_PER_DRAW, MS_PER_GIVE, MS_PER_PLACED,
        DRAW_MARGIN_MS, GIVE_SETTLE_MS], pilot=PILOT, draws=DRAWS, gives=GIVES, placed=PLACED, min_valid=MIN_VALID,
        models_k=MODELS_K, after_models=AFTER_MODELS, lvlm_variants=LVLM_VARIANTS, kinds=KINDS, groups=GROUPS,
        safe=SAFE_FUNCTIONS, max_placed=MAX_PLACED_PER_CALL, reads=["Draws", "GiveRead", "PlacedMany"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0

    def call(self, function, arguments, **meaning):
        tag = f"k{len(self.reads)}"
        self.text.append(probe_command(function, self.log, tag, arguments))
        self.reads.append(dict(tag=tag, function=function, **meaning))
        self.pending += 1
        return tag

    def wait(self, milliseconds):
        while milliseconds > 0:
            self.text.append(f"wait {min(60000, milliseconds)}")
            milliseconds -= 60000

    def flush(self, wait=None):
        if not self.pending:
            return
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else probe_wait(self.pending + 1))
        self.pending = 0

    def draws(self, rec, count, n, **meaning):
        """`Draws` of an item or list record into an empty container of the same plugin, alone in its batch."""
        plugin = rec.get("plugin", "Fallout4.esm")
        self.call("Draws", [plugin, self.inputs["holders"][plugin], rec["id"], count, n], draws=n, count=count,
                  **meaning)
        self.flush(n * MS_PER_DRAW + DRAW_MARGIN_MS)

    def ammo_case(self, c, n):
        i, kind = self.inputs, c["kind"]
        meaning = dict(question="ammo", case=c["role"], kind=kind)
        if kind == "direct":
            self.draws(i["items"][c["weapon"]], c.get("count", 1), n, **meaning)
        elif kind == "listed":
            self.draws(i["lists"][c["list"]], c.get("count", 1), n, **meaning)
        elif kind == "give_player":
            w = i["items"][c["weapon"]]
            self.call("GiveRead", [w.get("plugin", "Fallout4.esm"), 0, w["id"], c.get("count", 1), n], draws=n,
                      count=c.get("count", 1), **meaning)
            self.flush(GIVE_SETTLE_MS + n * MS_PER_GIVE + DRAW_MARGIN_MS)
        else:
            a = i["actors"][c["actor"]]
            self.call("PlacedMany", [a.get("plugin", "Fallout4.esm"), a["id"], n], draws=n, actor=c["actor"],
                      **meaning)
            self.flush(n * MS_PER_PLACED + DRAW_MARGIN_MS)

    def end_text(self):
        steps = parse_sequence("\n".join(self.text) + "\n")
        self.text = []
        return steps


PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def safety(step_list, inputs):
    """Every reason the steps could kill or reload the player (docs/am2.md, "Safety by construction"); an empty list
    when none. Read from the steps themselves, not from the builder:
    - every console command is the plugin's snapshot (`ospsnap`, reads only) or a probe call (`cgf "osp_probe.F"`),
      and F is one of SAFE_FUNCTIONS: nothing sets an
      actor value, kills, damages, moves the player, loads a cell, starts combat or places a reference by the console;
    - `GiveRead` gives only to the player (holder 0), never to a placed actor;
    - `PlacedMany` places at most MAX_PLACED_PER_CALL actors a call, only of bases the input names, and only of a base
      whose record (our reader) has aggression 0 (unaggressive), no faction hostile to the player's, no script and no
      template flag (nothing taken from a template); each actor is deleted a second after it is placed;
    - `Draws` puts records only into a container it places disabled (an item in a container cannot go off)."""
    bases = {(a.get("plugin", "Fallout4.esm"), a["id"]): (role, a) for role, a in inputs.get("actors", {}).items()}
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            if c == "ospsnap":
                continue  # the plugin's snapshot: reads only
            m = PROBE_CALL.fullmatch(c.casefold())
            if not m:
                out.append(f"step {n}: a console command that is not a probe call: {c.split(' ')[0]}")
                continue
            f, args = m.group(1), re.findall(r'"[^"]*"|-?[0-9]+', m.group(2))
            if f not in SAFE_FUNCTIONS:
                out.append(f"step {n}: probe function {f} is not on the safe list")
            elif f == "giveread" and (len(args) < 2 or args[1] != "0"):
                out.append(f"step {n}: GiveRead to a holder other than the player")
            elif f == "placedmany":
                key = None
                if len(args) == 3:
                    plugin = next((p for p in PLUGINS if p.casefold() == args[0].strip('"')), None)
                    key = (plugin, int(args[1]))
                if key not in bases:
                    out.append(f"step {n}: PlacedMany of a base the input does not name")
                    continue
                role, a = bases[key]
                if int(args[2]) > MAX_PLACED_PER_CALL:
                    out.append(f"step {n}: more than {MAX_PLACED_PER_CALL} actors in one call")
                if a["aggression"] != 0:
                    out.append(f"step {n}: {role} is not unaggressive (aggression {a['aggression']})")
                if a["enemy_to_player"]:
                    out.append(f"step {n}: {role} is in a faction hostile to the player's")
                if a["script"]:
                    out.append(f"step {n}: {role} has a script")
                if a["template_flags"]:
                    out.append(f"step {n}: {role} takes data from a template")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("AM2 part is P, A or B")
    check_inputs(inputs)
    i = inputs
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), "wait 2000", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    size = {"give_player": GIVES, "start_actor": PLACED}
    if part == "P":
        for c in i["ammo_cases"]:
            if "P" in c["part"]:
                b.ammo_case(c, PILOT["placed" if c["kind"] == "start_actor" else
                                     "give" if c["kind"] == "give_player" else "draws"])
        for c in i["lvlm_cases"]:
            if "P" in c["part"]:
                b.draws(i["lists"][c["list"]], 1, PILOT["lvlm"], question="lvlm", case=c["role"], list=c["list"])
    if part == "A":
        for c in i["ammo_cases"]:
            if "A" in c["part"]:
                b.ammo_case(c, size.get(c["kind"], DRAWS))
    if part == "B":
        for c in i["lvlm_cases"]:
            b.draws(i["lists"][c["list"]], 1, DRAWS, question="lvlm", case=c["role"], list=c["list"])
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = b.end_text()
    refused = safety(st, inputs)
    if refused:
        raise ValueError("AM2 design refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60))
    return out
