# TP2 protocol (test profile, quest lab, part 2)

Fixed before the run sheet existed, with the design (`tools/tp_design.py`, `part_2`, TP2 design version 1, TP2
design digest `390323a2b66d9a0a7fbc35a2e6a3212779009a5f4278f4bd448b464ebbf8268e`) and the analysis
(`tools/analyze_tp.py`, `g9` to `g13`). The test plugin is the quest lab TP1 used (plugin SHA-256
`fa845c4a2b4b49a0fc6a82f13722f40757a9926277ca6da3559ea8bd72f0735e`, case file SHA-256
`682bc97a3419d541416971d64e8ce107eca7592604cd9b9a812634c8ec1f7b7a`, writer commit `3a832b6`), loaded in the test
profile ([test-profile.md](test-profile.md)). Original code is MIT OR Apache-2.0. One run (part 2) from a copy of
the level-1 test save in the test profile's own save folder, never saved, on native Windows.

Every outcome is at best `observed`, labelled `profile: test`; each rule still needs its point in the game as
installed ([tp1-protocol.md](tp1-protocol.md), last section) before its registry state can move.

## Start and cell check

TP1's, revision 2 ([tp1-protocol.md](tp1-protocol.md)): log lines read case-insensitively, the player's x and y at
the entry point, the heights reported. A run whose check did not pass makes every group and every reading `void`.

## What the run does, in order

1. G9: the probe's `ActivateRef` on r_acti_1, then on r_acti_2 (each after a mark alone in its batch).
2. G10: AliasRef of q_alias's aliases 0 and 1 (`before`); a mark, then `QuestReset` of q_alias with start; AliasRef
   (`running`); ActivateRef on r_acti_1 (`running`).
3. G12: rounds (TP1's `QuestRound`: Reset, Start, SetStage, then 4 s) of q_alias stages 10 and 20, and of
   q_conditions stage 10 (q_alias running).
4. G10: `QuestStop` of q_alias; AliasRef (`stopped`); ActivateRef on r_acti_1 (`stopped`).
5. G12: rounds of q_conditions stage 10 (q_alias stopped) and stage 40; then, three times, `SetCount` (the holder's
   count of the item of stage 60's condition set to the condition's value minus 1, the value, the value plus 1)
   followed by a round of q_conditions stage 60.
6. G13: two rounds of q_entries stage 20.
7. G11: `QuestReset` of q_objectives with start; Objective reads of 10 and 20 (`start`); then Objective 10 displayed,
   10 completed, 20 failed, 10 not displayed (each call sets, then reads displayed, completed and failed); then
   `QuestStop` of q_objectives and reads of 10 and 20 (`stopped`).

The probe gained `Objective` and `SetCount`. SetCount is the one call on a master's records: the harness refuses it
on any holder or item other than the two that stage 60's own condition names in the case file (their form IDs stay
in the plan under build/). Expected minutes from `tp_design.describe`: about 11 after the load.

The decision rule is TP1's (a candidate is `observed` when it agrees with every valid read of its group and every
other candidate disagrees with at least one; else `inconclusive`, with why). G13 also needs 75 % of its rounds valid.

## G9: a reference's own script entry (`vmad_reference_scripts_v1`)

The activator's base gives `osp_ql_acti` pDeclared 1, pShared 10, pUndeclared 7, pNoVariable 5 and pKeyword
(kw_lab). r_acti_1 has no script entry of its own; r_acti_2 has one naming the same script with pShared 20 alone. The
reading is the OnActivate line of each: pDeclared, pShared, pNoVariable, pKeyword.

| Candidate | r_acti_1 | r_acti_2 |
| --- | --- | --- |
| `base_then_reference` (registry: base values, then the reference's over them) | 1 10 99 kw | 1 20 99 kw |
| `reference_replaces` (TP0 of tp-1 showed this; void run, not judged) | 1 10 99 kw | 0 20 99 none |
| `base_only` | 1 10 99 kw | 1 10 99 kw |

pNoVariable (a property without a variable, `vmad_property_sets_variable_v1`) reads its Get's 99 under all three; it
is recorded, not judged.

## G10: the alias quest

- `quest_alias_forced_reference_v1`: alias 0 and 1 against the references their forced fills name (r_marker,
  r_acti_1). `forced_while_running` (registry): none before, both while running, none stopped; `forced_always`: both
  at all three; `never`: none at all three.
- `vmad_alias_value_v1`: q_alias's script logs, when it starts, the references its two alias properties hold, its
  reference property and its int property. `alias_values` when they are r_marker, r_acti_1, r_marker2 and 4;
  `other` otherwise; `inconclusive` without the line.
- The alias's OnActivate (a first measurement, no registry rule yet): r_acti_1's alias 1 script logs it.
  `while_filled` when it logs while q_alias runs and not when stopped; `never`; `always`; `other`. `inconclusive`
  when the reference's own OnActivate line is missing at either activation.

## G11: objectives (`quest_objectives_v1`, the objective half of `quest_stop_v1`)

Reads after each set, as (displayed, completed, failed):

| Candidate | 10 displayed | 10 completed | 20 failed | 10 not displayed |
| --- | --- | --- | --- | --- |
| `as_set` (registry) | 1 0 0 | 1 1 0 | 0 0 1 | 0 1 0 |
| `display_only` | 1 0 0 | 1 0 0 | 0 0 0 | 0 0 0 |
| `not_kept` | 0 0 0 | 0 0 0 | 0 0 0 | 0 0 0 |

After the stop: `kept` (registry, `quest_stop_v1`) when 10 and 20 keep their completed and failed states of the last
sets; `cleared` when both are 0 0; `other` otherwise. The reads after Reset with start are recorded, not judged
(the registry leaves them undetermined).

## G12: condition functions 56, 72 and 47, and the run-on subject (`cond_run_on_subject_v1`)

For each function, `as_written` when every round's conditioned entry (`_0`) ran exactly when the condition holds as
the registry reads it, `not_as_written` otherwise, `inconclusive` when a round is void (for fn 47 also when the
SetCount line before it is missing or did not reach its count).

- fn 56 (`cond_fn_56_quest_running_v1`), q_conditions stage 10 [q_alias running == 1]: holds with q_alias running,
  not after its stop.
- fn 72 (`cond_fn_72_reference_base_v1`), run-on 5 (the reference alias 0 of the condition's own quest holds):
  q_alias 10 (alias 0 holds r_marker, whose base the condition names: holds), q_alias 20 (names the activator: does
  not), q_conditions 40 (its alias 0 holds r_marker: holds). Whether each holds is computed from the case file.
- fn 47 (`cond_fn_47_item_count_v1`), run-on 2 (the reference the condition names), operator `>=` against its value
  v: counts v - 1 (does not hold), v and v + 1 (hold). `>` and `==` would each disagree at one of them.

## G13: tp-1's G1 data as a hypothesis (`quest_stage_log_entry_v1`, `cond_log_entry_state_v1`)

tp-1's TP1 run was void, and its G1 data is not judged. It suggested a reading none of TP1's candidates named:
`every_before`, every entry whose conditions hold runs, with the conditions read before the stage is current (stage
10 ran its holding conditioned entry and its unconditioned one; stage 20's entry on GetStage == 20 did not run). TP2
tests it, with TP1's four candidates, on every round of a stage with [condition, none] entries: the ten rounds of
G12 and G13. With h the condition at the stage's set (after: once current; before: not yet current):

| Candidate | Fragments that run |
| --- | --- |
| `first_after` (registry) | `_0` if h after, else `_1` |
| `every_after` | `_0` and `_1` if h after, else `_1` |
| `first_before` | `_0` if h before, else `_1` |
| `every_before` (tp-1's hypothesis) | `_0` and `_1` if h before, else `_1` |
| `every` | `_0` and `_1` |

The conditions of G12's stages read other quests, globals of no stage, references and counts, so h before and after
are the same there; those eight rounds are new stages and separate `first_*` from `every_*` and from `every` (q_alias
20 does not hold). Only q_entries stage 20 reads its own quest's stage (h after 1, before 0): the plugin has no other
such stage, so the before and after half is tested again at tp-1's stage, twice, not at a new one. A plugin with a
second such stage is asked of its builder.
