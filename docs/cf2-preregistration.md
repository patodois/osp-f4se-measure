# CF2 pre-registration: confirmation batch 2

Fixed on 2026-12-12, before the run sheet existed and before any CF2 run. This
file's SHA-256 is pinned in `tools/cf2_design.py` (`PREREGISTRATION_SHA256`);
the harness refuses to prepare a CF2 plan when the file differs, and the run
sheet names the same hash. The design is [cf2.md](cf2.md).

- Design: `cf2_design.VERSION` 1, `cf2_design.design_digest()` =
  `b21a9885095abc3762d2be8609fe450c954315e2874c7359f2f61f1160738063`.
- Private input `build/experiments/cf2.json` (records by role; never in this
  repository): SHA-256
  `8d5f8bdb8b6ff07bab586f59e5a62098ec4a1427947642ba9f1a4e2e5ab7924b`
  (pinned as `cf2_design.INPUTS_SHA256`).
- Engine predictions: osp-fo4 commit `88a0ac9` (branch `confirm-2`), tests in
  `crates/fo4-vm/src/tests/cf2.rs`, all passing:
  `confirm_batch_2_a_direct_gift_of_three_brings_three_draws_fixed_before_the_run`,
  `confirm_batch_2_first_gave_over_six_single_form_entries_fixed_before_the_run`
  and `confirm_batch_2_containers_never_opened_fixed_before_the_run`. They run
  the engine's inventory model (`invstore::Inventories`: `add`, `count`,
  `carried_weight`, `held_value`) over synthetic records shaped like this
  batch's points (an ammunition list of 3 to 7 given 1 and 3 units; a use-all
  list of maximum count 4 over six single-form entries, the first always
  giving and five with LVLD 50; containers never opened with and without a
  leveled list) and check the engine's frequencies against the exact numbers
  below within five standard errors over 4,000 seeds.
- The per-point numbers below are exact distributions computed by
  `tools/analyze_cf2.py` from the pinned input with AM1's evaluator
  (`analyze_am1.Lists`, IT1's corrected rules: byte 10 as a chance of none up
  to 100, LVLG replacing LVLD; LVLM variant `first_gave`), the same model the
  engine implements; the fixed sums are count times the record's weight and
  value read with the engine's layout (`fo4_plugin::items::value_weight`: DATA
  value i32 and weight f32; ALCH weight in DATA and value in ENIT), summed in
  double precision. Nothing here was read from the game.
- Game: 1.10.163.0, the seven official masters in the bench's load order
  (indexes in the private input), F4SE 0.6.23, native Windows, the level-1
  test save, never saved.

## Why these points are new

- IT1 (`results/it1-windows-2026-12-05.json` at 073b9cd, SHA-256
  `0f97beca10000291c0d0bebc5f0944ea9128f22af1b73d01199414f56b35f472`) read
  three containers of the save's place: two with fixed entries only (the rule's
  data: weights 0 and 3850, values 1500 and 52000) and one already opened,
  whose sums it did not judge. It read no other container of that place and no
  persistent container in an unloaded place. None of `near_1` to `near_19` or
  `ref_1` to `ref_7` is one of them, nor named by any earlier input (IT1, C1,
  AL1, AV1, DM1, EF1, PK1, AM1, CF1).
- AM1 (`results/am1-windows-2026-12-06.json` at f7e6b98, SHA-256
  `3ca895fdc079605d996dde37e298265f5db9a2e8cfff5eab54e366ae37a0442a`) gave
  weapons directly 1 and 2 units; none of `w000` to `w002` was given there, by
  DM1 or by CF1. One of them is named by no earlier input; the other two were
  fixed entries of the save place's weapon container that IT1 listed (never a
  gift into an empty holder). No earlier run gave any weapon 3 units.
- AM1 drew four use-all lists with a maximum count, two of them within the
  first-gave scope (maximum count 1 over single items, and the list C1
  drew: `results/c1-windows-2026-12-05.json` at 19f361a, SHA-256
  `6121d3c5cf9053db135f0196363e30a985c211baa3e8d86925e49880dc5509d3`). `lvlm_1` to
  `lvlm_3` are named by no earlier input; `lvlm_4` and `lvlm_5` were cases of
  AM2's design (harness commit a9555d9, 2026-12-06, private input SHA-256
  `d771953c1d3d614f9a4dfb379d616d991824dca983fadbb24d9d29d807e90668`), whose
  two attempts on 2026-12-07 stopped before the save loaded and left no probe
  log: no data exists on them.
- CF1 (`results/cf1-windows-2026-12-12.json` at 263d65e, SHA-256
  `1848557be45b4989f2f12117a2975d3475d2637d90487093ab59ee32560a5055`) read no
  inventory.

Roles: `near_1` to `near_19`, containers of the save's place, found by base and
record position (plugin index in the table: 0 the first master); `ref_1` to
`ref_7`, persistent containers of the first master, read by reference ID, each
holding fixed entries and leveled lists whose every item is worth more than 0;
`w1` to `w3` (items `w000` to `w002`), playable templated weapons whose
ammunition list has flags 3 (all levels, each count a draw), no LVLM and no
global, with five entries of 3, 4, 5, 6 and 7 of the weapon's own ammunition;
`lvlm_1` to `lvlm_5`, use-all lists with LVLM within the first-gave scope:
`lvlm_1` to `lvlm_3` (LVLM 4) a list that always gives one form, then five
lists of one form each with LVLD 50; `lvlm_4` and `lvlm_5` (LVLM 3) five
single-form entries.

## Rule 1: `inventory_unopened_container_sums_it1_v1`

As registered: "A placed container never opened weighs (GetInventoryWeight)
and is worth (GetInventoryValue) the sums of count times the record's weight
and value over its record's fixed entries; the model reports these sums
(Inventories::carried_weight, held_value)."

### Containers with fixed entries only (judged against the rule)

Prediction: weight and value read equal the record's sums:

| Container | Plugin index | Entries | Predicted weight | Predicted value |
|---|---|---|---|---|
| near_1 | 6 | 109 in 109 | 1070.6000 | 6113 |
| near_2 | 6 | 21 in 21 | 0.0000 | 500 |
| near_3 | 6 | 2 in 2 | 0.0000 | 1 |
| near_4 | 6 | 35 in 35 | 27.6000 | 803 |
| near_5 | 6 | 8 in 8 | 10.0000 | 77 |
| near_6 | 6 | 84 in 84 | 42.0000 | 1221 |
| near_7 | 6 | 31 in 31 | 13.7500 | 76 |
| near_8 | 1 | 13 in 13 | 101.0000 | 1297 |
| near_9 | 1 | 3 in 3 | 0.0000 | 0 |
| near_10 | 1 | 4 in 4 | 0.0000 | 4 |
| near_11 | 1 | 20 in 1 | 2.0000 | 960 |
| near_12 | 1 | 1600 in 320 | 800.0000 | 73700 |
| near_13 | 1 | 1 in 1 | 0.0000 | 300 |
| near_14 | 1 | 7 in 7 | 3.5000 | 157 |
| near_15 | 0 | 338 in 338 | 1432.2000 | 13360 |
| near_16 | 0 | 278 in 278 | 0.0000 | 11607 |
| near_17 | 0 | 147 in 147 | 1.2000 | 1306 |
| near_18 | 0 | 573 in 572 | 701.2500 | 11444 |
| near_19 | 0 | 36400 in 182 | 16200.0000 | 1218000 |

Weights are compared within 0.01 + 1e-5 x the predicted weight (a sum of
single-precision weights); values exactly (the read is rounded to a whole
number). Judged: a container `InventoryNear` found (within 100 units of the
record's position) whose reference is the record's own (its load-order form
ID), with an `inventory` line answered. The listing is reported, not judged
(IT1 found the script extender lists no form for a container never opened).
Refuted: any judged container whose weight or value differs. Confirmed: none
differs and at least 15 of the 19 are judged. Otherwise inconclusive. `near_9`
predicts 0 and 0 (its entries are weightless and worthless), which an empty
container would also give; it is judged like the others.

### Containers with leveled lists (two readings fixed before the run)

The rule as registered speaks of the fixed entries only; the engine's start
model (`inventory_unopened_container_counts_v1`, pending) draws a container's
leveled lists when the run first asks about it, and its `carried_weight` and
`held_value` then include the draw (engine test
`confirm_batch_2_containers_never_opened_fixed_before_the_run`). Each of
`ref_1` to `ref_7` is read once (`Inventory` by reference ID):

| Container | Fixed weight | Fixed value | List entries | Most the lists add (weight, value) | P(lists give nothing) |
|---|---|---|---|---|---|
| ref_1 | 1.4000 | 17 | 7 | 21.0000, 1170 | 0 |
| ref_2 | 3.0000 | 10 | 17 | 28.0000, 678 | 0 |
| ref_3 | 5.0000 | 13 | 52 | 441.1450, 7927 | 0 |
| ref_4 | 3.5000 | 85 | 1 | 0.0000, 390 | 0 |
| ref_5 | 5.1540 | 71 | 3 | 2.1000, 400 | 0 |
| ref_6 | 0.8000 | 390 | 3 | 2.1000, 400 | 0 |
| ref_7 | 0.5000 | 240 | 7 | 15.1000, 668 | 0 |

- Reading `fixed sums` (the rule as registered extends to lists): weight and
  value equal the fixed sums above (same tolerance).
- Reading `lists drawn` (the engine's model): with a listing, it holds the
  fixed entries with at least their counts, at least one more item, every
  extra item one the container's lists can give, and the weight and value read
  are the listing's sums (count times the record's weight and value, same
  tolerance); with no listing (the script extender's blind listing), the value
  read is above the fixed value and at most the fixed value plus the most the
  lists add, and the weight within the fixed weight and the fixed weight plus
  the most the lists add (same tolerance). The two readings exclude each
  other: under `lists drawn` the value exceeds the fixed value.

Judged: a container whose `inventory` line is answered with a listing or the
blind marker. Verdict over the judged: `fixed sums` when every judged
container agrees with it, `lists drawn` when every one agrees with that,
`mixed or neither` otherwise, `inconclusive` when fewer than 5 of the 7 are
judged. `fixed sums` leaves the rule as registered standing for containers
with lists and refutes the engine's draw at the first ask for weight and value;
`lists drawn` refutes the rule as registered for containers with lists (its
scope is then the fixed-only containers) and agrees with the engine; any rule
written from either outcome is a new `observed` rule. `mixed or neither` is
unexplained and refutes nothing by itself. The persistent containers' places
were never loaded in this save; a container the game filled earlier (a vendor
chest reset by its quest) still reads as `lists drawn`.

## Rule 2: `inventory_weapon_ammo_direct_one_draw_am1_v1`

As registered: "With --item-weapon-ammo-list, a weapon given directly (AddItem
to a container, the player or an actor; a container record's own entry)
brings one draw of its ammunition list per unit given (a gift of 2, two
independent draws)."

Prediction: a gift of N units brings N independent draws of the weapon's
ammunition list (`k=N`), each 3 to 7 of the weapon's own ammunition with
probability 1/5. Total ammunition of a gift, exact:

| Case | Units | Predicted total ammunition (k = units) | Mean |
|---|---|---|---|
| w1_c1 | 1 | 3: 1/5, 4: 1/5, 5: 1/5, 6: 1/5, 7: 1/5 | 5 |
| w1_c3 | 3 | 9: 1/125, 10: 3/125, 11: 6/125, 12: 2/25, 13: 3/25, 14: 18/125, 15: 19/125, 16: 18/125, 17: 3/25, 18: 2/25, 19: 6/125, 20: 3/125, 21: 1/125 | 15 |
| w2_c1 | 1 | 3: 1/5, 4: 1/5, 5: 1/5, 6: 1/5, 7: 1/5 | 5 |
| w2_c3 | 3 | 9: 1/125, 10: 3/125, 11: 6/125, 12: 2/25, 13: 3/25, 14: 18/125, 15: 19/125, 16: 18/125, 17: 3/25, 18: 2/25, 19: 6/125, 20: 3/125, 21: 1/125 | 15 |
| w3_c1 | 1 | 3: 1/5, 4: 1/5, 5: 1/5, 6: 1/5, 7: 1/5 | 5 |
| w3_c3 | 3 | 9: 1/125, 10: 3/125, 11: 6/125, 12: 2/25, 13: 3/25, 14: 18/125, 15: 19/125, 16: 18/125, 17: 3/25, 18: 2/25, 19: 6/125, 20: 3/125, 21: 1/125 | 15 |

Alternatives, each an exact distribution from the same list: `k=0` to `k=6`
(K independent draws whatever the units) and `k=1 times 2`, `k=1 times 3`
(one draw counted 2 or 3 times). A draw is valid when the holder's listing
after the gift has every count above 0 and no form the input does not name;
the outcome is the ammunition of the listing (AMMO forms). Test: AM1's
`ordered_goodness` (outcomes sorted by total, cut into contiguous bins of at
least 5 expected, chi-square, P_MIN 0.001; an outcome of probability 0
rejects). Judged: a case with at least 30 valid draws, no unknown form, and the
player at level 1 at the call's start and end. Refuted: the prediction
rejected in any judged case. Confirmed: rejected in none, at least 4 of the 6
cases judged with at least 2 of them gifts of 3, and every alternative that
differs from the prediction rejected in at least one judged case of each
units count. Otherwise inconclusive. The weapon units the holder lists are
reported, not judged.

## Rule 3: `inventory_leveled_max_count_first_gave_am1_v1`

As registered: "LVLM M on a use-all list whose entries may give nothing, when
every eligible entry gives at most one form (...) and, with M above 1, no two
entries but the last can give the same form, rolls each eligible entry's
chance of nothing in record order and keeps the first M entries that gave
something (the others are not given)."

Prediction: one draw of each list follows `first_gave`'s exact distribution
(AM1's evaluator; the engine's model, engine test
`confirm_batch_2_first_gave_over_six_single_form_entries_fixed_before_the_run`):

| Case | M | Entries | Outcomes | Items a draw under first_gave | TV to ignored, first, pick_first, cap_after, first_passed |
|---|---|---|---|---|---|
| lvlm_1 | 4 | 6 | 26 | 1: 1/32, 2: 5/32, 3: 5/16, 4: 1/2 | 0.188, 0.656, 0.479, 0.129, 0.656 |
| lvlm_2 | 4 | 6 | 26 | 1: 1/32, 2: 5/32, 3: 5/16, 4: 1/2 | 0.188, 0.656, 0.479, 0.129, 0.656 |
| lvlm_3 | 4 | 6 | 26 | 1: 1/32, 2: 5/32, 3: 5/16, 4: 1/2 | 0.188, 0.656, 0.479, 0.129, 0.656 |
| lvlm_4 | 3 | 5 | 12 | 2: 12/25, 3: 13/25 | 0.080, 1.000, 0.684, 0.040, 0.078 |
| lvlm_5 | 3 | 5 | 66 | 1: 81/256, 2: 27/64, 3: 67/256 | 0.051, 0.410, 0.421, 0.032, 0.410 |

(TV: total variation distance between `first_gave` and each alternative.)
Alternatives: `ignored` (LVLM has no effect), `first` (the first M entries in
record order), `pick_first` (M entries chosen uniformly, then rolled),
`cap_after` (every entry rolled, M of those that gave kept uniformly) and
`first_passed` (an entry takes a place when its own roll passes, even if its
list then gives nothing). A draw is valid as in rule 2; the outcome is the
listing's forms and counts. Test: IT1's `goodness` (outcomes of expected count
5 or more alone, the rest pooled; chi-square; P_MIN 0.001; an outcome of
probability 0 rejects). Judged: a list with at least 30 valid draws, no unknown
form, and the player at level 1. Refuted: `first_gave` rejected in any judged
list. Confirmed: rejected in none, at least 4 of the 5 judged, and each of
`ignored`, `first`, `pick_first` and `cap_after` rejected in at least one
judged list (or the same distribution as `first_gave` in every judged one).
Otherwise inconclusive. `first_passed` is reported (rejected or not).

## Power, computed before the run

`analyze_cf2.power` (seeded, `tools/analyze_cf2.py`) draws 200 outcomes a case
from the prediction (or from an alternative) and applies the decision rules
above. With every prediction true (2,000 simulated runs), the share of runs in
which each case keeps the prediction and rejects each alternative:

| Case | Keeps the prediction | Rejects ignored, first, pick_first, cap_after, first_passed |
|---|---|---|
| lvlm_1 | 0.9985 | 1.000, 1.000, 0.340, 0.802, 1.000 |
| lvlm_2 | 0.9985 | 1.000, 1.000, 0.337, 0.818, 1.000 |
| lvlm_3 | 0.9985 | 1.000, 1.000, 0.339, 0.812, 1.000 |
| lvlm_4 | 0.9985 | 1.000, 1.000, 1.000, 0.135, 0.070 |
| lvlm_5 | 0.9985 | 0.002, 1.000, 1.000, 0.002, 1.000 |

- Ammunition cases (each keeps the prediction): `w1_c1` 0.9995, `w1_c3`
  0.9995, `w2_c1` 0.9995, `w2_c3` 1.0000, `w3_c1` 0.9995, `w3_c3` 0.9985;
  every alternative is rejected in every simulated run of every case.
- Batch verdicts with the predictions true (`power(inputs, runs=2000,
  seed=12)`): ammunition confirmed 1,993, refuted 7; lists confirmed 1,974,
  inconclusive 11 (`cap_after` rejected in none of `lvlm_1` to `lvlm_3`),
  refuted 15.
- Batch verdicts with an alternative true everywhere (500 runs each; seed 13
  for the ammunition, 14 for the lists): `k=0`, `k=1`, `k=2` and `k=1 times
  N` refuted 500 of 500; `ignored`, `first`, `pick_first`, `cap_after` and
  `first_passed` refuted 500 of 500. The private notes keep the scripts that
  produced these numbers.

So, with the predictions true, a whole batch is wrongly refuted in about 0.4 %
(ammunition) and 0.8 % (lists) of runs, from the per-case false rejections at
P_MIN 0.001 over many cases and bins; with any alternative true, the batch is
refuted in every simulated run.

## After the run

A refuted rule is not corrected by this batch: a rule written from CF2's data
is a new `observed` rule. A run that fails (the harness exits non-zero) is not
judged; its analysis is reported only. Anything added to the analysis after a
run is labelled "reported, not judged".
