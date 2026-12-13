# CF22 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf22_design.py`, design version 1, design digest
`22d66cc98ef26c5e5ebe8736990b7d2be2eee7516c55ca8d1106db84b38e40b3`), the analysis (`tools/analyze_cf22.py`) and the
private input (`build/experiments/cf22.json`, SHA-256
`018dc50ad569e3d144a228c04455b0bdc23a4422fed9d1c6f8757c37f4b403db`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. The probe is compiled on the bench from
this commit's `papyrus/osp_probe.psc` and pinned by its SHA-256 in the run sheet; CF22 calls no function an earlier
run did not already call on the bench (RefInfo, Holds, Inventory, QuestState).

## The points

Chosen before the run by our own reader of the seven masters (records, compiled scripts and their fragments, read by
our parsers), which follows the engine's model of quests, inventories and placed references. The engine binary is not
run in this batch; each prediction is the model's answer for the record facts read. Left out as a subject: every
quest, reference and base an earlier private input named (CF19 version 2's included).

- Quests: every quest of the seven masters (the winning record, not deleted) with DNAM bit 0 whose compiled scripts
  our reader reads, never named before, and with no fragment at a start-up stage (a stage with INDX flag 0x02) that
  calls Stop, Reset or CompleteQuest: 186 (24 with a start-up stage). CF18's run is why the last condition is new:
  its 3 quests with the bit that read not running were the only ones of its 64 with such a fragment, and the 61
  that ran had none. The 8 quests with the bit and such a fragment are read again and reported (some named before);
  32 quests without the bit, never named before, spread over the masters in key order, are reported (controls).
- Containers: 19 persistent placed containers of the first master, never named before, not deleted, not initially
  disabled, without script, enable parent or override; their base has no script and holds at least one fixed item
  entry that no leveled list of the base can give: 31 such entries (by item, counts summed), 16 of the containers
  with leveled entries as well. One control item (a misc item of the first master, no script, never named before,
  of a positive weight) that no record of these containers holds and no quest record or script property names.
- Actors: 72 persistent placed actors of the first master on the same reference terms, not starting dead, their base
  without script and never named by a quest or script; all of templated bases (no untemplated base was free, so the
  actor half of `inventory_start_records_v1` is not read here).

## The early check

The first block is the first 8 actors' RefInfo. The run stops when it is not answered within 60 s
(`assert_answered`).

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `world_actor_placed_position_v1` | 72 actors, RefInfo read first in the run | each stands at its record's DATA position |
| `inventory_start_records_v1` | 31 fixed entries of 19 containers by Holds (GetItemCount), and the control item in each (19) | each container holds its record's count of each fixed entry and none of the control item |
| `inventory_unopened_container_counts_v1` | the 19 containers, Holds of every fixed entry and the listing (Inventory, the script extender's item list) | a container never opened holds its record's fixed entries though the listing shows none of them |
| `quest_start_game_enabled_v1` | 186 quests with DNAM bit 0 as above, QuestState at the lowest start-up stage (0 without one) | a quest with the bit runs |

## Decision

A case is judged when its read is answered (an actor's, when RefInfo also answers with the reference asked for; a
container's for the unopened rule, when every Holds of its fixed entries and its listing answer).

- `world_actor_placed_position_v1`: agrees when every axis of the read position lies within 0.5 units of the
  record's. Confirmed when none disagrees and at least 20 are judged; inconclusive otherwise. Never refuted here: the
  test save is two minutes into a new game, and an actor's package or a script may have moved it since; how many lie
  within 1 unit, the largest axis difference and whether the disagreeing ones were loaded are reported.
- `inventory_start_records_v1`: agrees when Holds equals the record's count (0 for the control item). Refuted at 2
  disagreements; confirmed when none disagrees and at least 20 are judged; inconclusive otherwise.
- `inventory_unopened_container_counts_v1`: agrees when every fixed entry's Holds equals the record's count and the
  listing lists none of the fixed entries. Refuted at 2 disagreements; confirmed when none disagrees and at least 12
  are judged; inconclusive otherwise.
- `quest_start_game_enabled_v1`: agrees when QuestState reads it running. Confirmed when every judged one runs and at
  least 30 are judged; inconclusive otherwise. Never refuted here, for CF18's reason: the save is two minutes into a
  new game, so a script may have stopped a quest since.

Reported, not judged: the self-stopping quests and the controls, running or not; whether the start-up stage read is
done; the listing's own length per container; the disagreeing cases by role.

## Dropped

- the actor half of `inventory_start_records_v1`: no untemplated actor base of the first master is free of earlier
  inputs and placeable without a script.

## Time

367 probe calls in 49 batches; the waits 18 minutes; expected 1729 seconds = waits + 8 s per batch + 300 s for the
launch, 29 minutes; budget 33 minutes; timeout 2220 seconds.
