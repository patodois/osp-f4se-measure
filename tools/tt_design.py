# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP on the talk stage (docs/tp7-protocol.md): our talk stage test plugin's cell check, then a smoke of its actor,
its hello, the scene that begins with its quest, the timers scene, and the greeting picked between two quests.

No key but the console's: the drives are the probe's (StartQuest, StageSet, SetGlobal, QuestStop, ActivateRef) and
console placements of the player (`player.setpos`, `player.setangle z`); our scripts (papyrus/test/osp_ts_*.psc) log
each fragment, line and scene phase. The choices of the choice scene need menu input and are not driven here.

`steps(part, inputs, log)` returns the harness steps and the reads, as tp_design does.
"""
import hashlib
import json
import math
import re
from pathlib import Path

import tp_design
from experiment_core import parse_sequence
from situation import probe_command

VERSION = 1
PARTS = ("T",)
PROTOCOL = "docs/tp7-protocol.md"
PROTOCOL_SHA256 = "45402d7ddf747a96dfee8c90661c80d32e98ef8dc310ad7eb612b6fa6ca45540"
PLUGIN_FILE = "osp_test_talkstage.esp"
PLUGIN_SHA256 = "b9dfb32868d9c3d253721e5a38375ab1b2858c838dab5941e7f4c2ddd51f59f8"
CASE_SHA256 = "aa0e82a817ddfed05c304166e481353f2bb14f0b2c8e59fbd26403a780255507"
WRITER_COMMIT = "0a95653"
CELL = "osptsRoom"
ENTRY = "r_entry"
ACTOR = "a_actor"
QUESTS = ("q_high", "q_low", "q_scenes")
# What the probe's FormKind names for each record kind (it knows no topic, line, scene, voice or actor base: `form`).
KINDS = dict(GLOB="global", CELL="cell", REFR="reference", ACHR="reference", QUST="quest", DIAL="form", INFO="form",
             SCEN="form", VTYP="form", NPC_="form")
# Placements (x, y offsets from the actor's position, the player turned to face it) and waits (ms).
HELLO_FAR_MS = 10000          # at the entry point, before any move
HELLO_NEAR = (0, -150)        # 150 units in front of the actor
HELLO_NEAR_MS = 15000
PHASES_MS = 8000              # after the scene quest starts, before the gate
GATE_MS = 20000               # after the gate global is set
TIMERS_FIRST_MS = 3000        # after stage 100 starts the timers scene, before stage 120
TIMERS_MS = 14000             # after stage 120, before the move near the marker
NEAR_MARKER = (0, -100)       # offsets from the marker: within the scene's 350 units
MARKER_MS = 6000
GREETING_MS = 12000           # after each activation
WAIT_PER_READS = 6000


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, plugin=PLUGIN_SHA256, case=CASE_SHA256, writer=WRITER_COMMIT,
                           cell=CELL, entry=ENTRY, actor=ACTOR, quests=QUESTS, kinds=KINDS,
                           waits=[HELLO_FAR_MS, HELLO_NEAR_MS, PHASES_MS, GATE_MS, TIMERS_FIRST_MS, TIMERS_MS,
                                  MARKER_MS, GREETING_MS, WAIT_PER_READS],
                           near=[HELLO_NEAR, NEAR_MARKER],
                           gate=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE, tp_design.FLOOR_TOP,
                                 tp_design.REST_TOLERANCE, tp_design.STILL_TOLERANCE]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def protocol_of(part, inputs=None):
    return PROTOCOL, PROTOCOL_SHA256


def version_of(part, inputs=None):
    return VERSION


def digest_of(part, inputs=None):
    return design_digest()


# ------------------------------------------------------------------------------------------- inputs

def make_inputs(plugin, mod_index):
    """The talk stage's inputs: our forms by role and kind, the references (the actor apart: read, not gated), the
    quests' greeting stage fields and the global's default, from the plugin's side files under build/."""
    if plugin["sha256"] != PLUGIN_SHA256 or plugin["case_sha256"] != CASE_SHA256 or plugin["file"] != PLUGIN_FILE:
        raise ValueError("the talk stage design is fixed for the plugin named in tools/tt_design.py")
    if type(mod_index) is not int or not 1 <= mod_index <= 0xFD:
        raise ValueError("the test plugin's load-order index is 1..253")
    case = json.loads(Path(plugin["case_file"]).read_bytes())
    forms = {}
    for f in plugin["ids"]:
        if f["signature"] not in KINDS:
            raise ValueError("a form kind the talk stage design does not read: " + f["signature"])
        forms[f["role"]] = dict(id=tp_design._object_id(f["object_id"]), kind=KINDS[f["signature"]],
                                signature=f["signature"])
    masters = [m if isinstance(m, str) else m.get("file") for m in case.get("masters", [])]

    def load_order_id(base):
        source, _, rest = base.partition(":")
        if source == "ours":
            return (mod_index << 24) | forms[rest]["id"]
        if source not in masters:
            raise ValueError("a reference's base is in a master the case does not name")
        return (masters.index(source) << 24) | tp_design._object_id(rest)

    (cell,) = case["cells"]
    refs, roles = {}, []
    for r in cell["references"]:
        refs[r["role"]] = dict(id=forms[r["role"]]["id"], base=load_order_id(r["base"]),
                               position=[float(v) for v in r["position"]])
        roles.append(r["role"])
    (actor,) = cell["actors"]
    if actor["role"] != ACTOR:
        raise ValueError("the case's actor is not " + ACTOR)
    actor_ref = dict(id=forms[ACTOR]["id"], base=load_order_id(actor["base"]),
                     position=[float(v) for v in actor["position"]])
    quests = {q["role"]: q for q in case["quests"]}
    if set(QUESTS) - set(quests) or ENTRY not in refs or "r_marker" not in refs:
        raise ValueError("the case lacks a role the talk stage design reads")
    greetings = {}
    for role in ("q_high", "q_low"):
        (topic,) = [t for t in quests[role]["topics"] if t.get("subtype") == "GREE"]
        greetings[role] = dict(priority=quests[role]["priority"], stage_fields=topic["lines"][0]["stage_fields"])
    defaults = {g["role"]: g["value"] for g in case.get("globals", [])}
    return dict(design="tt", plugin=PLUGIN_FILE, mod_index=mod_index, forms=forms, refs=refs, ref_roles=roles,
                entry_role=ENTRY, rest_gate=True, cell_id=forms["stage"]["id"], load_order_base=mod_index << 24,
                actor=actor_ref, greetings=greetings, global_defaults=defaults)


# ------------------------------------------------------------------------------------------- batches

def _place(b, x, y, face=None):
    """The player placed at (x, y) on the floor, turned toward `face` (x, y) when given; a mark before it, so the
    lines our scripts write after it belong to this drive."""
    lines = [f"player.setpos x {int(x)}", f"player.setpos y {int(y)}", "player.setpos z 0"]
    if face:
        angle = round(math.degrees(math.atan2(face[0] - x, face[1] - y))) % 360
        lines.append(f"player.setangle z {angle}")
    b.console(*lines, wait=3000, place=[x, y])


def _quest_state(b, phase, quests, stages):
    for q in quests:
        b.call("Running", [b.plugin, b.id(q)], question="running", quest=q, phase=phase)
        b.call("Stage", [b.plugin, b.id(q)], question="stage", quest=q, phase=phase)
        for s in stages.get(q, ()):
            b.call("StageDone", [b.plugin, b.id(q), s], question="stagedone", quest=q, stage=s, phase=phase)
    b.flush(WAIT_PER_READS)


def start(b):
    b.text += [probe_command("Open", b.log, "open")]
    b.wait(tp_design.WAIT_AFTER_OPEN)
    b.text += ["player.aps osp_hits"]
    b.wait(tp_design.WAIT_AFTER_ARM)
    b.call("HitsArm", [], question="arm")
    b.flush()
    b.text += [f"coc {CELL}"]
    b.wait(tp_design.WAIT_AFTER_LOAD)
    b.text += ["snapshot cell"]


def cell_check(b):
    b.call("Player", [], question="stand", phase="first")
    b.flush(tp_design.STAND_MS)
    b.call("Player", [], question="stand", phase="second")
    b.flush()
    for role, f in b.inputs["forms"].items():
        b.call("FormKind", [b.plugin, f["id"]], question="formkind", role=role)
    b.flush()
    for role in b.inputs["ref_roles"]:
        b.call("RefInfo", [b.plugin, b.id(role)], question="ref", role=role)
    b.flush()
    for role in QUESTS:
        b.call("Running", [b.plugin, b.id(role)], question="running", role=role, phase="cell")
    for role in b.inputs["global_defaults"]:
        b.call("GlobalValue", [b.plugin, b.id(role)], question="global", role=role, phase="cell")
    b.flush()
    b.call("Mark", [], question="cellcheck")
    b.flush()
    b.text.append("gate cell")


def part_t(b):
    inputs = b.inputs
    ax, ay, _ = inputs["actor"]["position"]
    stages = dict(q_high=(10, 20), q_low=(10, 20), q_scenes=(30, 40, 50, 60, 70, 80, 100, 120))
    # A. The actor: there, loaded, alive (twice, 5 s apart).
    for phase in ("first", "later"):
        b.call("DeadRef", [b.plugin, b.id(ACTOR)], question="actor", phase=phase)
        b.flush(5000 if phase == "first" else None)
    # B. The hello: the priority 90 quest started (its alias holds the actor), the player at the entry point, then
    # 150 units in front of the actor, facing it.
    b.drive("start", quest="q_high")
    b.call("StartQuest", [b.plugin, b.id("q_high"), 0, 0, 1], question="startcall", quest="q_high")
    b.flush(HELLO_FAR_MS)
    _place(b, ax + HELLO_NEAR[0], ay + HELLO_NEAR[1], face=(ax, ay))
    b.wait(HELLO_NEAR_MS)
    _quest_state(b, "hello", ("q_high",), stages)
    # C. The phases scene begins with its quest; its gate global; its line (the actor speaks) and stage fields.
    b.drive("start", quest="q_scenes")
    b.call("StartQuest", [b.plugin, b.id("q_scenes"), 0, 0, 1], question="startcall", quest="q_scenes")
    b.flush(PHASES_MS)
    _quest_state(b, "phases", ("q_scenes",), stages)
    b.drive("gate")
    b.call("SetGlobal", [b.plugin, b.id("g_gate"), 1], question="setglobal", role="g_gate")
    b.flush(GATE_MS)
    _quest_state(b, "gate", ("q_scenes",), stages)
    # D. The timers scene (stage 100 starts it), stage 120 while it plays (fn 248), its last phase completed by the
    # player's distance to the marker (fn 1), stage 120 again after it ends.
    b.drive("stageset", quest="q_scenes", stage=100)
    b.call("StageSet", [b.plugin, b.id("q_scenes"), 100], question="stagecall", quest="q_scenes", stage=100)
    b.flush(TIMERS_FIRST_MS)
    b.drive("stageset", quest="q_scenes", stage=120, nth=1)
    b.call("StageSet", [b.plugin, b.id("q_scenes"), 120], question="stagecall", quest="q_scenes", stage=120, nth=1)
    b.flush(TIMERS_MS)
    mx, my, _ = inputs["refs"]["r_marker"]["position"]
    _place(b, mx + NEAR_MARKER[0], my + NEAR_MARKER[1])
    b.wait(MARKER_MS)
    b.drive("stageset", quest="q_scenes", stage=120, nth=2)
    b.call("StageSet", [b.plugin, b.id("q_scenes"), 120], question="stagecall", quest="q_scenes", stage=120, nth=2)
    b.flush(tp_design.WAIT_PER_ROUND)
    _quest_state(b, "timers", ("q_scenes",), stages)
    # E. The greeting picked between the two quests (both running), then with the priority 90 quest stopped. Last:
    # an activation opens the dialogue, which may wait for input.
    b.drive("start", quest="q_low")
    b.call("StartQuest", [b.plugin, b.id("q_low"), 0, 0, 1], question="startcall", quest="q_low")
    b.flush()
    _place(b, ax + HELLO_NEAR[0], ay + HELLO_NEAR[1], face=(ax, ay))
    b.drive("activate", nth=1)
    b.call("ActivateRef", [b.plugin, b.id(ACTOR)], question="activatecall", nth=1)
    b.flush(GREETING_MS)
    _quest_state(b, "greeting1", ("q_high", "q_low"), stages)
    b.drive("stop", quest="q_high")
    b.call("QuestStop", [b.plugin, b.id("q_high")], question="stopcall", quest="q_high")
    b.flush(tp_design.WAIT_PER_ROUND)
    b.drive("activate", nth=2)
    b.call("ActivateRef", [b.plugin, b.id(ACTOR)], question="activatecall", nth=2)
    b.flush(GREETING_MS)
    _quest_state(b, "greeting2", ("q_high", "q_low"), stages)


def steps(part, inputs, log):
    if part not in PARTS or inputs.get("design") != "tt":
        raise ValueError("the talk stage runs part T")
    b = tp_design._Builder(inputs, log)
    start(b)
    cell_check(b)
    part_t(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(tp_design.WAIT_AT_END)
    b.text.append("qqq")
    st = []
    for chunk in "\n".join(b.text).split("\ngate cell\n"):
        if st:
            st.append(dict(gate="cell"))
        st += parse_sequence(chunk + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("TP refused by the talk stage's safety check: " + "; ".join(refused))
    return st, b.reads


SAFE = ("open", "mark", "player", "formkind", "refinfo", "running", "stage", "stagedone", "globalvalue", "hitsarm",
        "deadref", "startquest", "stageset", "setglobal", "queststop", "activateref")
CONSOLE = re.compile(r"player\.aps osp_hits|coc osptsroom|player\.setpos [xy] -?[0-9]{1,3}|player\.setpos z 0"
                     r"|player\.setangle z [0-9]{1,3}")


def safety(step_list, inputs):
    """Every console command is the snapshot, the hit counter's attach, the load of our cell, a placement of the
    player on the stage's floor, a turn, or a probe call on SAFE with our plugin as its plugin."""
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low == "ospsnap" or CONSOLE.fullmatch(low):
                continue
            m = tp_design.PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command the talk stage does not send: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the talk stage's list")
            elif m.group(1) not in ("open", "mark", "player", "hitsarm") and f'"{PLUGIN_FILE}"' not in low:
                out.append(f"step {n}: a probe call on a plugin other than ours")
    return out


def describe(inputs):
    st, reads = steps("T", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    wait = tp_design.wait_seconds(st)
    return {"T": dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait / 60),
                      expected_minutes=math.ceil((wait + tp_design.BATCH_OVERHEAD_S * batches) / 60))}
