# TP on the cell check plugin version 2 (session tp-9)

Fixed before the run sheet existed, with the design (`tools/tc_design.py`, version 2, digest `47529c4f6550ebaeacb865c27df5a4acae1b469681aab192cad83403f53fd36f`) and the
analysis (`tools/analyze_tc.py`, called by `tools/analyze_tp.py` for part C). A diagnosis, as
[tp8-protocol.md](tp8-protocol.md), whose method this keeps. Loaded in the test profile
([test-profile.md](test-profile.md)), alone, from a copy of the level-1 test save, never saved, on native Windows.
First measurement only, labelled `profile: test`.

## Why

tp-5 held the player at rest in the walk gym; tp-8 held it in none of the cell check plugin's four cells (water
height refuted: B, at 0.0, did not rest), with every floor reference's 3D loaded and the cell interior and attached;
the player read between z -69 and -126. The walk gym and the cells that do not hold share the cell record; they
differ in their references: the floor's extent (9 x 9 tiles against 3 x 3), the entry point ((0, -256, 0), a tile's
centre, against (0, -160, 0)), the entry marker's place in the cell's reference order (after the tiles against
first), and the gym's other geometry.

## The plugin

The cell check plugin version 2 (plugin SHA-256 `ff0d401b3781ce8ec944d66ec5c95edd7f39b3e677065d357ac33a70a96bdca0`,
case file SHA-256 `357fd4ce34aca3dda4d6088e4ae1da04edabf5a127fc81ee95c6c4e802f5f587`; its generator is not in a
repository, so the writer field carries the first 12 digits of the generator's SHA-256, `11c88234a761`): 116
records, four cells with the walk gym's cell record, each varying one thing:

| Cell | Floor | Entry point | Entry marker in the order |
|---|---|---|---|
| F | the gym's 9 x 9, flat | (0, -256, 0) | after the tiles |
| G | 3 x 3 | (0, -256, 0) | after the tiles |
| H | 3 x 3 | (0, -160, 0) | after the tiles |
| I | 3 x 3 | (0, -256, 0) | first |

## Run C (one run, about 11 minutes of steps after the load)

Visits F, G, H, I, then I and F again. Each visit as in tp-8: `coc`, 15 s; the cell check in report mode; two traces
at the entry point, without a placement, of the probe's `Settle` and, side by side, three diagnostic reads at its
times:

- `WhereN`: the player's height, the form ID of the player's cell, and how many of the cell's floor references have
  their 3D loaded (a count: F has 81).
- `Inside` and `Attached`: whether the player's cell is an interior and attached. Both natives linked in tp-8 (no
  line of the script log named their scripts; every sample read 1).

The swim read is dropped: in tp-8 the game's script log reported the swim native missing on the actor script, so the
read was void. A diagnostic read is void when the script log names its script or its line is missing.

## Readings and decision rule

A visit rests, does not rest, or is void, by tp-8's rule (all 16 heights within 2.0 of z 0, each trace within 1.0;
void on a cell check mismatch, the player outside the cell it was sent to, or a missing line). A cell's outcome is
its visits' when they agree.

The cause is read from which cells do not rest, every cell's visits agreeing (the builder's single-cause reading):

| Reading | Cells that do not rest |
|---|---|
| `all_hold` | none |
| `other_geometry` (the gym's other geometry matters) | F, G, H and I |
| `floor_extent` | G, H and I |
| `entry_spot` | H only |
| `marker_order` | I only |

`observed` with the reading whose pattern is the one seen; `inconclusive` when a cell is void or its visits
disagree, or when the pattern is none of these (for example H and I both, with F and G holding: two causes).

## Prediction, stated before the run (the builder's)

All four hold at z 0 (`all_hold`). If so, tp-8's cell A (3 x 3, entry at (0, -160, 0), marker first) fails only on
the entry point and the marker's order together, which this run does not separate.
