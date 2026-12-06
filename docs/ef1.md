# EF1: effects of the game's own items and spells

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every EF1 run; the
design's SHA-256, `ef1_design.design_digest()`, is written in each run's plan).
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)) and DM1's second
script, `osp_hits`, which holds the actor values the probe reads. Records come
from a private input, `build/experiments/ef1.json`, never from this
repository; cases appear here and in results by their roles only.

No plugin of ours is loaded. Every effect comes from the game's own items and
spells: the probe has the player consume an item (`AddItem`, then
`EquipItem`), casts a spell from the player at the player (`Spell.Cast`),
adds, removes or dispels a spell (`AddSpell`, `RemoveSpell`, `DispelSpell`)
and adds or removes a perk (`AddPerk`, `RemovePerk`). The console changes actor
values (`setav`, `modav`, `restoreav`, `damageav`), the timescale, and sets a
global to the value of a condition function (`set G to player.hasmagiceffect
FORM`, `player.hasspell FORM`, `player.hasperk FORM`).

## The pending rules and what decides them

The engine's 19 pending effect rules (`spec/effects.md` and
`spec/hypotheses.tsv` of the engine). Ordered by how many rules one run's
cases settle; every case is in part A unless named.

| Rule | Decided by | Cases |
| --- | --- | --- |
| `effect_model_apply_records_v1` | yes: an item consumed and a spell cast change their actor values by the records' magnitudes | `heal_rate`, `instant`, `spell_cast`, `fortify` |
| `effect_rate_per_second_v1` | yes | `heal_rate`, `ap_hurt` |
| `effect_duration_real_seconds_v1` | yes: the same rate at timescale 20 and 40 | `heal_rate`, `heal_ts40`, `spell_cast` |
| `effect_change_damage_layer_v1` | yes: base and maximum read during a heal, and a heal at full | `heal_rate`, `heal_full`, `ap_full` |
| `effect_recover_modifier_layer_v1` | yes | `spell_cast`, `fortify` |
| `effect_instant_once_v1` | yes | `instant` |
| `effect_change_modifier_layer_v1` | yes: rads entries of three items | `instant`, `harm_attr`, `cond_add` |
| `effect_detrimental_negative_v1` | yes: two entries flagged detrimental on health and on an attribute | `harm`, `harm_attr` |
| `effect_stack_add_v1`, `effect_stack_refresh_v1` | yes: one case answers both | `heal_twice`, `spell_twice` |
| `effect_conditions_at_start_v1` | yes: an item with two entries conditioned on a perk, the perk added or removed by the probe during the effect | `cond_add`, `cond_remove` |
| `effect_natives_v1` | yes | `spell_cast`, `spell_dispel`, `addspell_short` |
| `effect_addspell_constant_v1` | yes | `addspell_short`, `ability_held` |
| `effect_rads_cut_max_health_v1` | yes: rads raised by the console | `rads_*` |
| `cond_fn_214_magic_effect_v1` | yes: the console's condition function into a global, read by the probe | `fn214` |
| `cond_fn_264_spell_v1` | yes, the same way | `fn264` |
| `effect_start_spell_lists_v1` | partly: placed actors, not a new game's | part B, `spells_*` |
| `effect_addiction_chance_v1` | partly: the chance and its independence from earlier doses, not the engine's draw | part B, `addict_*` |
| `effect_list_record_order_v1` | **no** | none |

**What cannot be measured this way.**

- `effect_list_record_order_v1`. The order of two entries of one list matters
  only where they change the same actor value in opposite directions and a
  floor or cap applies. Our reader of every master's ingestibles and spells
  finds no list with two archetype 0 entries on one actor value whose order
  changes a result (the pairs that exist move the value the same way). The
  rule's measurement needs a test record of ours, which this experiment does
  not load.
- `effect_start_spell_lists_v1`, in part: the rule speaks of a new game's
  actors; EF1 reads actors placed by the probe (disabled, so they never act)
  and the player of the test save. It reads HasSpell for each spell of the
  base's and the race's lists and for control spells in neither; it does not
  test "no other active effect" (HasSpell names spells, not every active
  effect) and leaves templated bases out.
- `effect_addiction_chance_v1`, in part: the rule's draw is ours (FNV-1a over a
  seed); the game's is not readable. EF1 measures the chance per dose and
  whether earlier doses change it, which is what the draw stands for.
- Archetypes other than 0 (the rule leaves their actor values open): their
  changes are reported (the attribute entries of archetype 34), never judged.
- Death and a cell change end no pending rule; they are reported (an actor
  killed with an effect on it; a long effect read across a cell change and
  back). The player's death is not tried: the game reloads its save.

## Parts

Each part is one run from the level-1 test save, never saved. Every part starts
with `coc` to the test cell, attaches `osp_hits` to the player
(`player.aps osp_hits`), sets its 13 actor values, empties the player's
inventory, sets its health base to 1000 (rads and damage never kill it) and
reads every value once; then reads three perks by the console's `hasperk`
(two of them are the conditions of the rads entries; one is the perk of the
conditioned item, `perk_cond`).

- **P, the pilot (reported only).** Rads 100 against health; `heal_rate`,
  `instant`, `spell_cast`, `cond_add`, AddSpell with RemoveSpell after 10 s
  (`addspell_pilot`), `fn214`, the spells of the player and of one placed
  actor, 15 repeated doses, an actor's death. About 7 minutes. It shows the
  new probe functions' lines, which reads move on which layer (including what
  the percentage of rads reads at none), and whether consumption, Cast,
  AddSpell, the perk read-back and the condition functions work at all.
- **A, the shapes.** Every case of the table above but part B's, plus the cell
  change and the death. About 14 minutes.
- **B, start spells and addiction.** The spells of the player and of four
  placed actors; 300 fresh doses and 150 repeated doses of an addictive item.
  About 16 minutes.

## The probe's functions (new)

`EfTrack(plugin, form, how, seconds, extra, mask)`: the first action at once
(consume, cast, AddSpell, RemoveSpell, AddPerk, RemovePerk, DispelSpell, Kill
or none), a second action (on the same form or on the extra form) at a time
given in tenths of a second; reads of the actor values the mask names (value,
base and percentage; maximum = value / percentage) and of HasMagicEffect,
HasSpell or HasPerk of the extra form and HasSpell of the form, after every
`Utility.Wait(0.05)`, written when they change and at least every half
second, with the real time before and after the reads. The mask's bits above
19 name a slot of `osp_hits` (an actor placed by `Spawn`). Each call is alone
in its console batch, with a wait 6 s longer than it runs: the console pauses
the game, so the probe's clock only counts while it is closed.

`EfSpells(plugin, base, s1..s4)`: HasSpell of up to four spells on the player
(base 0) or on one actor placed disabled from a base, at once and one second
later; the actor is deleted.

`EfAddict(plugin, item, av, spell, doses, mode)`: doses of an item, one every
1.5 s, the addiction spell read by HasSpell one second after each. Fresh (mode
1): before each dose the spell is removed if held and the odds actor value
restored by 10000. Repeated (mode 2): the spell is removed only after it is
read; the odds are never reset.

## Cases and decision rules

Magnitudes and durations below are the records' (read from the private input
by the analysis). A rate's total is its magnitude times its duration. The
tolerances are 0.75 s on times, 2 on health and action-point totals, 0.01 on
levels and read-backs; the reads come every 0.05 s, so a rate's part second at
either end is within them. A case is **consistent** with every candidate it
fits; its model is the one candidate it fits (none: it fits none; several:
undecided).

A rule's verdict over its cases: **confirmed** when every case's model is the
engine's candidate; **corrected** when every case's model is one same other
candidate; **unexplained** when a case fits no candidate (all candidates fail
together; reported with its numbers); **inconclusive** otherwise (a case
undecided, cases disagreeing, or data missing).

1. **Rate.** `heal_rate`: an item whose single entry heals 4 a second for 10
   s, consumed with health 200 under its maximum; `ap_hurt`: an item whose
   health entry heals 4.5 a second for 10 s. Candidates: `rate` (slope over 1 s
   to D − 1 s within 10 % of M, total M·D, no jump of M in the first half
   second), `instant_total` (M·D at once), `instant_one` (M at once), and
   `slow_or_none` (under a fifth of M·D, no jump).
2. **Duration.** The time of the last change of a rate or a level, against
   the record's duration: `real` within 0.75 s, in `heal_rate` (timescale 20),
   `heal_ts40` (the same at timescale 40, set by the console and read back,
   set back to 20 after) and `spell_cast` (a spell of one entry, speed +1 for
   7 s, flag 0x2). Corrected when the end at timescale 40 is half the end at 20
   (ratio 2 ± 0.3: the duration follows game time). Reported: the attribute
   entry of `harm_attr` (−1 for 120 s) read at 1 to 11 s and again more than
   two minutes later (`harm_attr_end`).
3. **Recover moves the modifier.** `spell_cast` and `fortify` (an item whose
   entry with flag 0x2 raises a resistance by 250 for 300 s): `modifier` when
   the value and the maximum rise by M, the base does not, the level holds from
   1 s to D − 1 s, and (`spell_cast`) is back to the start after D + 1 s.
   Other candidates: `base`, `damage` (value moves, maximum does not), `none`.
4. **Instant.** `instant`: an item whose health entry heals 9 at once (and
   whose rads entry adds 12), health 100 under its maximum. Candidates:
   `instant` (M within half a second, nothing more), `spread`, `none`.
   Reported: `ap_hurt`'s action-point entry (+50 at once; action points
   regenerate by themselves, so it is not judged).
5. **Damage layer.** `heal_rate` (from damage), `heal_full` (the same at full
   health) and `ap_full` (an action-point entry of +50 at full): `damage` when
   base and maximum do not move and, at full, the value never rises above the
   first maximum. Corrected when the maximum rises by the entry's total
   (`modifier`).
6. **Modifier layer (rads).** The rads entries of `instant` (12),
   `harm_attr` (7) and `cond_add` (4), each flagged detrimental: `modifier`
   when the rads value moves by M, its base does not and its maximum moves with
   it; `base`; `damage`. The direction is reported. At a rads value of 0 the
   percentage may read 0; the maximum is then taken as the base (an
   assumption the pilot's rads reads check).
7. **Detrimental sign.** `harm` (an entry that removes 30 health at once) and
   `harm_attr` (an attribute entry of −1 for 120 s, flags 0x4 and 0x2), both
   flagged 0x4 with a positive magnitude: `negated` when the value falls by M,
   `positive` when it rises by M. Reported beside it: the direction of every
   rads entry (also flagged 0x4) and of the addiction-odds entry of
   `addictive_one`. The sign verdict does not use them: the rads direction is
   the modifier rule's question, and judging it twice would tie the two claims.
8. **Stacking.** `heal_twice`: the healing item twice, the second 2 s after
   the first (health 300 under its maximum). Candidates by total, slope from
   t2 + 0.5 s to 9.5 s, and end: `add` (2·M·D, 2·M, t2 + D), `refresh`
   (M·t2 + M·D, M, t2 + D), `ignore` (M·D, M, D). `spell_twice`: the spell cast
   twice, 3 s apart: `add` (+2 from t2 to D, +1 to t2 + D, 0 after),
   `refresh` (+1 to t2 + D), `ignore` (+1 to D). `effect_stack_add_v1` is
   confirmed when both cases add, `effect_stack_refresh_v1` when both refresh;
   each is corrected when both cases agree on another candidate. Reported:
   `heal_two_items` (the healing item, then 2 s later another item whose
   entry has the same magic effect and heals 11 a second): `both`,
   `replaced` or `first_only` by total, which tells whether stacking is keyed
   by magic effect or by source.
9. **Conditions at the start.** `cond_add`: an item with two health entries
   of 10 s, one healing 2 a second when the player lacks a perk, one 3 a
   second when it holds it; the player lacks it; the probe adds it 3 s after
   the item (read back by HasPerk). `cond_remove`: the same with the perk held
   and removed at 3 s. Candidates by total: `at_start` (2·10 = 20, then 3·10 =
   30), `continuous` (2·t2 + 3·(10 − t2), then 3·t2 + 2·(10 − t2)),
   `both_entries` (50), `none` (0). A case without the perk's read-back (0
   then 1, or 1 then 0) is undecided.
10. **Rads cut health.** The console raises rads by 100 and then by 400 more
    (`modav`), restores health, reads; damages health by 50, reads; and takes
    the rads back. Candidates: `cut` (health at full = the first full value
    less the rads read; less 50 after damage), `no_cut` (the first full value;
    less 50). Judged at rads 100 and 500, full and hurt.
11. **Natives.** `spell_cast`: HasMagicEffect of the spell's magic effect 0
    before, 1 from 0.5 s to D − 0.5 s, 0 after D + 0.75 s, and HasSpell of the
    spell 0 throughout (a cast spell is not held); `spell_dispel`: the spell
    cast and dispelled at 2 s: HasMagicEffect 1 before, 0 and the speed back
    from 0.5 s after; `addspell_short`: HasSpell 1 after AddSpell, 0 after
    RemoveSpell. Confirmed when all four hold; corrected when any fails.
12. **AddSpell holds the entries.** `addspell_short`: AddSpell of the 7-second
    spell, RemoveSpell at 30 s: `constant` (+1 from 1 s until the removal, 0
    after), `duration` (0 after 8 s, end at 7 s), `none`. `ability_held`: an
    addiction spell (spell type 10) whose archetype 0 entry with flag 0x2 adds
    1 to a counter actor value, added and removed at 5 s: `constant` or `none`.
    Reported: the archetype 34 entries of that spell, of an ability
    (`ability_attr_held`, +1 to an attribute) and of an addictive item
    (`addictive_one`).
13. **Condition functions 214 and 264.** Each read is two console sets, each
    followed by a read of the global by the probe: first the sentinel −7, then
    the function's value. `fn214`: has magic effect (the resistance item's
    effect) before the item and during it; expected 0, 1. `fn264`: has spell (an
    ability) before AddSpell, after it, after RemoveSpell; expected 0, 1, 0.
    Confirmed when every value is the expected one and every sentinel read −7;
    corrected when a value differs; inconclusive when a sentinel is missing.
14. **Model apply.** The records' magnitudes reached, in any shape: total
    change of health 40 (`heal_rate`), 9 (`instant`), speed level 1
    (`spell_cast`), resistance level 250 (`fortify`), and every consumed item's
    count rising by one with AddItem and falling back with EquipItem.
15. **Start spells (part B).** Confirmed when every listed spell reads 1 and
    every control 0 one second after placing; corrected when the player, or a
    placed actor whose lists read at all, shows a listed spell 0 or a control 1;
    inconclusive when every placed actor reads 0 for every spell (a disabled
    actor's lists may not be built).
16. **Addiction (part B).** Fresh doses count when the odds read before the
    dose equal the first fresh dose's (the reset held). The record's chance
    (0.1) is judged by the 99.9 % Clopper-Pearson interval of the fresh rate:
    corrected when outside; inconclusive when wider than 0.15; then the
    repeated rate against the fresh by a two-proportion test: corrected when
    P < 0.001 (earlier doses change the chance), confirmed otherwise.

## Power

The shape cases are deterministic up to the read times: the candidates of each
case differ by at least 7 health in their totals (conditions), 8 (stacking),
36 (rate against instant), or 2 s in their ends, against tolerances of 2 and
0.75 s; a game that follows any one candidate is told apart from the others
with certainty. What can go wrong is a game that follows none: the case then
fits nothing and the rule's verdict is `unexplained`, published with its
numbers. The simulated games of `tests/test_experiment_ef1.py` (one following
every engine rule, one with refresh, conditions read continuously, durations in
game time and no rads cut) give the right verdict for every rule they vary.

Addiction (exact binomial, 300 fresh doses): the chance 0.1 lies in the
interval (and the interval is under 0.15 wide) with probability 0.999 when the
true chance is 0.1, 0.96 at 0.07 or 0.13, 0.72 at 0.15, 0.64 at 0.05, 0.05 at
0.2, 0.07 at 0.03 and 0 at 0 or 0.25. So EF1 tells 0.1 from no addiction at a
first dose and from twice the record's chance; it does not tell 0.1 from 0.05
or 0.15. The independence test (150 repeated doses, 2,000 simulated pairs)
rejects with probability 0.001 when the repeated rate is 0.1, 0.05 at 0.15,
0.36 at 0.2 and 0.97 at 0.3.

## What EF1 does not do

- No plugin of ours, so no test record: the order of entries is not measured.
- No level other than 1 (the save's); no NPC's effects but the death case.
- The player's death is not tried.
- The pilot's numbers are reported, never judged.
- Models found after seeing the data are reported, not judged.
