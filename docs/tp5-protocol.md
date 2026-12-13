# TP on the walk gym (session tp-5)

Fixed before the run sheet existed, with the design (`tools/tw_design.py`, digest
`9f3f74532e88f8b8ea3096f3ce0cda99c61cafd4a7b19ae93c655c5f69b2e9db`) and the analysis (`tools/analyze_tw.py`, called
by `tools/analyze_tp.py` for part W). The test plugin is our walk gym (plugin SHA-256
`38ffb7e4756af42eb68c150d1201b35b1e568f2e165df33bc1bc4323c88d6660`, case file SHA-256
`eedb079cf71a10893332e41ee360a8e6691bd6675a19c8e29f492f2961af1e8d`, writer commit `e0986db`): one interior cell
and 107 references, every solid the same tile of the base master (a closed box 256 x 256 x 32, top face at the
reference's height), placed flat, raised, lowered, turned into ramps of 30 to 60 degrees, raised into slabs with
bottoms at 110 to 140, or stood on edge as walls and boxes; and one small door. The builder's drop table (our walk
model's rest point for each placement, SHA-256 `44aebb875b1ce087e4cf403fdaf8a4c4b9e22f0dcd5f98413273bdf8517e646c`)
lies beside the plugin under `build/`. Loaded in the test profile ([test-profile.md](test-profile.md)), alone, from a
copy of the level-1 test save, never saved, on native Windows. First measurements only: readings, never verdicts,
at best `observed`, labelled `profile: test`.

## Method: placements, no movement key

Each placement is three console lines, `player.setpos` x, y and z (the world does not run while the console is
open), then the probe's `Settle` in the same batch: it reads the player's position at once, then the height after
0.25, 0.5, 1, 1.5, 2, 3 and 4 s of game time (the script engine's wait counts no menu time, so these start when the
console closes), and x and y at the end. A placement is `placed` when the first read is within 1.0 of where it was
put, `settled` when the reads at 3 and 4 s differ by less than 0.5. The harness waits 6.5 s after each batch.

## Run W (one run, about 21 minutes of steps after the load)

1. The cell check (revision 3 of [tp4-protocol.md](tp4-protocol.md), on this cell): our plugin last at its index;
   the cell and the 107 references resolve with their kinds; each reference's form, base, cell and position (within
   0.5), and its disabled flag as written (the box written initially disabled reads 1, every other 0); the player
   at the entry point in x and y (within 0.5), each of two reads 2 s apart within 2.0 of the floor's top (z 0) and
   within 1.0 of each other. A definite mismatch stops the run; a run whose check did not pass makes every reading
   `void`.
2. The table's placements (55): the entry; the seven step tops; five points on each of the six ramps; on and
   under each of the seven slabs; the two dips and the curb. Started where the table starts them, except on the
   ramps and on the slabs, which start 40 above the higher of the surface under the point and the model's rest
   height (no long falls; the model's start is kept in the reading). The rows before the steps and in front of the
   wall and the door are tp-6's starting points.
3. Beside the face wall's north face, 44 above its top: at offsets -16 (over the top), 4, 12, 20, 28, 36 and 44.
4. Over the door's line, at 300, at x offsets -64, -32, 0, 32 and 64 from its origin.
5. The boxes, 44 above their tops: the one written initially disabled; the enabled one; the enabled one after
   the probe's `Toggle` disables it at run time; the same after `Toggle` enables it again (each `Toggle` with a
   reference read after it).
6. Five placements again (the entry, the 32 step, the 45 degree ramp's middle, under the 120 slab, the curb).

## Readings (`tools/analyze_tw.py`)

- Every placement: the rest point, how far it moved in x and y, whether it settled, and, for the table's rows, the
  difference from our walk model's rest point (agrees within 2.0 in height and 4.0 in x and y; reported, not
  judged).
- Ramps: per angle, `holds` (every point rests within 4.0 of where it was placed in x and y) or `slides`; the
  steepest holding angle and the gentlest sliding one.
- The wall: each placement `straight` (to the floor, x and y within 0.5), `pushed` (to the floor, moved),
  `on_top` (within 2.0 of the top) or `other`; the capsule's radius lies above the largest positive offset pushed or
  on top and at most the smallest straight one (`consistent` when the two do not cross); each pushed placement's
  distance from the face at rest.
- The door: `blocks` when any placement over its line is not straight, else `nothing_on_the_line`.
- The boxes: `collision` (on top or pushed) or none (straight), for each of the four placements; the two
  `Toggle` lines (disabled before and after) and the reference read after each.
- The repeats: the change in rest height and in x and y from the first placement.

## Not here (tp-6)

Step climbing, walking up a ramp, the stop position at the face, at the edge and at the door, and walking through
the boxes need key holds: CF3 and CF5's movement harness (native key holds of the forward key between node dumps,
headings set by the console). The runtime disable here is the script engine's `Disable`, not the console's
`disable` on a picked reference: that would need `prid` and `disable` on the harness's closed console list.
