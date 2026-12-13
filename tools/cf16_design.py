# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF16 (docs/cf16.md): confirmation batch 16. Fourteen pending rules of the engine about quest stages, objectives,
enable parents, the disable native, triggers, the location change event and four condition functions, read at points
no earlier input named. The predictions and criteria are fixed in docs/cf16-preregistration.md, whose SHA-256 is pinned
here (PREREGISTRATION_SHA256) with the private input's (INPUTS_SHA256); the harness refuses to prepare a CF16 plan when
either differs. Records and places come from a private input under build/ (`cf16.json`), never from this file.

One part, one launch (A). At the save's place: each revision 2 read once on a known case; quests whose winning record
is a partial form, read at the save; enable parents toggled by the console and their children read; placed statics
disabled and enabled; quests set to stages by the console (`setstage`, by form ID) and read through the probe
(QuestState, Stage, StageDone, Running, the objective reads); the condition functions 56, 58, 59 and 1 evaluated by the
console into a scratch global (C1's route, `set GLOBAL to [player.]FUNCTION ...`, the closed list's read-only shapes),
each between two reads of the Papyrus native of the same meaning. Then the player is moved (120 seconds, then the
plugin's snapshot: CF9 version 2's gate) to a town of another location, placed by `setpos` inside triggers that start
disabled under an enable parent, and the parent enabled; then moved to an interior of a third location, where an
initially disabled object is enabled and disabled. No new plugin, probe function or console verb.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag). A read
carries what it judges: `judge` items (rule, case, item, value) and `gate` items (case, item, comparison, value) that a
case needs before it is judged (docs/cf16-preregistration.md).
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
PREREGISTRATION = "docs/cf16-preregistration.md"
PREREGISTRATION_SHA256 = "fb189af8af5792fe02b1d3911c94c9d7dca4ade36f5d8c8933640cac7c752758"
INPUTS_SHA256 = "7198933cb259632fc8f50f25d4fbd97f67fc53559a9f51e93a522e2dab82240c"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8
WAIT_PER_CALL = 2500
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_PICK = 2000       # C1's: `prid`, alone in its batch, then the wait
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_TOGGLE = 5000     # a console disable or enable, before the reads (3D loaded or unloaded)
WAIT_AFTER_SET = 5000        # a console setstage, before the reads (a start fills aliases; fragments run)
WAIT_IN_TRIGGER = 5000       # after `setpos` into a trigger, before the reads
WAIT_AT_END = 10000
CELL_HEALTH = 5000           # DM1's: the player's health raised before the moves (no god mode)
SENTINEL = -7                # C1's: the scratch global's value before each console read; left there, the line did not run
DIST_TOL = 1.5               # the console's distance (a whole-number global) against the Papyrus native's
DIST_STABLE = 2.0            # the two native distances around a console read
POS_TOL = 1.0                # a native distance between two placed statics against their record positions
Z_BELOW = 128.0              # the player inside a trigger: its position may lie this far under the box (standing)
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
PLAYER_REF = 0x14
RULES = dict(set_stage="quest_set_stage_v1", absent="quest_set_stage_absent_open_v1",
             highest="quest_current_stage_highest_v1", objectives="quest_objectives_v1",
             partial="quest_record_partial_previous_v1", location="world_location_change_event_v1",
             hide="vm_disable_hides_reference_v1", agree="xesp_child_flag_agrees_chain_v1",
             bit1="xesp_flag_bit1_not_presence_v1", trigger="world_trigger_enabled_v1",
             fn56="cond_fn_56_quest_running_v1", fn58="cond_fn_58_quest_stage_v1", fn59="cond_fn_59_stage_done_v1",
             fn1="cond_fn_1_distance_v1")
# Judged cases a rule needs to be confirmed, and disagreeing judged cases that refute it (fixed before the run). The
# absent-stage rule has its own criterion (docs/cf16-preregistration.md).
MIN = dict(set_stage=8, highest=2, objectives=2, partial=1, location=1, hide=4, agree=12, bit1=6, trigger=3, fn56=5,
           fn58=5, fn59=5, fn1=4)
REFUTE_AT = dict(set_stage=2, highest=2, objectives=2, partial=2, location=1, hide=2, agree=2, bit1=2, trigger=2,
                 fn56=2, fn58=2, fn59=2, fn1=2)
# The batch's other rules, dropped before the design, with the reason (no case the tools can judge).
DROPPED = dict(
    vm_lock_state_v1="no read of a lock's state on Windows: the console's get verbs print nothing readable there, "
                     "no read-only set shape takes a lock function, and no probe function reads IsLocked",
    walk_door_lock_record_closed_v1="the same: the rule is judged on a door's lock state, which nothing reads on "
                                    "Windows",
    vm_lock_state_event_v1="no running quest whose stage the lock change event sets is free of earlier inputs and of "
                           "stages that change the game; no placed reference sets a stage on its own lock change; "
                           "and with no lock read a console unlock that did nothing cannot be told from a missing event",
    pex_auto_state_inherited_v1="every running quest whose alias death counters inherit the waiting auto state is "
                                "named by an earlier input or needs main-story progress, and the kills it needs change "
                                "what other cases read")
FUNCTIONS = dict(fn56="getquestrunning", fn58="getstage", fn59="getstagedone", fn1="getdistance")
COND_ITEM = dict(fn56="running", fn58="stage", fn59="done", fn1="distance")
SAFE = ("open", "mark", "player", "refinfo", "globalvalue", "ask", "stage", "stagedone", "running",
        "objectivedisplayed", "objectivecompleted", "distance", "queststate")
ASKS = ("cell", "location")
TOGGLE = re.compile(r"([0-9a-f]{8})\.(disable|enable)")
SETSTAGE = re.compile(r"setstage ([0-9a-f]{8}) ([0-9]{1,9})")
MOVETO = re.compile(r"player\.moveto ([0-9a-f]{8})")
SETPOS = re.compile(r"player\.setpos ([xyz]) (-?[0-9]+\.[0-9]{2})")
PRID = re.compile(r"prid ([0-9a-f]{8})")
SET = re.compile(r"set ([a-z][a-z0-9_]{0,99}) to (?:(-?[0-9]+)|(player\.)?(getquestrunning|getstage|getdistance) "
                 r"([0-9a-f]{8})|getstagedone ([0-9a-f]{8}) ([0-9]{1,5}))")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = cf7_design.PROBE_CALL


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_PER_CALL, WAIT_AFTER_OPEN,
        WAIT_AFTER_PICK, WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_AFTER_TOGGLE, WAIT_AFTER_SET, WAIT_IN_TRIGGER,
        WAIT_AT_END], load_gate=LOAD_GATE, cell_health=CELL_HEALTH, sentinel=SENTINEL,
        tolerances=[DIST_TOL, DIST_STABLE, POS_TOL, Z_BELOW], rules=RULES, dropped=sorted(DROPPED), minimums=MIN,
        refute_at=REFUTE_AT,
        functions=FUNCTIONS, safe=SAFE, asks=ASKS,
        routes=["console setstage, disable, enable, moveto, setpos; probe QuestState, Stage, StageDone, Running, "
                "ObjectiveDisplayed, ObjectiveCompleted, RefInfo, Distance, Ask cell and location, Player",
                "console set GLOBAL to [player.]FUNCTION for functions 56, 58, 59 and 1, between two native reads"]),
        sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def form(inputs, plugin, ident):
    """The load-order form ID the console takes."""
    return f"{load_order_id(inputs, plugin, ident):08x}"


def rform(inputs, row):
    return form(inputs, row["plugin"], row["ref"] if "ref" in row else row["id"])


def distance(a, b):
    return math.dist(a, b)


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf16.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _row(r, what, quest=False):
    if not isinstance(r, dict) or not isinstance(r.get("role"), str) or not ROLE.fullmatch(r["role"]):
        raise ValueError(f"cf16.json: {what} needs a short role")
    if r.get("plugin") not in PLUGINS:
        raise ValueError(f"cf16.json: {r['role']}: an official plugin")
    _ident(r.get("id") if quest else r.get("ref"), r["role"])
    if not quest:
        p = r.get("pos")
        if not isinstance(p, list) or len(p) != 3 or not all(isinstance(x, (int, float)) for x in p):
            raise ValueError(f"cf16.json: {r['role']}: a position (x, y, z)")
    return r


def _stage(v, what):
    if type(v) is not int or not 0 <= v <= 65535:
        raise ValueError(f"cf16.json: {what}: a stage from 0 to 65535")
    return v


def _quest(q, what):
    _row(q, what, quest=True)
    if not isinstance(q.get("stages"), list) or not all(type(s) is int for s in q["stages"]):
        raise ValueError(f"cf16.json: {q['role']}: the record's stages")
    if not isinstance(q.get("startup"), list) or not set(q["startup"]) <= set(q["stages"]):
        raise ValueError(f"cf16.json: {q['role']}: start-up stages among its stages")
    if q.get("start_game") not in (0, 1):
        raise ValueError(f"cf16.json: {q['role']}: start-game enabled 0 or 1")
    return q


def _objectives(rows, what):
    if not isinstance(rows, list) or not rows or not all(
            isinstance(r, list) and len(r) == 3 and type(r[0]) is int and r[1] in (0, 1) and r[2] in (0, 1)
            for r in rows):
        raise ValueError(f"cf16.json: {what}: objectives as (index, displayed, completed)")
    return rows


def all_rows(inputs):
    i = inputs
    rows = [i["known"]["quest"], i["known"]["a"], i["known"]["b"]] + i["partial"] + i["dlc"]
    rows += i["xesp"]["parents"] + i["xesp"]["children"] + i["hide"] + i["quests"]
    rows += i["distance"]["refs"] + [i["distance"]["pick"]]
    f, d = i["far"], i["den"]
    rows += [f["target"], f["parent"], f["quest"]] + f["triggers"] + [t["quest"] for t in f["triggers"]]
    rows += [d["target"], d["hidden"]]
    return rows


def check_inputs(inputs):
    i = inputs
    order = i.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(n) is not int or not 0 <= n < 0xFE for p, n in order.items()):
        raise ValueError("cf16.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if not EDID.fullmatch(str(i.get("health", ""))) or i.get("health_av") != 0x2D4:
        raise ValueError("cf16.json: health names the health actor value for the console")
    s = i.get("scratch") or {}
    if s.get("plugin") != "Fallout4.esm" or not EDID.fullmatch(str(s.get("edid", ""))):
        raise ValueError("cf16.json: the scratch global (first master) and its editor ID")
    _ident(s.get("id"), "scratch global")
    if type((i.get("start") or {}).get("cell")) is not int:
        raise ValueError("cf16.json: the start cell's load-order form ID")
    k = i.get("known") or {}
    _quest(k.get("quest"), "known quest")
    _stage(k["quest"].get("stage"), "known quest")
    _row(k.get("a"), "known a"); _row(k.get("b"), "known b")
    for q in i.get("partial") or []:
        _quest(q, "partial")
        if q.get("start_game") != 1 or q.get("winner") not in PLUGINS or q["winner"] == q["plugin"]:
            raise ValueError(f"cf16.json: {q['role']}: an earlier occurrence start-game enabled, won by an add-on")
        _stage(q.get("stage"), q["role"])
    if len(i.get("partial") or []) < 2 or len(i.get("dlc") or []) < 2:
        raise ValueError("cf16.json: two partial winners and two add-on references")
    for r in i["dlc"]:
        _row(r, "add-on reference")
        if r["plugin"] == "Fallout4.esm":
            raise ValueError(f"cf16.json: {r['role']}: a reference of an add-on")
    x = i.get("xesp") or {}
    roles = set()
    for p in x.get("parents") or []:
        _row(p, "parent")
        if p.get("rule") not in ("agree", "bit1") or p.get("start") not in (0, 1):
            raise ValueError(f"cf16.json: {p['role']}: its rule and start state")
        roles.add(p["role"])
    for c in x.get("children") or []:
        _row(c, "child")
        if c.get("parent") not in roles or c.get("rule") not in ("agree", "bit1") or type(c.get("bits")) is not int \
                or c.get("own") not in (0, 1) or not c.get("persistent"):
            raise ValueError(f"cf16.json: {c['role']}: a persistent child of a listed parent with its flags")
        p = next(p for p in x["parents"] if p["role"] == c["parent"])
        if c["start"] != p["start"] ^ (c["bits"] & 1):
            raise ValueError(f"cf16.json: {c['role']}: its start state is its parent's through bit 0")
        if c["rule"] == "agree" and not (c["own"] == 1 and c["start"] == 1 and c["bits"] & 1 == 0):
            raise ValueError(f"cf16.json: {c['role']}: own flag set and its chain starting it disabled")
    if not any(c["rule"] == "bit1" and c["bits"] & 2 for c in x.get("children") or []):
        raise ValueError("cf16.json: a child with bit 1 of its enable parent flags")
    for h in i.get("hide") or []:
        _row(h, "hidden static")
    if len(i.get("hide") or []) < 2:
        raise ValueError("cf16.json: two statics to hide")
    kinds = {}
    for q in i.get("quests") or []:
        _quest(q, "quest")
        kinds.setdefault(q.get("kind"), []).append(q)
        if q["kind"] == "highest":
            if not (q["start_game"] and q["low"] < q["high"] and {q["low"], q["high"]} <= set(q["stages"])):
                raise ValueError(f"cf16.json: {q['role']}: a running quest's two stages, low below high")
        elif q["kind"] == "start":
            if q["start_game"] or q["stage"] not in q["stages"] or any(s > q["stage"] for s in q["startup"]):
                raise ValueError(f"cf16.json: {q['role']}: a stopped quest's stage at or above its start-up stages")
            if "objectives" in q:
                _objectives(q["objectives"]["before"], q["role"]); _objectives(q["objectives"]["after"], q["role"])
        elif q["kind"] == "absent":
            if q["stage"] in q["stages"]:
                raise ValueError(f"cf16.json: {q['role']}: a stage the record does not hold")
        elif q["kind"] == "objectives":
            _objectives(q["before"], q["role"])
            for st in q["sets"]:
                _stage(st["stage"], q["role"]); _objectives(st["after"], q["role"])
            if q["unset"] not in q["stages"] or q["unset"] in [st["stage"] for st in q["sets"]]:
                raise ValueError(f"cf16.json: {q['role']}: a held stage it does not set")
        else:
            raise ValueError(f"cf16.json: {q['role']}: kind highest, start, absent or objectives")
    if [len(kinds.get(k, [])) >= n for k, n in (("highest", 2), ("start", 3), ("absent", 3), ("objectives", 1))] \
            != [True] * 4:
        raise ValueError("cf16.json: at least two highest, three start, three absent and one objectives quest")
    dd = i.get("distance") or {}
    for r in dd.get("refs") or []:
        _row(r, "distance reference")
    _row(dd.get("pick"), "pick")
    if len(dd.get("refs") or []) < 3:
        raise ValueError("cf16.json: three references for distances")
    f = i.get("far") or {}
    _row(f.get("target"), "move target"); _row(f.get("parent"), "trigger parent")
    _quest(f.get("quest"), "location quest")
    for t in f.get("triggers") or []:
        _row(t, "trigger")
        h = t.get("half")
        if not isinstance(h, list) or len(h) != 3 or not all(isinstance(v, (int, float)) and v > 0 for v in h):
            raise ValueError(f"cf16.json: {t['role']}: the box's half extents")
        _quest(t.get("quest"), "trigger quest")
        if t["quest"]["start_game"] or t["quest"]["stage"] not in t["quest"]["stages"]:
            raise ValueError(f"cf16.json: {t['role']}: a stopped quest and a stage it holds")
    if len(f.get("triggers") or []) != 3 or f.get("inside") != [t["role"] for t in f["triggers"][:2]]:
        raise ValueError("cf16.json: three triggers, the player inside the first two in turn")
    d = i.get("den") or {}
    _row(d.get("target"), "move target"); _row(d.get("hidden"), "hidden object")
    for place in (f, d):
        if not (isinstance(place.get("cell"), list) and isinstance(place.get("location"), list)):
            raise ValueError("cf16.json: a place's cell and location")
    roles = [r["role"] for r in all_rows(i)]
    if len(set(roles)) != len(roles):
        raise ValueError("cf16.json: roles are distinct over the whole input")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def __init__(self, inputs, log):
        super().__init__(inputs, log)
        self.scratch = inputs["scratch"]

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def form(self, row):
        return rform(self.inputs, row)

    def qs(self, q, stage, **meaning):
        return self.read("QuestState", [q["plugin"], q["id"], stage], question="qs", quest=q["role"], stage=stage,
                         **meaning)

    def ref(self, row, **meaning):
        return self.read("RefInfo", [row["plugin"], row["ref"]], question="ref", subject=row["role"],
                         expect_ref=load_order_id(self.inputs, row["plugin"], row["ref"]), **meaning)

    def ask(self, what, plugin, ident, **meaning):
        return self.read("Ask", ["player", plugin, 0, what, ident], question="ask", what=what,
                         expect=load_order_id(self.inputs, plugin, ident), **meaning)

    def objective(self, q, index, kind, **meaning):
        f = "ObjectiveDisplayed" if kind == "displayed" else "ObjectiveCompleted"
        return self.read(f, [q["plugin"], q["id"], index], question="obj", quest=q["role"], index=index, kind=kind,
                         **meaning)

    def dist(self, a, b, **meaning):
        args = []
        for r in (a, b):
            args += ["player", 0] if r == "player" else [r["plugin"], r["ref"]]
        return self.read("Distance", args, question="dist", a=a if a == "player" else a["role"],
                         b=b if b == "player" else b["role"], **meaning)

    def where(self, phase, gate=None):
        self.read("Player", [], question="where", phase=phase, gate=gate or [])
        self.read("RefInfo", ["Fallout4.esm", PLAYER_REF], question="pref", phase=phase,
                  expect_ref=PLAYER_REF)

    def cond(self, rule, case, subject, parameter, expect=None, stage=None, pair=None):
        """C1's console route, one read a batch: the scratch global set to the sentinel, then to the function's
        value on the player (`player.`), on the console's pick or on none (no prefix); the probe reads the global."""
        self.flush()
        prefix = "player." if subject == "player" else ""
        g = self.scratch["edid"]
        line = f"{FUNCTIONS[rule]} {parameter}" + (f" {stage}" if stage is not None else "")
        self.text += [f"set {g} to {SENTINEL}", f"set {g} to {prefix}{line}"]
        self.call("GlobalValue", [self.scratch["plugin"], self.scratch["id"]], question="cond", rule=rule, case=case,
                  subject=subject, expect=expect, pair=pair)
        self.flush()


def J(rule, case, item, value):
    return dict(rule=rule, case=case, item=item, value=value)


def G(case, item, value, op="eq"):
    return dict(case=case, item=item, op=op, value=value)


def _quests(i, kind):
    return [q for q in i["quests"] if q["kind"] == kind]


def phase_start(b):
    i = b.inputs
    k = i["known"]
    b.where("start", gate=[])
    kq = k["quest"]
    b.read("Running", [kq["plugin"], kq["id"]], question="known", quest=kq["role"], item="running")
    b.read("Stage", [kq["plugin"], kq["id"]], question="known", quest=kq["role"], item="stage")
    b.read("StageDone", [kq["plugin"], kq["id"], kq["stage"]], question="known", quest=kq["role"], item="done")
    b.qs(kq, kq["stage"], known=True)
    b.dist(k["a"], k["b"], known=True, offline=round(distance(k["a"]["pos"], k["b"]["pos"]), 4))
    b.flush()


def phase_partial(b):
    i = b.inputs
    for r in i["dlc"]:
        b.ref(r, gate=[G("partial:" + q["role"], "form", load_order_id(i, r["plugin"], r["ref"])) for q in i["partial"]])
    for q in i["partial"]:
        b.read("Running", [q["plugin"], q["id"]], question="running", quest=q["role"],
               judge=[J("partial", "partial:" + q["role"], "running", 1)])
        b.qs(q, q["stage"], pair="56" + q["role"], side="before", judge=[J("partial", "partial:" + q["role"], "running", 1)])
    b.flush()
    for n, q in enumerate(i["partial"]):
        b.cond("fn56", "fn56:" + q["role"], "player" if n % 2 else None, rform(i, q), expect=1, pair="56" + q["role"])
    for q in i["partial"]:
        b.qs(q, q["stage"], pair="56" + q["role"], side="after")
    b.flush()


def _xesp_read(b, state):
    """Every parent and child read; a child's case is gated on its parent's read in the same state."""
    i, x = b.inputs, b.inputs["xesp"]
    for p in x["parents"]:
        p_state = p["start"] if state == "start" else (1 - p["start"] if state == "flip" else p["start"])
        kids = [c for c in x["children"] if c["parent"] == p["role"]]
        b.ref(p, phase="xesp-" + state, gate=[G(f"{c['rule']}:{c['role']}:{state}", "disabled", p_state) for c in kids])
        for c in kids:
            want = p_state ^ (c["bits"] & 1)
            b.ref(c, phase="xesp-" + state, judge=[J(c["rule"], f"{c['rule']}:{c['role']}:{state}", "disabled", want)])
    b.flush()


def phase_xesp(b):
    i, x = b.inputs, b.inputs["xesp"]
    _xesp_read(b, "start")
    flip = [f"{rform(i, p)}.{'enable' if p['start'] else 'disable'}" for p in x["parents"]]
    back = [f"{rform(i, p)}.{'disable' if p['start'] else 'enable'}" for p in x["parents"]]
    b.console(*flip, wait=WAIT_AFTER_TOGGLE)
    _xesp_read(b, "flip")
    b.console(*back, wait=WAIT_AFTER_TOGGLE)
    _xesp_read(b, "back")


def phase_hide(b):
    i = b.inputs
    for h in i["hide"]:
        b.ref(h, phase="hide-start", gate=[G(f"hide:{h['role']}:{s}", it, v) for s in ("disable", "enable")
                                           for it, v in (("disabled", 0), ("loaded", 1))])
    b.flush()
    for state, want in (("disable", (1, 0)), ("enable", (0, 1))):
        b.console(*[f"{rform(i, h)}.{state}" for h in i["hide"]], wait=WAIT_AFTER_TOGGLE)
        for h in i["hide"]:
            c = f"hide:{h['role']}:{state}"
            b.ref(h, phase="hide-" + state, judge=[J("hide", c, "disabled", want[0]), J("hide", c, "loaded", want[1])])
        b.flush()


def _set_stage_case(q, n):
    return f"set_stage:{q['role']}:{n}"


def _quest_gates(q):
    """The before reads' gates of a quest's cases: (stage, [gate items])."""
    out = []
    if q["kind"] == "highest":
        cases = ["highest:" + q["role"], _set_stage_case(q, q["high"]), _set_stage_case(q, q["low"])]
        out.append((q["high"], [G(c, "running", 1) for c in cases] + [G(c, "done", 0) for c in cases]
                    + [G(c, "stage", q["low"], "lt") for c in cases]))
        out.append((q["low"], [G(c, "done", 0) for c in cases]))
    elif q["kind"] == "start":
        cases = [_set_stage_case(q, q["stage"])] + (["objectives:" + q["role"]] if "objectives" in q else [])
        out.append((q["stage"], [G(c, "running", 0) for c in cases] + [G(c, "done", 0) for c in cases]))
    elif q["kind"] == "objectives":
        cases = [_set_stage_case(q, s["stage"]) for s in q["sets"]] + \
                [f"objectives:{q['role']}:{s['stage']}" for s in q["sets"]]
        for s in q["sets"]:
            out.append((s["stage"], [G(c, "running", 1) for c in cases] + [G(c, "done", 0) for c in cases]))
    return out


def _before(b, q):
    if q["kind"] == "absent":
        b.qs(q, q["stage"], phase="before", absent="absent:" + q["role"], side="before")
        return
    for stage, gates in _quest_gates(q):
        b.qs(q, stage, phase="before", gate=gates)
    obj = q.get("objectives", {}).get("before") if q["kind"] == "start" else q.get("before")
    if obj:
        cases = (["objectives:" + q["role"]] if q["kind"] == "start" else
                 [f"objectives:{q['role']}:{s['stage']}" for s in q["sets"]])
        for index, disp, comp in obj:
            b.objective(q, index, "displayed", phase="before", gate=[G(c, "value", disp) for c in cases])
            b.objective(q, index, "completed", phase="before", gate=[G(c, "value", comp) for c in cases])


def _cond_quest(b, rule, q, case, subject, expect, stage=None):
    """A console read of function 56, 58 or 59 between two QuestState reads of the same quest (and stage)."""
    i = b.inputs
    st = stage if stage is not None else (q.get("stage") if isinstance(q.get("stage"), int) else q["stages"][0])
    b.qs(q, st, pair=case, side="before")
    b.flush()
    b.cond(rule, case, subject, rform(i, q), expect=expect, stage=stage, pair=case)
    b.qs(q, st, pair=case, side="after")
    b.flush()


def phase_quests(b):
    i = b.inputs
    H, S, A, O = (_quests(i, k) for k in ("highest", "start", "absent", "objectives"))
    for q in H + S + A + O:
        _before(b, q)
    b.flush()
    # the functions before any set: a stopped quest (56, 58, 59) and an absent-stage quest
    s0, a1 = S[0], A[1]
    _cond_quest(b, "fn56", s0, "fn56:" + s0["role"] + ":before", None, 0)
    _cond_quest(b, "fn58", s0, "fn58:" + s0["role"] + ":before", None, 0)
    _cond_quest(b, "fn59", s0, "fn59:" + s0["role"] + ":before", None, 0, stage=s0["stage"])
    _cond_quest(b, "fn56", a1, "fn56:" + a1["role"] + ":before", "player", a1["start_game"])
    # first sets: the highest quests' high stages, the stopped quests' stages, the objectives quest's first stage,
    # the absent stages
    first = [f"setstage {rform(i, q)} {q['high']}" for q in H] + [f"setstage {rform(i, q)} {q['stage']}" for q in S]
    first += [f"setstage {rform(i, q)} {q['sets'][0]['stage']}" for q in O]
    first += [f"setstage {rform(i, q)} {q['stage']}" for q in A]
    b.console(*first, wait=WAIT_AFTER_SET)
    for q in H:
        c = _set_stage_case(q, q["high"])
        b.qs(q, q["high"], phase="first", judge=[J("set_stage", c, "running", 1), J("set_stage", c, "stage", q["high"]),
                                                  J("set_stage", c, "done", 1)])
    for q in S:
        c = _set_stage_case(q, q["stage"])
        b.qs(q, q["stage"], phase="first", judge=[J("set_stage", c, "running", 1), J("set_stage", c, "stage", q["stage"]),
                                                   J("set_stage", c, "done", 1)])
        for s in q["startup"]:
            if s != q["stage"]:
                b.qs(q, s, phase="first", judge=[J("set_stage", c, "done", 1)])
        for index, disp, comp in q.get("objectives", {}).get("after", []):
            oc = "objectives:" + q["role"]
            b.objective(q, index, "displayed", phase="first", judge=[J("objectives", oc, "value", disp)])
            b.objective(q, index, "completed", phase="first", judge=[J("objectives", oc, "value", comp)])
    for q in O:
        _objective_reads(b, q, q["sets"][0], "first")
    for q in A:
        b.qs(q, q["stage"], phase="first", absent="absent:" + q["role"], side="after")
    b.flush()
    # second sets: the highest quests' low stages, the objectives quest's second stage
    second = [f"setstage {rform(i, q)} {q['low']}" for q in H] + [f"setstage {rform(i, q)} {q['sets'][1]['stage']}"
                                                                   for q in O]
    b.console(*second, wait=WAIT_AFTER_SET)
    for q in H:
        c = _set_stage_case(q, q["low"])
        b.qs(q, q["low"], phase="second", judge=[J("set_stage", c, "running", 1), J("set_stage", c, "done", 1),
                                                  J("highest", "highest:" + q["role"], "stage", q["high"])])
    for q in O:
        _objective_reads(b, q, q["sets"][1], "second")
    b.flush()
    # the functions after the sets
    _cond_quest(b, "fn56", s0, "fn56:" + s0["role"] + ":after", "player", 1)
    _cond_quest(b, "fn58", s0, "fn58:" + s0["role"] + ":after", "player", s0["stage"])
    _cond_quest(b, "fn59", s0, "fn59:" + s0["role"] + ":after", None, 1, stage=s0["stage"])
    if s0["startup"] and s0["startup"][0] != s0["stage"]:
        _cond_quest(b, "fn59", s0, "fn59:" + s0["role"] + ":startup", None, 1, stage=s0["startup"][0])
    for n, q in enumerate(H):
        _cond_quest(b, "fn58", q, "fn58:" + q["role"], "player" if n % 2 else None, q["high"])
        _cond_quest(b, "fn59", q, "fn59:" + q["role"], None, 1, stage=q["low"])
    _cond_quest(b, "fn56", H[0], "fn56:" + H[0]["role"], "player", 1)
    for q in O:
        _cond_quest(b, "fn56", q, "fn56:" + q["role"], None, 1)
        _cond_quest(b, "fn58", q, "fn58:" + q["role"], "player", q["sets"][-1]["stage"])
        _cond_quest(b, "fn59", q, "fn59:" + q["role"], None, 1, stage=q["sets"][0]["stage"])
        _cond_quest(b, "fn59", q, "fn59:" + q["role"] + ":unset", None, 0, stage=q["unset"])
    _cond_quest(b, "fn56", A[0], "fn56:" + A[0]["role"], None, None)


def _objective_reads(b, q, s, phase):
    c = _set_stage_case(q, s["stage"])
    oc = f"objectives:{q['role']}:{s['stage']}"
    b.qs(q, s["stage"], phase=phase, judge=[J("set_stage", c, "running", 1), J("set_stage", c, "stage", s["stage"]),
                                            J("set_stage", c, "done", 1)])
    for index, disp, comp in s["after"]:
        b.objective(q, index, "displayed", phase=phase, judge=[J("objectives", oc, "value", disp)])
        b.objective(q, index, "completed", phase=phase, judge=[J("objectives", oc, "value", comp)])


def phase_distance(b):
    i = b.inputs
    dd = i["distance"]
    refs = {r["role"]: r for r in dd["refs"]}
    for r in dd["refs"]:
        b.dist("player", r, pair="fn1:" + r["role"], side="before")
    b.flush()
    for r in dd["refs"]:
        b.cond("fn1", "fn1:" + r["role"], "player", rform(i, r), pair="fn1:" + r["role"])
    for r in dd["refs"]:
        b.dist("player", r, pair="fn1:" + r["role"], side="after")
    b.flush()
    a = dd["pick"]
    targets = [refs[t] if t != "player" else "player" for t in dd["pick_to"]]
    for t in targets:
        tr = t if t == "player" else t["role"]
        off = None if t == "player" else round(distance(a["pos"], t["pos"]), 4)
        b.dist(a, t, pair=f"fn1:{a['role']}-{tr}", side="before", offline=off)
    pq = [q for q in i["quests"] if q["role"] in dd.get("pick_quests", [])]
    for q in pq:
        b.qs(q, q["high"], pair=f"fn56:{q['role']}:picked", side="before")
        b.qs(q, q["high"], pair=f"fn58:{q['role']}:picked", side="before")
    b.console(f"prid {rform(i, a)}", wait=WAIT_AFTER_PICK)
    for t in targets:
        tr = t if t == "player" else t["role"]
        p = form(i, "Fallout4.esm", PLAYER_REF) if t == "player" else rform(i, t)
        b.cond("fn1", f"fn1:{a['role']}-{tr}", "selected", p, pair=f"fn1:{a['role']}-{tr}")
    for q in pq:
        b.cond("fn56", f"fn56:{q['role']}:picked", "selected", rform(i, q), expect=1, pair=f"fn56:{q['role']}:picked")
        b.cond("fn58", f"fn58:{q['role']}:picked", "selected", rform(i, q), expect=q["high"],
               pair=f"fn58:{q['role']}:picked")
    for t in targets:
        tr = t if t == "player" else t["role"]
        b.dist(a, t, pair=f"fn1:{a['role']}-{tr}", side="after")
    for q in pq:
        b.qs(q, q["high"], pair=f"fn56:{q['role']}:picked", side="after")
        b.qs(q, q["high"], pair=f"fn58:{q['role']}:picked", side="after")
    b.flush()


def _move(b, target, phase):
    i = b.inputs
    h = i["health"]
    b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000", f"player.moveto {rform(i, target)}",
              wait=WAIT_AFTER_LOAD)
    b.text.append(f"snapshot load-{phase}")


def _setpos(t):
    x, y, z = t["pos"]
    return [f"player.setpos x {x:.2f}", f"player.setpos y {y:.2f}", f"player.setpos z {z:.2f}"]


def phase_far(b):
    i, f = b.inputs, b.inputs["far"]
    T = {t["role"]: t for t in f["triggers"]}
    t0, t1 = (T[r] for r in f["inside"])
    t2 = next(t for t in f["triggers"] if t["role"] not in f["inside"])
    fq = f["quest"]
    leave = "location:" + fq["role"]
    trig_cases = [f"trigger:{t0['role']}:held", f"trigger:{t0['role']}:enter", f"trigger:{t1['role']}:outside",
                  f"trigger:{t2['role']}:outside", f"trigger:{t1['role']}:held", f"trigger:{t1['role']}:enter",
                  f"trigger:{t2['role']}:outside2"]
    _move(b, f["target"], "far")
    b.where("far")
    b.ask("cell", f["cell"][0], f["cell"][1], phase="far", gate=[G(c, "in", 1) for c in trig_cases])
    b.ask("location", f["location"][0], f["location"][1], phase="far", gate=[G(leave, "loc", "expect")])
    b.ref(f["parent"], phase="far", gate=[G(c, "disabled", 1) for c in trig_cases])
    for t in f["triggers"]:
        b.ref(t, phase="far")
        b.qs(t["quest"], t["quest"]["stage"], phase="far",
             gate=[G(c, it, 0) for c in trig_cases + [_set_stage_case(t["quest"], t["quest"]["stage"])]
                   if c.startswith(f"trigger:{t['role']}:") or c.startswith("set_stage:" + t["quest"]["role"])
                   for it in ("running", "done")])
    b.qs(fq, fq["prereq"], phase="far", gate=[G(leave, "running", 1), G(leave, "done", 1)])
    b.qs(fq, fq["stage"], phase="far", gate=[G(leave, "done", 0)])
    b.flush()
    # the player inside the first trigger, still disabled
    b.console(*_setpos(t0), wait=WAIT_IN_TRIGGER)
    b.read("Player", [], question="where", phase="in-" + t0["role"],
           gate=[G(f"trigger:{t0['role']}:{s}", "inside", t0["role"], "inside") for s in ("held", "enter")])
    b.qs(t0["quest"], t0["quest"]["stage"], phase="held-" + t0["role"],
         judge=[J("trigger", f"trigger:{t0['role']}:held", it, 0) for it in ("running", "done")])
    b.flush()
    # the parent enabled with the player inside
    b.console(f"{rform(i, f['parent'])}.enable", wait=WAIT_AFTER_TOGGLE)
    b.ref(f["parent"], phase="enable1", gate=[G(c, "disabled", 0) for c in (f"trigger:{t0['role']}:enter",
                                                                             f"trigger:{t1['role']}:outside",
                                                                             f"trigger:{t2['role']}:outside")])
    b.read("Player", [], question="where", phase="enable1",
           gate=[G(f"trigger:{t0['role']}:enter", "inside", t0["role"], "inside"),
                 G(f"trigger:{t1['role']}:outside", "outside", t1["role"], "outside"),
                 G(f"trigger:{t2['role']}:outside", "outside", t2["role"], "outside")])
    b.qs(t0["quest"], t0["quest"]["stage"], phase="enable1", judge=[J("trigger", f"trigger:{t0['role']}:enter", "done", 1)])
    for t, c in ((t1, "outside"), (t2, "outside")):
        b.qs(t["quest"], t["quest"]["stage"], phase="enable1", judge=[J("trigger", f"trigger:{t['role']}:{c}", "done", 0)])
    b.flush()
    # disabled again, the player inside the second trigger, then the parent enabled
    b.console(f"{rform(i, f['parent'])}.disable", wait=WAIT_AFTER_TOGGLE)
    b.console(*_setpos(t1), wait=WAIT_IN_TRIGGER)
    b.ref(f["parent"], phase="disable2", gate=[G(f"trigger:{t1['role']}:held", "disabled", 1)])
    b.read("Player", [], question="where", phase="in-" + t1["role"],
           gate=[G(f"trigger:{t1['role']}:{s}", "inside", t1["role"], "inside") for s in ("held", "enter")])
    b.qs(t1["quest"], t1["quest"]["stage"], phase="held-" + t1["role"],
         judge=[J("trigger", f"trigger:{t1['role']}:held", it, 0) for it in ("running", "done")])
    b.flush()
    b.console(f"{rform(i, f['parent'])}.enable", wait=WAIT_AFTER_TOGGLE)
    b.ref(f["parent"], phase="enable2", gate=[G(f"trigger:{t1['role']}:enter", "disabled", 0),
                                              G(f"trigger:{t2['role']}:outside2", "disabled", 0)])
    b.read("Player", [], question="where", phase="enable2",
           gate=[G(f"trigger:{t1['role']}:enter", "inside", t1["role"], "inside"),
                 G(f"trigger:{t2['role']}:outside2", "outside", t2["role"], "outside")])
    b.qs(t1["quest"], t1["quest"]["stage"], phase="enable2", judge=[J("trigger", f"trigger:{t1['role']}:enter", "done", 1)])
    b.qs(t2["quest"], t2["quest"]["stage"], phase="enable2",
         judge=[J("trigger", f"trigger:{t2['role']}:outside2", "done", 0)],
         gate=[G(_set_stage_case(t2["quest"], t2["quest"]["stage"]), it, 0) for it in ("running", "done")])
    b.flush()
    # the control: the third trigger's quest set by the console (its quest can start)
    q2 = t2["quest"]
    c = _set_stage_case(q2, q2["stage"])
    b.console(f"setstage {rform(i, q2)} {q2['stage']}", wait=WAIT_AFTER_SET)
    b.qs(q2, q2["stage"], phase="control", judge=[J("set_stage", c, "running", 1), J("set_stage", c, "stage", q2["stage"]),
                                                   J("set_stage", c, "done", 1)])
    b.qs(fq, fq["stage"], phase="far-end", gate=[G(leave, "done", 0)])
    b.flush()


def phase_den(b):
    i, d, f = b.inputs, b.inputs["den"], b.inputs["far"]
    fq = f["quest"]
    leave = "location:" + fq["role"]
    hcases = [f"hide:{d['hidden']['role']}:{s}" for s in ("enable", "disable")]
    _move(b, d["target"], "den")
    b.where("den")
    b.ask("cell", d["cell"][0], d["cell"][1], phase="den", gate=[G(c, "in", 1) for c in hcases + [leave]])
    b.ask("location", d["location"][0], d["location"][1], phase="den", gate=[G(leave, "loc", "expect")])
    b.qs(fq, fq["stage"], phase="den", judge=[J("location", leave, "done", 1)])
    b.qs(fq, fq["prereq"], phase="den", judge=[J("location", leave, "running", 1)])
    h = d["hidden"]
    b.ref(h, phase="den", gate=[G(c, "disabled", 1) for c in hcases])
    b.flush()
    for state, want in (("enable", (0, 1)), ("disable", (1, 0))):
        b.console(f"{rform(i, h)}.{state}", wait=WAIT_AFTER_TOGGLE)
        c = f"hide:{h['role']}:{state}"
        b.ref(h, phase="den-" + state, judge=[J("hide", c, "disabled", want[0]), J("hide", c, "loaded", want[1])])
        b.flush()
    tgt = d["target"]
    b.dist("player", tgt, pair="fn1:" + tgt["role"], side="before")
    b.flush()
    b.cond("fn1", "fn1:" + tgt["role"], "player", rform(i, tgt), pair="fn1:" + tgt["role"])
    b.dist("player", tgt, pair="fn1:" + tgt["role"], side="after")
    b.flush()


def part_a(b):
    phase_start(b)
    phase_partial(b)
    phase_xesp(b)
    phase_hide(b)
    phase_quests(b)
    phase_distance(b)
    phase_far(b)
    phase_den(b)


def allowed_commands(inputs):
    """Every console line the design may send other than the probe's calls and the scratch global's sets."""
    i = inputs
    h = i["health"].casefold()
    out = {"ospsnap", "qqq", f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    x = i["xesp"]
    out |= {f"{rform(i, p)}.{s}" for p in x["parents"] for s in ("enable", "disable")}
    out |= {f"{rform(i, r)}.{s}" for r in i["hide"] + [i["den"]["hidden"], i["far"]["parent"]] for s in ("enable", "disable")}
    for q in i["quests"]:
        stages = {"highest": lambda q: [q["high"], q["low"]], "start": lambda q: [q["stage"]],
                  "absent": lambda q: [q["stage"]], "objectives": lambda q: [s["stage"] for s in q["sets"]]}[q["kind"]](q)
        out |= {f"setstage {rform(i, q)} {s}" for s in stages}
    t2 = [t for t in i["far"]["triggers"] if t["role"] not in i["far"]["inside"]][0]["quest"]
    out.add(f"setstage {rform(i, t2)} {t2['stage']}")
    out |= {f"player.moveto {rform(i, p['target'])}" for p in (i["far"], i["den"])}
    out |= {c.casefold() for t in i["far"]["triggers"] if t["role"] in i["far"]["inside"] for c in _setpos(t)}
    out.add(f"prid {rform(i, i['distance']['pick'])}")
    return out


def allowed_sets(inputs):
    """(prefix, function) -> the parameters the console's `set` may evaluate (stage-done: (quest, stage) pairs)."""
    i = inputs
    quests = {rform(i, q) for q in i["quests"] + i["partial"]}
    refs = {rform(i, r) for r in i["distance"]["refs"] + [i["den"]["target"]]} | {form(i, "Fallout4.esm", PLAYER_REF)}
    stages = {(rform(i, q), str(s)) for q in i["quests"] for s in q["stages"] + [q.get("stage", 0)] if isinstance(s, int)}
    return {("player.", "getquestrunning"): quests, ("", "getquestrunning"): quests,
            ("player.", "getstage"): quests, ("", "getstage"): quests,
            ("player.", "getdistance"): refs, ("", "getdistance"): refs, ("", "getstagedone"): stages}


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, a probe call on the safe list (Ask only for the player's cell and
    location), the player's health raised and restored (DM1's), a listed reference disabled or enabled, a listed quest
    set to a listed stage, the player moved to a listed place or placed inside a listed trigger, `prid` of the listed
    reference, or the scratch global set to the sentinel or to one listed condition function of a listed parameter.
    Nothing saves, fires, equips, places or harms an actor, starts a quest by name or changes a global but the
    scratch one."""
    i = inputs or {}
    allowed = allowed_commands(i) if i else {"ospsnap", "qqq"}
    sets = allowed_sets(i) if i else {}
    scratch = str((i.get("scratch") or {}).get("edid", "")).casefold()
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = SET.fullmatch(low)
            if m:
                g, number, prefix, function, parameter, sq, ss = m.groups()
                if g != scratch:
                    out.append(f"step {n}: set of a global other than the scratch global")
                elif number is not None:
                    if int(number) != SENTINEL:
                        out.append(f"step {n}: the scratch global set to a number other than the sentinel")
                elif sq is not None:
                    if (sq, ss) not in sets.get(("", "getstagedone"), set()):
                        out.append(f"step {n}: a stage-done read of a quest or stage the input does not list")
                elif parameter not in sets.get((prefix or "", function), set()):
                    out.append(f"step {n}: a condition function or parameter the input does not list")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "ask" and not re.fullmatch(r' "player" "[a-z0-9_.]+" 0 "(?:%s)" [0-9]+' % "|".join(ASKS),
                                                          m.group(2)):
                out.append(f"step {n}: Ask other than a read of the player's cell or location")
    return out


def steps(part, inputs, log):
    """(steps, reads) of the part; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF16 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    part_a(b)
    b.where("end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF16 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, cases per rule, batches, the waits' minutes, the run's
    expected seconds = waits + batches x the per-batch console cost + the launch, and the time limits: budget =
    expected minutes + 4, timeout = 60 x (budget + 4) seconds."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        expected = wait_seconds(st) + batch_cost * batches + launch
        cases = {}
        for r in reads:
            for j in r.get("judge", []):
                cases.setdefault(j["rule"], set()).add(j["case"])
            if r.get("question") == "cond":
                cases.setdefault(r["rule"], set()).add(r["case"])
            if r.get("absent") and r.get("side") == "after":
                cases.setdefault("absent", set()).add(r["absent"])
        minutes = math.ceil(expected / 60)
        out[p] = dict(reads=len(reads), cases={k: len(v) for k, v in sorted(cases.items())}, batches=batches,
                      wait_minutes=math.ceil(wait_seconds(st) / 60), expected_seconds=math.ceil(expected),
                      expected_minutes=minutes, budget_minutes=minutes + 4, timeout_seconds=60 * (minutes + 8))
    return out
