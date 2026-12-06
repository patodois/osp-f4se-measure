# DM1: hits counted one by one, their losses, death and the derived values of placed actors

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every DM1 run; the
design's SHA-256, `dm1_design.design_digest()`, is written in each run's plan).
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from a
private input, `build/experiments/dm1.json`, never from this repository; it
names every record by a neutral role (`w2`, `a1`, `alias_plain`, ...).

## Why

E2 ([results/README.md](../results/README.md)) read the player's health in
0.5 s windows and could not count hits: it took the smallest repeated loss,
6.6 at R = 0, as one hit. An engine built on E2 (the damage step of the game's
reimplementation) left these open: the hit count itself, D against the weapon
record, R outside 10 to 100, the bounds of the reduction, the player as the
attacker, typed damage, armour, death at 0 health with and without a quest
alias, `Kill`, IsDead at start, the order of the events, and the derived health,
action points and carry weight of placed actors.

## Two routes to count hits, and what each gives

1. **Hit events (the judged route).** The script engine sends `OnHit` to a
   script that registered for it with `RegisterForHitEvent`, once per
   registration (public sources:
   [OnHit](https://falloutck.uesp.net/wiki/OnHit_-_ScriptObject),
   [RegisterForHitEvent](https://falloutck.uesp.net/wiki/RegisterForHitEvent_-_ScriptObject);
   Wayback copies, dates in `papyrus/stubs/ScriptObject.psc`). A global
   function cannot register, so DM1 adds a second script of ours,
   [papyrus/osp_hits.psc](../papyrus/osp_hits.psc) (`extends Actor`), attached
   to the player for the run by the console's `AttachPapyrusScript`
   (`player.aps osp_hits`; the command is in the game's command table, which
   the ready snapshot lists). It holds up to eight actors (slot 0 the player)
   and registers again first thing in each `OnHit`. Each event gives its time,
   the target and aggressor, the source and projectile (as known or not), the
   power, sneak, bash and blocked flags, and the target's health when the
   event runs. It does not give the loss. The same script receives `OnDying`
   and `OnDeath` of the held actors as remote events
   ([RegisterForRemoteEvent](https://falloutck.uesp.net/wiki/RegisterForRemoteEvent_-_ScriptObject)).
2. **Health reads around hits.** The probe's `Watch` reads the target's health
   after every `Utility.Wait(0.01)` (about one frame) for an exposure and
   writes every read lower than the one before (a *drop*: before, after, time).
   Alone it gives losses but not hits: two hits between two reads make one
   drop. Matched with route 1 it gives the loss of each hit. For the player's
   own hits (`FireAt`), the victim's health is read before and one second
   after each single shot, so one shot is one hit by construction, if it hits.

If the attached script does not answer (`hitsarm none`), route 1 is missing;
`Watch` then also has no actor to read, so the pilot says so and the design
changes before part A.

## What is read (the probe's DM1 section)

The probe ([papyrus/osp_probe.psc](../papyrus/osp_probe.psc)) adds, with stubs
written from the public Creation Kit wiki (source per line in `papyrus/stubs/`):

- `HitsArm`, `HitsAv`: start the attached instance; put an actor value in it
  by index (health, the six body conditions, action points, carry weight,
  strength, endurance, agility, and the physical, energy, poison and
  radiation resistances and rads).
- `Adopt` (the console-placed attacker, the closest actor of its base),
  `AdoptAlias` (the actor a quest's reference alias holds, moved to the
  player), `AdoptRef` (a placed reference of the records, moved to the
  player), `Spawn` (an enabled actor placed at the player): each puts the actor
  in a slot and writes its state: dead, bleeding out, essential, health, base
  health, its killer and the reference.
- `Gear` (a slot's weapon and ammunition), `Fight` (`MoveTo` onto the target and
  `StartCombat`, from version 2), `Wear` (the
  player puts on or takes off one armour piece; the physical and energy
  resistance read before and half a second after), `Setv` (an actor value's
  base set by script), `Remove`.
- `Watch` (above): the start line also gives the base and maximum health and
  the resistances and rads read; under half its maximum the health is restored
  by exactly the loss since the maximum (`RestoreValue`), and the body
  conditions fully, and the read after is written.
- `FireAt`: the player fires a weapon (`Weapon.Fire`) at an actor moved 256
  units in front of the player, one shot at a time.
- `Hurt` (`DamageValue` of the health by its value plus 10), `KillSlot`
  (`Kill` with the player or None as the killer): the state at 0, 1 and 3 s.
- `StatsOf`: one enabled actor of a base placed at the player, after one second
  its level, the three numbers (value, base, percentage) of health, action
  points and carry weight, and strength, endurance and agility; then deleted.
  (AV1 saw that an actor placed disabled reads raw action points and carry
  weight.)
- `DeadRef`: IsDead, disabled and 3D-loaded of a placed reference by form ID.

## Design

Three runs, each from the level-1 test save (by the menu's CONTINUE), each a
fresh game process, never saved ([dm1_design.py](../tools/dm1_design.py)). Each
starts as E2 did: the console loads E2's start cell; then the probe's log is
opened, the script attached and started, the player's items removed, the
player's health base set to 1000 and restored (so that the gaps between
exposures cannot kill the player; the formula has no health term), and the
player turned to face +y.

E2's attacker is placed and set by the console exactly as E2 did (its base,
its weapon, aggression and confidence, moved to the player, combat started),
then held in slot 1. The player's resistances are set by `player.forceav` as
E2 did. Each exposure is one `Watch` call alone in its batch; the console
change it measures is in the batch before it (one read, one batch).

- **P, pilot (reported only).** Exposures of 15 s (20 s for the energy weapon):
  naked, one armour piece, then E2's outfit worn (as E2) at R 0 and 50, the
  first other weapon at R 0, the energy weapon at energy resistance 0 and 50,
  the radiation weapon at radiation resistance 0. Then the player's three shots
  at a placed actor (health 1000) at R 0 and 10; a killing fight between two
  placed actors (E2's base with the heaviest melee weapon, on a plain victim);
  a placed actor hurt; a placed actor killed by the player; the first aliased
  actor hurt; two placed actors' derived values; IsDead in the first cell.
- **A, hits.** Exposures of 40 s: naked, one, then two armour pieces (before
  any `forceav` of the resistance); E2's outfit and R = 0, 10, 50, 100 (E2's),
  1, 200 and 10000; each other weapon at R 0; the energy weapon at energy
  resistance 0, 10, 50, 100 and the control (R 50, energy resistance 0); the
  radiation weapon at radiation resistance 0 and 50.
- **B, actors.** The player's five shots at R 0, 10 and 200; the killing fight;
  a placed actor hurt, one killed by the player and one killed with no killer;
  each aliased case hurt, killed, or hurt then killed; each stat case's derived
  values; IsDead in every cell, the cells last (the player's health raised to
  5000 first: the cells hold live hostile actors).

Rows the request names that DM1 does not try: fire, frost and electrical
damage (no weapon in the data carries them); poison (only a creature's own
attack carries it, mixed with physical damage); limbs, criticals, melee as its
own row (E2's weapon is a melee weapon, so E2 and DM1 already measure melee).

## Version 2, after the first pilot

The first pilot of part P (2026-12-05, run by the coordinator's screen agent
on the iMac) failed: the harness found an extra snapshot at the end and wrote
no analysis. Its probe log, read after the run (reported, not judged):

- **Cause of the failure: the design.** The radiation weapon's hits raised the
  player's rads by 100 each (the hit events' health fell by 100 a hit while
  the rads read 500 after five). Rads lower the health the player can have, so
  `Watch`'s restore could not raise it (`restore 400 400`). The player died at
  the tenth hit (`OnDying` then `OnDeath`, the attacker as the killer), the game
  reverted to its save, and the plugin wrote the load's snapshot. The harness
  refused it, as it should, but only at the end: the 33 calls after the death
  went to the reloaded game and got no answer.
- **Hit events work.** The attached script answered (`hitsarm 1`, all 17
  actor values set) and wrote ten hit events, each with the attacker's slot,
  its source and projectile, and the player's health.
- **The melee attacker never hit.** About 290 units from the player after its
  console setup, it stayed there through the first five exposures (no hit, no
  drop in 15 s each). A screenshot shows the console reporting that a line of
  that setup did not compile; the logs do not say which line.
  The energy weapon was not equipped (`gear 0`); the radiation weapon was, and
  hit at once from where the attacker stood.
- **Watch's pace.** One read every 0.07 s on average with no hits (213 in
  15 s), every 0.19 s under the radiation hits. Hits 0.3 to 0.7 s apart gave 2
  drops for 5 hits: a hit that landed during a restore was taken as the
  restore's read. The hit events' own health readings gave each hit's loss
  (100) without merging.
- **A script engine error at both remote registrations** (a type mismatch
  assigning the result to an untyped temporary): the stub declared no return
  value. The remote events still came.

Changes (made after that pilot, before part A's first run):

1. **No death.** The hit counter's guard (papyrus/osp_hits.psc): a hit that
   leaves the player under 30 % of its base health or at 500 rads or more makes
   the script restore the player's health and, if it is still under half or the
   rads still at 500, take the aggressor's items and stop its combat
   (`ev guard`). The console forces the player's rads to 0 (as E2's start did)
   before and after every radiation exposure, which now comes right after the
   resistance change and its weapon.
2. **The attacker on the player.** `Fight` moves the actor onto its target
   (`MoveTo`, no offset, the script form of E2's console `moveto player`)
   before `StartCombat`, and writes, a second later, the distance, whether it
   is in combat, its combat target's slot and its equipped weapon. It runs
   after the console setup and in the batch before every exposure. `Watch`
   writes the attacker's distance at its start and end.
3. **The weapon.** `Gear` equips once more and waits a second when the first
   try did not equip, and writes the tries and the weapon held. P also tries a
   second energy weapon, when the input lists one, at energy resistance 0.
4. **Watch** writes a hit that lands during a restore as a drop.
5. **Reported, not judged:** each exposure's per-hit losses and rads read from
   consecutive hit events (`event_losses`), the read pace, the guard's events,
   whether the player died.

The decision rules below are unchanged.

## Version 3, after the second pilot

The second pilot of part P (version 2; run by the coordinator's screen agent on
the iMac, 2026-12-05) ended well: every call answered, 142 hit events, four
deaths each with `OnDying` and `OnDeath`, no guard, the player alive. Its
numbers are reported, not judged:

- **The attacker never held E2's weapon.** Its hits came from its own weapon
  (one base damage for all of the e2 exposures), from the second weapon once
  the probe's `Gear` gave it, and, in the energy exposures, from a melee weapon
  it fetched after running far off: the energy weapons never fired. The
  console's arming of the first version did not hold.
- **Melee hits on the player.** Every melee loss at resistance 0 was 0.825 of
  the weapon's base damage, at any health, and power attacks 1.5 times that.
  With the armour piece (resistance read 10) and at 50 the losses fit rule 3's
  form within 0.01 %, power hits included.
- **Too few hits.** Exposures of 15 s gave 3 to 8 single plain hits, under the
  10 a verdict needs.
- **The player attacking.** The victim lost the weapon's base damage or twice
  it per shot (one miss). The probe's `Setv` of the victim's physical
  resistance read back 0 (before, after and base), so the second point was not
  at the resistance asked.
- **The killing fight.** The fighter's losses on the victim were 0.825 of its
  weapon's base damage, power hits 1.5 times; the victim died at the eighth
  hit. `OnDying` named the fighter as the killer, `OnDeath` 9.5 s later named
  none.
- **Placed actors.** Action points and carry weight fit M1 for both actors;
  health did not: it read listed + 10(L − 1) for both, a model found after the
  data (reported only; the two actors share E, so its term is not separable).
- **IsDead.** One reference without the dead flag read dead; the cell holds
  live hostile actors, so it may have been killed before the read.
- **Radiation.** 100 rads a hit, as in the first pilot; the reset after the
  exposure did not clear them on screen.

Changes (made after that pilot, before parts A and B):

1. **E2's weapon by the probe.** After the console's setup the probe's `Gear`
   arms the attacker with E2's weapon and engages it, as it did for the second
   weapon. An exposure counts only the hits whose source is its weapon; hits
   from another source are counted apart (`hits_other_weapon`).
2. **Longer exposures.** Part A's exposures last 60 s. Part A drops the energy
   exposures (the attacker never fired its energy weapon).
3. **Energy by the player's shots.** Part B fires 8 shots at each point:
   the player's weapon at the victim's physical resistance 0, 10 and 200; the
   energy weapon at energy resistance 0, 10, 50 and 100, and the control at
   physical resistance 50 and energy 0. Before each point the probe sets the
   victim's physical and energy resistance and its health.
4. **`Setv` holds or says so.** When the value read after `SetValue` is not the
   one asked, the probe modifies the value by the difference (`ModValue`) and
   writes which method held (`setv BEFORE AFTER BASE METHOD`: 1 SetValue,
   2 ModValue, 3 neither). A shot point whose resistances did not read back as
   asked (± 0.01) is not judged.
5. **Rules 4 and 5 (energy) judge shot points by class** (below): a shot's
   loss falls in one of a few classes (the pilot's base and twice it), so each
   class is checked rather than one D.

## Decision rules

Fixed before the first run. The pilot is reported only; its numbers are not
verdicts. Numbers agree within the tolerance named; *inconclusive* when a rule
lacks its data; models found after seeing the data are reported, not judged.

**Matching (all hit rows).** In an exposure, a hit event on the player from the
attacker (slot 1) goes to the drop closest in time within 0.25 s before to 1 s
after the drop. A *single-hit drop* has exactly one hit; *plain* when that hit
is not a power attack. Losses form classes (sorted, split where neighbours
differ by more than 0.01); *D* of an exposure is the median of its largest
plain class (ties: the smaller loss). A verdict needs at least 10 single-hit
plain drops. Drops without a hit, hits without a drop, drops with several hits,
power hits and two hits closer than 0.5 s (E2's window) are counted and
reported.

1. **E2's one-hit reading.** *Confirmed* when D at R 0 is 6.6 ± 0.005 and, at
   every other of E2's R in the run (10, 50, 100), D is E2's number (2.8376,
   1.5770, 1.2245) ± 0.005; *corrected* when one differs; *inconclusive* below
   10 single-hit drops at R 0. The route is named: `hit events`, or `drops
   only` when no hit event came (then nothing is judged).
2. **D from the weapon record.** For each weapon at R 0, D / the record's base
   damage. *Confirmed* when every judged weapon's ratio is 0.825 (E2's
   6.6 / 8) within 1 %; *corrected* otherwise; at least two weapons judged.
3. **Outside E2's range.** From this run's D at R 0, the loss at R is predicted
   as D·m with m = (f·D/R)^e, f and e the physical damage factor and armour
   reduction exponent of the records (0.15 and 0.365, which E2 read in its
   run), under three bounds: none; the engine's, m held to [0.05, 0.99] (the
   records' minimum and maximum reduction settings); and the reduction 1 − m
   held there. *Confirmed* when D at every judged R agrees with the engine's
   bounds within 0.5 %; *corrected* otherwise. At R 1 and 10000 the bounds
   differ (6.534, 6.576 or 6.27 at R 1; 0.330 or 0.228 at R 10000 for D 6.6):
   the bounds that agree at both are named, *confirmed* when it is the
   engine's alone.
4. **The player attacking.** The victim's loss per shot (a loss of 0 is a
   miss). The loss classes at R 0 (other resistance 0) are the D values. At
   R 10 and 200 every class must agree within 0.5 % with rule 3's form (the
   engine's bounds) from some class at R 0. *Does not fit* when no answered
   shot lowered the victim's health (the route failed, not the formula);
   *confirmed* when every judged point agrees; *corrected* otherwise;
   *inconclusive* when no point at R > 0 is judged (its resistances did not
   read back as asked, or no hit). Whether the hit events name the player as
   the aggressor is reported.
5. **Damage types.** Energy, by the player's shots with the energy weapon, as
   rule 4 with the energy settings: classes at energy resistance 0 are the D
   values; at 10, 50, 100 every class agrees with the form from some D class;
   the control (physical 50, energy 0) has every class equal to a D class
   within 0.5 %. *Confirmed* when every judged point agrees and the control
   holds; *corrected* otherwise. D against the record's typed damage is
   reported. Radiation: health drops and the change of rads per exposure are
   reported, not judged.
6. **Armour.** The physical resistance read with no armour, one and two pieces
   worn, and D in each. *Confirmed* (armour adds its rating to the resistance)
   when the naked read is 0, the read rises by the ratings worn (± 0.01) and
   D fits rule 3's form at the rating sum within 0.5 %; *corrected* otherwise
   (`equals_naked` reports a loss that did not change); *inconclusive* when
   the naked read is not 0.
7. **Derived values of placed actors.** Against M0, the record's listed sum
   (race and actor property lists), and M1: health = listed + 5E +
   (L − 1)(2.5 + 0.5E), action points = listed + 60 + 10A, carry weight =
   listed + 200 + 10S, with L, E, A and S read in the run. Per value,
   *M1 confirmed* (or *M0 confirmed*) when every non-creature actor agrees
   within 0.01; *corrected* otherwise. Creatures are reported apart. A
   least-squares fit of health − listed on 1, E, L − 1 and (L − 1)E is
   reported only.
8. **Death at 0 health.** *Confirmed* (health at 0 kills) when every placed
   actor hurt is dead 3 s after `Hurt`; *corrected* otherwise. The aliased
   and referenced cases are reported with their essential flag and bleeding
   out (the exception the engine leaves open).
9. **`Kill`.** *Confirmed* when every placed actor killed is dead at 3 s and
   its killer is the one asked (the player, or none); aliased cases reported.
10. **IsDead at start.** Among the references read 3D-loaded and enabled:
    *confirmed* when every one whose record carries the dead flag (0x200)
    reads dead and every one without it reads alive; *corrected* otherwise.
11. **Events and their order.** For each actor that died: *confirmed* when
    `OnDying` comes before `OnDeath`, each once, and, for the killing fight, at
    least one hit event comes before `OnDying`; *corrected* otherwise. Every
    sequence is reported.

**A hit's loss is damage.** Each restore of `Watch` returns the health to the
exposure's maximum (± 0.01): *confirmed* when every restore does.

Rows that do not fit this protocol are said so in the result: fire, frost,
electrical and poison damage, limbs, criticals; the player attacking if
`Weapon.Fire` does not hit.
