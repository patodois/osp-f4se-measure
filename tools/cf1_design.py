# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF1 (docs/cf1.md): confirmation batch 1. Five rules of the engine's registry that were written after looking at
measurement data (C1, AV1, DM1) are set as predictions before this run, at points no earlier run read, with the probe
mechanisms those experiments already used. The predictions are fixed in docs/cf1-preregistration.md, whose SHA-256 is
pinned here (PREREGISTRATION_SHA256) and checked by the harness before any launch. The records the design names come
from a private input under build/ (`cf1.json`), never from this file.

Two parts, each a separate run from the same level-1 save, never saved:

- A (reads only, besides actors placed at the player and the player's level): the player is taken to two interior
  places whose location has a parent and a grandparent; there the player and five actors placed by the console are
  read for condition function 359 against the own location, its parent, its grandparent and an unrelated one, for
  function 73 and GetFactionRank against two factions their bases do not list, and for function 560 and HasKeyword
  (on the reference and on its base) against a keyword the base's own list holds, one only its race holds and one
  nothing gives; two routes each, as C1 did (the console's own evaluation into a scratch global, and the Papyrus
  native through the probe's Ask). Then the player's level is set to 13, 17 and 26 and, at each level and at the
  save's level 1, one initially disabled actor of each of eleven relative-level bases is placed and its level read
  (the probe's Placed, as AV1 did).
- B (DM1's shot route): from DM1's start place, with DM1's hit counter attached, a placed actor is shot by the player
  with two energy weapons, eight single shots a point, at energy resistances DM1 did not set and two controls with a
  physical resistance (the probe's Setv, FireAt; DM1's builder, unchanged).

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...), each with the prediction fixed before the run.
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait
import dm1_design

VERSION = 1
PARTS = ("A", "B")
# docs/cf1-preregistration.md, fixed before the run sheet existed.
PREREGISTRATION = "docs/cf1-preregistration.md"
PREREGISTRATION_SHA256 = "250af05b665e5b59b94298e5a5b65646b5e0a9118e8bcab76fd796196dba4208"
# The private input build/experiments/cf1.json, fixed with the pre-registration (it names its SHA-256).
INPUTS_SHA256 = "5e92b843c95f656f18126bc929375388ef5b00e33d1eacc1e3df0cb7ef34445c"
SENTINEL = -7
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 30000
WAIT_AFTER_PLACE = 3000
WAIT_AFTER_SETLEVEL = 1500
WAIT_AT_END = 15000
LEVELS = (1, 13, 17, 26)
SHOTS = 8
# Part B's shot points: (weapon role, physical resistance, energy resistance) of the victim, in order. The first point
# of each weapon (both resistances 0) is its reference: the loss at 0 that the rule scales.
SHOT_POINTS = (("energy", 0, 0), ("energy", 0, 2), ("energy", 0, 25), ("energy", 0, 75), ("energy", 0, 300),
               ("energy", 0, 20000), ("energy", 200, 0), ("energy", 100, 25),
               ("energy_alt", 0, 0), ("energy_alt", 0, 5), ("energy_alt", 0, 40), ("energy_alt", 0, 150))
LOCATIONS = ("own", "parent", "grandparent", "unrelated")
FACTIONS = ("u1", "u2")
KEYWORDS = ("own", "race_only", "none")
# The settings DM1 and E2 read in the running game (f32 0.15, 0.365, 0.05 and 0.99); the predictions hold with them.
ENERGY_SETTINGS = dict(factor=0.15000000596046448, exponent=0.36500000953674316, min_reduction=0.05000000074505806,
                       max_reduction=0.9900000095367432)
RULES = {
    359: "cond_fn_359_parent_grandparent_c1_v1",
    73: "faction_rank_not_member_c1_v1",
    560: "keyword_base_form_own_c1_v1",
    "relative": "av_level_relative_zero_av1_v1",
    "relative_floor": "av_level_relative_floor_v1",
    "energy": "damage_typed_energy_dm1_v1",
    "factor_two": "damage_player_shot_factor_two_v1",
}
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _edid(value, what):
    if not isinstance(value, str) or not EDID.fullmatch(value):
        raise ValueError(f"cf1.json: {what} needs an editor ID")
    return value


def check_inputs(inputs, part="A"):
    """The private input's shape and the facts the predictions rest on; raises ValueError. Every record is in the
    first master (index 0), so its load-order form ID is its ID within the plugin."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("cf1.json: plugin is the first master (its load-order index is 0)")
    if part == "B":
        return check_b(inputs)
    g = inputs.get("scratch", {})
    _ident(g.get("id"), "scratch global")
    _edid(g.get("edid"), "scratch global")
    subjects = inputs.get("subjects", {})
    for k in FACTIONS:
        _ident(inputs.get("factions", {}).get(k), "faction " + k)
    for k in ("race_only", "none"):
        _ident(inputs.get("keywords", {}).get(k), "keyword " + k)
    if len(subjects) < 3:
        raise ValueError("cf1.json: at least three placed subjects")
    for role, s in subjects.items():
        if not ROLE.fullmatch(role):
            raise ValueError("cf1.json: a subject has a role")
        _ident(s.get("base"), role + " base")
        _ident(s.get("own_keyword"), role + " own keyword")
        if s.get("templated") is not False:
            raise ValueError(f"cf1.json: {role}: the rules speak of untemplated bases")
        snam = {int(k): v for k, v in s.get("snam", {}).items()}
        for k in FACTIONS:
            f = inputs["factions"][k]
            if f in snam or f == s.get("crif"):
                raise ValueError(f"cf1.json: {role} lists faction {k} (or has it as its crime faction)")
        kwda, race = set(s.get("kwda", [])), set(s.get("race_kwda", []))
        if s["own_keyword"] not in kwda or s["own_keyword"] in race:
            raise ValueError(f"cf1.json: {role}: the own keyword is in its base's list and not its race's")
        if inputs["keywords"]["race_only"] in kwda or inputs["keywords"]["race_only"] not in race:
            raise ValueError(f"cf1.json: {role}: the race-only keyword is its race's and not its base's")
        if inputs["keywords"]["none"] in kwda | race:
            raise ValueError(f"cf1.json: {role}: the keyword nothing gives is in a list")
    places = inputs.get("places", [])
    if len(places) < 2:
        raise ValueError("cf1.json: two places")
    seen = []
    for p in places:
        if not ROLE.fullmatch(p.get("role", "")):
            raise ValueError("cf1.json: a place has a role")
        _ident(p.get("id"), "place")
        _edid(p.get("edid"), "place")
        locs = p.get("locations", {})
        for k in LOCATIONS:
            _ident(locs.get(k), f"{p['role']} location {k}")
        if len({locs[k] for k in LOCATIONS}) != 4:
            raise ValueError(f"cf1.json: {p['role']}: four different locations")
        for s in p.get("subjects", []):
            if s not in subjects or s in seen:
                raise ValueError("cf1.json: each subject is placed in one place")
            seen.append(s)
    if sorted(seen) != sorted(subjects):
        raise ValueError("cf1.json: every subject is placed")
    rel = inputs.get("relative", [])
    if len(rel) < 3:
        raise ValueError("cf1.json: at least three relative-level bases")
    for r in rel:
        if not ROLE.fullmatch(r.get("role", "")):
            raise ValueError("cf1.json: a relative base has a role")
        _ident(r.get("base"), r["role"])
        if r.get("relative") is not True or r.get("templated") is not False:
            raise ValueError(f"cf1.json: {r['role']}: an untemplated base with the relative flag")
        for k in ("word", "min", "max"):
            if type(r.get(k)) is not int or not 0 <= r[k] <= 0xFFFF:
                raise ValueError(f"cf1.json: {r['role']}: {k} is a 16-bit word")
    return inputs


def check_b(inputs):
    b = inputs.get("b")
    if not isinstance(b, dict):
        raise ValueError("cf1.json: part B needs the b section")
    _edid(b.get("start_cell"), "start cell")
    _ident(b.get("victim", {}).get("base"), "victim base")
    if set(b.get("avs", {})) != set(dm1_design.AV_INDEX):
        raise ValueError("cf1.json: b.avs names exactly DM1's actor values")
    for role, av in b["avs"].items():
        _ident(av.get("id"), "av " + role)
        _edid(av.get("edid"), "av " + role)
    roles = {t.get("role") for t in b.get("typed", [])}
    if roles != {w for w, _, _ in SHOT_POINTS}:
        raise ValueError("cf1.json: b.typed holds the two energy weapons, roles energy and energy_alt")
    for t in b["typed"]:
        if t.get("type") != "energy":
            raise ValueError("cf1.json: both weapons are energy weapons")
        _ident(t.get("id"), t["role"])
        _ident(t.get("ammo"), t["role"] + " ammo")
        if type(t.get("typed_damage")) is not int or t["typed_damage"] <= 0 or t.get("base_damage") != 0:
            raise ValueError("cf1.json: a weapon's typed amount is a positive whole number, its base damage 0")
    s = b.get("settings", {})
    for k, v in ENERGY_SETTINGS.items():
        if not isinstance(s.get(k), dict) or abs(s[k].get("energy", math.nan) - v) > 1e-12:
            raise ValueError("cf1.json: the energy settings are E2's (the predictions rest on them)")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, sentinel=SENTINEL, waits=[
        WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_PLACE, WAIT_AFTER_SETLEVEL, WAIT_AT_END], levels=LEVELS,
        shots=SHOTS, shot_points=SHOT_POINTS, locations=LOCATIONS, factions=FACTIONS, keywords=KEYWORDS,
        energy_settings=ENERGY_SETTINGS, rules={str(k): v for k, v in RULES.items()}, dm1_design=dm1_design.design_digest(),
        routes=["console set GLOBAL to [player.]FUNCTION", "probe Ask", "probe Placed", "probe Setv and FireAt"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def form(ident):
    """The load-order form ID the console takes (the first master: index 0)."""
    return f"{ident:08x}"


def relative_level(player, word, low, high):
    """The level the rules predict for a base with the relative flag: player x word / 1000 rounded down (the pending
    floor rule), held to the record's bounds as written: a lower bound of 0 stays 0 (the observed rule), an upper
    bound of 0 is none. The engine's avstore::level gives the same (osp-fo4 tests, confirm_batch_1)."""
    v = max((player * word) // 1000, low)
    return min(v, high) if high else v


def energy_multiplier(typed, energy_resistance, s=ENERGY_SETTINGS):
    """clamp((f x T / R)^e, min, max), 1 at R 0: the rule's multiplier on the loss at energy resistance 0."""
    if energy_resistance <= 0:
        return 1.0
    m = (s["factor"] * typed / energy_resistance) ** s["exponent"]
    return min(max(m, s["min_reduction"]), s["max_reduction"])


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.scratch = inputs["scratch"]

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
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def cond(self, row, subject, place, function, parameter, **meaning):
        """The console route (C1's): the scratch global set to a sentinel, then to the condition function's value of
        the player or of the console's pick (`selected`); the probe reads the global. One read, one batch."""
        prefix = "player." if subject == "player" else ""
        g = self.scratch["edid"]
        self.text += [f"set {g} to {SENTINEL}", f"set {g} to {prefix}{function} {form(parameter)}"]
        role = meaning.pop("role")
        self.call("GlobalValue", [self.plugin, self.scratch["id"]], question="cond", route="console", row=row,
                  subject=role, place=place,
                  cond_function=function, parameter=form(parameter), **meaning)
        self.flush()

    def ask(self, row, subject, place, what, ident, **meaning):
        """The Papyrus route (probe Ask): the player, or the actor of the subject's base nearest the player."""
        args = ["player", self.plugin, 0] if subject == "player" else [
            "near", self.plugin, self.inputs["subjects"][subject]["base"]]
        self.call("Ask", args + [what, ident], question="cond", route="papyrus", row=row, subject=subject,
                  place=place, what=what, parameter=form(ident), **meaning)


def part_a(b):
    i = b.inputs
    for p in i["places"]:
        b.console(f"coc {p['edid']}", wait=WAIT_AFTER_LOAD)
        b.text.append(f"snapshot at_{p['role']}")
        b.call("Player", [], question="where", place=p["role"])
        b.flush()
        for s in ["player"] + p["subjects"]:
            console = "player" if s == "player" else "selected"
            if s != "player":
                base = i["subjects"][s]["base"]
                b.console(f"player.placeatme {form(base)} 1", "picklastref", wait=WAIT_AFTER_PLACE)
                b.cond(0, console, p["role"], "getisid", base, role=s, case="pick is the placed base", expect=1)
            # Where the subject is: its parent cell (67, both routes) and its current location (the Ask location
            # read below writes it); a 359 case is judged only when the current location is the place's own.
            b.cond(67, console, p["role"], "getincell", p["id"], role=s, case="place", expect=1)
            b.ask(67, s, p["role"], "cell", p["id"], case="place", expect=1)
            b.flush()
            for k in LOCATIONS:
                expect = 0 if k == "unrelated" else 1
                b.cond(359, console, p["role"], "getincurrentlocation", p["locations"][k], role=s, case=k,
                       expect=expect)
                b.ask(359, s, p["role"], "location", p["locations"][k], case=k, expect=expect)
            b.flush()
            if s == "player":
                continue
            facts = i["subjects"][s]
            for k in FACTIONS:
                f = i["factions"][k]
                b.cond(73, console, p["role"], "getfactionrank", f, role=s, case=k, expect=-2)
                b.ask(73, s, p["role"], "faction", f, case=k, expect=-2, expect_member=0)
            b.flush()
            for k in KEYWORDS:
                kw = facts["own_keyword"] if k == "own" else i["keywords"][k]
                on_ref, on_base = {"own": (1, 1), "race_only": (1, 0), "none": (0, 0)}[k]
                b.cond(560, console, p["role"], "haskeyword", kw, role=s, case=k, expect=on_ref)
                b.ask(560, s, p["role"], "keyword", kw, case=k, expect=on_ref, expect_base=on_base)
            b.flush()
    for level in LEVELS:
        if level != 1:
            b.console(f"player.setlevel {level}", wait=WAIT_AFTER_SETLEVEL)
        b.call("Player", [], question="level", level=level)
        b.flush()
        for r in i["relative"]:
            b.call("Placed", [b.plugin, r["base"], "none", 0], question="relative", base=r["role"], level=level,
                   word=r["word"], low=r["min"], high=r["max"],
                   expect=relative_level(level, r["word"], r["min"], r["max"]),
                   rule=RULES["relative"] if (level * r["word"]) // 1000 < 1 else RULES["relative_floor"])
        b.flush()


def part_b(inputs, log):
    """DM1's shot route, its builder unchanged: setup (start place, hit counter, the player's health), one victim in
    slot 2, eight shots a point, the victim removed."""
    d = dict(inputs["b"], plugin=inputs["plugin"])
    b = dm1_design._Builder(d, log)
    b.setup()
    b.spawn(2, d["victim"]["base"], "shot victim", health=dm1_design.VICTIM_HEALTH)
    typed = {t["role"]: t for t in d["typed"]}
    for weapon, dr, er in SHOT_POINTS:
        b.shots(2, dr, SHOTS, weapon=weapon, er=er)
        r = b.reads[-1]
        t = typed[weapon]["typed_damage"]
        r.update(typed_damage=t, multiplier=round(energy_multiplier(t, er), 6), reference=dr == 0 and er == 0,
                 factor_two_loss=round(2 * t * energy_multiplier(t, er), 4), rule=RULES["energy"])
    b.call("Remove", [2], question="remove", slot=2)
    b.flush()
    b.clock("end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    return parse_sequence("\n".join(b.text) + "\n"), b.reads


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("CF1 part is A or B")
    check_inputs(inputs, part)
    if part == "B":
        return part_b(inputs, log)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}"]
    b.text.append("snapshot start")
    b.call("Player", [], question="where", place="start")
    b.flush()
    part_a(b)
    b.call("Player", [], question="where", place="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    return parse_sequence("\n".join(b.text) + "\n"), b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        if p == "B" and not inputs.get("b"):
            continue
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), console=sum(r.get("route") == "console" for r in reads),
                      minutes=math.ceil(wait_seconds(st) / 60))
    return out
