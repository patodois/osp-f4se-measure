# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14 (docs/cf14.md): confirmation batch 14, damage and combat. Ten pending rules of the engine's damage model, its
perk sites, the dead state, the timeline's switch for dead actors' bodies and (version 3) effects on an actor other
than the player, read on the Windows bench with DM1's and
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

Design version 3 (after version 2's run, a run the design failed with one rule judged; docs/cf14.md, Result), six
changes and one block:
- the player faced to +y again (console setangle, read back by Player) before each group of FireAt calls, after
  the last melee batch: version 2's shots all missed, the player turned during the melee blocks;
- deaths read by the slot's holder at the read (the analysis's holders(), published after that run);
- every spawned or placed victim's health (and the resistances a case needs) set by Setv SETTLE_MS after it
  appears, Spawn setting none: version 2's spawned victims read their level's health a few seconds after the value
  Spawn set, and Gear on a victim restored it too (the armour point now puts the armour on first and sets the health
  after, the victim's resistances left at their records' 0, against controls at 0 and at the armour's own amounts);
  the analysis judges a case only where its values read back as set (the watch's first line, Setv's read back,
  Status for the dying victims and the other actor); the attacker's health is set after its Gear;
- the victims made cowardly (confidence 0, Setv through the counter's index CONFIDENCE_INDEX) so they flee instead of
  hitting back: version 2's victims punched the attacker 175 times and it never hit them; the attacker is sent at its
  target (Fight, which moves it there) before every window of WINDOW_S seconds of a watch;
- a restore judged with the hit that triggered it (the watch restores right after the hit that takes the health
  under half): only another hit within TRIGGER_WINDOW of it (analysis), or a drop written inside it, leaves it out;
- the kills spaced apart: the bodies the lying rule reads (LONE_KILLERS) are killed one at a time, alone with the
  player (every other actor removed first), each moved 256 units from the player by one shot of the gun (FireAt's
  placement), read SWEEP_WAIT later and removed before the next; each stage's dead are read SWEEP_WAIT after its
  last death and removed (D1 and D2 no longer wait for the end).
- OA (CF13 part E's other actor, not judged there: its health never left 40 of 40, the console's values set right
  after the placement did not take): the same base placed, SETTLE_MS, adopted, its health base set by Setv and
  damaged by the console on the picked reference, read by Status, then CF13's three EfTrack cases and their drift.
`timeline_dead_actor_left_out_v1` was refuted by version 2's run; its reads are reported, not judged (SETTLED).

Design version 4 (after version 3's run: five rules confirmed, one refuted, four inconclusive; docs/cf14.md, Result
(version 3)): only the four inconclusive rules are judged (JUDGED), by the player's shots alone; the six settled by
version 3 are listed in SETTLED and not read again. What version 3's run showed, and what this version changes:
- none of the player's 87 shots hit, and the input's two weapons hit with 0 of 163 shots over every bench run, while
  three other weapons hit 63 to 98 percent of theirs through the same probe function: the gun and the energy weapon
  are now the two with a hit record on that function (named by earlier inputs, on purpose; the input says so);
- a spawned victim armed itself and killed the attacker before it was made cowardly: the only source of its weapon in
  the start cell is a container there, so every container of the cell that holds a weapon, directly or through a
  leveled list, is emptied by the console first (`prid`, `removeallitems`), its inventory read before and after
  (CONTAINERS); the victims' bases hold no inventory list and an outfit of armour only, expanded through leveled
  lists by the private generator (the input's counts); no actor other than the victims and, for the counter's
  control only, the attacker is ever in the arena, and the attacker is removed CLEAR_MS before the first victim
  appears;
- the melee blocks are dropped (F, D1, the actor-on-actor perk case): their route failed three times (version 1's
  faction, version 2's victims hitting back, version 3's victim arming itself); hits by an actor on an actor wait
  for a test cell of our own;
- the counter's control (`damage_model_events_v1` is judged only when the counter matches the drops on the player)
  is one window of WINDOW_S seconds of the attacker's hits on the player at resistance 0 (CONTROL_WINDOWS);
- deaths by a shot: DEATH_SLOTS victims (three, the rule needs three judged cases), each at DYING_HEALTH;
- OA, P beyond the control, the lone kills: dropped (their rules are settled).

Design version 5 (after version 4's run, which judged nothing: none of the player's 86 shots lowered a target's
health; docs/cf14.md, Result (version 4)): every earlier FireAt run on the bench hit at a victim base without ACBS
flag bit 0x20000000 (63 of 64 in DM1, 47 of 60 in PK1 and CF6), every CF14 victim base carries it. Version 5:
- G, a new first block (BIT_BLOCK, the input's `bit_block`): DM1's route exactly (Spawn with its health and items
  removed, BIT_SPAWN_WAIT, Setv of the two resistances and the health, FireAt), one victim at a time: a positive
  control (DM1's victim base), then a base with the bit and one of the same quest and race whose flags differ only by
  the bit (BIT_SHOTS shots each), then two more of each arm (BIT_EXTRA_SHOTS each). An early check after the
  positive control: the run stops unless at least BIT_POSITIVE_MIN of its shots lowered its health (assert_hits).
  It judges the pending rule `damage_acbs_bit29_no_shot_hit_v1` (RULES["bit"]);
- the four shot roles on new bases without the bit (the input's generator filters on it and on the no-weapon check);
- everything else as version 4.

Blocks (version 4's order, version 5 with G first):
- Arena, then CN: the start cell's weapon containers read, emptied and read again.
- C, the counter's control: the attacker placed, armed, its hits on the player at resistance 0 for one window,
  removed, CLEAR_MS.
- S and D2 as below (D2 with DEATH_SLOTS victims).

Blocks (version 3's order):
- Arena: the input's start cell (DM1's and PK1's, infrastructure, not a point) by `coc`, 120 seconds, the plugin's
  snapshot (CF9 version 2's gate); then the counter attached and armed, as DM1 did.
- OA: the other actor (above), its health set and lowered, three EfTrack cases, removed.
- P, physical hits on the player: an attacker placed by the console (DM1's set-up, a new base), armed by the probe
  with a new melee weapon, the player's physical resistance forced by the console to each of PLAYER_R, PLAYER_WINDOWS
  watches of WINDOW_S seconds each.
- F, an actor's hits on actors: a spawned victim at physical resistance ACTOR_R (Setv), the attacker sent at it
  (Fight) before each of ACTOR_WINDOWS watches of WINDOW_S seconds; then a victim placed by the console with a
  damage-taken perk, watched at 0.
- D1, deaths by the attacker's hits: victims at DYING_HEALTH, the attacker sent at each DEATH_FIGHTS times, its
  state read DEATH_WAIT after the first; one Kill with the attacker as killer; SWEEP_WAIT later the three read; the
  attacker and the three removed.
- S, the player's shots (PK1's and DM1's FireAt route): a spawned victim at the control points, the player's
  damage-dealt perk at two energy points, the armour point pair; then a placed victim with the damage-taken perk at
  three points and with the player's perk at one; a placed victim with the set-to-zero taken perk at one.
- D2, deaths by the player's shots; SWEEP_WAIT later the two read and removed.
- L, the lone kills (above).

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

import dm1_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 5
PARTS = ("A",)
PREREGISTRATION = "docs/cf14-preregistration.md"
PREREGISTRATION_SHA256 = "9710431fb6f6dc9d997211792b9e88695cc2137287d59102a7c62d19551fffc9"
INPUTS_SHA256 = "83e30a9101b61832229dde75cdd3f73bdb8431541b40f486a229cf63909dff32"
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CHANGE = 3000     # DM1's
WAIT_AFTER_ATTACKER = 4000   # DM1's
WAIT_AFTER_KILL = 8000       # DM1's: Kill and its states at 0, 1 and 3 s
WAIT_AT_END = 10000
EXPOSURE = 60                # DM1 version 3's exposures on the player (26 to 63 hits a minute there); version 3
ACTOR_EXPOSURE = 90          # on an actor (DM1's fights gave 1 to 8 hits in 15 s); version 3 watches these in windows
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
SETTLE_MS = 15000           # version 3: a spawned or placed actor's values set this long after it appears (version 2's
                             # spawned victims read their level's health again within about 11 s of the value set)
WINDOW_S = 30                # version 3: a watch runs in windows of this many seconds, the attacker sent first
PLAYER_WINDOWS = EXPOSURE // WINDOW_S         # 60 s at each resistance, as version 2
ACTOR_WINDOWS = ACTOR_EXPOSURE // WINDOW_S    # 90 s at each resistance, as version 2
DEATH_FIGHTS = 2             # version 3: the attacker sent at a dying victim twice, DEATH_WAIT // 2 apart
CONFIDENCE_INDEX = 17        # the counter's free actor value index (osp_hits.psc holds 20) for confidence
COWARDLY = 0                 # confidence 0: an actor flees from combat instead of fighting (version 3's victims)
LONE_KILLERS = (-1, 0, -1)   # version 3: the lone kills (killer none, the player, none), one at a time
NEAR = 128.0                 # a lone body is judged when the player reads at least this far from it at the kill
OTHER_HEALTH = 500           # CF13 part E's other actor: its health base, then damaged by OTHER_DAMAGE
OTHER_DAMAGE = 300
TRACK_MARGIN_MS = 6000       # EF1's: after an EfTrack call of S seconds, S * 1000 + this
OTHER_TRACKS = (("other_drift", None, 0, 4), ("other_rate_item", "food_a", 1, 14),
                ("other_rate_spell", "curie_heal", 2, 6), ("other_instant", "heal_limbs", 2, 4))
CONTROL_WINDOWS = 1          # version 4: the counter's control, one window on the player at resistance 0
CLEAR_MS = 15000             # version 4: after the attacker is removed, before the first victim appears
DEATH_SLOTS = (4, 5, 6)      # version 4: three victims killed by the gun's shots
JUDGED = ("events", "death", "armour", "perks", "bit")   # the rules this version judges (keys of RULES); "bit" since 5
BIT = 0x20000000             # version 5: the ACBS flag bit the G block tests
BIT_KINDS = ("positive", "with", "without")
BIT_SHOTS = 10               # the positive control and the pair
BIT_EXTRA_SHOTS = 4          # the two more bases of each arm
BIT_POSITIVE_MIN = 8         # the positive control's shots that must lower its health, or the run stops
BIT_SPAWN_HEALTH = 1000      # DM1's: Spawn's health, then Setv's
BIT_SPAWN_WAIT = 3000        # DM1's: after Spawn, before Setv
BIT_SLOTS = (2, 3)           # alternate, so a victim is removed in the next one's Spawn batch
EARLY_TIMEOUT_MS = 30000
PLAYER_R = (0, 1, 10, 200, 10000)
ACTOR_R = (0, 10, 200)
# The shot points: (weapon, physical resistance, energy resistance) of the victim, set by Setv before the shots.
CONTROL_POINTS = (("gun", 0, 0), ("energy", 0, 0), ("gun", 10, 10), ("energy", 10, 10), ("gun", 20, 15),
                  ("energy", 20, 15), ("gun", 100, 50), ("energy", 100, 50), ("gun", 1000, 50))
DEALT_POINTS = (("energy", 0, 0), ("energy", 100, 50))
ARMOUR_AV = (0, 0)           # version 3: the victim's own values (its record lists none); the armour alone adds
TAKEN_POINTS = (("gun", 0, 0), ("gun", 100, 50), ("gun", 1000, 50))
BOTH_POINT = ("gun", 0, 0)
ZERO_POINT = ("gun", 0, 0)
RULES = dict(outside="damage_physical_outside_dm1_v1", bounds="damage_reduction_bounds_v1",
             health="damage_hit_health_damage_v1", events="damage_model_events_v1",
             death="damage_death_by_hit_v1", armour="damage_resistance_armour_sum_v1",
             perks="perk_damage_sites_outside_pk1_v1", dead="fight_dead_state_v1",
             lying="timeline_dead_actor_lying_placeholder_v1", others="effect_other_actors_v1",
             bit="damage_acbs_bit29_no_shot_hit_v1")
# Version 3: rules settled by an earlier run of this batch; their reads are reported, not judged.
SETTLED = dict(timeline_dead_actor_left_out_v1="refuted by version 2's run (results/cf14-windows-2026-12-13.json): "
               "3 of 3 bodies enabled and loaded 30 s after their death",
               damage_physical_outside_dm1_v1="confirmed on the player by version 3's run "
               "(results/cf14-windows-2026-12-13-v3.json); a target other than the player waits for a test cell",
               damage_reduction_bounds_v1="confirmed by version 3's run (results/cf14-windows-2026-12-13-v3.json)",
               damage_hit_health_damage_v1="confirmed by version 3's run (results/cf14-windows-2026-12-13-v3.json)",
               fight_dead_state_v1="confirmed by version 3's run (results/cf14-windows-2026-12-13-v3.json)",
               timeline_dead_actor_lying_placeholder_v1="refuted by version 3's run "
               "(results/cf14-windows-2026-12-13-v3.json): 2 of 3 bodies 98 and 103 units away 30 s later",
               effect_other_actors_v1="confirmed by version 3's run (results/cf14-windows-2026-12-13-v3.json)")
LEFT_OUT = "timeline_dead_actor_left_out_v1"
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
        "spawn", "remove", "ask", "fireat", "killslot", "eftrack", "inventorynear")
AV_INDEX = dict(AV_INDEX, confidence=CONFIDENCE_INDEX)
OTHER_FORMS = ("food_a", "curie_heal", "heal_limbs")
ROLE_NPC = ("attacker", "fight_victim", "perk_fighter", "shot_victim", "perk_target", "zero_target", "dying")
PLACED = ("attacker", "perk_fighter", "perk_target", "zero_target")   # by the console, then held by Adopt
VICTIM_ROLES = tuple(r for r in ROLE_NPC if r != "attacker")
VICTIM_COUNTS = ("factions", "aggression", "inventory", "outfit_other")   # each 0 for a victim (version 2)
SHOT_ROLES = ("shot_victim", "perk_target", "zero_target", "dying")         # version 4: the actors the player shoots
VICTIM_WEAPONS = "weapons_reachable"   # version 4: per shot role, the weapons its inventory and outfit reach through
                                       # leveled lists (the generator's expansion); each 0
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN = re.compile(r"[A-Za-z0-9_]{1,64}\.esm")
PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_CHANGE,
        WAIT_AFTER_ATTACKER, WAIT_AFTER_KILL, WAIT_AT_END, WATCH_MARGIN_MS, SHOT_MS, DEATH_WAIT, SWEEP_WAIT],
        load_gate=LOAD_GATE, exposure=[EXPOSURE, ACTOR_EXPOSURE], armour_read=ARMOUR_READ_S, shots=[SHOTS, DEATH_SHOTS],
        health=[PLAYER_HEALTH, FIGHT_HEALTH, SHOT_HEALTH, DYING_HEALTH, ATTACKER_HEALTH], slots=SLOTS, guard=GUARD, av_index=AV_INDEX,
        settle=SETTLE_MS, windows=[WINDOW_S, PLAYER_WINDOWS, ACTOR_WINDOWS], death_fights=DEATH_FIGHTS,
        v4=dict(control_windows=CONTROL_WINDOWS, clear=CLEAR_MS, death_slots=DEATH_SLOTS, judged=JUDGED),
        v5=dict(bit=BIT, kinds=BIT_KINDS, shots=[BIT_SHOTS, BIT_EXTRA_SHOTS], positive_min=BIT_POSITIVE_MIN,
                spawn=[BIT_SPAWN_HEALTH, BIT_SPAWN_WAIT], slots=BIT_SLOTS, early=EARLY_TIMEOUT_MS,
                route="G first: DM1's Spawn, Setv, FireAt per base, assert_hits after the positive control; the shot "
                      "roles on bases without the bit"),
        confidence=[CONFIDENCE_INDEX, COWARDLY], lone=LONE_KILLERS, near=NEAR,
        other=[OTHER_HEALTH, OTHER_DAMAGE, TRACK_MARGIN_MS, OTHER_TRACKS], settled=sorted(SETTLED),
        player_r=PLAYER_R, actor_r=ACTOR_R, control=CONTROL_POINTS, dealt=DEALT_POINTS, armour_av=ARMOUR_AV,
        taken=TAKEN_POINTS, both=BOTH_POINT, zero=ZERO_POINT, rules=RULES, dropped=sorted(DROPPED), safe=SAFE,
        routes=["coc, 120 s, snapshot", "aps osp_hits, HitsArm, HitsAv", "console attacker, Adopt, Gear, Fight, Watch",
                "Spawn, Setv, Gear attacker, Fight, Watch", "console place, Adopt, console perk, Ask perk",
                "victims: no faction, unaggressive, no inventory list, outfit armour only",
                "Spawn, Setv, FireAt", "Gear armour, Watch 1 s, FireAt", "Spawn, Fight or FireAt, Status",
                "KillSlot", "Status sweep", "v3: setangle before FireAt, Setv after SETTLE_MS, cowardly victims, "
                "Fight before each window, lone kills placed by one shot, a sweep after each stage",
                "OA: console place, SETTLE_MS, Adopt, Setv health, console damageav, Status, EfTrack x 4",
                "v4: InventoryNear, prid, removeallitems, InventoryNear on each weapon container of the start cell; the "
                "attacker's control window, Remove, CLEAR_MS; S; D2 with three victims; weapons with a hit record"]),
        sort_keys=True)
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
    for role in SHOT_ROLES:
        if inputs[role].get(VICTIM_WEAPONS) != 0:
            raise ValueError(f"cf14.json: {role} reaches no weapon through its inventory or outfit, leveled lists "
                             f"expanded ({VICTIM_WEAPONS} 0)")
    c = inputs.get("containers")
    refs = [x.get("ref") for x in c] if isinstance(c, list) and all(isinstance(x, dict) for x in c) else None
    if not refs or len(set(refs)) != len(refs) or any(
            not (isinstance(x.get("pos"), list) and len(x["pos"]) == 3 and all(type(v) is int for v in x["pos"]))
            for x in c):
        raise ValueError("cf14.json: containers lists the start cell's weapon containers once each, with the "
                         "reference ID and base of the first master and the position (whole units)")
    for x in c:
        _ident(x["ref"], "container")
        _ident(x["base"], "container base")
    if VERSION >= 5:
        g = inputs.get("bit_block")
        if not isinstance(g, list) or len(g) != 7 or [x.get("kind") for x in g] != \
                ["positive", "with", "without", "with", "with", "without", "without"]:
            raise ValueError("cf14.json: bit_block lists the positive control, the pair (with, without) and two more of "
                             "each arm, in that order")
        roles = [x.get("role") for x in g]
        if len(set(roles)) != 7 or not all(isinstance(r, str) and re.fullmatch(r"g_[a-z0-9]{1,12}", r) for r in roles):
            raise ValueError("cf14.json: each bit_block entry has a role of its own (g_...)")
        for n, x in enumerate(g):
            _plugin(x, x["role"], first=True)
            _ident(x.get("base"), x["role"] + " base")
            if type(x.get("acbs")) is not int or x.get("bit") is not bool(x["acbs"] & BIT) or \
                    x["bit"] != (x["kind"] == "with"):
                raise ValueError(f"cf14.json: {x['role']}: its ACBS flags, the bit read from them, and the bit only on "
                                 "the with arm")
            if x.get("shots") != (BIT_SHOTS if n < 3 else BIT_EXTRA_SHOTS):
                raise ValueError(f"cf14.json: {x['role']}: {BIT_SHOTS} shots for the control and the pair, "
                                 f"{BIT_EXTRA_SHOTS} for the others")
        if g[1]["acbs"] & ~BIT != g[2]["acbs"]:
            raise ValueError("cf14.json: the pair's flags differ by the bit alone")
        if len({x["base"] for x in g}) != 7:
            raise ValueError("cf14.json: seven bases in the bit block")
        for role in SHOT_ROLES:
            if inputs[role].get("bit") is not False:
                raise ValueError(f"cf14.json: {role}'s base carries no ACBS bit 0x20000000 (bit false)")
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
    o = inputs.get("others") or {}
    _plugin(o, "others", first=True)
    if _ident(o.get("base"), "others base") in placed + spawned:
        raise ValueError("cf14.json: the other actor's base is its own (Adopt finds it by base)")
    forms = o.get("forms") or {}
    if set(forms) != set(OTHER_FORMS):
        raise ValueError("cf14.json: others.forms are " + ", ".join(OTHER_FORMS))
    plugins = set()
    for role, kind in zip(OTHER_FORMS, ("rate", "rate", "instant")):
        f = forms[role]
        plugins.add(_plugin(f, "others " + role)); _ident(f.get("id"), "others " + role)
        health = [e for e in f.get("entries") or [] if e.get("av") == "health" and e.get("arch") == 0]
        if len(health) != 1 or _number(health[0].get("mag"), role) <= 0 or \
                (_number(health[0].get("dur"), role) > 0) != (kind == "rate"):
            raise ValueError(f"cf14.json: others {role} has one value-modifier entry on health, a {kind}")
    if plugins != {"Fallout4.esm"}:
        raise ValueError("cf14.json: the other actor's forms are of the first master (EfTrack names one plugin)")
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

    def settle(self):
        """Version 3: the wait before an actor's values are set (its level's values come back within it)."""
        self.flush()
        self.wait(SETTLE_MS)

    def face(self):
        """Version 3: the player turned to +y (FireAt places its target there), alone in its batch, then read;
        before each group of shots (only the melee blocks turned it in version 2's run)."""
        self.console("player.setangle x 0", "player.setangle z 0")
        self.call("Player", [], question="where", phase="faced")   # read in the next batch

    def coward(self, slot):
        self.call("Setv", [slot, CONFIDENCE_INDEX, COWARDLY], question="setv", slot=slot, av="confidence",
                  value=COWARDLY)

    def ready(self, slot, case, health, dr=None, er=None, coward=True, read=False):
        """Version 3: the actor's values set by Setv after SETTLE_MS (one batch); with read, its state read in the
        next batch (where no later read of the case gives its health before use: the watch's first line and each
        shot's read do)."""
        self.settle()
        if coward:
            self.coward(slot)
        tags = self.set_victim(slot, dr, er, health)
        if read:
            self.status(slot, case, phase="ready", health_set=health)
            self.flush()
        return tags

    def removes(self, *slots):
        for slot in slots:
            self.call("Remove", [slot], question="remove", slot=slot)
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
        """Version 3: the attacker geared, then (SETTLE_MS after its placement, after the Gear: version 2's run read
        a Gear restoring an actor's level health) its health set, then sent at the player."""
        m = self.inputs["melee"]
        self.settle()
        self.call("Gear", [1, m["plugin"], m["id"], 0], question="gear", slot=1, weapon="melee")
        self.flush()
        self.call("Setv", [1, AV_INDEX["health"], ATTACKER_HEALTH], question="setv", slot=1, av="health",
                  value=ATTACKER_HEALTH)
        self.flush()
        self.call("Fight", [1, 0], question="fight", slot=1, target=0)
        self.flush(WAIT_AFTER_ATTACKER)
        self.engaged = True

    def exposure(self, case, slot, resist, perk=None, windows=None):
        """Version 3: one exposure of the actor in slot to the attacker (slot 1), watched in windows of WINDOW_S
        seconds (PLAYER_WINDOWS on the player, ACTOR_WINDOWS on an actor), the attacker sent at it (Fight, which
        moves it there) before each; re-armed first when the target is an actor."""
        if slot != 0:
            self.rearm()
        if windows is None:
            windows = PLAYER_WINDOWS if slot == 0 else ACTOR_WINDOWS
        for n in range(windows):
            if not (slot == 0 and self.engaged and n == 0):
                # in the watch's batch: Fight's one-second move and read overlap the watch's start
                self.call("Fight", [1, slot], question="fight", slot=1, target=slot)
            self.call("Watch", [slot, WINDOW_S], question="watch", case=case, slot=slot, weapon="melee",
                      seconds=WINDOW_S, resist=resist, perk=perk, window=n)
            self.flush(WINDOW_S * 1000 + WATCH_MARGIN_MS)
        self.engaged = False

    def set_victim(self, slot, dr, er, health):
        tags = []
        if dr is not None:
            tags.append(self.call("Setv", [slot, AV_INDEX["dr"], dr], question="setv", slot=slot, av="dr", value=dr))
        if er is not None:
            tags.append(self.call("Setv", [slot, AV_INDEX["er"], er], question="setv", slot=slot, av="er", value=er))
        tags.append(self.call("Setv", [slot, AV_INDEX["health"], health], question="setv", slot=slot, av="health",
                              value=health))
        self.flush()
        return tags

    def fire(self, case, slot, point, setv=True, n=SHOTS, pre=None, **meaning):
        """The player's n shots at the actor in slot: its resistances and health set first by the probe (alone in
        their batch) unless setv is False (the armour point: Setv would undo the armour's part of the value); then
        `pre`, ready()'s Setv reads, are the ones the case's values are checked by (version 3)."""
        weapon, dr, er = point
        w = self.inputs[weapon]
        tags = self.set_victim(slot, dr, er, SHOT_HEALTH) if setv else list(pre or [])
        self.call("FireAt", [w["plugin"], w["id"], w["ammo"], n, slot], question="shots", case=case, slot=slot,
                  weapon=weapon, dr=dr, er=er, setv=tags, shots=n, dealt=bool(self.perk_on.get("dealt")), **meaning)
        self.flush(n * SHOT_MS + 5000)

    def spawn(self, slot, role, case):
        """Version 3: Spawn sets no value (aiHealth 0); ready() sets them after SETTLE_MS."""
        self.call("Spawn", [slot, self.plugin, self.inputs[role]["base"], 0, 1], question="spawn", slot=slot,
                  case=case)
        self.flush(WAIT_AFTER_CHANGE)

    def sweep(self, slots, stage):
        self.wait(SWEEP_WAIT)
        for slot in slots:
            self.status(slot, "sweep", phase="sweep", stage=stage)
        self.flush()

    def other(self):
        """OA (CF13 part E's other actor): placed by the console, SETTLE_MS, held, its health base set by Setv and
        then damaged by the console on the picked reference (the last one the console placed), read, then CF13's
        EfTrack cases on it (EF1's: one call alone in its batch, then a wait longer than it runs)."""
        o = self.inputs["others"]
        h = self.health_name()
        self.console(f"player.placeatme {form(o['base'])} 1", "picklastref", "removeallitems",
                     wait=WAIT_AFTER_ATTACKER)
        self.settle()
        self.call("Adopt", [7, self.plugin, o["base"]], question="adopt", slot=7, case="other")
        self.flush()
        self.call("Setv", [7, AV_INDEX["health"], OTHER_HEALTH], question="setv", slot=7, av="health",
                  value=OTHER_HEALTH)
        self.flush()
        self.console("picklastref", f"damageav {h} {OTHER_DAMAGE}")
        self.status(7, "other", phase="ready", health_set=OTHER_HEALTH - OTHER_DAMAGE, base_set=OTHER_HEALTH)
        self.flush()
        for case, role, action, seconds in OTHER_TRACKS:
            f = o["forms"][role] if role else None
            self.call("EfTrack", ["Fallout4.esm", f["id"] if f else 0, action, seconds, 0,
                                  (1 << AV_INDEX["health"]) + 7 * (1 << 20)],
                      question="track", case=case, form=role, action=action, seconds=seconds, slot=7)
            self.flush(seconds * 1000 + TRACK_MARGIN_MS)
        self.remove(7)

    def remove(self, slot):
        self.call("Remove", [slot], question="remove", slot=slot)
        self.flush()

    def check(self, **step):
        """An early check (run_experiment.py), after the batch before it (version 5)."""
        self.flush()
        self.text.append(step)

    def bit_block(self):
        """G (version 5): DM1's route, one base at a time: Spawn with BIT_SPAWN_HEALTH and its items removed,
        BIT_SPAWN_WAIT, Setv of the two resistances to 0 and the health to BIT_SPAWN_HEALTH, FireAt with the gun;
        removed in the next one's Spawn batch (slots alternate); after the positive control, assert_hits."""
        gun = self.inputs["gun"]
        self.face()
        last = None
        for n, x in enumerate(self.inputs["bit_block"]):
            slot = BIT_SLOTS[n % 2]
            if last is not None:     # the previous victim removed in the next one's Spawn batch (another slot)
                self.call("Remove", [last], question="remove", slot=last)
            self.call("Spawn", [slot, self.plugin, x["base"], BIT_SPAWN_HEALTH, 1], question="spawn", slot=slot,
                      case="bit " + x["role"])
            self.flush(BIT_SPAWN_WAIT)
            tags = self.set_victim(slot, 0, 0, BIT_SPAWN_HEALTH)
            tag = self.call("FireAt", [gun["plugin"], gun["id"], gun["ammo"], x["shots"], slot], question="shots",
                            case="bit", role=x["role"], kind=x["kind"], bit=x["bit"], slot=slot, weapon="gun", dr=0,
                            er=0, setv=tags, shots=x["shots"], dealt=False)
            self.flush(x["shots"] * SHOT_MS + 5000)
            if x["kind"] == "positive":
                self.check(assert_hits=dict(tag=tag, min_hits=BIT_POSITIVE_MIN, timeout_ms=EARLY_TIMEOUT_MS))
            last = slot
        self.remove(last)

    def empty_containers(self):
        """Version 4: each weapon container of the start cell read (Inventory), emptied by the console on the
        reference picked by `prid` (C1's route: a reference ID prefix does not run in the console's set), read
        again."""
        for x in self.inputs["containers"]:
            # not persistent: the probe finds it by its base and position (IT1's route)
            near = [self.plugin, x["base"]] + list(x["pos"])
            self.call("InventoryNear", near, question="container", ref=x["ref"], phase="before")
            self.flush()
            self.console(f"prid {form(x['ref'])}", "removeallitems", wait=WAIT_AFTER_CHANGE)
            self.call("InventoryNear", near, question="container", ref=x["ref"], phase="after")
            self.flush()

    def kill(self, slot, killer, case):
        self.call("KillSlot", [slot, killer], question="kill", slot=slot, case=case, killer=killer)
        self.flush(WAIT_AFTER_KILL)

    def status(self, slot, case, **meaning):
        self.call("Status", [slot], question="status", slot=slot, case=case, **meaning)


def part_a(b):
    """Version 4's blocks (the module's docstring)."""
    i = b.inputs
    b.setup()
    if VERSION >= 5:
        b.bit_block()     # G (version 5): the bit's block, its positive control checked early
    # CN: the start cell's weapon containers emptied
    b.empty_containers()
    # C: the counter's control, the attacker's hits on the player at resistance 0, one window; then it leaves
    b.place("attacker", 1)
    b.arm()
    b.force("dr", 0)
    b.exposure("player_r0", 0, dict(dr=0), windows=CONTROL_WINDOWS)
    b.removes(1)
    b.wait(CLEAR_MS)
    shots(b)
    # D2: deaths by the player's shots; the stage's dead read SWEEP_WAIT later, then removed
    for slot in DEATH_SLOTS:
        b.spawn(slot, "dying", f"death shot {slot}")
        pre = b.ready(slot, f"death shot {slot}", DYING_HEALTH)
        b.face()
        b.fire("death", slot, ("gun", 0, 0), setv=False, n=DEATH_SHOTS, pre=pre)
        b.status(slot, f"death shot {slot}", route="shot", phase="after")
        b.flush()
    b.sweep(DEATH_SLOTS, "D2")
    b.removes(*DEATH_SLOTS)


def shots(b):
    """S: the player's shots (version 3's block, unchanged)."""
    i = b.inputs
    b.spawn(2, "shot_victim", "shot victim")
    b.ready(2, "shot victim", SHOT_HEALTH, dr=0, er=0)
    b.face()
    for p in CONTROL_POINTS:
        b.fire("control", 2, p)
    a = i["armour"]
    for w in ("gun", "energy"):     # version 3: the controls at the armour's own amounts
        b.fire("armour_control", 2, (w, a["rating"], a["energy"]))
    b.player_perk(True)
    b.face()
    for p in DEALT_POINTS:
        b.fire("dealt", 2, p)
    b.player_perk(False)
    b.remove(2)
    # the armour point (version 3): a fresh victim at its own values, the armour on first, its health set after
    b.spawn(2, "shot_victim", "armour victim")
    b.call("Gear", [2, a["plugin"], a["id"], 0], question="gear", slot=2, weapon="armour")
    b.flush()
    pre = b.ready(2, "armour victim", SHOT_HEALTH)
    b.call("Watch", [2, ARMOUR_READ_S], question="armour_read", slot=2, seconds=ARMOUR_READ_S)
    b.flush(ARMOUR_READ_S * 1000 + WATCH_MARGIN_MS)
    b.face()
    for w in ("gun", "energy"):
        b.fire("armour", 2, (w,) + ARMOUR_AV, setv=False, pre=pre)
    b.remove(2)
    b.place("perk_target", 3, perk="taken")
    b.ready(3, "perk target", SHOT_HEALTH, dr=0, er=0)
    b.face()
    for p in TAKEN_POINTS:
        b.fire("taken", 3, p)
    b.player_perk(True)
    b.fire("both", 3, BOTH_POINT)
    b.remove(3)
    b.place("zero_target", 3, perk="zero")
    b.ready(3, "zero target", SHOT_HEALTH, dr=0, er=0)
    b.face()
    b.fire("zero", 3, ZERO_POINT)
    b.player_perk(False)
    b.remove(3)


def safety(step_list, inputs):
    """Every console command is one of the set-up's (the arena's load, the counter attached, the player's items
    removed, its health set and restored, its angles), an actor of the input placed with its items removed (the
    attacker also made aggressive and set on the player, DM1's), a perk of the input added to the picked actor or
    to and from the player, the player's physical resistance forced to a value of PLAYER_R, the plugin's snapshot,
    or a probe call on the safe list (Ask only for a perk); version 4: a weapon container of the input picked by
    `prid` (then emptied by `removeallitems`). Nothing saves, loads another cell or changes another value of the
    player."""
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
    allowed |= {f"prid {form(x['ref'])}" for x in i["containers"]}
    o = i["others"]
    allowed |= {f"player.placeatme {form(o['base'])} 1", f"damageav {h} {OTHER_DAMAGE}"}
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
    st = assemble(b.text)
    refused = safety(st, inputs)
    if refused:
        raise ValueError("CF14 refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def assemble(items):
    """Steps from the builder's lines and early-check steps, in order (CF17's splice)."""
    st, seg = [], []
    for t in items + [None]:
        if isinstance(t, str):
            seg.append(t)
            continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n")
            seg = []
        if t is not None:
            st.append(t)
    return st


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
