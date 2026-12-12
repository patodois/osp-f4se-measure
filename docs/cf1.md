# CF1: confirmation batch 1

Original code is MIT OR Apache-2.0. Status: design, fixed before the first run
together with its predictions and decision rules in
[cf1-preregistration.md](cf1-preregistration.md). That file's SHA-256 is pinned
in `tools/cf1_design.py` (`PREREGISTRATION_SHA256`) with the private input's
(`INPUTS_SHA256`), and the harness refuses to prepare a CF1 plan when either
file differs. Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from
a private input, `build/experiments/cf1.json`, never from this repository; it
names every record by a neutral role (`s1`, `p1`, `r1`, `energy`, ...).

## Why

Five rules of the engine's registry were written after looking at the data of
C1, AV1 and DM1 (status `observed`). A rule written after its data is not a
measured rule: it needs a run whose predictions were fixed before it, at points
no earlier run read. CF1 is that run for these five, with the probe mechanisms
those experiments already used and nothing new in the plugin or the probe:

| Rule | Mechanism (from) | New points |
|---|---|---|
| `cond_fn_359_parent_grandparent_c1_v1` | console `set GLOBAL to [player.]getincurrentlocation`, probe `Ask location` (C1) | two other places, their own locations and parents, five other subjects |
| `faction_rank_not_member_c1_v1` | console `getfactionrank`, probe `Ask faction` (C1) | five other subjects, two other factions |
| `keyword_base_form_own_c1_v1` | console `haskeyword`, probe `Ask keyword` (reference and base) (C1) | five other subjects; a keyword the base's own list holds; another race-only keyword and another keyword nothing gives |
| `av_level_relative_zero_av1_v1` (and the pending `av_level_relative_floor_v1`) | console `player.setlevel`, probe `Placed` (AV1) | eleven other bases; player levels 13, 17 and 26 |
| `damage_typed_energy_dm1_v1` | probe `Setv`, `FireAt`, hit counter (DM1) | energy resistances 2, 25, 75, 300 and 20,000; a second energy weapon at 5, 40 and 150; two physical-resistance controls |

## Part A (reads; actors placed at the player; the player's level)

From a level-1 save, never saved:

1. The probe's log is opened; the player is read (`Player`).
2. For each of two places (`p1`, `p2`, interior cells whose location has a
   parent and a grandparent): `coc` to it, 30 s; the player is read. Then, for
   the player and for each subject placed there (`p1`: three, `p2`: two; each
   placed by `player.placeatme BASE 1` and picked by `picklastref`, the pick
   checked by `getisid` into the scratch global):
   - function 67 against the place, both routes (where the subject is; reported);
   - function 359 and `IsInLocation` against the own location, its parent, its
     grandparent and a location outside the chain, both routes;
   - for a placed subject, function 73 and `GetFactionRank` against two
     factions its base does not list (`u1`, `u2`), both routes (`IsInFaction`
     reported);
   - for a placed subject, function 560 and `HasKeyword` on the reference, and
     `Form.HasKeyword` on its base, against a keyword its base's own list holds
     (`own`), one only its race holds (`race_only`) and one nothing gives
     (`none`).
   Console reads go through the scratch global as in C1 (version 3): the
   sentinel -7 first, then the function's value; one console read per batch.
3. At the save's level 1, then after `player.setlevel 13`, `17` and `26` (the
   player read each time): one actor of each of eleven relative-level bases
   (`r1` to `r11`) placed disabled at the player by the probe, its level read
   and the actor deleted (`Placed`, as in AV1's part B).
4. The player is read; `qqq`.

## Part B (the player's energy shots)

A second run from the same save, DM1's builder unchanged
([dm1.md](dm1.md), part B): `coc` to DM1's start place, the hit counter
`osp_hits` attached and armed, the player's health set; one victim in slot 2
(health 1,000, stripped); then, for each point of `cf1_design.SHOT_POINTS`,
the victim's physical and energy resistance and health set by the probe (read
back) and eight single shots of the player's weapon at it (`FireAt`). The
first point of each weapon is its reference (both resistances 0). The victim
is removed; `qqq`.

## What is read, and what is judged

The predictions, the cases judged, the thresholds and what refutes each rule
are fixed in [cf1-preregistration.md](cf1-preregistration.md) and in
`tools/analyze_cf1.py`, which writes `analysis-cf1.json` into the run. A rule's
verdict is `confirmed`, `refuted` or `inconclusive`. A refuted rule is not
corrected by this batch: any rule written from CF1's data is a new `observed`
rule.

## Order and time

Part A: 177 probe calls, 65 of them console reads, about 10 minutes of waits
plus typing. Part B: 71 probe calls, about 6 minutes of waits. Each part loads
the save and quits the game; at most about 45 minutes of game time for both.
