# CF12 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf12_design.py`, design version 1, design digest
`2213b736f4e504f9327f78a36923abcf9804e8aa9cf9b6da93c79a36db1a1851`), the analysis (`tools/analyze_cf12.py`) and the private input (`build/experiments/cf12.json`,
SHA-256 `3e73efca757ae8e7e7c55efda1a56a9b02c9afdfc3790f0ceeeec5adab605b9e`).
Original code is MIT OR Apache-2.0. The run starts from the level-1 test save, is never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. One part (A), one launch.

## Where the predictions come from

Each prediction is the engine's rule as the registry states it (`spec/hypotheses.tsv` of the engine), applied to
the records of the first master by our own reader before the run. C1 confirmed functions 67, 70, 71, 74, 359 and
560 at its points (docs/c1.md); CF12 reads them, and functions 14 and 72, at subjects no earlier input named.

## Routes

- **The console's read (primary).** One batch per read: `set G to -7`, `set G to [player.]FUNCTION PARAMETER`, the
  probe's `GlobalValue` of G, a mark. G is C1's scratch global (a test global no quest reads; a short, so it holds
  whole numbers: every value predicted here is a whole number). The value read is the function's value; -7 left
  (or no line) means the line did not run, and the case is not judged.
- **The pick.** A subject other than the player is picked with `prid REF` alone in its batch (2 seconds), then
  function 72 is read twice on it: with its own base (predicted 1) and with the previous pick's base (predicted 0).
  A pick reads as verified when both agree; as stuck when they read 0 then 1 (the previous pick still held); the
  pick's other cases are judged only when it is verified. A pair that reads anything else is judged under function
  72 (it disagrees there) and the pick's other cases are not judged.
- **The place gate.** After each move (`player.moveto` a persistent reference of the place, 120 seconds, the
  plugin's snapshot, confirmed or the run stops) the probe's `Ask` reads the player's parent cell. The player's
  cases at that place are judged only when it is the place's cell. The gate uses the Papyrus native, so the
  player's own-cell case of function 67 is judged only where the native agrees; that is stated as a limit.
- **The Papyrus natives (always read).** `Ask` (cell, location, sex, keyword, faction), `RefInfo`, `GlobalValue`,
  `Values`. They are judged only for the three record rules below; for the condition functions they are reported
  beside the console's read.

### Which function the console's name is

The console evaluates a function by its name, and the registry numbers condition functions by index. The two are the
same function only as far as the game's own script command table says so: the harness reads that table at the ready
check (the snapshot's console catalogue, in table order), and, counting the long names from the entry at position
969 (index 0), the indices 14, 67, 70, 71, 72 and 74 name GetValue, GetInCell, GetIsSex, GetInFaction, GetIsID and
GetGlobalValue (counted one by one), and 359 and 560 name GetInCurrentLocation and HasKeyword (by name, with the
anchors around them at the same offset, C1's count). A verdict below is about the function the console calls by
that name; it holds for the condition index only through that table.

## Rules, cases and decisions

Counts are of the input fixed above. "New" means the subject (the reference, or the player at that place) was never
read by an earlier input; a parameter (a faction, a keyword, an ancestor location) may have been a parameter of an
earlier read on another subject, and the pair is new.

| Rule | Prediction | Cases (console unless said) | Confirmed needs |
| --- | --- | --- | --- |
| `cond_fn_14_actor_value_v1` | after `player.setav AV v`, the player's value of AV is v | 2 actor values the player holds at 0, each set to 2 values: 4 | 3 |
| `cond_fn_67_cell_v1` | 1 when the subject's cell is the parameter, else 0; a placed reference's cell is its record's | player at 3 places, own and another listed place's cell: 6; 7 temporary or persistent references, own record cell and another place's cell: 14 | 12 |
| `cond_fn_70_player_sex_v1` | the player (the save's sex, male) reads 1 for `male`, 0 for `female` | 2 places x 2: 4 | 2 |
| `cond_fn_71_in_faction_v1` | 1 when the actor's base lists the faction at rank 0 or above, else 0 | 3 untemplated actors x 2 factions (2 listed, 4 not listed): 6 | 4 |
| `cond_fn_72_reference_base_v1` | 1 when the subject's base is the parameter, else 0 | the player with its base and another base: 2; each of 10 picks, own base and the previous pick's: 20 | 12 |
| `cond_fn_74_global_value_v1` | the global's record value (constant globals, never set in play) | 4 globals: 4 | 3 |
| `cond_fn_359_in_location_v1` | 1 when the subject's current location is the parameter or one of its descendants, else 0 | the player at 3 places: own location, each ancestor (8 in all), a location off the chain (3): 11 | 6 |
| `cond_fn_560_keyword_v1` | 1 when the reference's base (and an actor's race) carries the keyword, else 0 | the player 3 (race 1, base 1, absent 0); 3 actors 7 (race 3, base 1, absent 3); 7 references 14 (own base 7, absent 7): 24 | 14 |
| `vm_keyword_records_v1` | the Papyrus `HasKeyword` on the reference: base KWDA, and for an actor also its race's | `Ask keyword` on the player (3) and the 3 actors (7): 10; the second number (the base form's own `HasKeyword`) reported | 6 |
| `vm_host_base_object_name_v1` | `RefInfo`'s base is the reference record's NAME | 3 actors and 7 references: 10 | 6 |
| `vm_player_base_object_v1` | `RefInfo` of the player answers base 7 | at the start, at each place and at the end: 5 | 2 |

A case is judged when it has an answer (the global not left at -7; the expected reference for `RefInfo`; the
expected subject for `Ask`), its pick is verified (for picked subjects) and its place's gate passed (for the player
at a place). Values agree within 0.001. Decision (EX1's protocol, as CF9's and CF10's): **confirmed** when no judged
case disagrees and at least the number above are judged; **refuted** when at least 2 judged cases disagree;
**inconclusive** otherwise (one disagreeing case is reported, with its role and case).

Reported, not judged: the natives beside the console (`Ask` faction, cell, location and sex; `GlobalValue` of each
global; `Values` after each set), `RefInfo`'s cell and loaded flag for each reference, how many picks were verified
or stuck, how many places passed the gate, and how many reads left the sentinel.

## Points

Chosen before the run by our own reader of the first master (one pass for the selection, a second separate pass
reading each named record again; every fact agreed), from records no DLC plugin overrides, and none named by any
earlier input (EX1's inputs, CF1 to CF11's, C1 and the earlier experiments', 42,181 identifiers).

- Places: 3 interior cells with a location chain (2 with 3 levels, 1 with 2; the top location is the one record
  the chains share that a DLC overrides, and it is only a parameter). The move target is a persistent reference of
  the cell; it is a target, never a case.
- References: 7 placed references of those cells (6 furniture, 1 container; 6 temporary, 1 persistent), enabled,
  with no enable parent, no script and no extra primitive, each with its own base that carries keywords.
- Actors: 3 persistent actors, initially disabled (read without 3D), untemplated, with no script on the reference
  or its base and no enable parent.
- The player: base 7 and its race, at the save; 2 actor values with no effect on play (terminal settings) that the
  player holds at 0, set to 13 and 29, and 17 and 41; 4 constant globals (25, 250, 16, 50).

## Rules of the batch not read here, and why

- `cond_fn_1_distance_v1`: the closed pattern of `set` takes no distance function, the game writes no console
  output file on the Windows bench (so `getdistance` cannot be read), and no probe function reads a distance.
- `cond_fn_56_quest_running_v1`, `cond_fn_58_quest_stage_v1`, `cond_fn_59_stage_done_v1`: the console table does
  name GetQuestRunning, GetStage and GetStageDone at indices 56, 58 and 59, but `set` takes none of them and the
  console's own read-out is not written on Windows. The probe's quest reads are Papyrus natives (`IsRunning`,
  `GetStage`, `IsStageDone`), the very comparison the rule needs, not the condition function, so the function's own
  value would not be read: unjudgeable with the existing functions and verbs.
- `cond_fn_629_quest_variable_v1` and `vmad_property_sets_variable_v1`: the quest script variable answers only to
  the console's `getvmquestvariable`, whose output is not written on Windows, and no probe function reads a script
  variable or property.
- `quest_collection_alias_unfilled_empty_v1`: of the collection aliases with no fill rule on quests running at
  level 1 and not overridden, 13 of 14 are named by a script property (a script can fill them, so their count is
  not predictable from records) and 1 is left, under the 2 new cases the batch needs.

## What any outcome does

A confirmed rule's status moves as the registry's protocol says; a refuted rule goes back to the engine with its
disagreeing cases; an inconclusive one stays where it is. A failed run is not judged. Nothing in this file changes
after the run.
