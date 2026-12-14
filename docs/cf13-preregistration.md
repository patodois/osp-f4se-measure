# CF13 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf13_design.py`, design version 1, design digest
`53da2d54856daf8b2332cf3a792901a9997a7b6ae8e0ab84b83327df13a29d19`), the analysis (`tools/analyze_cf13.py`) and the private input (`build/experiments/cf13.json`, SHA-256
`879df990dc7fc5026e40516347b2ace1fb48dcdbe02e9e880ea35a8820b3b3b3`).
Original code is MIT OR Apache-2.0. Each part is one run from the level-1 test save, never saved, on native Windows
(no translation layer), from a fresh checkout at the commit that holds this file: part V, then part E, in two
launches.

## Where the predictions come from

Every prediction is the engine's model (crates `fo4-vm`, modules `avstore`, `effects` and `perks`) for the rule
named, computed offline from the records the private input lists; no earlier reading of these points exists. AV1
(actor values), E1 (derived values), EF1 (effects) and PK1 (perks) measured the routes; CF13 runs them again at
bases, items, spells, values and levels that no earlier input named (every earlier private input was read for form
IDs and none of the tested points is among them; the actor values, the cure and the addiction spell are instruments
EF1 and AV1 already read). Probe functions and console commands are only ones earlier experiments used.

Tolerances: a base or a value read back within 0.001; a derived value or an XP total within 0.01; a condition or an
ability's actor value on a track within 0.01; a health total of an effect within 2.0 (EF1's: reads every 0.05 s, a
part-second at either end of a rate).

Protocol for every rule (EX1's, as CF9's and CF10's): a case is judged when its reads answer; `refuted` when at
least 2 judged cases disagree; `confirmed` when none disagrees and at least the minimum below is judged;
`inconclusive` otherwise (one disagreeing case is reported).

## Part V: actor values (one launch)

Route: from the level-1 save, `player.removeallitems`; Level; Values of the two resistances and of 8 unlisted actor
values; Placed of the relative-level bases listed for level 1; the probe's Change, each call alone in its batch, in
the order (luck set 6, damage 2, mod 3, restore 5, set 9; charisma set 4, damage 1); `player.setav` intelligence 6
and its Values; RewardXP 137 direct, 344 direct, 250 not direct, each alone; Level; then for each point (level,
endurance, agility, strength) in (44, 12, 13, 14), (60, 15, 11, 17), (68, 20, 16, 11), (80, 13, 19, 15),
(88, 18, 14, 20), (96, 11, 20, 12): `player.setlevel` and three `player.setav` in one batch, 3 s, the plugin's
snapshot (reported, never judged), Level, Values of the three attributes, health, action points and carry weight,
then Placed of the relative-level bases listed for that level. Blocks of at most 8 calls, each closed by a mark.

| Rule | Cases | Prediction (the engine's model) | Minimum judged |
| --- | --- | --- | --- |
| `av_base_avif_default_v1` | 8 actor values with a default other than 0 that neither the player's race nor its base lists (four addiction odds at -70, four others at 1 to 100), and the two resistances AV1 read at 5 and 10 | GetBaseValue is the AVIF's NAM0 | 6 |
| `av_level_relative_v1` | 25 reads of 10 untemplated bases with ACBS bit 7 (u16 at 6: 750, 1,000, 1,100, 1,500; floors 0 to 62; ceilings 0 to 99), at player levels where the product is whole | the player's level read times the u16 at 6 in thousandths, at least the u16 at 8, at most the u16 at 10 when not zero | 12 |
| `av_natives_store_v1` | 7 Change calls and 3 RewardXP calls | Change: value = base + modifier - damage, SetValue sets the base, DamageValue adds damage, RestoreValue removes damage down to none, ModValue moves the modifier, from the first call's before-triple (when it reads a value other than its base, the damage is unknown and the restore is left out); RewardXP: XP after = XP before + N (direct) or N (1 + 0.03 I) with I the intelligence read; the level after is the highest level whose total 200 (L - 1) + 75 (L - 1)(L - 2) / 2 the XP reaches, never below the level before | 8 |
| `av_player_derived_outside_e1_v1` | 6 points x 3 outcomes | GetBaseValue of health 80 + 5E + (L - 1)(2.5 + 0.5E), of action points 60 + 10A, of carry weight 200 + 10S, with L the level read and E, A, S the attributes' bases read | 12 |
| `av_set_by_caller_v1` | 6 levels and 18 attributes set by the console | Level reads the level set; GetBaseValue of each attribute reads the value set | 12 |

The two resistances: a base other than 0 after the inventory is emptied is left out and reported (a source other
than the worn items, not found offline); it neither confirms nor refutes.

## Part E: effects (one launch, the hit counter attached as EF1's)

Route: the hit counter attached and its 16 actor value slots set; `player.removeallitems`, the player's health base
1,000 and restored; a track of every slot. Then, each EfTrack call alone in its batch with EF1's margin of 6 s:

1. Layers. The six body conditions damaged by the console by 0, 20, 40, 60, 80 and 30; a 3 s track (drift); a spell
   whose entries on the six conditions are archetype 0, instant, magnitude 100, without flags 0x2 and 0x4, cast by
   the player at itself, tracked 4 s.
2. An ability (type 4) whose one entry is archetype 0 with flag 0x2, magnitude 1, on an actor value of default 0:
   AddSpell, RemoveSpell at 3 s, tracked 6 s; repeated after step 3.
3. Two items whose only entry is one magic effect (archetype 0, rate, 10 s, magnitudes 6 and 4.5 on health): each
   alone from health 300 below its base (tracked 14 s, the controls), then both 2 s apart in each order (16 s).
4. Another actor: one base of the first master placed by the console at the player, picked, emptied, health base
   500, restored, damaged by 300, adopted into slot 1; a 4 s track (drift); then on it an item consumed (rate 4 for
   10 s, 14 s), a spell cast (rate 100 for 1 s, 6 s) and the layers' spell cast (its health entry instant 9,999,
   4 s); the actor removed.
5. Last: an addictive item (odds +15 per dose; its addiction spell's agility effect read by HasMagicEffect) in
   EfDose mode 3, 4 calls of 10 cycles, each cycle the cure then doses until one is seen or 12.

| Rule | Cases | Prediction (the engine's model) | Minimum judged |
| --- | --- | --- | --- |
| `effect_change_damage_layer_v1` | the 6 conditions | after the cast, min(the value before the console's damage, the value before the cast + 100) | 4 |
| `effect_change_modifier_layer_v1` | the same 6 | after the cast, the value before the cast + 100 | 4 |
| `effect_addspell_ability_applies_v1` | 2 add-and-remove runs | held: the value before + 1, its base unchanged; after RemoveSpell: the value before | 2 |
| `effect_stack_other_source_add_v1` | 2 orders | the health before + 60 + 45 (both instances), at most the base; judged only when both controls agree with their own totals (60, 45) and every item was consumed (its count fell) | 2 |
| `effect_other_actors_v1` | 3 (item rate, spell rate, instant) | the health before + magnitude x duration (rates) or the base (instant), at most the base, as for the player | 2 |
| `effect_addiction_odds_fit_v1` | every dose of every cycle whose cure reads neither the spell nor the effect | a dose addicts (HasMagicEffect of the effect or HasSpell of the spell reads 1) with probability p = clamp(odds before / 65, 0, 1) | 25 cycles and 40 doses with 0 < p < 1 |

Layer cases with a drift (a condition moving more than 0.01 in the 3 s track) are left out. The two layer rules are
alternatives judged on the same reads. Other-actor cases are left out when the actor is not adopted, is dead, its
health moves more than 2.0 in the drift track, or (the item) its count does not fall.

Addiction: a dose seen only by the count's rise (EfDose stops the cycle there) is left out and reported: the count
may rise at the end of an earlier dose's effects. A disagreeing case is an impossible event (a dose seen at p = 0, or not seen at p = 1) or a value of p
with at least 5 doses whose count seen has an exact two-sided binomial p-value below 0.001. Reported, not judged: the
log-likelihood of the model and of EF1's logistic alternative (centre 33, scale 11) over the same doses, and a
99.9 % Clopper-Pearson interval per value of p.

## Rules of the batch not run, and why

| Rule | Why it is not run |
| --- | --- |
| `perk_effect_magnitude_consumed_v1` | every effect-magnitude entry (entry point 29) carries a condition tab run on 1 (the item or the effect), which the engine leaves open, so no number is predicted; and every item those entries reach with an entry the engine models was read before |
| `perk_effect_duration_consumed_v1` | the same for entry point 30 |
| `perk_fn_2_add_v1` | its entries are on points 29 and 30 only, each with a run-on-1 tab (open) |
| `perk_fn_14_multiply_one_plus_av_mult_v1` | its entries' run-on-1 tabs are open, and at any value of the actor value but 0 the duration is not whole (open); at 0 the rule cannot be told from its alternatives |
| `perk_tab_run_on_0_owner_v1` | every run-on-0 tab on a point the engine evaluates (22, 29, 30) also needs a run-on-1 tab (open), a condition function the engine does not evaluate (a random percent, an equipped item, an actor value), or a global no official plugin defines |
