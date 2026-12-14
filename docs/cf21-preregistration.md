# CF21 pre-registration (design version 7: parts E, L, S, M, T and W; part M in its second version, at interior cells)

Fixed before any run, with the design (`tools/cf21_design.py`, design version 7, design digest `c89004478faa3bd49a04d1ca74d356b2c5182448dd3830a4fcb458ed5a0139a4`), the analysis
(`tools/analyze_cf21.py`) and the private input (`build/experiments/cf21.json`, SHA-256 `6ad7b6013d5198ce4594fe60ffecafd10771dab280ff6c23ccccc2da1e4b2e56`). Original code is MIT
OR Apache-2.0. One run per part from the level-1 test save, never saved. On Linux under Proton an outcome is
`observed`, labelled by platform, and no registry status changes; native Windows decides, with this file unchanged.
The probe is compiled from the commit that holds this file and pinned by its SHA-256 in each run's sheet.

## Part E: effect_start_effects_v1

Rule: an actor's active magic effects at the start are those of its start spells' entries without conditions (the
spells of its base's and its race's SPLO lists), and no other: HasMagicEffect is 0 for any other magic effect the run
did not apply.

Rows: EX1 EFS's of its design 17 (written before explore-24), unchanged: 20 rows of (holder, magic effect, expected
value). Two on the player at the save's place, both controls (expected 0); then nine cells (seven interiors, two
exteriors, none with a hostile crowd), each with its one qualifying placed actor (untemplated, unscripted, enabled, no
enable parent) and two rows: an effect of a start spell's entry without conditions on the entry or on the magic effect
(expected 1) and a control, an effect none of the holder's start spells lists (expected 0). These points are not new:
EX1 chose them, and explore-24 ran them on Linux, where the console's read did not run for any placed actor (every
actor row left the scratch global at its sentinel), so no actor row was read; its two player controls read 0.

Procedure: the player's two rows by HasEffect (the harness stops the run at once when the first does not answer); the
player's health base set to 5,000 and restored; per cell, in the rows' order, the health restored, the console's load
(`coc`), 120 s and the plugin's snapshot, the player's pose (Angle, which names its cell), then the cell's rows by
HasEffect (`haseffect ACTOR HAS DEAD LOADED`).

Decision rule:

- A row is judged when HasEffect answered for its holder, the holder is not dead, and, for a placed actor, the player's
  pose after its cell's load names that cell. It agrees when HAS equals the expected value.
- **supports**: every judged row agrees, with at least 8 expected rows and 8 controls judged. **contradicts**: any
  judged row disagrees (its role reported). **open**: otherwise.
- Reported, never judged: each row's LOADED, rows not judged and why, the player's level at the start and the end.

What each outcome means:

- On Linux: `observed` (supports or contradicts) under Proton, to be decided on Windows with the same rows.
- On native Windows: supports confirms the rule at these points (cross-platform replication of EX1's choice, not new
  points); contradicts refutes it as written, the disagreeing rows by role.
- Stays open in any case: entries with conditions (the engine leaves them open), leveled spell lists, effects applied
  between the start and the read (the cell's actors are read on its first load in this run; the player has played the
  save's first minutes), actors with a template or a script.

Expected time: one launch of about 31 minutes on Windows (31 probe calls, 9 loads at 120 s, 41 console
batches at 8 s, the 300 s launch).

## Part L: the lock rules

Rules:

- `vm_lock_state_v1`: `ObjectReference.Lock` changes the lock `IsLocked` answers; before any, a placed reference is
  locked when its record stores a lock record.
- `walk_door_lock_record_closed_v1`, its record half only: a placed door whose record stores a lock record is closed
  (reads locked) until a script unlocks it. The walk itself is not read.
- `vm_lock_state_event_v1`: a placed reference's lock changing raises `OnLockStateChanged()`. Read through our second
  script's remote registration for the reference (`ev lock` lines), not through the reference's own scripts or its
  aliases' (the chosen references have none).

Points, chosen by our own reader of the first master, none named by an earlier input: four interior cells with no
placed actor; their containers and doors with no script on the reference or its base, no enable parent, no link, no
scale, not initially disabled. The first cell: 12 containers with a lock record (levels as stored, including
one stored level above 100), 9 without, 1 door with and 3 doors without; the other three
cells: one door with a lock record each and up to four without. LockSet targets: the first cell's first two locked
containers with a stored level of 0 to 100 (unlocked, then locked again) and its first two unlocked ones (locked, then
unlocked).

Procedure: per cell, the console's load, 120 s and the plugin's snapshot, the player's pose (its cell), then LockState
of each listed reference (`lockstate ID LOCKED LEVEL OPEN LOADED`). In the first cell, after its reads, our second
script attached to the player and armed, LockWatch of the four targets, then each target's two LockSet calls in the
input's order, 5 s after each.

Decision rules:

- A LockState row is judged when it answered for a loaded reference in a cell that landed (the player's pose names
  it). It agrees when LOCKED is 1 exactly for a reference with a lock record. A LockSet change is judged when it
  answered; it agrees when the state right after equals the lock asked and the state right before equals the one the
  run left (the row's, then the previous change's).
- `vm_lock_state_v1`: **supports** when every judged row and change agrees, at least 8 rows with a lock record and 8
  without are judged, and all 8 changes are judged; **contradicts** when any disagrees; **open** otherwise.
- `walk_door_lock_record_closed_v1` (record half): the judged doors with a lock record; **supports** when each reads
  locked and at least 3 are judged; **contradicts** when one reads unlocked; **open** otherwise.
- `vm_lock_state_event_v1`: per target, the `ev lock` lines for it; **supports** when each target's events equal its
  judged changes in number and in the order of the lock asked, every change judged; **contradicts** when a target has
  fewer events than judged changes; **open** otherwise (more or other events are reported).
- Reported, never judged: each locked row's level against its stored level, the OPEN field, rows not judged and why.

What each outcome means: on Linux `observed`; native Windows decides with these points. Stays open in any case: the
owner argument of Lock (LockSet passes "not as owner"), lock picking and keys, the player's walk through a door, events
on a reference's own scripts and its aliases', references changed by scripts before the read.

Expected time: one launch of about 21 minutes on Windows (55 probe calls, 4 loads at 120 s, 30 console
batches at 8 s, the 300 s launch).

## Part S: pex_auto_state_inherited_v1

Rule: an instance of a script that declares no auto state starts in the auto state of its nearest ancestor that
declares one.

Rows, chosen by our own readers of the first master's script lists and of the game's compiled scripts, none named by an
earlier input; one row per form, each a script attached to the form itself (not to an alias), whose chain (the script
and its ancestors) calls GotoState in no load-time event (initialisation, load, cell load or attach, reset, unload):

- inherited (the script declares no auto state, an ancestor does): 16 quests (none starts with the game) and 8
  persistent references; expected: the ancestor's auto state;
- own (the script declares its own): 8 persistent references; expected: its own auto state;
- none (no auto state in the chain, and no GotoState call at all): 8 quests that start with the game; expected: the
  empty state name.

Procedure: at the save's place, reads only, no load: ScriptState of each row's form and script (the harness stops the
run at once when the first does not answer), Running of each quest.

Decision rule:

- A row is judged when ScriptState found the script on the form (`sstate 1`). It agrees when the state read equals the
  expected one, case ignored.
- **supports**: every judged row agrees, with at least 8 inherited rows and 8 controls (own and none) judged.
  **contradicts**: any judged row disagrees (its role and whether it read the empty name or another). **open**:
  otherwise.
- Reported, never judged: Running of each quest, rows not judged and why.

What each outcome means: on Linux `observed`; native Windows decides with these rows. Stays open in any case: scripts
attached to aliases, instances made during the run, states a script changes by a GotoState the chain's other events or
other scripts call before the read (the chosen chains call it only on activation, death or a counter's increment).

Expected time: one launch of about 10 minutes on Windows (66 probe calls, 11 console batches at 8 s, the
300 s launch).

## Part M: the rotation after a script's MoveTo (version 1, design versions 4 and 5)

Superseded by part M's second version below (design version 6); kept as it was fixed before explore-30.

Rules, as the engine's timeline uses them (the run's reading gives a moved reference's place, not its rotation):

- `timeline_move_stored_rotation_v1`: a reference that is not an actor, moved by the run, keeps its stored rotation.
- `timeline_actor_stored_rotation_v1`: an actor moved by the run keeps its facing.
- `timeline_actor_target_rotation_v1`: an actor moved by the run faces as the placed reference at its new place (the
  move's target) does.

`ObjectReference.MoveTo` takes an argument asking for the target's rotation (true unless the script passes false);
CF20's part K saw one reference on Linux take the target's rotation with it and keep its own without. The rules do not
name the argument, so each is judged over both values and reported by value.

Points, chosen by our own reader of the first master, the moved references none named by an earlier input:

- References: one interior cell with no placed actor; 16 unscripted references (no script on the reference or its
  base, no enable parent, no link, no scale, not initially disabled; kinds 2 ACTI, 3 CONT, 2 FURN, 3 MISC, 2 MSTT, 4 STAT), each with its own target, a placed
  reference of the same cell whose stored rotation differs from the moved one's by 20 degrees or more on an axis; all
  distinct. Alternately with the target's rotation asked (match 1) and without (match 0): 8 and 8.
- Actors: part E's 9 placed actors (not new points: EX1 chose them for another question), each in its cell, with two
  targets, the nearest placed unscripted references whose stored Z rotation differs from the actor's by 20 degrees or
  more and from each other's.

Procedure: the references' cell loaded (120 s and the plugin's snapshot), the player's pose (the harness stops the run
at once when it does not answer), Angle of each moved reference and each target, then each MoveRef in the input's
order, 8 s after each. Per actor: its cell loaded, the player's pose, Angle of the actor and its two targets, MoveRef
onto the first target with match 0, then onto the second with match 1, 8 s after each. MoveRef writes the moved
reference's pose right before the move, right after it, and one second of game time later.

Decision rules (tolerance 0.5 degrees on rotations, 2 units on positions):

- A move is judged when MoveRef answered for its reference and the player's pose after the cell's load names that
  cell. It kept its rotation when its rotation right after equals the one right before (every axis for a reference, the
  Z axis for an actor); it took the target's when equal to the target's as read in the run (as stored when that read did
  not answer).
- `timeline_move_stored_rotation_v1` (references) and `timeline_actor_stored_rotation_v1` (actors): **supports** when
  every judged move kept its rotation, with at least 6 judged for each match value; **contradicts** when one did not;
  **open** otherwise.
- `timeline_actor_target_rotation_v1`: the same with took.
- Each rule's outcome is also given for each match value alone (supports with at least 6 judged moves of that value).
- Reported, never judged: whether the moved reference stood on the target's position, whether its rotation one second
  later still equals the one right after, the target's rotation as read against its record, the summary counts.

What each outcome means: on Linux `observed`; native Windows decides with these points. An outcome split by the match
value means a rule needs the call's argument, which the timeline's reading does not record; the registry decides how
to use it. Stays open in any case: SetPosition and SetAngle, moves to another space, actors walking by a package,
references with physics after the second read.

Expected time: one launch of about 43 minutes on Windows (105 probe calls, 10 loads at 120 s, 72 console
batches at 8 s, the 300 s launch).

## Parts T and W: the Windows launches (design version 5)

Design version 5 adds two parts for native Windows and changes nothing in parts E, L, S and M, their rows or their
rules. The input gains one section, `ew` (part W's rows); its other sections are version 4's, unchanged.

### Part T: parts L and S in one launch

Part L's procedure, then part S's, in one launch from the level-1 test save: the same rows, reads, changes and order
as each part alone. Each rule is decided by its own part's decision rule above, on that part's reads in this run. The
reads of part S come after part L's last cell load, so part S's forms are read with the player in that cell, not at
the save's place as on Linux; the decision rule is part S's, and the place is reported.

Expected time: one launch of about 25 minutes on Windows (121 probe calls, 4 loads at 120 s, 38 console batches at
8 s, the 300 s launch).

### Part W: effect_start_effects_v1 at eleven cells

Rule and decision rule: part E's, unchanged (at least 8 expected rows and 8 controls judged for `supports`).

Rows, written before any run of them, by part E's criteria (EX1's design 17: the holder untemplated, unscripted,
enabled, no enable parent; an expected row's effect has no condition on the spell entry nor on the magic effect; one
control per holder, an effect none of its start spells lists):

- the two player controls at the save's place, part E's;
- seven cells, part E's first seven with their 14 rows unchanged and in the same order: the cells whose holder Linux
  (explore-27) judged, one of them the row that disagreed there;
- four more cells with qualifying holders, three with one holder each and one with five (7 expected rows): 10
  expected rows and 8 controls.

In all 34 rows: 17 expected 1 and 17 controls (2 on the player). Part E's two other cells are left out: on Linux the
holder of one read dead, and during the load of the other the game reloaded the save, which stopped the run.

Procedure: part E's, with two changes. The player's health base is set to 100,000 (part E's 5,000 did not keep the
player alive through the ninth load on Linux) and restored before each load. The player's health is read
(`Values`: current value, base value, percentage) once after it is raised and again after each cell's rows. The
harness stops the run when the game loads a save it did not ask for, and no read after that point is sent; rows not
read are not judged.

Reported, never judged: the player's health after each cell and its lowest value, each row's LOADED, rows not judged
and why.

What each outcome means: on native Windows, `supports` confirms the rule at these points and `contradicts` refutes it
as written, the disagreeing rows by role; on Linux an outcome is `observed`. Stays open as for part E.

Expected time: one launch of about 38 minutes on Windows (59 probe calls, 11 loads at 120 s, 51 console batches at
8 s, the 300 s launch).

## Part M, version 2 (design version 6)

Design version 6 changes part M only; parts E, L, S, T and W, their rows and rules are version 5's. The input's
section `m` is replaced as below; its other sections are version 5's, unchanged.

What version 1 saw (explore-30, Linux under Proton, design version 4; the run was lost at its last cell, where the game
reloaded the save as it did in part E's run): without the target's rotation asked (match 0) every judged move kept its
rotation (8 of 8 references, 8 of 8 actors); with it asked (match 1) 6 of 8 references and 7 of 7 actors took the
target's. Five references, two of them at match 1, did not move at all: their position right after the call and one
second later equals the one before (3 statics with a model, 2 furniture). Every container, moveable static, misc item
and activator moved, and the one static that moved has a marker base.

Rule decided by version 2, new and pending: `timeline_move_match_rotation_v1`. A placed reference or an actor that a
script's MoveTo moves (zero offsets) stands, right after the move, with the rotation of the move's target when the call
asks to match it (match 1), and keeps the rotation it had before the move when the call passes false (match 0); a
reference other than an actor on all three axes, an actor about the vertical axis.

Points:

- References: version 1's cell. Version 1's 11 references that moved, with their targets and match values unchanged,
  and 9 new references of the same cell, none named by an earlier input, of the kinds that moved (container,
  moveable static, misc item), chosen by version 1's criteria (no script on the reference or its base, no enable
  parent, no link, no scale, not initially disabled), each with its own target (another plain reference of the cell,
  its stored rotation 20 degrees or more from the moved one's on an axis), all distinct. 20 references, 10 for each
  match value. Version 1's five references that did not move are left out.
- Actors: version 1's, but the one in the cell where the game reloaded the save in parts E and M on Linux: 8 actors,
  each moved without the target's rotation onto one target, then with it onto another.

Procedure: version 1's, with these changes. The player's health base is set to 100,000 and restored at the start and
before each actor cell's load, as part W does; the player's health (`Values`) is read once after it is raised and
again after each actor cell's moves.

Decision rules (tolerances as version 1's: 0.5 degrees, 2 units):

- A move is judged when MoveRef answered for its reference, the player's pose after the cell's load names that cell,
  and the reference stands within 2 units of the target's position (the run's read of the target, else as stored)
  right after the call on every axis. A move that is not there is not judged and is reported with how far it moved,
  how far it stood from the target right after and one second later, and one of: not moved by the call (the same
  position right after and one second later), not moved right after but moved later, moved but not onto the target.
- A judged move agrees with `timeline_move_match_rotation_v1` when it took the target's rotation at match 1, or kept
  its own at match 0 (kept and took as in version 1).
- `timeline_move_match_rotation_v1`: **supports** when every judged move agrees, with at least 6 judged moves in each
  of the four groups (references at match 0, references at match 1, actors at match 0, actors at match 1);
  **contradicts** when one judged move disagrees (its role reported); **open** otherwise.
- Version 1's three rules (`timeline_move_stored_rotation_v1`, `timeline_actor_stored_rotation_v1`,
  `timeline_actor_target_rotation_v1`) are decided on the same judged moves by version 1's rules, with their outcomes
  by match value, so that native Windows judges them with these points.
- Reported, never judged: the moves not at the target and why, whether the rotation one second later still equals the
  one right after, the player's health after each actor cell and its lowest value, the summary counts.

What each outcome means: on Linux `observed`; native Windows decides with these points. Stays open in any case:
MoveTo with offsets, moves to another space, the references MoveTo did not move (statics with a model, furniture),
SetPosition and SetAngle, actors walking by a package, references with physics after the second read.

Expected time: one launch of about 45 minutes (120 probe calls, 9 loads at 120 s, 89 console batches at 8 s, the 300 s
launch).

## Part M at interior cells (design version 7)

Design version 7 changes part M's points only: version 2's rule, procedure, decision rules and tolerances above stand
unchanged, and so do parts E, L, S, T and W. Version 6's input stays as it was but for one actor.

Why: three Linux runs (part E at nine cells, part M version 1, part M version 2) lost the game to a save load, each in
the first exterior cells it loaded, never in an interior, and in three different cells. The plugin's snapshots show
why: the player's rads, 0 at every earlier load, stood at about 870 to 920 about two minutes after the arrival in an
exterior cell, with the health that rads leave at the same fraction of its base whatever the base (100,000 in part M
version 2's run), and the game loaded the save within the next minutes. Rads, not damage, took the player there.

Points: version 2's references and cell, unchanged. Actors: version 2's eight, but the one whose cell is an exterior
(the last loaded) is replaced by a placed actor of an interior cell not named by part M before, one of part W's
holders, with its two targets chosen by version 1's criteria (the nearest plain references of its cell whose stored
rotation about the vertical axis differs from the actor's by 20 degrees or more, and from each other's); it is still
the last loaded. Every cell of the part is an interior.

What this changes for the decision: nothing in the rules. It only removes the exposure that ended the earlier runs
before their last moves.

Expected time: as version 2's, one launch of about 45 minutes.

