# SPDX-License-Identifier: MIT OR Apache-2.0
"""PK1 (docs/pk1.md): the game's own perks on the player and on a placed actor, given and taken by the probe (AddPerk,
RemovePerk) or by the console (`player.addperk`, `addperk` on the console's picked reference, and the removes), and read
by the probe (actor values with their base and percentage, HasPerk, an item's effect on rads, the XP reward, hits'
health losses, shots' losses) and by the console's condition functions. No plugin of ours. The design is fixed here;
the records it names come from a private input under build/ (`pk1.json`), never from this file.

Parts, each a separate run from the level-1 save, never saved:

- P, the pilot (reported only): one case of each route, short: a requirement, an archetype-34 ability with function
  277 by the console, a perk of a second master, the XP reward, an item's magnitude, duration, order and function 14,
  the attacker's hits on the player with and without a damage-taken perk, a perk given by the console to a placed
  actor, the player's shots with a perk given by the console, and a rank given twice.
- A, the player alone: requirements (with the attributes at the save's 1), the attributes set to 5, abilities
  (archetype 0 and 34, held and removed), function 277 and the value by the console, the XP reward (one perk, its
  direct reward, two perks), and an item's rads entry under magnitude and duration perks (adding, multiplying,
  their order, ties, tabs run on 0 and function 14 at two values of its actor value).
- B, hits: the attacker's hits on the player (damage taken with functions 3, 1 and 13, at two resistances, and the
  order of a set with multiplies), and a perk on the placed attacker by the console and by the probe.
- C, shots: the player's shots (damage dealt with functions 3 and 1 at two resistances, two multiplies, a set with a
  later multiply) and a perk with ranks given once, twice and three times by the probe and twice by the console.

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
WAIT_AFTER_LOAD = 15000
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CHANGE = 3000
WAIT_AFTER_ATTACKER = 4000
WAIT_AT_END = 10000
TRACK_MARGIN_MS = 6000       # after an EfTrack call of S seconds: S * 1000 + this
WATCH_MARGIN_MS = 8000       # after a Watch of S seconds (DM1's)
SHOT_MS = 1600               # FireAt: 0.5 s, the shot, 1 s, the line (DM1's)
SHOTS = 3
EXPOSURE_P = 20              # the pilot's (reported only)
EXPOSURE_B = 60              # design 4: the pilot read 8 single hits in 20 s at R 50 (24 a minute); MIN_SINGLE is 10
HEALTH_A = 5000              # parts P and A at the start (the attributes change it: below)
HEALTH_ITEMS = 10000         # set in each item case, with the rads at 0, before the rads are forced
HEALTH_B = 1000              # damage: DM1's player health
VICTIM_HEALTH = 12000        # the shots' target: three shots of the set case (2000 each) never kill it
# Design 3. Pilots 1 and 2 died when the item cases forced 2500 rads: pilot 2 with health at 10000 read 4 s before.
# Rads do not take an amount off health: they take a share of it (EF1: at base 1000, 100 rads left a maximum of 900
# and 500 left 500), so 1000 rads leave none, whatever the health. The item cases start at RADS_START, a value EF1's
# player lived at, half of RADS_LETHAL; every console value that can lower health or raise rads is checked before a
# run (safety()).
RADS_LETHAL = 1000
RADS_SAFE = RADS_LETHAL // 2  # the most rads any console line may force (safety())
RADS_START = 500             # each item case starts here; a candidate's total above it is cut at 0 and read by its rate
assert RADS_START <= RADS_SAFE
# Design 4. The third pilot's rads, forced to 500 by `forceav`, never moved under the item (four cases, value 500 with
# base 0 to the end), while EF1's item lowered rads that an item had raised; `forceav` also held the player's damage
# resistance at 0 over its base 14 (the armour). A forced value is pinned. So the rads are set as the base (`setav`)
# and their damage restored (`restoreav`); nothing in the design raises them otherwise, so they never exceed the base.
GUARD_HEALTH = 0.3           # papyrus/osp_hits.psc: the guard restores health below this share (on hits)
ATTRIBUTE_LEVEL = 5          # EF1: an attribute at 1 does not fall; set before the abilities and the XP reward
XP_REWARD = 20               # every reward: the total stays under the 200 of level 2 (AV1)
FN14_AV = (0, 50)            # function 14's actor value, two values
TAKEN_AV = ("0.5", "2")      # function 13's actor value, two values (console text)
SENTINEL = -7                # the scratch global before each condition read (EF1)
BATCH_OVERHEAD_S = 8         # EF1's pilot: per batch, console typing, opening and closing
AV_INDEX = dict(health=0, cond1=1, cond2=2, cond3=3, cond4=4, cond5=5, cond6=6, intelligence=7, xp=8, fn14_av=9,
                endurance=10, agility=11, dr=12, er=13, pr=14, rr=15, rads=16, ab0_av=17, set_ab_av=18,
                fn13_av=19)
ATTRIBUTE_ROLES = ("strength", "perception", "endurance", "charisma", "intelligence", "agility", "luck")
# The perk roles. Each names one of the game's perks in the private input, with its entries (docs/pk1.md, "Roles").
PERK_ROLES = ("mag_1", "mag_2", "mag_4", "mag_mul", "dur_1", "dur_2", "dur_av", "req_level", "req_own", "ab34",
              "ab0", "set_ab", "xp_a", "xp_b", "taken_mul", "taken_mul_late", "taken_av", "dealt_mul", "dealt_mul2",
              "dealt_set", "dealt_mul_late", "rank")
# Roles the console names (load-order index 0) or that share an EfTrack call with the item: the first master.
FIRST_MASTER_ROLES = ("mag_1", "mag_2", "mag_4", "mag_mul", "dur_1", "dur_2", "dur_av", "dealt_mul", "rank")
# EfTrack's actions (papyrus/osp_probe.psc EfAct)
CONSUME, NONE, ADDPERK, REMOVEPERK = 1, 4, 6, 7
# Part A's item cases: (case, perk roles in the order given, seconds tracked, function 14's actor value or None).
ITEM_CASES = (("item_control", (), 9, None),
              ("item_mag_1", ("mag_1",), 9, None),
              ("item_mag_12", ("mag_1", "mag_2"), 9, None),
              ("item_mag_4", ("mag_4",), 9, None),
              ("item_mag_4_mul", ("mag_4", "mag_mul"), 9, None),
              ("item_mag_1_mul", ("mag_1", "mag_mul"), 9, None),
              ("item_dur_1", ("dur_1",), 12, None),
              ("item_dur_av_0", ("dur_av",), 9, FN14_AV[0]),
              ("item_dur_av_50", ("dur_av",), 12, FN14_AV[1]))
PILOT_ITEM_CASES = ("item_control", "item_mag_4_mul", "item_dur_1", "item_dur_av_50")
# Design 3 leaves out two item cases of designs 1 and 2: their candidates differ only in a duration whose total is
# above RADS_START at any candidate (two duration perks, 600 or 900; a duration perk with a large magnitude, 1500 or
# 1833), so the rads reach 0 before the duration ends and the case cannot tell them apart.
DROPPED_ITEM_CASES = ("item_dur_12", "item_dur_1_mag_4")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN_FILE = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,63}\.esm")
FUNCTIONS = (1, 2, 3, 13, 14)


def how(first, second=0, at=0.0):
    """EfTrack's aiHow: the first action, the second, its time in tenths of a second."""
    return first + 10 * second + 100 * int(round(at * 10))


def mask(roles, slot=0):
    return sum(1 << AV_INDEX[r] for r in roles) + slot * (1 << 20)


def form(ident):
    """The load-order form ID as the console takes it (the first master: index 0)."""
    return f"{ident:08x}"


def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"pk1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value, what):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"pk1.json: {what} is a finite number")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("pk1.json: plugin is the first master (its load-order index is 0)")
    if not EDID.fullmatch(inputs.get("start_cell", "")):
        raise ValueError("pk1.json: start_cell is an editor ID")
    avs = inputs.get("avs", {})
    if set(avs) != set(AV_INDEX):
        raise ValueError("pk1.json: avs names exactly " + ", ".join(AV_INDEX))
    for role, av in avs.items():
        _ident(av.get("id"), "av " + role)
        if not EDID.fullmatch(av.get("edid", "")) or not PLUGIN_FILE.fullmatch(av.get("plugin", "")):
            raise ValueError(f"pk1.json: av {role} needs its plugin and editor ID")
    attrs = inputs.get("attributes", {})
    if set(attrs) != set(ATTRIBUTE_ROLES) or not all(EDID.fullmatch(v) for v in attrs.values()):
        raise ValueError("pk1.json: attributes names the seven attribute roles by editor ID")
    perks = inputs.get("perks", {})
    if set(perks) != set(PERK_ROLES):
        raise ValueError("pk1.json: perks names exactly " + ", ".join(PERK_ROLES))
    for role, p in perks.items():
        if not PLUGIN_FILE.fullmatch(p.get("plugin", "")):
            raise ValueError(f"pk1.json: perk {role} needs its plugin")
        _ident(p.get("id"), "perk " + role)
        if role in FIRST_MASTER_ROLES and p["plugin"] != "Fallout4.esm":
            raise ValueError(f"pk1.json: perk {role} is in the first master (the console or the item's call names it)")
        if type(p.get("level")) is not int or not 0 <= p["level"] <= 255:
            raise ValueError(f"pk1.json: perk {role} has its level")
        for e in p.get("entries", []):
            if e.get("fn") not in FUNCTIONS or type(e.get("point")) is not int or type(e.get("priority")) is not int \
                    or type(e.get("rank")) is not int:
                raise ValueError(f"pk1.json: an entry of {role} has point, fn (1, 2, 3, 13 or 14), priority and rank")
            _number(e.get("value"), role + " entry value")
            if e["fn"] in (13, 14) and e.get("av") not in AV_INDEX:
                raise ValueError(f"pk1.json: an actor-value entry of {role} names an actor value role")
            if e.get("off_with") is not None and e["off_with"] not in PERK_ROLES + ("other",):
                raise ValueError(f"pk1.json: an entry of {role} is off with a perk role, another perk or none")
        for a in p.get("ability", []):
            if a.get("av") not in AV_INDEX or a.get("arch") not in (0, 34) or type(a.get("detrimental")) is not bool:
                raise ValueError(f"pk1.json: an ability entry of {role} names an actor value role, arch and sign")
            _number(a.get("mag"), role + " ability magnitude")
    item = inputs.get("item", {})
    _ident(item.get("id"), "item")
    _number(item.get("mag"), "item mag")
    if type(item.get("dur")) is not int or item["dur"] <= 0:
        raise ValueError("pk1.json: the item's duration is whole seconds")
    g = inputs.get("scratch", {})
    _ident(g.get("id"), "scratch")
    if not EDID.fullmatch(g.get("edid", "")):
        raise ValueError("pk1.json: the scratch global needs its editor ID")
    a = inputs.get("attacker", {})
    _ident(a.get("base"), "attacker base")
    _ident(a.get("weapon"), "attacker weapon")
    _number(a.get("base_damage"), "attacker base_damage")
    pw = inputs.get("player_weapon", {})
    _ident(pw.get("id"), "player_weapon")
    _ident(pw.get("ammo"), "player_weapon ammo")
    _number(pw.get("base_damage"), "player_weapon base_damage")
    _ident(inputs.get("victim"), "victim")
    _ident(inputs.get("player_outfit"), "player_outfit")
    s = inputs.get("settings", {})
    for k in ("factor", "exponent", "min_reduction", "max_reduction"):
        if not isinstance(s.get(k), dict) or "physical" not in s[k]:
            raise ValueError("pk1.json: settings give " + k + " for physical damage")
        _number(s[k]["physical"], "setting " + k)
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_LOAD, WAIT_AFTER_OPEN, WAIT_AFTER_CHANGE,
        WAIT_AFTER_ATTACKER, WAIT_AT_END, TRACK_MARGIN_MS, WATCH_MARGIN_MS, SHOT_MS], shots=SHOTS,
        exposures=[EXPOSURE_P, EXPOSURE_B], health=[HEALTH_A, HEALTH_ITEMS, HEALTH_B, VICTIM_HEALTH], rads=RADS_START,
        rads_lethal=RADS_LETHAL, rads_safe=RADS_SAFE, guard_health=GUARD_HEALTH, dropped=DROPPED_ITEM_CASES,
        attributes=[ATTRIBUTE_ROLES, ATTRIBUTE_LEVEL], xp=XP_REWARD, dur_av=FN14_AV, taken_av=TAKEN_AV,
        sentinel=SENTINEL, av_index=AV_INDEX, perks=PERK_ROLES, first_master=FIRST_MASTER_ROLES,
        items=ITEM_CASES, pilot_items=PILOT_ITEM_CASES, cases=[c for p in PARTS for c in case_names(p)],
        reads=["aps", "HitsArm", "HitsAv", "EfTrack", "RewardXP", "Adopt", "Gear", "Fight", "Watch", "Spawn", "Setv",
               "FireAt", "Remove", "Status", "GlobalValue", "console addperk/removeperk on the player and the picked reference",
               "console forceav", "console getvalue/getbasevalue into a global"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.cases = []
        self.held = {0: [], 1: []}   # perk roles held by the player (0) and the placed attacker (1), as the run gives
        self.engaged = False

    # ------------------------------------------------------------------ plumbing (EF1's and DM1's)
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

    def perk(self, role):
        return self.inputs["perks"][role]

    def track(self, case, action, seconds, avs, perk=None, item=False, second=0, at=0.0, slot=0, **meaning):
        """One EfTrack call alone in its batch, then a wait longer than it runs. The form is the item (consumed) or
        none; the extra form is a perk (HasPerk read on every line; added or removed by the perk actions)."""
        self.flush()
        p = self.perk(perk) if perk else None
        plugin = p["plugin"] if p else self.plugin
        if item and plugin != self.plugin:
            raise ValueError("EfTrack's two forms are of one plugin")
        self.call("EfTrack", [plugin, self.inputs["item"]["id"] if item else 0, how(action, second, at), seconds,
                              p["id"] if p else 0, mask(avs, slot)],
                  question="track", case=case, action=action, second=second, at=at, perk=perk, item=item,
                  seconds=seconds, avs=list(avs), slot=slot, held=list(self.held[slot]), **meaning)
        self.cases.append(case)
        self.flush(seconds * 1000 + TRACK_MARGIN_MS)

    def give(self, case, role, avs=(), slot=0, seconds=1):
        """AddPerk by the probe (the act line holds HasPerk after it)."""
        self.track(case, ADDPERK, seconds, avs, perk=role, slot=slot, change="add", role=role, route="probe")
        self.held[slot].append(role)

    def take(self, case, role, avs=(), slot=0, seconds=1):
        """RemovePerk by the probe (the act line holds HasPerk after it)."""
        self.held[slot].remove(role)
        self.track(case, REMOVEPERK, seconds, avs, perk=role, slot=slot, change="remove", role=role, route="probe")

    def has(self, case, role, slot=0, avs=()):
        self.track(case, NONE, 1, avs, perk=role, slot=slot, role=role, phase="has")

    def console_perk(self, case, role, add, picked=False):
        """AddPerk or RemovePerk by the console, on the player or the console's picked reference (picked again first),
        alone in its batch; then HasPerk of the actor by the probe."""
        p = self.perk(role)
        verb = "addperk" if add else "removeperk"
        lines = ["picklastref", f"{verb} {form(p['id'])}"] if picked else [f"player.{verb} {form(p['id'])}"]
        self.console(*lines)
        slot = 1 if picked else 0
        if add:
            self.held[slot].append(role)
        else:
            self.held[slot].remove(role)
        self.track(case, NONE, 1, (), perk=role, slot=slot, role=role, change="add" if add else "remove",
                   route="console", phase="has")

    def read_global(self, case, phase):
        g = self.inputs["scratch"]
        self.call("GlobalValue", [self.plugin, g["id"]], question="global", case=case, phase=phase)
        self.flush()

    def condition(self, case, function, av, phase):
        """The console's condition function of an actor value on the player, into the scratch global: first the
        sentinel (read), then the function's value (read); each set alone in its batch, each read alone."""
        g = self.inputs["scratch"]["edid"]
        self.console(f"set {g} to {SENTINEL}")
        self.read_global(case, phase + " sentinel")
        self.console(f"set {g} to player.{function} {self.av(av)}")
        self.read_global(case, phase)
        self.cases.append(case)

    # ------------------------------------------------------------------ the parts' pieces
    def start(self, health, face=False):
        i = self.inputs
        self.text += [f"coc {i['start_cell']}"]
        self.wait(WAIT_AFTER_LOAD)
        self.text += [probe_command("Open", self.log, "open")]
        self.wait(WAIT_AFTER_OPEN)
        self.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
        self.call("HitsArm", [], question="arm")
        self.flush()  # the instance is started before any actor value is put in it (calls of one batch may overlap)
        for role, index in AV_INDEX.items():
            av = i["avs"][role]
            self.call("HitsAv", [index, av["plugin"], av["id"]], question="av", av=role)
        self.flush()
        self.console("player.removeallitems", f"player.setav {self.av('health')} {health}",
                     f"player.restoreav {self.av('health')} 1000000",
                     *(["player.setangle x 0", "player.setangle z 0"] if face else []))
        self.track("start", NONE, 1, list(AV_INDEX))

    def end(self):
        self.status("alive_end", 0)
        self.track("end", NONE, 1, list(AV_INDEX))
        self.flush(WAIT_AT_END)
        self.text.append("qqq")

    def requirement(self, case, role, avs=("intelligence", "endurance")):
        self.give(case, role, avs)
        self.take(case + "_off", role, avs)

    def attributes(self):
        attrs = self.inputs["attributes"]
        self.console(*[f"player.setav {attrs[r]} {ATTRIBUTE_LEVEL}" for r in ATTRIBUTE_ROLES],
                     f"player.restoreav {self.av('health')} 1000000")
        self.track("attributes", NONE, 1, ["intelligence", "endurance", "agility", "health", "xp"])

    def ability34(self, pilot=False):
        """Archetype 34 on two attributes: held (with function 277 and the value by the console), then removed."""
        reads = ["agility", "endurance", "health"]
        if not pilot:
            self.condition("fn277", "getbasevalue", "endurance", "before")
        self.give("ab34_held", "ab34", reads, seconds=4)
        self.condition("fn277", "getbasevalue", "endurance", "held")
        self.condition("fn277", "getvalue", "endurance", "held value")
        self.take("ab34_removed", "ab34", reads, seconds=4)

    def ability_pair(self, case, role, avs):
        """An ability held for 4 s and removed in one call (the second action), 7 s read."""
        self.console(f"player.restoreav {self.av('health')} 1000000")
        self.track(case, ADDPERK, 7, avs, perk=role, second=REMOVEPERK, at=4.0, change="add_remove", role=role,
                   route="probe")

    def xp(self, case, direct):
        xp = self.inputs["avs"]["xp"]
        self.call("RewardXP", [XP_REWARD, 1 if direct else 0, xp["plugin"], xp["id"]], question="xp", case=case,
                  amount=XP_REWARD, direct=bool(direct), held=list(self.held[0]))
        self.cases.append(case)
        self.flush()

    def item(self, case, roles, seconds, dur_av):
        """The item consumed with the perks of `roles` given first (one call each) and taken after. Before it: rads
        at 0 and health at HEALTH_ITEMS, read back (`CASE_pre`), then the rads forced to RADS_START."""
        h, rads = self.av("health"), self.av("rads")
        self.console(f"player.setav {rads} 0", f"player.restoreav {rads} 1000000", f"player.setav {h} {HEALTH_ITEMS}",
                     f"player.restoreav {h} 1000000",
                     *([f"player.forceav {self.av('fn14_av')} {dur_av}"] if dur_av is not None else []))
        self.track(f"{case}_pre", NONE, 1, ["health", "rads", "endurance"])
        self.console(f"player.setav {rads} {RADS_START}", f"player.restoreav {rads} 1000000",
                     f"player.restoreav {h} 1000000")
        reads = ["rads", "health", "fn14_av"]
        for r in roles:
            self.give(f"{case}+{r}", r, reads)
        self.track(case, CONSUME, seconds, reads, perk=roles[0] if roles else None, item=True, dur_av=dur_av,
                   roles=list(roles))
        for r in reversed(roles):
            self.take(f"{case}-{r}", r, reads)

    def items(self, names):
        for case, roles, seconds, dur_av in ITEM_CASES:
            if case in names:
                self.item(case, roles, seconds, dur_av)
        self.console(f"player.setav {self.av('rads')} 0", f"player.restoreav {self.av('rads')} 1000000",
                     f"player.restoreav {self.av('health')} 1000000")
        self.status("alive_items", 0)

    def damage_setup(self, health):
        """DM1's start of the damage runs: the player's health, its outfit, E2's attacker in slot 1."""
        h = self.av("health")
        self.console(f"player.setav {h} {health}", f"player.restoreav {h} 1000000", "player.setangle x 0",
                     "player.setangle z 0")
        o = form(self.inputs["player_outfit"])
        self.console(f"player.additem {o} 1", f"player.equipitem {o} 1")
        a = self.inputs["attacker"]
        self.console(f"player.placeatme {form(a['base'])} 1", "picklastref", "removeallitems",
                     f"additem {form(a['weapon'])} 1", f"equipitem {form(a['weapon'])} 1", "setav aggression 3",
                     "setav confidence 4", "moveto player", "startcombat player", wait=WAIT_AFTER_ATTACKER)
        self.call("Adopt", [1, self.plugin, a["base"]], question="adopt", slot=1)
        self.flush()
        self.call("Gear", [1, self.plugin, a["weapon"], 0], question="gear", slot=1)
        self.call("Fight", [1, 0], question="fight", slot=1, target=0)
        self.flush(WAIT_AFTER_ATTACKER)
        self.engaged = True

    def resist(self, r):
        self.console(f"player.forceav {self.av('dr')} {r}")

    def exposure(self, case, r, seconds):
        """The player's resistance forced, health and rads read back (`CASE_pre`), the attacker engaged, then the
        player's health watched."""
        self.resist(r)
        self.track(f"{case}_pre", NONE, 1, ["health", "rads", "dr"])
        self.call("Fight", [1, 0], question="fight", slot=1, target=0)
        self.flush(WAIT_AFTER_ATTACKER)
        self.call("Watch", [0, seconds], question="watch", case=case, weapon="e2", seconds=seconds,
                  resist=dict(dr=r), armour=[], held=list(self.held[0]), attacker_held=list(self.held[1]))
        self.cases.append(case)
        self.flush(seconds * 1000 + WATCH_MARGIN_MS)

    def victim(self):
        """Design 4: the player faced again first (the third pilot's 15 shots, after the hits, hit nothing)."""
        self.console("player.setangle x 0", "player.setangle z 0")
        self.call("Spawn", [2, self.plugin, self.inputs["victim"], VICTIM_HEALTH, 1], question="spawn", slot=2)
        self.flush(WAIT_AFTER_CHANGE)

    def shots(self, case, r):
        """The victim's resistance and health set by the probe (alone in their batch), then the player's shots."""
        w = self.inputs["player_weapon"]
        tags = [self.call("Setv", [2, AV_INDEX["dr"], r], question="setv", slot=2, av="dr", value=r),
                self.call("Setv", [2, AV_INDEX["health"], VICTIM_HEALTH], question="setv", slot=2, av="health",
                          value=VICTIM_HEALTH)]
        self.flush()
        self.call("FireAt", [self.plugin, w["id"], w["ammo"], SHOTS, 2], question="shots", case=case, resist=r,
                  setv=tags, shots=SHOTS, held=list(self.held[0]))
        self.cases.append(case)
        self.flush(SHOTS * SHOT_MS + 5000)

    def remove(self, slot):
        """The probe's Remove (disable and delete the slot's actor), then the slot read: `status none` after."""
        self.call("Remove", [slot], question="remove", slot=slot)
        self.flush()
        self.status(f"removed_{slot}", slot)

    def status(self, case, slot):
        """The probe's state of a slot's actor (slot 0: the player): dead, bleeding out, health; or `none`."""
        self.call("Status", [slot], question="status", case=case, slot=slot)
        self.flush()

    def end_text(self):
        steps = parse_sequence("\n".join(self.text) + "\n")
        self.text = []
        return steps


def _part_a(b, pilot):
    b.start(HEALTH_A)
    b.requirement("req_mag_4", "mag_4")
    if not pilot:
        b.requirement("req_level", "req_level")
        b.track("req_own", ADDPERK, 7, ["health", "endurance"], perk="req_own", second=REMOVEPERK, at=4.0,
                change="add_remove", role="req_own", route="probe")
        b.requirement("req_rank_before", "mag_2")
    b.attributes()
    b.ability34(pilot)
    if not pilot:
        b.ability_pair("life_held", "req_own", ["health", "endurance"])
        b.ability_pair("ab0", "ab0", ["ab0_av"])
    b.ability_pair("set_ability", "set_ab", ["set_ab_av"])
    b.xp("xp_control", False)
    b.give("xp_a+", "xp_a", ["xp", "intelligence"])
    b.xp("xp_a", False)
    if not pilot:
        b.xp("xp_a_direct", True)
        b.give("xp_b+", "xp_b", ["xp", "intelligence"])
        b.xp("xp_ab", False)
        b.take("xp_b-", "xp_b", ["xp"])
    b.take("xp_a-", "xp_a", ["xp"])
    b.items(PILOT_ITEM_CASES if pilot else [c[0] for c in ITEM_CASES])


def _part_b(b, pilot):
    exposure = EXPOSURE_P if pilot else EXPOSURE_B
    b.damage_setup(HEALTH_B)
    b.exposure("taken_control_r0", 0, exposure)
    b.exposure("taken_control_r50", 50, exposure)
    b.give("taken_mul+", "taken_mul", ["dr"])
    b.exposure("taken_mul_r50", 50, exposure)
    if not pilot:
        b.exposure("taken_mul_r0", 0, exposure)
    b.take("taken_mul-", "taken_mul", ["dr"])
    if not pilot:
        b.give("set_ab+", "set_ab", ["dr", "set_ab_av"])
        b.exposure("taken_set_r0", 0, exposure)
        b.exposure("taken_set_r50", 50, exposure)
        b.give("taken_mul+2", "taken_mul", ["dr"])
        b.exposure("taken_set_mul_r0", 0, exposure)
        b.take("taken_mul-2", "taken_mul", ["dr"])
        b.give("taken_mul_late+", "taken_mul_late", ["dr"])
        b.exposure("taken_set_mul_late_r0", 0, exposure)
        b.take("taken_mul_late-", "taken_mul_late", ["dr"])
        b.take("set_ab-", "set_ab", ["dr", "set_ab_av"])
        for i, v in enumerate(TAKEN_AV):
            b.console(f"player.forceav {b.av('fn13_av')} {v}")
            if i == 0:
                b.give("taken_av+", "taken_av", ["fn13_av", "dr"])
            else:
                b.has("taken_av_read", "taken_av", avs=["fn13_av", "dr"])
            b.exposure(f"taken_av_{i}", 0, exposure)
        b.take("taken_av-", "taken_av", ["fn13_av"])
    # the placed attacker's perk, by the console (picked reference), then by the probe
    b.console_perk("placed_add", "dealt_mul", True, picked=True)
    b.exposure("placed_r0", 0, exposure)
    if not pilot:
        b.exposure("placed_r50", 50, exposure)
    b.console_perk("placed_remove", "dealt_mul", False, picked=True)
    if not pilot:
        b.exposure("placed_off_r50", 50, exposure)
        b.give("placed_probe+", "dealt_mul", slot=1)
        b.take("placed_probe-", "dealt_mul", slot=1)
    b.status("alive_hits", 0)
    b.remove(1)


def _part_c(b, pilot):
    b.victim()
    b.shots("dealt_control_r0", 0)
    b.shots("dealt_control_r200", 200)
    if pilot:
        b.console_perk("dealt_console+", "dealt_mul", True)
        b.shots("dealt_mul_r200", 200)
        b.console_perk("dealt_console-", "dealt_mul", False)
        b.give("rank+1", "rank")
        b.shots("rank_1", 0)
        b.give("rank+2", "rank")
        b.shots("rank_2", 0)
        b.take("rank-1", "rank")
    else:
        b.give("dealt_mul+", "dealt_mul")
        b.shots("dealt_mul_r0", 0)
        b.shots("dealt_mul_r200", 200)
        b.give("dealt_mul2+", "dealt_mul2")
        b.shots("dealt_both_r0", 0)
        b.shots("dealt_both_r200", 200)
        b.take("dealt_mul-", "dealt_mul")
        b.shots("dealt_mul2_r0", 0)
        b.shots("dealt_mul2_r200", 200)
        b.take("dealt_mul2-", "dealt_mul2")
        b.give("dealt_set+", "dealt_set")
        b.shots("dealt_set_r0", 0)
        b.shots("dealt_set_r200", 200)
        b.give("dealt_mul_late+", "dealt_mul_late")
        b.shots("dealt_set_mul_late_r0", 0)
        b.take("dealt_mul_late-", "dealt_mul_late")
        b.take("dealt_set-", "dealt_set")
        for n in (1, 2, 3):
            b.give(f"rank+{n}", "rank")
            b.shots(f"rank_{n}", 0)
        for n in (1, 2):
            b.take(f"rank-{n}", "rank")
            b.shots(f"rank_removed_{n}", 0)
        b.take("rank-3", "rank")  # as many takes as gives: none held under any candidate before the console's
        for n in (1, 2):
            b.console_perk(f"rank_console+{n}", "rank", True)
            b.shots(f"rank_console_{n}", 0)
        b.console_perk("rank_console-1", "rank", False)
        b.shots("rank_console_removed", 0)
        b.console_perk("rank_console-2", "rank", False)
        b.shots("dealt_control_end_r0", 0)
    b.remove(2)


def steps(part, inputs, log):
    """(steps, reads) of one part; refused if safety() finds a value that can kill the player."""
    if part not in PARTS:
        raise ValueError("PK1 part is P, A, B or C")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    _build(b, part)
    out = b.end_text()
    problems = safety(out, inputs)
    if problems:
        raise ValueError("PK1 design can kill the player: " + "; ".join(problems))
    return out, b.reads


HARMFUL = ("modav", "damageav", "forceav", "setav", "kill", "killall", "resurrect")   # restoreav: back to the base


def max_hit(inputs):
    """An upper bound of one hit's loss on the player (DM1: D = 0.825 * base damage, m at most 1), with every
    entry of the perks the player or the placed attacker can hold on the damage points at its largest."""
    bound = 0.825 * float(inputs["attacker"]["base_damage"])
    for role in ("taken_mul", "taken_mul_late", "taken_av", "dealt_mul"):
        for e in inputs["perks"][role]["entries"]:
            if e["point"] not in (35, 36):
                continue
            v = float(e["value"])
            if e["fn"] == 1:
                bound = max(bound, v)
            elif e["fn"] == 2:
                bound += max(v, 0.0)
            elif e["fn"] == 3:
                bound *= max(v, 1.0)
            else:                                   # functions 13 and 14: value times (1 +) the actor value
                bound *= max(v, 1.0) * (1 + max(float(x) for x in TAKEN_AV))
    return bound


def safety(step_list, inputs):
    """The design checked for any value that can kill the player (designs 3 and 4). Rads only by setav, at most
    RADS_SAFE (half of RADS_LETHAL), and restoreav (back to that base); health never lowered by the console and never set under HEALTH_B; no kill; one hit's loss, at its
    largest, under the share of HEALTH_B that the hit guard keeps. Returns the problems found, or []."""
    h = inputs["avs"]["health"]["edid"].casefold()
    rads = inputs["avs"]["rads"]["edid"].casefold()
    out = []
    for s in step_list:
        for c in s.get("commands", []):
            w = c.casefold().split()
            if not w:
                continue
            verb = w[0].split(".")[-1]
            on_player = w[0].startswith("player.")
            if verb in ("kill", "killall", "resurrect"):
                out.append(f"`{c}`")
            elif verb in HARMFUL and on_player and len(w) >= 3 and w[1] in (h, rads):
                try:
                    v = float(w[2])
                except ValueError:
                    out.append(f"`{c}`: not a number")
                    continue
                if w[1] == rads and not (verb == "setav" and 0 <= v <= RADS_SAFE):
                    out.append(f"`{c}`: rads only by setav, from 0 to {RADS_SAFE}")
                if w[1] == h and not (verb == "setav" and v >= HEALTH_B):
                    out.append(f"`{c}`: health only by setav, at least {HEALTH_B}")
    if max_hit(inputs) >= GUARD_HEALTH * HEALTH_B:
        out.append(f"one hit can take {max_hit(inputs):.1f}, not under {GUARD_HEALTH * HEALTH_B:.0f}")
    return out


def _build(b, part):
    if part == "P":
        _part_a(b, pilot=True)
        _part_b(b, pilot=True)
        _part_c(b, pilot=True)
    elif part == "A":
        _part_a(b, pilot=False)
    else:
        b.start(HEALTH_B, face=True)
        (_part_b if part == "B" else _part_c)(b, pilot=False)
    b.end()


_NAMES = {}


def case_names(part):
    """The case names of a part, in order (from a dummy input of the right shape)."""
    if part not in _NAMES:
        b = _Builder(_dummy(), "osp_" + "0" * 32)
        _build(b, part)
        _NAMES[part] = list(dict.fromkeys(b.cases))
    return _NAMES[part]


def _dummy():
    return dict(plugin="Fallout4.esm", start_cell="a",
                avs={r: dict(plugin="Fallout4.esm", id=100 + i, edid="av" + r) for i, r in enumerate(AV_INDEX)},
                attributes={r: "at" + r for r in ATTRIBUTE_ROLES},
                perks={r: dict(plugin="Fallout4.esm", id=200 + i, level=0, entries=[], ability=[])
                       for i, r in enumerate(PERK_ROLES)},
                item=dict(id=300, mag=1.0, dur=1), scratch=dict(id=301, edid="g1"),
                attacker=dict(base=302, weapon=303, base_damage=1.0), player_weapon=dict(id=304, ammo=305,
                base_damage=1.0), victim=306, player_outfit=307,
                settings={k: dict(physical=1.0) for k in ("factor", "exponent", "min_reduction", "max_reduction")})


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names): reads, the waits' minutes, and the minutes expected with the
    EF1 pilot's overhead per batch."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "wait_ms" in s)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60), batches=batches,
                      expected_minutes=math.ceil((wait_seconds(st) + BATCH_OVERHEAD_S * batches) / 60))
    return out
