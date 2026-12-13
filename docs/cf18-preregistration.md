# CF18 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf18_design.py`, design version 1, design digest
`ea56d7b400d4006da19f37c295b5553314fa6786d02b769a1806bbd3c2ad6681`), the analysis (`tools/analyze_cf18.py`) and the private input (`build/experiments/cf18.json`, SHA-256
`afe5be0354bf5fdb96d2426328478c4fd5cf5f3097b17fea99f31cb1739b7814`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. The probe is compiled on the bench from
this commit's `papyrus/osp_probe.psc` and pinned by its SHA-256 in the run sheet; the batch calls no revision 2 read.

## The points

Chosen before the run by our own reader of the first master (records read by our parsers), which follows the
engine's model of inventories (`crates/fo4-vm`, the item natives, equipping, record weights) and of leveled item lists
(the determined scope of `inventory_leveled_list_v1`). The engine binary is not run in this batch; each prediction is
the model's answer for the record facts read. Left out everywhere: every form an earlier private input named, with
these exceptions:

- The two weapons of the equip natives: every playable weapon of the first master is named by some earlier input
  (inventories, lists, censuses). Two one-handed melee weapons that no earlier natives or equip protocol used.
- The leveled lists: the 8 lists of the cases are new; 4 lists nested under one case, and all 42 items the lists can
  give, were named by earlier inputs (as contents of other lists or holders). The point of the rule is the list.

Linux runs under Proton of an exploration (EX1 parts INV, LVL and QSR) observed every rule here at other points; none
of their forms is reused (they are earlier inputs).

- Natives: a container base with no contents and no script; a misc item; three armours of one body slot (a full body
  suit), none held at the start; two one-handed melee weapons.
- Weight rows: 6 items with no script, 2 of each kind (MISC 1.0 and 4.0, ARMO 4.0 and 8.0 without an object
  template, ALCH 0.1 and 0.5), counts 3, 2, 4, 1, 5 and 2.
- Leveled lists, each inside the rule's determined scope (no list in its tree with a chance of nothing, a maximum
  count, a global, a keyword chance, an epic chance or an override name, no unknown flag bit, no entry with byte 10
  set), no weapon and no scripted item among the items, at most 40 possible outcomes: one entry (given once); a
  choice of three of one level, flags 0 (once); a choice of six, flags 0, given 3 at once; a choice of four, bit 1,
  given 3 at once; a use-all list of three (once); entries at several levels, flags 0; entries at several levels, bit
  0; a list of four nested lists (once). 100 draws each at the save's level; the two level cases again at level 20.
- Quests: the first master's quests after the official plugins' overrides, never named before: 135 carry DNAM bit 0
  and 988 do not; 64 with the bit and 32 without, spread evenly over each in ID order.

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `inventory_item_natives_v1` | IT1's items protocol on the new container base and misc item (steps 0 to 11) | each step's counts and GetContainer as the engine's rules give them from the game's read of the step before (IT1's model, `tools/analyze_it1.py`, `STEPS`) |
| `inventory_equip_natives_v1` | IT1's equip protocol on the three armours and two weapons (steps 12 to 25) | each step's counts and IsEquipped as IT1's model gives them; equipping one armour takes off the other of its slot, equipping one weapon takes off the other |
| `inventory_carried_weight_v1` | 6 rows | the player's GetInventoryWeight rises by count x record weight (within 0.01) |
| `inventory_set_by_caller_v1` | 6 rows, the additem half | GetItemCount after the console's additem of N is the count before plus N |
| `inventory_leveled_list_v1` | 8 cases at the save's level, 2 at level 20 (10 calls) | every draw is an outcome the list can give at the level read (IT1's evaluator under its H0) |
| `quest_start_game_enabled_v1` | 64 quests with DNAM bit 0; 32 without, reported | a quest with the bit runs |

## Decision

- Natives: IT1's analysis code unchanged. A native is confirmed when each of its steps agrees, corrected when one
  disagrees, inconclusive when a step is unread. `inventory_item_natives_v1`: confirmed when AddItem, RemoveItem,
  RemoveAllItems and GetContainer are all confirmed; refuted when any is corrected; inconclusive otherwise. Drop and
  DropObject (no engine rule) are reported. `inventory_equip_natives_v1`: the same over EquipItem and UnequipItem.
- Carried weight: a row is judged when the player's inventory is read before and after it. Refuted when any judged row
  disagrees; confirmed when none does and at least 5 were judged; inconclusive otherwise.
- Set by caller: a row is judged when both counts answer. Refuted when any disagrees; confirmed when none does and at
  least 5 were judged; inconclusive otherwise.
- Leveled lists: a call is judged when it wrote its start line, at least 50 valid draws and the same player level at
  its start and end. Refuted when any judged call holds a draw outside the outcomes; confirmed when none does and at
  least 6 calls were judged; inconclusive otherwise. The rule does not say how a choice is made: the frequencies are
  reported with IT1's goodness test against an even choice, never judged.
- Start quests: a quest with the bit is judged when Running answers. Confirmed when every judged one runs and at least
  30 were judged; inconclusive otherwise. Never refuted here: the test save is two minutes into a new game, so a
  script may have stopped a quest since; the quests without the bit are reported (running or not), never judged.

## What each outcome means

- Confirmed: the rule held at new points on native Windows; the registry's own review decides its status.
- Refuted: the rule's model is wrong at those points; the disagreeing steps, rows or draws are reported by role.
- Stays open in any case: the removeitem half of the set rule (it needs the console's `removeitem`, not on the closed
  command list), weapons' weights (WEAP is open in the weight rule), holders other than the player for the weight rule,
  actors' levels for the lists (only a container's, which is the player's, is read), the fields outside the lists'
  determined scope, and how a choice is drawn.
- Not in this batch: the three ammunition rules EX1 observed on Linux (`inventory_weapon_ammo_two_draws_v1`,
  `inventory_leveled_max_count_first_forms_v1`, `inventory_weapon_ammo_actor_own_v1`) need about 35 minutes of their
  own.

Expected time: one launch of about 25 minutes (131 probe calls, 43 console batches at 8 s, 14 minutes of
waits, the 300 s launch).
