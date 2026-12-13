# EX1 protocol INV: the item natives, equipping and carried weight (part INV)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15: parts AMD and AMO are added (protocol AM) and the private input gains AM2's input (SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`); this part's reads, rules and decisions are unchanged; design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`.

Design 14, written before any run of design 14: part LVL is added (protocol LVL) and the private input gains its rows (SHA-256 `390d81601c4c27d2776b1053dd16943c32d015999f9848a9a45bb9570596da8e`); this part's reads, rules and decisions are unchanged; design digest `023e151c593f3055692da079d9336bfa03415a1ee1a59a4f883c145b92bc6047`.

Design 13, written before any run of design 13. Design digest `7772dc28d118e28946079a6aa1f275666cfb834fa94f4b168ea521a386592dcb`; private input SHA-256 `3eac6af38ac3cb17f4f81758d24296c0c64eab37be499658d4b0857d60566dc4`. Linux under
Proton only (the coordinator's order of 13/12). Outcome at best `observed`, labelled by platform; no registry status
changes from these runs. A rule an outcome supports goes to a Windows confirmation with its own pre-registration (the
inventory batch of the yield plan). IT1 (docs/it1.md, Windows, 2026-12-05) ran the same natives' protocol and judged
every native confirmed; this part reads it again under Proton next to the weight and count rules.

## Rules

| Rule | Read as |
|---|---|
| `inventory_item_natives_v1` | GetItemCount answers the model's count; AddItem adds N (of a placed reference its base, and the reference is then in that holder); RemoveItem takes up to N and gives it to its fourth argument when one is named; RemoveAllItems empties the holder into its argument |
| `inventory_equip_natives_v1` | IsEquipped is true for an item the actor wears; EquipItem wears the item (adding one when none is held) and takes off a worn armour sharing a BOD2 bit or a worn weapon; UnequipItem takes it off |
| `inventory_carried_weight_v1` | the weight a holder carries is the sum of count times record weight (DATA's float for MISC, KEYM, BOOK, NOTE, AMMO and ARMO, ALCH's DATA float) |
| `inventory_set_by_caller_v1` | a caller's set count leaves the holder where the console's additem or removeitem to N would |

Routes: `NativesItems` and `NativesEquip` (IT1's two calls of version 2, unchanged), `Inventory` and `Holds`
(read-only), and the console's `player.additem` (on the closed list). `removeitem` is not on the closed list, so
only the additem half of the set rule is read. No change to the probe, the plugin or the command list.

## Items, chosen before the run

- The natives: IT1's private input (version 3) as it ran on Windows: one container base, one misc item, two armours
  sharing a BOD2 bit and a third of that slot, two weapons.
- Weight rows: 6 items of IT1's input of a kind the weight rule reads, weight above 0, none among the natives' items,
  kinds spread (2 MISC, 2 ARMO, 2 ALCH; weights 0.1 to 8); counts 3, 2, 4, 1, 5 and 2, fixed before the run.

## Procedure

At the save's place: the player's inventory (`Inventory`) and each weight row's count (`Holds`); the harness stops
the run within its first minutes when this first block is not answered. Then `NativesItems` (a container placed at
the player and emptied; AddItem 5, RemoveItem 2, RemoveItem 2 to the player, AddItem 3, RemoveAllItems to the
player, the player's RemoveItem 100, a placed misc reference added, dropped, added to the player, DropObject),
60 seconds; `NativesEquip` (two armours of one slot and a third not held, two weapons: AddItem, EquipItem and
UnequipItem in IT1's order, DropObject of a worn armour, RemoveItem of worn ones; every test item removed at the
end), 60 seconds; the player's inventory again. Then per weight row: the console adds its count to the player, and
the row's count and the player's inventory are read.

## Decision rules

- Natives, judged by IT1's analysis code unchanged (`tools/analyze_it1.py`, `natives`): each step's later read
  against the engine's rules applied to the game's read of the step before; a native is confirmed when every one of
  its steps agrees, corrected when one disagrees.
- Item natives: **supports** when AddItem, RemoveItem, RemoveAllItems and GetContainer are all confirmed;
  **contradicts** when any is corrected; otherwise open. Drop and DropObject (no engine rule) are reported.
- Equip natives: the same over EquipItem and UnequipItem.
- Carried weight: a row is judged when the player's inventory is read before and after it; it agrees when the
  weight rose by count times the record weight within 0.01. **supports** when every judged row agrees and at least 5
  were judged; **contradicts** when any disagrees; otherwise open.
- Set by caller (additem half): a row agrees when its count after the console's additem is its count before plus the
  count added. **supports** when every judged row agrees and at least 5 were judged; **contradicts** when any
  disagrees; otherwise open.

## What each outcome means

- **supports** on Linux: `observed` under Proton, to be confirmed on Windows by the inventory batch.
- Stays open in any case: removeitem to a count (the set rule's other half), weapons' weights (WEAP is open in the
  rule), holders other than the player for the weight rule, and what the game does over the carry weight.

Expected time: one launch of about 12 minutes (24 probe calls, 3.8 minutes of waits, 21 console batches, launch and
quit).
