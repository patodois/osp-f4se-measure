# SPDX-License-Identifier: MIT OR Apache-2.0
"""AL1 (docs/al1.md): what the game puts in quest aliases in a new game, read through the probe, and leveled
lists with and without the epic-chance global (LVSG) drawn side by side. The design is fixed here; the records it
names come from a private input under build/ (`al1.json`), never from this file.

Parts, each a separate run, never saved:

- P, the pilot (reported only): a new game from the main menu; one read of every alias, the loaded cases of row 4
  (version 1: one case), the set test and a few draws of one pair, so what answers is known before A and B.
- A: a new game from the main menu (the startup console command loads the start cell; no save is loaded). Every
  alias is read right after the start (phase t0), again 60 s later (t60) and 300 s after t0 (t300); then each loaded
  case: the player is moved (a cell load, or a move to a reference), the case's quests are started (one is stopped
  and started again), and its aliases are read.
- B: from the level-1 save: the epic-chance globals read, pairs of twin lists drawn (with and without LVSG) at the
  globals' record values, the set test (the native SetValue on one global, then the console's `set` of every global to
  its second value), and each pair's list with LVSG drawn again at the second value.

Version 2 (after the pilot): the pilot saw the console's `set` change a constant global's read-back value, so part B
draws every LVSG list at a second value; the loaded cases move the player to the candidate reference itself (an actor
moves with its AI; the pilot's room load did not bring the candidate, and the quest did not start).

Version 3 (after the second pilot): the quests of the chosen one-candidate aliases but one are event-scoped (the
game refuses a plain Start outside the story manager); the one that starts reverted the game seconds later. So
StartQuest reads the case's reference aliases in the same call, right after Start (the judged read of rows 3 and 4),
the cases of the event-scoped quests are dropped, and the case that reverted runs last.

Version 4 (after A): A's move to the cluster of candidates of the first several-candidate alias did not move the player
(a reference that is not persistent; the player stayed at the previous case). Part C, a new game from the menu, moves
to a persistent reference in the same world, then sets the player's position on one candidate of the cluster and
restarts the quest, then on another candidate and restarts it again: the closest candidate changes, the first among
the loaded does not.

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 4
PARTS = ("P", "A", "B", "C")
FROM_MENU = ("P", "A", "C")
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 30000
WAIT_AFTER_START = 10000
WAIT_AFTER_CHANGE = 6000
WAIT_AT_END = 15000
PHASES = (("t0", 0), ("t60", 60), ("t300", 300))  # seconds after the first read
MS_PER_DRAW = 300
DRAW_MARGIN_MS = 5000
PILOT_DRAWS = 10
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN = re.compile(r"[A-Za-z0-9_]{1,64}\.esm")
KINDS = ("ref", "collection")


def _ident(value, what, top=0xFFFFFF):
    if type(value) is not int or not 0 < value <= top:
        raise ValueError(f"al1.json: {what} needs an ID (1 to {top:#x})")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    order = inputs.get("load_order")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0:
        raise ValueError("al1.json: load_order names Fallout4.esm at 0")
    for name, index in order.items():
        if not PLUGIN.fullmatch(name) or type(index) is not int or not 0 <= index < 0xFE:
            raise ValueError("al1.json: a load-order entry is a plugin file and a full index")
    if not EDID.fullmatch(inputs.get("start_cell", "")):
        raise ValueError("al1.json: start_cell is an editor ID")
    roles = {}
    for t in inputs.get("targets", []):
        if not ROLE.fullmatch(t.get("role", "")) or t["role"] in roles:
            raise ValueError("al1.json: every target has its own role")
        if t.get("row") not in (1, 2, 3, 4, 5) or t.get("kind") not in KINDS or t.get("plugin") not in order:
            raise ValueError("al1.json: a target has a row 1 to 5, a kind and a plugin of the load order")
        _ident(t.get("quest"), t["role"] + " quest")
        if type(t.get("alias")) is not int or not 0 <= t["alias"] < 10000:
            raise ValueError("al1.json: an alias ID is a whole number")
        e = t.get("engine", {})
        if e.get("status") not in ("one", "several", "none", "open", "created") or not all(
                type(r) is int for r in e.get("refs", [])):
            raise ValueError("al1.json: a target's engine status and load-order form IDs")
        roles[t["role"]] = t
    for t in roles.values():
        if t.get("source") and t["source"] not in roles:
            raise ValueError("al1.json: an external target names its source's role")
    for c in inputs.get("loaded", []) + inputs.get("cluster", []):
        if not ROLE.fullmatch(c.get("role", "")):
            raise ValueError("al1.json: a loaded case has a role")
        m = c.get("move", {})
        if not ((set(m) == {"coc"} and EDID.fullmatch(m["coc"])) or (set(m) in ({"moveto"}, {"moveto", "setpos"}) and
                                                                      _ident(m["moveto"], "moveto", 0xFEFFFFFF))
                or set(m) == {"setpos"}):
            raise ValueError("al1.json: a loaded case moves by a cell editor ID or to a reference")
        if "setpos" in m and not (isinstance(m["setpos"], list) and len(m["setpos"]) == 3 and all(
                isinstance(v, (int, float)) and math.isfinite(v) and abs(v) < 1e6 for v in m["setpos"])):
            raise ValueError("al1.json: setpos is three finite coordinates")
        for s in c.get("start", []):
            if s.get("target") not in roles or s.get("restart") not in (0, 1):
                raise ValueError("al1.json: a start names a target role and restart 0 or 1")
        for r in c.get("reads", []):
            if r not in roles:
                raise ValueError("al1.json: a loaded case reads target roles")
    b = inputs.get("b")
    if b is not None:
        _ident(b.get("holder"), "b holder")
        for role, g in b.get("globals", {}).items():
            if not ROLE.fullmatch(role) or not EDID.fullmatch(g.get("edid", "")):
                raise ValueError("al1.json: a global has a role and an editor ID")
            _ident(g.get("id"), role)
        st = b.get("set_test", {})
        if st.get("global_role") not in b.get("globals", {}) or type(st.get("native_value")) is not int:
            raise ValueError("al1.json: the set test names a global role and a whole value for SetValue")
        if not all(type(g.get("second_value")) is int for g in b["globals"].values()):
            raise ValueError("al1.json: every global has a whole second value")
        names = set()
        for p in b.get("pairs", []):
            if not ROLE.fullmatch(p.get("role", "")) or p.get("global_role") not in b["globals"]:
                raise ValueError("al1.json: a pair has a role and a global role")
            if type(p.get("draws")) is not int or p["draws"] < 200:
                raise ValueError("al1.json: at least 200 draws per case")
            for side in ("with_lvsg", "without"):
                if p.get(side, {}).get("plugin") not in order:
                    raise ValueError("al1.json: a list names a plugin of the load order")
                _ident(p[side].get("id"), p["role"] + " " + side)
            names.add(p["role"])
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, from_menu=FROM_MENU, phases=PHASES, waits=[
        WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_START, WAIT_AFTER_CHANGE, WAIT_AT_END], ms_per_draw=MS_PER_DRAW,
        draw_margin_ms=DRAW_MARGIN_MS, pilot_draws=PILOT_DRAWS,
        reads=["AliasRef", "AliasCollection", "StartQuest", "Clock", "Player", "DrawsValue", "GlobalValue",
               "SetGlobal", "console set GLOBAL to N", "RefInfo"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def form(ident):
    """The load-order form ID as the console takes it."""
    return f"{ident:08x}"


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.roles = {t["role"]: t for t in inputs.get("targets", [])}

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

    def read(self, role, phase):
        t = self.roles[role]
        fn = "AliasRef" if t["kind"] == "ref" else "AliasCollection"
        self.call(fn, [t["plugin"], t["quest"], t["alias"]], question="alias", target=role, row=t["row"], phase=phase)

    def candidate(self, role, phase):
        """The engine's one candidate of a reference alias, read by its form ID (where it is, loaded or not)."""
        t = self.roles[role]
        refs = t["engine"].get("refs", [])
        if t["kind"] != "ref" or len(refs) != 1:
            return
        plugin = next(name for name, index in self.inputs["load_order"].items() if index == refs[0] >> 24)
        self.call("RefInfo", [plugin, refs[0] & 0xFFFFFF], question="candidate", target=role, phase=phase)

    def clock(self, phase):
        self.call("Clock", [], question="clock", phase=phase)
        self.call("Player", [], question="where", phase=phase)

    def all_reads(self, phase):
        self.clock(phase)
        for role in self.roles:
            self.read(role, phase)
        self.flush()

    def loaded_case(self, c):
        m = c["move"]
        if "coc" in m:
            self.text.append(f"coc {m['coc']}")
            self.wait(WAIT_AFTER_LOAD)
        if "moveto" in m:
            self.text.append(f"player.moveto {form(m['moveto'])}")
            self.wait(WAIT_AFTER_LOAD)
        if "setpos" in m:
            for axis, v in zip("xyz", m["setpos"]):
                self.text.append(f"player.setpos {axis} {v:.1f}")
            self.wait(WAIT_AFTER_LOAD)
        phase = "before " + c["role"]
        self.clock(phase)
        for r in c["reads"]:
            self.read(r, phase)
            self.candidate(r, phase)
        self.flush()
        for s in c["start"]:
            t = self.roles[s["target"]]
            # The case's reference aliases of this quest, read in the same probe call right after the start.
            same = {self.roles[r]["alias"]: r for r in c["reads"] if self.roles[r]["kind"] == "ref" and
                    (self.roles[r]["plugin"], self.roles[r]["quest"]) == (t["plugin"], t["quest"])}
            first = min(same) if same else 0
            count = max(same) - first + 1 if same else 0
            if count > 10:
                raise ValueError("al1.json: a start reads at most ten consecutive alias IDs")
            self.call("StartQuest", [t["plugin"], t["quest"], s["restart"], first, count], question="start",
                      case=c["role"], target=s["target"], restart=s["restart"],
                      aliases={str(k): v for k, v in sorted(same.items())})
        self.flush(WAIT_AFTER_START)
        phase = "after " + c["role"]
        self.clock(phase)
        for r in c["reads"]:
            self.read(r, phase)
        self.flush()

    def draws(self, pair, side, n, phase):
        d = self.inputs["b"]
        lst = pair[side]
        self.call("DrawsValue", ["Fallout4.esm", d["holder"], lst["plugin"], lst["id"], n], question="draws",
                  pair=pair["role"], side=side, draws=n, phase=phase, global_role=pair["global_role"], kind=pair["kind"])
        self.flush(n * MS_PER_DRAW + DRAW_MARGIN_MS)

    def globals_read(self, phase):
        for role, g in self.inputs["b"]["globals"].items():
            self.call("GlobalValue", ["Fallout4.esm", g["id"]], question="global", global_role=role, phase=phase)
        self.flush()

    def set_test(self):
        """The native SetValue on one global first, then the console's `set` of every global to its second value;
        each read back."""
        b = self.inputs["b"]
        st = b["set_test"]
        g = b["globals"][st["global_role"]]
        self.call("SetGlobal", ["Fallout4.esm", g["id"], st["native_value"]], question="setglobal",
                  global_role=st["global_role"], asked=st["native_value"])
        self.flush(WAIT_AFTER_CHANGE)
        self.call("GlobalValue", ["Fallout4.esm", g["id"]], question="global", global_role=st["global_role"],
                  phase="after setvalue", asked=st["native_value"])
        self.flush()
        for role, g in b["globals"].items():
            self.text.append(f"set {g['edid']} to {g['second_value']}")
            self.wait(WAIT_AFTER_OPEN)
            self.call("GlobalValue", ["Fallout4.esm", g["id"]], question="global", global_role=role,
                      phase="after console set", asked=g["second_value"])
            self.flush()


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("AL1 part is P, A, B or C")
    if part == "C" and not inputs.get("cluster"):
        raise ValueError("al1.json: part C needs the cluster cases")
    check_inputs(inputs)
    if part in ("P", "B") and not inputs.get("b"):
        raise ValueError("al1.json: parts P and B need the b section")
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}"]
    if part in FROM_MENU:
        b.all_reads("t0")
        if part == "C":
            for c in inputs["cluster"]:
                b.loaded_case(c)
        elif part == "A":
            done = 0
            for phase, seconds in PHASES[1:]:
                b.wait(max(0, seconds - done) * 1000)
                done = seconds
                b.all_reads(phase)
            for c in inputs["loaded"]:
                b.loaded_case(c)
        else:
            for c in inputs["loaded"]:
                if c["row"] == 4:
                    b.loaded_case(c)
    if part in ("P", "B"):
        d = inputs["b"]
        b.clock("b start")
        b.flush()
        b.globals_read("record")
        pairs = d["pairs"][:1] if part == "P" else d["pairs"]
        if part == "B":
            for p in pairs:
                for side in ("with_lvsg", "without"):
                    b.draws(p, side, p["draws"], "record value")
        b.set_test()
        b.globals_read("after the set test")
        if part == "P":
            for side in ("with_lvsg", "without"):
                b.draws(pairs[0], side, PILOT_DRAWS, "pilot")
        else:
            for p in pairs:
                b.draws(p, "with_lvsg", p["draws"], "second value")
    b.clock("end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    return parse_sequence("\n".join(b.text) + "\n"), b.reads


def startup_lines(inputs):
    """The from-menu start (parts P and A): the start cell loaded by the startup console command."""
    check_inputs(inputs)
    return [f"coc {inputs['start_cell']}"]


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        if (p in ("P", "B") and not inputs.get("b")) or (p == "C" and not inputs.get("cluster")):
            continue
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60))
    return out
