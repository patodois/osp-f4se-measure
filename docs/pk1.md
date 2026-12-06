# PK1: the game's own perks

Original code is MIT OR Apache-2.0. Status: design 1 and its decision rules
were fixed before the first run (this file's first commit precedes every PK1
run); design 2 (below, "Design 2") was fixed after the first pilot, which
failed, and before any other run; design 3 (below, "Design 3") after the
second pilot, which failed too, and before any other run; design 4 (below,
"Design 4") after the third pilot, which ran whole, and before parts A, B and
C. The decision rules are design 1's, less the two item cases design 3 leaves
out. The design's SHA-256, `pk1_design.design_digest()`, and its version are
written in each run's plan.
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)) and DM1's second
script, `osp_hits`, which holds the actor values and actors the probe reads.
Records come from a private input, `build/experiments/pk1.json`, never from
this repository; perks, items and actor values appear here and in results by
their roles only.

No plugin of ours is loaded. Every perk is one of the game's own, given and
taken by the probe (`AddPerk`, `RemovePerk`, through `EfTrack`'s perk actions)
or by the console (`player.addperk`, `player.removeperk`, and `addperk` or
`removeperk` on the console's picked reference after `picklastref`). The
console also sets attributes and actor values (`setav`, `forceav`,
`restoreav`) and a global to a condition function's value (`set G to
player.getbasevalue AV`, `player.getvalue AV`). The probe reads actor values
with their base and percentage, HasPerk (on the player and on a placed actor),
an item's effect on rads, the XP reward (AV1's `RewardXP`), the attacker's hits
on the player (DM1's `Watch` and hit events) and the player's shots at a placed
actor (DM1's `FireAt`). No probe function is new.

## The pending rules and what decides them

The engine's pending perk rules (`spec/perks.md` and `spec/hypotheses.tsv` of
the engine, 22 rules) and the 10 items of its measurement request. Ordered by
how many rules one run's cases settle (part A: 14 rules, part B: 9, part C: 7;
several rules take cases from more than one part).

| Rule | Request item | Decided by the game's own perks? | Reads | Cases |
| --- | --- | --- | --- | --- |
| `perk_model_records_v1` | all | yes: every perk's entries predicted from its records | each case below | A `xp_a`, `item_mag_1`, `item_dur_1`; B `taken_mul_r0`; C `dealt_mul_r0` |
| `perk_entry_point_roles_caller_v1` | all | yes for the five numbers read: XP (index 22), item magnitude (29) and duration (30), damage dealt (35) and taken (36) | as above | as above |
| `perk_fn_3_multiply_v1` | 2, 3, 4 | yes | XP gain, rads total, hit loss, shot loss | A `xp_a`, `item_dur_1`; B `taken_mul_r0`; C `dealt_mul_r0`, `dealt_mul2_r0`, `dealt_both_r0` |
| `perk_entry_order_priority_v1` | 6 | yes, for set against multiply and add against multiply at different priorities | rads total and rate; hit loss; shot loss | A `item_mag_4_mul`, `item_mag_1_mul`; B `taken_set_mul_r0`, `taken_set_mul_late_r0`; C `dealt_set_mul_late_r0` |
| `perk_abilities_while_held_v1` | 1 | yes: archetype 0 entries on two actor values; removal of archetype 0 and 34 | value and base, before, held, after RemovePerk | A `ab0`, `set_ability`, `ab34_removed`, `life_held`, `req_own` |
| `perk_damage_dealt_before_resistance_v1` | 2 | yes: the player's shots at R 0 and 200, and a placed attacker's hits at R 50 | shot loss; hit loss | C `dealt_*_r200`; B `placed_r50` |
| `perk_fn_1_set_v1` | 3 | yes | hit loss, shot loss | B `taken_set_r0`; C `dealt_set_r0` |
| `perk_damage_taken_after_loss_v1` | 3 | yes | hit loss at R 50 | B `taken_mul_r50`, `taken_set_r50` |
| `perk_xp_gain_after_formula_v1` | 4 | yes | AV1's reward, Intelligence read | A `xp_a`, `xp_a_direct`, `xp_ab` |
| `perk_effect_magnitude_consumed_v1` | 5 | yes: an item's rads entry | rads total and rate | A `item_mag_1`, `item_mag_4` |
| `perk_effect_duration_consumed_v1` | 5 | yes | rads total and rate | A `item_dur_1` (design 3: not `item_mag_4`) |
| `perk_fn_2_add_v1` | 5 | yes | rads total and rate | A `item_mag_1`, `item_mag_4` |
| `perk_tab_run_on_0_owner_v1` | 5 | yes: entries whose tab run on 0 asks that the holder not hold a later rank | rads rate | A `item_mag_12` |
| `perk_entry_rank_v1` | 7 | yes | shot loss | C `rank_1` to `rank_3`, `rank_console_1`, `rank_console_2` |
| `perk_fn_14_multiply_one_plus_av_mult_v1` | 8 | yes: its actor value forced to 0 and to 50 by the console, read back | rads total and rate | A `item_dur_av_0`, `item_dur_av_50` |
| `perk_requirements_conditions_v1` | 9 | yes: AddPerk of perks whose level is above the player's, whose own conditions fail, or whose previous rank is not held, then HasPerk | HasPerk after the probe's AddPerk | A `req_mag_4`, `req_level`, `req_own`, `req_rank_before` |
| `perk_run_actors_v1` | 10 | yes: a placed attacker given a damage-dealt perk by the console (`picklastref`, then `addperk`) and by the probe | HasPerk of the actor; its hits on the player | B `placed_*` |
| `perk_ability_archetype_34_as_0_v1` | 1 | yes: two attributes and health | value and base held | A `ab34_held`, `life_held`, `req_own` |
| `cond_fn_277_base_actor_value_v1` | (1) | yes: the console's `getbasevalue` against `getvalue` while an archetype 34 ability holds, into a global | the global, after a sentinel | A `fn277` |
| `perk_fn_13_multiply_av_mult_v1` | (8) | yes: a damage-taken entry of a second master's perk, its actor value forced to two values and read back | hit loss at R 0 | B `taken_av_0`, `taken_av_1` |
| `perk_fn_5_add_av_mult_v1` | none | **no** (below) | | |
| `perk_fn_12_set_av_mult_v1` | none | **no** (below) | | |

## Parts

Each part is one run from the level-1 test save, never saved. Every probe call
is alone in its batch, and every console change is alone in its batch, each
followed by a wait longer than the call runs (one read, one batch). Every case
starts from a restored, read state: health restored, rads set to the
item cases' start and read, resistances forced and read back. Before every
item case and every exposure to hits, health and rads are read back (design 3).

| Part | What | Reads (design 4) | Expected minutes |
| --- | --- | --- | --- |
| P | the pilot, reported only: one case of each route (below) | 100 | 27 |
| A | the player alone: requirements, attributes set to 5, abilities, function 277, XP, the item cases | 92 | 26 |
| B | the attacker's hits on the player (60 s each), the placed attacker's perk | 84 | 35 |
| C | the player's shots (3 per case) at a placed actor; ranks | 105 | 19 |

The pilot: a requirement, the attributes, the archetype 34 ability with
function 277, an archetype 0 ability of a second master's perk, the XP reward
with one perk, four item cases (control, order, a multiply on the duration,
function 14 at 50), hits at R 0 and 50 with and without a multiplying perk, a
perk given by the console to the placed attacker, the player's shots at R 0 and
200 with a perk given by the console, and a rank given twice by the probe.

Order inside part A: requirements first, with the save's attributes at 1 (one
requirement is an own condition on an attribute); then the seven attributes
set to 5 by the console and read back (an attribute at 1 does not fall, EF1);
then the rest.

## Cases and decision rules

A case's candidates are named before the run, each a prediction computed from
the records in the private input with one rule changed. The engine's
candidate is the rule as written. A case **fits** a candidate when the read is
within tolerance of its prediction; a case is left out (with its reason) when a
check fails: a set value not read back, a perk not read as held before the
case, too few single hits, shots that disagree, an item still moving at the
end of its read.

A rule's verdict over its cases: **confirmed** when the only candidate every
case fits is the engine's; **corrected** when it is one same other candidate
(published with the model); **unexplained** when a judged case fits no
candidate (every candidate fails together; published with its numbers);
**inconclusive** otherwise. The pilot's verdicts are reported, never judged.

Tolerances: 0.5 % of the prediction, at least 0.011, for hit and shot losses
and levels (DM1); 2 plus 0.2 % for an item's total (EF1's totals were exact);
1.5 % for an item's rate (EF1's slopes within 0.05 %); 0.02 for an XP gain
(AV1: within the stored total's float precision); 0.1 for HasPerk.

The arithmetic of a number N under held entries e (point, function, value v,
priority p, rank r, tabs):

- function 1: N = v; function 2: N + v; function 3: N · v; function 13:
  N · (A · v); function 14: N · (1 + A · v), A the holder's value of the
  entry's actor value;
- the entries on one point apply one after another in ascending priority, then
  by the perk's key (plugin, then id), then by entry (`ascending`, the
  engine's); candidates `descending`, `multiply_first` (adds and sets after
  every multiply) and `set_add_first`;
- a tab run on 0 whose condition is false for the holder skips the entry
  (`holder`); candidate `ignored`;
- an entry whose rank byte is r applies while the holder's rank, counted from
  0 plus one per further AddPerk, equals r (`equal`); candidates `same` (the
  first AddPerk's rank stays), `cumulative` (ranks up to the holder's all
  apply), `none`;
- an item's magnitude M and duration T become M' and T' at points 29 and 30;
  its total is M' · T' (capped by the start, 500 rads in design 3), its rate
  M'. A case whose candidates' totals are all capped is told apart by the
  rate alone.

1. **Records and roles.** `perk_model_records_v1` and
   `perk_entry_point_roles_caller_v1`: one case per number (XP, magnitude,
   duration, damage taken, damage dealt) with one perk of function 3 or 2:
   candidates the engine's prediction and `none` (the number unchanged).
2. **Functions.** Function 3: candidates `multiply`, `add` (N + v), `set`
   (v), `none`; two multiplies at once (`dealt_both_r0`): `multiply` (the
   product) against `sum_of_excess` (N · (1 + Σ(v − 1))). Function 2: `add`,
   `set`, `multiply`, `none`. Function 1: `set`, `add`, `multiply`, `none`.
   Function 13 at A = two forced values: `times`, `one_plus`, `ignore_av`
   (N · v), `set_av` (A · v), `none`. Function 14 at A = 0 and 50: `one_plus`,
   `times`, `plus` (N + A · v), `none`. The damage cases are judged at the
   settled site (below).
3. **Magnitude and duration of a consumed item.** The item's rads entry,
   rads set to a start (500, as their base; design 4) and read; the read
   lasts past every candidate's end by at least 1 s. `applied` against `none`
   (the point's entries dropped). The total decides; the rate, where the
   effect lasts over 0.6 s, must also agree for a fit.
4. **Tabs run on 0.** Two ranks of one perk held at once, the lower rank's
   entry carrying a tab run on 0 that is false while the later rank is held:
   `holder` against `ignored`.
5. **Order.** Three item cases (an add at a higher priority than a multiply;
   a multiply on the duration with an add at a higher priority; an add and a
   multiply at one priority, decided by the perk key), two hit cases (a set
   with a multiply at a lower priority; a set with a multiply at a much higher
   priority) and one shot case (a set with a multiply at a higher priority).
   On the numbers read, every multiply has priority 0 or a priority above the
   adds', so `multiply_first` and `ascending` are told apart only by the set
   cases.
6. **Sites.** Damage taken, at R 50 (the control's loss L(R) read at R 0 and
   50 in the same run): `post` (the entries on the loss), `pre` (on the hit's D
   before the loss formula, D taken as L(0)), `pre_weapon` (on the weapon's
   base, D scaled), `none`. Damage dealt, the player's shots at R 200 (the
   control at R 0 and 200 in the same run; the factor f(R) = L(R) / (D ·
   m(D, R)) of DM1 read from it): `pre` (on D before the reduction), `mid` (on
   D · m), `post` (on the loss), `none`; a set separates `mid` from `post`. A
   placed attacker's hits at R 50 add a case when its perk changed them.
   **Settled sites.** The analysis judges the two site rules first, at the
   engine's sites; the other rules' damage cases are then predicted at the site
   each site rule settled (confirmed: the engine's; corrected: its model;
   otherwise those cases are left out). The XP reward's case in the records,
   roles and function 3 rules is used only when the XP rule confirmed the
   engine's model.
7. **XP.** AV1's reward of 20 not direct and direct, Intelligence 5 read:
   `after` (N (1 + 0.03 I) · Π v, direct N · Π v), `factor` (N (1 + 0.03 I +
   Σ(v − 1))), `not_direct` (the perk only on rewards not direct), `none`;
   with two perks also `sum_of_excess`. The control reward must follow AV1's
   formula first.
8. **Abilities.** The change of the value and of the base while held, from
   the read before: archetype 0, `modifier` (value by the signed magnitude,
   base fixed; the detrimental flag negates, EF1), `base` (both), `none`,
   `modifier_unsigned` for a detrimental entry; archetype 34: `as_0`, `base`,
   `none`. After RemovePerk: `gone` (back to the read before) against `stays`.
   `perk_abilities_while_held_v1` is confirmed only when both its halves are.
9. **Function 277.** With an archetype 34 ability held on an attribute (value
   and base apart), the console's `getbasevalue` into a global, after a −7
   sentinel was read: `base` against `value`; the case is left out unless the
   sentinel was read and the value and base were apart.
10. **Requirements.** HasPerk after the probe's AddPerk of a perk whose level
    is above the player's (the save's level 1), of one whose own conditions
    are false (an attribute at 1), and of a later rank with the earlier not
    held: `not_enforced` (1) against `enforced` (0 for a perk with a level or
    own conditions, 1 for one without).
11. **Rank.** A perk with one entry per rank on damage dealt, given once,
    twice and three times by the probe, then taken three times, then given
    twice by the console: `equal`, `same`, `cumulative`, `none`. Reported: the
    shots after each take and after the console's remove.
12. **A placed actor's perk.** The attacker given a damage-dealt multiply by
    the console (`picklastref`, `addperk`), HasPerk read by the probe, its hits
    at R 0 and 50; then removed by the console and read; then given and taken
    by the probe. `changes` (HasPerk follows; the hits change at the settled
    site; at R 0 there is no reduction, so either site gives one number)
    against `no_change`. Reported: the hits after the console's remove.

## Power

The separation of two candidates in a case is the distance of their
predictions in tolerances; a rule's power for a pair is the largest
separation any of its cases gives. On the private input (computed by the
analysis from the records, before any run), the engine's candidate against
the nearest other:

| Rule | Nearest other | Power (tolerances) |
| --- | --- | --- |
| requirements | enforced | 10 |
| abilities, archetype 0 held | base | 9 (one magnitude is small) and 91 |
| abilities, removal | stays | 9 to 1818 |
| archetype 34 as 0 | base | 182 |
| function 277 | value | 182 |
| XP after the formula | sum_of_excess | 5.8 (factor 28, not_direct 100, none 178) |
| function 3 | sum_of_excess | 20 (add 107, set 191, none 120) |
| function 2 | none | 67 (design 2: 175) |
| function 1 | add | 71 |
| function 13 | ignore_av, none | 100 |
| function 14 | plus | 41 |
| magnitude, duration | none | 107, 52 (design 2: 205, 125) |
| tabs run on 0 | ignored | 11, by the rate (design 2: 79) |
| order | multiply_first | 40 (descending, set_add_first 100); the item cases 2.7 by the rate |
| damage taken site | pre | 141 |
| damage dealt site | mid | 57 (post 89) |
| a placed actor's perk | no_change | 51 |
| rank | same | 17 (cumulative 27, none 26) |
| records, roles | none | 100 |

A game that follows one candidate gives reads within a fraction of a
tolerance of it (the earlier runs' residuals: DM1's losses within 0.005, EF1's
totals exact, AV1's rewards within float precision), so every pair above two
tolerances apart is told apart with certainty. The weakest single cases are
the tie case of the order rule (1.8) and the XP pair `after` against
`sum_of_excess` (5.8); the order rule takes its power from its other cases.

**The chance that every candidate fails together.** Two ways:

- The game follows a rule none of the candidates names (for example, entries
  in float arithmetic that rounds at each step, a perk that applies after a
  delay, or an entry with a condition the private input reads wrongly). The
  case then fits nothing and the rule is `unexplained`, published with its
  numbers. This is what the design is for; its chance is not a number we can
  give before the run. The rounding a float step adds is under 10⁻⁵ of a
  value, far inside the tolerances.
- A read goes wrong while the game follows a candidate. Each check that
  guards against it leaves the case out instead (a value not read back, a perk
  not read as held, a moving item, few hits, shots that disagree). The earlier
  runs' comparable reads had no misses: 24 of 24 shots (DM1), 8 of 8 rewards
  (AV1), every EF1 total; with no misses in n reads the chance per read is
  under 3/n at 95 %, and each PK1 case uses the median of 3 shots or of at least
  10 single hits, so one stray read does not move it.

The simulated games of `tests/test_experiment_pk1.py` (one following every
engine rule, one following another candidate in ten rules at once, one
enforcing requirements, one reading the value for function 277) give the right
verdict for every rule they vary; the one following other candidates also
settles the sites at `pre` and `post` and judges the other damage cases there.

## Not measured

- `perk_fn_5_add_av_mult_v1` and `perk_fn_12_set_av_mult_v1`. Every entry of
  the game's perks with function 5 or 12 on the five numbers PK1 reads has a
  tab run on 1 that names a creature weapon's keyword (the weapon of the
  hit). Only a creature's attack on the player, or a creature weapon fired by
  the probe, could reach them; neither is in this design.
- Tabs run on 1, 2 and 3 in general (the item or weapon, the target, the
  attacker's weapon). PK1's item cases use entries whose run-on-1 tab holds for
  the item's magic effect by its keywords, as the records read; whether the
  game reads that tab on the magic effect, the item or neither is not
  separated (an entry whose tab fails for the item is not given a case).
- The entry points PK1 does not read: VATS, barter, lockpicking, hacking,
  crafting, dialogue, carry weight, action point costs, every other index of
  the census. Each needs a read we do not have (a VATS hit chance, a price, a
  menu); none is in this design.
- Quest stage entries (PRKE type 0) and perk fragments (scripts on the perk):
  no case.
- `perk_entry_order_priority_v1` between `ascending` and `multiply_first` on
  the item's points: every multiply there has priority 0. The set cases of
  parts B and C separate them.
- Design 3: a duration above 500 rads' worth. The two duration perks together
  (`item_dur_12`: 600 or 900 rads) and a duration perk with a large magnitude
  (`item_dur_1_mag_4`: 1500 or 1833) reach 0 rads before the duration ends, so
  the duration is not read; the cases are left out, and `item_mag_4` judges
  the magnitude only.

## Design 2 (after the first pilot, before any other run)

The first pilot failed. The player died four times, each time when an item
case forced the rads, and the game reloaded its save each time; the harness
found the reload's snapshot only at the end. What we read from it:

- Setting an attribute recomputes health's base from Endurance: health set to
  5000 at the start read 105 after the attributes were set to 5 (and 115 while
  an ability raised Endurance by 2). Rads at the maximum health or above kill
  (EF1: the maximum is reduced by the rads). Design 1 set health before the
  attributes and forced the rads afterwards, without reading health in
  between: our fault.
- A reload ends the probe's log and drops the script instance attached to the
  player (`osp_hits`): every later probe call, the attacker's adoption and its
  removal among them, did nothing. The attacker placed by the console stayed;
  the second actor and the shots never came. These were consequences of the
  death, not separate faults.

Changes:

- Each item case sets health to 10,000 and restores it in the same console
  batch as the rads, before them; before the item cases, health is set again
  and read back (`items_health`). An item case whose health at its start is
  under twice the rads is left out.
- The player's state is read by the probe (`Status` of slot 0) after the item
  cases, after the hits and before the end; each probe `Remove` is followed by
  a `Status` read of its slot (empty after).
- The harness (`run_experiment.py`) stops a run from a save at the first
  snapshot it did not ask for (a save loaded again: a death or a reload), with
  the reason and the step, and sends nothing more. A failed PK1 run's probe
  log is still analysed: reported only, never judged, with the player's death
  events and the first read left unanswered.
- What the first pilot read before the death (reported, not judged): HasPerk 1
  after AddPerk of a perk above the player's level; the attributes read back
  at 5; an archetype 34 ability raised two attributes by its magnitude with
  the base fixed; function 277 read the base (5, the value 7); an archetype 0
  ability of a second master's perk raised its actor value with the base fixed
  and was gone after RemovePerk; the XP reward 23 (20 × 1.15) and 25.3 with
  one XP perk.

## Design 3 (after the second pilot, before any other run)

The second pilot failed too: the player died 0.4 s after the console forced
the rads to 2500, with health set to 10,000 and read back at 10,000 (rads 0)
four seconds before, and the game reloaded its save. The harness stopped at the
reload (design 2), 37 of 93 reads answered. What we read from it:

- Rads do not take an amount off health; they take a share of it. EF1 read
  them at a base of 1000 only (100 rads left a maximum of 900, 500 left 500),
  where an amount and a share agree. At a base of 10,000 an amount would have
  left 7500; the player died. So 1000 rads leave no health, whatever its
  value, and design 2's guard (health at twice the rads) was wrong. Our fault,
  in both pilots: the item cases forced 2500 rads so that every candidate's
  total (up to 1833 in part A) could be read before the rads reached 0.

Changes:

- The item cases start at 500 rads (`RADS_START`), half of the 1000 that
  kill and a value EF1's player lived at. A candidate whose total is above
  500 is cut at 0 and read by its rate. Two cases whose candidates differ only
  in a duration above 500 rads' worth are left out (Not measured).
- Before each item case the console sets the rads to 0 and health to 10,000,
  and the probe reads both back (`CASE_pre`); then the rads are forced. A case
  whose read-back is not rads 0 and a maximum health of at least 9900, or
  whose health is not above 0 with the rads, is left out.
- Before each exposure to hits the probe reads health and rads back
  (`CASE_pre`, reported with the case).
- `pk1_design.safety()` checks every part before it is built: rads only by
  `forceav`, at most 500; health never lowered by the console and never set
  under 1000; no kill; and one hit's loss, with every damage perk at its
  largest, under the 300 the hit guard keeps (DM1: 0.825 times the attacker's
  base damage; the private input gives 29.7). A design that fails is refused.
- What the second pilot read before the death (reported, not judged; the
  same cases as the first pilot, the same reads): HasPerk 1 after AddPerk of a
  perk above the player's level; the archetype 34 ability raised two attributes
  with the base fixed; function 277 read the base; the archetype 0 ability was
  gone after RemovePerk; the XP reward 23 and 25.3 with one XP perk.

## Design 4 (after the third pilot, before parts A, B and C)

The third pilot ran whole: 100 of 100 reads, no death, every read-back at its
value. Two routes failed; the rest read as designed (reported, not judged):

- **The rads never moved.** In the four item cases the rads read 500 with
  base 0 from the item's use to the end of the read, the use itself counted.
  EF1's item had lowered rads raised by another item (12 to 0 in 0.4 s). The
  console's `forceav` pins a value: the same run read the player's damage
  resistance forced to 0 at 0 throughout, over its base of 14 from the
  armour. Health with the rads read 5000 of a base 10,000 (a share; reported).
- **The shots hit nothing.** The probe's `FireAt` ran its 15 shots and the
  victim was in place, its resistance and health read back, but no shot
  lowered its health and `osp_hits` recorded no hit on it (DM1's part B: 63
  hits on the victim in 64 shots, from the same start). The pilot fired after
  part B's hits, which may have turned the player; why is not known.
- **Few single hits at R 50.** 8 in 20 s for the control (24 a minute), under
  the 10 a case needs; part B's 40 s would expect 16.

Changes:

- The item cases set the rads as their base (`setav`, 0 then 500) and restore
  their damage (`restoreav`), never `forceav`. Nothing else in the design
  raises them, so they never exceed the base; `safety()` refuses `forceav`,
  `modav` and `damageav` on the rads and a base above 500. The read-back before
  each case asks for rads within 0.5 of 0 (a lowered value left over would
  read below 0).
- The player is faced again (`setangle`) just before the victim is placed.
- Part B's exposures last 60 s.
- A point whose shots all read 0 is left out as "no shot lowered the victim's
  health (the route failed, not the formula)".

The route `setav` then the item is not yet read in the game; part A's first
item case (the control) reads it. If its rads do not move, every item case of
A is left out and the item rules stay inconclusive; nothing else in A depends
on it.

## What PK1 does not do

- No plugin of ours, no test record, no level other than 1 (the save's).
- The player's death is not tried; a hit case that brings health under the
  restore threshold is restored by `Watch` (DM1).
- The pilot's numbers are reported, never judged.
- Models found after seeing the data are reported, not judged.
