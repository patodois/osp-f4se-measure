# CF6: confirmation batch 6

Original code is MIT OR Apache-2.0. Status: run once (Result below); design fixed before the first run together with its predictions,
analysis and decision criteria in [cf6-preregistration.md](cf6-preregistration.md). That file's SHA-256 is pinned in
`tools/cf6_design.py` (`PREREGISTRATION_SHA256`) with the private input's (`INPUTS_SHA256`), and the harness refuses
to prepare a CF6 plan when either file differs. Both parts run on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)); part A also through the hits script, as PK1. Records
come from a private input, `build/experiments/cf6.json`, never from this repository: PK1's private input as it
was, and four containers by role (`t1`, `t2`, `t3`, `f1`).

## Why

- `perk_entry_rank_v1` is pending: PK1's part C read its points, but every rank point had one missed shot of three
  and PK1's rules leave such a point out. CF6 keeps PK1's route and decides a point on its hits alone (5 shots, at
  least 2 hits that agree), and adds ranks 4 and 5.
- CF2's part A read two never-opened containers whose totals changed between the Windows and the Linux runs, while
  their listings (forms and counts) matched their records on both. CF6 separates the fixed part from the drawn part:
  the same containers read twice in one run, placed copies of their bases read in that run, and a fixed-only
  control.

Left out, with reasons: the current location (`world_current_location_parent_radius_no_lcsr_cf5_v1`, observed):
only two interior places in all masters have a parent location with a world radius, and CF4 and CF5 read both;
another point needs exterior places, where a location's radius places it in the world, a design of its own. The
fall, the jump and the start of a hold keep CF5's reasons (a new probe function and its route check).

## Part A (the player's shots)

From the level-1 save, never saved, PK1's part C start (its place, the hits script, the player faced again), a
placed actor at resistance 0 and health 12000; 5 shots a point:

1. a control; the perk given by the probe once, then a point, five times;
2. one RemovePerk by the probe and a point; four more RemovePerk, a control;
3. the console's `addperk` twice, a point after each; its `removeperk` once and a point; once more, a final control;
4. the actor removed; the player read; `qqq`.

## Part B (containers)

From the level-1 save, never saved, the player never moved:

1. the four containers read where they stand (`InventoryNear`), one read a batch;
2. 8 copies of each templated container's base and 3 of the control's placed at the player, each read after one
   second and deleted (`InventoryPlaced`), one copy a batch;
3. the four read where they stand again; the player read; `qqq`.

## Expected time

Part A: 77 probe calls, 55 batches, about 14 minutes. Part B: 37 probe calls, about 13 minutes with the console
overhead per batch. With the run sheet's smoke run, under 45 minutes of game.

## Result (2026-12-13, Windows)

Both parts ran once on the iMac through the session kit, 77 of 77 and 37 of 37 probe calls answered;
[results/cf6-windows-2026-12-13.json](../results/cf6-windows-2026-12-13.json). Judged by the analysis pinned for the
run (its SHA-256 is in the result file); a recount from the raw logs gave the same analysis files byte for byte.

- `perk_entry_rank_v1`: confirmed, 7 of 7 points (27.30 to 32.50 over a control of 26, only the current rank's entry).
- `perk_remove_one_takes_all_cf6_v1`: confirmed (26.0 after one removal at rank 5 and at rank 2).
- `inventory_container_draw_kept_in_run_cf6_v1`: confirmed, 4 of 4.
- `inventory_container_listing_fixed_cf6_v1`, `inventory_container_template_drawn_per_reference_cf6_v1` and
  `inventory_container_fixed_only_copies_cf6_v1`: inconclusive. Every copy was placed and answered, but a
  reference placed during the run has the 0xFF index, which Papyrus prints as a negative number, and the parse
  taken from CF2 (where only the plugins' own references were read) accepted digits only: no copy counted as found.

After the run (reported, not judged): `tools/analyze_cf6.py` now reads a found ID as 32 unsigned bits and counts a
copy only with the 0xFF index (`found_id`; a test fails without it). With that parse and the same criteria the three
readings come out as predicted: listing equal at 30 of 30, 8 distinct totals among 8 copies for each judged
templated base, the control's copies at the record's sums. They are not verdicts; CF7 confirms them at new points.
