# CF2: confirmation batch 2

Original code is MIT OR Apache-2.0. Status: design, fixed before the first run
together with its predictions and decision rules in
[cf2-preregistration.md](cf2-preregistration.md). That file's SHA-256 is pinned
in `tools/cf2_design.py` (`PREREGISTRATION_SHA256`) with the private input's
(`INPUTS_SHA256`), and the harness refuses to prepare a CF2 plan when either
file differs. Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from
a private input, `build/experiments/cf2.json`, never from this repository; it
names every record by a neutral role (`near_1`, `ref_1`, `w000`, `l000`,
`lvlm_1`, ...).

## Why

Three rules of the engine's registry were written after looking at the data of
IT1 and AM1 (status `observed`). A rule written after its data is not a
measured rule: it needs a run whose predictions were fixed before it, at points
no earlier run read. CF2 is that run for these three, with the probe functions
those experiments already used and nothing new in the plugin or the probe:

| Rule | Mechanism (from) | New points |
|---|---|---|
| `inventory_unopened_container_sums_it1_v1` | probe `InventoryNear` (IT1); probe `Inventory` by reference (IT1) | 19 containers of the save's place IT1 did not read (fixed entries only); 7 persistent containers of the first master whose records hold leveled lists, read where they stand |
| `inventory_weapon_ammo_direct_one_draw_am1_v1` | probe `Draws` of a weapon (AM1) | three weapons AM1 never gave; gifts of 1 and of 3 units (AM1 gave 1 and 2) |
| `inventory_leveled_max_count_first_gave_am1_v1` | probe `Draws` of a list (AM1) | five use-all lists with a maximum count within the rule's scope, none drawn by an earlier run (two of them were in AM2's design, which never ran) |

AM2 (a design of 2026-12-06 for the same two ammunition and list rules) is not
used as this batch's pre-registration: both its attempts stopped before the
save loaded and left no probe log, but it fixed no prediction for a gift above
2 units and no weapon case within the direct rule's scope, and one of its list
cases is the list C1 and AM1 already read. Its two lists never read are reused
here as new points, with predictions fixed in this batch.

## Part A (reads only)

From a level-1 save, never saved; the player is not moved:

1. The probe's log is opened; the player is read (`Player`).
2. For each of the 19 save-place containers: `InventoryNear` by its base and
   its record's position (100 units), which writes the reference found and the
   `inventory` line (GetInventoryWeight, GetInventoryValue, the script
   extender's listing). One read a batch, 6 s.
3. For each of the 7 persistent containers: `Inventory` by its reference ID
   (GetFormFromFile; its place is not loaded). One read a batch, 6 s.
4. The player is read; `qqq`.

## Part B (draws into a holder placed disabled at the player)

A second run from the same save. Each call is the probe's `Draws`: an empty
container (AM1's holder) placed initially disabled at the player, the item
added N times, the holder's listing written after each addition and emptied,
the holder deleted at the end.

1. The probe's log is opened; the player is read.
2. For each of three templated weapons whose ammunition list has flags 3, no
   maximum count and no global, and gives its own (DNAM) ammunition: 200 gifts
   of 1 unit, then 200 gifts of 3 units.
3. For each of five use-all lists with a maximum count, within the first-gave
   scope: 200 draws of 1.
4. The player is read; `qqq`.

## What is read, and what is judged

The predictions, the cases judged, the thresholds and what refutes each rule
are fixed in [cf2-preregistration.md](cf2-preregistration.md) and in
`tools/analyze_cf2.py`, which writes `analysis-cf2.json` into the run. A rule's
verdict is `confirmed`, `refuted` or `inconclusive`; the reading of the
containers with leveled lists is `fixed sums`, `lists drawn`, `mixed or
neither` or `inconclusive`. A refuted rule is not corrected by this batch: any
rule written from CF2's data is a new `observed` rule.

## Safety

`cf2_design.safety` refuses a design with any console command other than the
plugin's snapshot and probe calls of `Open`, `Player`, `Mark`, `Inventory`,
`InventoryNear` and `Draws`: no actor is placed, nothing is fired or equipped,
no actor value is set, the player is not moved and no place is loaded. A
container read is a read; `Draws` places only a disabled container and deletes
it.

## Order and time

Part A: 28 probe calls, about 3 minutes of waits. Part B: 13 probe calls, about
11 minutes of waits (56 s a 200-draw call). Each part loads the save and quits
the game: about 25 minutes of game time for both, start and quit included.

## Result (2026-12-12)

Both parts ran at eda24f1 and ended well (28 of 28 and 13 of 13 probe calls
answered): [results/cf2-windows-2026-12-12.json](../results/cf2-windows-2026-12-12.json).
`inventory_unopened_container_sums_it1_v1` is refuted as written (5 of the 19
judged containers differ; the reading with leveled lists is neither of the two
fixed before the run); `inventory_weapon_ammo_direct_one_draw_am1_v1` and
`inventory_leveled_max_count_first_gave_am1_v1` are confirmed. What the
numbers show after the run is in the result's notes, reported, not judged; no
rule is drawn from it here.
