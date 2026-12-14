# The probe's revisions 2 and 3: reads, a lock watcher and three named changes

Probe revision 2 adds four global functions to `papyrus/osp_probe.psc`. Each
reads the game through vanilla Papyrus natives only (no script extender
function, no native code of ours) and writes one line in the probe's usual
form, `osp TAG KIND VALUE...` or `osp TAG KIND none`. None of them changes the
game's state. They exist because three confirmation drafts had to drop rules
for want of a read (the table below says which of those rules each read
recovers, and which it does not).

Revision 1 is the probe as it was before this change; earlier probe changes
carried no number, only the compiled `.pex`'s SHA-256, which each run's plan
records and each kit sheet pins. `PROBE_REVISION` in
`tools/experiment_core.py` holds the number; a batch that calls a revision 2
read needs a `.pex` compiled from this source, pinned by its new hash.

Not compiled here: Caprica runs on the bench (the compile line is in
[harness.md](harness.md)). The new code follows the existing functions'
patterns (a form by plugin name and decimal ID, `none` when missing, booleans
as 0 or 1), and `tests/test_experiment_probe_reads.py` checks offline what can
be checked without a compiler: the declared arguments against `PROBE_ARITY`,
the closed pattern, the absence of every native that changes the game in the
four bodies, the stub sources, and the log lines' parsing
(`tools/probe_reads.py`). The first run that uses them should read each once
on a known case before any rule depends on it, and the script log
(`papyrus.log`) of that run should show no error for them.

## The calls

A reference is a plugin file name and the form's ID within it (decimal), or
`player` (the ID is then ignored, pass 0). Combat also takes `slot` and a slot
of our second script (`osp_hits`, attached to the player as in DM1).

| Call (after the log name) | Line | Natives |
| --- | --- | --- |
| `Distance` `TAG PLUGIN_A ID_A PLUGIN_B ID_B` (5) | `distance D CELL_A CELL_B` (the distance from A to B; each reference's parent cell's form ID, 0: none) or `distance none` | ObjectReference.GetDistance, GetParentCell |
| `Combat` `TAG PLUGIN ID` (3) | `combat ID INCOMBAT STATE TARGET DEAD` (the actor's form ID; IsInCombat 0 or 1; GetCombatState: 0 not in combat, 1 in combat, 2 searching; the combat target's form ID, 0: none, 20 the player; IsDead) or `combat none` | Actor.IsInCombat, GetCombatState, GetCombatTarget, IsDead |
| `QuestProperty` `TAG PLUGIN QUEST_ID SPACE1 SPACE2 SCRIPT PROPERTY` (7) | `qprop RUNNING STAGE 1 TYPE VALUE`; `qprop RUNNING STAGE 0` when no script of that name is attached to the quest; `qprop none` without the quest | ScriptObject.CastAs, GetPropertyValue; Quest.IsRunning, GetStage |
| `QuestState` `TAG PLUGIN QUEST_ID STAGE` (4) | `queststate RUNNING STAGE STAGEDONE` (at one instant) or `queststate none` | Quest.IsRunning, GetStage, GetStageDone |

QuestProperty's script name is `SPACE1:SPACE2:SCRIPT`, a part given as `-`
being left out (the console's closed pattern takes no colon, so a namespaced
name travels in parts; at most two namespace parts). TYPE and VALUE: `bool`
0 or 1, `int N`, `float X`, `string TEXT` (the rest of the line, possibly
empty), `form FORMID` (any form, references included), `object TEXT` (a script
object that is not a form, as the game prints it), `none` (the property holds
None, or could not be read: what GetPropertyValue does for a name the script
does not declare is not given by the public listing; the run's script log
shows it), `other TEXT` (anything else, a struct). Base types are told apart
with the type check operator `is` (strict for base types, public wiki pages
`Operator_Reference` and `Cast_Reference`); objects by casts (a non-object Var
cast to an object gives None, `Cast_Reference`).

The stubs added (`papyrus/stubs/`): `ScriptObject.CastAs` (page
`CastAs_-_ScriptObject`, copy 2024-12-29), `ScriptObject.GetPropertyValue`
(listed among the member functions, not the script extender's, on
`ScriptObject_Script`, copy 2024-12-11; its own page has no archived copy),
`Actor.GetCombatState` (page `GetCombatState_-_Actor`, copy 2024-12-29, and
`Actor_Script`, copy 2024-12-29). GetDistance, IsInCombat, GetCombatTarget and
IsDead were stubbed already (DM1, C1).

## A Papyrus native is not the condition function

A condition function is evaluated by the game from a condition record by its
index, with its parameters and run-on target. A Papyrus native of the same
meaning (GetDistance, IsRunning, GetStage, GetStageDone, a property read) is a
different entry point. Its answer is C1's route 2 (docs/c1.md): evidence
about the quantity the condition function is believed to name, labelled "read
through the Papyrus native, not the condition function". It cannot judge
which parameter the condition function reads, whether it ignores the run-on
target, how it compares, or that the index means that quantity at all. Only
the condition function evaluated by the game judges those: C1's route 1 (the
console's `set GLOBAL to FUNCTION ...`, whose closed list does not take these
functions today; extending it is a change of the console's closed list, not
part of this revision), or a condition record of our own test plugin
evaluated by the game (the rules' planned measurements).

## Which dropped rule each read recovers

| Rule | Read | Recovered | Why |
| --- | --- | --- | --- |
| cond_fn_1_distance_v1 | Distance | Route 2 only | The read gives the Papyrus distance between two references (with their cells), checkable against their positions. That the condition function of index 1 is that distance, from its run-on reference to its first parameter, is not judged by it; the rule stays pending for route 1 or a condition record. |
| cond_fn_56_quest_running_v1 | QuestState (also the older Running) | Route 2 only | IsRunning is the native of the same meaning. The claims about index 56 (the first parameter names the quest, the run-on target is not read) are about the condition function and are not judged. |
| cond_fn_58_quest_stage_v1 | QuestState (also the older Stage) | Route 2 only | As above for GetStage and index 58. |
| cond_fn_59_stage_done_v1 | QuestState (also the older StageDone) | Route 2 only | As above for GetStageDone and index 59; that the second parameter is a stage integer is a claim about the condition record and is not judged. |
| cond_fn_629_quest_variable_v1 | QuestProperty | Partly, route 2 | The read gives the value of a named property of a named script on the quest. For a condition whose variable is an auto property's backing variable (`::Name_var`), the property `Name` reads that variable's value, so the value chain the rule predicts (the VMAD value, else the stored initial value, else the type's default, or the value the run holds) can be checked at the read's instant. Not judged: the condition function's own answer (its truth value as 1 or 0, the comparison), the case of a variable declared by more than one script with different values (each script is read on its own; the condition's choice between them is not seen), and every condition whose variable is not a property (a plain script variable: no vanilla native reads a variable by name, so those stay unreadable). For a property that is not auto, the read is the property's own get, not assumed equal to any variable; such rows are left out. |
| vmad_property_sets_variable_v1 | QuestProperty | Partly | For scripts attached to quests only (the read reaches no reference, actor or alias script; the rule's planned measurement is on a placed reference): an auto property that no code of its scripts assigns (checked offline) reads back the VMAD value if the first clause holds. Not judged: "before any event" (the read comes after the scripts were attached and their events may have run; it only shows the value when nothing assigns it); "a property without a variable receives nothing" (a property that is not auto answers through its own get, which says nothing about a variable); "not declared receives nothing" (a name the script does not declare cannot be read; GetPropertyValue's answer for it is undocumented). |
| fight_combat_state_natives_v1 | Combat | Yes, at the read instants | The read calls the very natives the rule is about: IsInCombat, GetCombatState and GetCombatTarget, on the player and on the actors fighting it (by plugin reference or by slot), with IsDead. Before and during an attack it shows the player's IsInCombat, each attacker's state and target, and the state once killed. Limits: each read is one instant (the batch costs about 8 s), so a state that comes and goes between reads is not seen; the player's own combat against an actor that does not fight back is read only if a design provokes it. |
| fight_combat_state_events_v1 | Combat | No | The rule is about the delivery of the combat state change event to the actor's scripts, its aliases' scripts and remote registrations. A read sees only the state values at its instants (it supports the meaning of 0, 1 and 2 toward a target, the rule's weak part), never an event or its receivers. It needs a receiver script registered for that event (as our second script receives hit events for DM1), which is a new script, not a read. |

## Condition functions through the console (route 1)

Separate from probe revision 2, the closed list's `set GLOBAL to (...)` pattern takes the read-only shapes EX1 design 6
introduced, ported unchanged, plus one more:

- `set G to [REF.]getitemcount FORM`;
- `set G to [player.]getquestrunning QUEST` and `set G to [player.]getstage QUEST`, the quest by form ID only;
- `set G to getstagedone QUEST N`, no prefix, the stage a plain number of up to five digits;
- `set G to [REF.]getdistance REF2`, the other reference by its eight-digit form ID.

Each evaluates the condition function itself (the console's named call) into a global the design names (one of ours
or a test global), set first to a sentinel; the probe's GlobalValue reads it back. Nothing else is accepted: an editor
ID where a form ID is required, a reference prefix on the quest shapes other than the player's, an extra word, or a
second command is refused (tests/test_experiment_set_reads.py). This is the route that judges the condition functions
1, 56, 58 and 59 themselves, within the caveat that the console's named call is the function the condition index
denotes as far as the game's own command table says so.

## Revision 3

Probe revision 3 adds seven global functions to `papyrus/osp_probe.psc`, a lock watcher to our second script
(`papyrus/osp_hits.psc`), and two changes of the console's closed list. Four calls read and change nothing
(`HasEffect`, `LockState`, `Angle`, `ScriptState`); one registers our second script for a reference's lock events and
changes nothing in the game (`LockWatch`); two change the game, each in one named way, in a session that is never
saved (`LockSet` locks or unlocks a reference by script, `MoveRef` moves a reference that is not the player onto
another). They exist for eight pending rules that EX1 could not reach on
Linux without a read (the table below). `PROBE_REVISION` is 3; a batch that calls any of them needs a `.pex` compiled
from this source, pinned by its new hash. A batch that attaches our second script and calls `LockWatch` needs its new
`.pex` too; batches pinned to the earlier `osp_hits.pex` keep it, since nothing they call changed.

As for revision 2, nothing is compiled here: `tests/test_experiment_probe_rev3.py` checks the declared arguments
against `PROBE_ARITY`, the closed pattern, that the reads and the registration call no native that changes the game,
that each change calls only its own, the stub sources, the list changes and the log lines' parsing
(`tools/probe_reads.py`). The first run that uses a call reads it once on a known case before any rule depends on it,
and that run's script log should show no error for it.

| Call (after the log name) | Line | Natives |
| --- | --- | --- |
| `HasEffect` `TAG PLUGIN ID MGEF_PLUGIN MGEF_ID` (5) | `haseffect ID HAS DEAD LOADED` (the actor's form ID; HasMagicEffect, IsDead, Is3DLoaded, each 0 or 1) or `haseffect none` (not an actor, or not a magic effect) | Actor.HasMagicEffect, IsDead, ObjectReference.Is3DLoaded |
| `LockState` `TAG PLUGIN ID` (3) | `lockstate ID LOCKED LEVEL OPEN LOADED` (IsLocked 0 or 1; GetLockLevel; GetOpenState as the engine numbers it; Is3DLoaded) or `lockstate none` | ObjectReference.IsLocked, GetLockLevel, GetOpenState, Is3DLoaded |
| `Angle` `TAG PLUGIN ID` (3) | `angle ID CELL X Y Z AX AY AZ SCALE` (form ID, parent cell's form ID, position, GetAngleX/Y/Z, GetScale) or `angle none` | ObjectReference.GetPositionX/Y/Z, GetAngleX/Y/Z, GetScale, GetParentCell |
| `ScriptState` `TAG PLUGIN FORM_ID ALIAS_ID SPACE1 SPACE2 SCRIPT` (7) | `sstate 1 STATE` (the state's name; nothing after the 1 for the empty state), `sstate 0` (no script of that name attached), `sstate none` (no form, or no such alias) | Quest.GetAlias, ScriptObject.CastAs, GetState |
| `LockWatch` `TAG PLUGIN ID` (3) | `lockwatch ID LOCKED LEVEL OPEN LOADED REGISTERED`, or `lockwatch none` without the reference or our armed second script; each change the game then sends comes as `ev lock SEQ T REFID LOCKED LEVEL` | ScriptObject.RegisterForRemoteEvent; ObjectReference.OnLockStateChanged as a remote event |
| `LockSet` `TAG PLUGIN ID LOCK` (4) | `lockset LOCKTEXT LOCKTEXT` (the five words of LockState before, then right after) or `lockset none` (also for the player) | ObjectReference.Lock(LOCK, not as owner) |
| `MoveRef` `TAG PLUGIN ID TARGET_PLUGIN TARGET_ID MATCH` (6) | `moveref POSE POSE POSE MATCH` (the nine words of Angle before, right after, and one second of game time later) or `moveref none` (also when the reference moved is the player) | ObjectReference.MoveTo(target, no offset, MATCH), Utility.Wait |

`MoveRef` and `LockSet` refuse the player. `ScriptState` names the form itself with an alias ID of
-1. The script name travels in parts as in QuestProperty.

The stubs added (`papyrus/stubs/`), each line as the member listing gives it: `ObjectReference.IsLocked`,
`GetLockLevel`, `GetOpenState`, `GetScale`, `Lock`, `SetPosition` and the event `OnLockStateChanged`
(`ObjectReference_Script`, copy 2024-12-28), `ScriptObject.GetState` (`ScriptObject_Script`, copy 2024-12-11).
HasMagicEffect, MoveTo, GetAngleX/Y/Z, Is3DLoaded and RegisterForRemoteEvent were stubbed already (EF1, DM1, AL1).

### The closed list

- `removeitem`: `player.removeitem ITEM N` or `REF.removeitem ITEM N`, the reference and the item each by its
  eight-digit form ID, N from 1 to 99999; no silent flag, no editor ID. It is the other half of
  `inventory_set_by_caller_v1` (CF18 judged the additem half).
- `set G to getiscurrentweather WEATHER`, the weather by its eight-digit form ID, no prefix (a prefix with a placed
  reference's form ID does not run in the console's `set`, EX1's explore-24). For `climate_single_weather_v1`.

### Fall, tried and dropped

An eighth function, `Fall`, raised the player by `SetPosition(x, y, z + H)` and sampled its height in real time, for
`walk_gravity_v1`. On Linux under Proton (CF20 parts K and F) it never showed a rise: with the first sample after a
wait, the first sample came 0.53 s after the raise (a wait lasts at least about one frame, about 0.1 s there); with a
sample read at once after `SetPosition`, that sample already equalled the height before the raise, at raises of 128,
32, 512 and 256 units, and stayed there for 2 to 2.7 s. `SetPosition` on the player either does not apply or is undone
before the next read. Fall was removed from the probe and the closed list; `walk_gravity_v1` stays parked with this
reason (the player's movement is the owner's own test).

### Which pending rule each call reaches

| Rule | Calls | Reached | What stays open |
| --- | --- | --- | --- |
| effect_start_effects_v1 | HasEffect | Yes, at the read instants | Function 214 itself (the condition function, not the native); effects applied between the start and the read are the design's to exclude. |
| vm_lock_state_v1 | LockState, LockSet | Yes | The owner argument (LockSet passes "not as owner" only). |
| walk_door_lock_record_closed_v1 | LockState | The record half (a door with a lock record reads locked, one without reads unlocked) | The player's walk being refused: no call makes the player walk through a door. |
| vm_lock_state_event_v1 | LockWatch, LockSet | The clause "a script's own Lock call raises no event" (an `ev lock` line after LockSet refutes it); the console's `unlock` (already on the list) reported | The player picking the lock (a lockpicking menu, not driven by the harness); events on the reference's own scripts and its aliases' scripts (only our registration is seen). |
| timeline_move_stored_rotation_v1 | MoveRef, Angle | Yes for a reference that is not an actor, with MATCH 0 and 1 | Moves to another space. |
| timeline_actor_stored_rotation_v1 | MoveRef, Angle | The MoveTo case | A package destination: an actor walking there is read by Angle at instants only. |
| timeline_actor_target_rotation_v1 | MoveRef, Angle | The MoveTo case, onto a rotated marker | As above. |
| pex_auto_state_inherited_v1 | ScriptState | Yes, for instances that exist at the read (a quest's or an alias's script whose own script declares no auto state) | Instances made during the run. |
| climate_single_weather_v1 | `set G to getiscurrentweather W` (list) | Yes, at the read instants | Several days of weather: one launch reads a few hours. |
| inventory_set_by_caller_v1 | `removeitem` (list) | The removeitem half | |

`timeline_actor_faces_way_v1` stays out: the turn during a walk needs a timed angle sampler of a walking actor and a
walk the harness drives.

## Revision 4

Probe revision 4 adds five global functions to `papyrus/osp_probe.psc`. Three read and change nothing (`Activation`,
`Furniture`, `SitState`); two change the game, each in one named way, in a session that is never saved
(`ActivationSet` blocks or unblocks a reference's activation by script, its activate text left shown;
`KeywordRemove` removes one keyword from a reference at run time). Both refuse the player. They exist for four
pending rules no earlier read reaches (the table below). `PROBE_REVISION` is 4; a batch that calls any of them needs
a `.pex` compiled from this source, pinned by its new hash. Our second script is unchanged.

As for revision 3, nothing is compiled here: `tests/test_experiment_probe_rev4.py` checks the declared arguments
against `PROBE_ARITY`, the closed pattern, that the reads call no native that changes the game, that each change
calls only its own and refuses the player, the stub lines and the log lines' parsing (`tools/probe_reads.py`). The
first run that uses a call reads it once on a known case before any rule depends on it, and that run's script log
should show no error for it.

| Call (after the log name) | Line | Natives |
| --- | --- | --- |
| `Activation` `TAG PLUGIN ID` (3) | `activation ID BLOCKED LOADED` (form ID; IsActivationBlocked 0 or 1; Is3DLoaded) or `activation none` | ObjectReference.IsActivationBlocked, Is3DLoaded |
| `ActivationSet` `TAG PLUGIN ID BLOCK` (4) | `activationset ACTIVATIONTEXT ACTIVATIONTEXT` (the three words of Activation before, then right after) or `activationset none` (also for the player) | ObjectReference.BlockActivation(BLOCK, text shown) |
| `Furniture` `TAG PLUGIN ID` (3) | `furniture ID INUSE INUSE_UNRESERVED LOADED` (IsFurnitureInUse with reservations counted, then ignored, each 0 or 1; Is3DLoaded) or `furniture none` | ObjectReference.IsFurnitureInUse, Is3DLoaded |
| `SitState` `TAG PLUGIN ID` (3) | `sitstate ID STATE FURNITURE` (the actor's form ID; GetSitState as the engine numbers it; the form ID of the furniture it uses, 0 without one) or `sitstate none` (not an actor) | Actor.GetSitState, GetFurnitureReference |
| `KeywordRemove` `TAG PLUGIN ID KEYWORD_PLUGIN KEYWORD_ID` (5) | `kwremove ID BEFORE AFTER BASE` (the reference's HasKeyword before and right after the removal; its base's HasKeyword after; each 0 or 1) or `kwremove none` (no reference, no keyword, or the player) | ObjectReference.RemoveKeyword, HasKeyword; Form.HasKeyword |

The stubs added (`papyrus/stubs/`), each line as the member listing gives it, without defaults (the probe passes
every argument): `ObjectReference.IsActivationBlocked`, `BlockActivation`, `IsFurnitureInUse`, `RemoveKeyword`
(ObjectReference_Script, copy 2024-12-28), `Actor.GetSitState`, `GetFurnitureReference` (Actor_Script, copy
2024-12-29).

### Which pending rule each call reaches

| Rule | Calls | Reached | What stays open |
| --- | --- | --- | --- |
| vm_activation_blocked_state_v1 | Activation, ActivationSet | Yes: never blocked, after a block and after an unblock | A block made by another script or by the record. |
| vm_furniture_in_use_v1 | Furniture, SitState | Free furniture; furniture an actor of the place already uses (SitState names it) | The player sitting: no call makes the player sit, and the harness drives no activation of furniture. |
| vm_sit_state_v1 | SitState | The standing player and actors, and actors the place already seats | The player's own sitting, as above. |
| vm_keyword_runtime_v1 | KeywordRemove | The RemoveKeyword half, on a keyword the reference's base carries | The AddKeyword half (no call adds one). |
