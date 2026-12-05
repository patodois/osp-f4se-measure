# SPDX-License-Identifier: MIT OR Apache-2.0
"""C1 (docs/c1.md): the condition functions the engine now answers, read in
the real game, and IT1's three open cases. The design is fixed here; the
records it names come from a private input under build/ (`c1.json`), never
from this file.

Three parts, each a separate run from the same level-1 save:

- P, the pilot (reported only): one read of each kind, both routes, and a few
  draws, so what answers is known before A and B.
- C (version 4, after B): the list global of IT1's case is a constant
  (SetValue left it at 95), so B could not tell "pick first" from "cap
  after"; C draws two use-all lists with a maximum count whose entries have
  a chance of nothing, where the variants differ.
- Q, the second pilot (version 2, reported only): the pilot found neither
  record actor near the player in the place. Q sets the game hour, visits
  candidate places and lists the actors there (the probe's Scan), finds each
  candidate record actor by its reference and by its base, and tries the
  console's two ways to address it (a reference ID prefix, and `prid`).
- A: the condition functions. The player is taken to an interior place whose
  location has a parent; reads of the player, two actors the place's record
  holds and three actors placed there, each read two ways: the console
  evaluates the condition function itself into a scratch global
  (`set GLOBAL to [REF.]FUNCTION PARAMETER`) that the probe then reads, and
  the probe calls the Papyrus native with the same meaning (`Ask`).
- B: IT1's open cases: the ammunition that comes with a weapon from a leveled
  list (three lists, two player levels, and the weapons given directly), two
  placed actors whose base takes its inventory from a template, and IT1's
  list with LVLG 95 over LVLD 80 drawn with the global set to 0 and to 50.

`steps(part, inputs, log)` returns the harness steps (experiment_core format)
and the list of reads: one dict per probe call, keyed by its tag (`k0`, ...).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 4
PARTS = ("P", "Q", "A", "B", "C")
SCAN_RADIUS = 10000
SENTINEL = -7
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 30000
WAIT_AFTER_PLACE = 3000
WAIT_AFTER_CHANGE = 6000
WAIT_AFTER_SETLEVEL = 1500
WAIT_AT_END = 15000
DRAWS = 200
DIRECT_DRAWS = 20
PILOT_DRAWS = 10
MS_PER_DRAW = 250
DRAW_MARGIN_MS = 5000
LEVELS_B = (1, 20)
GLOBAL_VALUES_B = (0, 50)
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
RECORDS = ("rec_m", "rec_f")
PLACED = ("placed_f", "placed_g", "placed_k")
LOCATIONS = ("own", "parent", "grandparent", "unrelated")
FACTIONS = ("player_listed", "dc_listed", "npc_listed", "neg", "unlisted")
PERKS = ("player_listed", "g_listed", "other")
KEYWORDS = ("race_only", "none")


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"c1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _edid(value, what):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,99}", value):
        raise ValueError(f"c1.json: {what} needs an editor ID")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError. Every record is in the first master (index 0), so its
    load-order form ID is its ID within the plugin."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("c1.json: plugin is the first master (its load-order index is 0)")
    place = inputs.get("place", {})
    _ident(place.get("id"), "place")
    _ident(place.get("other_id"), "other place")
    _edid(place.get("edid"), "place")
    for k in LOCATIONS:
        _ident(inputs.get("locations", {}).get(k), "location " + k)
    for group, names in (("factions", FACTIONS), ("perks", PERKS), ("keywords", KEYWORDS)):
        for k in names:
            _ident(inputs.get(group, {}).get(k), f"{group} {k}")
    for k in RECORDS:
        r = inputs.get("records", {}).get(k, {})
        _ident(r.get("ref"), k)
        _ident(r.get("base"), k + " base")
    for k in PLACED:
        _ident(inputs.get("placed", {}).get(k, {}).get("base"), k + " base")
    for k in ("scratch", "set"):
        g = inputs.get("globals", {}).get(k, {})
        _ident(g.get("id"), "global " + k)
        _edid(g.get("edid"), "global " + k)
    if "hour" in inputs:
        _edid(inputs["hour"].get("edid"), "hour global")
        _ident(inputs["hour"].get("id"), "hour global")
        if not isinstance(inputs["hour"].get("value"), int) or not 0 <= inputs["hour"]["value"] < 24:
            raise ValueError("c1.json: the hour is a whole number from 0 to 23")
    for c in inputs.get("candidates", []):
        if not ROLE.fullmatch(c.get("role", "")):
            raise ValueError("c1.json: a candidate place has a role")
        _edid(c.get("edid"), "candidate place")
        _ident(c.get("id"), "candidate place")
        for r in c.get("refs", []):
            if not ROLE.fullmatch(r.get("role", "")):
                raise ValueError("c1.json: a candidate actor has a role")
            _ident(r.get("ref"), "candidate actor")
            _ident(r.get("base"), "candidate actor base")
    b = inputs.get("b")
    if b is not None:
        _ident(b.get("holder"), "b holder")
        lists, items = b.get("lists", {}), b.get("items", {})
        for c in b.get("weapon_lists", []):
            if not ROLE.fullmatch(c.get("role", "")) or c.get("list") not in lists:
                raise ValueError("c1.json: a weapon list case names a list role")
        for c in b.get("direct", []):
            if not ROLE.fullmatch(c.get("role", "")) or c.get("item") not in items:
                raise ValueError("c1.json: a direct case names an item role")
        for c in b.get("global_cases", []):
            if c.get("list") not in lists:
                raise ValueError("c1.json: a global case names a list role")
            _ident(c.get("global"), "b global")
        for c in b.get("lvlm_cases", []):
            if not ROLE.fullmatch(c.get("role", "")) or c.get("list") not in lists:
                raise ValueError("c1.json: an LVLM case names a list role")
        for t in b.get("templated", []):
            if not ROLE.fullmatch(t.get("role", "")):
                raise ValueError("c1.json: a templated actor has a role")
            _ident(t.get("base"), "templated base")
        for role, lst in lists.items():
            _ident(lst.get("id"), role)
        for role, it in items.items():
            _ident(it.get("id"), role)
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, sentinel=SENTINEL, waits=[
        WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_PLACE, WAIT_AFTER_CHANGE, WAIT_AFTER_SETLEVEL, WAIT_AT_END],
        draws=DRAWS, direct_draws=DIRECT_DRAWS, pilot_draws=PILOT_DRAWS, ms_per_draw=MS_PER_DRAW,
        draw_margin_ms=DRAW_MARGIN_MS, levels_b=LEVELS_B, global_values_b=GLOBAL_VALUES_B, scan_radius=SCAN_RADIUS,
        routes=["console set GLOBAL to [REF.]FUNCTION", "probe Ask"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def form(ident):
    """The load-order form ID the console takes (the first master: index 0)."""
    return f"{ident:08x}"


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.steps, self.text, self.reads, self.pending, self.marks = [], [], [], 0, 0
        self.scratch = inputs["globals"]["scratch"]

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

    def console(self, *commands, wait):
        self.text += list(commands)
        self.wait(wait)

    def snapshot(self, tag):
        self.text.append(f"snapshot {tag}")

    def end_text(self):
        if self.text:
            self.steps += parse_sequence("\n".join(self.text) + "\n")
            self.text = []

    # ------------------------------------------------------------------ the two routes
    def cond(self, row, subject, function, parameter=None, **meaning):
        """The console route: the scratch global set to a sentinel, then to the condition function's value; the
        probe reads the global. `subject` is player or `selected` (the console's picked reference; version 3: the
        pilots showed a reference ID prefix never runs in the console's set, and prid does)."""
        if subject not in ("player", "selected"):
            raise ValueError("a console read's subject is the player or the console's pick")
        prefix = "player." if subject == "player" else ""
        g = self.scratch["edid"]
        expr = prefix + function + ("" if parameter is None else " " + (
            parameter if isinstance(parameter, str) else form(parameter)))
        self.text += [f"set {g} to {SENTINEL}", f"set {g} to {expr}"]
        self.call("GlobalValue", [self.plugin, self.scratch["id"]], question="cond", route="console", row=row,
                  subject=subject, cond_function=function.casefold(),
                  parameter=parameter if isinstance(parameter, (str, type(None))) else form(parameter), **meaning)
        self.flush()

    def ask(self, row, subject, what, ident=0, **meaning):
        """The Papyrus route (probe Ask): `player`, a record role or a placed role (found near the player)."""
        if subject == "player":
            args = ["player", self.plugin, 0]
        elif subject in self.inputs["records"]:  # version 3: by its reference (part Q found it so, wherever it was)
            args = ["ref", self.plugin, self.inputs["records"][subject]["ref"]]
        else:
            args = ["near", self.plugin, self.inputs["placed"][subject]["base"]]
        self.call("Ask", args + [what, ident], question="cond", route="papyrus", row=row, subject=subject,
                  what=what, parameter=form(ident) if ident else None, **meaning)

    # ------------------------------------------------------------------ the rows
    def place_rows(self, subjects, suffix=""):
        """67 and 359 for each subject. A record actor's place is set by the game's AI, not by its record (part
        Q): its expectation is `parent`, resolved by the analysis from the probe's own read of the same actor
        (GetParentCell for 67, GetCurrentLocation for 359's own location)."""
        i = self.inputs
        place, other = i["place"]["id"], i["place"]["other_id"]
        for s in subjects:
            c = "player" if s == "player" else "selected"
            if s != "player":
                self.pick(s)
            record = s in i["records"]
            for p, expect, case in ((place, 1, "place"), (other, 0, "other place")):
                e = "parent" if record else expect
                self.cond(67, c, "getincell", p, case=case + suffix, expect=e)
                self.ask(67, s, "cell", p, case=case + suffix, expect=e)
            for k in LOCATIONS:
                e = {"own": "parent" if record else 1, "unrelated": 0}.get(k)
                self.cond(359, c, "getincurrentlocation", i["locations"][k], case=k + suffix, expect=e)
                self.ask(359, s, "location", i["locations"][k], case=k + suffix, expect=e)
            self.flush()

    def pick(self, role):
        """The console's pick of a record actor (`prid`), checked by getisid of its base (row 0)."""
        r = self.inputs["records"][role]
        self.console(f"prid {form(r['ref'])}", wait=WAIT_AFTER_OPEN)
        self.cond(0, "selected", "getisid", r["base"], case="selected is the record actor", expect=1, placed=role)

    def actor_rows(self, s, facts, listed_faction, perk_listed, selected=False):
        """Rows 70, 71, 73, 448, 560 and 46 for one subject; `facts` from the private input (the base record)."""
        i = self.inputs
        c = "selected" if selected else s
        sex = facts.get("sex_bit")
        for word in ("female", "male"):
            self.cond(70, c, "getissex", word, case=word,
                      expect=None if sex is None or s == "player" else int((sex == 1) == (word == "female")))
        self.ask(70, s, "sex", case="sex", expect=None if s == "player" else sex)
        for key in (listed_faction, "neg", "unlisted"):
            if key == "neg" and str(i["factions"]["neg"]) not in facts.get("snam", {}):
                continue
            rank = facts.get("snam", {}).get(str(i["factions"][key]))
            member = None if rank is None and key != "unlisted" else int(rank is not None and rank >= 0)
            self.cond(71, c, "getinfaction", i["factions"][key], case=key, expect=member, listed_rank=rank)
            self.cond(73, c, "getfactionrank", i["factions"][key], case=key,
                      expect=rank if rank is not None and rank >= 0 else None, listed_rank=rank)
            self.ask(71, s, "faction", i["factions"][key], case=key, expect=member, listed_rank=rank)
        for key in ((perk_listed, "other") if perk_listed else ("other",)):
            listed = i["perks"][key] in facts.get("prkr", [])
            self.cond(448, c, "hasperk", i["perks"][key], case=key, expect=int(listed))
            self.ask(448, s, "perk", i["perks"][key], case=key, expect=int(listed))
        for key in KEYWORDS:
            kw = i["keywords"][key]
            expect = int(kw in facts.get("kwda", []) or kw in facts.get("race_kwda", []))
            self.cond(560, c, "haskeyword", kw, case=key, expect=expect, on_base=kw in facts.get("kwda", []))
            self.ask(560, s, "keyword", kw, case=key, expect=expect, on_base=kw in facts.get("kwda", []))
        self.cond(46, c, "getdead", None, case="alive", expect=0)
        self.ask(46, s, "dead", case="alive", expect=0)
        self.flush()

    def global_row(self):
        g = self.inputs["globals"]["set"]
        self.cond(74, "player", "getglobalvalue", g["id"], case="before", expect=None)
        self.call("GlobalValue", [self.plugin, g["id"]], question="cond", route="papyrus", row=74, subject=None,
                  what="global", case="before", expect=None)
        self.flush()
        self.call("SetGlobal", [self.plugin, g["id"], 5], question="change", row=74, change="setvalue 5")
        self.flush(WAIT_AFTER_CHANGE)
        self.cond(74, "player", "getglobalvalue", g["id"], case="after setvalue 5", expect=5)
        self.call("GlobalValue", [self.plugin, g["id"]], question="cond", route="papyrus", row=74, subject=None,
                  what="global", case="after setvalue 5", expect=5)
        self.flush()

    def placed(self, role):
        base = self.inputs["placed"][role]["base"]
        self.console(f"player.placeatme {form(base)} 1", "picklastref", wait=WAIT_AFTER_PLACE)
        self.cond(0, "selected", "getisid", base, case="selected is the placed base", expect=1, placed=role)


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("C1 part is P, Q, A or B")
    check_inputs(inputs)
    if part == "B" and not inputs.get("b"):
        raise ValueError("c1.json: part B needs the b section")
    if part == "C" and not (inputs.get("b") or {}).get("lvlm_cases"):
        raise ValueError("c1.json: part C needs b.lvlm_cases")
    if part == "Q" and not (inputs.get("candidates") and inputs.get("hour")):
        raise ValueError("c1.json: part Q needs the candidates and the hour")
    i = inputs
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}"]
    b.snapshot("start")
    b.call("Player", [], question="where", read="player", phase="start")
    b.flush()
    if part == "A" and i.get("hour"):  # version 3: at this hour part Q found a record actor in the place
        b.console(f"set {i['hour']['edid']} to {i['hour']['value']}", wait=WAIT_AFTER_OPEN)
    if part in ("P", "A"):
        b.console(f"coc {i['place']['edid']}", wait=WAIT_AFTER_LOAD)
        b.snapshot("placed")
        b.call("Player", [], question="where", read="player", phase="placed")
        b.flush()
    if part == "P":
        g = i["globals"]["scratch"]
        b.text += [f"set {g['edid']} to {SENTINEL}", f"set {g['edid']} to 3"]
        b.call("GlobalValue", [i["plugin"], g["id"]], question="cond", route="console", row=0, subject=None,
               cond_function="set", parameter="3", case="a number", expect=3)
        b.flush()
        b.cond(71, "player", "getinfaction", i["factions"]["player_listed"], case="player_listed", expect=1)
        b.pick("rec_f")
        b.cond(70, "selected", "getissex", "female", case="female", expect=1)
        b.ask(71, "player", "faction", i["factions"]["player_listed"], case="player_listed", expect=1)
        b.ask(70, "rec_f", "sex", case="sex", expect=1)
        b.ask(67, "rec_m", "cell", i["place"]["id"], case="place", expect=1)
        b.ask(359, "player", "location", i["locations"]["parent"], case="parent", expect=None)
        b.flush()
        b.placed("placed_f")
        b.cond(71, "selected", "getinfaction", i["factions"]["neg"], case="neg", expect=0)
        b.ask(71, "placed_f", "faction", i["factions"]["neg"], case="neg", expect=0)
        b.flush()
        b.global_row()
        if i.get("b"):
            part_b(b, pilot=True)
    if part == "A":
        b.place_rows(("player",))
        b.actor_rows("player", i["player"], "player_listed", "player_listed")
        for role in RECORDS:
            b.place_rows((role,))  # picks it
            b.actor_rows(role, i["records"][role], "dc_listed", None, selected=True)
        b.global_row()
        # The runtime change of a rank (73): the player, set from the console.
        b.console(f"player.setfactionrank {form(i['factions']['unlisted'])} 2", wait=WAIT_AFTER_CHANGE)
        b.cond(73, "player", "getfactionrank", i["factions"]["unlisted"], case="set to 2", expect=2)
        b.cond(71, "player", "getinfaction", i["factions"]["unlisted"], case="set to 2", expect=1)
        b.ask(71, "player", "faction", i["factions"]["unlisted"], case="set to 2", expect=1, expect_rank=2)
        b.flush()
        for role in PLACED:
            facts = i["placed"][role]
            b.placed(role)
            b.cond(67, "selected", "getincell", i["place"]["id"], case="place", expect=1)
            b.ask(67, role, "cell", i["place"]["id"], case="place", expect=1)
            for k in ("own", "parent", "unrelated"):
                b.cond(359, "selected", "getincurrentlocation", i["locations"][k], case=k,
                       expect={"own": 1, "unrelated": 0}.get(k))
                b.ask(359, role, "location", i["locations"][k], case=k, expect={"own": 1, "unrelated": 0}.get(k))
            b.flush()
            b.actor_rows(role, facts, "npc_listed" if str(i["factions"]["npc_listed"]) in facts["snam"] else "dc_listed",
                         "g_listed" if i["perks"]["g_listed"] in facts.get("prkr", []) else None, selected=True)
        # The last placed actor (still the console's pick): a rank set by a script, then killed by a script.
        last = PLACED[-1]
        b.call("Ask", ["near", i["plugin"], i["placed"][last]["base"], "setrank", i["factions"]["unlisted"]],
               question="change", row=73, subject=last, change="setfactionrank 2")
        b.flush(WAIT_AFTER_CHANGE)
        b.cond(73, "selected", "getfactionrank", i["factions"]["unlisted"], case="set to 2", expect=2)
        b.cond(71, "selected", "getinfaction", i["factions"]["unlisted"], case="set to 2", expect=1)
        b.ask(71, last, "faction", i["factions"]["unlisted"], case="set to 2", expect=1, expect_rank=2)
        b.flush()
        b.call("Ask", ["near", i["plugin"], i["placed"][last]["base"], "kill", 0], question="change", row=46,
               subject=last, change="kill")
        b.flush(WAIT_AFTER_CHANGE)
        b.cond(46, "selected", "getdead", None, case="killed", expect=1)
        b.ask(46, last, "dead", case="killed", expect=1)
        b.flush()
        for role in RECORDS:
            b.pick(role)
            b.cond(46, "selected", "getdead", None, case="alive after", expect=0)
            b.ask(46, role, "dead", case="alive after", expect=0)
            b.flush()
        b.place_rows(RECORDS, suffix=" at the end")  # the record actors once more, at the end
    if part == "Q":
        part_q(b)
    if part == "B":
        part_b(b, pilot=False)
    if part == "C":
        for c in i["b"]["lvlm_cases"]:
            b.call("Draws", [i["plugin"], i["b"]["holder"], i["b"]["lists"][c["list"]]["id"], 1, DRAWS],
                   question="lvlm_draws", case=c["role"], list=c["list"], draws=DRAWS)
            b.flush(DRAWS * MS_PER_DRAW + DRAW_MARGIN_MS)
    b.call("Player", [], question="where", read="player", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    b.end_text()
    return b.steps, b.reads


def part_q(b):
    """The second pilot (version 2): where the candidate record actors are, at a set game hour."""
    i, h = b.inputs, b.inputs["hour"]
    b.call("GlobalValue", [i["plugin"], h["id"]], question="hour", phase="the save's")
    b.flush()
    b.console(f"set {h['edid']} to {h['value']}", wait=WAIT_AFTER_OPEN)
    b.call("GlobalValue", [i["plugin"], h["id"]], question="hour", phase="set")
    b.flush()
    g = b.scratch["edid"]
    for c in i["candidates"]:
        b.console(f"coc {c['edid']}", wait=WAIT_AFTER_LOAD)
        b.call("Player", [], question="where", read="player", phase=c["role"])
        b.call("Scan", [i["plugin"], i["keywords"]["race_only"], SCAN_RADIUS], question="scan", place=c["role"])
        for r in c["refs"]:
            b.call("Ask", ["ref", i["plugin"], r["ref"], "where", 0], question="find", place=c["role"],
                   actor=r["role"], route="ref")
            b.call("Ask", ["near", i["plugin"], r["base"], "where", 0], question="find", place=c["role"],
                   actor=r["role"], route="near")
        b.flush()
        for r in c["refs"]:
            b.text += [f"set {g} to {SENTINEL}", f"set {g} to {form(r['ref'])}.getisid {form(r['base'])}"]
            b.call("GlobalValue", [i["plugin"], b.scratch["id"]], question="pick", place=c["role"], actor=r["role"],
                   route="prefix")
            b.flush()
            b.console(f"prid {form(r['ref'])}", wait=WAIT_AFTER_OPEN)
            b.text += [f"set {g} to {SENTINEL}", f"set {g} to getisid {form(r['base'])}"]
            b.call("GlobalValue", [i["plugin"], b.scratch["id"]], question="pick", place=c["role"], actor=r["role"],
                   route="prid")
            b.flush()


def part_b(b, pilot):
    """IT1's open cases (docs/c1.md, part B)."""
    i, d = b.inputs, b.inputs["b"]
    n = PILOT_DRAWS if pilot else DRAWS
    levels = LEVELS_B[:1] if pilot else LEVELS_B
    for t in d.get("templated", [])[: 1 if pilot else None]:
        b.call("InventoryPlaced", [i["plugin"], t["base"]], question="templated", actor=t["role"])
    b.flush()
    for level in levels:
        if level != 1:
            b.console(f"player.setlevel {level}", wait=WAIT_AFTER_SETLEVEL)
            b.call("Player", [], question="level", read="player", level=level)
            b.flush()
        for c in d["weapon_lists"][: 1 if pilot else None]:
            b.call("Draws", [i["plugin"], d["holder"], d["lists"][c["list"]]["id"], 1, n], question="ammo",
                   case=c["role"], list=c["list"], level=level, draws=n)
            b.flush(n * MS_PER_DRAW + DRAW_MARGIN_MS)
        if level == 1:
            for c in d["direct"][: 1 if pilot else None]:
                k = PILOT_DRAWS if pilot else DIRECT_DRAWS
                b.call("Draws", [i["plugin"], d["holder"], d["items"][c["item"]]["id"], 1, k], question="ammo",
                       case=c["role"], item=c["item"], level=level, draws=k)
                b.flush(k * MS_PER_DRAW + DRAW_MARGIN_MS)
    if pilot:
        return
    for c in d.get("global_cases", []):
        for value in GLOBAL_VALUES_B:
            b.call("SetGlobal", [i["plugin"], c["global"], value], question="change", change="list global",
                   value=value)
            b.flush(WAIT_AFTER_CHANGE)
            b.call("Draws", [i["plugin"], d["holder"], d["lists"][c["list"]]["id"], 1, DRAWS],
                   question="global_draws", case=c["role"], list=c["list"], global_value=value, draws=DRAWS)
            b.flush(DRAWS * MS_PER_DRAW + DRAW_MARGIN_MS)


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        if (p in ("B", "C") and not (inputs.get("b") or {}).get("lvlm_cases" if p == "C" else "holder")) or (
                p == "Q" and not inputs.get("candidates")):
            continue
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), console=sum(r.get("route") == "console" for r in reads),
                      minutes=math.ceil(wait_seconds(st) / 60))
    return out
