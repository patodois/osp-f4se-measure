# CF3: confirmation batch 3, the player's movement

Original code is MIT OR Apache-2.0. Status: design, fixed before the first run together with its predictions and
decision rules in [cf3-preregistration.md](cf3-preregistration.md). That file's SHA-256 is pinned in
`tools/cf3_design.py` (`PREREGISTRATION_SHA256`) and the harness refuses to prepare a CF3 plan when it differs. Runs
on native Windows only (key holds). No private input: the design names no record.

## Why

M1 ([m1.md](m1.md); `results/m1-windows-2026-12-05-v1.json` and `-v2.json`) read the player's ground speed with
two key sets, a standing jump and the camera at rest, from one save at one place. It backs no rule of the engine's
registry: the engine's walk rows are placeholders (walk 100, run 350, eye 120, gravity 686.6) and every number M1
gave was read once. CF3 sets what M1 supports as predictions fixed before the run, at points M1 never read, and
measures, with the analysis written first, what M1 could not settle.

## One run (about 28 minutes of steps after the load)

From the level-1 test save, never saved, with M1's mechanisms (`tools/cf3_design.py`, `steps`):

1. `rest_start`: turned to a new heading, 3 s still, a camera dump (schema 2).
2. The run block: the forward, back, left and right keys (W, S, A, D), each at four hold times M1 did not use
   (1.0, 1.6, 2.2, 2.8 s), out and back (away first along bearing 180 or 270, then back); then the forward key
   at 0.25 and 0.5 s, and W and D together at 1.5 and 2.5 s. M1's pauses (1.0 s before a hold, 1.5 s after); a
   node dump before every hold and one after the block.
3. `rest_a`; one Caps Lock tap; the walk block, the same with hold times 1.25, 2.0, 2.75 and 3.5 s; a second tap.
4. `rest_b` (also the ground of the jumps), then 18 standing jumps: 2 s still, the jump key held 0.1 s, the console
   opened 0 to 0.56 s after the key came up (nine pauses M1 did not use, twice), a node dump in the air.
5. `rest_c` (also the floor of the drops), then 27 drops: `player.setpos z 80` with the console open, the console
   closed at once (no pause after its key) and opened again 0.06 to 0.22 s later (nine pauses, three times), a node dump
   in the air, 2 s to land.
6. `rest_d`; one left Ctrl tap; 3 s; a camera dump (`sneak_rest`); the forward key at 1.5 and 2.5 s, out and back,
   before and after a Caps Lock tap (and a tap back); a second left Ctrl tap; `rest_end`; the game quits.

The judged part (steps 1 to 3 and the camera dumps) comes first: a run that stops later keeps it.
Node dumps carry the player's third-person root (M1's position); camera dumps the camera's transform and frustum.
The harness reads Caps Lock before the launch and puts it back after the game is gone (M1 version 2).

## What is judged and what is measured

Judged (`tools/analyze_cf3.py`, verdicts `confirmed`, `refuted`, `inconclusive`), with the predictions and the
thresholds of the pre-registration: the walk and the run ground speed in four key directions, and the camera's
height over the feet and the frustum's near and far words at rest. Measured (never a verdict here; at best an
`observed` rule needing its own confirmation): the drop's acceleration from rest, the jump's arc and apex, the
start of a hold (0.25 and 0.5 s), the diagonal key pair and sneaking. The analysis writes `analysis-cf3.json`
into the run.

## What it cannot say

- Which key the game binds to what: the keys are the default physical keys; a binding is read from the speeds and
  bearings, never assumed.
- Sprinting: M1 version 1 held left Shift with W and moved as W alone; no other key is tried.
- Weapons drawn, encumbrance (IT1 read it), slopes, other surfaces, other characters: one save, its character, its
  place (the save's spot and the floor around it, up to about 1,030 units away).
- Whether the drop starts from rest: `setpos` is the only route; the fit's free start time absorbs a constant
  delay, not a velocity.
- The drops close the console without the harness's usual 0.6 s pause after the console key (`quick_close`, CF3
  only): the world runs from that key to the next console key, and nothing is typed in between.
