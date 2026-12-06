# SPDX-License-Identifier: MIT OR Apache-2.0
"""EF1 (docs/ef1.md): effects of the game's own items and spells on the player, applied by the probe (consumed,
cast, added, removed, dispelled; perks added and removed) or by the console, and read by the probe (actor values with
their base and percentage, HasMagicEffect, HasSpell, HasPerk) and by the console's condition functions. No plugin of
ours. The design is fixed here; the records it names come from a private input under build/ (`ef1.json`), never from
this file.

Parts, each a separate run from the level-1 save, never saved:

- P, the pilot (reported only): one case of each route (a rate, an instant entry, a spell cast, a perk added during
  an effect, AddSpell and RemoveSpell, the console's condition function 214, two actors' spells, 15 doses, an actor's
  death), short.
- A, the shapes: rates, instants, layers, signs, durations at two timescales, stacking of the same and of different
  effects, conditions at the start, AddSpell and RemoveSpell, DispelSpell, abilities, rads against health, the
  condition functions 214 and 264 by the console, a cell change and an actor's death.
- B, start spells and addiction: HasSpell of the listed and of control spells on the player and on placed actors; an
  ingestible with an addiction consumed many times. Design 2 (after the pilot): the addiction spell added and removed
  as a control of the reads; twelve doses never cured, then the reads for 330 s; the game's own cure; fresh doses
  (the cure before each) and cycles (the cure, then doses until an addiction is read or twelve).

- C (design 3, after part A): the cases of the sign and AddSpell rules again, with the five attributes set to 5 by
  the console first (part A's level-1 player had them at 1, where a -1 entry did not move them).

Design 2 also restores (console `restoreav`) every actor value whose layer a case judges before the case, so the
case starts with no damage on it (docs/ef1.md, "Design 2").

`steps(part, inputs, log)` returns the harness steps (experiment_core format) and the list of reads: one dict per
probe call, keyed by its tag (`k0`, ...).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 3
PARTS = ("P", "A", "B", "C")
ATTRIBUTES = ("perception", "intelligence", "charisma", "strength", "endurance")
ATTRIBUTE_LEVEL = 5          # part C: the attributes set above the floor a -1 entry cannot pass at 1 (part A)
ATTRIBUTE_WAIT_MS = 130000   # part C: harm_attr_end read more than its 120 s entry after harm_attr
WAIT_AFTER_LOAD = 15000
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CHANGE = 3000
WAIT_AT_END = 10000
TRACK_MARGIN_MS = 6000      # after an EfTrack call of S seconds: S * 1000 + this
DOSE_MS = 1700              # EfAddict and EfDose mode 2: 1.0 s to the read, 0.5 or 0.3 s after it, and the calls
FRESH_DOSE_MS = 2200        # EfDose mode 1: the cure and 0.5 s, the dose and 1.0 s, 0.3 s
CYCLE_MS = 700 + 12 * 1500  # EfDose mode 3: the cure, then at most 12 doses
DOSE_MARGIN_MS = 10000
KILL_WAIT_MS = 8000         # KillSlot reads at 0, 1 and 3 s
PLAYER_HEALTH = 1000        # the player's health base for every part (DM1's), so rads and damage never kill
SENTINEL = -7               # the scratch global before each condition read (a value no condition gives)
PILOT_DOSES = 15
FRESH_DOSES = 300
WALK_DOSES = 12             # never cured: the odds pass every value the pilot read
WALK_TRACK_S = 330          # then the reads past the end of the item's 300 s entries
CYCLES = 25
CYCLE_MAX = 12              # papyrus/osp_probe.psc EfDose
BATCH_OVERHEAD_S = 8        # the pilot: 458 s more than its waits over 57 batches (console typing, opening, closing)
AV_INDEX = dict(health=0, ap=1, speed=2, poison=3, perception=4, intelligence=5, charisma=6, strength=7, addiction=8,
                addictioncount=9, endurance=10, carryweight=11, rads=16)
# EfTrack's actions (papyrus/osp_probe.psc EfAct)
CONSUME, CAST, ADDSPELL, NONE, REMOVESPELL, ADDPERK, REMOVEPERK, DISPEL, KILL = 1, 2, 3, 4, 5, 6, 7, 8, 9
FORM_ROLES = dict(item=("heal", "heal_big", "instant", "rads_down", "harm", "harm_attr", "cond_rate", "ap_instant", "addictive",
                        "fortify", "cure"),
                  spell=("spell_short", "ability_attr", "ability_count", "addiction_spell"),
                  mgef=("effect_short", "effect_fortify", "effect_addiction"),
                  perk=("perk_cond", "perk_rads_a", "perk_rads_b"))
DOSE_FORMS = ("addictive", "cure", "addiction_spell", "effect_addiction")  # EfDose: of the first master
SPELL_ROLES = ("player", "npc_a", "npc_b", "npc_c", "npc_d")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN_FILE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\.esm")


def how(first, second=0, at=0.0, on_extra=False):
    """EfTrack's aiHow: the first action, the second, its time in tenths of a second, and its form."""
    return first + 10 * second + 100 * int(round(at * 10)) + (1000000 if on_extra else 0)


def mask(roles, slot=0):
    return sum(1 << AV_INDEX[r] for r in roles) + slot * (1 << 20)


def form(ident):
    """The load-order form ID as the console takes it (the first master: index 0)."""
    return f"{ident:08x}"


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"ef1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("ef1.json: plugin is the first master (its load-order index is 0)")
    for k in ("start_cell", "other_cell"):
        if not EDID.fullmatch(inputs.get(k, "")):
            raise ValueError(f"ef1.json: {k} is an editor ID")
    avs = inputs.get("avs", {})
    if set(avs) != set(AV_INDEX):
        raise ValueError("ef1.json: avs names exactly " + ", ".join(AV_INDEX))
    for role, av in avs.items():
        _ident(av.get("id"), role)
        if not EDID.fullmatch(av.get("edid", "")):
            raise ValueError(f"ef1.json: {role} needs its editor ID")
    forms = inputs.get("forms", {})
    for kind, roles in FORM_ROLES.items():
        for role in roles:
            f = forms.get(role)
            if not f or f.get("kind") != kind or not PLUGIN_FILE.fullmatch(f.get("plugin", "")):
                raise ValueError(f"ef1.json: {role} is a {kind} of a known plugin")
            _ident(f.get("id"), role)
            if kind != "item" and f["plugin"] != "Fallout4.esm":
                raise ValueError(f"ef1.json: {role} is in the first master (the console names it)")
            for e in f.get("entries", []):
                if e.get("av") is not None and e["av"] not in AV_INDEX:
                    raise ValueError(f"ef1.json: an entry of {role} names an actor value role or none")
                if not all(isinstance(e.get(k), (int, float)) for k in ("arch", "flags", "mag", "dur")):
                    raise ValueError(f"ef1.json: an entry of {role} has arch, flags, mag and dur")
    for role in DOSE_FORMS:
        if forms[role]["plugin"] != inputs["plugin"] or forms[role]["id"] > 2000000:
            raise ValueError(f"ef1.json: {role} is in the first master, with an ID EfDose takes")
    for g in ("scratch", "timescale"):
        x = inputs.get("globals", {}).get(g, {})
        _ident(x.get("id"), g)
        if not EDID.fullmatch(x.get("edid", "")):
            raise ValueError(f"ef1.json: the {g} global needs its editor ID")
    _ident(inputs.get("victim"), "victim")
    cases = inputs.get("spell_cases", [])
    if [c.get("role") for c in cases] != list(SPELL_ROLES):
        raise ValueError("ef1.json: spell_cases are " + ", ".join(SPELL_ROLES) + " in that order")
    for c in cases:
        if c["role"] == "player" and c.get("base") != 0 or c["role"] != "player" and _ident(c.get("base"), c["role"]) <= 0:
            raise ValueError("ef1.json: the player's base is 0, an actor's its own")
        spells = c.get("listed", []) + c.get("controls", [])
        if not c.get("listed") or len(spells) > 4 or len(set(spells)) != len(spells):
            raise ValueError(f"ef1.json: {c['role']} has 1 to 4 distinct spells, listed first")
        for s in spells:
            _ident(s, c["role"] + " spell")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_LOAD, WAIT_AFTER_OPEN, WAIT_AFTER_CHANGE,
        WAIT_AT_END, TRACK_MARGIN_MS, DOSE_MS, DOSE_MARGIN_MS, KILL_WAIT_MS], health=PLAYER_HEALTH,
        attributes=[ATTRIBUTES, ATTRIBUTE_LEVEL, ATTRIBUTE_WAIT_MS],
        sentinel=SENTINEL, doses=[PILOT_DOSES, FRESH_DOSES, WALK_DOSES, WALK_TRACK_S, CYCLES, CYCLE_MAX, FRESH_DOSE_MS,
        CYCLE_MS], av_index=AV_INDEX, forms=FORM_ROLES,
        spell_roles=SPELL_ROLES, cases=[c for p in PARTS for c in case_names(p)],
        reads=["aps", "HitsArm", "HitsAv", "EfTrack", "EfSpells", "EfAddict", "EfDose", "GlobalValue", "Spawn",
               "KillSlot", "Remove", "console set", "console hasperk/hasmagiceffect/hasspell",
               "console restoreav before a layer case"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.cases = []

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
        """Ends a batch of probe calls with a mark and the wait they need (one read, one batch)."""
        if not self.pending:
            return
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else probe_wait(self.pending + 1))
        self.pending = 0

    def console(self, *lines, wait=WAIT_AFTER_CHANGE):
        """Console changes, alone in their batch, then a wait."""
        self.flush()
        self.text.extend(lines)
        self.wait(wait)

    def av(self, role):
        return self.inputs["avs"][role]["edid"]

    def health(self, damage=0, ap_damage=0, restore=()):
        """The player's health restored to its maximum (and the actor values of `restore`: no damage on them), then
        damaged by the console (each alone in its batch)."""
        self.console(f"player.restoreav {self.av('health')} 1000000", f"player.restoreav {self.av('ap')} 1000000",
                     *[f"player.restoreav {self.av(r)} 1000000" for r in restore])
        lines = []
        if damage:
            lines.append(f"player.damageav {self.av('health')} {damage}")
        if ap_damage:
            lines.append(f"player.damageav {self.av('ap')} {ap_damage}")
        if lines:
            self.console(*lines)

    def track(self, case, role, action, seconds, avs, second=0, at=0.0, extra=None, on_extra=False, slot=0,
              **meaning):
        """One EfTrack call alone in its batch, then a wait longer than it runs."""
        self.flush()
        f = self.inputs["forms"].get(role) if role else None
        x = self.inputs["forms"].get(extra) if extra else None
        plugin = f["plugin"] if f else self.plugin
        if x and x["plugin"] != plugin:
            raise ValueError("EfTrack's two forms are of one plugin")
        self.call("EfTrack", [plugin, f["id"] if f else 0, how(action, second, at, on_extra), seconds,
                              x["id"] if x else 0, mask(avs, slot)],
                  question="track", case=case, form=role, action=action, second=second, at=at, extra=extra,
                  on_extra=on_extra, seconds=seconds, avs=list(avs), slot=slot, **meaning)
        self.cases.append(case)
        self.flush(seconds * 1000 + TRACK_MARGIN_MS)

    def read_global(self, role, case, phase):
        g = self.inputs["globals"][role]
        self.call("GlobalValue", [self.plugin, g["id"]], question="global", global_role=role, case=case, phase=phase)
        self.flush()

    def condition(self, case, function, role, phase):
        """The console's condition function on the player, into the scratch global: first the sentinel (read), then
        the function's value (read); each set alone in its batch, each read alone in its own."""
        g = self.inputs["globals"]["scratch"]["edid"]
        self.console(f"set {g} to {SENTINEL}")
        self.read_global("scratch", case, phase + " sentinel")
        self.console(f"set {g} to player.{function} {form(self.inputs['forms'][role]['id'])}")
        self.read_global("scratch", case, phase)
        self.cases.append(case)

    def start(self, attributes=False):
        i = self.inputs
        self.text += [f"coc {i['start_cell']}"]
        self.wait(WAIT_AFTER_LOAD)
        self.text += [probe_command("Open", self.log, "open")]
        self.wait(WAIT_AFTER_OPEN)
        self.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
        self.call("HitsArm", [], question="arm")
        self.flush()  # the instance is started before any actor value is put in it (calls of one batch may overlap)
        for role, index in AV_INDEX.items():
            self.call("HitsAv", [index, self.plugin, i["avs"][role]["id"]], question="av", av=role)
        self.flush()
        self.console("player.removeallitems", f"player.setav {self.av('health')} {PLAYER_HEALTH}",
                     f"player.restoreav {self.av('health')} 1000000",
                     *([f"player.setav {self.av(r)} {ATTRIBUTE_LEVEL}" for r in ATTRIBUTES] if attributes else []))
        self.track("start", None, NONE, 1, list(AV_INDEX))
        for perk in ("perk_rads_a", "perk_rads_b", "perk_cond"):
            self.condition("perks", "hasperk", perk, perk)

    def end(self):
        self.track("end", None, NONE, 1, list(AV_INDEX))
        self.read_global("timescale", "end", "end")
        self.flush(WAIT_AT_END)
        self.text.append("qqq")

    # ------------------------------------------------------------------ cases
    def rads_cut(self, pilot=False):
        """Rads raised by the console (modav: AV1 measured it moves the modifier), health at full and after 50 damage."""
        rads, h = self.av("rads"), self.av("health")
        self.health()
        self.track("rads_0_full", None, NONE, 2, ["health", "rads"])
        steps = [(100, 100)] if pilot else [(100, 100), (400, 500)]
        for add, total in steps:
            self.console(f"player.modav {rads} {add}", f"player.restoreav {h} 1000000")
            self.track(f"rads_{total}_full", None, NONE, 2, ["health", "rads"], rads=total)
            self.console(f"player.damageav {h} 50")
            self.track(f"rads_{total}_hurt", None, NONE, 2, ["health", "rads"], rads=total, damage=50)
        self.console(f"player.modav {rads} -{steps[-1][1]}", f"player.restoreav {h} 1000000")
        self.track("rads_back", None, NONE, 2, ["health", "rads"], rads=0)

    def heal(self, case, damage=200, seconds=14, **kw):
        self.health(damage)
        self.track(case, "heal", CONSUME, seconds, ["health"], damage=damage, **kw)

    def timescale(self, value, case):
        self.console(f"set {self.inputs['globals']['timescale']['edid']} to {value}")
        self.read_global("timescale", case, f"set {value}")

    def death(self):
        self.flush()
        self.call("Spawn", [1, self.plugin, self.inputs["victim"], PLAYER_HEALTH, 1], question="spawn", slot=1)
        self.flush(WAIT_AFTER_CHANGE + probe_wait(2))
        self.track("death_cast", "spell_short", CAST, 3, ["speed"], extra="effect_short", slot=1)
        self.call("KillSlot", [1, -1], question="kill", slot=1)
        self.flush(KILL_WAIT_MS)
        self.track("death_after", "spell_short", NONE, 3, ["speed"], extra="effect_short", slot=1)
        self.call("Remove", [1], question="remove", slot=1)
        self.flush()

    def fn214(self, restore=False):
        self.condition("fn214", "hasmagiceffect", "effect_fortify", "before")
        if restore:
            self.health(restore=("poison",))
        self.track("fortify", "fortify", CONSUME, 3, ["poison"], extra="effect_fortify")
        self.condition("fn214", "hasmagiceffect", "effect_fortify", "during")

    def fn264(self):
        self.condition("fn264", "hasspell", "ability_attr", "before")
        self.track("ability_add", "ability_attr", ADDSPELL, 2, ["charisma"])
        self.condition("fn264", "hasspell", "ability_attr", "held")
        self.track("ability_remove", "ability_attr", REMOVESPELL, 2, ["charisma"])
        self.condition("fn264", "hasspell", "ability_attr", "removed")

    def spells(self, roles):
        for c in self.inputs["spell_cases"]:
            if c["role"] in roles:
                ids = (c["listed"] + c["controls"] + [0, 0, 0, 0])[:4]
                self.call("EfSpells", [self.plugin, c["base"]] + ids, question="spells", case=c["role"],
                          listed=len(c["listed"]), controls=len(c["controls"]))
                self.cases.append("spells_" + c["role"])
                self.flush(WAIT_AFTER_CHANGE + probe_wait(2))

    def addict(self, case, doses, mode):
        f = self.inputs["forms"]
        self.flush()
        self.call("EfAddict", [self.plugin, f["addictive"]["id"], AV_INDEX["addiction"], f["addiction_spell"]["id"], doses,
                               mode], question="addict", case=case, doses=doses, mode=mode)
        self.cases.append(case)
        self.flush(doses * DOSE_MS + DOSE_MARGIN_MS)

    def dose(self, case, mode, n):
        """EfDose (design 2): MODE + 10 * N + the odds' and the count's slots."""
        f = self.inputs["forms"]
        plan = mode + 10 * n + 100000 * AV_INDEX["addiction"] + 10000000 * AV_INDEX["addictioncount"]
        self.flush()
        self.call("EfDose", [self.plugin, f["addictive"]["id"], f["cure"]["id"], f["addiction_spell"]["id"],
                             f["effect_addiction"]["id"], plan], question="dose", case=case, mode=mode, n=n)
        self.cases.append(case)
        self.flush(n * {1: FRESH_DOSE_MS, 2: DOSE_MS, 3: CYCLE_MS}[mode] + DOSE_MARGIN_MS)

    def end_text(self):
        steps = parse_sequence("\n".join(self.text) + "\n")
        self.text = []
        return steps


def _part(b, part):
    if part == "P":
        b.rads_cut(pilot=True)
        b.heal("heal_rate")
        b.health(100)
        b.track("instant", "instant", CONSUME, 5, ["health", "rads"], damage=100)
        b.track("spell_cast", "spell_short", CAST, 12, ["speed"], extra="effect_short")
        b.health(200)
        b.track("cond_add", "cond_rate", CONSUME, 14, ["health", "rads"], second=ADDPERK, at=3.0,
                extra="perk_cond", damage=200)
        b.track("addspell_pilot", "spell_short", ADDSPELL, 13, ["speed"], second=REMOVESPELL, at=10.0,
                extra="effect_short")
        b.fn214()
        b.spells(("player", "npc_a"))
        b.addict("addict_pilot", PILOT_DOSES, 2)
        b.death()
    elif part == "A":
        b.rads_cut()
        b.heal("heal_rate")
        b.timescale(40, "timescale")
        b.heal("heal_ts40", timescale=40)
        b.timescale(20, "timescale")
        b.heal("heal_full", damage=0)
        b.health()
        b.track("ap_full", "ap_instant", CONSUME, 14, ["health", "ap"])
        b.health(100, ap_damage=60)
        b.track("ap_hurt", "ap_instant", CONSUME, 14, ["health", "ap"], damage=100, ap_damage=60)
        b.health(100, restore=("rads",))
        b.track("instant", "instant", CONSUME, 5, ["health", "rads"], damage=100)
        b.track("rads_down", "rads_down", CONSUME, 9, ["rads", "health"])
        b.health()
        b.track("harm", "harm", CONSUME, 4, ["health"])
        b.health(100, restore=("rads",))
        b.track("harm_attr", "harm_attr", CONSUME, 12, ["health", "rads", "perception"], damage=100)
        b.health(restore=("speed",))
        b.track("spell_cast", "spell_short", CAST, 12, ["speed"], extra="effect_short")
        b.track("spell_twice", "spell_short", CAST, 14, ["speed"], second=CAST, at=3.0, extra="effect_short")
        b.track("spell_dispel", "spell_short", CAST, 6, ["speed"], second=DISPEL, at=2.0, extra="effect_short")
        b.heal("heal_twice", damage=300, seconds=16, second=CONSUME, at=2.0)
        b.health(300)
        b.track("heal_two_items", "heal", CONSUME, 16, ["health"], second=CONSUME, at=2.0, extra="heal_big",
                on_extra=True, damage=300)
        b.health(200, restore=("rads",))
        b.track("cond_add", "cond_rate", CONSUME, 14, ["health", "rads"], second=ADDPERK, at=3.0,
                extra="perk_cond", damage=200)
        b.health(200, restore=("rads",))
        b.track("cond_remove", "cond_rate", CONSUME, 14, ["health", "rads"], second=REMOVEPERK, at=3.0,
                extra="perk_cond", damage=200)
        b.track("addspell_short", "spell_short", ADDSPELL, 34, ["speed"], second=REMOVESPELL, at=30.0,
                extra="effect_short")
        b.track("ability_held", "ability_count", ADDSPELL, 8, ["addictioncount", "strength", "endurance"],
                second=REMOVESPELL, at=5.0)
        b.track("ability_attr_held", "ability_attr", ADDSPELL, 6, ["charisma"], second=REMOVESPELL, at=3.0)
        b.track("harm_attr_end", None, NONE, 3, ["perception"])
        b.track("addictive_one", "addictive", CONSUME, 4, ["intelligence", "perception", "addiction", "addictioncount"],
                extra="addiction_spell")
        b.fn214(restore=True)
        b.console(f"coc {b.inputs['other_cell']}", wait=WAIT_AFTER_LOAD)
        b.track("cell_other", "fortify", NONE, 2, ["poison"], extra="effect_fortify")
        b.console(f"coc {b.inputs['start_cell']}", wait=WAIT_AFTER_LOAD)
        b.track("cell_back", "fortify", NONE, 2, ["poison"], extra="effect_fortify")
        b.fn264()
        b.death()
    elif part == "C":
        b.health()
        b.track("harm", "harm", CONSUME, 4, ["health"])
        b.health(100, restore=("rads",))
        b.track("harm_attr", "harm_attr", CONSUME, 12, ["health", "rads", "perception"], damage=100)
        b.health(restore=("speed",))
        b.track("addspell_short", "spell_short", ADDSPELL, 34, ["speed"], second=REMOVESPELL, at=30.0,
                extra="effect_short")
        b.track("ability_held", "ability_count", ADDSPELL, 8, ["addictioncount", "strength", "endurance"],
                second=REMOVESPELL, at=5.0)
        b.track("ability_attr_held", "ability_attr", ADDSPELL, 6, ["charisma"], second=REMOVESPELL, at=3.0)
        b.track("addictive_one", "addictive", CONSUME, 4, ["intelligence", "perception", "addiction", "addictioncount"],
                extra="addiction_spell")
        b.track("addict_control", "addiction_spell", ADDSPELL, 8, ["addiction", "addictioncount", "charisma",
                "intelligence"], second=REMOVESPELL, at=5.0, extra="effect_addiction")
        b.wait(ATTRIBUTE_WAIT_MS)
        b.track("harm_attr_end", None, NONE, 3, ["perception"])
    else:
        b.spells(SPELL_ROLES)
        reads = ["addiction", "addictioncount", "charisma", "intelligence"]
        b.track("addiction_start", None, NONE, 1, reads)
        b.track("addict_control", "addiction_spell", ADDSPELL, 8, reads, second=REMOVESPELL, at=5.0,
                extra="effect_addiction")
        b.dose("addict_walk", 2, WALK_DOSES)
        b.track("addict_walk_reads", "addiction_spell", NONE, WALK_TRACK_S, reads, extra="effect_addiction")
        b.track("addict_cure", "cure", CONSUME, 5, reads, extra="addiction_spell")
        b.dose("addict_fresh", 1, FRESH_DOSES)
        b.dose("addict_cycles", 3, CYCLES)


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("EF1 part is P, A, B or C")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.start(attributes=part == "C")
    _part(b, part)
    b.end()
    return b.end_text(), b.reads


_NAMES = {}


def case_names(part):
    """The case names of a part, in order (from a dummy input of the right shape)."""
    if part not in _NAMES:
        b = _Builder(_dummy(), "osp_" + "0" * 32)
        b.start(attributes=part == "C")
        _part(b, part)
        b.end()
        _NAMES[part] = list(dict.fromkeys(b.cases))
    return _NAMES[part]


def _dummy():
    forms = {}
    n = 1
    for kind, roles in FORM_ROLES.items():
        for role in roles:
            forms[role] = dict(kind=kind, plugin="Fallout4.esm", id=n, entries=[])
            n += 1
    return dict(plugin="Fallout4.esm", start_cell="a", other_cell="b",
                avs={r: dict(id=100 + i, edid="av" + r) for i, r in enumerate(AV_INDEX)}, forms=forms,
                globals=dict(scratch=dict(id=200, edid="g1"), timescale=dict(id=201, edid="g2")), victim=300,
                spell_cases=[dict(role=r, base=0 if r == "player" else 400 + i, listed=[500 + i], controls=[600 + i])
                             for i, r in enumerate(SPELL_ROLES)])


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names): reads, the waits' minutes, and the minutes expected with the
    pilot's overhead per batch."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "wait_ms" in s)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60), batches=batches,
                      expected_minutes=math.ceil((wait_seconds(st) + BATCH_OVERHEAD_S * batches) / 60))
    return out
