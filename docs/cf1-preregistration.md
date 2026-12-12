# CF1 pre-registration: confirmation batch 1

Fixed on 2026-12-12, before the run sheet existed and before any CF1 run. This
file's SHA-256 is pinned in `tools/cf1_design.py` (`PREREGISTRATION_SHA256`);
the harness refuses to prepare a CF1 plan when the file differs, and the run
sheet names the same hash. The design is [cf1.md](cf1.md).

- Design: `cf1_design.VERSION` 1, `cf1_design.design_digest()` =
  `989e826a1fd11b804988168c84a64a623d693c47556b02f0fdfd51775a51deaf`.
- Private input `build/experiments/cf1.json` (records by role; never in this
  repository): SHA-256
  `5e92b843c95f656f18126bc929375388ef5b00e33d1eacc1e3df0cb7ef34445c`
  (pinned as `cf1_design.INPUTS_SHA256`).
- Engine predictions: osp-fo4 commit `664c3da` (branch `confirm-1`), tests
  `confirm_batch_1_relative_750_levels_fixed_before_the_run`
  (`crates/fo4-vm/src/tests/avs.rs`) and
  `confirm_batch_1_energy_multipliers_fixed_before_the_run`
  (`crates/fo4-vm/src/tests/damage.rs`), both passing; the harness computes the
  same numbers (`cf1_design.relative_level`, `cf1_design.energy_multiplier`;
  `tests/test_experiment_cf1.py`, `test_predictions`).
- Game: 1.10.163.0, first master only, F4SE 0.6.23, native Windows, a level-1
  test save, never saved.

Roles: subjects `s1` to `s5` (untemplated human bases, no scripts, aggression 0,
none of them read by C1 or AV1; `s1`, `s2`, `s4` male, `s3`, `s5` female; `s5`
lists no faction, `s4` has a crime faction); places `p1` (subjects `s1` to `s3`)
and `p2` (`s4`, `s5`), interior cells whose location has a parent and a
grandparent and no further parent; factions `u1`, `u2` (listed by no subject,
nor its crime faction); keywords `own` (per subject, in its base's own list and
not its race's), `race_only` (in the race's list, in no subject's own list),
`none` (in neither); relative bases `r1` to `r11` (untemplated, no scripts,
relative flag set, level word 750, bounds 0 and 0); weapons `energy` (typed
energy amount T = 24, base damage 0) and `energy_alt` (T = 21, base damage 0).

## Why these points are new

- C1 (`results/c1-windows-2026-12-05.json` at 19f361a, SHA-256
  `6121d3c5cf9053db135f0196363e30a985c211baa3e8d86925e49880dc5509d3`) read
  function 359 in one place, whose own location and parent are not `p1`'s or
  `p2`'s; it read 73 against one unlisted faction, and 560 and base HasKeyword
  against one race-only keyword and one keyword nothing gives, all different
  from `u1`, `u2`, `race_only` and `none`, on six subjects none of which is
  `s1` to `s5`. It never read a base's HasKeyword for a keyword the base's own
  list holds. The grandparent is the same location as C1's (every location
  chain three deep in the first master ends in the same root), read now from
  two other chains; `p2`'s parent is the location C1 read as unrelated (0, from
  another chain), read now as a parent.
- AV1 (`results/av1-windows-2026-12-05.json` at a156b5d, SHA-256
  `e8efd48d2762e41c74bff6ce6b589af3ba8e61fcf8b379f91cab9706f3419824`) read
  relative levels at player levels 1 to 12, 20, 30, 50, 75 and 100, of bases
  none of which is `r1` to `r11`. No untemplated base of the first master has a
  relative word below 1000 other than 750 with bounds 0 and 0, so "other level
  words" cannot be read for the zero rule; the new points are other bases at
  level 1, and other player levels (13, 17, 26) for the floor rule.
- DM1 (`results/dm1-windows-2026-12-06.json` at 5f2c8f7, SHA-256
  `10288e97f80ea91d086c855a870f62b86535888eccb09ed6803b060c1ec67d7b`) shot
  `energy` at energy resistance 0, 10, 50 and 100 and at physical resistance 50
  with energy 0. It never fired `energy_alt`, nor set energy resistance 2, 25,
  75, 300 or 20,000, nor physical resistance 100 or 200 with an energy weapon.

## Rule 1: `cond_fn_359_parent_grandparent_c1_v1`

As registered: "With --cond-fn-359-parents (with --cond-fn-359; off by default),
function 359 is 1 when the location its parameter names is the current
location, its parent or its grandparent (PNAM); a location further up the chain
stays undetermined; one not in the chain is 0."

Prediction, for the player and each placed subject in `p1` and `p2`, on both
routes (console function 359; Papyrus `IsInLocation`):

| Location | Predicted |
|---|---|
| own (the cell's location) | 1 |
| parent | 1 |
| grandparent | 1 |
| unrelated (the other place's own location) | 0 |

Judged: a case whose subject the Papyrus route found in the place (function 67
gives 1) with its current location the place's own, and, on the console route,
for a placed subject, whose pick `getisid` gave 1. 7 subjects x 2 routes x 4
locations = 56 cases, 28 of them parent or grandparent.
Refuted: any judged case that differs. Confirmed: none differs and at least 12
parent or grandparent cases are judged. Otherwise inconclusive. Not reachable
here: the great-grandparent (no chain of the first master is deeper with a
safe place), which the rule leaves undetermined.

## Rule 2: `faction_rank_not_member_c1_v1`

As registered: "With --faction-rank-not-member (with --cond-fn-73 or
--faction-ranks; off by default), function 73 and Actor.GetFactionRank give -2
for a faction the actor's untemplated base does not list and the run did not
change (no SetFactionRank, RemoveFromFaction or RemoveFromAllFactions on the
pair or the actor)."

Prediction: -2 for each of `s1` to `s5` and each of `u1`, `u2`, on both routes
(console function 73; Papyrus `GetFactionRank`): 20 cases. `IsInFaction` is
reported, not judged. Judged: an answered case (console: pick checked).
Refuted: any judged value other than -2. Confirmed: none, and at least 15
judged. Otherwise inconclusive.

## Rule 3: `keyword_base_form_own_c1_v1`

As registered: "With --keywords-base-form (with --keywords-records; off by
default), Form.HasKeyword on an actor base (NPC_) answers its own KWDA; its
race's keywords do not count; a templated base leaves an absent keyword
undetermined. HasKeyword on a reference is unchanged (the race's keywords
count)."

Prediction, for each of `s1` to `s5`:

| Keyword | Base (Papyrus `Form.HasKeyword`) | Reference (console 560; Papyrus `HasKeyword`) |
|---|---|---|
| own | 1 | 1 |
| race_only | 0 | 1 |
| none | 0 | 0 |

45 cases (15 on the base). Judged: an answered case (console: pick checked).
Refuted: any judged case that differs. Confirmed: none differs and at least 4
of the 5 base reads of `own` are judged. Otherwise inconclusive.

## Rule 4: `av_level_relative_zero_av1_v1` (and the floor rule, reported apart)

As registered: "A relative level is not raised to 1: a lower bound of 0 stays 0
(quest_run --actor-values reads the bounds as written)." With
`av_level_relative_floor_v1` (pending): "a relative level that is not whole is
rounded down before the bounds."

Prediction: the level of a placed `r1` to `r11` (word 750, bounds 0 and 0) is
floor(L x 750 / 1000):

| Player level L | Predicted level | Rule judged |
|---|---|---|
| 1 | 0 | `av_level_relative_zero_av1_v1` (11 points) |
| 13 | 9 | `av_level_relative_floor_v1` |
| 17 | 12 | `av_level_relative_floor_v1` |
| 26 | 19 | `av_level_relative_floor_v1` (33 points at 13, 17, 26) |

Judged: an answered point whose player read at that level gives that level.
Refuted: any judged point that differs. Confirmed: none differs and at least 9
of 11 (zero rule) or 27 of 33 (floor rule) are judged. Otherwise inconclusive.

## Rule 5: `damage_typed_energy_dm1_v1`

As registered: "Typed energy damage is reduced by the energy resistance and not
by the physical resistance: its loss at energy resistance R is its loss at 0
times clamp((0.15*T/R)^0.365, 0.05, 0.99), T the weapon record's typed amount.
The loss at 0 is damage_player_shot_factor_two_v1's (2T)."

The multiplier uses the game's settings as read in float (0.150000006,
0.365000010, 0.050000001, 0.990000010). Prediction: each loss class of a
point (a class: losses within 0.01 of each other; a loss of 0 is a miss) is
the run's own loss at 0 of the same weapon (one of its classes) times the
multiplier, within 0.5 %:

| Weapon | Physical R | Energy R | Multiplier | Loss if the loss at 0 is 2T |
|---|---|---|---|---|
| energy (T 24) | 0 | 0 | reference | 48 |
| energy | 0 | 2 | 0.990000 (upper bound) | 47.5200 |
| energy | 0 | 25 | 0.492949 | 23.6616 |
| energy | 0 | 75 | 0.330106 | 15.8451 |
| energy | 0 | 300 | 0.199022 | 9.5531 |
| energy | 0 | 20000 | 0.050000 (lower bound) | 2.4000 |
| energy | 200 | 0 | 1 (control) | 48 |
| energy | 100 | 25 | 0.492949 (control) | 23.6616 |
| energy_alt (T 21) | 0 | 0 | reference | 42 |
| energy_alt | 0 | 5 | 0.844811 | 35.4820 |
| energy_alt | 0 | 40 | 0.395486 | 16.6104 |
| energy_alt | 0 | 150 | 0.244124 | 10.2532 |

Judged: a point whose resistances the probe read back as set, with at least 4
hits, and whose weapon's reference has a class. Refuted: any judged point with
a class that agrees with no reference class times the multiplier. Confirmed:
none, at least 8 of the 10 points judged and both references present.
Otherwise inconclusive. Reported, not judged here: whether each reference class
is 2T (the pending `damage_player_shot_factor_two_v1`); a reference that is not
2T does not refute rule 5, whose multiplier is judged from the run's own loss
at 0. Not covered: attackers other than the player.

## After the run

A refuted rule is not corrected by this batch: a rule written from CF1's data
is a new `observed` rule needing its own confirmation. A run that fails
(the harness exits non-zero) is not judged; its analysis is reported only.
