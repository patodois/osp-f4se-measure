# CF23 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf23_design.py`, design version 1, design digest
`939297a3328d4df2ca828e9649f84ddc921e223ff92233e63f594a169c264bbc`), the analysis (`tools/analyze_cf23.py`, which uses PK1's reader and item arithmetic in
`tools/analyze_pk1.py`) and the private input (`build/experiments/cf23.json`, PK1's input, SHA-256
`dece706d414dc9326ad335a5dc2420fab90f194f3615eafcee703e701e55e2a3`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file, with the probe and the hit counter
pinned in the run sheet.

## Why, and the route

PK1's nine item cases (a consumed item's rads entry, 60 a second for 5 s, under magnitude and duration perks) were
all left out: its rads were forced (`forceav`, third pilot) or set as the base (`setav`, part A), and the item lowered
neither. EF1 read the same kind of entry lower rads that another item had raised (the value moved, the base did not:
its modifier layer), and its case 10 raised rads with the console's `modav` the same way. CF23 runs PK1's cases
unchanged, with the rads raised by `player.modav` of 500 before each case. This route is an assumption backed by
those reads, and the run checks it before it goes on:

- **The control first.** The item alone, tracked 9 s. The run stops unless its rads fell at least 250
  (`assert_value`, `min_fall`).
- **Clearing doses after every case.** With every perk taken, two more doses of the item (the second 5.5 s after the
  first, 600 in all), tracked 12 s; the run stops unless the rads end within 1 of 0 (`assert_value`, `max_end` 1 and
  `min_end` -1). After the control the doses remove up to 600 from 200: an end below 0 there means the rads do not
  stop at 0. The predictions below cut a total at the 500 the case starts from, so the run stops before any of them.

Each case: health restored (set once to 10000 at the start); for the function 14 cases, its actor value forced to 0
or 50; a read-back (health, rads, endurance); `modav` of 500 on the rads; the perks given by the probe (AddPerk, one
call each, HasPerk read after); the item consumed by the probe and the rads, health and function 14's actor value
tracked; the perks taken; the clearing doses, tracked and checked.

## The points

PK1's roles and their entries in the first master, read by our record reader (`docs/pk1.md`, Roles). The item's
entry: rads down, 60 a second for 5 s. Entries on point 29 (magnitude) and 30 (duration) that hold for the item
(a tab run on 1 that names the item's keyword holds; one that names another item's does not):

| Role | Entries that hold for the item |
| --- | --- |
| mag_1 | +20 on the magnitude (function 2, priority 0), with a tab run on 0 false while mag_2 is held |
| mag_2 | +60 on the magnitude (function 2, priority 0) |
| mag_4 | +273.34 on the magnitude (function 2, priority 2), -2 on the duration (function 2, priority 4) |
| mag_mul | x1.05 on the magnitude (function 3, priority 0) |
| dur_1 | x1.5 on the duration (function 3, priority 0) |
| dur_av | the duration times 1 + 0.01 x its actor value (function 14, priority 0) |

Ties of priority go by perk (plugin, then ID) and entry, ascending; for mag_1 and mag_mul at priority 0 the order is
mag_1 first.

## Rules and predictions

Total removed (rate x duration, cut at 500) and rate, per candidate; the engine's model first.

| Case (perks held) | Rule | Candidates: total (rate) |
| --- | --- | --- |
| item_control (none) | the gate | 300 (60) |
| item_mag_1 (mag_1) | `perk_effect_magnitude_consumed_v1` | applied 400 (80); none 300 (60) |
| item_mag_1 | `perk_fn_2_add_v1` | add 400 (80); set 100 (20); multiply 500 (1200); none 300 (60) |
| item_mag_4 (mag_4) | `perk_effect_magnitude_consumed_v1` | applied 500 (333.34); none 180 (60) |
| item_mag_4 | `perk_fn_2_add_v1` | add 500 (333.34); set 0; multiply 0; none 300 (60) |
| item_mag_12 (mag_1, mag_2) | `perk_tab_run_on_0_owner_v1` | holder 500 (120); ignored 500 (140) |
| item_mag_4_mul (mag_4, mag_mul) | `perk_entry_order_descending_outside_pk1_v1` | descending 500 (350.007); ascending 500 (336.34); descending_ties_reversed 500 (350.007); multiply_first 500 (336.34) |
| item_mag_1_mul (mag_1, mag_mul) | `perk_entry_order_descending_outside_pk1_v1` | descending 420 (84); ascending 420 (84); descending_ties_reversed 415 (83); multiply_first 415 (83) |
| item_dur_1 (dur_1) | `perk_effect_duration_consumed_v1` | applied 450 (7.5 s); applied_floor 420 (7 s); applied_up 480 (8 s); none 300 |
| item_dur_av_0 (dur_av, value 0) | `perk_fn_14_multiply_one_plus_av_mult_v1` | one_plus 300; times 0; plus 300; none 300 |
| item_dur_av_50 (dur_av, value 50) | `perk_fn_14_multiply_one_plus_av_mult_v1` | one_plus 450 (7.5 s); times 150 (2.5 s); plus 330 (5.5 s); none 300 |

Candidates: `applied` and `none` (the entry point changes the number or not); for function 2, `add` (the engine),
`set`, `multiply`; for the tab, `holder` (a tab run on 0 is evaluated on the holder: false while the next rank is
held, the entry skipped; the engine) and `ignored`; for the order, `descending` (descending priority, ties ascending
by perk and entry: the engine, as `perk_entry_order_descending_pk1_v1` measured), `ascending`,
`descending_ties_reversed` (ties descending too) and `multiply_first`; `set_add_first` is left out, refuted by PK1's
taken-damage case (a set of 12 at priority 1 with x1.2 at priority 100 read 12, where it gives 14.4). For function 14,
`one_plus` (the engine), `times` (the value times the actor value times the float), `plus` (the value plus the actor
value times the float), `none`. The engine leaves a duration that is not whole seconds open: `applied` keeps 7.5 s,
`applied_floor` and `applied_up` round it down and up.

## Decision

A case is read as PK1 reads it (`docs/pk1.md`, Decision): the rads at the start within 1 of 500; the read-back before
it with rads within 0.5 of 0 and health's maximum at least 99 % of 10000; health above 0 with the rads; the last
change at least 1 s before the track ends; function 14's actor value read back within 0.01 of the asked value; each
perk of the case read as held (HasPerk 1) before it. The total removed is the start less the end; a candidate fits
when it is within 2 + 0.2 % of the prediction and, where the rads moved for more than 0.6 s, its rate is within
1.5 % of the slope read. Version 1 of CF23: a case whose rads never moved is read as a total of 0 when the item's act
line shows it was added and used (PK1 left such a case out). No case is judged unless the gate held: the control's
total within 2 + 0.2 % of 300 and its clearing ending within 1 of 0.

Verdicts per rule over its judged cases (PK1's): `confirmed` when the engine's candidate is the only one that fits
every case; `corrected` when exactly one other candidate does (the measured model); `unexplained` when a case fits
none; `inconclusive` when none is judged, or several candidates fit every case, or the cases fit different ones.
Two rules differ:

- `perk_effect_duration_consumed_v1`: `confirmed` when every candidate that fits the case is an `applied` one (the
  entry point changes the duration); the rounding read is reported (`applied`, `applied_floor` or `applied_up`).
- `perk_fn_14_multiply_one_plus_av_mult_v1`: predicted at the rounding the duration case read when it read exactly
  one; otherwise its cases are left out (the rounding is not settled).

Time: 73 probe calls, 76 console batches, 11 minutes of waits; expected 1533 seconds (26 minutes) = waits + batches x
8 s + 300 s for the launch. Each early check waits at most 30 s for its track's last line.

## What any outcome does

A confirmation moves the rule to `supported` in the engine's registry, for the item, the entries and the values read
here. A corrected or unexplained rule is reported with its numbers; it stays pending until the measured model is
registered as its own rule. A run stopped by an early check, or one that fails, is not judged, and the route's
failure is reported (the control's fall, or the clearing's end). Nothing in this file changes after the run.
