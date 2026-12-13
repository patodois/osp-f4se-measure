# CF5 pre-registration: confirmation batch 5

Fixed on 2026-12-13, before the run sheet existed and before any CF5 run. This
file's SHA-256 is pinned in `tools/cf5_design.py` (`PREREGISTRATION_SHA256`);
the harness refuses to prepare a CF5 plan when the file differs, and the run
sheet names the same hash. The design is [cf5.md](cf5.md).

- Design: `cf5_design.VERSION` 1, `cf5_design.design_digest()` =
  `a86c38343f80fef8eaff270747cbf8d41b37d24feefacc82d7b5506b1aaf07e2`;
  part B's design, `cf5_design.movement_digest()` =
  `88dba232684874054905bcbf9bb2669d50065b3d746bbad467bde4393e23994a`.
- Private input `build/experiments/cf5.json` (part A; records by role; never in
  this repository): SHA-256
  `e0b799ac44266fe0e4abac8480c8bd9ce76b349277db531d76028d5731c432c5`
  (pinned as `cf5_design.INPUTS_SHA256`).
- Engine: the five rules are `observed` in osp-fo4's registry with no switch,
  so the engine answers none of these points; the predictions below are
  computed from the records by `tools/cf5_design.py` and written out here.
- Game: 1.10.163.0, the seven official masters in the bench's load order
  (indexes in the private input), F4SE 0.6.23, native Windows, the level-1
  test save, never saved. Nothing here was read from the game.

What this batch judges:

| Point | Rule (status before the run) | Written from | Outcome at best |
|---|---|---|---|
| a1 | `world_current_location_radius_parent_cf4_v1` (observed) | CF1 and CF4 | confirmed |
| a2 | `inventory_unopened_container_units_off_cf4_v1` (observed) | CF2, then CF4 as a first measurement | confirmed |
| a3 | `inventory_loaded_container_listing_sums_cf4_v1` (observed) | CF4, after its data | confirmed |
| b1 | `walk_diagonal_one_key_speed_cf3_v1` (observed) | CF3 | confirmed |
| b2 | `walk_sneak_speed_cf3_v1` (observed) | CF3 | confirmed |

Each point ends `confirmed`, `refuted` or `inconclusive` by the criteria
below. A refuted rule is not corrected by this batch: a rule written from
CF5's data is a new `observed` rule.

## Why these points are new

- No tour cell and no container here is named by an earlier input (IT1, C1,
  AL1, AV1, DM1, EF1, PK1, AM1, CF1, CF2, CF4: 24 input files, 3,174 IDs
  compared; one tour cell's six hex digits match a record of another kind
  read by CF2, not the cell). M1 and CF3 name no record.
- CF4 (`results/cf4-windows-2026-12-13.json` at eddf851, SHA-256
  `220b797750860f63fdf8b5ceeebaf4dee1e44773d1af9bf910637542e5f31a62`) read
  17 cells; the parent reading differed from the cell's own location at one
  only, CF1's place, the case the candidate was written from. Across the
  1,411 interior cells of the seven masters, two have a location whose parent
  location holds a world location radius above 0: that one and `c05` here.
  `c05` is the only new cell that can tell `radius_parent` from the cell's own
  location; the verdict needs it judged.
- CF4 read 10 ordinary persistent containers where they stand, every fixed
  part 0, 4 with list units different from list entries. Here: 8 other
  ordinary ones (2 with units different from entries: the only two such
  references outside vendor chests whose records the scope admits) and 8
  vendor chests, persistent containers whose records hold leveled lists,
  inside the rule's words, never read by any run: 7 with units different from
  entries (up to 41 units over 6 entries), 4 with a fixed part above 0.
- CF4 read 15 containers in loaded cells, 5 of them listing something; here
  20 others, two in each toured cell.
- CF3 (`results/cf3-windows-2026-12-13.json` at c011ac9, SHA-256
  `3073350ec4b63171845f561f26e48804091d04408df3bdee30a1919495b06042`) held
  one diagonal pair (forward and right) and, sneaking, the forward key, at
  1.5 and 2.5 s. Here: the three other diagonal pairs, and the back, left and
  right keys sneaking with the forward key again, at four other hold times
  each, and three sneaking camera dumps at new headings.

## a1: `world_current_location_radius_parent_cf4_v1`

As registered: after a console load into an interior cell, the player's
current location is the cell's own location (XLCN), but that location's
parent when the parent location's record holds a world location radius above
0; a cell without XLCN gives none (IsInLocation of the root location 0).

The player is taken by the console to 10 interior cells in this order, each
read 30 s after its load: `Ask` cell (is the player in it) and `Ask` location
(GetCurrentLocation's form ID; IsInLocation of the cell's own location, or of
the root location for a cell without one). Each cell without a location
follows one with a location. The other candidates CF4 fixed are kept as the
alternatives this rejects.

| Cell | Chosen to tell apart | Own location | Chain length | LCSR | Parent radius | own | own_or_previous | lcsr_or_parent | radius_parent |
|---|---|---|---|---|---|---|---|---|---|
| `c01` | lcsr | yes | 3 | no | no | own | own | parent | own |
| `c02` | none | no | 0 | - | no | none | previous | none | none |
| `c03` | lcsr | yes | 2 | no | no | own | own | parent | own |
| `c04` | none | no | 0 | - | no | none | previous | none | none |
| `c05` | radius | yes | 3 | yes | yes | own | own | own | parent |
| `c06` | none | no | 0 | - | no | none | previous | none | none |
| `c07` | lcsr | yes | 2 | no | no | own | own | parent | own |
| `c08` | lcsr | yes | 2 | no | no | own | own | parent | own |
| `c09` | lcsr | yes | 2 | no | no | own | own | parent | own |
| `c10` | lcsr | yes | 2 | no | no | own | own | parent | own |

Reasons: `radius` (the parent holds a radius: the parent is predicted, where
`own` and `own_or_previous` give the own location; its location holds an
LCSR, so `lcsr_or_parent` gives the own location too); `lcsr` (a location
with a parent, no LCSR and no parent radius: the own location is predicted,
where `lcsr_or_parent` gives the parent); `none` (no location: none is
predicted, where `own_or_previous` gives the location read before).

Judged: the player reads in the cell (`Ask` cell: 1, its load-order form ID)
and the location line is answered. The location predicted at a cell without
one is none (0); the previous location for `own_or_previous` is the one read
at the cell before. Refuted: any judged cell reads another location than
`radius_parent` predicts. Confirmed: none does, at least 8 of the 10 cells
are judged and `c05` is among them. Otherwise inconclusive. Reported, not
judged: IsInLocation's answer, the outcome class per cell and which other
candidates hold.

## a2: `inventory_unopened_container_units_off_cf4_v1`

As registered: a persistent container whose record holds leveled lists, read
where it stands before the run loads its cell, lists nothing and reads
GetInventoryWeight = the sum of count x weight over its fixed entries (the
zero class counted 0) less U, and GetInventoryValue = the sum of count x
value over them less U, U the list units (the sum of the counts of the
record's leveled-list entries; E, the list entries, is their number).

The 16 containers are read by reference ID (`Inventory`), ordinary ones first,
then the vendor chests, all before the first cell load, one read a batch.
None of them stands in a toured cell. Every container here: not initially
disabled, no enable parent, no script on its base; one reference a base.
The zero class is CF2's (ammunition and the one consumable CF2 found weighed
0).

| Container | Group | Fixed entries | Fixed W (zero class 0) / V | List entries E | List units U | Predicted W / V | entries in place of units: W / V |
|---|---|---|---|---|---|---|---|
| `u01` | ordinary | 0 | 0 / 0 | 3 | 4 | -4 / -4 | -3 / -3 |
| `u02` | ordinary | 0 | 0 / 0 | 3 | 4 | -4 / -4 | -3 / -3 |
| `u03` | ordinary | 0 | 0 / 0 | 4 | 4 | -4 / -4 | -4 / -4 |
| `u04` | ordinary | 0 | 0 / 0 | 3 | 3 | -3 / -3 | -3 / -3 |
| `u05` | ordinary | 0 | 0 / 0 | 4 | 4 | -4 / -4 | -4 / -4 |
| `u06` | ordinary | 0 | 0 / 0 | 4 | 4 | -4 / -4 | -4 / -4 |
| `u07` | ordinary | 0 | 0 / 0 | 4 | 4 | -4 / -4 | -4 / -4 |
| `u08` | ordinary | 0 | 0 / 0 | 3 | 3 | -3 / -3 | -3 / -3 |
| `v01` | vendor chest | 1 | 0.2 / 90 | 4 | 7 | -6.8 / 83 | -3.8 / 86 |
| `v02` | vendor chest | 1 | 5 / 200 | 2 | 11 | -6 / 189 | 3 / 198 |
| `v03` | vendor chest | 5 | 3.85 / 44 | 6 | 15 | -11.15 / 29 | -2.15 / 38 |
| `v04` | vendor chest | 0 | 0 / 0 | 6 | 41 | -41 / -41 | -6 / -6 |
| `v05` | vendor chest | 0 | 0 / 0 | 6 | 9 | -9 / -9 | -6 / -6 |
| `v06` | vendor chest | 0 | 0 / 0 | 4 | 17 | -17 / -17 | -4 / -4 |
| `v07` | vendor chest | 0 | 0 / 0 | 5 | 17 | -17 / -17 | -5 / -5 |
| `v08` | vendor chest | 2 | 10 / 425 | 2 | 2 | 8 / 423 | 8 / 423 |

By the records' chances of none at level 1 (LVLD, or the LVLG global's
value, and each entry's chance), the lists of `v01` to `v07` cannot give
nothing if drawn; those of `u01` to `u08` give nothing with chances 0.25 to
0.92 (reported).

Weights are compared within 0.01 + 1e-5 x the predicted weight; values
exactly (the read rounded to a whole number). Judged: the `inventory` line
answered. Refuted: any judged container lists an item, or reads another
weight or value than predicted. Confirmed: none does, at least 6 of the 8
ordinary ones and 6 of the 8 vendor chests are judged, and among the judged
at least 4 have units different from entries and at least 2 a fixed part
above 0 (`v01`, `v02`, `v03`, `v08`). Otherwise inconclusive. Alternatives
this rejects: E in place of U (the last column; it differs at 9), the fixed
sums alone (IT1's rule as written), lists drawn by the read. Reported, not
judged: the result per group, and which of CF4's readings hold.

Risk, stated before the run: a vendor chest whose lists a vendor's own
script or the save's history drew before the run lists items and refutes the
rule as written (its scope is "before the run loads its cell"); the result
would be reported per group.

## a3: `inventory_loaded_container_listing_sums_cf4_v1`

As registered: a container whose record holds leveled lists, in a cell the
run loaded by the console, has its lists drawn by the load: GetInventoryWeight
and GetInventoryValue are the sums of count x the record's weight and value
over what it lists (the zero class weighed 0), an empty listing 0 and 0, no
list units subtracted.

Two containers of each toured cell, found by base and record position
(`InventoryNear`) after the cell's location read, each alone in its batch.
None has fixed entries; every item its lists can give is a miscellaneous
item, ammunition, armor without an object template, a book, a note, a key or
an ingestible (no weapon).

| Container | Cell | Fixed entries | List entries E | List units U | Items its lists can give |
|---|---|---|---|---|---|
| `l01` | `c01` | 0 | 4 | 4 | 52 |
| `l02` | `c01` | 0 | 2 | 2 | 2 |
| `l03` | `c02` | 0 | 3 | 3 | 28 |
| `l04` | `c02` | 0 | 3 | 3 | 28 |
| `l05` | `c03` | 0 | 4 | 4 | 52 |
| `l06` | `c03` | 0 | 4 | 4 | 174 |
| `l07` | `c04` | 0 | 1 | 1 | 100 |
| `l08` | `c04` | 0 | 1 | 1 | 100 |
| `l09` | `c05` | 0 | 3 | 4 | 58 |
| `l10` | `c05` | 0 | 3 | 4 | 58 |
| `l11` | `c06` | 0 | 4 | 4 | 174 |
| `l12` | `c06` | 0 | 4 | 4 | 174 |
| `l13` | `c07` | 0 | 3 | 3 | 71 |
| `l14` | `c07` | 0 | 3 | 3 | 14 |
| `l15` | `c08` | 0 | 3 | 3 | 173 |
| `l16` | `c08` | 0 | 2 | 2 | 2 |
| `l17` | `c09` | 0 | 4 | 4 | 52 |
| `l18` | `c09` | 0 | 4 | 4 | 52 |
| `l19` | `c10` | 0 | 1 | 1 | 100 |
| `l20` | `c10` | 0 | 1 | 1 | 100 |

The prediction per container: every form listed is one of the items its
lists can give, and W and V are the listing's sums (the zero class weighed
0), compared as in a2; an empty listing reads 0 and 0. Judged: the
`inventory` line answered, the reference found is the record's own, and the
player read in its cell. Refuted: any judged container disagrees. Confirmed:
none does, at least 14 of the 20 are judged and at least 3 of the judged list
an item (an empty listing alone does not tell drawn lists from none). By the
records' chances of none at level 1, 12.1 of the 20 are expected empty
(reported). Otherwise inconclusive. Alternatives this rejects: list units
subtracted (the a2 reading), every listed item weighed (the zero class
counted).

## b1: `walk_diagonal_one_key_speed_cf3_v1`

As registered: with two movement keys held together the player moves at the
speed of one key alone, 45 degrees off the heading, walking and running.

Prediction: the default movement-type record's words, 372.98 units per
second running and 92.55 walking (after one Caps Lock tap), for each pair,
along the heading plus the pair's offset: forward and left 315 degrees, back
and right 135, back and left 225.

| Block | Key sets | Hold times (s), out and back | Predicted slope | Per key set | Pooled | Bearing |
|---|---|---|---|---|---|---|
| diagonal_run | forward_left, back_right, back_left | 1.0, 1.7, 2.2, 2.7 | 372.980 | within 3 % | within 1.25 % | median within 3 degrees |
| diagonal_walk | the same | 1.2, 2.2, 3.4, 4.4 | 92.550 | within 3 % | within 1.25 % | median within 3 degrees |

The slope, the acceptance of a segment and when a key set is judged are
CF3's, unchanged (M1's rules: each segment |dz| at most 16 units; out and
back within 5 % of the larger plus 10 units; displacements at least 170
degrees apart; at least two pairs over two hold times; every residual at
most the larger of 3 % of the distance and 10 units); the pooled slope is
one slope over the judged key sets, each with its own intercept. The bearing
is new: the median, over a key set's accepted segments, of the displacement's
bearing less the heading less the predicted offset (CF3's single keys read
within 0.2 degrees). Refuted: a judged key set outside 3 % or its bearing
outside 3 degrees, or the pooled slope outside 1.25 %. Confirmed: none, and
at least 2 of the 3 key sets judged, in each gait. The walk is inconclusive,
never refuted, when its pooled slope is at least half the run prediction
(the Caps Lock tap did not take). The point is confirmed when both gaits are,
refuted when either is.

## b2: `walk_sneak_speed_cf3_v1`

As registered: sneaking (one tap of the sneak key, standing) the player moves
at 205 units per second running and 90 walking (after a Caps Lock tap), the
run and walk words of the sneaking movement-type record, and the
first-person camera sits 80.486 above the root at rest.

Prediction: 205 and 90 for each of the four keys alone (the sneaking record's
words are the same in its four directions), along the heading plus 0, 180,
270 and 90 degrees; the camera 80.48597 above the root (within 0.05),
horizontal offset at most 0.05, at each of three dumps at rest while
sneaking.

| Block | Key sets | Hold times (s), out and back | Predicted slope | Per key set | Pooled | Bearing |
|---|---|---|---|---|---|---|
| sneak_run | forward, back, left, right | 1.2, 2.1, 3.0, 3.9 | 205.000 | within 3 % | within 1.25 % | median within 3 degrees |
| sneak_walk | the same | 1.3, 2.4, 3.6, 4.6 | 90.000 | within 3 % | within 1.25 % | median within 3 degrees |

Slopes, acceptance and refutation as in b1; at least 3 of the 4 key sets
judged a gait. A sneaking block is judged only when the dumps at rest before
and after it (`sneak_a` and `sneak_b` for the run, `sneak_b` and `sneak_c`
for the walk) put the camera below 100.5 (the sneak key took); the walk also
only when its pooled slope is below 147.5 (the Caps Lock tap took). The eye
is judged at each of the three dumps read sneaking with the camera complete;
refuted by any judged dump outside; confirmed with at least 2 judged. The
point is confirmed when the run, the walk and the eye are, refuted when any
is.

## Part B's tolerance and its risk

The tolerances are CF3's, fixed before CF3 ran. With four hold times a key
set, the slope's standard error at a 33 ms frame (CF3's argument: the frame
phase at key down and key up) is 0.76 % (diagonal run), 0.40 % (diagonal
walk), 0.47 % (sneak run) and 0.38 % (sneak walk) a key set; pooled 0.44,
0.23, 0.24 and 0.19 %. The simulation `cf5_design.speed_tolerance_simulation`
(2,000 runs, seed 1, a hitch of up to 0.15 s at 1 % of the holds) gives the
share of runs that a true speed equal to the prediction refutes and leaves
inconclusive:

| Frame | Hitches | diagonal_run | diagonal_walk | sneak_run | sneak_walk |
|---|---|---|---|---|---|
| 17 ms | none | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| 17 ms | 1 % | 0.004 / 0.007 | 0.001 / 0 | 0 / 0.004 | 0 / 0 |
| 33 ms | none | 0.005 / 0.001 | 0 / 0 | 0 / 0 | 0 / 0 |
| 33 ms | 1 % | 0.018 / 0.012 | 0.001 / 0 | 0.001 / 0.005 | 0 / 0 |
| 50 ms | none | 0.101 / 0.068 | 0 / 0 | 0 / 0 | 0 / 0 |
| 50 ms | 1 % | 0.110 / 0.108 | 0.001 / 0 | 0.004 / 0.007 | 0.001 / 0 |

A true speed 2 % off the prediction is refuted in 93 to 100 % of runs. CF3's
own reads sit near the edge: its diagonal run read 377.92 (standard error
2.76), 1.32 % above 372.98; its sneaking run and walk 203.05 and 89.08, 0.95
and 1.02 % below 205 and 90. If those offsets are the game's, this design
refutes the diagonal (about 55 % of runs at 1.32 % off) and the sneak in
about 10 to 25 % of runs; the predictions stay the records' words, chosen
before CF3 and not moved toward its reads.

## Left out: the fall from rest

`walk_gravity_drop_cf3_v1` (about 1250 units/s^2 from rest after
`player.setpos z`) is not confirmed here. CF3's drop reads one height a fall
at a console pause, so the fall's start is fitted together with g and the
two cannot be told apart: CF3 read 1248.6 (standard error 94.7), 1.3
standard errors from M1's 1122.6, and with a starting velocity allowed 1409
(standard error 523), not identified. A sound confirmation needs many heights in one fall, timed by the
game's clock: a probe function that samples the player's height every frame
(a Papyrus loop with `Utility.GetCurrentRealTime`) from 300 units or more, and
a fall off a ledge that does not start at a console pause. That function is
new to the probe and needs its own route check (a pilot measurement) before a
prediction can be judged; it is proposed for a later batch.

## Run and timing

Two runs, part A then part B, each from the test save, never saved: the
harness's own lock, no other run between them. Part A about 10 minutes of
waits (58 probe calls); part B about 25 minutes (112 segments, 118 holds and
taps); with two starts, about 40 minutes of game time.

## After the run

- A failed run (the harness's exit 2, a death, a reload, the save not
  loaded) is not judged; its log and dumps are analysed and reported only.
- Anything wired after the run (a new reading, a changed tolerance, a cell,
  container or segment dropped) is labelled "reported, not judged".
- A result that corrects a rule makes a new `observed` rule in the engine's
  registry, never a measured one.
- Raw outputs stay on the bench; the result file holds numbers, formulas,
  method and hashes only.
