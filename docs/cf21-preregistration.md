# CF21 pre-registration (design version 2: parts E and L)

Fixed before any run, with the design (`tools/cf21_design.py`, design version 2, design digest `33a180191401567fd259b391d038e420d2b26badac73f4eab5fa28cb9180bf32`), the analysis
(`tools/analyze_cf21.py`) and the private input (`build/experiments/cf21.json`, SHA-256 `310ee4d7a309c27636643f76c29927a2c7b888c40bb7ba6043186978171e18c9`). Original code is MIT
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
