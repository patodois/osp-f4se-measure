# CF4: confirmation batch 4

Original code is MIT OR Apache-2.0. Status: design, fixed before the first run
together with its predictions, analysis and decision criteria in
[cf4-preregistration.md](cf4-preregistration.md). That file's SHA-256 is pinned
in `tools/cf4_design.py` (`PREREGISTRATION_SHA256`) with the private input's
(`INPUTS_SHA256`), and the harness refuses to prepare a CF4 plan when either
file differs. Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from
a private input, `build/experiments/cf4.json`, never from this repository; it
names every record by a neutral role (`c01`, `u01`, `l01`, `d1`, `odds1`, ...).

## Why

Two rules of the engine's registry were written after looking at the data of
DM1 and EF1 (status `observed`); CF4 sets them as predictions before its run,
at points no earlier run read. Two questions no run has measured yet are read
for the first time with their analysis fixed beforehand; their outcome is at
best `observed`. Nothing new in the plugin, the probe or the hit counter
script:

| Point | Rule or question | Mechanism (from) | New points |
|---|---|---|---|
| a1 | `damage_dead_at_start_flag_dm1_v1` | probe `DeadRef` after a cell load (DM1) | 7 flagged actors in 6 cells no run loaded |
| a2 | `effect_addiction_odds_ef1_v1` | probe `EfDose` with the hit counter's actor value slots (EF1) | 5 other odds values, 6 other items (magnitudes 15 to 50), 2 other cures, cures from stacked values |
| b1 | the current location of the player | probe `Ask` cell and location after a cell load (C1, CF1) | 16 cells no run loaded and CF1's parent case again |
| b2 | the weight and value of a container never opened | probe `Inventory` by reference (IT1, CF2) and `InventoryNear` (IT1, CF2) | 10 persistent containers with leveled lists where they stand; 15 containers with leveled lists in loaded cells |

Left out of this batch, with reasons: `effect_conditions_continuous_ef1_v1`
needs a conditioned rate entry on a subject other than the player and an
analysis tolerant to the reading step, which no probe route reads yet;
`cond_fn_67_359_current_place_c1_v1` needs record actors at other hours (AI
scheduling with time skips), a new route that needs its own route check; the
odds fit (`effect_addiction_odds_fit_v1`) needs hundreds of doses a point
(EF1's part B size), beyond this session; PK1 part D needs a working rads
route; EF1 part D and DM1 part C are not designed.

## Part A (the cell tour)

From a level-1 save, never saved:

1. The probe's log is opened; the player is read (`Player`).
2. The 10 persistent containers are read where they stand: `Inventory` by
   reference ID (their places are never loaded in the run). One read a batch,
   6 s.
3. The player's health is set to 5000 and restored (DM1's cell tour; no god
   mode).
4. For each of the 17 cells, in the input's order: `coc`, 30 s; then one
   batch: `Ask` player cell and `Ask` player location; then one batch:
   `DeadRef` and `Ask` location for each listed actor; then each listed
   container of the cell, `InventoryNear` by base and record position, one
   read a batch, 6 s.
5. The player is read; `qqq`.

## Part B (doses)

A second run from the same save, the player not moved:

1. The probe's log is opened; the player is read.
2. `player.aps osp_hits`; `HitsArm`; then `HitsAv` for the five odds values
   (slots 12 to 16) and the addiction count (slot 9).
3. For each of the six items: `EfDose` mode 1 with 2 doses (the cure before
   each), mode 2 with 2 doses, mode 1 with 1 dose (the cure from the stacked
   value first). Each call alone in its batch, waiting its doses plus 10 s.
4. The player is read; `qqq`.

## What is read, and what is judged

The predictions, the candidate rules and readings, the cases judged, the
minimums and what refutes each rule are fixed in
[cf4-preregistration.md](cf4-preregistration.md) and in
`tools/analyze_cf4.py`, which writes `analysis-cf4.json` into the run. a1 and
a2 end `confirmed`, `refuted` or `inconclusive`; b1 and b2 end with the
candidates or readings that hold at every judged point (`observed: ...`), none,
or too few judged. A refuted rule is not corrected by this batch: any rule
written from CF4's data is a new `observed` rule.

## Safety

`cf4_design.safety` refuses a design with any console command other than the
plugin's snapshot, `qqq`, the loads of the cells the private input lists, the
player's health raised to 5000 and restored, `player.aps osp_hits`, and probe
calls of `Open`, `Player`, `Mark`, `Ask` (cell or location only), `DeadRef`,
`Inventory`, `InventoryNear`, `HitsArm`, `HitsAv` and `EfDose`. No actor is
placed or killed, nothing is fired or equipped as a weapon, nothing is saved.
The toured cells were chosen from our record census: the dead cells hold no
actor without the flag, the others only actors without a script whose
aggression is 0.

## Order and time

Part A: 89 probe calls, about 14 minutes of waits. Part B: 27 probe calls,
about 5 minutes of waits. Each part loads the save and quits the game: about
25 minutes of game time for both, start and quit included.

## Result (2026-12-13 UTC)

Both parts ran at 7991576 on the bench and ended well (89 of 89 and 27 of 27
probe calls answered): [results/cf4-windows-2026-12-13.json](../results/cf4-windows-2026-12-13.json).

- `damage_dead_at_start_flag_dm1_v1`: confirmed (7 of 7 flagged actors judged,
  all dead). Controls, reported: 3 of 7 loaded, all alive.
- `effect_addiction_odds_ef1_v1`: confirmed (6 of 6 items, 5 magnitudes, every
  dose and cure line as predicted, rest -70 for all five odds values).
- Current location: `observed: radius_parent`. Only one cell told it apart
  from `own`, and that cell is CF1's parent case, from which the candidate was
  written; the run rejects `own_or_previous` and `lcsr_or_parent` (4 cells
  each) and `own` at that cell, but does not test `radius_parent` beyond the
  replication.
- Containers read where they stand: `observed: units_off` (10 of 10; entries
  in place of units rejected at the 4 where they differ).
- Containers in loaded cells: no reading held at all 15. 10 read 0 and 0 with
  nothing listed, 5 read their listing's sums with ammunition weighed 0; none
  read the list units subtracted. A model written after the data (reported,
  not judged): loading a cell draws its containers' lists, and the sums are
  the drawn listing's.

What the numbers show after the run is in the result's notes, reported, not
judged.
