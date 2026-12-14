# CF25 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf25_design.py`, design version 1, design digest
`5c89ff04dbc4fce4f1c0b322cf40d2000fc39a5ad97edcad83c223ecdd448997`), the analysis (`tools/analyze_cf25.py`) and the
private input (`build/experiments/cf25.json`, SHA-256
`dbaada34b8b6ac82ad04eb384f420e93599be97af7a6303eef3faa2ba2f4c604`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. The probe is compiled on the bench from
this commit's `papyrus/osp_probe.psc` and pinned by its SHA-256 in the run sheet; CF25 calls no function an earlier
run did not already call on the bench (RefInfo, Holds).

## Why

CF22 left `world_actor_placed_position_v1` inconclusive: 18 of its 72 actors stood elsewhere, and after the run our
reader found that all 18 have, through their templates, a default package list holding a package of the master
package template, while the 49 actors with no package of it all stood at their position.
`world_actor_placed_position_v2` was written from that reading; CF22's data suggested it and cannot confirm it. CF25
reads actors no earlier input named, CF22's included.

## The points

Chosen before the run by our own reader of the seven masters (records read by our parsers), which follows the
engine's model of placed references, templates and packages. The engine binary is not run in this batch; each
prediction is the model's answer for the record facts read. Left out as a judged subject: every reference and
base an earlier private input named (5 of the reported holders below are CF22's actors).

- Actors: every persistent placed actor a master owns (not overridden by a later master), not deleted, not initially
  disabled, not starting dead, without script or enable parent, never named by a quest record or a script property,
  never named by an earlier input; its base an actor or a leveled actor base whose template chain holds no script and
  that no quest or earlier input names: 39, none of them of the first master (every one of the first master on these
  terms was named before; CF22 read 72 of them).
- Their kind, from the AI packages and the default package list their base gives through its templates (the
  template flag of each, else the template): `master` when any of them is of the master package template or is it
  (31); `none` when there is none (4); `travel` when the only packages are of the travel template (4). No other kind
  occurs. The 8 of kinds `none` and `travel` are judged; the 31 are reported.
- Holders, reported only: 11 actors with a base of a template whose flags carry the inventory bit (C1's reading
  gives such a base its own record's entries), whose base's own record holds a fixed entry that no leveled list and
  no outfit of the template chain can give: 12 entries, each of count 1 and each held also by a record of the
  template chain, so the read cannot tell the base's entries from the template's; 6 of them are among the 39 actors,
  5 are CF22's actors (CF22 read only their positions). One control item (a misc item of the first master, no script,
  never named before) that no record of these chains holds.

## The early check

The first block is the first 8 actors' RefInfo (the judged ones). The run stops when it is not answered within 60 s
(`assert_answered`).

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `world_actor_placed_position_v2` | 8 actors of kinds `none` and `travel`, RefInfo read first in the run | each stands at its record's DATA position |

Reported, with the model's answer: the 31 actors of kind `master` (the rule says nothing of them; CF22 found 18 of 23
elsewhere); the holders' 12 entries (each read at count 1) and the control item (0 in each).

## Decision

A case is judged when RefInfo answers with the reference asked for. An actor agrees when every axis of the read
position lies within 0.5 units of the record's.

- `world_actor_placed_position_v2`: refuted at 2 disagreements; confirmed when none disagrees and all 8 are judged;
  inconclusive otherwise (8 is the largest number of new actors on these terms; the minimum is all of them).

Reported, not judged: per kind, how many stand at their position and elsewhere, the largest axis difference, how many
lie within 1 unit, whether the disagreeing actors were loaded or disabled; the holders' reads that equal the model's
count, and the control item's.

## Dropped

- `quest_start_game_enabled_v2`: of the 457 quests with DNAM bit 0, 454 were named by earlier inputs and the 3 left
  are not readable by our script reader; reading named quests again repeats CF18 and CF22.
- The actor half of `inventory_start_records_v1`: no untemplated actor base is free of earlier inputs among actors
  placeable without a script; the templated holders above are reported only.

## Time

62 probe calls in 10 batches; the waits 3 minutes; expected 557 seconds = waits + 8 s per batch + 300 s for the
launch, 10 minutes; budget 14 minutes; timeout 1080 seconds.
