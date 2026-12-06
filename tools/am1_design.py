# SPDX-License-Identifier: MIT OR Apache-2.0
"""AM1 (docs/am1.md): the ammunition that comes with a weapon, and leveled lists with a maximum count (LVLM) whose
entries may give nothing, and a list global (LVLG) whose global is not constant. The design is fixed here; the
records it names come from a private input under build/ (`am1.json`), never from this file.

Parts, each a separate run from the level-1 save, never saved:

- P, the pilot (reported only): every probe route once, with few draws: a weapon given to the empty container, to the
  player and to a placed actor; a placed actor's and a placed container's start inventory; a weapon list; an LVLM
  list; the non-constant global set by the probe and the constant one set by the console, each read back.
- A: the ammunition (row 4). Weapons given to the empty container one at a time (`Draws`), with a count of 2 once;
  single-weapon lists drawn into it; weapons given to the player and to a placed actor (`GiveRead`); actors placed
  from bases whose record holds a weapon, directly or through a list (`PlacedMany`); containers placed from bases
  whose record holds one (`Spawns`).
- B: the lists (row 7). Use-all lists with LVLM whose entries carry chances of nothing; a list whose global is not
  constant, at its record value and set by the probe to two other values (read back), alone and inside an LVLM list;
  IT1's list with a constant global, set by the console to two values (read back).

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("P", "A", "B")
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CHANGE = 4000
WAIT_AT_END = 10000
MS_PER_DRAW = 250
MS_PER_GIVE = 600
MS_PER_PLACED = 2500
DRAW_MARGIN_MS = 6000
GIVE_SETTLE_MS = 1000       # papyrus/osp_probe.psc GiveRead: one second after a holder is placed, before the start read
PLACED_READ_MS = 1000       # PlacedMany: the read one second after each placement (and one at once)
PILOT = dict(draws=10, give=5, placed=3, spawns=5, lvlm=20)
DRAWS = 200                 # a container or list case, part A; each list case of part B
GIVES = 40                  # a GiveRead case, part A
PLACED = 40                 # a PlacedMany case, part A
SPAWNS = 100                # a Spawns case, part A
MIN_VALID = 30              # analysis: fewer valid draws than this give no verdict
MODELS_K = (0, 1, 2, 3, 4)  # analysis: k independent draws of the weapon's ammunition list (LNAM)
LVLM_VARIANTS = ("ignored", "first", "pick_first", "cap_after", "first_gave", "first_passed")
LVLG_VARIANTS = ("replaces", "record", "ignored")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
AMMO_KINDS = ("direct", "listed", "give_player", "give_actor", "start_actor", "start_container")


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"am1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _edid(value, what):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,99}", value):
        raise ValueError(f"am1.json: {what} needs an editor ID")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError. Every record is in the first master (index 0)."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("am1.json: plugin is the first master (its load-order index is 0)")
    _ident(inputs.get("holder"), "holder")
    items, lists = inputs.get("items", {}), inputs.get("lists", {})
    for role, it in items.items():
        if not ROLE.fullmatch(role):
            raise ValueError("am1.json: an item role is a short word")
        _ident(it.get("id"), role)
        for k in ("lnam", "dnam_ammo"):
            if it.get(k) is not None and it[k] not in (lists if k == "lnam" else items):
                raise ValueError(f"am1.json: {role}'s {k} names no role")
    for role, lst in lists.items():
        if not ROLE.fullmatch(role) or role in items:
            raise ValueError("am1.json: a list role is a short word, apart from the item roles")
        _ident(lst.get("id"), role)
        for e in lst.get("entries", []):
            if ("item" in e) == ("list" in e) or e.get("item", e.get("list")) not in (items if "item" in e else lists):
                raise ValueError(f"am1.json: an entry of {role} names one item or one list role")
    for role, a in inputs.get("actors", {}).items():
        if not ROLE.fullmatch(role):
            raise ValueError("am1.json: an actor role is a short word")
        _ident(a.get("id"), role)
    for role, c in inputs.get("containers", {}).items():
        if not ROLE.fullmatch(role):
            raise ValueError("am1.json: a container role is a short word")
        _ident(c.get("id"), role)
    for c in inputs.get("ammo_cases", []):
        if not ROLE.fullmatch(c.get("role", "")) or c.get("kind") not in AMMO_KINDS:
            raise ValueError("am1.json: an ammo case has a role and a kind")
        if c.get("weapon") not in items:
            raise ValueError(f"am1.json: {c['role']} names its weapon's item role")
        if c["kind"] == "listed" and c.get("list") not in lists:
            raise ValueError(f"am1.json: {c['role']} names its list role")
        if c["kind"] in ("give_actor", "start_actor") and c.get("actor") not in inputs.get("actors", {}):
            raise ValueError(f"am1.json: {c['role']} names its actor role")
        if c["kind"] == "start_container" and c.get("container") not in inputs.get("containers", {}):
            raise ValueError(f"am1.json: {c['role']} names its container role")
        if c.get("count", 1) not in (1, 2) or c.get("part") not in ("A", "P", "AP"):
            raise ValueError(f"am1.json: {c['role']} has count 1 or 2 and its part")
    for c in inputs.get("lvlm_cases", []):
        if not ROLE.fullmatch(c.get("role", "")) or c.get("list") not in lists:
            raise ValueError("am1.json: an LVLM case names a list role")
    for g in inputs.get("global_cases", []):
        if not ROLE.fullmatch(g.get("role", "")) or g.get("route") not in ("probe", "console"):
            raise ValueError("am1.json: a global case has a role and a route (probe or console)")
        _ident(g.get("global"), g["role"] + " global")
        _edid(g.get("edid"), g["role"] + " global")
        if not g.get("lists") or any(x not in lists for x in g["lists"]):
            raise ValueError("am1.json: a global case names its list roles")
        if not all(isinstance(v, int) and 0 <= v <= 100 for v in g.get("values", [])) or not g.get("values"):
            raise ValueError("am1.json: a global case's values are whole numbers from 0 to 100")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_CHANGE, WAIT_AT_END,
        MS_PER_DRAW, MS_PER_GIVE, MS_PER_PLACED, DRAW_MARGIN_MS, GIVE_SETTLE_MS, PLACED_READ_MS], pilot=PILOT,
        draws=DRAWS, gives=GIVES, placed=PLACED, spawns=SPAWNS, min_valid=MIN_VALID, models_k=MODELS_K,
        lvlm_variants=LVLM_VARIANTS, lvlg_variants=LVLG_VARIANTS, kinds=AMMO_KINDS,
        reads=["Draws", "Spawns", "GiveRead", "PlacedMany", "GlobalValue", "SetGlobal", "console set"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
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

    # ------------------------------------------------------------------ one call, alone in its batch
    def draws(self, form_id, count, n, **meaning):
        self.call("Draws", [self.plugin, self.inputs["holder"], form_id, count, n], draws=n, count=count, **meaning)
        self.flush(n * MS_PER_DRAW + DRAW_MARGIN_MS)

    def ammo_case(self, c, n):
        i, kind = self.inputs, c["kind"]
        meaning = dict(question="ammo", case=c["role"], kind=kind)
        if kind == "direct":
            self.draws(i["items"][c["weapon"]]["id"], c.get("count", 1), n, **meaning)
        elif kind == "listed":
            self.draws(i["lists"][c["list"]]["id"], 1, n, **meaning)
        elif kind in ("give_player", "give_actor"):
            holder = 0 if kind == "give_player" else i["actors"][c["actor"]]["id"]
            self.call("GiveRead", [self.plugin, holder, i["items"][c["weapon"]]["id"], c.get("count", 1), n],
                      draws=n, count=c.get("count", 1), **meaning)
            self.flush(GIVE_SETTLE_MS + n * MS_PER_GIVE + DRAW_MARGIN_MS)
        elif kind == "start_actor":
            self.call("PlacedMany", [self.plugin, i["actors"][c["actor"]]["id"], n], draws=n, **meaning)
            self.flush(n * MS_PER_PLACED + DRAW_MARGIN_MS)
        else:
            self.call("Spawns", [self.plugin, i["containers"][c["container"]]["id"], n], draws=n, **meaning)
            self.flush(n * MS_PER_DRAW + DRAW_MARGIN_MS)

    def read_global(self, g, phase):
        self.call("GlobalValue", [self.plugin, g["global"]], question="global", case=g["role"], phase=phase)
        self.flush()

    def set_global(self, g, value):
        """The probe's SetValue (a global that is not constant) or the console's set (a constant one: AL1 found the
        script's SetValue refused there and the console's set taking), alone in its batch; then read back."""
        if g["route"] == "probe":
            self.call("SetGlobal", [self.plugin, g["global"], value], question="change", case=g["role"], value=value)
            self.flush(WAIT_AFTER_CHANGE)
        else:
            self.text.append(f"set {g['edid']} to {value}")
            self.wait(WAIT_AFTER_CHANGE)
        self.read_global(g, f"set {value}")

    def end_text(self):
        steps = parse_sequence("\n".join(self.text) + "\n")
        self.text = []
        return steps


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("AM1 part is P, A or B")
    check_inputs(inputs)
    i = inputs
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    if part == "P":
        for g in i["global_cases"]:
            b.read_global(g, "start")
        for c in i["ammo_cases"]:
            if "P" in c["part"]:
                b.ammo_case(c, PILOT[{"start_actor": "placed", "start_container": "spawns"}.get(
                    c["kind"], "give" if c["kind"].startswith("give") else "draws")])
        for c in i["lvlm_cases"][:1]:
            b.draws(i["lists"][c["list"]]["id"], 1, PILOT["lvlm"], question="lvlm", case=c["role"], list=c["list"])
        for g in i["global_cases"]:
            b.set_global(g, g["values"][0])
            b.draws(i["lists"][g["lists"][0]]["id"], 1, PILOT["draws"], question="global_draws", case=g["role"],
                    list=g["lists"][0], value=g["values"][0])
    if part == "A":
        for c in i["ammo_cases"]:
            if "A" in c["part"]:
                b.ammo_case(c, {"give_player": GIVES, "give_actor": GIVES, "start_actor": PLACED,
                                "start_container": SPAWNS}.get(c["kind"], DRAWS))
    if part == "B":
        for g in i["global_cases"]:
            b.read_global(g, "start")
        for c in i["lvlm_cases"]:
            b.draws(i["lists"][c["list"]]["id"], 1, DRAWS, question="lvlm", case=c["role"], list=c["list"])
        for g in i["global_cases"]:
            if g.get("draw_at_record"):
                b.draws(i["lists"][g["lists"][0]]["id"], 1, DRAWS, question="global_draws", case=g["role"],
                        list=g["lists"][0], value=None)
            for value in g["values"]:
                b.set_global(g, value)
                for role in g["lists"]:
                    b.draws(i["lists"][role]["id"], 1, DRAWS, question="global_draws", case=g["role"], list=role,
                            value=value)
                b.read_global(g, f"after {value}")
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    return b.end_text(), b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60))
    return out
