# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF19 (docs/cf19.md): confirmation batch 19. Trigger boxes read by where the player stands, stages the records do not
hold set by the console and by a script's call, the location change event delivered to quests and quest aliases on
the moves, children whose own flag agrees with their enable chain, and reference aliases filled from a location's
special references (the added list ACSR, and the one-row fill by start state and flag 0x80). The predictions and
criteria are fixed in docs/cf19-preregistration.md, whose SHA-256 is pinned here (PREREGISTRATION_SHA256) with the
private input's (INPUTS_SHA256); the harness refuses to prepare a CF19 plan when either differs. Records, places and
points come from a private input under build/ (`cf19.json`), never from this file.

One part, one launch (A), from the level-1 save, never saved. At the save's place: the known case (revision 2's
QuestState against revision 1's reads, an early check: the run stops when that block is not answered); the alias reads
(three start-safe quests started by the probe first); stages the records do not hold, half by the console's
`setstage`, half by the probe's StageSet (the script's SetStage with its return value); the receivers' prerequisite
stages set by the console; enable parents enabled and disabled again with their children read. Then moves by the
console (120 seconds, then the plugin's snapshot; the first followed by an early check that the player moved) to
places with trigger boxes, where the player is placed by `setpos` at points that tell the engine's box from the
unturned box and from the opposite turn, and to places whose locations the receivers name. No new plugin,
probe function or console verb.

Version 2 (after version 1's run, which the player's death by radiation ended at the third move): the add-on place
moved last among the places read and followed by a fifth move out of it (the receivers that leave its location fire
there); the player's health raised to CELL_HEALTH before each move and read with the radiation at every place; an early
check after each move's first block (the run stops when the player's position is not answered: a reloaded save loses
the probe's log); the second box's points at heights the player stands at; stopped quests with a story manager event
in their record and without one under both routes (docs/cf19-preregistration.md, version 2).

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag). A read
carries what it judges: `judge` items (rule, case, item, value) and `gate` items (case, item, comparison, value) that a
case needs before it is judged (docs/cf19-preregistration.md).
"""
import hashlib
import json
import math
import re

import cf7_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 2
PARTS = ("A",)
PREREGISTRATION = "docs/cf19-preregistration.md"
PREREGISTRATION_SHA256 = "d4db00e4b969742cceda8a2c0bd711164dda4a241c57bbf658c23d81ca00abfd"
INPUTS_SHA256 = "8581d5b2d648f0740688b2b456339fecabe35c830380e7eea942cab70b9e7316"
PLUGINS = cf7_design.PLUGINS
BLOCK = 8
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 120000     # CF9 version 2's: a load took about 90 s on the Windows bench (confirm-8)
LOAD_GATE = "snapshot"       # CF9 version 2's: after the wait, the plugin's snapshot, confirmed with retries
WAIT_AFTER_CONSOLE = 3000
WAIT_AFTER_TOGGLE = 5000     # CF16's: a console disable or enable, before the reads
WAIT_AFTER_SET = 5000        # CF16's: a stage set, before the reads (a start fills aliases; fragments run)
WAIT_AFTER_START = 5000      # a quest started by the probe, before its aliases are read
WAIT_AT_POINT = 5000         # CF16's: after `setpos`, before the reads
WAIT_AT_END = 10000
EARLY_TIMEOUT_MS = 60000     # CF17's: how long an early check waits for the probe's lines
MOVED_MIN = 1000.0           # the first move's early check: the player's read at least this far from the start's
CELL_HEALTH = 100000         # the player's health raised before the moves (no god mode); version 1's 5000 died of
                             # radiation after about six minutes at and after the add-on place
MOVES = 5                    # version 2: four places and one move out of the last
RADS_AV = 0x2E1              # read with the health at every place (reported)
POS_TOL = 16.0               # the player's read xy against the point the design placed it at (setpos is exact)
CAPSULE = 48.0               # assumed bound of the player's horizontal reach about its read position (judged margins)
BATCH_COST_S = 8             # the console's cost per batch on Windows (measured 7.3 s)
LAUNCH_S = 300               # start, save load and quit, assumed
PLAYER_REF = 0x14
RULES = dict(box="world_trigger_box_v1", absent="quest_set_stage_absent_state_cf16_v1",
             location="world_location_change_event_v1", agree="xesp_child_flag_agrees_chain_v1",
             added="quest_location_special_refs_added_v1", one_row="quest_alias_location_ref_v2")
MIN = dict(box=5, absent=6, location=5, agree=12, added=6, one_row=8)
REFUTE_AT = dict(box=2, absent=2, location=2, agree=2, added=2, one_row=2)
# Rules of the batch's scope with no judged case here, with the reason (fixed before the design).
DROPPED = dict(
    world_trigger_sphere_v1="both sphere triggers free of earlier inputs sit in exterior places a further move would "
                            "reach; the launch keeps five moves",
    world_trigger_point_v1="the floor under each box is not read offline, so the design cannot place the player's "
                           "reference point outside a box while its body crosses it; the judged points need the read "
                           "height inside the box's height, where the point and body readings agree",
    world_trigger_body_v1="the same: the point and body readings agree at every judged point",
    world_trigger_instant_v1="the probe reads after a wait, not the second an event is raised",
    world_trigger_order_v1="no two trigger events are due at one second at any point",
    quest_collection_alias_location_rows_v2="one collection alias filled from a location with added rows is free of "
                                            "earlier inputs; it is read and reported, not judged")
SAFE = ("open", "mark", "player", "refinfo", "ask", "stage", "stagedone", "running", "queststate", "aliasref",
        "aliascollection", "stageset", "startquest", "values")
TOGGLE = re.compile(r"([0-9a-f]{8})\.(disable|enable)")
ROLE = re.compile(r"[a-z][a-z0-9]{0,15}")
PROBE_CALL = cf7_design.PROBE_CALL
POINT_KINDS = ("no-unrot", "no-neg", "fire", "center", "via")


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, block=BLOCK, waits=[WAIT_AFTER_OPEN, WAIT_AFTER_LOAD,
        WAIT_AFTER_CONSOLE, WAIT_AFTER_TOGGLE, WAIT_AFTER_SET, WAIT_AFTER_START, WAIT_AT_POINT, WAIT_AT_END],
        load_gate=LOAD_GATE, early=[EARLY_TIMEOUT_MS, MOVED_MIN], cell_health=CELL_HEALTH, moves=MOVES, rads=RADS_AV,
        tolerances=[POS_TOL, CAPSULE], rules=RULES, dropped=sorted(DROPPED), minimums=MIN, refute_at=REFUTE_AT,
        safe=SAFE, points=POINT_KINDS,
        routes=["console setstage, disable, enable, moveto, setpos; probe StageSet, StartQuest, QuestState, Stage, "
                "StageDone, Running, AliasRef, AliasCollection, RefInfo, Ask location, Player, Values"],
        absent_cells="event x route over the stopped quests"), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def load_order_id(inputs, plugin, ident):
    return (inputs["plugins"][plugin] << 24) | ident


def form(inputs, plugin, ident):
    """The load-order form ID the console takes."""
    return f"{load_order_id(inputs, plugin, ident):08x}"


def rform(inputs, row):
    return form(inputs, row["plugin"], row["ref"] if "ref" in row else row["id"])


# ---------------------------------------------------------------------------------------------------- geometry

def reading(box, kind):
    """(centre x y, turn, half x y) of a box under a reading: `rule` the engine's (world_trigger_box_v1: the local
    point is Rz(t) (p - c), t the third DATA rotation word, so the box's x axis lies along (cos t, -sin t)), `unrot`
    the box not turned, `neg` the opposite turn."""
    t = box["rot"][2]
    return box["pos"][:2], {"rule": t, "unrot": 0.0, "neg": -t}[kind], box["half"][:2]


def margin(box, kind, xy):
    """How far (x, y) lies inside the box under the reading (positive), or minus how far outside."""
    (cx, cy), t, h = reading(box, kind)
    dx, dy = xy[0] - cx, xy[1] - cy
    c, s = math.cos(t), math.sin(t)
    lx, ly = c * dx - s * dy, s * dx + c * dy
    ox, oy = abs(lx) - h[0], abs(ly) - h[1]
    if ox <= 0 and oy <= 0:
        return min(-ox, -oy)
    return -math.hypot(max(ox, 0.0), max(oy, 0.0))


def point_holds(box, kind, xyz, slack=0.0):
    """Whether a point of the given kind lies where its kind says, with `slack` units to spare on every face that
    matters: no-unrot / no-neg: outside the engine's box and inside the other reading; fire: inside the engine's box
    and outside both other readings, its height within the box's; center: inside all three."""
    m = {k: margin(box, k, xyz[:2]) for k in ("rule", "unrot", "neg")}
    if kind in ("no-unrot", "no-neg"):
        return m["rule"] <= -slack and m[kind[3:]] >= slack
    if kind == "fire":
        return m["rule"] >= slack and m["unrot"] <= -slack and m["neg"] <= -slack and z_holds(box, xyz)
    if kind == "center":
        return min(m.values()) >= slack and z_holds(box, xyz)
    return False


def z_holds(box, xyz):
    return abs(xyz[2] - box["pos"][2]) <= box["half"][2]


# ---------------------------------------------------------------------------------------------------- the input

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"cf19.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _row(r, what, quest=False):
    if not isinstance(r, dict) or not isinstance(r.get("role"), str) or not ROLE.fullmatch(r["role"]):
        raise ValueError(f"cf19.json: {what} needs a short role")
    if r.get("plugin") not in PLUGINS:
        raise ValueError(f"cf19.json: {r['role']}: an official plugin")
    _ident(r.get("id") if quest else r.get("ref"), r["role"])
    if not quest:
        p = r.get("pos")
        if not isinstance(p, list) or len(p) != 3 or not all(isinstance(x, (int, float)) for x in p):
            raise ValueError(f"cf19.json: {r['role']}: a position (x, y, z)")
    return r


def _stage(v, what):
    if type(v) is not int or not 0 <= v <= 65535:
        raise ValueError(f"cf19.json: {what}: a stage from 0 to 65535")
    return v


def _quest(q, what):
    _row(q, what, quest=True)
    if not isinstance(q.get("stages"), list) or not all(type(s) is int for s in q["stages"]):
        raise ValueError(f"cf19.json: {q['role']}: the record's stages")
    if not isinstance(q.get("startup"), list) or not set(q["startup"]) <= set(q["stages"]):
        raise ValueError(f"cf19.json: {q['role']}: start-up stages among its stages")
    if q.get("start_game") not in (0, 1):
        raise ValueError(f"cf19.json: {q['role']}: start-game enabled 0 or 1")
    return q


def _alias(r, what):
    if not isinstance(r, dict) or not ROLE.fullmatch(str(r.get("role"))) or r.get("plugin") not in PLUGINS:
        raise ValueError(f"cf19.json: {what}: a role and an official plugin")
    _ident(r.get("quest"), r["role"])
    if type(r.get("alias")) is not int or not 0 <= r["alias"] < 0x10000 or type(r.get("fnam")) is not int:
        raise ValueError(f"cf19.json: {r['role']}: an alias ID and its flags")
    if r.get("grp") not in ("sg", "safe"):
        raise ValueError(f"cf19.json: {r['role']}: read at the save (sg) or after the probe's start (safe)")
    return r


def _pair(p, what):
    if not (isinstance(p, list) and len(p) == 2 and p[0] in PLUGINS):
        raise ValueError(f"cf19.json: {what}: a plugin and an ID")
    _ident(p[1], what)
    return p


def all_rows(inputs):
    i = inputs
    rows = [i["known"]["quest"]] + i["absent"] + i["xesp"]["parents"] + i["xesp"]["children"] + i["receivers"]
    rows += i["trigger_quests"] + i["boxes"] + [m["target"] for m in i["moves"]]
    rows += [r for rows in i["aliases"].values() for r in rows] + i["starts"]
    return rows


def check_inputs(inputs):
    i = inputs
    order = i.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(n) is not int or not 0 <= n < 0xFE for p, n in order.items()):
        raise ValueError("cf19.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,99}", str(i.get("health", ""))) or i.get("health_av") != 0x2D4:
        raise ValueError("cf19.json: health names the health actor value for the console")
    k = (i.get("known") or {}).get("quest")
    _quest(k, "known quest"); _stage(k.get("stage"), "known quest")
    kinds = {"stopped": 0, "running": 0}
    for q in i.get("absent") or []:
        _quest(q, "absent")
        if q.get("kind") not in kinds or q.get("via") not in ("console", "script") or q["stage"] in q["stages"]:
            raise ValueError(f"cf19.json: {q['role']}: its kind, its route and a stage its record does not hold")
        if (q["kind"] == "running") != bool(q["start_game"]):
            raise ValueError(f"cf19.json: {q['role']}: a running quest is start-game enabled, a stopped one is not")
        if q.get("event") not in (0, 1):
            raise ValueError(f"cf19.json: {q['role']}: whether its record names a story manager event (0 or 1)")
        _stage(q["stage"], q["role"])
        kinds[q["kind"]] += 1
    if kinds["stopped"] < 4 or kinds["running"] < 2:
        raise ValueError("cf19.json: at least four stopped and two running quests for the absent stages")
    cells = {(q["event"], q["via"]) for q in i["absent"] if q["kind"] == "stopped"}
    if len(cells) != 4:
        raise ValueError("cf19.json: stopped quests in each cell of event (0, 1) x route (console, script)")
    x = i.get("xesp") or {}
    roles = set()
    for p in x.get("parents") or []:
        _row(p, "parent")
        if p.get("start") != 1 or not p.get("persistent"):
            raise ValueError(f"cf19.json: {p['role']}: a persistent parent that starts disabled")
        roles.add(p["role"])
    for c in x.get("children") or []:
        _row(c, "child")
        if c.get("parent") not in roles or c.get("own") != 1 or c.get("start") != 1 or not c.get("persistent") \
                or type(c.get("bits")) is not int or c["bits"] & 1:
            raise ValueError(f"cf19.json: {c['role']}: a persistent child of a listed parent, own flag set, bit 0 clear")
    if len(x.get("children") or []) < 4:
        raise ValueError("cf19.json: at least four agreeing children")
    a = i.get("aliases") or {}
    for key in ("acsr", "one_row", "separation", "collection"):
        for r in a.get(key) or []:
            _alias(r, key)
            if key != "collection":
                _pair(r.get("predict"), r["role"])
                if r.get("start") not in ("on", "on-chain", "off-own", "off-chain"):
                    raise ValueError(f"cf19.json: {r['role']}: the predicted reference's start state")
            else:
                for m in r.get("predict_members") or []:
                    _pair(m, r["role"])
    for r in a.get("acsr", []) + a.get("one_row", []):
        if r["start"] in ("off-chain",) or (r["start"] == "off-own" and not r["fnam"] & 0x80):
            raise ValueError(f"cf19.json: {r['role']}: a judged alias the rule fills (enabled, or own flag under 0x80)")
    safe = {(r["plugin"], r["quest"]) for rows in a.values() for r in rows if r["grp"] == "safe"}
    if {(s["plugin"], s["quest"]) for s in i.get("starts") or []} != safe:
        raise ValueError("cf19.json: every start-safe quest read is started by the probe, and no other")
    for s in i["starts"]:
        if not ROLE.fullmatch(str(s.get("role"))) or type(s.get("first")) is not int or \
                type(s.get("count")) is not int or not 1 <= s["count"] <= 10:
            raise ValueError(f"cf19.json: {s.get('role')}: the start's alias span (at most ten)")
    moves = i.get("moves") or []
    if len(moves) != MOVES:
        raise ValueError(f"cf19.json: {MOVES} moves")
    for m in moves:
        _row(m.get("target"), "move target")
        if m.get("location") is not None:
            _pair(m["location"], m["role"])
    for r in i.get("receivers") or []:
        _quest(r, "receiver")
        _stage(r.get("setup"), r["role"]); _stage(r.get("stage"), r["role"])
        if r.get("edge") not in ("enter", "leave") or type(r.get("move")) is not int or not 1 <= r["move"] < len(moves):
            raise ValueError(f"cf19.json: {r['role']}: enter or leave, on a move after the first")
        if not {r["setup"], r["stage"]} <= set(r["stages"]) or r["setup"] == r["stage"]:
            raise ValueError(f"cf19.json: {r['role']}: its prerequisite and its stage, both held")
        _pair(r.get("location"), r["role"])
        at = moves[r["move"]]["location"] if r["edge"] == "enter" else moves[r["move"] - 1]["location"]
        other = moves[r["move"] - 1]["location"] if r["edge"] == "enter" else moves[r["move"]]["location"]
        if at != r["location"] or other == r["location"]:
            raise ValueError(f"cf19.json: {r['role']}: its move enters (or leaves) the location it names")
        if r.get("receiver") not in ("quest", "alias") or (r["receiver"] == "alias") != (type(r.get("alias")) is int):
            raise ValueError(f"cf19.json: {r['role']}: a quest script's registration or an alias's script")
    if len(i.get("receivers") or []) < 6:
        raise ValueError("cf19.json: at least six location change receivers")
    tq = {q["role"]: _quest(q, "trigger quest") for q in i.get("trigger_quests") or []}
    boxes = {}
    for b in i.get("boxes") or []:
        _row(b, "box")
        h = b.get("half")
        if not (isinstance(h, list) and len(h) == 3 and all(isinstance(v, (int, float)) and v > 0 for v in h)) or \
                not (isinstance(b.get("rot"), list) and len(b["rot"]) == 3) or b.get("quest") not in tq or \
                b.get("stage") not in tq[b["quest"]]["stages"]:
            raise ValueError(f"cf19.json: {b['role']}: half extents, rotation, its quest and a stage it holds")
        if any(abs(v) > 1e-6 for v in b["rot"][:2]):
            raise ValueError(f"cf19.json: {b['role']}: turned about z only")
        boxes[b["role"]] = b
    for m in moves:
        fired = set()
        for p in m.get("points") or []:
            if p.get("kind") not in POINT_KINDS or sorted(str(p.get("order"))) != ["x", "y", "z"] or \
                    not (isinstance(p.get("xyz"), list) and len(p["xyz"]) == 3):
                raise ValueError(f"cf19.json: {m['role']}: a point's kind, its xyz and the setpos order")
            for other in boxes.values():
                if other["role"] != p.get("box") and other["role"] not in fired and max(margin(other, k, p["xyz"][:2]) for k in ("rule", "unrot", "neg")) \
                        > -(CAPSULE + POS_TOL):
                    raise ValueError(f"cf19.json: {m['role']}: a point lies within {CAPSULE + POS_TOL} units of "
                                     f"another box not yet fired, under some reading")
            if p["kind"] != "via" and (p.get("box") not in boxes or not point_holds(boxes[p["box"]], p["kind"], p["xyz"],
                                                                                    slack=CAPSULE + POS_TOL)):
                raise ValueError(f"cf19.json: {m['role']}: a {p['kind']} point of {p.get('box')} lies where its "
                                 f"kind says with {CAPSULE + POS_TOL} units to spare")
            if p["kind"] == "fire":
                fired.add(p["box"])
    roles = [r["role"] for r in all_rows(i)]
    if len(set(roles)) != len(roles):
        raise ValueError("cf19.json: roles are distinct over the whole input")
    return inputs


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder(cf7_design._Builder):
    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def check(self, **step):
        """An early check (run_experiment.py): after the block before it."""
        self.flush()
        self.text.append(step)

    def qs(self, q, stage, **meaning):
        return self.read("QuestState", [q["plugin"], q["id"], stage], question="qs", quest=q["role"], stage=stage,
                         **meaning)

    def ref(self, row, **meaning):
        return self.read("RefInfo", [row["plugin"], row["ref"]], question="ref", subject=row["role"],
                         expect_ref=load_order_id(self.inputs, row["plugin"], row["ref"]), **meaning)

    def alias(self, r, question, **meaning):
        return self.read("AliasRef", [r["plugin"], r["quest"], r["alias"]], question=question, role=r["role"],
                         **meaning)

    def where(self, phase, **meaning):
        return self.read("Player", [], question="where", phase=phase, **meaning)


def J(rule, case, item, value):
    return dict(rule=rule, case=case, item=item, value=value)


def G(case, item, value, op="eq"):
    return dict(case=case, item=item, op=op, value=value)


def _form_of(i, pair):
    return load_order_id(i, pair[0], pair[1])


def phase_known(b):
    """Revision 2's QuestState against revision 1's reads of the same quest and stage, in one block; the run stops
    when the block is not answered (assert_answered)."""
    kq = b.inputs["known"]["quest"]
    tags = [b.where("start"),
            b.read("Running", [kq["plugin"], kq["id"]], question="known", quest=kq["role"], item="running"),
            b.read("Stage", [kq["plugin"], kq["id"]], question="known", quest=kq["role"], item="stage"),
            b.read("StageDone", [kq["plugin"], kq["id"], kq["stage"]], question="known", quest=kq["role"], item="done"),
            b.qs(kq, kq["stage"], known=True)]
    b.check(assert_answered=dict(tags=tags, timeout_ms=EARLY_TIMEOUT_MS))
    return tags[0]


def phase_aliases(b):
    i, a = b.inputs, b.inputs["aliases"]
    for s in i["starts"]:
        b.read("StartQuest", [s["plugin"], s["quest"], 0, s["first"], s["count"]], question="start", role=s["role"])
    if i["starts"]:
        b.flush(WAIT_AFTER_START)
    for key, rule in (("acsr", "added"), ("one_row", "one_row")):
        for r in a[key]:
            case = f"{rule}:{r['role']}"
            b.alias(r, key, expect=_form_of(i, r["predict"]), start=r["start"], fnam=r["fnam"],
                    judge=[J(rule, case, "form", _form_of(i, r["predict"]))], gate=[G(case, "running", 1)])
    for r in a["separation"]:
        b.alias(r, "separation", expect=_form_of(i, r["predict"]), start=r["start"], fnam=r["fnam"])
    for r in a["collection"]:
        b.read("AliasCollection", [r["plugin"], r["quest"], r["alias"]], question="collection", role=r["role"],
               expect=sorted(_form_of(i, m) for m in r["predict_members"]))
    b.flush()


def phase_absent(b):
    """Each quest read at its absent stage (and its start-up stages) before and after the set; the console's sets in
    one batch, the script's calls (StageSet) in their own."""
    i = b.inputs
    Q = i["absent"]
    for q in Q:
        case = "absent:" + q["role"]
        b.qs(q, q["stage"], absent=case, side="before", kind=q["kind"], via=q["via"], event=q["event"],
             gate=[G(case, "running", int(q["kind"] == "running")), G(case, "done", 0)])
    b.flush()
    console = [f"setstage {rform(i, q)} {q['stage']}" for q in Q if q["via"] == "console"]
    b.console(*console, wait=WAIT_AFTER_CONSOLE)
    for q in Q:
        if q["via"] == "script":
            b.read("StageSet", [q["plugin"], q["id"], q["stage"]], question="stageset", absent="absent:" + q["role"])
    b.flush(WAIT_AFTER_SET)
    for q in Q:
        case = "absent:" + q["role"]
        b.qs(q, q["stage"], absent=case, side="after", kind=q["kind"], via=q["via"], event=q["event"])
        for s in q["startup"] if q["kind"] == "stopped" else []:
            b.qs(q, s, absent=case, side="startup", kind=q["kind"], via=q["via"], event=q["event"])
    b.flush()


def phase_receivers(b):
    """The prerequisite stage of each receiver set by the console; then its state, its stage not done, and an alias
    receiver's alias holding the player (gates of its case)."""
    i = b.inputs
    R = i["receivers"]
    for r in R:
        case = "location:" + r["role"]
        b.qs(r, r["stage"], phase="setup-before", gate=[G(case, "done", 0)])
    b.flush()
    b.console(*[f"setstage {rform(i, r)} {r['setup']}" for r in R], wait=WAIT_AFTER_SET)
    for r in R:
        case = "location:" + r["role"]
        b.qs(r, r["setup"], phase="setup", gate=[G(case, "running", 1), G(case, "done", 1)])
        b.qs(r, r["stage"], phase="setup", gate=[G(case, "done", 0)])
        if r["receiver"] == "alias":
            b.read("AliasRef", [r["plugin"], r["id"], r["alias"]], question="holder", role=r["role"],
                   gate=[G(case, "form", PLAYER_REF)])
    b.flush()


def _xesp_read(b, state):
    x = b.inputs["xesp"]
    for p in x["parents"]:
        p_state = 0 if state == "enable" else 1
        kids = [c for c in x["children"] if c["parent"] == p["role"]]
        b.ref(p, phase="xesp-" + state, gate=[G(f"agree:{c['role']}:{state}", "disabled", p_state) for c in kids])
        for c in kids:
            b.ref(c, phase="xesp-" + state, judge=[J("agree", f"agree:{c['role']}:{state}", "disabled", p_state)])
    b.flush()


def phase_xesp(b):
    i, x = b.inputs, b.inputs["xesp"]
    _xesp_read(b, "start")
    b.console(*[f"{rform(i, p)}.enable" for p in x["parents"]], wait=WAIT_AFTER_TOGGLE)
    _xesp_read(b, "enable")
    b.console(*[f"{rform(i, p)}.disable" for p in x["parents"]], wait=WAIT_AFTER_TOGGLE)
    _xesp_read(b, "back")


def _setpos(p):
    v = dict(zip("xyz", p["xyz"]))
    return [f"player.setpos {a} {v[a]:.2f}" for a in p["order"]]


def _box_case(p):
    return f"box:{p['box']}:{p['kind']}"


def phase_move(b, n, start_tag):
    i = b.inputs
    m = i["moves"][n]
    h = i["health"]
    b.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000", f"player.moveto {rform(i, m['target'])}",
              wait=WAIT_AFTER_LOAD)
    b.text.append(f"snapshot load-{m['role']}")
    tag = b.where(m["role"])
    if n == 0:
        b.read("RefInfo", ["Fallout4.esm", PLAYER_REF], question="pref", phase=m["role"], expect_ref=PLAYER_REF)
        b.check(assert_moved=dict(start=start_tag, tag=tag, min_units=MOVED_MIN, timeout_ms=EARLY_TIMEOUT_MS))
    else:
        # version 2: a reloaded save loses the probe's log, so the position is not answered and the run stops here
        b.check(assert_answered=dict(tags=[tag], timeout_ms=EARLY_TIMEOUT_MS))
    vitals(b, m["role"])
    gates = []
    for r in i["receivers"]:
        case = "location:" + r["role"]
        loc = _form_of(i, r["location"])
        if r["move"] == n:
            gates.append(G(case, "loc", loc, "eq" if r["edge"] == "enter" else "ne"))
        elif r["move"] == n + 1:
            gates.append(G(case, "loc", loc, "ne" if r["edge"] == "enter" else "eq"))
    b.read("Ask", ["player", m["location"][0], 0, "location", m["location"][1]], question="ask", what="location",
           phase=m["role"], expect=_form_of(i, m["location"]), gate=gates)
    for r in i["receivers"]:
        case = "location:" + r["role"]
        if r["move"] == n:
            b.qs(r, r["stage"], phase=m["role"], judge=[J("location", case, "done", 1)], gate=[G(case, "running", 1)])
        elif r["move"] > n:
            b.qs(r, r["stage"], phase=m["role"], gate=[G(case, "done", 0)])
    b.flush()
    if m.get("points"):
        _points(b, m)


def vitals(b, phase):
    """The player's health and radiation (Values: value, base, share), reported."""
    for name, av in (("health", b.inputs["health_av"]), ("rads", RADS_AV)):
        b.read("Values", ["player", 0, "Fallout4.esm", av], question="vitals", item=name, phase=phase)


def _points(b, m):
    i = b.inputs
    boxes = {x["role"]: x for x in i["boxes"]}
    here = sorted({p["box"] for p in m["points"] if p["box"]})
    tq = {q["role"]: q for q in i["trigger_quests"]}
    pts = [p for p in m["points"] if p["kind"] != "via"]
    fire = [_box_case(p) for mm in i["moves"] for p in mm.get("points") or [] if p["kind"] not in ("center", "via")]
    for x in here:
        bx = boxes[x]
        b.qs(tq[bx["quest"]], bx["stage"], phase=m["role"] + "-boxes",
             gate=[G(_box_case(p), it, v, op) for p in pts if p["box"] == x
                   for it, v, op in (("done", 0, "eq"), ("stage", bx["turnoff"], "lt"))])
    b.flush()
    for p in m["points"]:
        b.console(*_setpos(p), wait=WAIT_AT_POINT)
        if p["kind"] == "via":
            b.where(m["role"] + "-via")
            b.flush()
            continue
        case = _box_case(p)
        b.where(m["role"] + "-" + case, point=p["xyz"], box=p["box"], kind=p["kind"],
                gate=[G(case, "at", p["xyz"], "at"), G(case, "point", [p["box"], p["kind"]], "point")]
                + ([G(c, "at", p["xyz"], "at") for c in fire] if p["kind"] == "center" else []))
        for x in here:
            bx = boxes[x]
            q = tq[bx["quest"]]
            if x == p["box"] and p["kind"] in ("no-unrot", "no-neg"):
                b.qs(q, bx["stage"], phase=case, judge=[J("box", case, "done", 0)])
            elif x == p["box"] and p["kind"] == "fire":
                b.qs(q, bx["stage"], phase=case, judge=[J("box", case, "done", 1)])
            elif x == p["box"] and p["kind"] == "center":
                # the control, inside every reading: no box case is judged unless it fired (the method's check)
                b.qs(q, bx["stage"], phase=case, control=case, gate=[G(c, "done", 1) for c in fire])
            else:
                b.qs(q, bx["stage"], phase=case)
            # every later point of this box: its stage still not done and its quest below the turn-off stage
            b.reads[-1].setdefault("gate", []).extend(
                G(_box_case(c), it, v, op) for c in pts[pts.index(p) + 1:] if c["box"] == x
                for it, v, op in (("done", 0, "eq"), ("stage", bx["turnoff"], "lt")))
        b.flush()


def part_a(b):
    start_tag = phase_known(b)
    phase_aliases(b)
    phase_absent(b)
    phase_receivers(b)
    phase_xesp(b)
    for n in range(len(b.inputs["moves"])):
        phase_move(b, n, start_tag)


def allowed_commands(inputs):
    """Every console line the design may send other than the probe's calls."""
    i = inputs
    h = i["health"].casefold()
    out = {"ospsnap", "qqq", f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000"}
    out |= {f"{rform(i, p)}.{s}" for p in i["xesp"]["parents"] for s in ("enable", "disable")}
    out |= {f"setstage {rform(i, q)} {q['stage']}" for q in i["absent"] if q["via"] == "console"}
    out |= {f"setstage {rform(i, r)} {r['setup']}" for r in i["receivers"]}
    out |= {f"player.moveto {rform(i, m['target'])}" for m in i["moves"]}
    out |= {c.casefold() for m in i["moves"] for p in m.get("points") or [] for c in _setpos(p)}
    return out


def allowed_probe_arguments(inputs, log):
    """function -> the argument strings (after the tag) the design may pass to StageSet and StartQuest."""
    i = inputs
    st = {f' "{q["plugin"].casefold()}" {q["id"]} {q["stage"]}' for q in i["absent"] if q["via"] == "script"}
    sq = {f' "{s["plugin"].casefold()}" {s["quest"]} 0 {s["first"]} {s["count"]}' for s in i["starts"]}
    return dict(stageset=st, startquest=sq)


def safety(step_list, part="A", inputs=None):
    """Every console command is the plugin's snapshot, the quit, a probe call on the safe list (StageSet only on a
    listed quest at its listed stage the record does not hold, StartQuest only on a listed start-safe quest without a
    restart, Ask only for the player's location), the player's health raised and restored (DM1's), a listed parent
    enabled or disabled, a listed quest set to its listed stage, the player moved to a listed target or placed at a
    listed point. Nothing saves, fires, equips, places or harms an actor or changes a global."""
    i = inputs or {}
    allowed = allowed_commands(i) if i else {"ospsnap", "qqq"}
    args = allowed_probe_arguments(i, None) if i else dict(stageset=set(), startquest=set())
    out = []
    for n, st in enumerate(step_list):
        for c in st.get("commands", []):
            low = c.casefold()
            if low in allowed:
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
                continue
            f, rest = m.group(1), m.group(2)
            if f not in SAFE:
                out.append(f"step {n}: probe function {f} is not on the safe list")
            elif f in args and rest not in args[f]:
                out.append(f"step {n}: {f} of a quest, stage or span the input does not list")
            elif f == "ask" and not re.fullmatch(r' "player" "[a-z0-9_.]+" 0 "location" [0-9]+', rest):
                out.append(f"step {n}: Ask other than a read of the player's location")
            elif f == "values" and rest not in (f' "player" 0 "fallout4.esm" {i.get("health_av")}',
                                                f' "player" 0 "fallout4.esm" {RADS_AV}'):
                out.append(f"step {n}: Values other than the player's health or radiation")
    loads = [n for n, st in enumerate(step_list) for c in st.get("commands", []) if c.casefold().startswith("player.moveto")]
    if len(loads) > MOVES:
        out.append(f"more than {MOVES} moves")
    return out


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
    if [k for k, x in enumerate(st) if x.get("quit")] != [len(st) - 1] or \
            len({x["tag"] for x in st if "tag" in x}) != sum("tag" in x for x in st):
        raise ValueError("CF19: one quit at the end and unique snapshot tags")
    return st


def steps(part, inputs, log):
    """(steps, reads) of part A; refuses a design that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("CF19 part is A")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    part_a(b)
    b.where("end")
    vitals(b, "end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = assemble(b.text)
    refused = safety(st, part, inputs)
    if refused:
        raise ValueError(f"CF19 part {part} refused by the safety check: " + "; ".join(refused))
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs, batch_cost=BATCH_COST_S, launch=LAUNCH_S):
    """Counts of the design for this input (no names): reads, cases per rule, batches, the waits' minutes, the run's
    expected seconds = waits + batches x the per-batch console cost + the launch, and the time limits: budget =
    expected minutes + 4, timeout = 60 x (budget + 4) seconds. An early check that holds costs no time."""
    st, reads = steps("A", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    expected = wait_seconds(st) + batch_cost * batches + launch
    cases = {}
    for r in reads:
        for j in r.get("judge", []):
            cases.setdefault(j["rule"], set()).add(j["case"])
        if r.get("absent") and r.get("side") == "after":
            cases.setdefault("absent", set()).add(r["absent"])
    minutes = math.ceil(expected / 60)
    return dict(A=dict(reads=len(reads), cases={k: len(v) for k, v in sorted(cases.items())}, batches=batches,
                       wait_minutes=math.ceil(wait_seconds(st) / 60), expected_seconds=math.ceil(expected),
                       expected_minutes=minutes, budget_minutes=minutes + 4, timeout_seconds=60 * (minutes + 8)))
