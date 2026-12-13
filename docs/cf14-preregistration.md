# CF14 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf14_design.py`, design version 2, design digest
`a6f4652512e855d8faca4472010be0c4407d685130978c5730421849dfd7291a`), the analysis (`tools/analyze_cf14.py`) and the private input (`build/experiments/cf14.json`, SHA-256
`9d3e8e1b20a76e678ad2926205fba8a63535f8d26cd67647d7834deaf1f5c13c`).
Original code is MIT OR Apache-2.0. The run starts from the level-1 test save, is never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. One part (A), one run.

## Where the predictions come from

Every prediction is the engine's model as it stands (the fo4-vm crate's damage, perk and fight steps), computed
offline from the formula of `damage_physical_formula_dm1_v1`: a hit whose loss at resistance 0 is D loses
D x clamp((0.15 x D / R)^0.365, 0.05, 0.99) at resistance R, with the settings E2 and DM1 read from the records
(f32 0.15, 0.365, 0.05 and 0.99, the same for energy). The weapons here carry object templates, so the engine takes
D as given, never from the record: D is the loss this run measures at resistance 0 on the same route (DM1's way).
The values below use the D expected from DM1's ratio and the player's shots of DM1 and PK1 (melee 0.825 times the
base damage, 8.25; the player's gun twice its base damage, 70; the player's energy weapon twice its typed damage,
54); the judgement uses the run's own D. The player's shots above resistance 0 follow the engine's factor-two model
(`damage_player_shot_factor_two_v1`, pending: twice the formula's loss of half the loss at 0); a perk case that needs
it is judged only where the control without perk at the same point follows that model (within the tolerance), so a
failure of that model leaves the case out instead of judging the perk rule on it.

Agreement: a loss agrees with a prediction within 0.5 % of it or 0.011, whichever is larger (DM1's and PK1's). Two
predictions are separated when they differ by more than the sum of their tolerances.

## The run

| Block | What happens |
| --- | --- |
| Arena | the start cell DM1 and PK1 used (infrastructure, not a point) by `coc`, 120 s, the plugin's snapshot (CF9 version 2's gate); the hit counter attached to the player by the console and armed (DM1's); the player's items removed, its health base set to 200 and restored |
| P | an attacker placed by the console (DM1's set-up: items removed, aggression 3, confidence 4, moved to the player, combat started), held by Adopt, its health base set to 1000 (Setv), armed by Gear with the melee weapon; the player's physical resistance forced to 0, 1, 10, 200 and 10000 in turn, one watch of 60 s each |
| F | a spawned victim (health 100) at physical resistance 0, 10 and 200 (Setv), the attacker re-armed (Gear, alone in its batch) and sent at it (Fight), 90 s watched each; then a victim placed by the console, held by Adopt, the damage-taken perk added by the console on it in a batch of its own (PK1's route and order), watched at resistance 0 |
| D1 | two victims spawned at health 5, the attacker re-armed and sent at each, the state read 20 s later; one Kill naming the attacker; the attacker removed |
| S | the player's 4 shots a point (FireAt) at a spawned victim (health 10000) at the control points (gun, 0, 0), (energy, 0, 0), (gun, 10, 10), (energy, 10, 10), (gun, 20, 15), (energy, 20, 15), (gun, 100, 50), (energy, 100, 50), (gun, 1000, 50); with the damage-dealt perk on the player at (energy, 0, 0), (energy, 100, 50); the armour piece put on the victim (Gear) after its values were set to physical and energy 10, its values read by a 1 s watch, then the gun and the energy weapon; a placed victim with the damage-taken perk (added as in F) at (gun, 0, 0), (gun, 100, 50), (gun, 1000, 50), then with the player's perk at the gun's 0; a placed victim with the set-to-zero perk at the gun's 0 with the player's perk |
| D2 | two victims spawned at health 5, each shot twice by the gun; two Kills (killer none, killer the player); 30 s later every slot read (Status) |

Points (types are (weapon, physical resistance, energy resistance)), chosen by the private generator and checked
there: seven actor bases of the first master, untemplated, script-free, perk-free, of the human race, not essential,
protected or levelled to the player, listing no physical or energy resistance, the four placed by the console each of
a base of its own, and (version 2) the six the attacker or the player hits of no faction, unaggressive, with no
inventory list and a default outfit of armour only (the input carries these counts and the design refuses any other); a melee weapon of base damage 10 and a gun of base damage 35 (its ammunition of its own plugin)
from two official expansions; an energy weapon of typed energy damage 27 of the first master; an armour piece of the
first master with no object template, rating 10 and one typed amount, energy 5; three perks of one entry each, no
condition, priority 0: damage dealt (entry point 35) times 2.5, damage taken (entry point 36) times 0.8, damage taken
set to 0. None of these records is named by an earlier input (the private exclusion list of every earlier input).

Time: 173 probe calls, 133 console batches, 27 minutes of waits; expected 2960 seconds
(50 minutes) = waits + batches x 8 s + 300 s for the launch.

The player never dies: its health base is 200, a watch restores it under half its maximum, and the hit
counter's guard restores it under 0.3 of its base and disarms the aggressor if that fails (DM1 version 2). The
player's own death is out of scope; a run in which the counter writes a dying or death event for the player is not
judged.

Amendment (version 2, 2026-12-13, before any run was judged): the first run (version 1) is not judged: the player
died. Its two fight victims were of the attacker's own faction and armed: the attacker never turned on them (Fight
read the player as its combat target, or none), every one of the run's 854 hits landed on the player, and the
second victim, placed by the console with its perk not held when asked, killed the player with one hit larger
than the guard's margin. Version 2 takes every actor the attacker or the player hits from bases of no faction,
unaggressive, with no inventory list and a default outfit of armour only (two new bases replace the fight
victims; the other four already were); re-arms the attacker with the melee weapon (Gear, alone in its batch)
before each Fight at a victim, so a weapon it picked up or had back never reaches a victim's watch; adds a placed
actor's perk in a console batch of its own after its Adopt (PK1's order); and sets the attacker's health base to
1000, since the victims now hit back with their fists (the attacker's own health is not measured and
its hits' damage does not depend on it). God mode is not used: it would change the player's losses this file
measures. With no armed actor other than the attacker, the hits on the player are the attacker's melee hits,
11 at resistance 0 and 16.5 at most in the first run, far under the guard's margin of 60. Predictions, points other than the two
bases, criteria and decisions are unchanged.

## Rules, predictions and decisions

A watched exposure (DM1's matching): a hit event of the attacker (slot 1) with the melee weapon on the watched slot
goes to the drop closest in time within 0.25 s before to 1 s after it; a single-hit drop has exactly one; plain when
not a power attack; the exposure's value is the most frequent class of plain single-hit losses (classes split where
sorted losses differ by more than 0.01). An exposure is judged with at least 10 hits in that class on the player and
at least 3 on an actor. A shot point: a shot hit when it lowered the health or a hit event of the player names its
target; the point's value is the median of its hits when all agree, or the class of at least two thirds of them, at
least two hits; a point whose Setv did not read back its values (within 0.01) is not judged.

### `damage_physical_outside_dm1_v1`

Cases: the attacker's hits on the player at physical resistance 10 and 200 (another D than DM1's), and on the
spawned victim at 10 and 200 (a target other than the player), each from its route's D at 0.

| Case | Formula (D 8.25) | No reduction |
| --- | --- | --- |
| player or actor at 10 | 3.848 | 8.25 |
| player or actor at 200 | 1.2893 | 8.25 |

Decision: a case is judged when its exposure and its route's exposure at 0 are judged. `confirmed` when at least 2
cases are judged and every judged case agrees with the formula; `refuted` when a judged case does not; else
`inconclusive`.

### `damage_reduction_bounds_v1`

Cases: the attacker's hits on the player at 1 and 10000, with the run's D at 0 on the player (DM1's own D was 6.6).

| Case | Bounded multiplier (the engine) | No bound | Reduction bounded instead |
| --- | --- | --- | --- |
| 1 | 8.1675 | 8.9173 | 7.8375 |
| 10000 | 0.4125 | 0.3092 | 0.3092 |

Decision: a case is judged when its exposure is judged and, for the run's D, the bounded and unbounded predictions
are separated (the bound applies: D between about 6.5 and 18.1). `confirmed` when both are judged and agree with the
bounded multiplier; `refuted` when a judged case does not; else `inconclusive`.

### `damage_hit_health_damage_v1`

Cases: every restore of a watched exposure (the player's and the actors'), rads 0 at its start, with no hit event
within 0.25 s and no drop written inside it. Prediction: the loss is taken off as damage, so a restore by exactly
the loss since the maximum brings the health back to the maximum (within 0.01); and every exposure starts with the
base value that was set (200 for the player, 100 for a watched victim) and a maximum equal to it.
Decision: `confirmed` with at least 5 judged restores, all back to the maximum, and every base and maximum as set;
`refuted` when a judged restore falls short or a base or maximum differs; else `inconclusive`.

### `damage_model_events_v1`

Cases: every loss on an actor other than the player: each shot that lowered the health (its hit event within 0.05 s
before the fire to 1.2 s after) and each drop of the watched victims. Prediction: a computed hit raises one OnHit on
the target's registered script naming the target and the aggressor (the player, slot 0, for the shots; the attacker,
slot 1, for the drops). The counter registers for every slot it holds, unfiltered, as `fight_hit_registrations_v1`
delivers. Judged only when the counter is armed and its own control holds: at least 90 % of the drops on the player
(DM1's route) matched one to one. Decision: `confirmed` with at least 10 losses, at least 90 % with exactly one
event naming the expected aggressor; `refuted` under 50 %; else `inconclusive`. The events' other arguments (source,
projectile, the four flags) are reported for `fight_hit_registrations_v1`, not judged here.

### `damage_death_by_hit_v1`

Cases: the two victims at health 5 the attacker is sent at, and the two the gun shoots. Prediction: a hit that
takes an actor's health to 0 or less kills it (the player's case is out of scope; no alias holds these actors). A
case is judged when a hit event or a shot read the health at 0 or less, or the actor is dead after a hit. Decision:
`confirmed` with at least 3 judged cases, all dead at the state read after them; `refuted` when a judged case is
alive; else `inconclusive`.

### `damage_resistance_armour_sum_v1`

Cases: the gun and the energy weapon at the victim wearing the armour piece with its values set to 10 and 10, against
the control points without armour at (20, 15) (the value plus the rating, the value plus the energy amount) and at
(10, 10) (the value alone).

| Weapon | Armour worn, values 10 | Prediction: no armour at the sum | No armour at the value alone |
| --- | --- | --- | --- |
| gun | as the sum | 42.9616 | 55.3294 |
| energy | as the sum | 33.4843 | 38.8253 |

Decision: a weapon is judged when its three points are judged and the two controls are separated. `confirmed` when
both are judged and the armoured point agrees with the sum; `refuted` when a judged one does not; else
`inconclusive`. The values the victim reads with the armour on (the 1 s watch) are reported.

### `perk_damage_sites_outside_pk1_v1`

Cases (the engine: the attacker's entries, then the target's, before resistance; `post`: the same factor on the
control's loss after resistance; `none`: no entry):

| Case | Site | Engine | Alternatives |
| --- | --- | --- | --- |
| dealt_energy_r0 | a typed hit, dealt times 2.5 | 135.0 | none 54 |
| dealt_energy_r50 | a typed hit at resistance 50 | 75.3666 | post 53.9425, none 21.577 |
| taken_r0 | damage taken by an actor other than the player, times 0.8 | 56.0 | none 70 |
| taken_r100 | the same at 100 | 17.6065 | post 19.1006, none 23.8757 |
| taken_r1000 | the same at 1000 | 7.5976 | post 8.2422, none 10.3028 |
| both_multiply_r0 | the attacker's and the target's entries on one hit | 140.0 | dealt only 175.0, taken only 56.0, none 70 |
| set_zero_with_multiply_r0 | a set on one side with a multiply on the other | 0 | the target's entry ignored 175.0 (both orders give 0: the order is not separated here) |
| actor_on_actor_taken_r0 | a hit by an actor other than the player on an actor other than the player | 6.6 | none 8.25 |

Every case is a D and resistance pair PK1 did not read with a perk. A case is judged when its point and its control
are judged, the perk was held when asked (Ask), and, above resistance 0, the control follows the factor-two model.
Decision: `confirmed` with at least 5 judged cases, all agreeing with the engine; `refuted` when a judged case does
not; else `inconclusive`.

### `fight_dead_state_v1`

Cases: every slot whose actor died (the counter's OnDeath for it, or Kill's state at 3 s dead): seven planned.
Prediction: IsDead answers true for an actor whose death the run raised. Decision: at the read 30 s after the last
death, `confirmed` with at least 3 judged slots, all dead; `refuted` when one reads alive; else `inconclusive`.

### `timeline_dead_actor_left_out_v1`

Cases: the same dead slots at that read. The switch's claim: a dead actor is not drawn. The game's body is present
when the reference reads enabled and its 3D loaded. Decision: `refuted` when at least 2 bodies are present (the
expected outcome, as the registry says); `confirmed` when at least 2 are judged and none is present; else
`inconclusive`.

### `timeline_dead_actor_lying_placeholder_v1`

Cases: the three Kills, whose position at the instant of death (Kill's state at 0 s) is read. The switch's claim: the
body lies at its last place. In place: present at the later read, within 64 units horizontally (half a standing
human's height) and 32 vertically of the position at death. Decision: `confirmed` with at least 2 judged cases, all
in place; `refuted` when a judged body is elsewhere or absent; else `inconclusive`. The pose is not judged.

## Reported only

Power attacks (DM1: 1.5 times D); every exposure's classes, hits, restores and the attacker's distance; the
attacker's in-combat word and combat target from Fight (no rule judged on it); the armour read; the guard's events; the killers the
death events name; the positions at 1 and 3 s after each Kill.

## Rules left out of this batch

- `damage_typed_formula_v2`: no typed hit by an actor other than the player can be had: DM1's attacker never fired
  an energy weapon (it ran off), no weapon of the masters carries fire or frost amounts, and the player's typed hits
  above resistance 0 are the rule's own open case (at 0 the formula is the loss itself).
- `damage_radiation_rads_v1`: the rule needs the attacker at range; Fight moves it onto its target, and DM1's
  attacker with a radiation weapon closed in and punched, adding no rads; nothing in the probe or the closed console
  list holds an actor at range, and the only playable radiation weapon of the masters was read by an earlier input.
- `fight_combat_state_events_v1`: no probe function or console verb reads OnCombatStateChanged (the probe and the
  counter stay as they are); the handler the rule names belongs to aliases of a quest the level-1 save does not run
  at the arena.
- `fight_combat_state_natives_v1`: no probe function reads the player's IsInCombat or any GetCombatState; the
  console's answer is not written on Windows. Fight's in-combat word of the attacker is reported only.

## What any outcome does

A confirmation moves the rule to `supported` in the engine's registry, within the scope this file states (the
targets, damages and resistances read here; the timeline rules as the reference's state and position read, not as
seen). A refutation is reported with its numbers and the rule stays pending until a correction is measured as its
own `observed` rule. A perk case left out because the control did not follow the factor-two model is reported with
both numbers and judges neither rule. A run that fails is not judged. Nothing in this file changes after the run.
