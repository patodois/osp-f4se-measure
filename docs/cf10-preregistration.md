# CF10 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf10_design.py`, design version 1, design digest
`b1feb703bb315e16d64ec69010b13040dc4e80a6c5eb91e16d376b76859a8fcc`), the analysis (`tools/analyze_cf10.py`) and the
private input (`build/experiments/cf10.json`, SHA-256
`345eb660a1d679254660cfda57dd059ca9329d360f75a572f64d627a3cefeebe`).
Original code is MIT OR Apache-2.0. Each run starts from the level-1 test save, is never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. Part A is one run; part B is one run
per launch, at least 5 and planned 8.

## Where the predictions come from

EX1 (an exploration: it changes no status) read these rules on macOS under Wine and on Linux under Proton with the
same outcomes on both. Part B2L, six placed actors read loaded after a move: 35 attributes of five bases with ACBS
bit 0x10 at the listed sum plus 4, none at the listed sum alone; action points at the listed sum plus 60 plus 10
times the agility read, 7 of 7; health of the five bases at one level and endurance the same less the listed sum;
every default-outfit armour held and equipped. Part B6M, ten launches on macOS and five usable of ten on Linux, one
cell: every leveled actor at the level of one of its list's entries (110 and 55 reads, none on no entry), and an
outfit list with LVLD 25 present in 87 of 110 and 39 of 55 reads, inside the 99% band of 0.75 on both.

## Part A: placed actors read loaded

| Rule | Prediction (the engine's rule or the reading) |
| --- | --- |
| `av_npc_attributes_plus_four_v1` | each of the seven attributes' base value is the race's and the base's listed sum plus 4 |
| `av_level_record_v1` | each actor (ACBS bit 7 clear) reads the level its base stores |
| `inventory_outfit_worn_v1`, `npc_default_outfit_worn_v1` | each armour of the base's default outfit is held (count at least 1) and equipped |
| `hyp_action_points_agility` (no registry rule) | action points' base value is the listed sum plus 60 plus 10 times the agility base value read |
| `hyp_health_same_level_endurance` (no registry rule) | actors of the same level and the same endurance base value read show the same health base value less the listed sum |

Points, chosen before the run by our own reader of the first master and each fact read again through the engine's
`record_dump` (all agreed): every placed actor of the first master that is persistent, enabled, with no enable
parent and no script on the reference or its base, whose base is untemplated, with ACBS bit 0x10 set and bit 7
clear, a default outfit with at least one armour, and attributes listed by its race or base; none named by an alias
and neither reference nor base named by any earlier input (EX1's inputs, CF1 to CF9's, and the earlier
experiments'). 8 were found and all are read: 8 bases, 3 interior cells, level 6, every attribute listed at 0 (the
prediction is 4 each), health listed 140 and action points 50, 13 outfit armours (1 or 2 each). No placed actor with
bit 0x10 clear passed the same filter, so the flag-clear readings EX1 also made are not repeated here.

Route: from the level-1 save, the player's health raised to 5,000 and restored (DM1's); for each actor in turn the
health restored, `player.moveto` the actor, 120 seconds, the plugin's snapshot (confirmed, or the run stops), then
RefInfo, Level, Values of the seven attributes, health and action points, Holds of each outfit armour, and the
player's health. Blocks of at most 8 calls, each closed by a mark; no probe call shares a batch with a console
command.

Decision (an actor is judged when RefInfo answers its expected form, enabled and loaded; EX1's protocol, as CF9's: one
disagreeing case is reported, two refute):

- Attributes: a judged attribute agrees when its base value read is the listed sum plus 4 within 0.001.
  `confirmed` when all agree and at least 28 are judged; `refuted` when at least 2 disagree; else `inconclusive`.
- Level: `confirmed` when every judged actor reads its stored level and at least 4 are judged; `refuted` when at
  least 2 read another; else `inconclusive`.
- Outfit (both rules on the same reads): an actor is judged when Holds answers for its armours; it agrees when every
  armour reads a count of at least 1 and equipped. `confirmed` when all agree and at least 4 are judged; `refuted`
  when at least 2 disagree; else `inconclusive`.
- Action points: as attributes, per actor, at least 4 judged.
- Health: actors grouped by level read and endurance base read; in each group of at least 2 the actors off the
  group's most common health base less listed sum disagree. `confirmed` when none does and at least 4 actors are in
  such groups; `refuted` when at least 2 do; else `inconclusive`.

Reported only: actors loaded, the health less listed values and the action points' listed values seen, the player's
health (lowest fraction).

## Part B: one cell's leveled actors over several launches

| Rule | Prediction (the reading) |
| --- | --- |
| `npc_leveled_entry_seeded_pick_v1` | each leveled actor reads the level of one entry of its leveled actor list (the premise: one entry per load; the engine's seeded pick itself is not compared) |
| `npc_leveled_item_chance_none_seeded_v1` | an outfit list with LVLD d gives nothing in d percent of the loads: present in a fraction within the 99% band of 1 - d/100 |

Points, chosen the same way and checked the same way: interior cells of the first master other than EX1's B6M cell,
none named by an earlier input, ranked by the chance trials a load gives among its placed actors that are enabled,
script-free, with no enable parent, not named by an earlier input, reach a leveled actor list through their base or
templates, and whose outfit holds leveled item lists with LVLD above 0, LVLM 0, no global, every entry at level 1 or
below and no nested list with its own chance (EX1's B6M filter: the list gives something unless the chance roll
says none), their leaves not shared with another list of the same outfit. The first cell is read: 8 actors, all on
one leveled actor list of 7 entries (none scaled by the player's level), each outfit with one such list, LVLD 25,
2 leaves: 8 trials a load.

Route: from the level-1 save, the health raised and restored, the cell loaded from the console, 120 seconds, the
snapshot, the player's cell (Ask) and health read, then for each actor RefInfo, Level and Inventory. One load per
launch; at least 5 launches, 8 planned.

Decision (a load counts when the player's cell reads as the listed cell; an actor read is judged when RefInfo
answers its expected form, enabled and loaded; a chance trial is judged when its inventory answers, and the list is
present when the inventory holds one of its leaves):

- Entry: `confirmed` when no judged level matches no entry, at least 30 levels are judged over at least 5 loads;
  `refuted` when at least 2 match no entry; else `inconclusive`.
- Chance: for each LVLD value, `refuted` when at least 40 trials over at least 5 loads give a fraction outside the
  99% band (2.576 standard errors of 1 - d/100); `confirmed` when every LVLD value has at least 40 trials over at
  least 5 loads, all inside; else `inconclusive`.

Reported only: the entries seen per actor, how many actors varied between loads, loads that did not reach the cell.
With the player at level 1 and the entries at levels 1 to 37, which entries are open to the pick is the game's
choice (EX1 saw entries above the first): the reading does not test any level rule.

## What any outcome does

A confirmation moves the rule to `supported` in the engine's registry, within the scope this file states (part A:
untemplated persistent actors with ACBS bit 0x10 set, read loaded; the outfit rules as the equipped flag reads, not
as seen; part B: the premise of one entry per load, and LVLD as the percent chance of nothing for certain-below
lists). The two `hyp_` readings have no registry rule: their outcome goes to the derived-value rule that
`av_base_records_v1`'s plan asks for. A refutation is reported with its numbers and the rule stays pending until a
correction is measured as its own `observed` rule. A run that fails is not judged. Nothing in this file changes
after the run.
