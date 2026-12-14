# CF14 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf14_design.py`, design version 5, design digest
`ac51dd043f8fef0b6fc7f84680fe9a0845c40bfb3a93ff2cfb53efe5c453a02f`), the analysis (`tools/analyze_cf14.py`) and the private input (`build/experiments/cf14.json`, SHA-256
`83e30a9101b61832229dde75cdd3f73bdb8431541b40f486a229cf63909dff32`). Version 2's text, under which its one run was judged, is this file at harness commit 1fd56ff; version 3's is this file at de8dfbf; version 4's at c0b12cc.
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
| Arena | the start cell DM1 and PK1 used (infrastructure, not a point) by `coc`, 120 s, the plugin's snapshot (CF9 version 2's gate); the hit counter attached to the player by the console and armed (DM1's), the confidence actor value given to it at index 17; the player's items removed, its health base set to 200 and restored |
| OA | CF13 part E's other actor placed by the console (items removed), 15 s, held by Adopt, its health base set to 500 (Setv), then lowered by 300 by the console on the picked reference, read by Status; then CF13's tracks on it: a 4 s drift, the item's rate (14 s), the spell's rate (6 s), the instant spell (4 s); removed |
| P | an attacker placed by the console (DM1's set-up: items removed, aggression 3, confidence 4, moved to the player, combat started), held by Adopt, 15 s, armed by Gear with the melee weapon, its health base set to 1000 (Setv) after the Gear; the player's physical resistance forced to 0, 1, 10, 200 and 10000 in turn, two watches of 30 s each, the attacker sent at the player (Fight) before the second |
| F | a spawned victim, 15 s, made cowardly (confidence 0) and set to health 100 and physical resistance 0 (Setv); at 0, 10 and 200 in turn the attacker re-armed (Gear, alone in its batch) and three watches of 30 s, the attacker sent at the victim (Fight) before each; then a victim placed by the console, held by Adopt, the damage-taken perk added by the console on it in a batch of its own (PK1's route and order), 15 s, set as the first, watched the same way at 0 |
| D1 | two victims spawned, 15 s, cowardly, health 5, read (Status); the attacker re-armed and sent at each twice, 10 s apart, the state read 20 s after the first; one actor spawned and killed by Kill naming the attacker; 30 s later the three read; the attacker and the three removed |
| S | the player turned to +y (console, read back) before each group of shots; the player's 4 shots a point (FireAt) at a spawned victim (15 s, cowardly) at the control points (gun, 0, 0), (energy, 0, 0), (gun, 10, 10), (energy, 10, 10), (gun, 20, 15), (energy, 20, 15), (gun, 100, 50), (energy, 100, 50), (gun, 1000, 50) and at the armour's own amounts (gun, 10, 5), (energy, 10, 5); with the damage-dealt perk on the player at (energy, 0, 0), (energy, 100, 50); a new spawned victim given the armour piece (Gear) first, then 15 s, cowardly, health 10000 (its resistances left at its record's 0), its values read by a 1 s watch, then the gun and the energy weapon; a placed victim with the damage-taken perk (added as in F) at (gun, 0, 0), (gun, 100, 50), (gun, 1000, 50), then with the player's perk at the gun's 0; a placed victim with the set-to-zero perk at the gun's 0 with the player's perk |
| D2 | two victims spawned, 15 s, cowardly, health 5, each shot twice by the gun; 30 s later the two read; removed |
| L | three lone kills, one at a time with no other actor held: a victim spawned, 15 s, cowardly, health 10000, moved 256 units in front of the player by one shot of the gun (FireAt's placement), killed by Kill (killer none, the player, none), the player's place read, 30 s later read (Status), removed |

Points (types are (weapon, physical resistance, energy resistance)), chosen by the private generator and checked
there: seven actor bases of the first master, untemplated, script-free, perk-free, of the human race, not essential,
protected or levelled to the player, listing no physical or energy resistance, the four placed by the console each of
a base of its own, and (version 2) the six the attacker or the player hits of no faction, unaggressive, with no
inventory list and a default outfit of armour only (the input carries these counts and the design refuses any other); a melee weapon of base damage 10 and a gun of base damage 35 (its ammunition of its own plugin)
from two official expansions; an energy weapon of typed energy damage 27 of the first master; an armour piece of the
first master with no object template, rating 10 and one typed amount, energy 5; three perks of one entry each, no
condition, priority 0: damage dealt (entry point 35) times 2.5, damage taken (entry point 36) times 0.8, damage taken
set to 0. None of these records is named by an earlier input (the private exclusion list of every earlier input),
except (version 3) CF13 part E's other actor and its three forms, taken on purpose: they are the case CF13 could not
judge. That actor is of the first master and of a base of its own (the input is refused otherwise); its forms carry
one value-modifier entry on health each: an item's rate (magnitude 4 for 10 s), a spell's rate (100 for 1 s) and an
instant spell (9999, with the six body conditions). The confidence actor value has no record of its own in the
master: its form ID is the one the master's script properties name for it (six, all the same), and the counter's
answer to the run's HitsAv confirms it.

Time: 276 probe calls, 195 console batches, 39 minutes of waits; expected 4175 seconds
(70 minutes) = waits + batches x 8 s + 300 s for the launch.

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

Amendment (version 3, 2026-12-13, after version 2's run was judged): version 2's run is a run the design failed,
with one rule judged (`timeline_dead_actor_left_out_v1` refuted; docs/cf14.md, Result). This version changes the
design and the analysis where that run showed them unable to give their cases, and keeps every prediction, point
(but the armour point's controls), tolerance and minimum: (1) the player is turned to +y, read back, before each
group of shots (none of version 2's 76 shots hit); (2) deaths are read by the slot's holder at the read (version 2's
analysis read one slot across two holders); (3) Spawn sets no value: every victim's values are set 15 s after it
appears (version 2's victims read their level's health within about 11 s of the value set, and Gear restored it),
and a case is judged only where its values read back as set; (4) every victim is made cowardly (confidence 0) and
the attacker is sent at its target before every 30 s window of a watch (version 2's victims hit the attacker 175
times and it never hit them); (5) a restore is judged with the hit that triggered it (version 2's watch restores
right after that hit, so its criterion could not be met); (6) the bodies the lying rule judges are killed one at a
time, alone with the player and away from it, each read 30 s later. The armour point now puts the armour on a
victim at its own values (0) and compares it with controls at 0 and at the armour's own amounts (version 2 set the
values first and Gear undid them). `timeline_dead_actor_left_out_v1` is settled by version 2's run: its reads are
reported, not judged. CF13 part E's `effect_other_actors_v1`, not judged there (the actor's health never left 40 of
40: the console's values set right after the placement did not take), is added with CF13's predictions and criteria
on the same records, its values set by Setv 15 s after the placement.

Amendment (version 4, 2026-12-13, after version 3's run was judged): version 3's run confirmed five rules, refuted
one and left four inconclusive (docs/cf14.md, Result (version 3)). Version 4 judges only those four
(`damage_model_events_v1`, `damage_death_by_hit_v1`, `damage_resistance_armour_sum_v1`,
`perk_damage_sites_outside_pk1_v1`) with their predictions, tolerances, minimums and decisions as stated below,
by the player's shots alone; the six settled rules are not read again. It changes:

- The weapons. None of version 3's 87 shots hit, and its two weapons hit with 0 of 163 shots over every bench run
  through the probe's FireAt, while three other weapons hit 63 to 98 percent of theirs through it. The gun is now
  one of base damage 13 and the energy weapon one of typed energy damage 24, both of the first master, both with a
  hit record on FireAt (29 of 30, 47 of 60 and 47 of 75 shots; 39 of 40 and 62 of 64). They break the rule above
  that no record was named by an earlier input: both were named by DM1's, PK1's and CF1's inputs, taken on purpose
  because only they are known to hit by this route. The cases stay outside the points those batches read: PK1 read
  this gun with the damage-dealt entry on the player only, never with an entry of the target, and never the energy
  weapon with a perk; no batch read either weapon at the armour point.
- Nothing to pick up. Version 3's fight victim armed itself with a weapon its record does not list and killed the
  attacker; the only source of that weapon in the start cell is a container there. The private generator reads the
  cell's references: no weapon is placed in it, no actor, and one container holds weapons (directly or through
  leveled lists). The console empties it first (`prid`, then `removeallitems`), its inventory read by the probe
  before and after (reported). The shot victims' bases list no inventory and their outfits reach no weapon, leveled
  lists expanded (the input's count, 0 for each, checked by the design).
- No melee blocks. F, D1 and the actor-on-actor perk case are dropped: that route failed in all three versions.
  Hits by an actor on an actor wait for a test cell of our own. The perk rule keeps its seven shot cases (5 judged
  needed, as before).
- The counter's control, which `damage_model_events_v1` needs, is one 30 s window of the attacker's melee hits on
  the player at resistance 0; the attacker is then removed, and 15 s pass before the first victim appears.
- Deaths by a shot: three victims at health 5 (the rule needs 3 judged cases), each shot twice by the gun.
- The other actor, the player's other resistances and the lone kills are not run.

With the new weapons (the player's shot at resistance 0 is twice the base: gun 26, energy 48), the tables below
read as follows; the analysis predicts from the run's own controls, as before.

| Weapon | Armour worn, values 0 | No armour at the armour's amounts | No armour at 0 |
| --- | --- | --- | --- |
| gun | as the sum | 14.3165 (physical 10) | 26 |
| energy | as the sum | 42.5763 (energy 5) | 48 |

| Case | Engine | Alternatives |
| --- | --- | --- |
| dealt_energy_r0 | 120.0 | none 48 |
| dealt_energy_r50 | 64.1735 | post 45.9312, none 18.3725 |
| taken_r0 | 20.8 | none 26 |
| taken_r100 | 4.5557 | post 4.9422, none 6.1778 |
| taken_r1000 | 1.9659 | post 2.1327, none 2.6659 |
| both_multiply_r0 | 52.0 | dealt only 65.0, taken only 20.8, none 26 |
| set_zero_with_multiply_r0 | 0 | the target's entry ignored 65.0 |

Time: 166 probe calls, 111 console batches, 16 minutes of waits; expected 2143 seconds (36 minutes) = waits +
batches x 8 s + 300 s for the launch.

## Version 5

Version 4's run judged nothing: none of the player's 86 shots lowered a target's health. Every earlier FireAt run on
the bench hit at a victim base without ACBS flag bit 0x20000000 (DM1 63 of 64, PK1 47 of 60, CF6 47 of 60); every
CF14 victim base carries it (docs/cf14.md, Result (version 4)). Version 5 changes two things and keeps the rest of
version 4 as written above:

- **G, a first block, the bit.** Seven bases of the first master, one at a time, each by DM1's route exactly: Spawn
  at the player with health 1000 and its items removed, 3 s, Setv of the physical and energy resistances to 0 and the
  health to 1000, then FireAt with version 4's gun; each victim is removed in the next one's Spawn batch (slots 2 and
  3 alternate). In order: the positive control (DM1's victim base, which DM1, PK1 and CF6 hit; no bit), 10 shots;
  the pair, 10 shots each: a base with the bit (version 4's shot victim) and one of the same quest and race whose ACBS
  flags differ from it by the bit alone; then two more bases with the bit and two without, of other groups, 4 shots
  each. Each base of the block has aggression 0, a body (a name and an outfit with armour) and reaches no weapon;
  the block's bases appear in no other block.
- **Early stop.** Right after the positive control's shots, the run stops unless at least 8 of its 10 shots lowered
  its health (`assert_hits`, read from FireAt's own lines). A run stopped there is not judged.
- **The four shot roles** (the shot victim, the two perk targets, the dying victims) on new bases without the bit,
  by version 1's victim criteria and version 4's no-weapon check, each with a name and an outfit with armour.

The G block's shots judge only `damage_acbs_bit29_no_shot_hit_v1` (below); they are not cases of the other rules.

Time (version 5): 209 probe calls, 134 console batches, 19 minutes of waits; expected 2500 seconds (42 minutes) =
waits + batches x 8 s + 300 s for the launch.

## Rules, predictions and decisions

A watched exposure (DM1's matching): a hit event of the attacker (slot 1) with the melee weapon on the watched slot
goes to the drop closest in time within 0.25 s before to 1 s after it; a single-hit drop has exactly one; plain when
not a power attack; the exposure's value is the most frequent class of plain single-hit losses (classes split where
sorted losses differ by more than 0.01). Version 3: an exposure is watched in 30 s windows; a window whose health
base and physical resistance at its start (the watch's first line) differ from the values set by more than 0.01 is
left out and reported, and a case pools the plain single-hit losses of its other windows. An exposure is judged
with at least 10 hits in that class on the player and at least 3 on an actor. A shot point: a shot hit when it lowered the health or a hit event of the player names its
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

Cases: every restore of a watched window whose values held (above), rads 0 at its start. Version 3: the hit that
triggered the restore (the hit matched to the last drop before it that ended at the restore's starting value) is
allowed; a restore with any other hit event on the slot within 0.25 s of it, or with a drop written inside it (the
probe's drop with the restore's own values), is left out. Prediction: the loss is taken off as damage, so a restore
by exactly the loss since the maximum brings the health back to the maximum (within 0.01); and every window whose
values held starts with a maximum equal to its base. Decision: `confirmed` with at least 5 judged restores, all back
to the maximum, and every maximum equal to its base; `refuted` when a judged restore falls short or a maximum
differs; else `inconclusive`. A window whose base was not the one set is reported, not a disagreement.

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

Cases: the two victims at health 5 the attacker is sent at, and the two the gun shoots (version 3: their health
set 15 s after they appear, the two the attacker meets read before). Prediction: a hit that
takes an actor's health to 0 or less kills it (the player's case is out of scope; no alias holds these actors). A
case is judged when a hit event or a shot read the health at 0 or less, or the actor is dead after a hit. Decision:
`confirmed` with at least 3 judged cases, all dead at the state read after them; `refuted` when a judged case is
alive; else `inconclusive`.

### `damage_resistance_armour_sum_v1`

Cases (version 3): the gun and the energy weapon at a victim wearing the armour piece at its own values (physical
and energy 0, the record lists none), its health set after the armour went on, against the control points without
armour at the armour's own amounts (physical 10, energy 5) and at (0, 0).

| Weapon | Armour worn, values 0 | Prediction: no armour at the armour's amounts | No armour at 0 |
| --- | --- | --- | --- |
| gun | as the sum | 55.3294 (physical 10) | 70 |
| energy | as the sum | 50.0024 (energy 5) | 54 |

Decision: a weapon is judged when its three points are judged (the armoured victim's health read back as set) and
the two controls are separated. `confirmed` when both are judged and the armoured point agrees with the sum;
`refuted` when a judged one does not; else `inconclusive`. The values the victim reads with the armour on (the 1 s
watch) are reported.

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

Cases: every actor that died (the counter's OnDeath for the slot's holder, or Kill's state at 3 s dead), read by its
stage's read 30 s after the stage's last death: eight planned (D1's three, D2's two, the three lone kills).
Prediction: IsDead answers true for an actor whose death the run raised. Decision: `confirmed` with at least 3
judged reads, all dead; `refuted` when one reads alive; else `inconclusive`.

### `timeline_dead_actor_left_out_v1` (settled, reported)

Refuted by version 2's run (3 of 3 bodies enabled and loaded 30 s after their death). Version 3 reports the same
reads of every dead actor (enabled and 3D loaded, or not) and judges nothing on them.

### `timeline_dead_actor_lying_placeholder_v1`

Cases (version 3): the three lone kills, whose position at the instant of death (Kill's state at 0 s) is read, each
judged when the player's place read at its kill is at least 128 units across from it. The switch's claim: the body
lies at its last place. In place: present at its read 30 s later, within 64 units horizontally (half a standing
human's height) and 32 vertically of the position at death. Decision: `confirmed` with at least 2 judged cases, all
in place; `refuted` when a judged body is elsewhere or absent; else `inconclusive`. The pose is not judged. The kill
naming the attacker (D1) is reported, not judged.

### `effect_other_actors_v1` (version 3, CF13 part E's case)

Cases: the item's rate, the spell's rate and the instant spell on the other actor. Prediction (CF13's, the engine's
model as for the player): the health at the end of the case's track is min(base, before + magnitude x duration) for
a rate and min(base, before + magnitude) for an instant entry, within 2.0 (EF1's tolerance for a rate's total); with
the values of this input, from 200 of 500: 240, then 340, then 500. A case is left out when the actor is not held,
its health read before the tracks is not 200 of 500 (within 2.0), its health moves more than 2.0 in the drift
track, it is dead, or (the item) its count does not fall. Decision: `confirmed` with at least 2 judged cases, all
agreeing; `refuted` when a judged case does not; else `inconclusive`.

### `damage_acbs_bit29_no_shot_hit_v1` (version 5)

Pending, no engine behaviour. Cases: the G block's bases; a base is answered when FireAt wrote every shot it was
asked for. A shot lowered the health when its read after the shot is more than 0.011 under its read before.
Prediction: a base with the bit takes no hit and no damage from a shot: none of its shots lowers its health and the
counter writes no hit on it naming the player. Judged only when the positive control lowered at least 8 of 10 (the
run stops otherwise) and the pair's base without the bit lowered at least half of its shots. Decision:
`confirmed` when every answered base with the bit has none of its shots lowering its health and no hit event naming
the player, at least 3 answered, and every answered base without the bit lowered at least half of its shots, at
least 3 answered; `refuted` when an answered base with the bit has a shot that lowered its health or a hit event
naming the player; else `inconclusive`. The comparison that carries the rule is the pair (flags equal but for the
bit, same quest and race): with the bit 0 of 10 against at least 5 of 10 without. Where the idea came from: a
public description of another game's record layout names a flag at this position; nothing of it is taken as this
game's behaviour, and the result is stated for the bases read here.

## Reported only

Power attacks (DM1: 1.5 times D); every window's classes, hits, restores, values read and the attacker's distance;
the windows left out; the victims' hits on the attacker (expected none); the player's angles read after each turn;
the attacker's in-combat word and combat target from Fight (no rule judged on it); the armour read; the guard's
events; the killers the death events name; the positions at 1 and 3 s after each Kill; the settled rule's reads.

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
