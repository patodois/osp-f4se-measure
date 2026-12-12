# CF3 pre-registration: confirmation batch 3, the player's movement

Fixed on 2026-12-12, before the run sheet existed and before any CF3 run. This file's SHA-256 is pinned in
`tools/cf3_design.py` (`PREREGISTRATION_SHA256`); the harness refuses to prepare a CF3 plan when the file differs,
and the run sheet names the same hash. The design is [cf3.md](cf3.md).

- Design: `cf3_design.VERSION` 1, no private input, `cf3_design.design_digest()` =
  `2dc37e95bafed6b9f4413ee8b34a65b89376e2a6fcc621ae04764e3069cfc438`.
- Engine predictions: osp-fo4 commit `ebb70c1` (branch `confirm-3`), test
  `confirm_batch_3_directions_diagonal_eye_and_drop_fixed_before_the_run` (`crates/fo4-walk/src/tests.rs`), passing:
  with the speeds and eye height below set by the caller, the engine's controller moves at the gait's speed in the
  four key directions and with the forward and right keys together, and drops from rest with its placeholder
  gravity. The engine computes no other prediction of this batch (it reads no movement-type record and has no jump).
- Game: 1.10.163.0, first master only, F4SE 0.6.23, native Windows, the level-1 test save M1 used, never saved; the
  plugin build M1 ran (`30a15d92...b76a93`).

## What M1 establishes, and what it does not

M1 ran twice on 2026-12-05 from the same save at the same place (design 1, then design 2). Positions are the
player's third-person root in node dumps taken with the console open; times are the harness's clock from the last
key down to the first key up of a hold. Read critically:

- **Walk (W after one Caps Lock tap, design 2 only).** 16 of 16 segments, 0.75 to 3.0 s, slope 92.555 units/s
  (standard error 0.194), intercept -2.0 units, largest residual 1.34 units (residual standard deviation 0.65 units,
  about 7 ms of hold). One run, one place, four headings. "Walk" is the slower key set; the binding was not read.
- **Run (W alone).** Design 2: 12 segments of 1.5 to 3.0 s, slope 373.740 (standard error 1.983), intercept -38.3
  units, largest residual 7.0 (about 11 ms); its 0.75 s pairs were rejected as blocked. Design 1's accepted 0.75 s
  segments (W alone, and left Shift with W) lie at 234.9 to 242.4 units, on design 2's line (242.0). IT1 part B read
  the same key set at the same place below the carry weight: 373.7 and 370.9.
- **Left Shift** with W moved as W alone (design 1): no faster gait was seen; sprinting was not read.
- **Eye height.** The first-person camera stood 120.48594 units above the third-person root, horizontal offset 0, in
  all four camera dumps (start and end of both runs, all at rest); the root's height there was -0.00003 and 0.13, so
  the root is read as the feet. Field of view 80 and 80, frustum near 15 and far 12,000 in all four.
- **Gravity: not established.** Design 1's quadratic fit gave 1122.6 units/s^2 (standard error about 207) and passed
  its 5-unit rms rule by 0.04; design 2's failed (rms 17.6, fit 460). The time of a jump sample runs from the jump
  key to the console key, and the frame at which the console stops the world varies: one design-2 sample sits 60
  units below its neighbours (about 0.15 s late). The highest samples were 82.2 and 82.4 units above the floor.
- **Error sources and what was fixed.** Frame quantisation at both ends of a hold (shows as residual scatter);
  acceleration at the start and the stop (in the intercept, not the slope: the run loses about 0.1 s against the
  walk's 0.02 s); hold length is the harness's measured time (one hold of 0.75 s asked lasted 1.49 s and is used as
  held); level floor (|dz| at most 0.85 over every segment); the root, not the camera, gives positions; the game's
  time scale does not enter (real time); not encumbered, no weapon equipped (the ready snapshot), not sneaking, no
  perk added, the save's own character (level 1, attributes at 1).

So M1 supports two ground speeds with their standard errors, at one place and with forward keys only, and a camera
height and frustum at rest; it does not establish gravity or the jump, nor any other direction or gait.

## The rule written after M1, and why these points are new

After M1, the first master was searched for its numbers: it holds a movement-type record for the player's default
movement whose 112-byte speed field reads (our reading: four directions, left, right, forward, back, each standing,
walk, run, sprint, then rotation words; standing words 0 and a sprint word only forward support it) walk 92.55000305
and run 372.98001099 in all four directions, sprint 500 forward. M1's walk is 0.03 standard errors from it, its run
0.38. No record in the master refers to this record (the link to the player is outside the records), so the rule is
a reading after the data and CF3 is its confirmation. Points M1 never read: the back, left and right keys; hold
times 1.0, 1.6, 2.2, 2.8 s (run) and 1.25, 2.0, 2.75, 3.5 s (walk), none of them M1's 0.75, 1.5, 2.25 or 3.0; pairs
away along bearings 180 and 270 for the back, left and right keys; the camera at five headings M1 did not use, at
other spots of the floor, after jumps, drops and both gaits' segments.

## Rule 1: `walk_speed_walk_movt_m1_v1`, and Rule 2: `walk_speed_run_movt_m1_v1`

Proposed: "On level ground, unencumbered, weapon not drawn, not sneaking, the player moves at the walk (Caps Lock
toggled once) or run (default) word of the player's default movement-type record, the same for the forward, back,
left and right keys: 92.55 and 372.98 units per second."

| Gait | Keys | Hold times (s) | Predicted slope | Per key set | Pooled |
|---|---|---|---|---|---|
| walk | W, S, A, D (each its own key set) | 1.25, 2.0, 2.75, 3.5, out and back | 92.550 | within 3 % | within 1.25 % |
| run | W, S, A, D | 1.0, 1.6, 2.2, 2.8, out and back | 372.980 | within 3 % | within 1.25 % |

A key set's slope is M1's: distance = v x held + c over its accepted segments, accepted by M1's rules unchanged
(each segment |dz| at most 16 units; out and back distances within 5 % of the larger plus 10 units; displacements at
least 170 degrees apart); judged when at least two pairs over two hold times are accepted and every residual is at
most the larger of 3 % of the distance and 10 units. The pooled slope is one slope over the gait's judged key sets,
each with its own intercept.

Refuted: a judged key set outside 3 %, or the pooled slope outside 1.25 %. Confirmed: none, and at least 3 of the 4
key sets judged. Otherwise inconclusive. The walk is inconclusive, never refuted, when the walk block's pooled slope
is at least half the run prediction (186.49): the Caps Lock tap did not take, and the block ran. Reported, not
judged: each key set's intercept and the bearing of its displacement against the heading (expected 0, 180, 270 and
90 degrees for W, S, A, D).

Tolerance. A hold's effective length differs from the harness's by the frame phase at the key down and at the key up
(each uniform within one frame), so a segment's distance error is v times the difference of two uniforms; at a frame
of 33 ms its standard deviation is 13.5 ms (M1's residuals give 7 and 11 ms). With 8 segments at the hold times
above, a key set's slope standard error is v x 0.0135 / sqrt(Sxx): 0.57 % (walk) and 0.71 % (run); the pooled one
half of that. 3 % is 5.3 and 4.2 standard errors per key set, 1.25 % is 4.4 and 3.5 pooled. The simulation
`cf3_design.speed_tolerance_simulation` (3,000 runs, seed 1, a hitch of up to 0.15 s at 1 % of the holds in the
hitch rows) gives the share of runs a true speed equal to the prediction would refute, and the share left
inconclusive:

| Frame | Hitches | Walk refuted / inconclusive | Run refuted / inconclusive |
|---|---|---|---|
| 17 ms | none | 0 / 0 | 0 / 0 |
| 17 ms | 1 % | 0.005 / 0 | 0.009 / 0.007 |
| 33 ms | none | 0 / 0 | 0.0003 / 0.0003 |
| 33 ms | 1 % | 0.012 / 0.0003 | 0.012 / 0.017 |
| 50 ms | none | 0.004 / 0 | 0.036 / 0.154 |
| 50 ms | 1 % | 0.024 / 0.0003 | 0.046 / 0.202 |

At 33 ms with hitches, a true speed 2 % off (either way) is refuted in 96 to 99 % of runs, one 1 % off in about a
quarter. The engine's placeholders (100 and 350) are 8 % and 6 % off. What it cannot separate: another record's run
word 0.8 % away (370) lies within the pooled tolerance.

## Rule 3: `walk_eye_height_m1_v1`, and Rule 4: `camera_frustum_near_far_m1_v1`

Proposed: "At rest, in first person, standing, the game camera sits 120.486 units above the player's third-person
root (the feet) with no horizontal offset, and its frustum's near and far words are 15 and 12,000."

Judged dumps: `rest_start`, `rest_a`, `rest_b`, `rest_c`, `rest_d` (camera dumps after 3 s still at headings 45,
135, 225, 315 and 20: at the save's spot, after the run block, after the walk block, after the jumps and after the
drops). Prediction for each: offset z = 120.48594 within 0.05, horizontal offset within 0.05; near 15 within 0.001,
far 12,000 within 0.5. A dump is judged when its camera read is complete. Refuted: any judged dump outside.
Confirmed: none, and at least 4 of the 5 judged. Otherwise inconclusive. Tolerance: M1's four dumps agree within
3e-6; 0.05 leaves room for float noise at another place and nothing else. Reported, not judged: `sneak_rest` (after
a left Ctrl tap) and `rest_end` (after the second).

## Measured, not judged (analysis fixed here; an outcome is at best `observed`)

- **Drop from rest.** 27 samples: `player.setpos z 80` with the console open; the console closed at once (its key
  held 0.15 s, no pause after it) and opened again after 0.06, 0.08, ..., 0.22 s (three times each; 0.06 s at least
  between the key's release and its next press, so the game sees both); a node dump. tau is the harness's time from
  the closing console key down to the opening one down (about 0.21 to 0.37 s); fall = 80 - z; a sample counts when
  the root is more than 2 units above `rest_c`'s floor and has fallen more than 0.5. Fit sqrt(2 x fall) = sqrt(g) x
  (tau - tau0), least squares; then one pass sets aside samples whose z residual exceeds 4 times the median absolute
  residual and 3 units, and the fit is repeated. Identified when at least 10 samples over 5 delays remain and the
  rms z residual is at most 3 units. Simulated spread of the fitted value (`cf3_design.drop_spread_simulation`, 2,000
  runs, seed 1, a constant start delay of 0.02 s, 1 % of samples up to 0.15 s late): at 17 ms frames 7 to 8 % (one
  standard deviation), at 33 ms 11 to 13 %; bias under 2 % up to 1,122.6, about -9 % at 1,400 and 33 ms (samples
  near the floor drop out). Candidates written now: 686.6 (the engine's placeholder) and 1122.6 (M1 design 1); the
  analysis names those within 2 standard errors of the fit (at least 1 %) and the nearest. The two candidates lie
  63 % apart, several spreads.
- **Jump.** 18 samples, M1's method (jump key held 0.1 s after 2 s still, the console key 0, 0.07, ..., 0.56 s after
  it came up, twice each; tau from the jump key down to the console key down, about 0.13 to 0.70 s; height over
  `rest_b`'s floor; a sample counts above 2 units). M1's free quadratic (gravity -2c, apex); and, when the drop is
  identified, height + g_drop/2 x tau^2 = alpha + beta x tau, apex alpha + beta^2/(2 g_drop). "Consistent with the
  drop" when the free fit's gravity is within 3 combined standard errors of the drop's. Apex candidates: the game
  setting for the jump height (90) and M1 design 1's 79.5 (within 5 %).
- **Start of a hold.** The forward key at 0.25 and 0.5 s, out and back, per gait: each segment's residual from its
  gait's forward line (Rule 1 or 2's W key set).
- **Diagonal.** W and D together at 1.5 and 2.5 s, out and back, per gait: the slope over the time, against the
  candidates "normalised" (the gait's predicted speed) and "added" (sqrt 2 times), within 3 %, and the nearest. The
  engine predicts "normalised".
- **Sneaking.** After one left Ctrl tap: the forward key at 1.5 and 2.5 s, out and back, in the default state and
  after a Caps Lock tap; candidates within 3 %: a sneaking movement-type record's words (run 205, walk 90), the
  player's sneak-melee record's (30, 20), and no change (372.98, 92.55), and the nearest. The sneaking walk word
  (90) and the walk (92.55) lie 2.8 % apart and a sneaking slope over four segments has a standard error of about
  1.4 %: both may fit, and then the nearest only leans. The camera's height in `sneak_rest` is reported.

## After the run

A refuted rule is not corrected by this batch: a speed or height written from CF3's data is a new `observed` rule
needing its own confirmation, as is anything measured above.

A run that stops (the harness exits non-zero): the judged blocks come first, so a run whose `rest_b` camera dump
exists is judged on the dumps it has, by the rules above unchanged (the camera rules need 4 of their 5 dumps); a run
that stops before `rest_b` is not judged ("not judged" in every verdict) and its numbers are reported only. A death
or a reload stops the harness at once (a load capture it did not ask for); nothing after it is read.

Nothing of CF3 enters the engine's constants without the owner's word.
