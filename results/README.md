# Measured results: Fallout 4 game formulas

Results measured in the running game with our measuring plugin and an
experiment harness, `tools/run_experiment.py` with its analysis scripts ([docs/harness.md](../docs/harness.md)).
Each file gives the SHA-256 of the plugin build that ran. The E1 and E2 runs used a v8 build from the
project's private history (`30a15d92…`); this tree's v9 source has the same snapshot and node-dump code
(v9 adds the packet sequencer, inactive without an installed packet), so the harness can drive a build of it; that combination has not been run yet.
The `Harness commit` column names the commit that ran, which for E1 and E2 is in that private history.

 Game: Fallout 4 1.10.163.0. Script extender: F4SE 0.6.23. Each file
holds numbers, the method, versions and SHA-256 of the private evidence only
([format](../docs/harness-results.md)); `python3 tools/harness_result.py check
results/*.json` verifies that. One run is one observation, not a settled rule.

L is the character level; E, A and S are the Endurance, Agility and Strength
attributes (1 to 10). Formulas are for the maximum value (base plus
attribute and level contributions) observed after `setlevel` and `setav`.

| Experiment | What was measured | Formula / numbers | Game | F4SE | Platform | Harness commit | Date | File |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | Maximum health vs level and Endurance | 80 + 5E + (L-1)(2.5 + 0.5E); 44 points, levels 1 to 50, largest residual 6e-14 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E1 | Maximum action points vs level and Agility | 60 + 10A (no level term); largest residual 1e-13 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E1 | Maximum carry weight vs level and Strength | 200 + 10S (no level term); largest residual 6e-14 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E2 (conditional) | Health lost per hit from one NPC attacker vs player damage resistance R = 0, 10, 50, 100 | loss = D x (0.15 D / R)^0.365 with D = 6.6 (loss at R = 0): observed 2.8376, 1.5770, 1.2245 vs predicted 2.8376, 1.5770, 1.2245 (residuals under 5e-6); power fit exponent -0.365 over three resistances. Conditional: hits per window are not observed; the smallest repeated loss is taken as one hit | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e2-windows-2026-12-05.json](e2-windows-2026-12-05.json) |
| M1 v2 | Player ground speed, forward key alone, level ground | 373.7 units/s (least-squares slope over 12 accepted segments of 1.5 to 3 s; intercept -38.3 units; largest residual 7.0 units) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | fb5c351 | 2026-12-05 | [m1-windows-2026-12-05-v2.json](m1-windows-2026-12-05-v2.json) |
| M1 v2 | Player ground speed, forward key after one Caps Lock tap | 92.6 units/s (16 accepted segments of 0.75 to 3 s; intercept -2.0 units; largest residual 1.3 units) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | fb5c351 | 2026-12-05 | [m1-windows-2026-12-05-v2.json](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 | First-person camera height over the third-person root, at rest | 120.49 units in all four dumps of two runs; horizontal offset 0 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 | Game camera frustum near and far words, first person at rest | near 15, far 12000 in all four dumps | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 (inconclusive) | Standing jump: gravity and apex | Not settled. v1: fit gravity 1123 units/s^2 (standard error about 207), apex 79.5, rms 4.96 (passes the 5-unit rule by 0.04); v2: rms 17.6, fails. Highest sample in each run 82.2 and 82.4 units above the ground | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |
| AV1 | Total XP to obtain level L (the game's script function, through the probe) | 200(L-1) + 75(L-1)(L-2)/2, so the step from L to L+1 is 200 + 75(L-1); exact at all 101 levels 1 to 101 in both parts (level 0 reads 0). 200 and 75 are the running game's settings, read in the same run | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 | XP given through the console, and the level it gives | The XP actor value is a running total of the XP given (10 of 10 steps from 0); the level rises exactly at the totals above: 199 gives level 1, 200 gives 2, 474 gives 2, 475 gives 3, 5476 gives 11 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 | XP from the script reward function | Direct: N. Not direct: N(1 + 0.03I) with I the Intelligence, kept as a fraction (17 at I = 1 gave 17.51, 2 at I = 10 gave 2.60, 3 at I = 1 gave 3.09, within the stored value's float precision); 8 of 8 rewards. No rounding of any kind agrees | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 (reported) | XP after `setlevel L` | The level's total plus 1 at all 16 levels from 2 to 100; 0 at level 1. Reported, not judged | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 | Maximum health, action points and carry weight after `setlevel`, through the probe and the snapshot | E1's three formulas: 45 of 45 judged values at 12 levels from 1 to 50 on both read-outs, and 6 of 6 at levels 75 and 100 (health 307 and 382 at E = 1) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 (corrected) | Base value of an actor value against the records' property lists, or the actor value's default when none lists it | Listed: 37 of 75 agree. The 38 others: every NPC's seven attributes read the listed sum plus 4 (35 rows, 5 actors, persistent and placed); one creature's heal-rate multiplier reads 200 where 100 is listed (2 rows); one player value reads 1 where 0.5 is listed. Not listed: 43 of 45 read the default; two player resistances read 5 and 10 where the default is 0. NPC health and action points are not the listed sum (2 of 18 derived rows agree; numbers in the file) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 (corrected) | Level of an actor whose record sets "level relative to the player", at 17 player levels from 1 to 100 | The written rule (a lower bound of 0 read as 1) fails at player level 1 for a word of 750: the level read is 0. Seen after the run, not judged: floor(L x w / 1000), held to the record's own bounds (0 as the lower bound stays 0, 0 as the upper is none), agrees at all 170 points of the 10 relative actors; a word of 1500 at level 11 gives 16, 750 at level 10 gives 7. At L = 7 and 20: w = 750 gives 5 and 15; w = 1100 with bounds 20 to 35 gives 20 and 22 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| AV1 | Set, damage, restore and modify of an actor value (script functions; 2 actors x 2 values x 8 steps) | Set: the base becomes the amount, the maximum moves with it, damage kept (8 of 8). Damage: the value drops by the amount, base and maximum kept. Restore: the value rises by the amount, at most to no damage. Modify: the maximum and the value move by the amount, the base does not. Whether modify is a permanent or a temporary modifier cannot be told by these reads | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | b5eaa43 (runs), a2216c1 (analysis) | 2026-12-05 | [av1-windows-2026-12-05.json](av1-windows-2026-12-05.json) |
| IT1 | Leveled item list given by AddItem to an empty container, documented fields (200 draws per case at player level 1) | The written model holds for 13 of 20 judged tables: one entry; a uniform choice of three (74, 68, 58); a count N without the each-count flag gives one pick times N, with it N separate picks; the list's chance of nothing 50 (107 none of 200); the use-all flag; highest level only without the all-levels flag; a list in a placed container's record gives the same distribution as AddItem (p 0.35) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 | Player level and leveled lists (parts A and B, levels 1, 10, 20, 30) | Highest-level-only and all-levels lists follow the written level rule at all four levels (200 draws each; p 0.05 to 1.0) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (corrected) | Entry chance byte (LVLO byte 10) | A per-entry chance of nothing of b/100: b = 66 gave 139 none of 200 (132 expected); entries of 60, 90 and 95 under use-all fit (p 0.29); b = 155 has no effect (104 none of 200 with the list's chance 50, p 0.57), so values above 100 are ignored | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (corrected) | List global (LVLG) | The global's runtime value replaces the list's chance of nothing: a global of 100 over a list chance of 0 gave 200 of 200 none. A global of 95 over 80, with a maximum count of 3 on nested lists: 190 of 200 none by AddItem, 193 of 200 from the placed container; consistent with the global replacing and with the maximum count; the variants are not told apart by these counts | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (corrected) | Maximum count (LVLM) on a use-all list | Only the first M entries in the record's order are given: M = 3 over six entries gave the same three items in 200 of 200 draws at each of the levels 1, 10, 20 and 30. A uniform pick of M and a cap after the draw both fail (chi-square 3800 on 19 degrees of freedom) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (reported) | Keyword chance (LLKC), override name (ONAM), epic chance global (LVSG) | LLKC: no effect seen on the counts (200 of 200 the expected set). ONAM: none (148 none of 200 with the list's chance 75, p 0.74). LVSG: not settled, the case is unexplained: the weapon it gives came with 60 to 130 rounds of ammunition in steps of 10 in every draw, which no model gives; weapons from lists come with ammunition, so the ammunition, not the field, may be the difference | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 | Start inventory: the player and a placed actor without a template | Both agree with the engine's reading of the records (2 items worn, weight 1, value 20; the player's carry weight 210 on both read-outs) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (reported) | Start inventory: two placed actors whose base has a template, with template flags 129 (the inventory bit 0x100 not set) | Both hold their own record's outfit, not the template's (the engine leaves templates open). An actor whose template flags include the inventory bit was not tested: the design chose these two as inventory-templated without checking the flags | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 (reported) | Start inventory: containers in the save's place, never opened | The script extender's item listing lists no form for them, so they are not compared item by item; their inventory weight and value equal the sums of their records' fixed entries exactly (0 and 1500; 3850 and 52000). A container with lists differs: its weapons match except two given by both a fixed entry and a list (3 and 2 held where 1 is fixed), and 434 rounds of 24 ammunition kinds are held that no entry names; its value reads 134235231, not explained | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 | Over-encumbrance at the carry weight and one unit above (210) | At 209 and 210: not over-encumbered, ground speed 373.7 and 370.9 units/s (10 and 12 accepted segments). At 211: over-encumbered on both reads (right after and 1 s later) and 92.5 units/s (10 segments), the walk speed M1 measured (92.6). The rule is weight greater than carry weight. No actor value in the snapshot changed between the three states | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 | GetItemCount, GetContainer and IsEquipped around AddItem, RemoveItem, RemoveAllItems, Drop, DropObject, EquipItem and UnequipItem | All eight natives follow the engine's rules at every step. EquipItem of a second armour in the same slot shows on the read 1 s later, not on the read right after. DropObject of the item drops the tracked persistent reference (its container reads none afterwards). Equipping an item not held adds one. AddItem of a weapon by script gave no ammunition | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| IT1 pilot (inconclusive) | The same draws, 10 per case | Inconclusive by design (fewer than 150 draws); its numbers are in the file. One call of 10 arguments never ran, so the pilot has 38 of 39 calls answered | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 20060d6, 3c76ffe, 70cbea7 (runs), 965565c (analysis) | 2026-12-05 | [it1-windows-2026-12-05.json](it1-windows-2026-12-05.json) |
| C1 | Condition functions 67 (in a place), 359 (in a location), 70 (sex), 71 (in a faction), 73 (faction rank), 448 (has a perk), 560 (has a keyword), 46 (dead), 74 (a global's value), read by the console's own evaluation of the function and by the Papyrus native of the same meaning (part A) | All nine confirmed: 99 judged cases agree with the expectation written before the run (player, two record actors, three placed actors); the console route answered 126 of 126 reads; in all 103 cases where both routes answered they gave the same value. A faction listed at rank 0 gives 1 and rank 0; listed at -1 gives 0; a runtime rank of 2 (console or script) gives 1 and 2; `Kill` gives dead 1; `SetValue(5)` gives 5. A race keyword: the reference has it, the base's own keyword list does not (0 for all six subjects) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (noted) | The values the request asked to note | Rank of a faction the actor does not list: -2 on both routes, for all six subjects asked (not -1). The parent and the grandparent of the current location: 1 on both routes for every subject in or near the place (13 cases) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (reported) | Where a record actor is | The game's AI places an actor its record puts in the place: at the save's hour 11.8 neither of the two was there; at hour 23 one was (280 units from its record position, 67 gives 1 for the place, 0 for another) and the other was in the parent location's exterior, not loaded (67 gives 0 for its record's place; 359 gives 0 for its own location and 1 for the parent). Two other candidates, in two other places, were away too. The condition reads where the actor is, not its record. A reference ID as prefix (`set G to ID.Function`) never runs in the console; `prid` then no prefix does (10 of 10 checks by `getisid`) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (reported) | Ammunition with a weapon given by a leveled list, and given directly (part B, 200 draws per list and level, 20 per direct gift) | A list's weapon came with its own ammunition in every draw: 60 to 140 by 10 (mean 96.5 at level 1, 98.6 at 20) for one weapon, 2 to 10 (5.8, 5.7) for another; the same at levels 1 and 20 (p 0.41, 0.65); a melee weapon none. Given directly by AddItem the same weapons came with 30 to 70 by 10 and 1 to 5 in every draw, unlike IT1's natives read (none). Added after the run, not judged: the list's amount fits the sum of two draws each uniform over the direct range (p 0.32, 0.74, 0.31, 0.17) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (reported) | Start inventory of two placed actors whose base has a template with the inventory bit 0x100 set | Both hold items only their own record names (1 and 2 such forms; 0 of the 27 items only the template names), plus 2 and 4 forms neither names: the start inventory did not come from the template. Per-flag template fields were not read | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (inconclusive) | IT1's list with a global of 95 over a chance of 80 and a maximum count of 3, the global set to 0 and 50 | The global is a constant: `SetValue` read it back at 95 both times, so this is IT1's case again: 189 and 186 of 200 none. Under IT1's rules, pick first (p 1.0, 1.0) and cap after (p 0.75, 0.19) both fit; the first M in record order fails | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 (corrected, one unexplained) | Maximum count (LVLM) on use-all lists whose entries carry a chance of nothing (part C, 200 draws each) | First list (2 of 5 entries): 2 items in 200 of 200 draws; every variant fails (cap after p 2e-23), unexplained. Second list (2 of 4): 55 of 200 none; cap after and ignored fit (p 0.41), pick first and the first M fail (p below 1e-45). Added after the run, not judged: "roll each entry's chance, then keep the first M entries that gave something, in record order" fits both (p 0.48, 0.41) and IT1's "first M" when no entry has a chance | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| C1 pilots (reported) | Pilot P (21 calls) and second pilot Q (26 calls) | P: the console's `set` takes a number (3) and a function of the player (1); a record actor addressed by ID prefix left the sentinel. Q: found where the record actors were and how the console can address them (row above) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | e21eda2, 0059628, f1d58be, 3a6a3c2 (runs), 251a18a (analysis) | 2026-12-05 | [c1-windows-2026-12-05.json](c1-windows-2026-12-05.json) |
| AL1 (corrected order) | The settlement parent quest's workshop collection in a new game: count and members in order (`GetCount`, `GetAt`) | 37 members, the engine's 37, at t0, t60 and t300 (quest stage 20 from t0) in every new game. The order is not the engine's, nor placement order, nor form-ID order (Kendall distance 0.38 to 0.46), and it is not fixed: four new games gave four different orders of the same 37 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 | The same collection of three add-on parent quests, and of the add-on where the engine's search stays open | 1 and 1 member, the engine's; 4 members, the engine's set, in an order that also changes between games. The open search: 2 members, exactly the engine's two named candidates | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 (corrected) | A reference alias with 51 candidates (optional, in the loaded area, closest) | Empty at t0, t60 and t300 (no candidate loaded at the start). Moved by the player's position onto two candidates of one cluster, then the quest stopped and started (part C): the closest candidate both times (37 and 58 units away), not the engine's first among the loaded (576 and 336 units) nor its first overall. In A the only loaded candidate (6,119 units); the alias refilled by itself on the move before any restart; a small move within the cluster did not refill it | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 (open) | The second several-candidate alias (30 candidates), and 5 of the 8 one-candidate aliases chosen | Their quests are started by a story event: a plain `Start` returns false, and the game logs that an event-scoped quest cannot start outside the story manager. 45 of the engine's 48 one-candidate aliases are in such quests. The actor candidates were loaded, enabled and 44 to 63 units from the player | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 | The three one-candidate aliases of the one quest that starts | Each holds the engine's candidate, read in the same call right after `Start`. The quest's own scripts reverted the game about 6 s later (twice); later reads are lost | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 | Controls: a unique-actor alias, two created aliases (an object, an actor), an external alias and its source | All confirmed at t0, t60 and t300 in four new games: the unique actor; a reference created at run time (0xFF) of the create base; the external alias holds its source alias's reference, the engine's | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 (reported) | Constant globals (record flag 0x40) | `SetValue` is refused (value unchanged, "cannot set the value of a constant" in the script log); the console's `set` changes the value read back (10 to 100, 100 to 0, 50 to 0) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 | Epic-chance global (LVSG) of six leveled item lists against twins without it, 200 or 400 draws per case, ammunition apart | At the record values 100, 100, 100, 50, 10, 10: no difference seen in items, value, weight, ammunition or nothing drawn (smallest p per pair 0.36, 0.35, 0.47, 0.11, 1.0, 0.37). With the global set to 0, 0, 0, 0, 100, 100: no difference in five; one armour list differs from its own record-value draws on weight only (p 0.00018; items 0.023), not from its twin without LVSG. Control: no set of drawn items took two values, so the value measure is not shown to see instance modifications | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| AL1 pilots (reported) | Pilots 1 (44 calls) and 2 (85 calls, 63 answered) | Pilot 1: every read answers; the console's `set` changed a constant global; a room load did not start a one-candidate quest. Pilot 2: the candidates were loaded yet `Start` was refused; the one quest that started reverted the game | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 4e855f5, 9568bc4, f37ab75 (runs), 2e4ffd6 (analysis) | 2026-12-05 | [al1-windows-2026-12-05.json](al1-windows-2026-12-05.json) |
| DM1 | E2's one-hit reading: health lost per hit from one NPC attacker (E2's weapon, record base damage 8) at player damage resistance R = 0, 10, 50, 100, each hit counted by hit events (part A, 60 s per R) | One hit: 6.6, 2.8376, 1.5770, 1.2245 (35, 24, 48 and 47 single plain hits), E2's numbers within 0.005. A power attack is 1.5 times (9.9, 4.9354, 2.7428, 2.1297). E2's 9.9 and 13.2 clusters were a power hit and two hits; no two hits came within 0.5 s | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | Loss at R = 0 against the weapon record's base damage, three melee weapons | loss = 0.825 x base: 6.6, 11.55, 18.975 for bases 8, 14, 23 (35, 21, 21 hits); power hits 1.5 x that | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | The formula outside E2's resistances and at its bounds, from D = 6.6 | loss = D x clamp((0.15 D / R)^0.365, 0.05, 0.99), the multiplier held to the settings' bounds: R 1 gives 6.534 = 0.99 D (unbounded 6.576), R 200 gives 0.9508 (predicted 0.95077), R 10000 gives 0.33 = 0.05 D (unbounded 0.228); 34, 51 and 42 hits. Holding the reduction 1 - m to the bounds fails at both ends | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | Worn armour and the damage resistance actor value (player at R 0, one piece then two) | The resistance read rises by the ratings worn (0, 10, 12) and the loss follows the formula at that sum: 2.8376 and 2.6549 (predicted 2.65491), 48 and 44 hits | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (corrected) | The player's single shots at a placed actor whose physical resistance the probe set and read back (R 0, 10, 200; 8 shots each, 24 of 24 hit) | Every hit at R 0 lost 26, twice the weapon's base 13, so the rule's prediction from 26 fails: 14.3165 at R 10, 4.7969 at R 200. Added after the run, not judged: loss = 2 x D x (0.15 D / R)^0.365 with D the base (13), the factor 2 after the reduction, fits both within 3e-6. The hit events name the player as aggressor and flag no power or sneak attack; the factor is unexplained (the pilot saw 13 and 26 mixed) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (corrected) | Energy damage, by the player's shots with a weapon of typed energy damage 24, at the actor's energy resistance 0, 10, 50, 100, and a control at physical 50, energy 0 | The same shape as the row above: 48 at energy resistance 0 (7 hits, 1 miss), 33.0591, 18.3725, 14.2657 at 10, 50, 100 (8 each), = 2 x 24 x (0.15 x 24 / R)^0.365 within 4e-6 (added after the run, not judged; the energy settings read in the run are 0.15 and 0.365). Control: 48, physical resistance does not reduce energy damage | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (reported) | A radiation weapon on the player at radiation resistance 0 and 50 | At 0 the attacker, moved onto the player by the design, punched and never fired (no radiation hit). At 50: 8 hits, each adding 64.4391 rads = 100 x (0.15 x 100 / 50)^0.365 (64.43907), 100 being the pilot's rads per hit at 0 (record typed damage 10); the health the player can have falls with the rads | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (corrected by the rule; see the note) | A hit's loss is damage: Watch's restore of health after the attacker's hits | 5 of 55 restores reached the maximum. 49 were capped by rads (1000 - 579.95) in the radiation exposure and 1 had a hit land between the restore and its read (1000 - 2.8376); the other 5 melee restores all reached 1000. The rule did not allow for the rads cap, so the item is not settled by this run | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | Death at 0 health: DamageValue of an actor's health past 0 | A placed actor: dead within 3 s, OnDying then OnDeath 3.2 s later, killer none. An aliased actor: the same. An essential aliased actor: not dead, bleeding out at 0 and 1 s, no longer at 3 s, no event | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | `Kill`, with the player and with no killer | Placed actors: dead, the killer as asked (the player; none) on both events; an aliased actor the same. An essential aliased actor: not dead, bleeding out at 0, 1 and 3 s, no event | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 | Events of a death and their order | Each of the 5 deaths: one OnDying, then one OnDeath about 3.2 s later. A killing fight between two placed actors gave one hit and no death in 15 s (in the pilot: 8 hits of 0.825 x base 23, then the death; OnDying named the fighter, OnDeath 9.5 s later named none) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (corrected) | IsDead of placed actors in two cells loaded from the level-1 save, against the record's dead flag (0x200) | 7 of 7 flagged read dead; 5 of 6 unflagged read alive. One unflagged actor read dead, lying as the flagged ones lie, in this run and in the pilot, among live hostile actors; whether it was killed after the load is not known | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 (corrected health) | Health, action points and carry weight of six placed actors (levels 2 to 14) against their records | AP = listed + 60 + 10A and CW = listed + 200 + 10S for all six (a creature too). Health: E1's player formula fails for all; the listed sum holds for four (levels 5 to 14); two (levels 2 and 6, E 4) read listed + 10(L - 1). Not explained | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |
| DM1 pilots (reported) | Pilot P, versions 1 and 2, then 3 (15 s exposures) | Version 1 failed (the player died to radiation; extra snapshot); version 2's first start left the game after 12 s, before its scripts ran; the second ran whole (79 of 79): the attacker kept its own weapon and the probe's resistance set on the placed actor did not take, which version 3 fixed | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 2aeb544 (runs and analysis) | 2026-12-06 | [dm1-windows-2026-12-06.json](dm1-windows-2026-12-06.json) |

Method for E1: one level-1 save; 44 points, each setting the level and all
seven attributes, one changed attribute at a time; Perception, Charisma,
Intelligence and Luck at 10 as negative controls (no effect seen); a
step-by-step versus single-batch proof on eight points in two fresh game
processes before the measurement; least-squares fit of constant, L-1, X-1 and
(L-1)(X-1) per outcome.

Method for E2: one attacker with a fixed weapon (file base damage 8) and the
player at four damage-resistance values, 20 windows of 0.5 s each; health and
the six body conditions restored before every window; no god mode. 68 of 80
windows accepted (12 with zero loss rejected: zero loss cannot show that the
game advanced). 0.15 and 0.365 are the running game's physical damage factor
and armour damage-reduction exponent settings, read in the same run. The
summary's `accepted_measurement` is false on purpose: without hit events the
per-hit reading rests on the one-hit assumption.

Prior, unpublished: the same E1 formulas, and the same E2 losses at R = 0, 10
and 50 (R = 100 was not reached there), were measured in November 2026 on
macOS under Wine (Highball) with an earlier plugin build; those runs have no
result file in this repository, so they are not a second published
observation.

Method for M1 ([docs/m1.md](../docs/m1.md), decision rules fixed before each
version's run): one save, level ground; timed key holds between node dumps
taken with the console open (the world paused); positions are the player's
third-person root. Speed is the slope of distance against hold time, so the
start and stop show in the intercept, not in the speed. Version 1 met
obstacles ahead of the save's spot at two headings (its out/back pairs there
were rejected as blocked) and left Shift did not change the speed, so its
speeds are not measured; version 2 goes away from those obstacles first and
uses a Caps Lock tap for the second key set. The labels "walk" and "run" in
the summaries are the rule's reading (the slower and the faster key set); the
game's key bindings were not read. The jump's times run from the jump key to
the console key, and the frame at which the console actually pauses the
world varies by more than the method allows: one sample in version 2 sits 60
units below its neighbours at the same delay.

Method for AV1 ([docs/av1.md](../docs/av1.md), design and decision rules
committed before the runs): two runs, parts A and B, each from the same
level-1 save in a fresh game process, never saved. Reads come from our script
probe's log (`papyrus/osp_probe.psc`, matched by tag; 317 of 317 and 391 of 391
calls answered) and from the plugin's player snapshots. Part A reads the XP
curve, base values on the player, three persistent NPCs and two initially
disabled NPCs placed and deleted by the probe, XP given through the console
and as rewards, then the value changes; part B reads the curve again and steps
`setlevel` through 17 levels, reading the player's derived values and the
levels of three persistent and nine placed actors. The relative-level verdict
and the two reported-only reads were wired after the runs, from the runs'
own logs, with the written rule unchanged. On the two placed (disabled)
actors, GetValue of action points, carry weight and the heal-rate multiplier
read the listed raw value while the base read the same as on the persistent
actors; only the base is judged there.

Method for IT1 ([docs/it1.md](../docs/it1.md), design and decision rules
committed before each run): a pilot and parts A and B, each from the same
level-1 save in a fresh game process, never saved; reads from our script
probe's log (38 of 39, 35 of 35 and 34 of 34 calls answered) and the plugin's
player snapshots; speeds from node dumps as M1. Each draw gives the list to one
placed empty container, reads and empties it, in one session (0.05 to 0.13 s a
draw); the exact outcome distribution of every model variant is tested by
chi-square with pooling. Three changes came between the runs, each committed
before the next: version 2 after the pilot (a fourth maximum-count variant,
"the first M", added after the pilot's ten draws showed it); version 3 after
part A, whose start reads found none of their six holders because the save
sits in a test place, not where the design assumed, so part B places the
three actors and uses that place's containers. The container record sums and
the "not listed" mark were added after part B's run, from its own log, and are
reported, not judged. The summary's `accepted_measurement` is false: some
rules are corrected and one case is unexplained.

Method for C1 ([docs/c1.md](../docs/c1.md), design and decision rules
committed before each run): pilots P and Q and parts A, B and C, each from the
same level-1 save in a fresh game process, never saved; 21 of 21, 26 of 26,
227 of 227, 17 of 17 and 4 of 4 probe calls answered. Each condition function
is read two ways: the console sets a scratch global to a sentinel and then to
the function's value (`set GLOBAL to [player.]FUNCTION PARAMETER`, on the
player or on the console's pick), and our probe reads the global; the probe
also calls the Papyrus native of the same meaning. Which script function each
condition index names comes from the public condition index list of the
engine's earlier game (index = opcode minus 0x1000) and from the order of the
game's own script command table, which the harness reads. Four changes came
between the runs, each committed before the next: version 2 after the pilot
(part Q, because neither record actor was found near the player), version 3
after Q (the hour set to 23; record actors picked with `prid`; their place
expected from the probe's own read of where they are), version 4 after part
B (part C, because the list global turned out to be a constant, which the
design had not checked; the analysis judges that case at the value read
back, and names IT1's byte-10 rule exactly). Two models were added after the
runs and are reported, not judged. The analyses were run again on the Mac
with the final code. The summary's `accepted_measurement` is true for the
condition rows only; part B and C rows carry their own verdicts.

Method for AL1 ([docs/al1.md](../docs/al1.md), design and decision rules
committed before each run): pilot 1, part A and part C from a new game started
from the main menu (the startup console command loads the start place; no save
loaded), part B from the level-1 save; each a fresh game process, never saved.
44 of 44, 89 of 96, 33 of 33 and 38 of 38 probe calls answered (A lost its last
7 reads to the quest that reverts the game, as planned). Aliases are read by
the probe (`Quest.GetAlias`, then `ReferenceAlias.GetReference` or
`RefCollectionAlias.GetCount` and `GetAt`); references are reported by their
place in the engine's list. Leveled lists are drawn by AddItem into one placed
empty container, read with value, weight and ammunition apart. Four versions,
each committed before the next run: version 2 after pilot 1 (second global
values, moves to the candidate itself), version 3 after pilot 2 (aliases read in
the start call; event-scoped cases dropped), version 4 after A (part C, because
A's move to the cluster did not take). Pilot 2 ran at version 2 and is not in
the summary. Part C was run on the iMac by the Sol (the Codex agent there), from
the run sheet in the measurer's notes. The analyses were run again on the Mac
with the final code; one analysis-only change after the runs reads pilot 1's set
test (console first) as open for `SetValue`.

Method for DM1 ([docs/dm1.md](../docs/dm1.md), design and decision rules
committed before each run): parts A and B from the level-1 save, each a fresh
game process, never saved; 60 of 60 and 100 of 100 probe calls answered. Hits
are counted by a second script of ours attached to the player by the console
(`OnHit`, re-registered on each hit, and remote `OnDying` and `OnDeath`); in
part A one actor attacker is armed and held on the player by the probe, the
player's health is read about every 0.07 s for 60 s per case and restored at
half, each drop is matched to the hit events from 0.25 s before to 1 s after,
and only hits of the case's weapon count (power hits apart). In part B the
player fires single shots through the probe at a placed actor whose
resistances and health the probe sets before each point and reads back. Three
versions, each committed before the next run: version 2 after the first pilot
(the player kept alive by a guard, the attacker moved onto the player),
version 3 after the second (the attacker armed by the probe, 60 s cases,
energy by the player's shots, the resistance read back). A and B ran at
version 3; the pilots are not in the summary. Both parts were run on the iMac
by the Sol (the Codex agent there), from the run sheets in the measurer's
notes. The analyses were run again on the Mac with the final code and gave the
same files. Two models were added after the runs and are reported, not judged.
