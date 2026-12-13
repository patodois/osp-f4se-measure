# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF12 (docs/cf12.md): confirmation batch 12. Eleven pending rules of the engine about condition functions and the
records a reference answers from, read at subjects no earlier input named: the console evaluates a condition function
into a scratch global (C1's route: `set GLOBAL to [player.]FUNCTION PARAMETER`, the reference picked by `prid` and
checked), and the probe reads the global and, where one exists, the Papyrus native of the same meaning (Ask, RefInfo,
GlobalValue, Values). The predictions and criteria are fixed in docs/cf12-preregistration.md, whose SHA-256 is pinned
here (PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF12 plan when
either differs. Records and places come from a private input under build/ (`cf12.json`), never from this file. Nothing
new in the plugin, the probe or the console's closed list.

One part, one launch (A): at the save's place, the player's actor values set and read, constant globals, the player's
base and keywords, and record actors picked by reference (faction, keyword, base); then for each listed place the
player moved there (120 seconds, then the plugin's snapshot: CF9 version 2's gate), the player's cell, location and sex,
and each listed reference of the place picked and read (base, cell, keyword).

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
PREREGISTRATION = "docs/cf12-preregistration.md"
PREREGISTRATION_SHA256 = "ffe3e09cc00b5f2488ac3b737075f9fa4f21c5ed1c2be4349d4f805170a6c0f7"
INPUTS_SHA256 = "3e73efca757ae8e7e7c55efda1a56a9b02c9afdfc3790f0ceeeec5adab605b9e"
PLUGIN = "Fallout4.esm"      # every record of the input is the first master's (load-order index 0)
BLOCK = 8
WAIT_PER_CALL = 2500
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_PICK = 2000       # C1's: `prid`, alone in its batch, then the wait
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CONSOLE = 3000
WAIT_AT_END = 10000
CELL_HEALTH = 5000           # DM1's: the player's health raised before the moves (no god mode)
SENTINEL = -7                # C1's: the scratch global's value before each read; left there, the line did not run
TOLERANCE = 1e-3
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
PLAYER_REF, PLAYER_BASE = 0x14, 0x7
SEX_PLACES = (0, -1)         # function 70 read at the first and the last place
RULES = dict(fn14="cond_fn_14_actor_value_v1", fn67="cond_fn_67_cell_v1", fn70="cond_fn_70_player_sex_v1",
             fn71="cond_fn_71_in_faction_v1", fn72="cond_fn_72_reference_base_v1",
             fn74="cond_fn_74_global_value_v1", fn359="cond_fn_359_in_location_v1",
             fn560="cond_fn_560_keyword_v1", keywords="vm_keyword_records_v1",
             base="vm_host_base_object_name_v1", player_base="vm_player_base_object_v1")
# Judged cases a rule needs to be confirmed (fixed before the run; about half to two thirds of the planned cases;
# function 70: one place's pair).
MIN = dict(fn14=3, fn67=12, fn70=2, fn71=4, fn72=12, fn74=3, fn359=6, fn560=14, keywords=6, base=6, player_base=2)
FUNCTIONS = dict(fn14="getvalue", fn67="getincell", fn70="getissex", fn71="getinfaction", fn72="getisid",
                 fn74="getglobalvalue", fn359="getincurrentlocation", fn560="haskeyword")
SAFE = ("open", "mark", "player", "refinfo", "globalvalue", "values", "ask")
ASKS = ("cell", "location", "sex", "keyword", "faction")
MOVETO = re.compile(r"player\.moveto ([0-9a-f]{8})")
SET = re.compile(r"set ([a-z][a-z0-9_]{0,99}) to (?:(-?[0-9]+)|(player\.)?([a-z]+) ([0-9a-f]{8}|male|female|[a-z][a-z0-9_]{0,99}))")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_PICK, WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_AT_END], load_gate=LOAD_GATE,
        cell_health=CELL_HEALTH, sentinel=SENTINEL, tolerance=TOLERANCE, player=[PLAYER_REF, PLAYER_BASE],
        sex_places=SEX_PLACES, rules=RULES, minimums=MIN, functions=FUNCTIONS, safe=SAFE, asks=ASKS,
        routes=["console set GLOBAL to [player.]FUNCTION PARAMETER after prid, checked by getisid pairs",
                "probe Ask, RefInfo, GlobalValue, Values"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def form(ident):
    """The load-order form ID the console takes (the first master: index 0)."""
    return f"{ident:08x}"


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf12.json: {what} needs an ID within the first master (1 to 0xFFFFFF)")
    return value


def _idents(values, what, least=1):
    if not isinstance(values, list) or len(values) < least:
        raise ValueError(f"cf12.json: {what} needs at least {least}")
    return [_ident(v, what) for v in values]


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"cf12.json: {what} need distinct short roles")


def picks(inputs):
    """Every reference the console picks, in the design's order: the actors, then each place's references."""
    return list(inputs["actors"]) + [r for p in inputs["places"] for r in p["refs"]]


def check_inputs(inputs):
    if inputs.get("plugins") != {PLUGIN: 0}:
        raise ValueError("cf12.json: plugins is the first master alone, at load-order index 0")
    if not EDID.fullmatch(str(inputs.get("health", ""))) or inputs.get("health_av") != 0x2D4:
        raise ValueError("cf12.json: health names the health actor value for the console")
    s = inputs.get("scratch") or {}
    _ident(s.get("id"), "scratch global")
    if not EDID.fullmatch(str(s.get("edid", ""))):
        raise ValueError("cf12.json: the scratch global's editor ID")
    p = inputs.get("player") or {}
    if p.get("ref") != PLAYER_REF or p.get("base") != PLAYER_BASE or p.get("sex") not in (0, 1):
        raise ValueError("cf12.json: the player's reference, base and the save's sex (0 or 1)")
    _ident(p.get("other_base"), "the player's other base")
    for k in ("kwda", "race_kwda"):
        _idents(p.get(k), "player " + k)
    _idents(p.get("keywords"), "player keywords", 2)
    avs = inputs.get("avs") or []
    _roles(avs, "actor values")
    for a in avs:
        _ident(a.get("id"), a["role"])
        v = a.get("values") or []
        if not EDID.fullmatch(str(a.get("edid", ""))) or len(v) != 2 or len(set(v)) != 2 or not all(
                type(x) is int and 1 < x < 1000 and x != SENTINEL for x in v):
            raise ValueError(f"cf12.json: {a['role']}: an editor ID and two distinct whole values from 2 to 999")
    if len(avs) < 2:
        raise ValueError("cf12.json: two actor values")
    gl = inputs.get("globals") or []
    _roles(gl, "globals")
    for g in gl:
        _ident(g.get("id"), g["role"])
        f = g.get("fltv")
        if not isinstance(f, (int, float)) or f != int(f) or not 2 <= f <= 30000:
            raise ValueError(f"cf12.json: {g['role']}: a constant global's whole value from 2 to 30000 (the scratch "
                             "global is a short)")
    if len(gl) < 3 or len({g["fltv"] for g in gl}) != len(gl):
        raise ValueError("cf12.json: at least three globals with distinct values")
    places = inputs.get("places") or []
    _roles(places, "places")
    cells = [x.get("cell") for x in places]
    for x in places:
        _ident(x.get("cell"), x["role"]); _ident(x.get("target"), x["role"]); _ident(x.get("unrelated"), x["role"])
        locs = _idents(x.get("locations"), x["role"] + " locations", 2)
        if x["unrelated"] in locs or x.get("other_cell") not in cells or x["other_cell"] == x["cell"]:
            raise ValueError(f"cf12.json: {x['role']}: an unrelated location off its chain and another listed place")
        _roles(x.get("refs") or [], x["role"] + " references")
        if len(x.get("refs") or []) < 2:
            raise ValueError(f"cf12.json: {x['role']}: at least two references")
        for r in x["refs"]:
            _ident(r.get("ref"), r["role"]); _ident(r.get("base"), r["role"])
            if r.get("cell") != x["cell"]:
                raise ValueError(f"cf12.json: {r['role']}: a reference of its place's cell")
            kw = _idents(r.get("kwda"), r["role"] + " base keywords")
            ks = _idents(r.get("keywords"), r["role"] + " keywords", 2)
            if ks[0] not in kw or ks[1] in kw:
                raise ValueError(f"cf12.json: {r['role']}: one keyword of its base, then one it does not carry")
    if len(places) < 3:
        raise ValueError("cf12.json: three places")
    acts = inputs.get("actors") or []
    _roles(acts, "actors")
    for a in acts:
        _ident(a.get("ref"), a["role"]); _ident(a.get("base"), a["role"]); _ident(a.get("race"), a["role"])
        _idents(a.get("race_kwda"), a["role"] + " race keywords")
        if not isinstance(a.get("kwda"), list) or not all(type(k) is int for k in a["kwda"]):
            raise ValueError(f"cf12.json: {a['role']}: its base's keywords (may be none)")
        _idents(a.get("keywords"), a["role"] + " keywords", 2)
        _idents(a.get("factions"), a["role"] + " factions", 1)
        if not isinstance(a.get("snam"), list) or not all(isinstance(s, list) and len(s) == 2 for s in a["snam"]):
            raise ValueError(f"cf12.json: {a['role']}: its base's factions with ranks")
    if len(acts) < 2:
        raise ValueError("cf12.json: at least two actors")
    roles = [x["role"] for x in avs + gl + places + acts + [r for x in places for r in x["refs"]]]
    if len(set(roles)) != len(roles):
        raise ValueError("cf12.json: roles are distinct over the whole input")
    bases = [r["base"] for r in picks(inputs)]
    if len(set(bases)) != len(bases) or PLAYER_BASE in bases or p["other_base"] == PLAYER_BASE:
        raise ValueError("cf12.json: every picked reference has its own base (the getisid pairs need it)")
    return inputs


# ---------------------------------------------------------------------------------------------------- predictions

def keyword_expect(subject, keyword):
    """vm_keyword_records_v1 and function 560: a placed reference carries its base's keywords, an actor also its
    race's."""
    return int(keyword in subject.get("kwda", []) or keyword in subject.get("race_kwda", []))


def faction_expect(actor, faction):
    """Function 71: a member when its base lists the faction at rank 0 or above (C1: a listed rank -1 is not)."""
    return int(any(f == faction and rank >= 0 for f, rank in actor["snam"]))


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def __init__(self, inputs, log):
        super().__init__(inputs, log)
        self.scratch = inputs["scratch"]

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def refill(self):
        return f"player.restoreav {self.inputs['health']} 1000000"

    def health(self):
        self.console(f"player.setav {self.inputs['health']} {CELL_HEALTH}", self.refill())

    def cond(self, rule, subject, parameter, expect, **meaning):
        """C1's console route, one read a batch: the scratch global set to the sentinel, then to the function's
        value on the player (`player.`) or on the console's pick (no prefix); the probe reads the global."""
        self.flush()
        prefix = "player." if subject == "player" else ""
        p = parameter if isinstance(parameter, str) else form(parameter)
        g = self.scratch["edid"]
        self.text += [f"set {g} to {SENTINEL}", f"set {g} to {prefix}{FUNCTIONS[rule]} {p}"]
        self.call("GlobalValue", [PLUGIN, self.scratch["id"]], question="cond", rule=rule, subject=subject,
                  parameter=p, expect=expect, **meaning)
        self.flush()

    def ask(self, rule, subject, what, ident, expect=None, **meaning):
        args = ["player", PLUGIN, 0] if subject == "player" else ["ref", PLUGIN, subject["ref"]]
        role = "player" if subject == "player" else subject["role"]
        return self.read("Ask", args + [what, ident], question="ask", rule=rule, subject=role, what=what,
                         parameter=form(ident) if ident else None, expect=expect, **meaning)

    def refinfo(self, row):
        return self.read("RefInfo", [PLUGIN, row["ref"]], question="ref", rule="base", subject=row["role"],
                         expect_ref=row["ref"], expect_base=row["base"], expect_cell=row.get("cell"))

    def player_ref(self, at):
        return self.read("RefInfo", [PLUGIN, PLAYER_REF], question="ref", rule="player_base", subject="player",
                         expect_ref=PLAYER_REF, expect_base=PLAYER_BASE, at=at)

    def pick(self, row, previous):
        """`prid` of the reference, then function 72 with its own base (1) and the previous pick's base (0): the
        pair also tells a pick that did not take (0 then 1: the previous one still picked)."""
        self.console(f"prid {form(row['ref'])}", wait=WAIT_AFTER_PICK)
        self.cond("fn72", "selected", row["base"], 1, pick=row["role"], case="own base")
        self.cond("fn72", "selected", previous, 0, pick=row["role"], case="previous base")


def part_a(b):
    i = b.inputs
    pl = i["player"]
    order = picks(i)
    previous = {r["role"]: order[k - 1]["base"] for k, r in enumerate(order)}
    # ---- at the save's place: function 74, the player's base, keywords and actor values
    for g in i["globals"]:
        b.read("GlobalValue", [PLUGIN, g["id"]], question="global", rule="fn74", subject=g["role"], expect=g["fltv"])
    b.flush()
    for g in i["globals"]:
        b.cond("fn74", "player", g["id"], g["fltv"], case=g["role"])
    b.cond("fn72", "player", PLAYER_BASE, 1, case="player base")
    b.cond("fn72", "player", pl["other_base"], 0, case="another base")
    for n, k in enumerate(pl["keywords"]):
        e = keyword_expect(pl, k)
        b.cond("fn560", "player", k, e, case=f"player keyword {n}")
        b.ask("keywords", "player", "keyword", k, e, case=f"player keyword {n}")
    b.flush()
    for a in i["avs"]:
        b.read("Values", ["player", 0, PLUGIN, a["id"]], question="values", rule="fn14", subject=a["role"],
               value=None)
        b.flush()
        for v in a["values"]:
            b.console(f"player.setav {a['edid']} {v}")
            b.cond("fn14", "player", a["edid"], v, case=f"{a['role']} set {v}")
            b.read("Values", ["player", 0, PLUGIN, a["id"]], question="values", rule="fn14", subject=a["role"],
                   value=v)
            b.flush()
    # ---- record actors, picked by reference wherever the game holds them
    for a in i["actors"]:
        b.refinfo(a)
        b.flush()
        b.pick(a, previous[a["role"]])
        for f in a["factions"]:
            e = faction_expect(a, f)
            b.cond("fn71", "selected", f, e, pick=a["role"], case="listed" if e else "not listed")
            b.ask("fn71", a, "faction", f, e, case="listed" if e else "not listed")
        for k in a["keywords"]:
            e = keyword_expect(a, k)
            b.cond("fn560", "selected", k, e, pick=a["role"], case=_kw_case(a, k))
            b.ask("keywords", a, "keyword", k, e, case=_kw_case(a, k))
        b.flush()
    # ---- the places
    b.health()
    last = len(i["places"]) - 1
    for n, p in enumerate(i["places"]):
        b.console(b.refill(), f"player.moveto {form(p['target'])}", wait=WAIT_AFTER_LOAD)
        b.text.append(f"snapshot load-{p['role']}")
        b.call("Player", [], question="where", phase=p["role"])
        b.ask("fn67", "player", "cell", p["cell"], 1, place=p["role"], gate=True)
        b.ask("fn359", "player", "location", p["locations"][0], 1, place=p["role"])
        b.player_ref(p["role"])
        for r in p["refs"]:
            b.refinfo(r)
        b.flush()
        b.cond("fn67", "player", p["cell"], 1, place=p["role"], case="own cell")
        b.cond("fn67", "player", p["other_cell"], 0, place=p["role"], case="another cell")
        for k, loc in enumerate(p["locations"]):
            b.cond("fn359", "player", loc, 1, place=p["role"], case=("own", "parent", "grandparent")[min(k, 2)]
                   if k < 3 else f"ancestor {k}")
        b.cond("fn359", "player", p["unrelated"], 0, place=p["role"], case="unrelated")
        if n in (SEX_PLACES[0], last if SEX_PLACES[1] == -1 else SEX_PLACES[1]):
            for word in ("male", "female"):
                b.cond("fn70", "player", word, int((pl["sex"] == 1) == (word == "female")), place=p["role"],
                       case=word)
            b.ask("fn70", "player", "sex", 0, pl["sex"], place=p["role"])
            b.flush()
        for r in p["refs"]:
            b.pick(r, previous[r["role"]])
            b.cond("fn67", "selected", r["cell"], 1, pick=r["role"], case="own cell")
            b.cond("fn67", "selected", p["other_cell"], 0, pick=r["role"], case="another cell")
            for k in r["keywords"]:
                b.cond("fn560", "selected", k, keyword_expect(r, k), pick=r["role"],
                       case="base keyword" if keyword_expect(r, k) else "not carried")


def _kw_case(a, k):
    if k in a["kwda"]:
        return "base keyword"
    return "race keyword" if k in a["race_kwda"] else "not carried"


def allowed_sets(inputs):
    """What the console's `set` may evaluate on each subject, from the input: (prefix, function) -> parameters."""
    i, pl = inputs, inputs["player"]
    pk = picks(i)
    place_cells = [p["cell"] for p in i["places"]]
    out = {("player.", "getglobalvalue"): {form(g["id"]) for g in i["globals"]},
           ("player.", "getisid"): {form(PLAYER_BASE), form(pl["other_base"])},
           ("player.", "haskeyword"): {form(k) for k in pl["keywords"]},
           ("player.", "getvalue"): {a["edid"].casefold() for a in i["avs"]},
           ("player.", "getincell"): {form(c) for c in place_cells},
           ("player.", "getincurrentlocation"): {form(x) for p in i["places"] for x in p["locations"] + [p["unrelated"]]},
           ("player.", "getissex"): {"male", "female"},
           ("", "getisid"): {form(r["base"]) for r in pk},
           ("", "getincell"): {form(c) for c in place_cells},
           ("", "haskeyword"): {form(k) for r in pk for k in r["keywords"]},
           ("", "getinfaction"): {form(f) for a in i["actors"] for f in a["factions"]}}
    return out


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, a probe call on the safe list (Ask only for cell, location, sex,
    keyword and faction reads), the player's health raised and restored (DM1's), the scratch global set to the sentinel
    or to one listed condition function of a listed parameter (on the player, or on the console's pick), `prid` of a
    listed reference, `player.setav` of a listed actor value to a listed value, or the player moved to a listed place.
    Nothing places, moves or harms an actor other than the player, saves, fires, equips, starts a quest or changes a
    global but the scratch one."""
    i = inputs or {}
    allowed = {"ospsnap", "qqq"}
    h = str(i.get("health", "")).casefold()
    if h:
        allowed |= {f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    allowed |= {f"player.setav {a['edid'].casefold()} {v}" for a in i.get("avs", []) for v in a["values"]}
    allowed |= {f"prid {form(r['ref'])}" for r in (picks(i) if i.get("places") else [])}
    targets = {form(p["target"]) for p in i.get("places", [])}
    sets = allowed_sets(i) if i.get("places") else {}
    scratch = str((i.get("scratch") or {}).get("edid", "")).casefold()
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = MOVETO.fullmatch(low)
            if m:
                if m.group(1) not in targets:
                    out.append(f"step {n}: a move to a reference the input does not list")
                continue
            m = SET.fullmatch(low)
            if m:
                g, number, prefix, function, parameter = m.groups()
                if g != scratch:
                    out.append(f"step {n}: set of a global other than the scratch global")
                elif number is not None:
                    if int(number) != SENTINEL:
                        out.append(f"step {n}: the scratch global set to a number other than the sentinel")
                elif parameter not in sets.get((prefix or "", function), set()):
                    out.append(f"step {n}: a condition function or parameter the input does not list")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and not re.fullmatch(r' "(?:player|ref)" "fallout4\.esm" [0-9]+ "(?:%s)" -?[0-9]+'
                                                          % "|".join(ASKS), m.group(2)):
                out.append(f"step {n}: Ask other than a read of the player or a reference")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF12 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.player_ref("start")
    b.flush()
    part_a(b)
    b.call("Player", [], question="where", phase="end")
    b.player_ref("end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF12 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, console reads per rule, batches, the waits' minutes, and
    the run's expected seconds = waits + batches x the per-batch console cost + the launch (the time-limit formula)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        per_rule = {}
        for r in reads:
            if r.get("rule"):
                per_rule[r["rule"]] = per_rule.get(r["rule"], 0) + 1
        out[p] = dict(reads=len(reads), per_rule=per_rule, batches=batches,
                      wait_minutes=math.ceil(wait_seconds(st) / 60), expected_seconds=math.ceil(expected),
                      expected_minutes=math.ceil(expected / 60))
    return out
