# SPDX-License-Identifier: MIT OR Apache-2.0
"""DM1 (docs/dm1.md): hits counted one by one through hit events, their health losses, death, Kill, IsDead at start and
the derived values of placed actors, read through the probe and our second script (papyrus/osp_hits.psc, attached to
the player by the console). The design is fixed here; the records it names come from a private input under build/
(`dm1.json`), never from this file.

Parts, each a separate run from the level-1 save, never saved; each starts in the input's start cell (the E2 start):

- P, the pilot (reported only): every route once, with short exposures: the attached script and its hit events, E2's
  attacker at R 0 and 50, one armour, a second weapon, the energy weapon at two resistances, the radiation weapon, the
  player's shots, a killing fight between two actors, a hurt, a Kill, one aliased actor hurt, two placed actors'
  derived values and IsDead in one cell.
- A: hits (rows 1, 2, 3, 5, 6 and radiation): E2's attacker in exposures of EXPOSURE_A seconds, the player's
  resistances set by the console as E2 did.
- B: actors (rows 4, 7 to 11): the player's shots at R 0, 10 and 200, a killing fight, hurts and Kills with and without
  an alias, the derived values of every stat case, IsDead in every cell (the cells last).

Version 2, after the first pilot (docs/dm1.md, "Version 2"): the attacker is moved onto the player and put in combat by
the probe (`Fight`) after the console's setup and before every exposure; the player's rads are reset by the console
(`forceav`, as E2's start did) before and after every radiation exposure, which comes after the change of radiation
resistance and right after its weapon; the hit counter's guard (papyrus/osp_hits.psc) disarms an aggressor when the
player's health or rads near death; P also tries a second energy weapon when the input lists one.

Version 3, after the second pilot (docs/dm1.md, "Version 3"): the attacker is armed with E2's weapon by the probe
(`Gear`), since the console's arming did not hold; part A's exposures last EXPOSURE_A = 60 s and drop the attacker's
energy weapon (it never fired it); part B measures energy by the player's shots (`FireAt` with the energy weapon) at
the victim's energy resistance 0, 10, 50, 100 and the control, and fires SHOTS_B = 8 shots a point; each shot point
writes the victim's resistances it set (`Setv`, which falls back to ModValue).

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
PARTS = ("P", "A", "B")
WAIT_AFTER_LOAD = 15000
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CHANGE = 3000
WAIT_AFTER_ATTACKER = 4000
WAIT_FIGHT = 15000
WAIT_AT_END = 10000
EXPOSURE_P = 15
EXPOSURE_P_RANGED = 20
EXPOSURE_A = 60
WATCH_MARGIN_MS = 8000
SHOTS_P = 3
SHOTS_B = 8
SHOT_MS = 1600
PLAYER_HEALTH = 1000
CELL_HEALTH = 5000
VICTIM_HEALTH = 1000
SLOTS = 8
GUARD = (0.3, 500)      # papyrus/osp_hits.psc: GuardHealth (of the base health) and GuardRads
# The instance's actor-value indexes (papyrus/osp_hits.psc keeps 20).
AV_INDEX = dict(health=0, cond1=1, cond2=2, cond3=3, cond4=4, cond5=5, cond6=6, ap=7, cw=8, strength=9, endurance=10,
                agility=11, dr=12, er=13, pr=14, rr=15, rads=16)
# The resistance actor value of each damage type the runs try.
RESIST = dict(physical="dr", energy="er", poison="pr", radiation="rr")
# Part A's exposures, in order: (role, weapon, settings). A weapon is `e2` (E2's own, put by the console), a weapons
# role or a typed role; settings are console forceav values of the player by actor-value role. The armour cases wear
# the input's armour roles first (cumulative), before any forceav of the resistance.
A_ARMOUR = (("naked", ()), ("armour_1", ("a1",)), ("armour_2", ("a1", "a2")))
A_E2_R = (0, 10, 50, 100)
A_BOUNDS_R = (1, 200, 10000)
A_TYPED_R = (0, 10, 50, 100)
A_RADS_R = (0, 50)
# Part B's shot points: (weapon, physical resistance, energy resistance) of the victim.
B_SHOTS = (("player_weapon", 0, 0), ("player_weapon", 10, 0), ("player_weapon", 200, 0),
           ("energy", 0, 0), ("energy", 0, 10), ("energy", 0, 50), ("energy", 0, 100), ("energy", 50, 0))
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PLUGIN = re.compile(r"[A-Za-z0-9_]{1,64}\.esm")


def _ident(value, what, top=0xFFFFFF):
    if type(value) is not int or not 0 < value <= top:
        raise ValueError(f"dm1.json: {what} needs an ID (1 to {top:#x})")
    return value


def _number(value, what):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"dm1.json: {what} is a finite number")
    return value


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    order = inputs.get("load_order")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or len(order) != 1:
        raise ValueError("dm1.json: load_order names Fallout4.esm at 0 and nothing else")
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("dm1.json: every record is in Fallout4.esm")
    if not EDID.fullmatch(inputs.get("start_cell", "")):
        raise ValueError("dm1.json: start_cell is an editor ID")
    _ident(inputs.get("player_outfit"), "player_outfit")
    _number(inputs.get("outfit_rating"), "outfit_rating")
    a = inputs.get("attacker", {})
    _ident(a.get("base"), "attacker base")
    _ident(a.get("weapon"), "attacker weapon")
    _number(a.get("base_damage"), "attacker base_damage")
    avs = inputs.get("avs", {})
    if set(avs) != set(AV_INDEX):
        raise ValueError("dm1.json: avs names exactly " + ", ".join(AV_INDEX))
    for role, av in avs.items():
        _ident(av.get("id"), "av " + role)
        if not EDID.fullmatch(av.get("edid", "")):
            raise ValueError("dm1.json: an actor value has its editor ID (the console's name)")
    roles = set()
    for w in inputs.get("weapons", []):
        if not ROLE.fullmatch(w.get("role", "")) or w["role"] in roles or w.get("kind") not in ("melee", "ranged"):
            raise ValueError("dm1.json: a weapon has its own role and a kind, melee or ranged")
        roles.add(w["role"])
        _ident(w.get("id"), w["role"])
        if w.get("ammo"):
            _ident(w["ammo"], w["role"] + " ammo")
        _number(w.get("base_damage"), w["role"] + " base_damage")
    if len(inputs.get("weapons", [])) < 2:
        raise ValueError("dm1.json: two weapons besides E2's")
    for t in inputs.get("typed", []):
        if (not ROLE.fullmatch(t.get("role", "")) or t["role"] in roles or t.get("type") not in RESIST
                or t["type"] == "physical"):
            raise ValueError("dm1.json: a typed weapon has its own role and a damage type other than physical")
        roles.add(t["role"])
        _ident(t.get("id"), t["role"])
        _ident(t.get("ammo"), t["role"] + " ammo")
        _number(t.get("typed_damage"), t["role"] + " typed_damage")
        _number(t.get("base_damage"), t["role"] + " base_damage")
    if not any(t["type"] == "energy" for t in inputs.get("typed", [])):
        raise ValueError("dm1.json: an energy weapon")
    pw = inputs.get("player_weapon", {})
    _ident(pw.get("id"), "player_weapon")
    _ident(pw.get("ammo"), "player_weapon ammo")
    _number(pw.get("base_damage"), "player_weapon base_damage")
    armour = inputs.get("armour", [])
    if [x.get("role") for x in armour] != ["a1", "a2"]:
        raise ValueError("dm1.json: two armour pieces, roles a1 and a2")
    for x in armour:
        _ident(x.get("id"), x["role"])
        _number(x.get("rating"), x["role"] + " rating")
    _ident(inputs.get("victim", {}).get("base"), "victim base")
    for c in inputs.get("aliased", []):
        if not ROLE.fullmatch(c.get("role", "")) or c["role"] in roles:
            raise ValueError("dm1.json: an aliased case has its own role")
        roles.add(c["role"])
        _ident(c.get("quest"), c["role"] + " quest")
        if type(c.get("alias")) is not int or not 0 <= c["alias"] < 10000:
            raise ValueError("dm1.json: an alias ID is a whole number")
        if c.get("action") not in ("hurt", "kill", "hurt_kill"):
            raise ValueError("dm1.json: an aliased case is hurt, killed, or hurt then killed")
    if not inputs.get("aliased"):
        raise ValueError("dm1.json: at least one aliased case")
    for c in inputs.get("referenced", []):
        if not ROLE.fullmatch(c.get("role", "")) or c["role"] in roles:
            raise ValueError("dm1.json: a referenced case has its own role")
        roles.add(c["role"])
        _ident(c.get("ref"), c["role"] + " ref")
        if c.get("action") not in ("hurt", "kill", "hurt_kill"):
            raise ValueError("dm1.json: a referenced case is hurt, killed, or hurt then killed")
    for s in inputs.get("stats", []):
        if not ROLE.fullmatch(s.get("role", "")) or s["role"] in roles:
            raise ValueError("dm1.json: a stat case has its own role")
        roles.add(s["role"])
        _ident(s.get("base"), s["role"] + " base")
        if set(s.get("listed", {})) != {"health", "ap", "cw", "strength", "endurance", "agility"}:
            raise ValueError("dm1.json: a stat case lists health, ap, cw and the three attributes")
        for v in s["listed"].values():
            _number(v, s["role"] + " listed value")
        if type(s.get("creature")) is not bool:
            raise ValueError("dm1.json: a stat case says whether it is a creature")
    if len(inputs.get("stats", [])) < 2:
        raise ValueError("dm1.json: at least two stat cases")
    for c in inputs.get("dead_cells", []):
        if not ROLE.fullmatch(c.get("role", "")) or c["role"] in roles or not EDID.fullmatch(c.get("coc", "")):
            raise ValueError("dm1.json: a cell case has its own role and a cell editor ID")
        roles.add(c["role"])
        if not c.get("refs"):
            raise ValueError("dm1.json: a cell case reads references")
        for r in c["refs"]:
            _ident(r.get("id"), c["role"] + " ref")
            if r.get("flagged") not in (0, 1):
                raise ValueError("dm1.json: a cell reference says whether its record is flagged dead")
    if not inputs.get("dead_cells"):
        raise ValueError("dm1.json: at least one cell case")
    s = inputs.get("settings", {})
    for k in ("factor", "exponent", "min_reduction", "max_reduction"):
        if not isinstance(s.get(k), dict) or not all(t in s[k] for t in RESIST):
            raise ValueError("dm1.json: settings give " + k + " per damage type")
        for v in s[k].values():
            _number(v, "setting " + k)
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, waits=[WAIT_AFTER_LOAD, WAIT_AFTER_OPEN, WAIT_AFTER_CHANGE,
        WAIT_AFTER_ATTACKER, WAIT_FIGHT, WAIT_AT_END, WATCH_MARGIN_MS, SHOT_MS], exposures=[EXPOSURE_P,
        EXPOSURE_P_RANGED, EXPOSURE_A], shots=[SHOTS_P, SHOTS_B], health=[PLAYER_HEALTH, VICTIM_HEALTH, CELL_HEALTH],
        slots=SLOTS,
        av_index=AV_INDEX, resist=RESIST, a_armour=A_ARMOUR, a_e2_r=A_E2_R, a_bounds_r=A_BOUNDS_R, a_typed_r=A_TYPED_R,
        a_rads_r=A_RADS_R, b_shots=B_SHOTS, guard=GUARD, reads=["aps", "HitsArm", "HitsAv", "Adopt", "AdoptRef", "AdoptAlias", "Spawn", "Gear",
        "Fight", "Wear", "Setv", "Watch", "FireAt", "Status", "Hurt", "KillSlot", "Remove", "StatsOf", "DeadRef",
        "Clock", "OnHit", "Actor.OnDying", "Actor.OnDeath", "Fight before every exposure", "rads reset",
        "Gear e2 by the probe", "energy by the player's shots"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def form(ident):
    """The load-order form ID as the console takes it."""
    return f"{ident:08x}"


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.plugin = inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.engaged = False
        self.avs = inputs["avs"]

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

    def force(self, role, value, actor="player"):
        self.console(f"{actor}.forceav {self.avs[role]['edid']} {value}")

    def setup(self):
        i = self.inputs
        self.text += [f"coc {i['start_cell']}"]
        self.wait(WAIT_AFTER_LOAD)
        self.text += [probe_command("Open", self.log, "open")]
        self.wait(WAIT_AFTER_OPEN)
        self.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
        self.call("HitsArm", [], question="arm")
        self.flush()  # the instance is started before any actor value is put in it (calls of one batch may overlap)
        for role, index in AV_INDEX.items():
            self.call("HitsAv", [index, self.plugin, self.avs[role]["id"]], question="av", av=role)
        self.flush()
        health = self.avs["health"]["edid"]
        self.console("player.removeallitems", f"player.setav {health} {PLAYER_HEALTH}",
                     f"player.restoreav {health} 1000000", "player.setangle x 0", "player.setangle z 0")
        self.call("Status", [0], question="status", slot=0, case="player start")
        self.call("Clock", [], question="clock", phase="start")
        self.flush()

    def attacker(self):
        """E2's attacker, placed and set by the console as E2 did, then held in slot 1."""
        a = self.inputs["attacker"]
        self.console(f"player.placeatme {form(a['base'])} 1", "picklastref", "removeallitems",
                     f"additem {form(a['weapon'])} 1", f"equipitem {form(a['weapon'])} 1", "setav aggression 3",
                     "setav confidence 4", "moveto player", "startcombat player", wait=WAIT_AFTER_ATTACKER)
        self.call("Adopt", [1, self.plugin, a["base"]], question="adopt", slot=1, case="attacker")
        self.flush()
        self.gear("e2")  # version 3: the console's arming did not hold in the pilot (it kept its own weapon)

    def engage(self, slot=1, target=0):
        """Version 2: the attacker moved onto its target and put in combat by the probe, alone in its batch."""
        self.call("Fight", [slot, target], question="fight", slot=slot, target=target)
        self.flush(WAIT_AFTER_ATTACKER)

    def gear(self, role, slot=1, target=0):
        w = self.weapon(role)
        self.call("Gear", [slot, self.plugin, w["id"], w.get("ammo") or 0], question="gear", slot=slot, weapon=role)
        self.call("Fight", [slot, target], question="fight", slot=slot, target=target)
        self.flush(WAIT_AFTER_ATTACKER)
        self.engaged = slot == 1 and target == 0

    def rads_reset(self):
        """The player's rads forced to 0 (E2's start did so) and its health restored, by the console."""
        health = self.avs["health"]["edid"]
        self.console(f"player.forceav {self.avs['rads']['edid']} 0", f"player.restoreav {health} 1000000")

    def radiation(self, t, r, seconds):
        """A radiation exposure: the resistance, the rads reset, the weapon (which engages), the watch, the reset."""
        self.force("rr", r)
        self.rads_reset()
        self.gear(t["role"])
        self.watch(f"radiation_{r}", t["role"], seconds, dict(dr=0, rr=r))
        self.rads_reset()

    def weapon(self, role):
        if role == "e2":
            a = self.inputs["attacker"]
            return dict(role="e2", id=a["weapon"], ammo=0, base_damage=a["base_damage"], kind="melee")
        return next(w for w in self.inputs.get("weapons", []) + self.inputs.get("typed", []) if w["role"] == role)

    def watch(self, case, weapon, seconds, resist, armour=()):
        """One exposure: the player's health watched for `seconds` while the attacker in slot 1 hits (engaged first,
        unless the batch before was its weapon change, which engages)."""
        if not self.engaged:
            self.engage()
        self.engaged = False
        self.call("Watch", [0, seconds], question="watch", case=case, weapon=weapon, seconds=seconds, resist=resist,
                  armour=list(armour))
        self.flush(seconds * 1000 + WATCH_MARGIN_MS)

    def wear(self, role, on):
        x = next(a for a in self.inputs["armour"] if a["role"] == role)
        self.call("Wear", [self.plugin, x["id"], 1 if on else 0], question="wear", armour=role, on=on)
        self.flush()

    def outfit(self):
        o = form(self.inputs["player_outfit"])
        self.console(f"player.additem {o} 1", f"player.equipitem {o} 1")

    def shots(self, slot, resist, n, weapon="player_weapon", er=0):
        """The player's n single shots at the actor in slot: its physical (and energy) resistance set first by the
        probe, alone in their batch; the weapon is the player's or a typed role."""
        w = self.inputs["player_weapon"] if weapon == "player_weapon" else self.weapon(weapon)
        tags = [self.call("Setv", [slot, AV_INDEX["dr"], resist], question="setv", slot=slot, av="dr", value=resist),
                self.call("Setv", [slot, AV_INDEX["er"], er], question="setv", slot=slot, av="er", value=er),
                self.call("Setv", [slot, AV_INDEX["health"], VICTIM_HEALTH], question="setv", slot=slot, av="health",
                          value=VICTIM_HEALTH)]  # health restored each point (version 3: 64 shots would kill)
        self.flush()
        self.call("FireAt", [self.plugin, w["id"], w["ammo"], n, slot], question="shots", slot=slot, resist=resist,
                  er=er, weapon=weapon, kind="physical" if weapon == "player_weapon" else w["type"], setv=tags,
                  shots=n)
        self.flush(n * SHOT_MS + 5000)

    def spawn(self, slot, base, case, health=0, strip=1):
        self.call("Spawn", [slot, self.plugin, base, health, strip], question="spawn", slot=slot, case=case)
        self.flush(WAIT_AFTER_CHANGE)

    def act(self, slot, case, action, group):
        """Hurt (DamageValue past 0) or Kill an actor of a group: `plain` (placed by the run), `aliased` (held by a
        quest's alias) or `referenced` (a placed reference of the records)."""
        for what in ("hurt", "kill") if action == "hurt_kill" else (action,):
            if what == "hurt":
                self.call("Hurt", [slot], question="hurt", slot=slot, case=case, group=group)
            else:
                self.call("KillSlot", [slot, 0], question="kill", slot=slot, case=case, group=group, killer=0)
            self.flush(8000)
        self.call("Status", [slot], question="status", slot=slot, case=case)
        self.flush()

    def fight_kill(self, slot_a, slot_v):
        """A killing fight between two actors: E2's attacker base with the heaviest melee weapon on a plain victim."""
        heavy = max((w for w in self.inputs["weapons"] if w["kind"] == "melee"), key=lambda w: w["base_damage"])
        self.spawn(slot_a, self.inputs["attacker"]["base"], "fighter", strip=1)
        self.spawn(slot_v, self.inputs["victim"]["base"], "fight victim", strip=1)
        self.gear(heavy["role"], slot=slot_a, target=slot_v)
        self.wait(WAIT_FIGHT)
        self.call("Status", [slot_v], question="status", slot=slot_v, case="fight victim")
        self.call("Status", [slot_a], question="status", slot=slot_a, case="fighter")
        self.flush()
        self.call("Remove", [slot_a], question="remove", slot=slot_a)
        self.flush()

    def stats(self, cases):
        for s in cases:
            self.call("StatsOf", [self.plugin, s["base"]], question="stats", case=s["role"])
            self.flush(probe_wait(2) + 1500)

    def cells(self, cases):
        """IsDead of each listed reference, its cell loaded by the console; the cells hold live hostile actors, so the
        player's health is raised to CELL_HEALTH first (no god mode: E2's rule)."""
        health = self.avs["health"]["edid"]
        self.console(f"player.setav {health} {CELL_HEALTH}", f"player.restoreav {health} 1000000")
        for c in cases:
            self.console(f"coc {c['coc']}", wait=WAIT_AFTER_LOAD)
            for r in c["refs"]:
                self.call("DeadRef", [self.plugin, r["id"]], question="deadref", case=c["role"], flagged=r["flagged"])
            self.flush()

    def clock(self, phase):
        self.call("Clock", [], question="clock", phase=phase)
        self.flush()


def _typed(inputs, kind):
    return next((t for t in inputs.get("typed", []) if t["type"] == kind), None)


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("DM1 part is P, A or B")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.setup()
    energy, rads = _typed(inputs, "energy"), _typed(inputs, "radiation")
    if part == "P":
        b.attacker()
        b.watch("naked", "e2", EXPOSURE_P, dict(dr=None))
        b.wear("a1", True)
        b.watch("armour_1", "e2", EXPOSURE_P, dict(dr=None), ("a1",))
        b.wear("a1", False)
        b.outfit()
        for r in (0, 50):
            b.force("dr", r)
            b.watch(f"e2_r{r}", "e2", EXPOSURE_P, dict(dr=r))
        b.force("dr", 0)
        w2 = inputs["weapons"][0]["role"]
        b.gear(w2)
        b.watch(f"{w2}_r0", w2, EXPOSURE_P, dict(dr=0))
        b.gear(energy["role"])
        for r in (0, 50):
            b.force("er", r)
            b.watch(f"energy_{r}", energy["role"], EXPOSURE_P_RANGED, dict(dr=0, er=r))
        alt = [t for t in inputs.get("typed", []) if t["type"] == "energy"][1:2]
        for t in alt:
            b.force("er", 0)
            b.gear(t["role"])
            b.watch(f"{t['role']}_0", t["role"], EXPOSURE_P_RANGED, dict(dr=0, er=0))
        if rads:
            b.radiation(rads, 0, EXPOSURE_P)
        b.call("Remove", [1], question="remove", slot=1)
        b.flush()
        b.spawn(2, inputs["victim"]["base"], "shot victim", health=VICTIM_HEALTH)
        for r in (0, 10):
            b.shots(2, r, SHOTS_P)
        b.call("Remove", [2], question="remove", slot=2)
        b.flush()
        b.fight_kill(3, 4)
        b.spawn(5, inputs["victim"]["base"], "hurt plain")
        b.act(5, "hurt plain", "hurt", "plain")
        b.spawn(6, inputs["victim"]["base"], "kill plain")
        b.act(6, "kill plain", "kill", "plain")
        c = inputs["aliased"][0]
        b.call("AdoptAlias", [7, b.plugin, c["quest"], c["alias"], 1], question="adoptalias", slot=7, case=c["role"])
        b.flush(WAIT_AFTER_CHANGE + probe_wait(2))
        b.act(7, c["role"], "hurt", "aliased")
        b.stats(inputs["stats"][:2])
        b.clock("before cells")
        b.cells(inputs["dead_cells"][:1])
    elif part == "A":
        b.attacker()
        worn = []
        for case, pieces in A_ARMOUR:
            for p in pieces:
                if p not in worn:
                    b.wear(p, True)
                    worn.append(p)
            b.watch(case, "e2", EXPOSURE_A, dict(dr=None), worn)
        for p in worn:
            b.wear(p, False)
        b.outfit()
        for r in A_E2_R + A_BOUNDS_R:
            b.force("dr", r)
            b.watch(f"e2_r{r}", "e2", EXPOSURE_A, dict(dr=r))
        b.force("dr", 0)
        for w in inputs["weapons"]:
            b.gear(w["role"])
            b.watch(f"{w['role']}_r0", w["role"], EXPOSURE_A, dict(dr=0))
        for t in inputs.get("typed", []):
            if t["type"] in ("energy",):
                continue
            if t["type"] == "radiation":
                for r in A_RADS_R:
                    b.radiation(t, r, EXPOSURE_A)
                continue
            b.gear(t["role"])
            res = RESIST[t["type"]]
            for r in A_TYPED_R:
                b.force(res, r)
                b.watch(f"{t['type']}_{r}", t["role"], EXPOSURE_A, {"dr": 0, res: r})
        b.call("Remove", [1], question="remove", slot=1)
        b.flush()
    else:
        b.spawn(2, inputs["victim"]["base"], "shot victim", health=VICTIM_HEALTH)
        for weapon, r, er in B_SHOTS:
            b.shots(2, r, SHOTS_B, weapon=energy["role"] if weapon == "energy" else weapon, er=er)
        b.call("Remove", [2], question="remove", slot=2)
        b.flush()
        b.fight_kill(3, 4)
        b.spawn(5, inputs["victim"]["base"], "hurt plain")
        b.act(5, "hurt plain", "hurt", "plain")
        b.spawn(6, inputs["victim"]["base"], "kill plain")
        b.act(6, "kill plain", "kill", "plain")
        b.spawn(1, inputs["victim"]["base"], "kill plain none")
        b.call("KillSlot", [1, -1], question="kill", slot=1, case="kill plain none", group="plain", killer=-1)
        b.flush(8000)
        slot = 7
        for c in inputs["aliased"]:
            b.call("AdoptAlias", [slot, b.plugin, c["quest"], c["alias"], 1], question="adoptalias", slot=slot,
                   case=c["role"])
            b.flush(WAIT_AFTER_CHANGE + probe_wait(2))
            b.act(slot, c["role"], c["action"], "aliased")
        for c in inputs.get("referenced", []):
            b.call("AdoptRef", [slot, b.plugin, c["ref"], 1], question="adoptref", slot=slot, case=c["role"])
            b.flush(WAIT_AFTER_CHANGE + probe_wait(2))
            b.act(slot, c["role"], c["action"], "referenced")
        b.stats(inputs["stats"])
        b.clock("before cells")
        b.cells(inputs["dead_cells"])
    b.clock("end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    return parse_sequence("\n".join(b.text) + "\n"), b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design for this input (no names)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        out[p] = dict(reads=len(reads), minutes=math.ceil(wait_seconds(st) / 60))
    return out
