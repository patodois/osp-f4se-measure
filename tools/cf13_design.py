# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF13 (docs/cf13.md): confirmation batch 13, actor-value and effect natives. It runs AV1's, E1's and EF1's cases again
on the Windows bench at bases, values and levels no earlier input named, under decision rules fixed in
docs/cf13-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the private input's
(INPUTS_SHA256); the harness refuses to prepare a CF13 plan when either differs. Records come from a private input
under build/ (`cf13.json`), never from this file. Nothing new in the plugin or the probe; every console command and
probe function is one an earlier experiment used (AV1, E1, EF1, PK1, DM1).

- V (actor values; AV1's and E1's routes): the player's inventory emptied, then the starting values of actor values
  neither the player's race nor its base lists; relative-level bases placed (AV1's Placed) at the save's level and at
  six levels set by the console (setlevel cannot lower, so the levels rise); the probe's Change and RewardXP on two
  attributes and the XP; at each set level the endurance, agility and strength set by the console above 10, then
  the level, the three derived values' bases and the set attributes' bases read, and the plugin's snapshot.
- E (effects; EF1's routes): the six body conditions damaged by the console, then a spell with instant entries on
  them (no flag 0x2) cast; an ability added and removed, twice; two items of one magic effect consumed alone and 2 s
  apart, in both orders; an actor placed by the console, damaged, then a consumed item, a cast rate spell and a cast
  instant spell on it; last, cycles of doses of an addictive item from the cure (EfDose mode 3).

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("V", "E")
PREREGISTRATION = "docs/cf13-preregistration.md"
PREREGISTRATION_SHA256 = "936035df20b694767aaf9f44202aeddd73d139407cace2950b5c125efb34671a"
INPUTS_SHA256 = "879df990dc7fc5026e40516347b2ace1fb48dcdbe02e9e880ea35a8820b3b3b3"
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
BLOCK = 8
WAIT_PER_CALL = 2500
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_PLACE = 5000      # DM1's and PK1's: a placed actor before it is adopted
WAIT_AT_END = 10000
TRACK_MARGIN_MS = 6000       # EF1's: after an EfTrack call of S seconds, S * 1000 + this
CYCLE_MS = 700 + 12 * 1500   # EF1's: EfDose mode 3, the cure, then at most 12 doses
DOSE_MARGIN_MS = 10000
BATCH_COST_S = 8             # the console's cost per batch (EF1's pilot on Windows: 8 s)
LAUNCH_S = 300               # start, save load and quit, assumed
# part V
LEVEL_POINTS = ((44, 12, 13, 14), (60, 15, 11, 17), (68, 20, 16, 11), (80, 13, 19, 15), (88, 18, 14, 20),
                (96, 11, 20, 12))        # (level, endurance, agility, strength): levels no earlier run set
CHANGES = (("luck", "set", 6), ("luck", "damage", 2), ("luck", "mod", 3), ("luck", "restore", 5), ("luck", "set", 9),
           ("charisma", "set", 4), ("charisma", "damage", 1))
INTELLIGENCE = 6
REWARDS = ((137, 1), (344, 1), (250, 0))   # (amount, direct)
# part E
E_INDEX = dict(health=0, cond1=1, cond2=2, cond3=3, cond4=4, cond5=5, cond6=6, ap=7, rads=8, knockdown=9, odds=10,
               count=11, agility=12, charisma=13, strength=14, intelligence=15)
CONDITIONS = ("cond1", "cond2", "cond3", "cond4", "cond5", "cond6")
LAYER_DAMAGE = (0, 20, 40, 60, 80, 30)     # each condition's console damage before the cast
PLAYER_HEALTH = 1000
STACK_DAMAGE = 300
NPC_HEALTH = 500
NPC_DAMAGE = 300
CYCLE_CALLS = (10, 10, 10, 10)               # EfDose mode 3: cycles per call
CYCLE_MAX = 12                             # papyrus/osp_probe.psc EfDose
# EfTrack's actions (papyrus/osp_probe.psc EfAct)
NONE, CONSUME, CAST, ADDSPELL, REMOVESPELL = 0, 1, 2, 3, 5
RULES_V = dict(default="av_base_avif_default_v1", relative="av_level_relative_v1", natives="av_natives_store_v1",
               derived="av_player_derived_outside_e1_v1", caller="av_set_by_caller_v1")
RULES_E = dict(damage="effect_change_damage_layer_v1", modifier="effect_change_modifier_layer_v1",
               ability="effect_addspell_ability_applies_v1", others="effect_other_actors_v1",
               stack="effect_stack_other_source_add_v1", addiction="effect_addiction_odds_fit_v1")
DROPPED = ("perk_effect_duration_consumed_v1", "perk_effect_magnitude_consumed_v1",
           "perk_fn_14_multiply_one_plus_av_mult_v1", "perk_fn_2_add_v1", "perk_tab_run_on_0_owner_v1")
SAFE_V = ("open", "mark", "player", "values", "level", "change", "rewardxp", "placed")
SAFE_E = ("open", "mark", "player", "hitsarm", "hitsav", "eftrack", "efdose", "adopt", "remove", "values")
V_AVS = ("health", "ap", "cw", "strength", "endurance", "agility", "luck", "charisma", "intelligence", "xp", "energy",
         "radexp")
FORM_KINDS = dict(heal_limbs="spell", curie_heal="spell", food_a="item", stack_a="item", stack_b="item",
                  ability="spell", wine="item", cure="item", addiction_spell="spell", addiction_effect="mgef")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_CONSOLE, WAIT_AFTER_PLACE, WAIT_AT_END, TRACK_MARGIN_MS, CYCLE_MS, DOSE_MARGIN_MS],
        cost=[BATCH_COST_S, LAUNCH_S], level_points=LEVEL_POINTS, changes=CHANGES, intelligence=INTELLIGENCE,
        rewards=REWARDS, e_index=E_INDEX, layer_damage=LAYER_DAMAGE, health=[PLAYER_HEALTH, STACK_DAMAGE, NPC_HEALTH,
        NPC_DAMAGE], cycles=[CYCLE_CALLS, CYCLE_MAX], rules_v=RULES_V, rules_e=RULES_E, dropped=DROPPED,
        safe_v=SAFE_V, safe_e=SAFE_E, forms=FORM_KINDS, routes=["av1 Values, Change, RewardXP, Placed",
        "e1 setlevel and setav", "ef1 EfTrack, EfDose mode 3", "dm1 placeatme, picklastref, Adopt"]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf13.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _plugin(value, what):
    if value not in PLUGINS:
        raise ValueError(f"cf13.json: {what} is of an official plugin")


def check_inputs(inputs):
    """The private input's shape; raises ValueError."""
    if inputs.get("plugins") != {"Fallout4.esm": 0}:
        raise ValueError("cf13.json: plugins maps the first master to 0 (the console names only its forms)")
    avs = inputs.get("avs") or {}
    need = set(V_AVS) | set(E_INDEX) | {"rads"}
    if not need <= set(avs):
        raise ValueError("cf13.json: avs names " + ", ".join(sorted(need)))
    for role, a in avs.items():
        _plugin(a.get("plugin"), role); _ident(a.get("id"), role)
        if not EDID.fullmatch(str(a.get("edid", ""))) or not _number(a.get("nam0")):
            raise ValueError(f"cf13.json: {role} needs its editor ID and default")
    for r in ("energy", "radexp"):
        if avs[r]["nam0"] != 0:
            raise ValueError("cf13.json: the two resistances default to 0")
    d = inputs.get("defaults") or []
    if len(d) < 6 or len({(x.get("plugin"), x.get("id")) for x in d}) != len(d):
        raise ValueError("cf13.json: at least six distinct unlisted actor values")
    for x in d:
        _plugin(x.get("plugin"), "a default"); _ident(x.get("id"), "a default")
        if not _number(x.get("nam0")) or x["nam0"] == 0:
            raise ValueError("cf13.json: an unlisted actor value with a default other than 0")
    levels = {1} | {p[0] for p in LEVEL_POINTS}
    rel = inputs.get("relative") or []
    if len(rel) < 6:
        raise ValueError("cf13.json: at least six relative-level bases")
    for r in rel:
        _plugin(r.get("plugin"), "a relative base"); _ident(r.get("base"), "a relative base")
        if not all(type(r.get(k)) is int and 0 <= r[k] <= 0xFFFF for k in ("w6", "w8", "w10")) or not r["w6"]:
            raise ValueError("cf13.json: a relative base's three words")
        if not r.get("levels") or not set(r["levels"]) <= levels or any(L * r["w6"] % 1000 for L in r["levels"]):
            raise ValueError("cf13.json: a relative base is read at design levels where its product is whole")
    forms = inputs.get("forms") or {}
    for role, kind in FORM_KINDS.items():
        f = forms.get(role) or {}
        if f.get("kind") != kind:
            raise ValueError(f"cf13.json: {role} is a {kind}")
        _plugin(f.get("plugin"), role); _ident(f.get("id"), role)
        for e in f.get("entries", []) if kind != "mgef" else []:
            if e.get("av") is not None and e["av"] not in avs or not all(_number(e.get(k)) for k in ("arch", "flags",
                                                                                                        "mag", "dur")):
                raise ValueError(f"cf13.json: an entry of {role}")
    if forms["stack_a"]["plugin"] != forms["stack_b"]["plugin"]:
        raise ValueError("cf13.json: the two stacked items are of one plugin (EfTrack)")
    for role in ("wine", "cure", "addiction_spell", "addiction_effect"):
        if forms[role]["plugin"] != "Fallout4.esm":
            raise ValueError("cf13.json: the dose forms are of the first master (EfDose)")
    for role in ("heal_limbs", "curie_heal", "food_a"):
        if forms[role]["plugin"] != "Fallout4.esm":
            raise ValueError("cf13.json: the other actor's forms are of the first master")
    conds = {e["av"] for e in forms["heal_limbs"]["entries"] if e["arch"] == 0 and not e["flags"] & 6}
    if not set(CONDITIONS) <= conds:
        raise ValueError("cf13.json: the cast spell has an instant entry without flags 0x2 and 0x4 on each condition")
    n = inputs.get("npc") or {}
    if n.get("plugin") != "Fallout4.esm":
        raise ValueError("cf13.json: the placed actor is of the first master")
    _ident(n.get("base"), "npc")
    if not _number(inputs.get("odds_step")) or inputs["odds_step"] <= 0:
        raise ValueError("cf13.json: the item's odds step")
    return inputs


def form(ident):
    return f"{ident:08x}"


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.text, self.reads, self.pending, self.marks, self.cases = [], [], 0, 0, []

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
        """Ends a batch of probe calls with a mark and the wait they need."""
        if not self.pending:
            return
        n = self.pending
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else max(probe_wait(n + 1), WAIT_PER_CALL * (n + 1)))
        self.pending = 0

    def read(self, function, arguments, **meaning):
        tag = self.call(function, arguments, **meaning)
        if self.pending >= BLOCK:
            self.flush()
        return tag

    def alone(self, function, arguments, **meaning):
        """A call that changes the game, alone in its batch (calls of one batch may overlap)."""
        self.flush()
        self.call(function, arguments, **meaning)
        self.flush()

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def edid(self, role):
        return self.inputs["avs"][role]["edid"]

    def av(self, role):
        a = self.inputs["avs"][role]
        return [a["plugin"], a["id"]]

    def values(self, role, **meaning):
        return self.read("Values", ["player", 0] + self.av(role), question="values", av=role, **meaning)

    # part E
    def track(self, case, role, action, seconds, avs, second=0, at=0.0, extra=None, on_extra=False, slot=0,
              **meaning):
        """EF1's: one EfTrack call alone in its batch, then a wait longer than it runs."""
        self.flush()
        f = self.inputs["forms"][role] if role else None
        x = self.inputs["forms"][extra] if extra else None
        plugin = f["plugin"] if f else "Fallout4.esm"
        if x and x["plugin"] != plugin:
            raise ValueError("EfTrack's two forms are of one plugin")
        how = action + 10 * second + 100 * int(round(at * 10)) + (1000000 if on_extra else 0)
        mask = sum(1 << E_INDEX[r] for r in avs) + slot * (1 << 20)
        self.call("EfTrack", [plugin, f["id"] if f else 0, how, seconds, x["id"] if x else 0, mask],
                  question="track", case=case, form=role, action=action, second=second, at=at, extra=extra,
                  on_extra=on_extra, seconds=seconds, avs=list(avs), slot=slot, **meaning)
        self.cases.append(case)
        self.flush(seconds * 1000 + TRACK_MARGIN_MS)

    def player_health(self, damage=0):
        h = self.edid("health")
        self.console(f"player.restoreav {h} 1000000", f"player.restoreav {self.edid('ap')} 1000000")
        if damage:
            self.console(f"player.damageav {h} {damage}")


def start(b):
    b.text += [probe_command("Open", b.log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()


def end(b):
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")


def placed_at(b, level):
    for r in b.inputs["relative"]:
        if level in r["levels"]:
            b.read("Placed", [r["plugin"], r["base"], "Fallout4.esm", 0], question="placed", role=r["role"],
                   w6=r["w6"], w8=r["w8"], w10=r["w10"], design_level=level)
    b.flush()


def part_v(b):
    i = b.inputs
    b.console("player.removeallitems")
    b.read("Level", ["player", 0], question="level", design_level=1)
    for r in ("energy", "radexp"):
        b.values(r, case="resist", nam0=i["avs"][r]["nam0"])
    for d in i["defaults"]:
        b.read("Values", ["player", 0, d["plugin"], d["id"]], question="values", av=d["role"], case="default",
               nam0=d["nam0"])
    b.flush()
    placed_at(b, 1)
    for n, (role, op, amount) in enumerate(CHANGES):
        b.alone("Change", ["player", 0] + b.av(role) + [op, amount], question="change", case=f"c{n}", av=role, op=op,
                amount=amount)
    b.console(f"player.setav {b.edid('intelligence')} {INTELLIGENCE}")
    b.values("intelligence", case="intelligence")
    b.flush()
    for n, (amount, direct) in enumerate(REWARDS):
        b.alone("RewardXP", [amount, direct] + b.av("xp"), question="reward", case=f"x{n}", amount=amount,
                direct=direct)
    b.read("Level", ["player", 0], question="level", design_level=None)
    b.flush()
    for level, e, a, s in LEVEL_POINTS:
        b.console(f"player.setlevel {level}", f"player.setav {b.edid('endurance')} {e}",
                  f"player.setav {b.edid('agility')} {a}", f"player.setav {b.edid('strength')} {s}")
        b.text.append(f"snapshot p{level}")
        b.read("Level", ["player", 0], question="level", design_level=level)
        for role, value in (("endurance", e), ("agility", a), ("strength", s)):
            b.values(role, case=f"p{level}", set_to=value, design_level=level)
        for role in ("health", "ap", "cw"):
            b.values(role, case=f"p{level}", derived=True, design_level=level)
        b.flush()
        placed_at(b, level)


def part_e(b):
    i, f = b.inputs, b.inputs["forms"]
    b.console("player.aps osp_hits", wait=WAIT_AFTER_OPEN)
    b.alone("HitsArm", [], question="arm")
    for role, index in E_INDEX.items():
        b.call("HitsAv", [index] + b.av(role), question="av", av=role)
    b.flush()
    h = b.edid("health")
    b.console("player.removeallitems", f"player.setav {h} {PLAYER_HEALTH}", f"player.restoreav {h} 1000000")
    b.track("start", None, NONE, 1, list(E_INDEX))
    # the layer of an instant entry on another actor value (no flag 0x2)
    b.console(*[f"player.damageav {b.edid(c)} {d}" for c, d in zip(CONDITIONS, LAYER_DAMAGE) if d])
    b.track("layer_drift", None, NONE, 3, CONDITIONS)
    b.track("layer_cast", "heal_limbs", CAST, 4, CONDITIONS + ("health",),
            damage=dict(zip(CONDITIONS, LAYER_DAMAGE)))
    # an ability added and removed
    b.track("ability_1", "ability", ADDSPELL, 6, ["knockdown"], second=REMOVESPELL, at=3.0)
    # two items of one magic effect: each alone, then 2 s apart in both orders
    for case, first, second in (("stack_a", "stack_a", None), ("stack_b", "stack_b", None),
                                ("stack_ab", "stack_a", "stack_b"), ("stack_ba", "stack_b", "stack_a")):
        b.player_health(STACK_DAMAGE)
        b.track(case, first, CONSUME, 16 if second else 14, ["health"], second=CONSUME if second else 0,
                at=2.0 if second else 0.0, extra=second, on_extra=bool(second), damage=STACK_DAMAGE)
    b.track("ability_2", "ability", ADDSPELL, 6, ["knockdown"], second=REMOVESPELL, at=3.0)
    # an actor other than the player: placed, damaged by the console, adopted, then the three cases
    n = i["npc"]
    b.console(f"player.placeatme {form(n['base'])} 1", "picklastref", "removeallitems", f"setav {h} {NPC_HEALTH}",
              f"restoreav {h} 1000000", f"damageav {h} {NPC_DAMAGE}", wait=WAIT_AFTER_PLACE)
    b.alone("Adopt", [1, n["plugin"], n["base"]], question="adopt", slot=1)
    b.track("other_drift", None, NONE, 4, ["health"], slot=1)
    b.track("other_rate_item", "food_a", CONSUME, 14, ["health"], slot=1)
    b.track("other_rate_spell", "curie_heal", CAST, 6, ["health"], slot=1)
    b.track("other_instant", "heal_limbs", CAST, 4, ["health"], slot=1)
    b.alone("Remove", [1], question="remove", slot=1)
    # last: cycles of doses from the cure
    reads = ["odds", "count", "agility", "charisma"]
    b.track("addiction_start", None, NONE, 1, reads)
    plan_slots = 100000 * E_INDEX["odds"] + 10000000 * E_INDEX["count"]
    for n_call, cycles in enumerate(CYCLE_CALLS):
        b.flush()
        b.call("EfDose", ["Fallout4.esm", f["wine"]["id"], f["cure"]["id"], f["addiction_spell"]["id"],
                          f["addiction_effect"]["id"], 3 + 10 * cycles + plan_slots],
               question="dose", case=f"cycles_{n_call}", mode=3, n=cycles)
        b.cases.append(f"cycles_{n_call}")
        b.flush(cycles * CYCLE_MS + DOSE_MARGIN_MS)
    b.track("addiction_end", None, NONE, 1, reads)


def allowed_commands(inputs, part):
    """The exact console commands of a part (besides the probe calls, the snapshot and qqq)."""
    i = inputs
    ed = {r: str(a.get("edid", "")).casefold() for r, a in (i.get("avs") or {}).items()}
    out = {"player.removeallitems"}
    if part == "V":
        out.add(f"player.setav {ed.get('intelligence')} {INTELLIGENCE}")
        for level, e, a, s in LEVEL_POINTS:
            out |= {f"player.setlevel {level}", f"player.setav {ed.get('endurance')} {e}",
                    f"player.setav {ed.get('agility')} {a}", f"player.setav {ed.get('strength')} {s}"}
    else:
        h = ed.get("health")
        out |= {"player.aps osp_hits", f"player.setav {h} {PLAYER_HEALTH}", f"player.restoreav {h} 1000000",
                f"player.restoreav {ed.get('ap')} 1000000", f"player.damageav {h} {STACK_DAMAGE}"}
        out |= {f"player.damageav {ed.get(c)} {d}" for c, d in zip(CONDITIONS, LAYER_DAMAGE) if d}
        n = i.get("npc") or {}
        if n.get("base"):
            out |= {f"player.placeatme {form(n['base'])} 1", "picklastref", "removeallitems",
                    f"setav {h} {NPC_HEALTH}", f"restoreav {h} 1000000", f"damageav {h} {NPC_DAMAGE}"}
    return out


def safety(step_list, part, inputs=None):
    """Every console command is one the part lists exactly (allowed_commands), the plugin's snapshot or a probe call
    on the part's safe list. Nothing saves, loads a cell, moves the player, fires, equips or adds an item by the
    console; the only actor placed is the input's one, by the console, in part E."""
    safe = SAFE_V if part == "V" else SAFE_E
    allowed = allowed_commands(inputs or {}, part) | {"qqq", "ospsnap"}
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in safe:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
    return out


def steps(part, inputs, log):
    """(steps, reads) of one part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF13 part is V or E")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    start(b)
    (part_v if part == "V" else part_e)(b)
    end(b)
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF13 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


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
