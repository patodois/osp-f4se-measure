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

## Result (one run, 2026-12-13 UTC)

[results/cf3-windows-2026-12-13.json](../results/cf3-windows-2026-12-13.json); harness and analysis at `6f22960`,
the pre-registration's SHA-256 checked at launch. The run ended well (exit 0), the files and the INIs were restored,
Caps Lock was off before and after.

- **Judged, all confirmed.** Walk: 4 of 4 key sets, 92.31 to 92.76 (pooled 92.49, -0.07 %). Run: 4 of 4, 370.93 to
  374.46 (pooled 372.06, -0.25 %). Every segment accepted (88 of 88), no residual beyond M1's rule. Eye height
  120.4858 to 120.4859 in 5 of 5 rest dumps; near 15 and far 12000 in all.
- **Drop (observed).** 25 of 27 samples in the air, 23 kept: g 1248.6 (standard error 94.7) under the
  pre-registered model (a fall from rest starting 0.086 s after the closing console key). The engine's placeholder
  686.6 is 5.9 standard errors away; M1 version 1's 1122.6 is 1.3 away and is not told apart. Two checks after the
  run, reported only: with a starting velocity allowed the same samples give 1409 (standard error 523), so the
  number rests on the start from rest; and a simulation at the run's own sample times (2,000 runs, frames of 33 ms,
  the observed rms of 3.8 units before the second pass) gives a fitted value 1 to 7 % below a true one between
  1,122 and 1,300, so if anything the estimate is low. What the data supports: a downward acceleration of the
  player of about 1,250 units/s^2, within about 2 standard errors of 1,060 to 1,440, and well above 686.6. What it
  does not: a choice between 1122.6 and 1250, or any value without the start-from-rest assumption.
- **Jump (observed).** 17 of 18 samples in the air, highest 82.3 units. The free quadratic gives 860 (standard error
  176) with rms 8.9 and one sample 30.7 units off (the same tau as one at 82.3): it fails M1's own 5-unit rule, so
  the jump gives no gravity. The analysis's "identified" for the jump counts samples and delays only, and its
  "consistent with the drop" (within 3 combined standard errors) compares a fit that fails M1's rule; neither is
  read as a measurement. The early samples sit above a ballistic arc with the drop's g (by up to 10 units at 0.12
  s): the rise is not a free flight from the key. Apex about 82 units, below the game setting of 90.
- **Diagonal (observed).** W and D together: 377.9 run (1.013 times the run word) and 92.49 walk (0.999): the
  same speed as one key, not sqrt 2 times; displacement 44 to 45 degrees from the heading.
- **Start of a hold (observed).** 0.25 and 0.5 s holds lie on the lines of the 1 to 3.5 s holds (run -1 to -2 units,
  walk 0 to 1): the run's start loss (intercept about -36 units, 0.1 s) is complete within 0.25 s.
- **Sneak (observed).** Run key 203.0 (standard error 2.3) and walk 89.1 (0.8): the sneaking movement-type words
  205 and 90 fit within 3 %, the walk's 92.55 does not; the camera stood 80.49 above the root while crouched (40.0
  lower).
- **Quick console close.** All 27 drops closed the console without the pause and reopened it: no stray keys, every
  dump in place. The world time from key to key was the 0.15 s key hold, the pause, and 0.056 to 0.086 s of the
  harness's own work before the opening key (the control file, the window check), longer than the design's
  estimate; two samples of the longest pause had landed.
