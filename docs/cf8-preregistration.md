# CF8 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf8_design.py`, design version 2, design digest
`2892e89a41116924c883ebe867c7916b40d8fb26476c7def32f673f4a6e4889b`), the analysis (`tools/analyze_cf8.py`, protocol B1 of `tools/analyze_ex1.py` at e96fecf) and the private
input (`build/experiments/cf8.json`, SHA-256 `cc7cac3c0469bf0613fcffce8b91267750b45cdc6858cd3f2ae5f168f0393d43`).
Original code is MIT OR Apache-2.0. Each part is one run from the level-1 test save, never saved, on native Windows
(Windows native: no translation layer), from a fresh checkout at the commit that holds this file.

## Parts AT and AU: the land readings of EX1's tour, at new points, in two launches

EX1's land tour (docs/ex1-b1.md, design 2; three runs: Windows, and macOS under Wine in both orders), read with the
analysis at e96fecf (an alternative that explains no point leaves a rule open, it does not refute it), fit the
engine's decode of the stored heights at 73 of 76 vertex reads within 0.1 unit, with every alternative family off
by 16 units or more; the one outlier, the same point in every run, lies inside the bounds of a placed movable
object. The quads' south-west to north-east split fit every quad within 0.3 unit (the other split missed by 15.7 or
more), and GetParentCell switched at the cell border. Under the protocol the vertex rules stayed open (supported only
when every judged point agrees) and spacing was never judged (no point told 124 from 128). CF8 reads them again on
the Windows bench, at points no earlier input named, with EX1's route and a clearance rule fixed before the run.

| Rule | Prediction (the engine's rule) | Judged against |
| --- | --- | --- |
| `land_vhgt_units_8_v1` | the player rests at the engine's height at a vertex | heights in units of 4 or 16 |
| `land_vhgt_row_accumulation_v1` | the same | column-first and single-stream accumulation |
| `land_grid_origin_southwest_v1` | the same | rows from the north, columns from the east |
| `land_grid_spacing_128_v1` | the same, at the spacing points | vertices 4,096 / 33 units apart |
| `land_quad_diagonal_sw_ne_v1` | at a quad's centre, the south-west to north-east split's height | the other split |
| `land_quad_diagonal_nw_se_v1` | the other level of the same open rule: refuted when the first is confirmed | the first split |
| `world_cell_natives_v1` | GetParentCell of the player at a border point is the exterior cell whose 4,096-unit grid square holds the point | |

Route (EX1's design 2, kept): the player's health raised to 5,000 (DM1's), each cell loaded from the console, 120
seconds, the plugin's snapshot (confirmed, or the run stops), the cell read, then at each point one console batch (health restored; the player set 128 units above the higher
of the engine's two split heights, or at the listed height at a border point; x, y, then the height again) and, 5
seconds later, one probe batch (the player's position, the health, and at a border point Ask cell). One read, one
batch. Part AT tours the cells and their points in the input's order; part AU, a second launch, in reverse.

Places and points, chosen before the run by our own reader of the plugins (the heights: our decode of the stored
land with the neighbours' ring, equal to EX1's input in its three cells; our engine's walker found the same height
at 92 of 92 vertices read):

- the three exterior cells EX1's tour loaded and one new one (`t4`), none with an actor that starts enabled in it or
  its eight neighbours;
- 27 vertex points (10, 2, 3 and 12 by cell) where every alternative family of the first three rules separates from the
  engine's height by 16 units or more, on gentle ground (no neighbouring vertex more than 16 units away);
- 12 spacing points (3 by cell): vertices where the 124-unit spacing reading separates by 16 units or more
  (high row or column index, no neighbouring vertex more than 32 units away);
- 15 quad centres (5, 5, 5 and 0: the new cell had none clear by cell) where the two splits differ by 16 units or more, the quad's slope at most 0.5;
- 8 border points, two by cell, on the north edge (EX1 read the west and south ones), one 8 units inside and one
  8 units across, at the column whose heights change least, set 128 units above the highest of the nine vertices
  around it;
- every non-border point at least 256 units from every point EX1 read, 200 from each other and 256 inside its cell.

Clearance rule (fixed before the selection; a non-border point that fails it is not read):

- records: no placed reference (any of the seven masters, main world) whose base is a movable static or a loose
  item (MSTT, MISC, ALCH, AMMO, ARMO, BOOK, WEAP, KEYM, NOTE) has a bounds box, rotated by its record's rotation
  (both axis orders, both signs), scaled, whose footprint grown by 64 units holds the point and which reaches from 8
  units below the ground to 256 above it. This rule leaves out EX1's outlier and none of EX1's other points;
- engine: our walker (every placed reference's collision shapes the engine reads, the land under the engine's
  rules) drops the point onto the land within 1 unit of the engine's height, grounded, with no other surface from 8
  units below that ground to 256 above it and the capsule at rest within 8 units of that ground (a slope lifts it 1
  to 2 units; an object holds it higher), and drops 8 points on a 64-unit ring around it onto the land under the
  same terms.

A bounds-only rule over every collidable kind was tried first and left out every point EX1 read in its three cells
(including the 73 that matched the land within 0.1 unit): large rock and debris statics cover the land with their
bounds, not their collision; so the bounds half covers the kinds the walker cannot place, and the walker covers the
rest.

Decision rules, for each launch (a point is judged when the player's read x and y are within 2 units of the
console's; a rule is judged at the points of its kind where every alternative it is judged against separates from
its candidate by 16 units or more; EX1's protocol B1 at e96fecf):

- `confirmed` when every judged point rests within 4 units of the rule's candidate and enough are judged: 24 for
  the first three rules, 8 for spacing, 12 for each split level;
- `refuted` when at least 2 judged points rest within 4 units of an alternative and they outnumber those at the
  rule's candidate;
- else `inconclusive`. A point at no candidate leaves the rule inconclusive; it is not excluded after the run (the
  clearance rule is the only exclusion, fixed before).
- Cell borders: a border point is judged when it was reached and Ask answered. `confirmed` when every judged point is
  in the expected cell and at least 6 are judged; `refuted` when any is not; else `inconclusive`.

Across the two launches: a rule is `confirmed` when both confirm it, `refuted` when both refute it or one refutes it
and the other does not confirm it, else `inconclusive`.

Reported only: points at no candidate with their offsets, the largest offset of those that agree, points not reached,
the loaded cells read after each load, and the player's health (lowest fraction, reads under full health).

Amendment (version 2, 2026-12-13, before any run was judged): the first AT run (version 1, 30 seconds after a load)
met a load of about 90 seconds at its second cell; the console key went out of step and no probe call of that cell
answered, and the game ended before the tour did. That run is not judged. Version 2 waits 120 seconds after each
load and takes the plugin's snapshot before the next probe call, so a console out of step stops the run instead of
typing outside the console. Predictions, points, criteria and the input are unchanged.

## Part B: CF7's two observed container readings, at new bases

CF7 judged two of CF6's container readings for the first time and both agreed (registry status `observed`): the
copies of a base whose entries hold an item with an object template of several combinations read different totals,
and a copy of a base of plain items reads its record's sums. CF8 reads them again with CF7's route (the probe's
InventoryPlaced: one copy of a base placed at the player, read after one second and deleted, one a batch) at seven
container bases no earlier input named, none with a script, a leveled list entry or a later master's override (each
entry and count read again through the engine's `record_dump`: all agreed):

- `n1`, `n2`, `n3`: bases with 4, 5 and 3 entries, of which 2, 1 and 1 are armour entries with an object template of
  two combinations (both open at level 1; the second adds one modification carrying 4 property entries), each read
  on 8 copies. The three share that modification: if it changed neither weight nor value, every copy would read one
  total and the rule, which claims different totals, would be refuted as worded.
- `c1`, `c2`, `c3`: bases whose entries are all plain miscellaneous items (11, 9 and 3 entries), each read on 3
  copies.
- `a1` (reported only): a base of 5 weapon entries, 4 with an object template of one combination and 2 with an
  ammunition list (one form, counts 2 to 6, list flags 3, chance none 0) whose ammunition the record does not hold;
  read on 3 copies.

A copy is valid when it answered and its found form ID carries the 0xFF index.

| Rule | Prediction | Decision |
| --- | --- | --- |
| `inventory_container_template_drawn_per_reference_cf6_v1` | the copies of each of `n1`, `n2`, `n3` read at least two different totals (weight to 0.01, value) | `confirmed` when all three have at least 6 valid copies and read `per_reference`; `refuted` when any reads `per_base` (all equal) |
| `inventory_container_fixed_only_copies_cf6_v1` | every valid copy of `c1`, `c2` and `c3` reads its record's sums (weight within 0.01, value exact) | `confirmed` when at least 8 are valid and all agree; `refuted` when any differs |

Reported only, against `inventory_weapon_ammo_direct_one_draw_am1_v1` (supported by AM1): for each valid copy of
`a1`, whether its record's forms list at the record's counts, its ammunition count (AM1's rule: one draw per weapon
entry with a list, so 4 to 12), and any other form listed. CF7 read no draw (8 of 8 copies) at the one base whose
record already holds its weapon's list ammunition; no other base without leveled list entries holds a weapon with an
ammunition list together with that ammunition (630 container bases read; 16 hold a weapon directly), so that case
is not read here.

## What any outcome does

Parts AT and AU: each rule is a pending rule of the engine's registry that EX1 read on Windows and macOS; a
confirmation across the two launches, on the Windows bench with this pre-registration, moves it to `supported` (the
cell rule for GetParentCell at exterior borders; its other natives stay untested), and the north-west to south-east
level, refuted, stays the open rule's other level; a refutation is reported with its numbers and the rule stays
pending until a correction is measured as its own `observed` rule. Part B: the two rules are `observed`; a
confirmation here at new bases moves them to `supported`; a refutation is reported with its numbers and the rule is
narrowed or replaced by a new `observed` rule. The `a1` reads are reported, never judged. The runs start from a fresh
checkout at the commit that holds this file; a run that fails is not judged. Nothing in this file changes after the
run.
