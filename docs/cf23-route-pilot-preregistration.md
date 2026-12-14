# CF23 part R: the route pilot

Fixed before the run. Part R is reported and never judged. It reads which way of raising the player's rads the
consumed item lowers, and through which use. Part A judged nothing because its control failed: the item, consumed,
did not lower rads that the console's `modav` had raised (docs/cf23.md, "Result (version 1)"). In EF1's part A the same
item lowered rads that another item's entry had raised. A new CF23 batch on Windows follows only once a route works
here.

## Cells

Design version 2 (`tools/cf23_design.py`, part R; part A's steps and design digest are version 1's, unchanged).
Part R's design SHA-256 (`design_digest("R")`): `ff75c21e434adfa035a864e3207bdc907cdbd49bc0ff9dcc9101b2827f8a6480`.

The private input `build/experiments/cf23r.json` is CF23's input plus the item's magic effect and two
rads-raising items, given by role. Its SHA-256 is pinned in the design (`R_INPUTS_SHA256`) and listed under "Input".

From the level-1 save, never saved: the hit counter is attached, the player's items are removed and health is set
to 10000. Then eight cells, each starting from whatever the cell before it left:

| Raise | What raises the rads | Cleared by |
| --- | --- | --- |
| R4 | 21 doses of the large raiser by the probe (20 a dose, at once: 420) | two doses of the item by the probe |
| R3 | 3 doses of the small raiser by the probe (12 a dose, at once: 36; EF1's raise) | one dose of the item |
| R2 | the console's `damageav` of minus 500 | `damageav` of 500 |
| R1 | the console's `modav` of 500 (part A's route) | `modav` of minus 500 |

Each raise is followed in turn by both uses:

- U1: the probe's use, AddItem then EquipItem (EfAct 1, EF1's use), tracked for 10 s.
- U2: the console's `additem` of one, then `equipitem`. These run in a batch of their own while a track runs. The
  track starts with the raise, and the console's batch comes after the raise's lead (2 s after a console raise, 7 s
  after the doses). The track runs for the lead, plus 8 s for the batch, plus 12 s.

Every track reads the rads and health. The item's magic effect is the track's extra form, so whether the effect is
on (HasMagicEffect) is read on every line. A line is written at every change and at least every half second.

## Reported (analysis-cf23.json, route_pilot)

For each cell:

- the rads at the track's start, the highest value and its time, the lowest value after it and its time, and the
  last value;
- the fall (highest minus lowest);
- the rate of the fall while the effect reads on, up to the lowest value;
- the effect's first and last reads on;
- whether the item was used: the probe's count line for U1, or the item's count at the track's end for U2;
- the raise's doses asked and consumed;
- the clearing's last value.

A cell counts as "lowered" when its fall is above 1 while the effect read on. The words describe the reads; no rule's
status changes on them.

The questions for the next batch:

- Does a raise the item lowers exist?
- Does the item then remove at its rate (60 a second for 5 s, a total of 300) when more is left than it removes
  (R4)?
- Does the console's use apply the item as the probe's does?

## Time

- 88 probe calls in 31 batches.
- 339 s of waits.
- Under Proton, TP3 measured 7.6 s a batch and 65 s from launch to the first batch, so about 11 minutes in all.
- The kit's timeout uses CF26's formula: 12 s a batch plus 300 s, times 1.2.

## Input

`build/experiments/cf23r.json` SHA-256: `b7a00b739531b6c2ace380092102947a904ddfcde0d44c21fe66a2981dc66d5f`.
