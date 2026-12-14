# CF19 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf19_design.py`, design version 1, design digest
`7224821d3b17dd15104fa3532ae0120caa2432a9e0295a43a2274b55d5586c49`), the analysis (`tools/analyze_cf19.py`) and the
private input (`build/experiments/cf19.json`, SHA-256
`6f1300f6c60b5c64ad8c8d6effa39938f209b24b79aee016698cd8ba2a6382b0`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. The probe is compiled on the bench from
this commit's `papyrus/osp_probe.psc` and pinned by its SHA-256 in the run sheet; CF19 calls no function the test
profile run (TP1) did not already call on the bench.

## The points

Chosen before the run by our own reader of the seven masters (records, compiled scripts and their fragments, the
locations' special reference lists LCSR and ACSR, read by our parsers), which follows the engine's model of quests,
quest aliases, enable parents, trigger volumes and location change events. The engine binary is not run in this
batch; each prediction is the model's answer for the record facts read. Left out as a subject: every quest, alias,
trigger and reference an earlier private input named. Used as context only: the four locations the moves reach and
the interior cell of the last move, which earlier inputs named, and 12 references that earlier inputs read as other
aliases' predicted references (the aliases read here are new). No setstage moves the player or advances the main
quest line. Every quest set to an absent stage has no quest script, no alias, no event and no fragment at its
start-up stages. At the receivers, the fragments of the stages set display or complete their own objectives, add a
map marker, re-evaluate one actor's package, enable a trigger or set their own quest's stages; one moves an actor of
its own quest and takes an item from it.

## The early checks and the known case

First block: the player's position, then Running, Stage and StageDone of a running quest at a stage it holds (probe
revision 1) and QuestState of the same quest and stage (revision 2). The run stops when that block is not answered
within 60 s (`assert_answered`). If QuestState's three items do not equal the revision 1 reads, no QuestState read is
judged in this run: the box, absent-stage and location rules are then reported only. After the first move the run
stops unless the player's read lies at least 1000 units from the start's (`assert_moved`).

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `world_trigger_box_v1` | 6 cases at two exterior places: two set-stage trigger boxes turned about z (by 0.5 and 5.145 rad, half extents 763 x 568 x 287 and 1031 x 857 x 506, scale 1, the player only), three points each: one outside the engine's box and inside the unturned box (no-unrot), one outside it and inside the box turned the opposite way (no-neg), one inside it and outside both other readings (fire) | the box holds a point when every local coordinate lies within the half extents, the local point being Rz(t) (p - c) with t the third rotation word: no-unrot and no-neg leave the stage not done; fire sets it |
| `quest_set_stage_absent_state_cf16_v1` | 12 quests set to the first multiple of 5 their record does not hold: 8 stopped (4 by the console's setstage, 4 by the probe's StageSet, i.e. a script's SetStage; 2 with start-up stages, 6 with no stage at all), 4 running (2 and 2; 2 with start-up stages, 2 with no stage) | after the set the quest runs and the stage is not done; a running quest's current stage is unchanged |
| `world_location_change_event_v1` | 6 receivers set up by the console (their prerequisite stage, which starts a stopped quest) at the save and fired by moves by the console: 3 player aliases' scripts that set a stage on leaving a location (one town of the base game, two on leaving an add-on location; each alias holding the player); 3 quest scripts registered for the player's location change that set a stage on entering a location (a settlement's exterior, an interior twice) | each stage done after the move that enters (or leaves) the location it names; not done before |
| `xesp_child_flag_agrees_chain_v1` | 7 persistent children (no actor) of 2 persistent parents that start disabled, each child with its own initially disabled flag and bit 0 clear; read at the save, after each parent is enabled by the console, after each is disabled again (21 cases) | the child follows its chain: disabled, enabled, disabled |
| `quest_location_special_refs_added_v1` | 13 reference aliases of running quests filled from a location alias with a ref type whose location lists the reference in its added rows (ACSR) and not in its own (LCSR): 7 starting enabled without an enable parent (2 under flag 0x80), 3 enabled through their chain, 3 disabled by their own flag under 0x80 | each alias holds the added row's reference (the location's special references are its LCSR rows and its ACSR rows) |
| `quest_alias_location_ref_v2` | 15 reference aliases filled from a location's one row of the type: 12 of running quests (4 enabled, 3 enabled under 0x80, 4 disabled by their own flag under 0x80, 1 enabled through its chain under 0x80), 3 of quests the probe starts first (StartQuest, no restart; 2 enabled through their chain, 1 enabled under 0x80) | each alias holds the row's reference |

## Decision

A case is judged when every gate it carries holds and every item it judges was answered. Gates:

- box cases: before each point, the trigger's stage not done and its quest's stage below the trigger's turn-off stage;
  the player's read position within 16 units (xy) of the point and its z within the box's z extent; the point where
  its kind says with 48 units to spare against the read xy (an assumed bound of the player's horizontal reach about
  its read position); and the control: after the last point at the first place, the player placed at the centre of
  a third box of the first box's quest (inside every reading, a stage of its own) and that stage read done. No box
  case is judged unless the control fired. The setpos order of each point is chosen so that no position on the way
  lies within 64 units of a box not yet fired, under any reading.
- absent-stage cases: before the set, the quest running or stopped as named and the stage not done.
- location cases: after the setup, the receiver running, its prerequisite done and its stage not done; an alias
  receiver's alias holding the player; the stage not done at every read before its move; the player's current
  location (the Ask read after each move) the location the receiver names at the move that enters it or before the
  move that leaves it, and another location at the other side of the change.
- child-flag cases: the parent read in the state the step needs.
- alias cases: the quest read running in the same AliasRef read.

Every rule: refuted when at least the refutation count of judged cases disagrees; confirmed when none disagrees and the
minimum is judged; inconclusive otherwise.

| Rule | Agrees when | Minimum judged | Refuted at |
| --- | --- | --- | --- |
| `world_trigger_box_v1` | the stage done or not as predicted | 5 | 2 |
| `quest_set_stage_absent_state_cf16_v1` | running 1 and the stage not done; a running quest's stage as before | 6 | 2 |
| `world_location_change_event_v1` | the stage done after its move | 5 | 2 |
| `xesp_child_flag_agrees_chain_v1` | IsDisabled as the chain predicts | 12 | 2 |
| `quest_location_special_refs_added_v1` | the alias holds the predicted reference | 6 | 2 |
| `quest_alias_location_ref_v2` | the alias holds the predicted reference | 8 | 2 |

Reported, not judged: StageSet's answer (the script's SetStage return value) and its before and after reads; the
start-up stages of the stopped quests set to an absent stage, done or not; the probe's starts; two aliases whose row
reference starts disabled through its chain (one with flag 0x80, one without), which `quest_alias_location_ref_v2`
leaves undetermined: held, empty or other; one collection alias of a started quest filled from a location with added
rows, against its location's LCSR and ACSR rows of the type (13); the box control's read; the player's location per
move against the plan.

## Dropped (no case this launch can judge)

- `world_trigger_sphere_v1`: both sphere triggers free of earlier inputs sit in exterior places a fifth move would reach; the launch keeps four.
- `world_trigger_point_v1`: the floor under each box is not read offline, so the design cannot place the player's reference point outside a box while its body crosses it; the judged points need the read height inside the box's height, where the point and body readings agree.
- `world_trigger_body_v1`: the same: the point and body readings agree at every judged point.
- `world_trigger_instant_v1`: the probe reads after a wait, not the second an event is raised.
- `world_trigger_order_v1`: no two trigger events are due at one second at any point.
- `quest_collection_alias_location_rows_v2`: one collection alias filled from a location with added rows is free of earlier inputs; it is read and reported, not judged.

## Time

171 probe calls in 58 batches, four moves of 120 s each followed by the plugin's snapshot; the waits 18 minutes;
expected 1807 seconds = waits + 8 s per batch + 300 s for the launch, 31 minutes; budget 35 minutes; timeout 2340
seconds.
