# CF8: confirmation batch 8

Original code is MIT OR Apache-2.0. Status: designed, not run. The design is fixed before the first run together with
its predictions, analysis and decision criteria in [cf8-preregistration.md](cf8-preregistration.md). That file's
SHA-256 is pinned in `tools/cf8_design.py` (`PREREGISTRATION_SHA256`) with the private input's (`INPUTS_SHA256`), and
the harness refuses to prepare a CF8 plan when either file differs. Every part runs on native Windows through the
probe ([harness.md](harness.md#jump-read-outs-through-the-probe)). Records, places and heights come from a private
input, `build/experiments/cf8.json`, never from this repository: four land cells by role (`t1` to `t4`) with their
heights and points (parts AT and AU), seven container bases by role (`n1` to `n3`, `c1` to `c3`, `a1`; part B).

## Why

- EX1's land tour (design 2; Windows and macOS under Wine, both orders) read the player's settled height at land
  points against the engine's decode of the stored heights and every alternative family (units of 4 or 16, column
  or single-stream accumulation, a north or east origin, 124-unit spacing). The decode fit 73 of 76 vertex reads
  within 0.1 unit; the one outlier, the same point in every run, lies inside a placed movable object's bounds, so the
  vertex rules stayed open under the protocol (supported only when every judged point agrees). The quads' south-west
  to north-east split fit every quad, and GetParentCell switched at the cell border. An exploration changes no
  status; CF8 is their confirmation on the Windows bench, at new points, with a clearance rule fixed before the run
  that leaves out points an object could hold, and with spacing as its own set of points (EX1's points could not
  tell 124 from 128).
- CF7 judged two container readings for the first time (registry status `observed`); CF8 reads them again at new
  bases.

Left out, with reasons: the vertex point EX1 found on an object (it fails the clearance rule); B2R and B6S, whose
macOS analyses arrived after this design was fixed (a later batch); a child carrying its own initially-disabled flag
below an enable parent (11 script-free ones in the seven masters, in 9 places: a batch of its own); the base whose
record holds its weapon's list ammunition (CF7's only one; no other base without leveled entries).

## Parts AT and AU (cell loads and console positions)

From the level-1 save, never saved; EX1's route (design 2):

1. the player read; the player's health raised to 5,000 (DM1's);
2. for each cell: the cell loaded from the console, 120 seconds, the plugin's snapshot (confirmed with the
   harness's retries, or the run stops: design version 2), the cell and the health read; then for each point
   one console batch (health restored; the player set 128 units above the higher of the engine's two split heights,
   or at the listed height at a border point; x, y, then the height again), 5 seconds, and one probe batch (the
   player's position and the health, and at a border point Ask cell);
3. the player read; `qqq`.

AT tours the cells and their points in the input's order, AU in reverse. `tools/analyze_cf8.py RUN` judges each
launch; `tools/analyze_cf8.py --across OUT.json RUN_AT RUN_AU` joins them.

## Part B (placed copies)

From the level-1 save, never saved, the player never moved: 8 copies of each of the three templated bases and 3 of
each fixed-only base and of the listed base, each placed at the player, read after one second and deleted, one a
batch (CF7's route).

## Safety

`cf8_design.safety` refuses any console command but the plugin's snapshot, the listed cells' loads, the player's
position, the player's health raised and restored, and probe calls on the part's list (Ask only for a cell). Nothing
places or moves an actor other than the player, saves, fires or equips.

## Result (2026-12-13, Windows)

Design version 2. The three parts ran once each on the iMac through the session kit (sessions confirm-8b, -9b and
-10b), 142 of 142, 142 of 142 and 38 of 38 probe calls answered;
[results/cf8-windows-2026-12-13.json](../results/cf8-windows-2026-12-13.json). A recount on the Mac from copies of the
logs (byte-identical to the bench's) gave the bench's analysis files. The version 1 run (a load longer than its wait)
is not judged.

- Across the two launches: `land_vhgt_row_accumulation_v1` confirmed (38 and 36 judged, all at the engine's height);
  `world_cell_natives_v1` confirmed (8 and 7 border points, all in the expected cell); `land_quad_diagonal_nw_se_v1`
  refuted (13 quad centres at the other split in each launch, none at its own).
- `land_vhgt_units_8_v1`, `land_grid_origin_southwest_v1`, `land_grid_spacing_128_v1` and
  `land_quad_diagonal_sw_ne_v1`: inconclusive in both launches. Each had more judged points than needed and none at an
  alternative; one point in each launch rested off every candidate (a vertex 29.9 units above the engine's height, a
  quad centre 109.5), and under the protocol a point at no candidate leaves the rule open.
- `inventory_container_fixed_only_copies_cf6_v1` confirmed (9 of 9 at the record's sums).
- `inventory_container_template_drawn_per_reference_cf6_v1` refuted as worded: each templated base read one total on
  8 of 8 copies, its record's sums. Reported after the run, not judged: each of its templated items has an object
  template of two combinations, the default with no modification and one carrying a keyword and a modification that
  changes the value; no copy carried it. CF6's and CF7's bases whose copies differed held items with two or more
  combinations without a keyword, or weapons with 3 to 19 combinations. The rule's wording, "several combinations",
  was too wide for these bases; which combinations a placed copy can draw is not measured.
