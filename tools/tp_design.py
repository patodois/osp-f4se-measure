# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP (docs/tp.md): the first sessions of the test profile (docs/test-profile.md) on our quest lab test plugin.

- TP0, the smoke cell: the cell check of the bench note (the plugin's index, its 23 forms and their kinds, the six
  references' bases and positions, the player at the cell's entry point in two reads 2 s apart, no quest of ours
  running, the globals at their defaults) and whether the activator, which has no model, can be activated. Nothing else changes.
- TP1, a first measurement on the quest lab, after the same cell check: stage log entry selection by conditions
  (G1), the six operator codes (G2), OR groups (G3), the comparison with a global (G4), three condition functions
  (G5), the repeat flag (G6), the startup stage against OnQuestInit (G7), and fragment order and instance with the
  stage event and a remote event (G8). The candidate readings and the decision rule are fixed in
  docs/tp1-protocol.md, whose SHA-256 is pinned here (PROTOCOL_SHA256) with the plugin's, its case file's and the
  writer's commit; the harness refuses to prepare a TP plan when any of them differs. The outcome is at best
  `observed`, labelled test profile.

The records are our own test records (docs/test-plugin.md of the engine repository): the inputs come from the
plugin's side files (`.ids.json`, the case file) under build/, with the plugin's expected load-order index; the base
records of the game the case names stay in the plan under build/, never here.

`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag).
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 2                   # 2 (tp-2): log lines read case-insensitively; the player's height is reported, not gated
TP1_PARTS = ("0", "1")
TP2_PARTS = ("2",)
TP3_PARTS = ("3",)
TP4_PARTS = ("4",)
PARTS = TP1_PARTS + TP2_PARTS + TP3_PARTS + TP4_PARTS
PROTOCOL = "docs/tp1-protocol.md"
PROTOCOL_SHA256 = "5aed17a987c1005a501c4980dd8e46376f12d0a57d4270ffefbd33a2243f13c3"
# TP2 (part 2): its own protocol, design version and digest; the start and the cell check are TP1's version 2.
TP2_VERSION = 1
TP2_PROTOCOL = "docs/tp2-protocol.md"
TP2_PROTOCOL_SHA256 = "70a4217d97a63ab56622dcfc47a662d7fe7daac29e77b52784ad9b383a7b4477"
# The quest lab plugin this design is for (fo4-testplugin's output; its side file names both hashes).
PLUGIN_FILE = "osp_test_questlab.esp"
PLUGIN_SHA256 = "fa845c4a2b4b49a0fc6a82f13722f40757a9926277ca6da3559ea8bd72f0735e"
CASE_SHA256 = "682bc97a3419d541416971d64e8ce107eca7592604cd9b9a812634c8ec1f7b7a"
WRITER_COMMIT = "3a832b6"
# The quest lab version 2 (tp-4 on): the same 23 records and scripts, the room floored by a grid of a solid tile (eight
# references more), so the player rests on the floor: the cell check reads every reference of the case and gates the
# height again (docs/tp4-protocol.md).
LAB2_PLUGIN_SHA256 = "401d469b97010fc8d85a10c28cb62b8d9500c40e23deb62ec1a9fdca201cafed"
LAB2_CASE_SHA256 = "53d3a6e9627605e4351736057b262bd8215fd0499c6cef5824c82718022085fc"
LAB2_WRITER_COMMIT = "e0986db"
LAB2_VERSION = 2              # 2 (tp-4b): the player's position reported, not gated; two settle traces at the entry
LAB2_PARTS = ("0", "2")
LAB2_PROTOCOL = "docs/tp4-protocol.md"
LAB2_PROTOCOL_SHA256 = "d257cefbd19652b1c2cc0843ebfe7480c85417818bef7fd9144fb62aadaac3d0"
# G14 (lab version 2 only, docs/tp4-protocol.md): tp-3's G11 left objectives inconclusive (objective 10 hidden after it
# was completed read not completed). New points: objective 20 shown, completed, hidden, shown again; objective 10
# shown, failed, hidden (index, action, value; actions as G11's).
G14_ACTIONS = ((20, 1, 1), (20, 2, 1), (20, 1, 0), (20, 1, 1), (10, 1, 1), (10, 3, 1), (10, 1, 0))
G14_RULE = "quest_objectives_v1"
FLOOR_TOP = 0.0               # the tiles' top face (the builder's drop check: 1,053 points rest at z 0)
REST_TOLERANCE = 2.0          # units: each height read within this of the floor's top
TRACES = 2                    # lab version 2, revision 4: Settle reads at the entry point, no placement (reported)
# The quest lab version 4 (tp-10 on, docs/tp10-protocol.md): version 3's records and scripts (q_entries' stage 50:
# [own stage == 50, own stage < 50, none]) in the walk gym's room (tp-5 held the player at rest there); the entry
# point at (0, -256, 0). The player's position and height gate again (revision 3's rule).
LAB4_PLUGIN_SHA256 = "2e292c902bdc90969aef938c70797cb8bb8d0d65cb69f9b30b7dea7f8a82d6f0"
LAB4_CASE_SHA256 = "d704f9010ab8aa268e3dc158f1a5f585bb50582e7d220d66698d4e78a003b064"
LAB4_WRITER_COMMIT = "a4bcaf0"
LAB4_VERSION = 4
LAB4_PROTOCOL = "docs/tp10-protocol.md"
LAB4_PROTOCOL_SHA256 = "acc9cee6bf1c7c85359a4fddbe042cd5590ab10290cfe4d6601404f09b8e7ac8"
LAB4_REFERENCES = ("r_coc", "r_marker", "r_marker2", "r_acti_1", "r_acti_2")
LAB4_PARTS = LAB2_PARTS + TP3_PARTS
# Quest lab version 5 (TP4, docs/tp4-preregistration.md): version 4's records, ids, editor ids and scripts unchanged,
# with new records from id 0x880 for the alias search, condition flags, more event handlers, OnQuestShutdown, the start
# cases and OnStageSet's item (the writer's bytes unchanged since a4bcaf0; 1fb145f lets its check pass an alias-flagged
# condition's parameter).
LAB5_PLUGIN_SHA256 = "cd2082c9952217677d5d4673048c9011a648b7378f3189ab4a04dea00198e42a"
LAB5_CASE_SHA256 = "31796012e7ab6fc5f408b193bfc44ba41243bb45bb26c494f5bba0e6d1314aaa"
LAB5_WRITER_COMMIT = "1fb145f"
LAB5_VERSION = 5
LAB5_PARTS = ("0",) + TP4_PARTS
LAB5_REFERENCES = LAB4_REFERENCES + ("r_search", "r_multi_a", "r_multi_b", "r_multi_c", "r_hidden", "r_trigger", "r_load")
LAB5_QUESTS = ("q_search", "q_flags", "q_trig", "q_stop", "q_required", "q_item")
LAB5_GLOBALS = dict(g_item=0)
TP4_VERSION = 1
TP4_PROTOCOL = "docs/tp4-preregistration.md"
TP4_PROTOCOL_SHA256 = "0" * 64
# G17's moves (player.setpos, x then y): into the trigger box (centre 512, 0; half extents 100) and out, then back to
# the entry point. A move's coordinate stays inside the lab cell's floor (|v| <= LAB_EXTENT).
G17_MOVES = ((("x", 512), ("y", 0)), (("y", -256),), (("x", 0),))
LAB_EXTENT = 1024
# Each TP4 rule: its group and sub-reading, the engine's readings, and the readings named beside them.
TP4_RULES = {
    "quest_alias_match_conditions_v1": ("G15", "conditions", ("matched",), ("empty", "other")),
    "quest_alias_match_placement_order_v1": ("G15", "order", ("first_placed",), ("middle", "last_placed", "empty",
                                                                                 "other")),
    "quest_alias_allow_disabled_v1": ("G15", "disabled", ("flag_decides",), ("never", "always", "other")),
    "cond_flag_parameters_v1": ("G16", None, ("alias_param",), ("not_alias", "swap_differs")),
    "vm_event_handlers_v1": ("G17", ("load", "cellattach", "trigger"), ("delivered",), ("not_delivered",)),
    "vm_event_alias_scripts_v1": ("G17", "alias", ("delivered",), ("not_delivered",)),
    "quest_stop_v1": ("G18", "shutdown", ("delivered_kept",), ("not_delivered", "not_kept")),
    "quest_start_v1": ("G18", ("start", "required"), ("running_unchanged", "starts"), ("restarted", "stopped",
                                                                                      "fails")),
    "quest_on_stage_set_v1": ("G19", None, ("selected_entry",), ("first_entry", "last_entry", "other")),
}
# TP3 (docs/tp3-preregistration.md): the quest lab's pre-registered run on lab version 4, G1 to G14 in one launch,
# each rule's engine prediction and the readings earlier runs observed fixed as named candidates before the run.
TP3_VERSION = 1
TP3_PROTOCOL = "docs/tp3-preregistration.md"
TP3_PROTOCOL_SHA256 = "cf2bdad97e7f4c590181b5429559a960a897123c4b40fcd6176fc2cb93a4f557"
# rule -> (groups, the key of its reading in each group's analysis (None: the group's own; a tuple: those functions'),
# a dict: per group), the readings that agree with the engine's rule as worded, the reading tp-1 to tp-10 observed).
# A rule read in two groups, or on two functions, agrees when every reading is an engine reading and departs when
# all are one same other reading. Rules the lab records but does not judge
# (quest_set_stage_v1, vmad_property_sets_variable_v1) stay out.
TP3_RULES = {
    "quest_stage_log_entry_v1": (("G1", "G13"), None, ("first_after", "first_before"), "every_before"),
    "cond_log_entry_state_v1": (("G1", "G13"), None, ("first_after", "every_after"), "every_before"),
    "cond_compare_ops_v1": (("G2",), None, ("standard",), "standard"),
    "cond_fn_74_global_value_v1": (("G2",), None, ("standard",), "standard"),
    "cond_list_or_groups_v1": (("G3",), None, ("and_of_or_groups",), "and_of_or_groups"),
    "cond_use_global_v1": (("G4",), None, ("global_value",), "global_value"),
    "cond_fn_58_quest_stage_v1": (("G5",), ("fn58",), ("as_written",), "as_written"),
    "cond_fn_59_stage_done_v1": (("G5",), ("fn59",), ("as_written",), "as_written"),
    "quest_repeated_stage_v1": (("G6",), None, ("flag_only",), "flag_only"),
    "quest_start_v1": (("G7",), None, ("startup_then_init",), "startup_then_init"),
    "quest_stage_fragment_order_v1": (("G8",), "order", ("nested",), "nested"),
    "quest_fragment_instance_v1": (("G8",), "instance", ("one_instance_kept",), "not_kept"),
    "quest_on_stage_set_v1": (("G8",), "stageset", ("after_fragment",), "before_fragment"),
    "vm_remote_events_v1": (("G8",), "remote", ("received",), "received"),
    "vmad_reference_scripts_v1": (("G9",), None, ("base_then_reference",), "reference_replaces"),
    "quest_alias_forced_reference_v1": (("G10",), "forced", ("forced_while_running",), "forced_while_running"),
    "vmad_alias_value_v1": (("G10",), "alias_value", ("alias_values",), "alias_values"),
    "vm_event_alias_scripts_v1": (("G10",), "alias_event", ("while_filled",), "while_filled"),
    "quest_objectives_v1": (("G11", "G14"), {"G11": "objectives", "G14": None}, ("as_set", "kept"),
                            "hide_clears_completed"),
    "quest_stop_v1": (("G11",), "stop", ("kept",), "kept"),
    "cond_fn_56_quest_running_v1": (("G12",), ("fn56",), ("as_written",), "as_written"),
    "cond_fn_72_reference_base_v1": (("G12",), ("fn72",), ("as_written",), "as_written"),
    "cond_fn_47_item_count_v1": (("G12",), ("fn47",), ("as_written",), "as_written"),
    "cond_run_on_subject_v1": (("G12",), ("fn72", "fn47"), ("as_written",), "as_written"),
}
G13_STAGE50 = ("q_entries", 50)   # [== 50, < 50, none]: separates reading the stage before from after, first from every
STILL_TOLERANCE = 1.0         # units: the two reads 2 s apart differ by less than this
CELL = "ospqlRoom"            # our cell's editor ID (coc)
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_ARM = 2000
WAIT_AFTER_LOAD = 15000
STAND_MS = 2000               # the player's position read twice, this far apart
POSITION_TOLERANCE = 0.5      # units: a reference (and the player, in x and y) is where the case puts it
V1_STAND_TOLERANCE = 1.0      # version 1 only (tp-1): the player stood when z moved less than this
WAIT_PER_ROUND = 4000         # one QuestRound or StageSet alone in its batch
WAIT_PER_CONSOLE = 3000
WAIT_AT_END = 8000
BATCH_OVERHEAD_S = 8          # PK1's per-batch overhead (console typing, opening, closing)
KINDS = dict(GLOB="global", KYWD="keyword", ACTI="activator", CELL="cell", REFR="reference", QUST="quest")
GLOBAL_DEFAULTS = dict(g_entry=0, g_ops=1, g_cmp=1, g_or_a=0, g_or_b=0, g_or_c=0)
# G2: the six operator codes at stages 100..105, each against 1.0, at these values of g_ops.
OPS_VALUES = (0, 1, 2)
# G3: the OR globals' eight combinations (A, B, C), at stages 200 ([A or, B, C]) and 210 ([A, B or, C]).
OR_COMBINATIONS = tuple((a, b, c) for a in (0, 1) for b in (0, 1) for c in (0, 1))
# G4: (g_ops, g_cmp) at stage 300 (g_ops == the value of global g_cmp).
GLOBAL_PAIRS = ((1, 1), (1, 2), (2, 2), (0, 1), (2, 1))
RULES = dict(entries="quest_stage_log_entry_v1", state="cond_log_entry_state_v1", ops="cond_compare_ops_v1",
             orgroups="cond_list_or_groups_v1", useglobal="cond_use_global_v1", repeat="quest_repeated_stage_v1",
             start="quest_start_v1", order="quest_stage_fragment_order_v1", stageset="quest_on_stage_set_v1",
             instance="quest_fragment_instance_v1", remote="vm_remote_events_v1", setstage="quest_set_stage_v1",
             fn58="cond_fn_58_quest_stage_v1", fn59="cond_fn_59_stage_done_v1", fn74="cond_fn_74_global_value_v1")
QUESTS = ("q_entries", "q_order", "q_repeat", "q_norepeat", "q_start", "q_objectives", "q_alias", "q_conditions")
REFERENCES = ("r_floor", "r_coc", "r_marker", "r_marker2", "r_acti_1", "r_acti_2")
# TP2 (docs/tp2-protocol.md). The stages of the case's conditions it reads (checked against the case file).
FN56 = ("q_conditions", 10)                     # [fn 56, q_alias == 1]
FN72 = (("q_alias", 10), ("q_alias", 20), ("q_conditions", 40))   # [fn 72 on alias 0 (run-on 5) == base]
FN47 = ("q_conditions", 60)                     # [fn 47 on a reference (run-on 2), an item, >= a value]
FN47_OFFSETS = (-1, 0, 1)                       # the holder's count set to the value plus each, in this order
OBJECTIVES = (10, 20)
# (objective, action, value): 1 SetObjectiveDisplayed, 2 SetObjectiveCompleted, 3 SetObjectiveFailed.
OBJECTIVE_ACTIONS = ((10, 1, 1), (10, 2, 1), (20, 3, 1), (10, 1, 0))
TP2_RULES = dict(refscripts="vmad_reference_scripts_v1", propvar="vmad_property_sets_variable_v1",
                 forced="quest_alias_forced_reference_v1", aliasvalue="vmad_alias_value_v1",
                 objectives="quest_objectives_v1", stop="quest_stop_v1", fn56="cond_fn_56_quest_running_v1",
                 fn72="cond_fn_72_reference_base_v1", fn47="cond_fn_47_item_count_v1",
                 runon="cond_run_on_subject_v1", entries="quest_stage_log_entry_v1",
                 state="cond_log_entry_state_v1")


def design_digest():
    """SHA-256 of the fixed design (constants only, no records of the game)."""
    text = json.dumps(dict(version=VERSION, parts=TP1_PARTS, plugin=PLUGIN_SHA256, case=CASE_SHA256, writer=WRITER_COMMIT,
                           cell=CELL, stand=[STAND_MS, "xy"], position=POSITION_TOLERANCE,
                           waits=[WAIT_AFTER_OPEN, WAIT_AFTER_ARM, WAIT_AFTER_LOAD, WAIT_PER_ROUND, WAIT_PER_CONSOLE,
                                  WAIT_AT_END], defaults=GLOBAL_DEFAULTS, ops=OPS_VALUES, ors=OR_COMBINATIONS,
                           pairs=GLOBAL_PAIRS, rules=RULES), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ------------------------------------------------------------------------------------------- inputs

def _object_id(text):
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", text):
        raise ValueError("an object ID is six hexadecimal digits")
    return int(text, 16)


def make_inputs(plugin, mod_index):
    """The TP inputs from the test plugin's side files (test_profile.load_test_plugin's record) and the plugin's
    expected load-order index: our forms by role, the references' bases (load-order form IDs, as the script engine
    prints them) and positions, the globals' defaults."""
    pins = {(PLUGIN_SHA256, CASE_SHA256): 1, (LAB2_PLUGIN_SHA256, LAB2_CASE_SHA256): 2,
            (LAB4_PLUGIN_SHA256, LAB4_CASE_SHA256): 4, (LAB5_PLUGIN_SHA256, LAB5_CASE_SHA256): 5}
    lab = pins.get((plugin["sha256"], plugin["case_sha256"]))
    if lab is None or plugin["file"] != PLUGIN_FILE:
        raise ValueError("TP is fixed for the quest lab plugins named in tools/tp_design.py")
    if type(mod_index) is not int or not 1 <= mod_index <= 0xFD:
        raise ValueError("the test plugin's load-order index is 1..253")
    case = json.loads(open(plugin["case_file"], "rb").read())
    forms = {}
    for f in plugin["ids"]:
        if f["signature"] not in KINDS:
            raise ValueError("a form kind TP does not read: " + f["signature"])
        forms[f["role"]] = dict(id=_object_id(f["object_id"]), kind=KINDS[f["signature"]], edid=f.get("editor_id"))
    masters = [m if isinstance(m, str) else m.get("file") for m in case.get("masters", [])]

    def load_order_id(base):
        source, _, rest = base.partition(":")
        if source == "ours":
            return (mod_index << 24) | forms[rest]["id"]
        if source not in masters:
            raise ValueError("a reference's base is in a master the case does not name")
        return (masters.index(source) << 24) | _object_id(rest)

    refs, ref_roles = {}, []
    for cell in case["cells"]:
        for r in cell["references"]:
            refs[r["role"]] = dict(id=forms[r["role"]]["id"], base=load_order_id(r["base"]),
                                   position=[float(v) for v in r["position"]],
                                   **({"disabled": bool(r.get("disabled", False))} if lab >= 4 else {}))
            ref_roles.append(r["role"])
    quests = QUESTS + (LAB5_QUESTS if lab == 5 else ())
    defaults = dict(GLOBAL_DEFAULTS, **(LAB5_GLOBALS if lab == 5 else {}))
    wanted = LAB5_REFERENCES if lab == 5 else LAB4_REFERENCES if lab == 4 else REFERENCES
    missing = [r for r in wanted if r not in refs] + [q for q in quests if q not in forms]
    missing += [g for g in defaults if g not in forms]
    if missing:
        raise ValueError("the case lacks roles TP reads: " + ", ".join(missing))
    globals_ = {g["role"]: g for g in case.get("globals", [])}
    for role, value in defaults.items():
        given = globals_.get(role, {}).get("value")
        if given is not None and float(given) != float(value):
            raise ValueError("the case's default of " + role + " is not the one TP's readings assume")
    # Lab version 2 (revision 4, tp-4b): tp-1 to tp-4 never read the player resting on the floor (heights -0.6 to
    # -120, moving up to 45 units in 2 s; in tp-4, y moving 7 units in 2 s), so its position is reported, not gated.
    # Lab version 4: the walk gym's room, where tp-5 read the player at rest at this entry point: both gate again.
    gates = dict(rest_gate=False, xy_gate=False) if lab == 2 else dict(rest_gate=True, xy_gate=True) if lab >= 4 else {}
    lab5 = dict(quests=list(quests), global_defaults=defaults, tp4=_tp4_facts(case, refs)) if lab == 5 else {}
    return dict(plugin=PLUGIN_FILE, mod_index=mod_index, forms=forms, refs=refs, lab=lab, **gates, **lab5,
                ref_roles=list(REFERENCES) if lab == 1 else ref_roles,
                cell_id=forms["room"]["id"], load_order_base=mod_index << 24,
                tp2=_tp2_facts(case, refs, load_order_id))


def _tp4_facts(case, placed):
    """What TP4's readings assume of the case, checked: q_search's four searched aliases (optional; the last two on
    the disabled reference's base, only the fourth allowing disabled), r_multi_a to r_multi_c in id order, q_item's
    stage 10 with three entries of which only the second holds at the global's default, and the trigger box's
    extents around G17's inside point."""
    quests = {q["role"]: q for q in case.get("quests", [])}
    refs = {r["role"]: r for c in case["cells"] for r in c["references"]}
    for role in ("r_search", "r_hidden", "r_trigger", "r_load"):
        if not refs[role]["base"].startswith("ours:"):
            raise ValueError("TP4's searched and scripted references are on bases of ours")
    flags = [a.get("flags", 0) for a in quests["q_search"]["aliases"]]
    if [a["id"] for a in quests["q_search"]["aliases"]] != [0, 1, 2, 3] or flags != [2, 2, 2, 0x82]:
        raise ValueError("q_search is not the four optional searched aliases TP4 reads")
    ids = [placed[r]["id"] for r in ("r_multi_a", "r_multi_b", "r_multi_c")]
    if ids != sorted(ids) or not refs["r_hidden"].get("disabled"):
        raise ValueError("the searched references are not as TP4 reads them")
    st = [s for s in quests["q_item"]["stages"] if s["stage"] == 10][0]
    values = [float(e["conditions"][0]["value"]) for e in st["entries"]]
    if values != [5.0, 0.0, 7.0]:
        raise ValueError("q_item's stage 10 is not [5, 0, 7] on the global")
    t = refs["r_trigger"]
    inside = dict(x=512, y=0)
    if any(abs(inside[a] - t["position"][k]) >= t["primitive"]["bounds"][k] for k, a in enumerate("xy")):
        raise ValueError("G17's inside point is not inside the trigger box")
    return dict(multi=["r_multi_a", "r_multi_b", "r_multi_c"], item_entries=3, item_holds=1)


def tp2_digest():
    """SHA-256 of TP2's fixed design (constants only, no records of the game)."""
    text = json.dumps(dict(version=TP2_VERSION, parts=TP2_PARTS, plugin=PLUGIN_SHA256, case=CASE_SHA256,
                           writer=WRITER_COMMIT, cell=design_digest(), fn56=FN56, fn72=FN72, fn47=FN47,
                           offsets=FN47_OFFSETS, objectives=OBJECTIVES, actions=OBJECTIVE_ACTIONS,
                           waits=[WAIT_PER_ROUND, WAIT_AT_END], rules=TP2_RULES), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _tp2_facts(case, refs, load_order_id):
    """What TP2's readings need from the case: whether each fn 72 condition holds (its alias's forced reference's
    base against the record it names), and fn 47's holder, item, operator and value (plugin and object ID, read at
    run time from the case under build/, never written here)."""
    quests = {q["role"]: q for q in case.get("quests", [])}

    def condition(quest, stage, function):
        for st in quests.get(quest, {}).get("stages", []):
            if st["stage"] == stage:
                found = [c for e in st["entries"] for c in e.get("conditions", []) if c["function"] == function]
                if len(found) == 1 and len(st["entries"]) == 2 and "conditions" not in st["entries"][1]:
                    return found[0]
        raise ValueError(f"the case's {quest} stage {stage} is not the [fn {function}, none] stage TP2 reads")

    def split(text):
        source, _, rest = text.partition(":")
        return source, _object_id(rest)

    c = condition(*FN56, 56)
    if c.get("param1") != "ours:q_alias" or c.get("op") != 0 or float(c.get("value")) != 1.0:
        raise ValueError("fn 56's condition is not [q_alias running == 1]")
    fn72 = []
    for quest, stage in FN72:
        c = condition(quest, stage, 72)
        if c.get("run_on") != 5 or c.get("op") != 0 or float(c.get("value")) != 1.0:
            raise ValueError("a fn 72 condition does not run on an alias, == 1")
        alias = next(a for a in quests[quest].get("aliases", []) if a["id"] == c.get("param3", 0))
        held = alias["forced_reference"].partition(":")[2]
        fn72.append(dict(quest=quest, stage=stage, holds=refs[held]["base"] == load_order_id(c["param1"])))
    c = condition(*FN47, 47)
    if c.get("run_on") != 2 or c.get("op") != 3 or not 1 <= float(c.get("value")) <= 1000:
        raise ValueError("fn 47's condition is not [a reference's count >= a value of 1..1000]")
    (hp, hi), (ip, ii) = split(c["reference"]), split(c["param1"])
    if ip == "ours" or hp == "ours":
        raise ValueError("fn 47's holder and item are records of a master")
    return dict(fn72=fn72, fn47=dict(holder_plugin=hp, holder_id=hi, item_plugin=ip, item_id=ii,
                                    value=int(float(c["value"]))))


def lab2_digest():
    """SHA-256 of the quest lab version 2's design (its pins, the cell check's gates, and TP2's digest)."""
    text = json.dumps(dict(version=LAB2_VERSION, parts=LAB2_PARTS, plugin=LAB2_PLUGIN_SHA256, case=LAB2_CASE_SHA256,
                           writer=LAB2_WRITER_COMMIT, floor=FLOOR_TOP, rest=REST_TOLERANCE, still=STILL_TOLERANCE,
                           stand_ms=STAND_MS, position=POSITION_TOLERANCE, tp1=design_digest(), tp2=tp2_digest(),
                           g14=[G14_ACTIONS, G14_RULE], revision=4, traces=TRACES, gated=["forms", "refs", "quests",
                                                                                          "globals"]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def lab4_digest():
    """SHA-256 of the quest lab version 4's design (its pins, the gates, TP2's digest, G13's stage 50, G14)."""
    text = json.dumps(dict(version=LAB4_VERSION, parts=LAB2_PARTS, plugin=LAB4_PLUGIN_SHA256, case=LAB4_CASE_SHA256,
                           writer=LAB4_WRITER_COMMIT, floor=FLOOR_TOP, rest=REST_TOLERANCE, still=STILL_TOLERANCE,
                           stand_ms=STAND_MS, position=POSITION_TOLERANCE, tp1=design_digest(), tp2=tp2_digest(),
                           g14=[G14_ACTIONS, G14_RULE], g13=G13_STAGE50, traces=TRACES, references=LAB4_REFERENCES,
                           gated=["player", "height", "forms", "refs", "disabled", "quests", "globals"]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def tp3_digest():
    """SHA-256 of TP3's design: lab version 4's, the two parts' groups in one launch, and the rule table."""
    text = json.dumps(dict(version=TP3_VERSION, parts=TP3_PARTS, lab4=lab4_digest(), rules=TP3_RULES,
                           order=["part 1's groups G1 to G8", "part 2's groups G9 to G14"],
                           g1_candidates=["first_after", "every_after", "first_before", "every_before", "every"]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def lab5_digest():
    """SHA-256 of the quest lab version 5's design (TP4): its pins, the gates, the groups' constants and rules."""
    text = json.dumps(dict(version=LAB5_VERSION, tp4=TP4_VERSION, parts=LAB5_PARTS, plugin=LAB5_PLUGIN_SHA256,
                           case=LAB5_CASE_SHA256, writer=LAB5_WRITER_COMMIT, floor=FLOOR_TOP, rest=REST_TOLERANCE,
                           still=STILL_TOLERANCE, stand_ms=STAND_MS, position=POSITION_TOLERANCE, traces=TRACES,
                           references=LAB5_REFERENCES, quests=LAB5_QUESTS, globals=LAB5_GLOBALS, moves=G17_MOVES,
                           extent=LAB_EXTENT, rules=TP4_RULES,
                           gated=["player", "height", "forms", "refs", "disabled", "quests", "globals"]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def protocol_of(part, lab=1):
    """(path, SHA-256) of the protocol fixed for a part on a lab version."""
    if part in TP4_PARTS or lab == 5:
        if lab != 5:
            raise ValueError("TP4 runs on the quest lab version 5 only (docs/tp4-preregistration.md)")
        return TP4_PROTOCOL, TP4_PROTOCOL_SHA256
    if part in TP3_PARTS:
        if lab != 4:
            raise ValueError("TP3 runs on the quest lab version 4 only (docs/tp3-preregistration.md)")
        return TP3_PROTOCOL, TP3_PROTOCOL_SHA256
    if lab == 4:
        return LAB4_PROTOCOL, LAB4_PROTOCOL_SHA256
    if lab == 2:
        return LAB2_PROTOCOL, LAB2_PROTOCOL_SHA256
    return (TP2_PROTOCOL, TP2_PROTOCOL_SHA256) if part in TP2_PARTS else (PROTOCOL, PROTOCOL_SHA256)


def version_of(part, lab=1):
    if lab == 5:
        return 400 + TP4_VERSION      # 401: TP4, the pre-registered run on lab version 5
    if part in TP3_PARTS:
        return 300 + TP3_VERSION      # 301: TP3, the pre-registered run on lab version 4
    if lab == 4:
        return 100 + LAB4_VERSION     # 104: the lab version 4 design
    if lab == 2:
        return 100 + LAB2_VERSION     # 102: the lab version 2 design, revision 4 (101: tp-4, the height gated)
    return TP2_VERSION if part in TP2_PARTS else VERSION


def digest_of(part, lab=1):
    if lab == 5:
        return lab5_digest()
    if part in TP3_PARTS:
        return tp3_digest()
    if lab == 4:
        return lab4_digest()
    if lab == 2:
        return lab2_digest()
    return tp2_digest() if part in TP2_PARTS else design_digest()


# ------------------------------------------------------------------------------------------- batches

class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log, self.plugin = inputs, log, inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0

    def id(self, role):
        return self.inputs["forms"][role]["id"]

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

    def drive(self, question, **meaning):
        """A mark read alone in its batch before a drive that writes its own line only after it acts (the probe's
        StartQuest and ActivateRef, a console line): what our scripts write after the mark belongs to the drive."""
        self.flush()
        self.call("Mark", [], question=question, **meaning)
        self.flush()

    def console(self, *lines, wait=WAIT_PER_CONSOLE, **meaning):
        """The drive's mark, then the console lines alone in their batch, then a wait."""
        self.drive("console", lines=list(lines), **meaning)
        self.text.extend(lines)
        self.wait(wait)

    # ------------------------------------------------------------------ the pieces
    def round(self, group, quest, stage, first=None, values=(), **meaning):
        """QuestRound alone in its batch: Reset, Start when not running, the globals from `first` set to `values`,
        SetStage(stage)."""
        digits = int("".join(str(v) for v in values)) if values else 0
        if any(not 0 <= v <= 9 for v in values) or len(values) > 3:
            raise ValueError("a round sets up to three globals to one digit each")
        self.flush()
        self.call("QuestRound", [self.plugin, self.id(quest), stage, self.id(first) if first else 0, len(values),
                                 digits], question="round", group=group, quest=quest, stage=stage,
                  first=first, values=list(values), **meaning)
        self.flush(WAIT_PER_ROUND)

    def stage(self, group, quest, stage, **meaning):
        self.flush()
        self.call("StageSet", [self.plugin, self.id(quest), stage], question="stageset", group=group, quest=quest,
                  stage=stage, **meaning)
        self.flush(WAIT_PER_ROUND)

    def reset(self, group, quest, start=True, **meaning):
        """QuestReset alone in its batch; with start, Start after it when the quest is not running (as a round)."""
        self.flush()
        self.call("QuestReset", [self.plugin, self.id(quest), int(start)], question="reset", group=group, quest=quest,
                  start=start, **meaning)
        self.flush(WAIT_PER_ROUND)

    def stop(self, group, quest, **meaning):
        self.flush()
        self.call("QuestStop", [self.plugin, self.id(quest)], question="stop", group=group, quest=quest, **meaning)
        self.flush(WAIT_PER_ROUND)

    def read_quest(self, group, quest, stage, **meaning):
        self.call("Running", [self.plugin, self.id(quest)], question="running", group=group, quest=quest, **meaning)
        self.call("Stage", [self.plugin, self.id(quest)], question="stage", group=group, quest=quest, **meaning)
        self.call("StageDone", [self.plugin, self.id(quest), stage], question="stagedone", group=group, quest=quest,
                  stage=stage, **meaning)
        self.flush()


def start(b):
    """The log, the hit counter on the player (our scripts log through it), then our cell."""
    b.text += [probe_command("Open", b.log, "open")]
    b.wait(WAIT_AFTER_OPEN)
    b.text += ["player.aps osp_hits"]
    b.wait(WAIT_AFTER_ARM)
    b.call("HitsArm", [], question="arm")
    b.flush()
    b.text += [f"coc {CELL}"]
    b.wait(WAIT_AFTER_LOAD)
    b.text += ["snapshot cell"]


def cell_check(b):
    """The bench note's cell check, in reads; a gate step follows it (the harness stops on a mismatch)."""
    b.call("Player", [], question="stand", phase="first")
    b.flush(STAND_MS)
    b.call("Player", [], question="stand", phase="second")
    b.flush()
    if b.inputs.get("lab", 1) >= 2:
        # Revision 4 (and lab version 4): where the player is over 4 s of game time, twice, without a placement (reported).
        for n in range(TRACES):
            b.flush()
            b.call("Settle", [], question="trace", nth=n)
            b.pending = 0
            b.wait(4000 + 2500)
    for role, f in b.inputs["forms"].items():
        b.call("FormKind", [b.plugin, f["id"]], question="formkind", role=role)
    b.flush()
    for role in b.inputs.get("ref_roles", REFERENCES):
        b.call("RefInfo", [b.plugin, b.id(role)], question="ref", role=role)
    b.flush()
    for role in b.inputs.get("quests", QUESTS):
        b.call("Running", [b.plugin, b.id(role)], question="running", role=role, phase="cell")
    b.flush()
    for role in b.inputs.get("global_defaults", GLOBAL_DEFAULTS):
        b.call("GlobalValue", [b.plugin, b.id(role)], question="global", role=role, phase="cell")
    b.flush()
    b.call("Mark", [], question="cellcheck")
    b.flush()
    b.text.append("gate cell")


def part_0(b):
    for role in ("r_acti_1", "r_acti_2"):
        b.drive("activate", role=role)
        b.call("ActivateRef", [b.plugin, b.id(role)], question="activatecall", role=role)
        b.flush(WAIT_PER_ROUND)


def part_1(b):
    # G1: which log entries of a stage run (first holding only, every holding, every), and when the conditions are
    # evaluated (stage 20's first entry holds only when GetStage is already 20).
    for value in (0, 1, 2):
        for stage in (10, 40):
            b.round("G1", "q_entries", stage, "g_entry", (value,))
    b.round("G1", "q_entries", 20, case="state")
    b.stage("G1", "q_entries", 30, case="state", after=20)
    # G2: the operator codes 0..5 (stages 100..105, each against 1.0) at g_ops 0, 1, 2.
    for value in OPS_VALUES:
        for stage in range(100, 106):
            b.round("G2", "q_conditions", stage, "g_ops", (value,))
    # G3: OR groups, the eight combinations at stages 200 and 210.
    for combo in OR_COMBINATIONS:
        for stage in (200, 210):
            b.round("G3", "q_conditions", stage, "g_or_a", combo)
    # G4: the comparison value taken from a global (stage 300), and stage 50 (fn 74 against a value) as its control.
    for pair in GLOBAL_PAIRS:
        b.round("G4", "q_conditions", 300, "g_ops", pair)
    for value in (1, 0):
        b.round("G4", "q_conditions", 50, "g_ops", (value,), case="control")
    # G5: condition functions 58 (GetStage) and 59 (GetStageDone) of another quest of ours, each side of the test.
    b.round("G5", "q_entries", 10, "g_entry", (0,), case="setup", sets="q_entries at 10")
    b.round("G5", "q_conditions", 20, case="fn58", holds=True)
    b.round("G5", "q_entries", 40, "g_entry", (0,), case="setup", sets="q_entries at 40")
    b.round("G5", "q_conditions", 20, case="fn58", holds=False)
    b.round("G5", "q_entries", 30, case="setup", sets="q_entries stage 30 done")
    b.round("G5", "q_conditions", 30, case="fn59", holds=True)
    b.round("G5", "q_entries", 10, "g_entry", (0,), case="setup", sets="q_entries reset, stage 30 not done")
    b.round("G5", "q_conditions", 30, case="fn59", holds=False)
    # G6: a stage set twice (by the probe), a third time by the console, then 20, then 10 again; with and without
    # the repeat flag.
    for quest, edid in (("q_repeat", True), ("q_norepeat", False)):
        b.reset("G6", quest)
        b.stage("G6", quest, 10, nth=1)
        b.stage("G6", quest, 10, nth=2)
        b.console(f"setstage {b.inputs['forms'][quest]['edid']} 10", case="console", quest=quest, group="G6")
        b.read_quest("G6", quest, 10, phase="after console")
        b.stage("G6", quest, 20, nth=1)
        b.stage("G6", quest, 10, nth=3)
    # G7: the startup stage against OnQuestInit: by the probe's Start, then stopped, reset and started by the console.
    b.read_quest("G7", "q_start", 5, phase="before")
    b.drive("start", group="G7", route="probe")
    b.call("StartQuest", [b.plugin, b.id("q_start"), 0, 0, 0], question="startcall", group="G7", route="probe")
    b.flush(WAIT_PER_ROUND)
    b.read_quest("G7", "q_start", 5, phase="after probe start")
    b.stop("G7", "q_start")
    b.reset("G7", "q_start", start=False)
    b.console(f"startquest {b.inputs['forms']['q_start']['edid']}", case="console", quest="q_start", group="G7")
    b.read_quest("G7", "q_start", 5, phase="after console start")
    # G8: fragment order (stage 10's fragment sets 20), the fragment instance (a variable kept to stage 30), the stage
    # event and the remote event the start quest registered for in its OnQuestInit.
    b.reset("G8", "q_order")
    b.stage("G8", "q_order", 10)
    b.stage("G8", "q_order", 30)
    b.read_quest("G8", "q_order", 20, phase="end")


def activate(b, role, **meaning):
    b.drive("activate", role=role, **meaning)
    b.call("ActivateRef", [b.plugin, b.id(role)], question="activatecall", role=role, **meaning)
    b.flush(WAIT_PER_ROUND)


def alias_refs(b, phase):
    for alias in (0, 1):
        b.call("AliasRef", [b.plugin, b.id("q_alias"), alias], question="aliasref", group="G10", alias=alias,
               phase=phase)
    b.flush()


def objective(b, index, action, value, phase, group="G11", **meaning):
    b.call("Objective", [b.plugin, b.id("q_objectives"), index, action, value], question="objective", group=group,
           index=index, action=action, value=value, phase=phase, **meaning)
    b.flush()


def part_2(b):
    """TP2 (docs/tp2-protocol.md). Every round of a stage with [condition, none] entries also counts for G13."""
    f47 = b.inputs["tp2"]["fn47"]
    holds72 = {(r["quest"], r["stage"]): r["holds"] for r in b.inputs["tp2"]["fn72"]}
    # G9: the activator's properties on a reference without its own script entry and one with it (pShared only).
    for role in ("r_acti_1", "r_acti_2"):
        activate(b, role, group="G9")
    # G10: the alias quest's forced references before it runs, running, and stopped; its script's properties
    # naming aliases (OnQuestInit); OnActivate of the alias that holds r_acti_1, filled and not.
    alias_refs(b, "before")
    b.drive("start", group="G10")
    b.reset("G10", "q_alias")
    alias_refs(b, "running")
    activate(b, "r_acti_1", group="G10", phase="running")
    # G12 fn 72 on an alias (run-on 5): q_alias's stages 10 and 20 (the quest keeps running after a round).
    for quest, stage in FN72[:2]:
        b.round("G12", quest, stage, case="fn72", holds=holds72[(quest, stage)])
    b.round("G12", *FN56, case="fn56", holds=True)
    b.stop("G10", "q_alias")
    alias_refs(b, "stopped")
    activate(b, "r_acti_1", group="G10", phase="stopped")
    b.round("G12", *FN56, case="fn56", holds=False)
    b.round("G12", *FN72[2], case="fn72", holds=holds72[FN72[2]])
    # G12 fn 47 on a reference (run-on 2): the holder's count set to value - 1, value, value + 1 before each round.
    for offset in FN47_OFFSETS:
        count = f47["value"] + offset
        b.flush()
        b.call("SetCount", [f47["holder_plugin"], f47["holder_id"], f47["item_plugin"], f47["item_id"], count],
               question="setcount", group="G12", target=count)
        b.flush()
        b.round("G12", *FN47, case="fn47", holds=count >= f47["value"], count=count)
    # G13: tp-1's G1 reading at the one stage of the case whose condition reads its own quest's stage, twice.
    for nth in (1, 2):
        b.round("G13", "q_entries", 20, case="state", nth=nth)
    if b.inputs.get("lab", 1) == 4:
        # Lab version 4: the second stage reading its own quest's stage, [== 50, < 50, none], twice.
        for nth in (1, 2):
            b.round("G13", *G13_STAGE50, case="state3", nth=nth)
    # G11: objectives, after a reset with start; then the quest stopped.
    b.reset("G11", "q_objectives")
    for index in OBJECTIVES:
        objective(b, index, 0, 0, "start")
    for index, action, value in OBJECTIVE_ACTIONS:
        objective(b, index, action, value, "set")
    b.stop("G11", "q_objectives")
    for index in OBJECTIVES:
        objective(b, index, 0, 0, "stopped")
    if b.inputs.get("lab", 1) >= 2:
        # G14: hiding a completed objective, at new points, after a reset with start.
        b.reset("G14", "q_objectives")
        for step, (index, action, value) in enumerate(G14_ACTIONS):
            objective(b, index, action, value, "g14", group="G14", step=step)


def part_4(b):
    """TP4 (docs/tp4-preregistration.md), on lab version 5. G17's OnLoad and OnCellAttach of r_load come at the cell's
    load, before any drive (the analysis reads them there)."""
    q = lambda role: b.id(role)
    # G15: q_search started by the probe (its four aliases read in the same call), then each alias read again.
    b.drive("start", group="G15")
    b.call("StartQuest", [b.plugin, q("q_search"), 0, 0, 4], question="startcall", group="G15", quest="q_search")
    b.flush(WAIT_PER_ROUND)
    for alias in range(4):
        b.call("AliasRef", [b.plugin, q("q_search"), alias], question="aliasref", group="G15", alias=alias)
    b.flush()
    # G16: q_flags started (alias 0 forced to r_marker), then stages 10 (0x02), 20 (0x10) and 30 (no flag).
    b.reset("G16", "q_flags")
    b.call("AliasRef", [b.plugin, q("q_flags"), 0], question="aliasref", group="G16", alias=0)
    b.flush()
    for stage in (10, 20, 30):
        b.stage("G16", "q_flags", stage)
    # G17: q_trig started (its alias holds the trigger box), then the player into the box, out, and back.
    b.reset("G17", "q_trig")
    b.call("AliasRef", [b.plugin, q("q_trig"), 0], question="aliasref", group="G17", alias=0)
    b.flush()
    for n, move in enumerate(G17_MOVES):
        b.console(*[f"player.setpos {axis} {value}" for axis, value in move], group="G17", move=n)
        b.call("Player", [], question="moved", group="G17", move=n)
        b.flush()
    # G18: q_stop started and its stage 10 set; Start on it while it runs; then stopped. Then Start on q_required,
    # whose required alias nothing fills.
    # A mark before the reset and the stop: the quest's start and stop events may come before or after the probe's
    # own line, and the analysis reads them from the mark's drive and the action's.
    b.drive("drive", group="G18", case="init")
    b.reset("G18", "q_stop")
    b.stage("G18", "q_stop", 10)
    b.drive("start", group="G18", case="running")
    b.call("StartQuest", [b.plugin, q("q_stop"), 0, 0, 0], question="startcall", group="G18", case="running")
    b.flush(WAIT_PER_ROUND)
    b.read_quest("G18", "q_stop", 10, phase="after_start")
    b.drive("drive", group="G18", case="shutdown")
    b.stop("G18", "q_stop")
    b.read_quest("G18", "q_stop", 10, phase="stopped")
    b.drive("start", group="G18", case="required")
    b.call("StartQuest", [b.plugin, q("q_required"), 0, 0, 1], question="startcall", group="G18", case="required")
    b.flush(WAIT_PER_ROUND)
    b.call("Running", [b.plugin, q("q_required")], question="running", group="G18", quest="q_required",
           phase="required")
    b.flush()
    # G19: q_item started, then stage 10 (entries on the global == 5, == 0, == 7; the global stays 0).
    b.reset("G19", "q_item")
    b.stage("G19", "q_item", 10)


def steps(part, inputs, log):
    """(steps, reads) of one part."""
    if part not in PARTS:
        raise ValueError("TP part is 0, 1, 2, 3 or 4")
    if part in TP3_PARTS and inputs.get("lab", 1) != 4:
        raise ValueError("TP3 runs on the quest lab version 4 only (docs/tp3-preregistration.md)")
    if part in TP4_PARTS and inputs.get("lab", 1) != 5:
        raise ValueError("TP4 runs on the quest lab version 5 only (docs/tp4-preregistration.md)")
    if inputs.get("lab") == 5 and part not in LAB5_PARTS:
        raise ValueError("the quest lab version 5 runs parts 0 and 4 (docs/tp4-preregistration.md)")
    if inputs.get("lab", 1) in (2, 4) and part not in (LAB4_PARTS if inputs.get("lab") == 4 else LAB2_PARTS):
        raise ValueError("the quest lab versions 2 and 4 run parts 0 and 2, and version 4 part 3 (docs/tp4-protocol.md, "
                         "docs/tp10-protocol.md, docs/tp3-preregistration.md)")
    b = _Builder(inputs, log)
    start(b)
    cell_check(b)
    if part == "0":
        part_0(b)
    elif part == "1":
        part_1(b)
    elif part == "2":
        part_2(b)
    elif part == "4":
        part_4(b)
    else:
        part_1(b)       # TP3: part 1's groups, then part 2's, in one launch
        part_2(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("qqq")
    st = []
    for chunk in "\n".join(b.text).split("\ngate cell\n"):
        if st:
            st.append(dict(gate="cell"))
        st += parse_sequence(chunk + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("TP refused by the safety check: " + "; ".join(refused))
    return st, b.reads


PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "[^"]*"(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')
SAFE = ("open", "mark", "player", "formkind", "refinfo", "running", "stage", "stagedone", "globalvalue", "hitsarm",
        "questround", "stageset", "questreset", "queststop", "startquest", "activateref", "aliasref", "objective",
        "setcount", "settle", "questproperty", "queststate", "aliascollection")
SAFE_CONSOLE = re.compile(r"(?:player\.aps osp_hits|coc ospqlroom|setstage ospql[a-z]+ [0-9]{1,3}|startquest ospql[a-z]+)")
# Lab version 5 only (TP4's G17): the player moved on the floor of our cell, one axis (x or y) at a time, to a
# whole-number coordinate within the floor's extent.
SAFE_MOVE = re.compile(r"player\.setpos ([xy]) (-?[0-9]{1,4})")


def safety(step_list, inputs=None):
    """Every console command is the snapshot, a probe call on SAFE with our plugin's name as its plugin, the hit
    counter's attach, the load of our cell, or a stage set or start of a quest of ours by its editor ID. SetCount
    (TP2) is the one call on a master's records: only on the holder and item of the case's own fn 47 condition."""
    out = []
    f47 = ((inputs or {}).get("tp2") or {}).get("fn47")
    allowed = (f'"{f47["holder_plugin"]}" {f47["holder_id"]} "{f47["item_plugin"]}" {f47["item_id"]} '.casefold()
               if f47 else None)
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low == "ospsnap" or SAFE_CONSOLE.fullmatch(low):
                continue
            move = SAFE_MOVE.fullmatch(low)
            if move:
                if (inputs or {}).get("lab") != 5 or abs(int(move.group(2))) > LAB_EXTENT:
                    out.append(f"step {n}: a move TP allows only on the quest lab version 5, within its floor")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command TP does not send: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on TP's list")
            elif m.group(1) == "setcount":
                if not allowed or not re.search(r' "k[0-9]+" ' + re.escape(allowed) + r'[0-9]{1,4}$', low):
                    out.append(f"step {n}: SetCount on a holder or item other than the case's fn 47 condition's")
            elif m.group(1) not in ("open", "mark", "player", "hitsarm", "settle") and f'"{PLUGIN_FILE}"' not in low:
                out.append(f"step {n}: a probe call on a plugin other than ours")
    return out


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


def describe(inputs):
    """Counts of the design (no names): reads, batches and the expected minutes with the per-batch overhead."""
    out = {}
    lab = inputs.get("lab", 1)
    for p in (LAB5_PARTS if lab == 5 else LAB4_PARTS if lab == 4 else LAB2_PARTS if lab >= 2 else TP1_PARTS + TP2_PARTS):
        st, reads = steps(p, inputs, "osp_" + "0" * 32)
        batches = sum(1 for s in st if "commands" in s)
        out[p] = dict(reads=len(reads), batches=batches, wait_minutes=math.ceil(wait_seconds(st) / 60),
                      expected_minutes=math.ceil((wait_seconds(st) + BATCH_OVERHEAD_S * batches) / 60))
    return out


# ------------------------------------------------------------------------------------------- the log

LINE = re.compile(r"\bosp ([a-z][a-z0-9]{0,15}) ([a-z]+)((?: \S+)*)\s*$", re.I)


def log_lines(text):
    """[(tag, kind, words)] in the log's order, casefolded: the script engine keeps one copy of each string whatever its
    case, so a tag or word can come back in the case another script used first (tp-1 logged `k1` as `K1`)."""
    out = []
    for line in text.splitlines():
        m = LINE.search(line)
        if m:
            out.append((m.group(1).casefold(), m.group(2).casefold(), m.group(3).casefold().split()))
    return out


def _number(word):
    try:
        return float(word)
    except ValueError:
        return None


def cell_gate(text, inputs, reads):
    """The cell check from the log so far: (mismatches, complete). complete is False while the check's lines are not
    all in the log yet (the harness then goes on, and the analysis judges the check). The player's height is not part
    of it (version 2): in tp-1 it moved by tens of units between reads 2 s apart, x and y unchanged; the analysis
    reports it."""
    by_tag = {}
    for tag, kind, words in log_lines(text):
        by_tag.setdefault(tag, []).append((kind, words))
    wanted = [r for r in reads if r["question"] in ("stand", "formkind", "ref")
              or r["question"] in ("running", "global") and r.get("phase") == "cell"]
    if any(r["tag"] not in by_tag for r in wanted):
        return [], False
    bad, z = [], []
    entry = inputs["refs"][inputs.get("entry_role", "r_coc")]["position"][:2]
    for r in wanted:
        kind, words = by_tag[r["tag"]][0]
        q = r["question"]
        if q == "stand":
            xy = [_number(w) for w in words[:2]] if kind == "player" and len(words) >= 3 else [None, None]
            if inputs.get("xy_gate", True) and (None in xy or any(abs(a - e) > POSITION_TOLERANCE for a, e in zip(xy, entry))):
                bad.append(f"the player is not at the entry point ({r['phase']} read): {words[:2]}")
            z.append(_number(words[2]) if kind == "player" and len(words) >= 3 else None)
        elif q == "formkind":
            want = inputs["forms"][r["role"]]["kind"]
            if kind != "formkind" or len(words) != 2 or words[1] != want.casefold():
                bad.append(f"{r['role']}: kind {words[1:] if kind == 'formkind' else kind}, not {want}")
        elif q == "ref":
            ref = inputs["refs"][r["role"]]
            if kind != "ref" or len(words) != 8:
                bad.append(f"{r['role']}: not a reference")
                continue
            want_id = inputs["load_order_base"] | ref["id"]
            if int(words[0]) & 0xFFFFFFFF != want_id or int(words[1]) & 0xFFFFFFFF != ref["base"]:
                bad.append(f"{r['role']}: form or base differs")
            if int(words[2]) & 0xFFFFFFFF != inputs["load_order_base"] | inputs["cell_id"]:
                bad.append(f"{r['role']}: not in our cell")
            pos = [_number(w) for w in words[5:8]]
            if None in pos or any(abs(a - e) > POSITION_TOLERANCE for a, e in zip(pos, ref["position"])):
                bad.append(f"{r['role']}: position differs")
            if "disabled" in ref and words[3] != str(int(ref["disabled"])):
                bad.append(f"{r['role']}: disabled {words[3]}, not {int(ref['disabled'])}")
        elif q == "running":
            if kind != "running" or words != ["0"]:
                bad.append(f"{r['role']}: running {words}")
        elif q == "global":
            if kind != "global" or _number(words[0]) != float(inputs.get("global_defaults", GLOBAL_DEFAULTS)[r["role"]]):
                bad.append(f"{r['role']}: global {words}")
    if inputs.get("rest_gate", inputs.get("lab", 1) == 2) and (len(z) != 2 or None in z or any(abs(v - FLOOR_TOP) > REST_TOLERANCE for v in z)
                                      or abs(z[0] - z[1]) >= STILL_TOLERANCE):
        bad.append(f"the player does not rest on the floor: {z}")
    return bad, True
