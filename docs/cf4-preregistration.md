# CF4 pre-registration: confirmation batch 4

Fixed on 2026-12-12, before the run sheet existed and before any CF4 run. This
file's SHA-256 is pinned in `tools/cf4_design.py` (`PREREGISTRATION_SHA256`);
the harness refuses to prepare a CF4 plan when the file differs, and the run
sheet names the same hash. The design is [cf4.md](cf4.md).

- Design: `cf4_design.VERSION` 1, `cf4_design.design_digest()` =
  `34159b6dc68696764018d3a7dfebb73e6304b38f6cfd2e6ec3a1dd4681ff8b7f`.
- Private input `build/experiments/cf4.json` (records by role; never in this
  repository): SHA-256
  `b20b49b1c09b6ffca1615a0c2f00a6047535c905507cf1768a420734052ea82f`
  (pinned as `cf4_design.INPUTS_SHA256`).
- Engine predictions: osp-fo4 commit `8cfc96d` (branch `confirm-4`), tests in
  `crates/fo4-vm/src/tests/cf4.rs`, both passing:
  `confirm_batch_4_odds_rise_by_each_magnitude_stack_and_the_cure_resets_fixed_before_the_run`
  and `confirm_batch_4_the_dead_flag_at_the_start_fixed_before_the_run`. They
  run the engine's effect model (`effects::consume` with
  `--effect-addiction-odds`) and its start facts
  (`StaticFacts::with_dead_at_start_flag`) over synthetic records shaped like
  this batch's points, with no behaviour change. The engine names one odds
  actor value a run (its role), so each family is its own world there.
- Game: 1.10.163.0, the seven official masters in the bench's load order
  (indexes in the private input), F4SE 0.6.23, native Windows, the level-1
  test save, never saved. Nothing here was read from the game.

What this batch judges and what it only measures:

| Point | Kind | Rule | Outcome at best |
|---|---|---|---|
| a1 | confirmation | `damage_dead_at_start_flag_dm1_v1` | confirmed |
| a2 | confirmation | `effect_addiction_odds_ef1_v1` | confirmed |
| b1 | first measurement | the current location (compared with `world_location_native_v1`) | observed |
| b2 | first measurement | the sums of a container never opened (compared with `inventory_unopened_container_sums_it1_v1`) | observed |
| - | reported | `damage_alive_at_start_v1` on 7 control actors; each listed actor's current location; the addiction count | reported, not judged |

A first measurement's analysis and decision criteria are fixed here; whatever
it finds makes at most an `observed` rule, which a later run with that rule
named beforehand would have to confirm.

## Why these points are new

- DM1 (`results/dm1-windows-2026-12-06.json` at 5f2c8f7, SHA-256
  `10288e97f80ea91d086c855a870f62b86535888eccb09ed6803b060c1ec67d7b`) read
  13 placed actors in one cell, the 7 with header flag 0x200 dead. The 7
  flagged actors here stand in 6 other cells; none of the 12 actors listed
  here, nor any of the 17 cells, is named by an earlier input (IT1, C1, AL1,
  AV1, DM1, EF1, PK1, AM1, CF1, CF2), except `c17`, the place of CF1's
  part A (below).
- EF1 (`results/ef1-windows-2026-12-06.json` at 2d63ed2, SHA-256
  `e06415e4fb3facb5acb2f7fb80608b68e88a6b1a6b0ad61147792b3e7543e419`) read
  one odds actor value, one item (magnitude 25) and one cure: the odds rose
  25 a dose and went back to -70 after each of 325 cures. Here: five other
  odds actor values, six other items with magnitudes 15, 20, 25, 35, 35 and
  50, two other cures besides EF1's, and cures from values two and three
  doses up.
- CF1 (`results/cf1-windows-2026-12-12.json` at 263d65e, SHA-256
  `1848557be45b4989f2f12117a2975d3475d2637d90487093ab59ee32560a5055`)
  reported, apart from its judged cases, that in one of its two places the
  current location read was the parent of the cell's own location (8 of 8
  reads), in the other the cell's own. That is the only reading of a current
  location so far; no rule was drawn from it. `c17` is that place, read again
  (reported as a replication; it also counts as one cell of b1).
- CF2 (`results/cf2-windows-2026-12-12.json` at 5951fab, SHA-256
  `ed9a15cd0c83969e720cfd7181b646a7a89f0cab427ff2d0b5f45aaed3496d96`) refuted
  IT1's sums rule as written, and reported apart that 7 persistent containers
  with leveled lists, read where they stand, were worth their fixed value
  less the record's list units (the sum of the list entries' counts) and
  weighed their fixed weight less the same number, an ammunition and a
  consumable entry counting 0. That reading was written after the data. Here
  it is fixed before the run as one of the readings, at 10 other such
  containers (8 of them with no fixed entry, 4 whose list units differ from
  their list entries) and at 15 containers with leveled lists in cells the
  run loads, which no earlier run read.
- IT1 (`results/it1-windows-2026-12-05.json` at 073b9cd, SHA-256
  `0f97beca10000291c0d0bebc5f0944ea9128f22af1b73d01199414f56b35f472`) and
  C1 (`results/c1-windows-2026-12-05.json` at 19f361a, SHA-256
  `6121d3c5cf9053db135f0196363e30a985c211baa3e8d86925e49880dc5509d3`) read
  none of these containers or cells.

## a1: `damage_dead_at_start_flag_dm1_v1` (confirmation)

As registered: a placed actor whose record carries header flag 0x200 reads
dead at the start. Prediction: each of the 7 flagged actors (cells `c01` to
`c06`; none initially disabled, none with an enable parent, their cells holding
no actor without the flag) reads `IsDead` 1.

Judged: the probe's `DeadRef` answered, the actor read enabled
(`IsDisabled` 0) and 3D-loaded (`Is3DLoaded` 1), and the player read in the
cell's own parent cell just before (`Ask` cell: 1, its load-order form ID).
Refuted: any judged flagged actor reads 0. Confirmed: none does and at least 6
of the 7 are judged. Otherwise inconclusive. The alternative it rejects: the
flag does not decide (DM1's 7 were one cell's).

Reported, not judged: the 7 control actors (cells `c12` to `c16`; no flag, no
script, aggression 0 as their bases or templates give it) and whether they
read alive (`damage_alive_at_start_v1`, pending).

## a2: `effect_addiction_odds_ef1_v1` (confirmation)

As registered: a dose raises the odds actor value by the item's flag 0x4
archetype 0 entry; the cure's entry without flag 0x4 brings it back to its
base; HasSpell of the addiction spell stays 0 while addicted. Every item here
has exactly one such entry on its odds value (duration 0, no condition), and
each cure one entry without flag 0x4 of magnitude 9999 on that value.

Per item, three `EfDose` calls in this order: fresh (mode 1, N 2: the cure,
a dose, the cure, a dose), plain (mode 2, N 2: two doses), fresh (mode 1,
N 1: the cure from the stacked value, a dose). Items in the order of the
table; `d1` and `d2` share `odds1`. `r` is an odds value's rest: the value
read before the first cure of that odds value in the run (the save's value).

| Item | Odds value | Magnitude M | Cure | Predicted dose lines (odds before, after) |
|---|---|---|---|---|
| d1 | odds1 | 15 | cure_1 | r, r+15; r, r+15; r+15, r+30; r+30, r+45; r, r+15 |
| d2 | odds1 | 20 | cure_2 | r, r+20; r, r+20; r+20, r+40; r+40, r+60; r, r+20 |
| d3 | odds2 | 25 | cure_3 | r, r+25; r, r+25; r+25, r+50; r+50, r+75; r, r+25 |
| d4 | odds3 | 35 | cure_1 | r, r+35; r, r+35; r+35, r+70; r+70, r+105; r, r+35 |
| d5 | odds4 | 35 | cure_2 | r, r+35; r, r+35; r+35, r+70; r+70, r+105; r, r+35 |
| d6 | odds5 | 50 | cure_3 | r, r+50; r, r+50; r+50, r+100; r+100, r+150; r, r+50 |


Predictions, each to within 0.01:

1. Every dose line: odds after = odds before + M.
2. Every cure line: odds after the cure = r of that odds value, and the probe
   did not have to set it back (`ODDS_SET` = the odds after the cure).
3. Every dose and cure line: HasSpell of the item's addiction spell 0.

Scope: a dose line whose odds before + M exceed 100 is reported, not judged
(whether the odds are capped is not part of the rule). With the rest EF1 read
(-70) every line is in scope. An item is judged when its three calls ended
(`doseend`), its 5 dose lines came and at least 4 of them are in scope.
Refuted: any judged line (dose or cure, of any item) differs. Confirmed: none
differs, at least 5 of the 6 items are judged with at least 4 distinct
magnitudes among them, and at least 2 cures from a stacked value (at least
r + 2M before the cure) agree. Otherwise inconclusive. Alternatives this
rejects: a rise fixed at 25 whatever the magnitude (d1, d2, d4 to d6), doses
that do not stack (the plain call), a cure that subtracts its magnitude
instead of restoring the base (cures from r + 3M), one shared odds value for
every family (each family's own rest and rises).

Reported, not judged: the addiction count before and after each dose
(another item's effects ending during a read would move it), and whether a
dose addicted.

## b1: the current location (first measurement)

The player is taken by the console to 17 interior cells in the order below,
each read 30 s after its load: `Ask` cell (is the player in it) and `Ask`
location (GetCurrentLocation's form ID; IsInLocation of the cell's own
location, or of the root location for a cell without one). A cell is judged
when the player reads in it and the location line is answered. Each cell
without its own location follows one that has one.

Candidate rules, fixed now (the location each predicts):

- `own`: the cell's own location (XLCN); none (0) without one. This is the
  engine's `world_location_native_v1`, which leaves a cell without XLCN open.
- `own_or_previous`: the cell's own location; without one, the location read
  at the cell before (the current location kept).
- `lcsr_or_parent`: the cell's own location when that location's record holds
  a special reference list (LCSR) or has no parent; otherwise its parent.
- `radius_parent`: the parent when the parent location's record holds a world
  location radius above 0; otherwise the cell's own location (none without
  one).

Outcome classes per cell: own, parent, grandparent, higher (further up the
chain), none, previous (the location read at the cell before, not in the
cell's chain), other. The cells and what each candidate predicts:

| Cell | Listed for | Own location | Chain length | LCSR | Parent radius | Flagged | Controls | own | own_or_previous | lcsr_or_parent | radius_parent |
|---|---|---|---|---|---|---|---|---|---|---|---|
| c01 | dead | yes | 2 | no | no | 1 | 0 | own | own | parent | own |
| c02 | dead | no | 0 | - | no | 1 | 0 | none | previous | none | none |
| c03 | dead | yes | 2 | yes | no | 1 | 0 | own | own | own | own |
| c04 | dead | no | 0 | - | no | 1 | 0 | none | previous | none | none |
| c05 | dead | yes | 1 | no | no | 1 | 0 | own | own | own | own |
| c06 | dead | no | 0 | - | no | 2 | 0 | none | previous | none | none |
| c07 | place | yes | 2 | no | no | 0 | 0 | own | own | parent | own |
| c08 | place | yes | 2 | no | no | 0 | 0 | own | own | parent | own |
| c09 | place | yes | 3 | no | no | 0 | 0 | own | own | parent | own |
| c10 | place | yes | 2 | yes | no | 0 | 0 | own | own | own | own |
| c11 | place | yes | 3 | yes | no | 0 | 0 | own | own | own | own |
| c12 | control | yes | 3 | yes | no | 0 | 3 | own | own | own | own |
| c13 | control | yes | 3 | yes | no | 0 | 1 | own | own | own | own |
| c14 | control | yes | 3 | yes | no | 0 | 1 | own | own | own | own |
| c15 | control | yes | 3 | yes | no | 0 | 1 | own | own | own | own |
| c16 | control | yes | 3 | yes | no | 0 | 1 | own | own | own | own |
| c17 | replication | yes | 3 | no | yes | 0 | 0 | own | own | parent | parent |

Analysis: per judged cell, its outcome class and which candidates hold.
Decision: with at least 12 of the 17 cells judged, every candidate that holds
at every judged cell is reported as observed (`observed: ...`); when none
does, "no candidate holds at every judged cell" with the outcome table; with
fewer than 12 judged, "too few cells judged". Nothing is confirmed: the result
is an observation for the engine's registry, with any rule drawn from it
written as `observed`. `c17` (CF1's parent case) is also reported on its own
as a replication. Reported, not judged: each listed actor's current location
against the player's in the same cell.

## b2: the sums of a container never opened (first measurement)

Two groups, read once each by the probe:

- `u01` to `u10`: persistent containers of the first master whose records
  hold leveled lists, in places the run never loads (interior cells not in the
  tour and the worlds' persistent cells), read where they stand by reference
  ID (`Inventory`) before the first cell load; one per base, no vendor's.
- `l01` to `l15`: up to two containers with leveled lists of each toured cell,
  found by base and record position (`InventoryNear`) after the cell's other
  reads, each alone in its batch.

Every container here: no script on its base, not initially disabled, no enable
parent, named by no earlier input, every item its lists can give a
miscellaneous item, ammunition, armor without an object template, a book, a
note, a key or an ingestible (no weapon). The zero class (CF2: weighed 0) is
ammunition and the one consumable a default object names that CF2 found
weighed 0, wherever they are.

Readings, fixed now (W the weight read, V the value read; fixed sums over
the record's fixed entries; U the list units, E the list entries):

- `fixed_sums`: W = sum of count x weight, V = sum of count x value (IT1's
  rule as written).
- `units_off`: W = sum of count x weight over the fixed entries outside the
  zero class - U; V = sum of count x value - U (CF2's reported reading).
- `entries_off`: the same with E in place of U.
- `listing_sums`: the lists drawn: the listing holds the fixed entries and at
  least one more item, every extra item one the container's lists can give,
  and W, V are the listing's sums of count x the record's weight and value.
- `listing_sums_zero`: as `listing_sums`, with the zero class weighed 0.

| Container | Tour cell | Fixed entries | List entries E | List units U | fixed_sums (W / V) | units_off (W / V) | entries_off (W / V) | Items the lists can give |
|---|---|---|---|---|---|---|---|---|
| u01 | - | 1 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 64 |
| u02 | - | 1 | 2 | 2 | 0.0000 / 0 | -2.0000 / -2 | -2.0000 / -2 | 13 |
| u03 | - | 0 | 3 | 4 | 0.0000 / 0 | -4.0000 / -4 | -3.0000 / -3 | 58 |
| u04 | - | 0 | 1 | 2 | 0.0000 / 0 | -2.0000 / -2 | -1.0000 / -1 | 9 |
| u05 | - | 0 | 1 | 2 | 0.0000 / 0 | -2.0000 / -2 | -1.0000 / -1 | 8 |
| u06 | - | 0 | 1 | 2 | 0.0000 / 0 | -2.0000 / -2 | -1.0000 / -1 | 9 |
| u07 | - | 0 | 4 | 4 | 0.0000 / 0 | -4.0000 / -4 | -4.0000 / -4 | 52 |
| u08 | - | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 28 |
| u09 | - | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 28 |
| u10 | - | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 28 |
| l01 | c01 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 71 |
| l02 | c03 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 28 |
| l03 | c03 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 28 |
| l04 | c04 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 245 |
| l05 | c05 | 0 | 2 | 2 | 0.0000 / 0 | -2.0000 / -2 | -2.0000 / -2 | 2 |
| l06 | c05 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 245 |
| l07 | c06 | 0 | 1 | 1 | 0.0000 / 0 | -1.0000 / -1 | -1.0000 / -1 | 58 |
| l08 | c07 | 0 | 2 | 2 | 0.0000 / 0 | -2.0000 / -2 | -2.0000 / -2 | 2 |
| l09 | c07 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 112 |
| l10 | c08 | 0 | 1 | 1 | 0.0000 / 0 | -1.0000 / -1 | -1.0000 / -1 | 244 |
| l11 | c08 | 0 | 4 | 4 | 0.0000 / 0 | -4.0000 / -4 | -4.0000 / -4 | 174 |
| l12 | c09 | 0 | 4 | 4 | 0.0000 / 0 | -4.0000 / -4 | -4.0000 / -4 | 174 |
| l13 | c12 | 0 | 4 | 4 | 0.0000 / 0 | -4.0000 / -4 | -4.0000 / -4 | 65 |
| l14 | c14 | 0 | 4 | 4 | 0.0000 / 0 | -4.0000 / -4 | -4.0000 / -4 | 65 |
| l15 | c14 | 0 | 3 | 3 | 0.0000 / 0 | -3.0000 / -3 | -3.0000 / -3 | 173 |

Weights are compared within 0.01 + 1e-5 x the predicted weight; values
exactly (the read rounded to a whole number). Judged: the `inventory` line
answered; for `l01` to `l15` also the reference found is the record's own and
the player read in its cell. Decision per group: with at least 7 of the 10
(`u`) or 10 of the 15 (`l`) judged, every reading that holds at every judged
container of the group is reported as observed; when none does, "no reading
holds at every judged container" with the counts; otherwise "too few
containers judged". The loaded group tells whether loading a cell draws its
containers' lists. Nothing is confirmed here;
`inventory_unopened_container_counts_v1` (pending) is compared, not judged.

## Run and timing

Two runs, part A then part B, each from the test save, never saved: the
harness's own lock, no other run between them. Waits fixed by the design:
part A about 14 minutes (89 probe calls), part B about 5 minutes (27 probe
calls); with two starts, about 25 minutes of game time.

## After the run

- A failed run (the harness's exit 2, a death, a reload, the save not
  loaded) is not judged; its probe log is analysed and reported only.
- Anything wired after the run (a new reading, a changed tolerance, a cell or
  item dropped) is labelled "reported, not judged".
- A result that corrects a rule makes a new `observed` rule in the engine's
  registry, never a measured one.
- Raw outputs stay on the bench; the result file holds numbers, formulas,
  method and hashes only.
