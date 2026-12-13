# CF6 pre-registration

Fixed before the run sheet existed, with the design (`tools/cf6_design.py`, design version 1, design digest
`f8f07018a18efb506b58a1592c7d76ddac69aa60b9948b9d210667785691186c`), the analysis (`tools/analyze_cf6.py`) and the
private input (`build/experiments/cf6.json`, SHA-256
`934f616e6decaf3c734f093f39e2eee11e851335e6c6d5db3f8d75e61111ffaa`).
Original code is MIT OR Apache-2.0. Each part is one run from the level-1 test save, never saved, on native Windows.

## Part A: the perk rank rule (`perk_entry_rank_v1`, pending)

PK1's part C read a perk with one multiply entry per rank on damage dealt (rank 0 to 9: x1.05, x1.10, x1.15, x1.20,
x1.25, ...; no tab) given 1 to 3 times by the probe and twice by the console. Every rank point had one missed shot
of three, which PK1's rules leave out, so the rule was never judged. The shots that hit read 27.3, 28.6, 29.9 (probe)
and 27.3, 28.6 (console) over a control of 26.

CF6 uses the same route (the probe's Spawn, Setv, FireAt, EfTrack and Remove; the hits script; resistance 0) with
5 shots a point instead of 3, and a point decided by its hits alone:

- a shot whose loss is below 1 missed (every candidate below is above 25);
- a point is judged with at least 2 hits; its value is the median of its hits; the hits must agree within 0.5 % of
  the median plus 0.011 (PK1's spread), and the victim's resistance must read back at 0 within 0.01;
- the perk must read as held (HasPerk 1) before each rank point (PK1's check).

Sequence: a control (none held); the perk given by the probe 1, 2, 3, 4 and 5 times, a point after each (ranks 4
and 5 are new points); one RemovePerk by the probe and a point (below); four more, a control; the console's
`addperk` twice, a point after each; the console's `removeperk` once and a point (below); once more, a final control.

Predictions after n gives, with L0 the run's first control and v(k) the entry of rank byte k:

| Reading | After n gives | n = 1 .. 5 with L0 = 26 |
| --- | --- | --- |
| `equal` (the engine's) | L0 v(n-1) | 27.3, 28.6, 29.9, 31.2, 32.5 |
| `same` | L0 v(0) | 27.3 at every n |
| `cumulative` | L0 v(0) ... v(n-1) | 27.3, 30.03, 34.53, 41.44, 51.80 |
| `none` | L0 | 26 |

A point agrees with a reading within 0.5 % of the prediction (at least 0.011), PK1's tolerance. The nearest two
readings at any judged point beyond the first are at least 1.3 apart (about 9 tolerances).

Decision: `confirmed` (equal) when at least 5 of the 7 rank points (5 probe, 2 console) are judged, every judged
point agrees with `equal`, and each of `same`, `cumulative` and `none` disagrees with at least one judged point;
`refuted` when any judged point disagrees with `equal`; else `inconclusive`. With a miss rate of 13 in 60 (PK1 on
this bench), the chance that a point has fewer than 2 hits of 5 is about 1 %.

### One removal (`perk_remove_one_takes_all_cf6_v1`, a first measurement)

PK1 reported, not judged: after 3 gives, one RemovePerk read 26, the perk gone, not one rank down. Readings, fixed
here: `gone` (L0) and `rank_down` (equal at one give fewer: L0 v(n-2)), at two points: after 5 probe gives and one
probe take (gone 26, rank_down 31.2 at L0 = 26), and after 2 console gives and one console removal (gone 26,
rank_down 27.3). Prediction: `gone`. Reading `gone` when both points are judged and fit only `gone`; `rank_down`
when both fit only it; `mixed` when one fits each; else inconclusive. `gone` confirms the prediction; `rank_down`
or `mixed` refutes it. Being the first judged measurement of this reading, a confirmation makes it `observed`.

Reported only: the controls after the takes and at the end (each predicted L0 under every reading).

## Part B: what a never-opened container's record fixes, and what is drawn (first measurement)

CF2's part A read the containers of the save's place: three listed their items (forms and counts equal to their
records' entries) and read above their records' sums, the only three holding armor with an object template. Two of
them read different totals on two runs (Windows 131.69 and 4256 against Linux 125.85 and 4205; Windows 1559.90 and
14716 against Linux 1608.55 and 15301); the third read the same (+23.0 and +413 on both). Roles: `t1` and `t2` (the
two that changed: 13 entries, all templated armor; 338 entries, 162 templated), `t3` (the third: 109 entries, 55
templated), `f1` (a control of the same place, 31 entries, none templated, read exactly at its sums by CF2 on both
platforms).

Reads, one probe call a batch: each container where it stands (InventoryNear, CF2's route); then 8 placed copies
of each templated container's base and 3 of the control's (InventoryPlaced: placed at the player, read after one
second, deleted); then each container where it stands again. A read is valid when answered and, for a standing read,
found at the record's own reference.

| Rule (first measurement) | Prediction | Decision |
| --- | --- | --- |
| `inventory_container_draw_kept_in_run_cf6_v1` | a standing container's two reads in one run agree (weight within 0.01, value exact) | confirmed when at least 3 of the 4 containers have both reads valid and all of those agree; refuted when any disagrees |
| `inventory_container_listing_fixed_cf6_v1` | every valid read of `t1`, `t2`, `t3` that lists (standing and copies) lists exactly the record's forms and counts | confirmed when at least 10 listings are judged and all agree; refuted when any differs (reads that list nothing are counted apart) |
| `inventory_container_template_drawn_per_reference_cf6_v1` | the 8 copies of `t1` and of `t2` read at least two different totals each (`per_reference`; `per_base`: all equal) | confirmed when both have at least 6 valid copies and read `per_reference`; refuted when either reads `per_base`; `t3` reported only |
| `inventory_container_fixed_only_copies_cf6_v1` | every valid read of `f1` (standing and copies) equals its record's sums (weight within 0.01, value exact) | confirmed when at least 4 are valid and all agree; refuted when any differs |

Together these separate the two parts: the record fixes which forms and how many (the listing), and the control's
totals; what is drawn is the templated items' share of the weight and value, drawn for each new reference and kept
within a run. Reported only: each copy's totals above the record's sums, and whether a standing read equals one of
CF2's two.

## What any outcome does

Part A's rank rule, judged at last, moves `perk_entry_rank_v1` to supported or refuted. Every other row above is a
first measurement: a confirmation enters the engine's registry as `observed` at most, never `supported`; a
refutation is reported with its numbers. Nothing in this file changes after the run.
