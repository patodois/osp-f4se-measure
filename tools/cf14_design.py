# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14 (docs/cf14.md): confirmation batch 14, damage and combat. Ten pending rules of the engine's damage model, its
perk sites, the dead state and the two timeline switches for dead actors, read on the Windows bench with DM1's and
PK1's routes (the probe's DM1 functions and our hit counter, papyrus/osp_hits.psc, attached to the player by the
console) at new bases, weapons, armour, perks and values. The predictions and criteria are fixed in
docs/cf14-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF14 plan when either differs. Records come from a private input
under build/ (`cf14.json`), never from this file. Nothing new in the plugin, the probe or the hit counter.

One part (A), one launch from the level-1 save, never saved. The player never dies: its health base is set to
PLAYER_HEALTH and the hit counter's guard (DM1 version 2) restores it near death and disarms the aggressor if that
fails; the player's own death is out of scope.

Design version 2 (after the first run, which is not judged): that run's two fight victims shared the attacker's
faction, so the attacker never turned on them (Fight read the player as its target), and they came armed and shot
the player, the second with a hit larger than the guard's margin; the player died. Version 2 takes every actor the
attacker or the player hits (VICTIM_ROLES) from bases of no faction, unaggressive, with no inventory list and a
default outfit of armour only (the input carries the counts; check_inputs refuses any other). It also re-arms the
attacker with the melee weapon (Gear) before each Fight at a victim, adds a placed actor's perk in a console batch of
its own once the actor is held (PK1's order), and sets the attacker's health base to ATTACKER_HEALTH (the victims
now hit back with their fists). No god mode: it would change the player's measured losses. The attacker's melee hits
on the player in the first run were 11 at resistance 0 and 16.5 at most, far under the guard's margin (0.3 of the
base, 60).

- Arena: the input's start cell (DM1's and PK1's, infrastructure, not a point) by `coc`, 120 seconds, the plugin's
  snapshot (CF9 version 2's gate); then the counter attached and armed, as DM1 did.
- P, physical hits on the player: an attacker placed by the console (DM1's set-up, a new base), armed by the probe
  with a new melee weapon, the player's physical resistance forced by the console to each of PLAYER_R, one watch of
  EXPOSURE seconds each.
- F, an actor's hits on actors: a spawned victim at physical resistance ACTOR_R (Setv), the attacker sent at it
  (Fight), the victim watched for ACTOR_EXPOSURE seconds; then a victim placed by the console with a damage-taken perk, watched at 0.
- D1, deaths by the attacker's hits: victims spawned at DYING_HEALTH, the attacker sent at each, its state read
  DEATH_WAIT later; one Kill with the attacker as killer. The attacker is then removed.
- S, the player's shots (PK1's and DM1's FireAt route): a spawned victim at the control points, the player's
  damage-dealt perk at two energy points, the armour point pair; then a placed victim with the damage-taken perk at
  three points and with the player's perk at one; a placed victim with the set-to-zero taken perk at one.
- D2, deaths by the player's shots and two Kills (killer none and the player); SWEEP_WAIT later every dead slot read.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import dm1_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 2
PARTS = ("A",)
PREREGISTRATION = "docs/cf14-preregistration.md"
PREREGISTRATION_SHA256 = "be96cd037dcb2e2b654e5ad7437ca6d5b6048e2ed6920069581ef0ae82cdc344"
INPUTS_SHA256 = "9d3e8e1b20a76e678ad2926205fba8a63535f8d26cd67647d7834deaf1f5c13c"
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CHANGE = 3000     # DM1's
WAIT_AFTER_ATTACKER = 4000   # DM1's
WAIT_AFTER_KILL = 8000       # DM1's: Kill and its states at 0, 1 and 3 s
WAIT_AT_END = 10000
EXPOSURE = 60                # DM1 version 3's exposures on the player (26 to 63 hits a minute there)
ACTOR_EXPOSURE = 90          # on an actor: DM1's actor-on-actor fights gave 1 to 8 hits in 15 s
WATCH_MARGIN_MS = 8000       # DM1's
ARMOUR_READ_S = 1            # one-second watch: its first line reads the victim's resistances with the armour worn
SHOTS = 4                    # the player's shots a point (PK1 fired 3, DM1 8)
DEATH_SHOTS = 2
SHOT_MS = 1600               # DM1's: FireAt takes 1.5 s a shot
DEATH_WAIT = 20000           # after the attacker is sent at a dying victim, before its state is read
SWEEP_WAIT = 30000           # after the last death, before every dead slot is read
PLAYER_HEALTH = 200          # low enough that a watch restores (under half its maximum) several times a minute
FIGHT_HEALTH = 100           # a watched victim
ATTACKER_HEALTH = 1000       # version 2: the victims now hit back with their fists; the attacker's own health is
                             # not measured and its hits' damage does not depend on it
SHOT_HEALTH = 10000          # a shot victim (PK1's)
DYING_HEALTH = 5             # under one hit of either weapon
SLOTS = 8                    # papyrus/osp_hits.psc: slot 0 the player
GUARD = dm1_design.GUARD
AV_INDEX = dm1_design.AV_INDEX
PLAYER_R = (0, 1, 10, 200, 10000)
ACTOR_R = (0, 10, 200)
# The shot points: (weapon, physical resistance, energy resistance) of the victim, set by Setv before the shots.
CONTROL_POINTS = (("gun", 0, 0), ("energy", 0, 0), ("gun", 10, 10), ("energy", 10, 10), ("gun", 20, 15),
                  ("energy", 20, 15), ("gun", 100, 50), ("energy", 100, 50), ("gun", 1000, 50))
DEALT_POINTS = (("energy", 0, 0), ("energy", 100, 50))
ARMOUR_AV = (10, 10)         # the victim's physical and energy resistance values set before the armour is put on
TAKEN_POINTS = (("gun", 0, 0), ("gun", 100, 50), ("gun", 1000, 50))
BOTH_POINT = ("gun", 0, 0)
ZERO_POINT = ("gun", 0, 0)
RULES = dict(outside="damage_physical_outside_dm1_v1", bounds="damage_reduction_bounds_v1",
             health="damage_hit_health_damage_v1", events="damage_model_events_v1",
             death="damage_death_by_hit_v1", armour="damage_resistance_armour_sum_v1",
             perks="perk_damage_sites_outside_pk1_v1", dead="fight_dead_state_v1",
             left_out="timeline_dead_actor_left_out_v1", lying="timeline_dead_actor_lying_placeholder_v1")
DROPPED = dict(damage_typed_formula_v2="no typed hit by an actor other than the player can be had: the attacker never "
               "fired an energy weapon in DM1, no weapon carries fire or frost amounts, and the player's typed hits "
               "are the rule's own open case above resistance 0",
               damage_radiation_rads_v1="the attacker at range cannot be held (Fight moves it onto its target, and DM1's "
               "attacker with a radiation weapon closed in and punched, adding no rads) and the only playable "
               "radiation weapon was read before",
               fight_combat_state_events_v1="no probe function or console verb reads OnCombatStateChanged, and the "
               "handler the rule names belongs to aliases of a quest the level-1 save does not run here",
               fight_combat_state_natives_v1="no probe function reads the player's IsInCombat or any GetCombatState, "
               "and the console's answer is not written on Windows")
SAFE = ("open", "mark", "player", "hitsarm", "hitsav", "status", "clock", "adopt", "gear", "fight", "watch", "setv",
        "spawn", "remove", "ask", "fireat", "killslot")
ROLE_NPC = ("attacker", "fight_victim", "perk_fighter", "shot_victim", "perk_target", "zero_target", "dying")
PLACED = ("attacker", "perk_fighter", "perk_target", "zero_target")   # by the console, then held by Adopt
VICTIM_ROLES = tuple(r for r in ROLE_NPC if r != "attacker")
VICTIM_COUNTS = ("factions", "aggression", "inventory", "outfit_other")   # each 0 for a victim (version 2)
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN = re.compile(r"[A-Za-z0-9_]{1,64}\.esm")
PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_CHANGE,
        WAIT_AFTER_ATTACKER, WAIT_AFTER_KILL, WAIT_AT_END, WATCH_MARGIN_MS, SHOT_MS, DEATH_WAIT, SWEEP_WAIT],
        load_gate=LOAD_GATE, exposure=[EXPOSURE, ACTOR_EXPOSURE], armour_read=ARMOUR_READ_S, shots=[SHOTS, DEATH_SHOTS],
        health=[PLAYER_HEALTH, FIGHT_HEALTH, SHOT_HEALTH, DYING_HEALTH, ATTACKER_HEALTH], slots=SLOTS, guard=GUARD, av_index=AV_INDEX,
        player_r=PLAYER_R, actor_r=ACTOR_R, control=CONTROL_POINTS, dealt=DEALT_POINTS, armour_av=ARMOUR_AV,
        taken=TAKEN_POINTS, both=BOTH_POINT, zero=ZERO_POINT, rules=RULES, dropped=sorted(DROPPED), safe=SAFE,
        routes=["coc, 120 s, snapshot", "aps osp_hits, HitsArm, HitsAv", "console attacker, Adopt, Gear, Fight, Watch",
                "Spawn, Setv, Gear attacker, Fight, Watch", "console place, Adopt, console perk, Ask perk",
                "victims: no faction, unaggressive, no inventory list, outfit armour only",
                "Spawn, Setv, FireAt", "Gear armour, Watch 1 s, FireAt", "Spawn, Fight or FireAt, Status",
                "KillSlot", "Status sweep"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf14.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value, what):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"cf14.json: {what} is a finite number")
    return value


def _plugin(row, what, first=False):
    p = row.get("plugin", "")
    if not PLUGIN.fullmatch(p) or (first and p != "Fallout4.esm"):
        raise ValueError(f"cf14.json: {what} names its plugin" + (" (the first master: the console names it)"
                                                                  if first else ""))
    return p


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("cf14.json: plugin is the first master (its load-order index is 0)")
    if not EDID.fullmatch(str(inputs.get("start_cell", ""))):
        raise ValueError("cf14.json: start_cell is an editor ID")
    avs = inputs.get("avs") or {}
    if set(avs) != set(AV_INDEX):
        raise ValueError("cf14.json: avs names exactly " + ", ".join(AV_INDEX))
    for role, av in avs.items():
        _ident(av.get("id"), "av " + role)
        if not EDID.fullmatch(str(av.get("edid", ""))):
            raise ValueError("cf14.json: an actor value has its editor ID (the console's name)")
    s = inputs.get("settings") or {}
    for k in ("factor", "exponent", "min_reduction", "max_reduction"):
        if not isinstance(s.get(k), dict) or set(s[k]) != {"physical", "energy"}:
            raise ValueError("cf14.json: settings give " + k + " for physical and energy damage")
        for v in s[k].values():
            _number(v, "setting " + k)
    bases = []
    for role in ROLE_NPC:
        row = inputs.get(role) or {}
        _plugin(row, role, first=True)
        bases.append(_ident(row.get("base"), role + " base"))
    for role in VICTIM_ROLES:
        row = inputs[role]
        if any(row.get(k) != 0 for k in VICTIM_COUNTS):
            raise ValueError(f"cf14.json: {role} is of no faction, unaggressive, with no inventory list and an outfit of "
                             "armour only (" + ", ".join(VICTIM_COUNTS) + " each 0)")
    placed = [inputs[r]["base"] for r in PLACED]
    spawned = [inputs[r]["base"] for r in ROLE_NPC if r not in PLACED]
    if len(set(placed)) != len(placed) or set(placed) & set(spawned):
        raise ValueError("cf14.json: each actor placed by the console has a base of its own (Adopt finds it by base)")
    m = inputs.get("melee") or {}
    _plugin(m, "melee"); _ident(m.get("id"), "melee"); _number(m.get("base_damage"), "melee base_damage")
    g = inputs.get("gun") or {}
    _plugin(g, "gun"); _ident(g.get("id"), "gun"); _ident(g.get("ammo"), "gun ammo")
    _number(g.get("base_damage"), "gun base_damage")
    e = inputs.get("energy") or {}
    _plugin(e, "energy"); _ident(e.get("id"), "energy"); _ident(e.get("ammo"), "energy ammo")
    _number(e.get("typed_damage"), "energy typed_damage")
    a = inputs.get("armour") or {}
    _plugin(a, "armour"); _ident(a.get("id"), "armour")
    if _number(a.get("rating"), "armour rating") <= 0 or _number(a.get("energy"), "armour energy") <= 0:
        raise ValueError("cf14.json: the armour has a physical rating and an energy amount above 0")
    perks = inputs.get("perks") or {}
    want = dict(dealt=(35, 3), taken=(36, 3), zero=(36, 1))
    if set(perks) != set(want):
        raise ValueError("cf14.json: perks are dealt, taken and zero")
    for role, (point, fn) in want.items():
        p = perks[role]
        _plugin(p, "perk " + role, first=True); _ident(p.get("id"), "perk " + role); _number(p.get("value"), role)
        if (p.get("point"), p.get("fn"), p.get("priority")) != (point, fn, 0):
            raise ValueError(f"cf14.json: perk {role} is one entry at point {point}, function {fn}, priority 0")
    if perks["zero"]["value"] != 0 or perks["dealt"]["value"] <= 1 or not 0 < perks["taken"]["value"] < 1:
        raise ValueError("cf14.json: the dealt perk multiplies by more than 1, the taken one by less, zero sets 0")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

def form(ident):
    return f"{ident:08x}"


class _Builder(dm1_design._Builder):
    def __init__(self, inputs, log):
        super().__init__(inputs, log)
        self.perk_on = {}

    def loaded(self, tag):
        """The load's wait, then the plugin's snapshot (confirmed by the harness, or the run stops)."""
        self.flush()
        self.text.append(f"snapshot load-{tag}")

    def health_name(self):
        return self.avs["health"]["edid"]

    def setup(self):
        i = self.inputs
        self.console(f"coc {i['start_cell']}", wait=WAIT_AFTER_LOAD)
        self.loaded("arena")
        self.call("Player", [], question="where", phase="arena")
        self.flush()
        self.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
        self.call("HitsArm", [], question="arm")
        self.flush()  # the instance is started before any actor value is put in it (DM1's)
        for role, index in AV_INDEX.items():
            self.call("HitsAv", [index, self.plugin, self.avs[role]["id"]], question="av", av=role)
        self.flush()
        h = self.health_name()
        self.console("player.removeallitems", f"player.setav {h} {PLAYER_HEALTH}", f"player.restoreav {h} 1000000",
                     "player.setangle x 0", "player.setangle z 0")
        self.call("Status", [0], question="status", slot=0, case="player start")
        self.call("Clock", [], question="clock", phase="start")
        self.flush()

    def place(self, role, slot, perk=None):
        """An actor placed by the console at the player (DM1's set-up), its items removed, held in its slot by Adopt;
        then (version 2, PK1's order) a perk added by the console on the picked reference in a batch of its own, and
        asked of it."""
        base = self.inputs[role]["base"]
        lines = [f"player.placeatme {form(base)} 1", "picklastref", "removeallitems"]
        if role == "attacker":
            lines += ["setav aggression 3", "setav confidence 4", "moveto player", "startcombat player"]
        self.console(*lines, wait=WAIT_AFTER_ATTACKER)
        self.call("Adopt", [slot, self.plugin, base], question="adopt", slot=slot, case=role)
        self.flush()
        if perk:
            self.console("picklastref", f"addperk {form(self.inputs['perks'][perk]['id'])}")
            self.call("Ask", ["near", self.plugin, base, "perk", self.inputs["perks"][perk]["id"]], question="hasperk",
                      slot=slot, perk=perk, expect=1)
            self.flush()

    def player_perk(self, add):
        p = self.inputs["perks"]["dealt"]
        self.console(f"player.{'addperk' if add else 'removeperk'} {form(p['id'])}")
        self.call("Ask", ["player", self.plugin, 0, "perk", p["id"]], question="hasperk", slot=0, perk="dealt",
                  expect=int(add))
        self.flush()
        self.perk_on["dealt"] = add

    def rearm(self):
        """Version 2: the attacker's items replaced by the melee weapon again (Gear) before it is sent at a victim, so
        a weapon it picked up or had back never reaches a victim's watch; alone in its batch, before the Fight."""
        m = self.inputs["melee"]
        self.call("Gear", [1, m["plugin"], m["id"], 0], question="gear", slot=1, weapon="melee")
        self.flush()

    def arm(self):
        self.call("Setv", [1, AV_INDEX["health"], ATTACKER_HEALTH], question="setv", slot=1, av="health",
                  value=ATTACKER_HEALTH)
        self.flush()
        m = self.inputs["melee"]
        self.call("Gear", [1, m["plugin"], m["id"], 0], question="gear", slot=1, weapon="melee")
        self.call("Fight", [1, 0], question="fight", slot=1, target=0)
        self.flush(WAIT_AFTER_ATTACKER)
        self.engaged = True

    def exposure(self, case, slot, resist, perk=None):
        """One watch of EXPOSURE (the player) or ACTOR_EXPOSURE seconds of the actor in slot while the attacker (slot 1) hits it, sent at it first
        by Fight (unless the batch before was its arming, which sends it at the player)."""
        if slot != 0 or not self.engaged:
            if slot != 0:
                self.rearm()
            self.call("Fight", [1, slot], question="fight", slot=1, target=slot)
            self.flush(WAIT_AFTER_ATTACKER)
        self.engaged = False
        seconds = EXPOSURE if slot == 0 else ACTOR_EXPOSURE
        self.call("Watch", [slot, seconds], question="watch", case=case, slot=slot, weapon="melee",
                  seconds=seconds, resist=resist, perk=perk)
        self.flush(seconds * 1000 + WATCH_MARGIN_MS)

    def set_victim(self, slot, dr, er, health):
        tags = [self.call("Setv", [slot, AV_INDEX["dr"], dr], question="setv", slot=slot, av="dr", value=dr)]
        if er is not None:
            tags.append(self.call("Setv", [slot, AV_INDEX["er"], er], question="setv", slot=slot, av="er", value=er))
        tags.append(self.call("Setv", [slot, AV_INDEX["health"], health], question="setv", slot=slot, av="health",
                              value=health))
        self.flush()
        return tags

    def fire(self, case, slot, point, setv=True, n=SHOTS, **meaning):
        """The player's n shots at the actor in slot: its resistances and health set first by the probe (alone in
        their batch) unless setv is False (the armour point: Setv would undo the armour's part of the value)."""
        weapon, dr, er = point
        w = self.inputs[weapon]
        tags = self.set_victim(slot, dr, er, SHOT_HEALTH) if setv else []
        self.call("FireAt", [w["plugin"], w["id"], w["ammo"], n, slot], question="shots", case=case, slot=slot,
                  weapon=weapon, dr=dr, er=er, setv=tags, shots=n, dealt=bool(self.perk_on.get("dealt")), **meaning)
        self.flush(n * SHOT_MS + 5000)

    def spawn(self, slot, role, health, case):
        self.call("Spawn", [slot, self.plugin, self.inputs[role]["base"], health, 1], question="spawn", slot=slot,
                  case=case)
        self.flush(WAIT_AFTER_CHANGE)

    def remove(self, slot):
        self.call("Remove", [slot], question="remove", slot=slot)
        self.flush()

    def kill(self, slot, killer, case):
        self.call("KillSlot", [slot, killer], question="kill", slot=slot, case=case, killer=killer)
        self.flush(WAIT_AFTER_KILL)

    def status(self, slot, case, **meaning):
        self.call("Status", [slot], question="status", slot=slot, case=case, **meaning)


def part_a(b):
    i = b.inputs
    b.setup()
    # P: the attacker's hits on the player at each physical resistance
    b.place("attacker", 1)
    b.arm()
    for r in PLAYER_R:
        b.force("dr", r)
        b.exposure(f"player_r{r}", 0, dict(dr=r))
    b.force("dr", 0)
    # F: the attacker's hits on a spawned victim, then on a placed victim with the damage-taken perk
    b.spawn(2, "fight_victim", FIGHT_HEALTH, "fight victim")
    for r in ACTOR_R:
        b.set_victim(2, r, None, FIGHT_HEALTH)
        b.exposure(f"actor_r{r}", 2, dict(dr=r))
    b.remove(2)
    b.place("perk_fighter", 3, perk="taken")
    b.set_victim(3, 0, None, FIGHT_HEALTH)
    b.exposure("actor_taken_r0", 3, dict(dr=0), perk="taken")
    b.remove(3)
    # D1: deaths by the attacker's hits, one Kill naming it
    for slot in (4, 5):
        b.spawn(slot, "dying", DYING_HEALTH, f"death hit {slot}")
        b.rearm()
        b.call("Fight", [1, slot], question="fight", slot=1, target=slot)
        b.flush(DEATH_WAIT)
        b.status(slot, f"death hit {slot}", route="hit", phase="after")
        b.flush()
    b.spawn(6, "dying", DYING_HEALTH, "kill attacker")
    b.kill(6, 1, "kill attacker")
    b.remove(1)
    # S: the player's shots
    b.spawn(2, "shot_victim", SHOT_HEALTH, "shot victim")
    for p in CONTROL_POINTS:
        b.fire("control", 2, p)
    b.player_perk(True)
    for p in DEALT_POINTS:
        b.fire("dealt", 2, p)
    b.player_perk(False)
    dr, er = ARMOUR_AV
    b.set_victim(2, dr, er, SHOT_HEALTH)
    a = i["armour"]
    b.call("Gear", [2, a["plugin"], a["id"], 0], question="gear", slot=2, weapon="armour")
    b.flush()
    b.call("Watch", [2, ARMOUR_READ_S], question="armour_read", slot=2, seconds=ARMOUR_READ_S)
    b.flush(ARMOUR_READ_S * 1000 + WATCH_MARGIN_MS)
    for w in ("gun", "energy"):
        b.fire("armour", 2, (w, dr, er), setv=False)
    b.remove(2)
    b.place("perk_target", 3, perk="taken")
    for p in TAKEN_POINTS:
        b.fire("taken", 3, p)
    b.player_perk(True)
    b.fire("both", 3, BOTH_POINT)
    b.remove(3)
    b.place("zero_target", 3, perk="zero")
    b.fire("zero", 3, ZERO_POINT)
    b.player_perk(False)
    b.remove(3)
    # D2: deaths by the player's shots, two Kills
    for slot in (1, 2):
        b.spawn(slot, "dying", DYING_HEALTH, f"death shot {slot}")
        b.fire("death", slot, ("gun", 0, 0), setv=False, n=DEATH_SHOTS)
        b.status(slot, f"death shot {slot}", route="shot", phase="after")
        b.flush()
    b.spawn(3, "dying", DYING_HEALTH, "kill none")
    b.kill(3, -1, "kill none")
    b.spawn(7, "dying", DYING_HEALTH, "kill player")
    b.kill(7, 0, "kill player")
    b.wait(SWEEP_WAIT)
    for slot in range(1, SLOTS):
        b.status(slot, "sweep", phase="sweep")
    b.flush()


def safety(step_list, inputs):
    """Every console command is one of the set-up's (the arena's load, the counter attached, the player's items
    removed, its health set and restored, its angles), an actor of the input placed with its items removed (the
    attacker also made aggressive and set on the player, DM1's), a perk of the input added to the picked actor or
    to and from the player, the player's physical resistance forced to a value of PLAYER_R, the plugin's snapshot,
    or a probe call on the safe list (Ask only for a perk). Nothing saves, loads another cell or changes another
    value of the player."""
    i = inputs
    h = i["avs"]["health"]["edid"].casefold()
    dr = i["avs"]["dr"]["edid"].casefold()
    allowed = {"ospsnap", "qqq", f"coc {i['start_cell']}".casefold(), "player.aps osp_hits", "player.removeallitems",
               f"player.setav {h} {PLAYER_HEALTH}", f"player.restoreav {h} 1000000", "player.setangle x 0",
               "player.setangle z 0", "picklastref", "removeallitems", "setav aggression 3", "setav confidence 4",
               "moveto player", "startcombat player"}
    allowed |= {f"player.placeatme {form(i[r]['base'])} 1" for r in PLACED}
    allowed |= {f"addperk {form(i['perks'][p]['id'])}" for p in ("taken", "zero")}
    allowed |= {f"player.{v} {form(i['perks']['dealt']['id'])}" for v in ("addperk", "removeperk")}
    allowed |= {f"player.forceav {dr} {r}" for r in PLAYER_R}
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and not re.match(r' "(?:player|near)" "[^"]*" [0-9]+ "perk" [0-9]+$', m.group(2)):
                out.append(f"step {n}: Ask other than a perk")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF14 has one part, A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    part_a(b)
    b.call("Clock", [], question="clock", phase="end")
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("CF14 refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


BATCH_COST_S = 8             # the console's cost per batch measured on Windows (7.3 s), rounded up
LAUNCH_S = 300               # start, save load and quit, assumed


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, batches, the waits' minutes, and the run's expected
    seconds = waits + batches x the per-batch console cost + the launch (the time-limit formula)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        out[p] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                      expected_seconds=math.ceil(expected))
    return out
