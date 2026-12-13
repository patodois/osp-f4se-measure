# CF21 pre-registration (design version 1: part E)

Fixed before any run, with the design (`tools/cf21_design.py`, design version 1, design digest `a34e4ab007dec82d5d83442a02506ae0fdd5f357e5f8450ca8bbbd82a4710b70`), the analysis
(`tools/analyze_cf21.py`) and the private input (`build/experiments/cf21.json`, SHA-256 `41394eae4162744f4a63d1c651d128834e328a80438b2c95b74cf2d98e018443`). Original code is MIT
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
