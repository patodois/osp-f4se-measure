# AV1: level, XP and actor values

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every AV1 run; the
design's SHA-256, `av1_design.design_digest()`, is written in each run's plan).
Runs on native Windows; it reads through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)) and the plugin's
player snapshots.

## Questions

1. **Level and XP.** How much XP each level needs, and how XP given to the
   player turns into levels.
2. **Derived values after `setlevel`.** Maximum health, action points and carry
   weight against E1's formulas, read through the probe as well as the
   snapshot, and beyond E1's levels.
3. **Base values.** What the game's base value of an actor value is for an
   actor: the sum of the values its race and its own record list (the records'
   property lists), or, when neither lists it, the actor value record's default.
4. **Relative-level actors.** The level of an actor whose record sets the
   "level relative to the player" flag, at several player levels.
5. **Value changes.** Which part of an actor value (base, maximum, damage) the
   script functions that set, damage, restore and modify it change.

## Where XP comes from, and how we know

| Piece | What | Source |
| --- | --- | --- |
| The player's XP | the XP actor value (its editor ID is in the private input), a row of the snapshot's player actor values (base, current, maximum) | the plugin's ready snapshot on 1.10.163 lists it (all zero at level 1) |
| The XP a level needs | `Game.GetXPForLevel(int)`: "the total amount of XP required to obtain the specified level", native global | public Creation Kit wiki, `GetXPForLevel_-_Game` and `Game_Script` (Wayback copies, dates in `papyrus/stubs/Game.psc`) |
| XP given by a script | `Game.RewardPlayerXP(int, bool abDirect)`: "optionally ignoring any XP gain modifiers" | public wiki, `Game_Script` listing |
| XP given by the console | `player.modav XP_VALUE N`, with the XP actor value's editor ID | the console's command table lists `ModAV`; the effect is what this experiment measures |
| A console condition `GetXPForNextLevel` | in the command table, but its answer goes to the console, which cannot write a file on this build | the ready snapshot's `console_commands` |
| The settings | the XP base B and XP bump U (integers), the XP modifier base M and multiplier K (floats), read by their names in `tools/analyze_av1.py` | the run's ready snapshot (`game_settings`) |

## Design (tools/av1_design.py, version 1)

Two parts, each a separate run from the same level-1 save (a level cannot be
lowered). The probe's calls run only after their console batch, while the
world runs; each block of calls is followed by a mark and a wait, and every
call that changes the game is alone in its batch, followed by a wait.

Part A:

1. `GetXPForLevel(L)` for L = 0 to 101.
2. Snapshot `start`. Base values: `GetValue`, `GetBaseValue`,
   `GetValuePercentage` of each private actor value role on the player and on
   placed persistent actors (`base_values.actors`), and on one initially
   disabled actor placed by `PlaceAtMe` of each base in `base_values.placed`
   (read, then deleted).
3. XP through the console: `player.modav XP_VALUE D` so that the XP given
   totals 10, 50, 100, 199, 200, 201, 474, 475, 476 and 5476; after each, a
   wait of 1.5 s, a snapshot and the probe's player line and XP value.
4. XP rewards through `Game.RewardPlayerXP`, Intelligence 1 unless said: 100
   direct, 100, 17 and 7 not direct, then (Intelligence set to 10) 100 and 2
   not direct and 100 direct, then (Intelligence set to 1) 3 not direct; after
   each a snapshot and a read. The amounts keep the hypothesis's product away
   from a half and tell floor, rounding and ceiling apart.
5. Value changes, for each actor of `changes.actors` and each actor value of
   `changes.avs`: set 50, damage 10, restore 4, modify +7, set 60, restore
   100, modify −3, damage 5. Each step is one probe call that reads the three
   numbers before and after the change in one line; for the player, a
   snapshot follows each step.

Part B:

1. `GetXPForLevel(L)` for L = 0 to 101 (the same reads again).
2. For L = 1 to 12, 20, 30, 50, 75 and 100: `player.setlevel L`, a wait of
   1.5 s, a snapshot, then the probe: the player line, the three numbers of
   health, action points, carry weight and XP, the level of each persistent
   relative-level actor (`relative.references`), and the level of one disabled
   actor placed (and deleted) per base of `relative.placed`.

The private input `build/experiments/av1.json` names the records (plugin file
name and ID within it, and the editor IDs the console needs), and the record
words the analysis compares with: per actor and actor value whether the
race's or the actor's property list names it and the listed sum, else the
actor value record's default; per relative actor its flag, level word and
bounds. Its generator reads the game's master file, so it is not in this
repository (as for E1).

## Decision rules (tools/analyze_av1.py; fixed before the run, not tuned)

Numbers agree when they differ by at most 0.001, unless said otherwise.

1. **XP curve.** Hypothesis: the total XP to obtain level L is
   (L−1)·B + U·(L−1)(L−2)/2, so the step from L to L+1 is B + (L−1)·U, with
   both settings read in the run.
   *Confirmed* when `GetXPForLevel(L)` equals it exactly for every L from 1 to
   101 and every call answered; *corrected* when any differs (the measured
   totals are then the result); else inconclusive. Level 0 is reported, not
   judged.
   **XP given.** The level in each snapshot after a console step must equal
   the highest L whose measured total is at most the XP given (plus the
   start's XP): *confirmed* when every step agrees, *corrected* when one does
   not. Whether the XP actor value is a running total (it equals the start
   plus the XP given at every step) is reported.
   **Rewards.** The gain is the XP actor value's change between two
   snapshots. Hypothesis: a direct reward gives N; one that is not direct
   gives N·(M + K·Intelligence), compared as exact,
   floor, rounded half up and ceiling. *Confirmed* when one of these agrees at
   every step (the result names which); *corrected* when every gain was read
   and none does; else inconclusive.
   **`setlevel` and XP.** Whether the XP actor value after `setlevel L` equals
   the measured total for L is reported as a count.
2. **Derived values.** At each level, the snapshot's maximum and the probe's
   GetValue / GetValuePercentage (agreement within 0.01) against E1's three
   formulas with the attributes read in the same snapshot. *Confirmed* for
   levels up to 50 when every judged value agrees on both read-outs; levels 75
   and 100 are reported separately (beyond E1's points).
3. **Base values.** For each actor and actor value that is not derived
   (health, action points and carry weight are reported apart): when listed,
   `GetBaseValue` must equal the listed sum; when not listed, the actor value
   record's default. Each of the two is *confirmed* when every judged row
   agrees, *corrected* when one does not, inconclusive when none was read.
   Persistent and placed actors are counted together and listed apart.
4. **Relative levels.** For a record with the relative flag, word w and
   bounds (min, max): the level is the player level × w / 1000 rounded one of
   four ways (floor, half up, half to even, ceiling) and held to
   [max(1, min), max] (an upper bound of 0 is none); a record without the flag
   has its word as its level. The result names the ways that agree at every
   point for each actor, persistent and placed apart. A rule is settled only
   for an actor whose points include a non-whole product; none agreeing means
   corrected.
   (Wired as the summary's `relative_levels` verdict after the first part-B
   run, with the rule unchanged: *confirmed* when every settling actor has a
   way that agrees at every point and they share one, *corrected* otherwise,
   inconclusive when no actor settles.)
5. **Value changes.** From the before and after numbers of each step: the
   maximum is GetValue / GetValuePercentage and the damage is GetValue minus
   the maximum. Per function, each of these checks is reported with its count
   of steps where it holds and fails: set (base becomes the amount; the
   maximum moves with the base; the damage is kept), damage (value down by the
   amount; base and maximum kept), restore (value up by the amount or to no
   damage; base and maximum kept), modify (maximum and value change by the
   amount; base kept; or base changes by the amount). A check that holds at
   every step is the finding; mixed checks leave the question open. A
   permanent and a temporary modifier both move the maximum alike, so these
   reads cannot tell them apart: that part stays open whatever the numbers.

## Added after the first runs (reported, not judged)

These were added to the analysis after the runs of 2026-12-05 and decide
nothing; they are there so the next run can judge them as rules:

- `experience_after_setlevel.differences`: the XP actor value minus the
  measured total for the level, per level.
- Per relative actor, `floor_bounds_as_written`: the count of points where the
  floor of player level × w / 1000, held to [min, max] as the record writes
  them (a lower bound of 0 stays 0), agrees.

## What it does not do

- It does not save, and it starts from a level-1 save; both parts leave the
  save as found (the harness checks).
- It reads no XP amount for kills, quests or other game events; the reward is
  the script function's own.
- It names no record in this repository; roles are the operator's labels.
