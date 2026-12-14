# CF16 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf16_design.py`, design version 1, design digest
`47beca90efe20dca888ed9fc6dc462ca3568a982058b4a2472b5402c95c8f4e7`), the analysis (`tools/analyze_cf16.py`) and the private input (`build/experiments/cf16.json`, SHA-256
`7198933cb259632fc8f50f25d4fbd97f67fc53559a9f51e93a522e2dab82240c`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. The probe is compiled on the bench from
this commit's `papyrus/osp_probe.psc` (revision 2) and pinned by its SHA-256 in the run sheet.

## The points

Chosen before the run by our own reader of the seven masters (records, compiled scripts and their fragments, read by
our parsers), which follows the engine's model of quests (`crates/fo4-vm`, quest stages, objectives and the condition
functions), of enable parents (the start state through bit 0 of the parent flags) and of the world's triggers and
location change events. The engine binary is not run in this batch; each prediction is the model's answer for the
record facts read. Left out everywhere: every form and reference an earlier private input named. A cell and two
locations that only a census dump of an earlier batch listed (cells and their location chains, no subject read) are
used as the context of the two moves, never as a subject. The quests set by the console have no quest script and no
event; the fragments of the stages set run nothing but objective calls on their own quest. Every alias of a stopped
quest the run may start is optional or holds a unique actor, and the aliases that add packages are optional and borrow
their reference from another quest's alias. No setstage moves the player or advances the main story.

## The revision 2 reads, first, on a known case

Before any rule's read: QuestState of a running quest with no fragment at the stage read, in the same block as the
revision 1 reads Running, Stage and StageDone of the same quest and stage; and Distance between two placed statics of
the save's cell, against the distance of their record positions (within 1.0 unit). If QuestState's three items
do not equal the revision 1 reads, no QuestState read is judged in this run (every case it carries is reported only);
likewise for Distance and function 1.

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `quest_set_stage_v1` | 13 cases: 3 running quests set to a higher stage, then to a lower one (3 more cases: the lower stage done, the quest still running); 4 stopped quests set to a stage; one running quest set to two stages in turn; one stopped quest of the add-on town set by the console after its trigger (the control below) | the stage set is done and current (the lower stage: done; its current-stage clause is left to the next rule), the quest runs; a stopped quest starts, its start-up stages done |
| `quest_current_stage_highest_v1` | 3 running quests: stage H, then stage L below H (both not done before, the current stage below L) | the current stage stays H (the switch on); the other reading (the stage set last) predicts L |
| `quest_set_stage_absent_open_v1` | 5 quests set to a stage their record does not hold: 2 stopped, 3 running | the run's default leaves the state undetermined: no value is predicted; the decision below says what each outcome means |
| `quest_objectives_v1` | 3 cases: a running quest's stage that displays an objective, then its stage that completes it and displays the next; a stopped quest's stage, set by the console, that displays its objective | the displayed and completed states the fragments set; completing an objective leaves it displayed; an objective no call touched reads 0 |
| `quest_record_partial_previous_v1` | 2 quests whose winning record (an add-on's) is a partial form holding only its editor ID and scripts, its earlier occurrence start-game enabled | the quest runs at the save (read from the earlier occurrence); without the rule the winner's absent flags predict not running |
| `world_location_change_event_v1` | 1 case: the player alias of a running quest sets a stage when its holder leaves the add-on town's location; the player moved into the town (from the save's cell) and then into an interior of another location | the stage is done after the second move; not done after the first (entering: the alias's script checks only the location left) |
| `vm_disable_hides_reference_v1` | 8 cases: 3 placed statics of the save's cell disabled then enabled; one initially disabled object of the interior enabled then disabled | disabled: IsDisabled 1 and not 3D loaded; enabled: IsDisabled 0 and 3D loaded (the initially disabled object drawn as an active one) |
| `xesp_child_flag_agrees_chain_v1` | 8 persistent children of 4 parents that start disabled, each child with its own initially-disabled flag and bit 0 clear; read at the save, after each parent is enabled by the console, after each is disabled again (24 cases) | the child follows its chain: disabled, enabled, disabled |
| `xesp_flag_bit1_not_presence_v1` | 5 persistent children of 2 parents (4 with bit 1 of the parent flags set, the others without), read at the save, with each parent flipped by the console and flipped back (15 cases) | IsDisabled is the parent's state through bit 0 only; bit 1 changes nothing |
| `world_trigger_enabled_v1` | 7 cases: three set-stage triggers of the add-on town under one enable parent that starts disabled, each setting a stage of its own stopped quest (no fragment, no prerequisite); the player placed inside the first, the parent enabled; the parent disabled, the player placed inside the second, the parent enabled again | while disabled with the player inside: the quest stays stopped and its stage not done; enabled with the player inside: the stage done; a trigger the player is not inside: not done |
| `cond_fn_56_quest_running_v1` | 9 console reads (`set G to [player.]getquestrunning Q`): 4 on the player, 1 on a picked static, the rest with no subject | the console's value equals the Papyrus IsRunning read just before and just after |
| `cond_fn_58_quest_stage_v1` | 7 console reads (`getstage`), 3 on the player, 1 on a picked static | equals GetStage before and after |
| `cond_fn_59_stage_done_v1` | 8 console reads (`getstagedone Q N`), no subject | equals GetStageDone(N) before and after |
| `cond_fn_1_distance_v1` | 6 console reads (`set G to [player.]getdistance R`): 4 from the player, 2 from a picked static (to a static, and to the player) | equals the Papyrus GetDistance from the same subject to R before and after, within 1.5 unit (the global holds a whole number); reported: the native distance between two statics against their record positions |

## Decision

A case is judged when every gate it carries holds and every item it judges was answered (a console read: the global
not left at the sentinel -7). Gates: a quest's state before the set (running or stopped as named, the stages set
not done, the current stage below the lower stage); an objective's state before; a parent's read in the same state
for its children; the statics read enabled and 3D loaded before; the player's cell and location after each move (the
Ask reads); the trigger parent read disabled or enabled as the step needs; the player's position inside the trigger's
box (its half extents about its position, turned by its rotation; the player may stand up to 128 units under the
box) or outside the others; for the location case, the quest running with its prerequisite stage done and the stage
not done at the first move and before the second; for the partial forms, a reference of each add-on answering (the
add-ons are loaded). For a console read: the two native reads around it agree with each other (distance: within
2.0 units).

For every rule but the absent-stage one: refuted when at least the refutation count of judged cases disagrees;
confirmed when none disagrees and the minimum is judged; inconclusive otherwise.

| Rule | Agrees when | Minimum judged | Refuted at |
| --- | --- | --- | --- |
| `quest_set_stage_v1` | running 1, the stage current, the stage done (start-up stages done) | 8 | 2 |
| `quest_current_stage_highest_v1` | the current stage is the higher stage | 2 | 2 |
| `quest_objectives_v1` | every objective read as predicted | 2 | 2 |
| `quest_record_partial_previous_v1` | Running and QuestState read the quest running | 1 | 2 |
| `world_location_change_event_v1` | the stage done after the second move | 1 | 1 |
| `vm_disable_hides_reference_v1` | IsDisabled and 3D loaded as predicted | 4 | 2 |
| `xesp_child_flag_agrees_chain_v1` | IsDisabled as the chain predicts | 12 | 2 |
| `xesp_flag_bit1_not_presence_v1` | IsDisabled as bit 0 predicts | 6 | 2 |
| `world_trigger_enabled_v1` | the quest stage done or not as predicted | 3 | 2 |
| `cond_fn_56_quest_running_v1` | the console value equals the native | 5 | 2 |
| `cond_fn_58_quest_stage_v1` | the console value equals the native | 5 | 2 |
| `cond_fn_59_stage_done_v1` | the console value equals the native | 5 | 2 |
| `cond_fn_1_distance_v1` | within 1.5 of the natives' mean | 4 | 2 |

`quest_set_stage_absent_open_v1`: each judged case (both reads answered) is "unchanged" (running, current stage and the
absent stage's done all as before) or "changed". Refuted when, within each kind (stopped, running) that has a judged
case, every judged case has the same outcome: the call's effect is then determined by the quest's state, so leaving
the state undetermined is not needed (all unchanged: a refusal; the planned measurement's reading). Confirmed when two
judged cases of one kind differ. Inconclusive with no judged case. What changed is reported.

Reported, not judged: the console reads' agreement with the model's values where the design wrote one; the native
distance between two statics against their record positions; the player's cell per phase against the plan.

## Dropped (no case the existing tools can judge)

- `pex_auto_state_inherited_v1`: every running quest whose alias death counters inherit the waiting auto state is named by an earlier input or needs main-story progress, and the kills it needs change what other cases read.
- `vm_lock_state_event_v1`: no running quest whose stage the lock change event sets is free of earlier inputs and of stages that change the game; no placed reference sets a stage on its own lock change; and with no lock read a console unlock that did nothing cannot be told from a missing event.
- `vm_lock_state_v1`: no read of a lock's state on Windows: the console's get verbs print nothing readable there, no read-only set shape takes a lock function, and no probe function reads IsLocked.
- `walk_door_lock_record_closed_v1`: the same: the rule is judged on a door's lock state, which nothing reads on Windows.

## Time

258 probe calls in 130 batches, two moves of 120 s each followed by the plugin's snapshot; the waits
21 minutes; expected 2577 seconds = waits + 8 s per batch + 300 s for the launch, 43 minutes; budget
47 minutes; timeout 3060 seconds.
