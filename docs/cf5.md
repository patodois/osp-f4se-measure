# CF5: confirmation batch 5

Original code is MIT OR Apache-2.0. Status: design, fixed before the first run
together with its predictions, analysis and decision criteria in
[cf5-preregistration.md](cf5-preregistration.md). That file's SHA-256 is pinned
in `tools/cf5_design.py` (`PREREGISTRATION_SHA256`) with the private input's
(`INPUTS_SHA256`), and the harness refuses to prepare a CF5 plan when either
file differs. Part A runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)); part B through the
native key holds and node dumps of M1 and CF3. Records come from a private
input, `build/experiments/cf5.json` (part A only), never from this
repository; it names every record by a neutral role (`c01`, `u01`, `v01`,
`l01`, ...). Part B names no record.

## Why

Five rules of the engine's registry are `observed`: written after the data of
CF3 (the diagonal, sneaking) and CF4 (the current location after a cell load,
containers with leveled lists read where they stand and in loaded cells). CF5
sets each as a prediction before its run, at points no earlier run read.
Nothing new in the plugin or the probe:

| Point | Rule | Mechanism (from) | New points |
|---|---|---|---|
| a1 | `world_current_location_radius_parent_cf4_v1` | probe `Ask` cell and location after a cell load (C1, CF1, CF4) | 10 interior cells no run loaded, one of them the only new interior cell whose location's parent holds a world location radius |
| a2 | `inventory_unopened_container_units_off_cf4_v1` | probe `Inventory` by reference (IT1, CF2, CF4) | 8 ordinary persistent containers and 8 vendor chests no run read, 9 of them with list units different from list entries, 4 with a fixed part above 0 |
| a3 | `inventory_loaded_container_listing_sums_cf4_v1` | probe `InventoryNear` (IT1, CF2, CF4) | 20 containers with leveled lists in the 10 toured cells |
| b1 | `walk_diagonal_one_key_speed_cf3_v1` | timed key holds between node dumps (M1, CF3) | three key pairs CF3 never held, walking and running, new hold times |
| b2 | `walk_sneak_speed_cf3_v1` | the same, after a left Ctrl tap | the back, left and right keys (CF3: forward only), new hold times, three camera dumps at new headings |

Left out of this batch, with reasons: the fall from rest
(`walk_gravity_drop_cf3_v1`): CF3's drop reads one height a fall at a console
pause whose length the harness only knows to a frame or two, so the start of
the fall is fitted, not tested, and 1122.6 and 1248.6 stay 1.3 standard
errors apart; a sound design reads the root's height many times in one
fall (a probe loop timed by the game's own clock, from 300 units or more, and a
fall off a ledge), which needs a new probe function and its own route check
before any prediction can be judged. The jump and the start of a hold need the
same many-reads route. `effect_conditions_continuous_ef1_v1` and
`cond_fn_67_359_current_place_c1_v1` keep CF4's reasons.

## Part A (the cell tour)

From a level-1 save, never saved:

1. The probe's log is opened; the player is read (`Player`).
2. The 8 ordinary containers, then the 8 vendor chests, are read where they
   stand: `Inventory` by reference ID (their places are never loaded in the
   run). One read a batch, 6 s.
3. The player's health is set to 5000 and restored (DM1's cell tour; no god
   mode).
4. For each of the 10 cells, in the input's order: `coc`, 30 s; then one
   batch: `Ask` player cell and `Ask` player location; then each listed
   container of the cell, `InventoryNear` by base and record position, one
   read a batch, 6 s.
5. The player is read; `qqq`.

## Part B (movement)

A second run from the same save, at the save's spot (CF3's floor):

1. A camera dump at rest; the diagonal pairs while running (each pair's
   segments out along bearing 180 or 270 and back along the opposite one);
   a dump at rest; a Caps Lock tap; the same pairs walking; a Caps Lock tap.
2. A dump at rest; a left Ctrl tap; a dump at rest; the four keys each alone
   while running; a dump at rest; a Caps Lock tap; the four keys walking; a
   Caps Lock tap; a dump at rest; a left Ctrl tap; a last dump.
3. `qqq`. The harness puts Caps Lock back as it found it.

## What is read, and what is judged

The predictions, the cases judged, the minimums and what refutes each rule are
fixed in [cf5-preregistration.md](cf5-preregistration.md) and in
`tools/analyze_cf5.py`, which writes `analysis-cf5.json` into the run. Every
point ends `confirmed`, `refuted` or `inconclusive`. A refuted rule is not
corrected by this batch: any rule written from CF5's data is a new `observed`
rule.

## Safety

`cf5_design.safety` applies CF4's check (`cf4_design.safety`) narrowed to the
probe functions `Open`, `Player`, `Mark`, `Ask` (cell and location only),
`Inventory` and `InventoryNear`, and refuses any script attached to the player.
The only other commands of part A are `coc` of a listed cell, the health
raised and restored, `ospsnap` and `qqq`. Part B's commands are
`player.setangle z`, `ospnodes`, `ospsnap` and `qqq`, with key holds and taps
(CF3's). Nothing places, kills or moves an actor, gives or removes an item,
saves, fires or equips a weapon. One toured cell holds two enabled actors of
the game (no others in any toured cell): they are not hostile by their
records, and the player's health is raised before the tour.

## Running

```
python3 tools/run_experiment.py CF5 --cf5-part A --probe build/probe/osp_probe.pex
python3 tools/run_experiment.py CF5 --cf5-part B
```

Each from the level-1 test save, on native Windows; part A needs
`build/experiments/cf5.json` with the pinned SHA-256.
