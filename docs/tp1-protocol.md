# TP1 protocol (test profile, quest lab)

Fixed before the run sheet existed, with the design (`tools/tp_design.py`, design version 2, design digest
`654df193072de0c20e33d909ac30f5a9875062485a69d741156b45e2a0d48a11`) and the analysis (`tools/analyze_tp.py`). The
test plugin is our quest lab (plugin SHA-256 `fa845c4a2b4b49a0fc6a82f13722f40757a9926277ca6da3559ea8bd72f0735e`,
case file SHA-256 `682bc97a3419d541416971d64e8ce107eca7592604cd9b9a812634c8ec1f7b7a`, writer commit `3a832b6`),
loaded in the test profile ([test-profile.md](test-profile.md)). Original code is MIT OR Apache-2.0. One run from
a copy of the level-1 test save in the test profile's own save folder, never saved, on native Windows.

The outcome of every group is at best `observed`, labelled `profile: test`. A test plugin of ours is not the game as
installed: each rule still needs a point in the game as installed before its registry state can move past
`observed` (the last section names that point).

## The cell check (before any measured part)

The bench note's check, as reads (`tp_design.cell_check`), then a gate the harness evaluates on the user log:

- the ready snapshot lists our plugin last, a full plugin at the expected index, flagged neither master nor
  localized, the game's own full plugins at 0 .. index-1 in a row (the harness stops at the ready capture otherwise);
- each of our 23 forms resolves to the kind its side file names (FormKind);
- each of the six references has its form and base, is in our cell, and stands where the case puts it (within 0.5);
- the player's x and y, read twice 2 s apart, are within 0.5 of the entry point's (r_coc) in both reads; the
  player's height in both reads is reported, not judged;
- none of our 8 quests runs; the six globals hold their case defaults.

A definite mismatch stops the run before G1 ("the cell check failed"); a check whose lines are not all in the log
after 20 s lets the run go on and the analysis judges it. A run whose check did not pass makes every group `void`.

## Revision 2 (tp-2), and what tp-1 showed

Revision 1 (design version 1, digest `2c81b709e6f1550b8c6b96769135ecb1f8136b72b0d9fa6e8b3765b6799e945d`) ran as
tp-1 (TP0 and TP1, one run each). Both runs stayed `void` by its own rule, and stay so: the analysis found the cell
check incomplete (one line short in each run). What changed, fixed before tp-2:

- Log lines are read case-insensitively, words included. The script engine keeps one copy of each string whatever its
  case, so a tag can come back in the case another script used first: the first height read's tag `k1` was logged
  as `K1` in both runs, and revision 1 matched tags in lower case only. The kinds FormKind writes are compared the
  same way.
- The player's height no longer gates the check. Read again with the case fix, revision 1's rule fails in both runs
  on a real difference: the height moved by 82.1 (TP0) and 30.5 (TP1) between the two reads 2 s apart, and differed
  again at the end of each run, while x and y stayed at the entry point exactly. The player does not stand still on
  the floor of this cell. No group reads the player's position; the check now asks for x and y at the entry point
  and reports the heights.

Nothing else changed: the rounds, the groups, their candidates and the decision rule are revision 1's.

## Rounds

A round is one probe call `QuestRound` alone in its console batch: `Reset` of the quest, `Start` when it is not
running then, up to three of our globals set, `SetStage(stage)`; then a wait of 4 s. The quest's fragment scripts
(`papyrus/test/`) write `osp ev frag QUEST STAGE_ENTRY ...` through the hit counter's log. The fragments of a round
are the `ev` lines between its first line and the next drive's first line. A round is **void** when its `round` line
or its `stageset` line is missing, or when the stage is still done after `Reset` (DONE_RESET 1). "Ran" below means
the entry's fragment line is among the round's lines; `_0` is a stage's conditioned entry, `_1` its unconditioned
fallback.

## Decision rule (every group)

A candidate reading is `observed` when it agrees with every valid round of its group and every other candidate
disagrees with at least one valid round, and at least 75 % of the group's rounds are valid. Otherwise the group is
`inconclusive`, with why (too few valid rounds, no candidate agrees, candidates not separated). No group is ever
`confirmed` from the test profile.

## G1: stage log entries (`quest_stage_log_entry_v1`, `cond_log_entry_state_v1`)

Rounds: g_entry 0, 1, 2 at stages 10 and 40 of q_entries (6 rounds); then stage 20 after a fresh round (`Reset`) and
stage 30 set after it without a reset. Stage 10's entries: [g_entry == 1, g_entry == 2, none]; stage 40's:
[g_entry == 1, g_entry == 2]; stage 20's: [GetStage(q_entries) == 20, none]; stage 30's: [none].

| Candidate | Fragments that run |
| --- | --- |
| `first_after` (registry) | only the first entry whose conditions hold, conditions read after the stage is current |
| `every_after` | every entry whose conditions hold, read after the stage is current |
| `first_before` | only the first holding entry, conditions read before the stage is current |
| `every` | every entry, conditions ignored |

Predictions: g_entry 0: stage 10 {10_2}, stage 40 {}; g_entry 1: {10_0} (every_after {10_0, 10_2}), {40_0};
g_entry 2: {10_1} (every_after {10_1, 10_2}), {40_1}; stage 20: {20_0} (first_after), {20_0, 20_1} (every_after,
every), {20_1} (first_before); stage 30: {30_0} under all.

## G2: operator codes (`cond_compare_ops_v1`; fn 74 against a value, `cond_fn_74_global_value_v1`)

Rounds: g_ops 0, 1, 2 at stages 100 .. 105 of q_conditions (18 rounds); stage 100 + k holds one condition, fn 74 on
g_ops, operator code k, against 1.0.

| Candidate | `_0` runs when |
| --- | --- |
| `standard` (registry) | code 0 ==, 1 !=, 2 >, 3 >=, 4 <, 5 <= hold for g_ops against 1 |
| `never` | never |
| `always` | always |

The analysis also names, for each code, which of the six comparisons its three rounds match (`other` when none).

## G3: OR groups (`cond_list_or_groups_v1`)

Rounds: the eight combinations of the OR globals A, B, C (0 or 1) at stage 200 ([A or, B, C]) and stage 210
([A, B or, C]) of q_conditions (16 rounds).

| Candidate | Stage 200 holds when | Stage 210 holds when |
| --- | --- | --- |
| `and_of_or_groups` (registry: OR binds tighter) | (A or B) and C | A and (B or C) |
| `left_to_right` | (A or B) and C | (A and B) or C |
| `or_of_and_groups` | A or (B and C) | (A and B) or C |

Stage 210 at A=0, B=0, C=1 separates the registry's reading from the other two; stage 200 at A=1, B=0, C=0 separates
`or_of_and_groups`.

## G4: comparison with a global (`cond_use_global_v1`)

Rounds: (g_ops, g_cmp) = (1, 1), (1, 2), (2, 2), (0, 1), (2, 1) at stage 300 of q_conditions ([fn 74 g_ops ==
global g_cmp]); controls: g_ops 1 and 0 at stage 50 ([fn 74 g_ops == 1.0]).

| Candidate | `_0` runs at the five pairs |
| --- | --- |
| `global_value` (registry) | yes, no, yes, no, no |
| `never` (the field read as a number, not the global's value) | no at all five |
| `always` | yes at all five |

The group is `inconclusive` unless both controls run as written (`_0` at 1, `_1` at 0).

## G5: condition functions 58 and 59 (`cond_fn_58_quest_stage_v1`, `cond_fn_59_stage_done_v1`)

Rounds of q_conditions, each after a round of q_entries that sets the other quest's state: stage 20 ([GetStage
q_entries == 10]) with q_entries at stage 10 (holds) and at stage 40 (does not); stage 30 ([GetStageDone q_entries
30 == 1]) after q_entries set stage 30 (holds) and after a fresh round of q_entries at stage 10 (does not). A
function is `observed` `as_written` when `_0` runs exactly when it holds in both rounds, `not_as_written`
otherwise; `inconclusive` when a round is void. Functions 56, 72 and 47 and the run-on half are left to TP2.

## G6: the repeat flag (`quest_repeated_stage_v1`)

For q_repeat (flag 0x8) and q_norepeat: a reset (with start), stage 10 by the probe, stage 10 again by the probe,
stage 10 by the console (`setstage`), stage 20, stage 10 again. The observations are whether stage 10's fragment ran
at the three later sets, per quest.

| Candidate | q_repeat | q_norepeat |
| --- | --- | --- |
| `flag_only` (registry: a done stage does nothing unless the flag is set) | runs, runs, runs | none |
| `always` | runs, runs, runs | runs, runs, runs |
| `never` | none | none |

Every set's result (SetStage's return) is kept in the analysis. The group is `inconclusive` if a first set did not
run its fragment or a set's line is missing.

## G7: startup stage against OnQuestInit (`quest_start_v1`)

q_start (startup stage 5): started by the probe's `StartQuest`, then stopped, reset without start, and started by the
console's `startquest`. The observation is the order of stage 5's fragment line and OnQuestInit's line after each
start.

| Candidate | Order |
| --- | --- |
| `startup_then_init` (registry) | the startup stage's fragment, then OnQuestInit |
| `init_then_startup` | OnQuestInit, then the fragment |

`observed` when both starts show the same order with both lines present; else `inconclusive`.

## G8: fragment order, instance, stage event, remote event

q_order: a reset (with start), stage 10 (its fragment sets a variable on itself and on the quest's own script, then
sets stage 20 and logs before and after), then stage 30 (its fragment logs both variables). q_start's OnQuestInit
(G7) registered for q_order's stage event.

- `quest_stage_fragment_order_v1`: `nested` (registry) when stage 20's fragment line falls between stage 10's
  "before" and "after" lines; `queued` when after "after"; `other` otherwise.
- `quest_fragment_instance_v1`: `one_instance_kept` (registry) when stage 20 reads 7 and stage 30 reads 7 and 11;
  `not_kept` otherwise.
- `quest_on_stage_set_v1`: `after_fragment` (registry) when the quest script's stage event for 10 follows stage 10's
  fragment line; `before_fragment` otherwise; the event's item numbers are kept (registry: the log entry index, 0).
- `vm_remote_events_v1`: `received` when the start quest logs q_order's stage event, `not_received` when not; only
  judged when the registration logged success.

Each is `inconclusive` when a needed line is missing.

`quest_set_stage_v1` is recorded, not judged: every set's stage, done and running flags before and after and its
result are in the analysis.

## Left to TP2

The alias quest (alias fills, alias scripts, OnActivate on an alias), objectives, the activator's VMAD properties
(declared, shared, undeclared, no variable), functions 56, 72 and 47 and the run-on reference.

## The point each rule still needs in the game as installed

| Rule | Point needed |
| --- | --- |
| `quest_stage_log_entry_v1` | a game quest stage with two or more conditioned log entries, set by the console in a never-saved session, with each entry's effect visible to a probe read |
| `cond_log_entry_state_v1` | a game log entry conditioned on its own quest's stage, set the same way |
| `cond_compare_ops_v1`, `cond_list_or_groups_v1`, `cond_use_global_v1` | a game condition of each kind read where the game evaluates it (a log entry or a perk entry point) |
| `cond_fn_58_quest_stage_v1`, `cond_fn_59_stage_done_v1`, `cond_fn_74_global_value_v1` | the console's condition functions on game quests and globals read into a global (C1's route) |
| `quest_repeated_stage_v1` | a game quest with and without the repeat flag, a done stage set again by the console |
| `quest_start_v1` | a game quest with a startup stage started by the console |
| `quest_stage_fragment_order_v1`, `quest_fragment_instance_v1`, `quest_on_stage_set_v1` | a game quest whose fragment sets another stage, its effects read by the probe |
| `vm_remote_events_v1` | the hit counter registered for a game quest's stage event (the registry's route) |
