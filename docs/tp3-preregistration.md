# TP3 pre-registration (test profile, quest lab version 4, every group in one launch)

Fixed before the run sheet existed, with the design (`tools/tp_design.py`, TP3 design version 1, recorded as design
version 301, TP3 design digest `851f840bb8e4b98240f984e7a3b4bdc66d60969da6b7f2146b8e5ebbaa64c2ae`, which covers lab
version 4's digest `bb623f036244255ecf8fb57f811b0f8bf8a0138df56ca405e2dcc5266ad5ab9e` and the rule table
`TP3_RULES`) and the analysis (`tools/analyze_tp.py`, `analyse` for part 3 and `tp3_rules`). The test plugin is the
quest lab version 4 of [tp10-protocol.md](tp10-protocol.md) (plugin SHA-256
`2e292c902bdc90969aef938c70797cb8bb8d0d65cb69f9b30b7dea7f8a82d6f0`, case file SHA-256
`d704f9010ab8aa268e3dc158f1a5f585bb50582e7d220d66698d4e78a003b064`, writer commit `a4bcaf0`), loaded alone in the test
profile ([test-profile.md](test-profile.md)). Original code is MIT OR Apache-2.0. One run (`--tp-part 3`) from a copy
of the level-1 test save in the test profile's own save folder, never saved, on the Linux machine under Proton.

Every outcome is at best `observed`, labelled `profile: test`. A test plugin of ours is not the game as installed: no
registry status moves from this run, in either direction. A rule whose reading departs from the engine's is listed in
the engine's next steps with its route in the game as installed (the last section), and is measured there before any
change to the engine.

## Why one run

tp-2 (part 1, lab version 1) and tp-3, tp-4b and tp-10 (part 2, lab versions 1, 2 and 4) read every group at least
once, each under its own protocol, and five readings contradict the engine's rule as worded. Those runs were first
observations; TP3 repeats every group under one protocol, on the lab version in which the player rests (tp-10), with
the readings they observed named as candidates beside the engine's and the outcome of each rule decided by a rule
fixed here.

## What the run does

1. The start and the cell check of lab version 4 (revision 5, [tp10-protocol.md](tp10-protocol.md)): our plugin last
   at its index, the 128 forms with their kinds, the 111 references, the quests not running and the globals at their
   defaults, the player at the entry point and at rest (two reads 2 s apart, each within 2.0 of the floor's top and
   within 1.0 of each other). A definite mismatch stops the run; a run whose check did not pass makes every group,
   reading and rule `void`.
2. Part 1's groups G1 to G8 as [tp1-protocol.md](tp1-protocol.md) describes them (the same rounds, in the same
   order). Lab version 4 holds lab version 1's quests, stages, entries and conditions for these groups (q_entries
   10, 20, 30, 40; q_conditions 20, 30, 50, 100 to 105, 200, 210, 300; q_repeat with flag 0x8 and q_norepeat;
   q_start with its startup stage 5; q_order 10, 20, 30), and adds q_entries stage 50, read in G13 only.
3. Part 2's groups G9 to G14 as [tp2-protocol.md](tp2-protocol.md), [tp4-protocol.md](tp4-protocol.md) (G14) and
   [tp10-protocol.md](tp10-protocol.md) (G13 at stage 50) describe them.

405 reads in 148 console batches; about 31 minutes after the load (`tp_design.describe`, the per-batch overhead
included). The probe's calls are those of parts 1 and 2. The test profile's allowed list of probe calls gains three
reads (QuestProperty, QuestState, AliasCollection); this run does not call them.

## Candidates

Every group keeps its protocol's candidates, with two added (the readings earlier runs observed that no candidate of
that group named):

- G1 gains `every_before` (every entry whose conditions hold runs, the conditions read before the stage is current):
  stage 10 and 40 as `every_after`, stage 20 `{20_1}`, stage 30 `{30_0}`. tp-2's G1 fitted none of its four
  candidates; tp-3, tp-4b and tp-10 observed `every_before` in G13.
- G11 gains `hide_clears_completed` on its four reads: (1, 0, 0), (1, 1, 0), (0, 0, 1), (0, 0, 0), where `as_set`
  reads (0, 1, 0) last. tp-3, tp-4b and tp-10 read that pattern and left G11 inconclusive; G14 observed
  `hide_clears_completed` at its own points in tp-4b and tp-10.

G8's `not_kept` and `before_fragment` and G9's `reference_replaces` were already candidates.

## Decision

Each group: its protocol's rule (TP1's: a candidate is `observed` when it agrees with every valid round or read of
its group and every other candidate disagrees with at least one, with 75 % of the rounds valid; else `inconclusive`,
with why). Then each rule of the table below (`tp3_rules`), from the reading of its group, of the named sub-reading,
or of each named function:

- `agrees`: every reading is `observed` and is one of the engine's candidates;
- `departs`: every reading is `observed` and all are one same other candidate (that reading is the rule's outcome);
- `inconclusive` otherwise (a reading not observed, or groups reading different candidates).

A rule read in two groups (G1 and G13; G11 and G14) needs both. Every outcome carries `profile: test`.

## Rules, predictions and routes

The engine's reading is the registry's rule as worded (engine main `59ddccf`, `spec/hypotheses.tsv`). The prediction
for this run is fixed here: each group repeats the reading earlier runs observed. Where that reading is not the
engine's, the prediction is `departs`.

| Rule | Groups | Engine's reading | Observed before (runs) | Prediction |
| --- | --- | --- | --- | --- |
| `quest_stage_log_entry_v1` | G1, G13 | `first_after` or `first_before` | `every_before` (G13: tp-3, tp-4b, tp-10) | departs, `every_before` |
| `cond_log_entry_state_v1` | G1, G13 | `first_after` or `every_after` | `every_before` (same) | departs, `every_before` |
| `cond_compare_ops_v1` | G2 | `standard` | `standard` (tp-2) | agrees |
| `cond_fn_74_global_value_v1` | G2 | `standard` | `standard` (tp-2) | agrees |
| `cond_list_or_groups_v1` | G3 | `and_of_or_groups` | `and_of_or_groups` (tp-2) | agrees |
| `cond_use_global_v1` | G4 | `global_value` | `global_value` (tp-2) | agrees |
| `cond_fn_58_quest_stage_v1` | G5 (fn 58) | `as_written` | `as_written` (tp-2) | agrees |
| `cond_fn_59_stage_done_v1` | G5 (fn 59) | `as_written` | `as_written` (tp-2) | agrees |
| `quest_repeated_stage_v1` | G6 | `flag_only` | `flag_only` (tp-2) | agrees |
| `quest_start_v1` | G7 | `startup_then_init` | `startup_then_init` (tp-2) | agrees |
| `quest_stage_fragment_order_v1` | G8 order | `nested` | `nested` (tp-2) | agrees |
| `quest_fragment_instance_v1` | G8 instance | `one_instance_kept` | `not_kept` (tp-2) | departs, `not_kept` |
| `quest_on_stage_set_v1` | G8 stage event | `after_fragment` | `before_fragment` (tp-2) | departs, `before_fragment` |
| `vm_remote_events_v1` | G8 remote | `received` | `received` (tp-2) | agrees |
| `vmad_reference_scripts_v1` | G9 | `base_then_reference` | `reference_replaces` (tp-3, tp-4b, tp-10) | departs, `reference_replaces` |
| `quest_alias_forced_reference_v1` | G10 forced | `forced_while_running` | the same (tp-3, tp-4b, tp-10) | agrees |
| `vmad_alias_value_v1` | G10 alias values | `alias_values` | the same (tp-3, tp-4b, tp-10) | agrees |
| `vm_event_alias_scripts_v1` | G10 alias event | `while_filled` | the same (tp-3, tp-4b, tp-10) | agrees |
| `quest_objectives_v1` | G11 objectives, G14 | `as_set` (G11), `kept` (G14) | G11 inconclusive on the same reads (tp-3, tp-4b, tp-10); G14 `hide_clears_completed` (tp-4b, tp-10) | departs, `hide_clears_completed` |
| `quest_stop_v1` | G11 stop | `kept` | `kept` (tp-3, tp-4b, tp-10) | agrees |
| `cond_fn_56_quest_running_v1` | G12 (fn 56) | `as_written` | `as_written` (tp-3, tp-4b, tp-10) | agrees |
| `cond_fn_72_reference_base_v1` | G12 (fn 72) | `as_written` | `as_written` (same) | agrees |
| `cond_fn_47_item_count_v1` | G12 (fn 47) | `as_written` | `as_written` (same) | agrees |
| `cond_run_on_subject_v1` | G12 (fn 72 and fn 47) | `as_written` | `as_written` (same) | agrees |

`quest_set_stage_v1` (every set's states and result) and `vmad_property_sets_variable_v1` (G9's pNoVariable) are
recorded, not judged, as in their protocols.

The five contradictions, each a prediction this run can fail: the stage log entries read every holding entry with
the conditions read before the stage is current (two rules); the fragment script's variables are not kept from one
stage's fragment to the next; the quest's stage event is delivered before the stage's fragment; a reference's own
script entry replaces its base's entry of the same script; hiding a completed objective clears its completion. If
any of them reads the engine's candidate instead, the earlier observation was the lab's or the run's, and the rule
`agrees`; if it reads neither, it stays `inconclusive`.

## Routes in the game as installed

A rule's registry status moves only from a confirmation batch on the game's own records, read through the probe and
the console in a never-saved session, never from this run. The points each needs:

| Rule | Point needed |
| --- | --- |
| `quest_stage_log_entry_v1` | a game quest stage with two or more conditioned log entries whose conditions differ, set by the console, each entry's effect (a stage it sets, an objective it shows, a global it changes) visible to a probe read |
| `cond_log_entry_state_v1` | a game log entry conditioned on its own quest's current stage, set the same way (the stage before the set differs from the stage set) |
| `cond_compare_ops_v1`, `cond_list_or_groups_v1`, `cond_use_global_v1` | game conditions with each operator code, with OR groups, and with a global as the comparison value, read where the game evaluates them (a log entry, or the console's condition functions into a global, C1's route) |
| `cond_fn_74_global_value_v1`, `cond_fn_58_quest_stage_v1`, `cond_fn_59_stage_done_v1`, `cond_fn_56_quest_running_v1`, `cond_fn_72_reference_base_v1` | supported by confirmation batches already (CF12, CF16; C1's route); TP3 only checks the lab agrees |
| `quest_repeated_stage_v1` | a game quest with the repeat flag and one without, a done stage set again by the console, its effect read |
| `quest_start_v1` | a game quest with a startup stage started by the console, the startup stage's effect and the quest's start event read in order |
| `quest_stage_fragment_order_v1` | a game stage fragment that sets another stage, the two effects read in order |
| `quest_fragment_instance_v1` | a game quest whose fragment script stores a value in one stage's fragment that a later stage's fragment uses, the later effect read (QuestProperty reaches a quest script's properties, not a fragment's plain variables) |
| `quest_on_stage_set_v1`, `vm_remote_events_v1` | a game quest whose scripts handle its own stage event, and the hit counter registered for it, the order of the event and the fragment's effect read |
| `vmad_reference_scripts_v1` | a game placed reference whose own script entry names a script its base also names, with a property the base sets and the reference does not, read on the reference |
| `quest_alias_forced_reference_v1` | supported (CF15) for GetReference; TP3 only checks the lab agrees |
| `vmad_alias_value_v1` | a game quest script property naming an alias of its quest, read with QuestProperty while the quest runs |
| `vm_event_alias_scripts_v1` | a game reference held by an alias whose script handles an engine event, the event's effect read while the alias holds it and after the quest stops |
| `quest_objectives_v1` | supported (CF16) for display and completion; a game objective completed and then hidden by the console, read after with the probe's Objective read |
| `quest_stop_v1` | a game quest with done stages and set objectives stopped by the console, its stages (QuestState) and objectives (Objective) read after |
| `cond_fn_47_item_count_v1`, `cond_run_on_subject_v1` | a game condition on an item count run on a named reference and one run on an alias's reference (AliasRef and AliasCollection read what the aliases hold), read where the game evaluates them |
