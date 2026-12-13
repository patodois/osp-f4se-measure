# EX1 protocol B6M: a leveled cell chosen for its chance lists, collection aliases, placed actors (parts B6M, AQC, APR)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15: parts AMD and AMO are added (protocol AM) and the private input gains AM2's input (SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`); this part's reads, rules and decisions are unchanged; design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`.

Design 14, written before any run of design 14: part LVL is added (protocol LVL) and the private input gains its rows (SHA-256 `390d81601c4c27d2776b1053dd16943c32d015999f9848a9a45bb9570596da8e`); this part's reads, rules and decisions are unchanged; design digest `023e151c593f3055692da079d9336bfa03415a1ee1a59a4f883c145b92bc6047`.

Design 13, written before any run of design 13: part INV is added (protocol INV) and the private input gains its rows (SHA-256 `3eac6af38ac3cb17f4f81758d24296c0c64eab37be499658d4b0857d60566dc4`); this part's reads, rules and decisions are unchanged; design digest `7772dc28d118e28946079a6aa1f275666cfb834fa94f4b168ea521a386592dcb`.

Design 12, written before any run of design 12: part SAS is added (protocol SAS) and the private input gains its rows (SHA-256 `816c09c8fb7f9f228520cfafb932344c9f03bad0aad99b10b64c750c242c395d`); this part's reads, rules and decisions are unchanged; design digest `63ab1606dc421394976358020d619c09e5698c8d1dbe27504a11a4a2749ef1a5`.

Design 11, written before any run of design 11: parts GRD and GRU reach their row from B1's first cell in short hops, with an early stop when the player does not move (protocol GRD); the private input changes for them only (SHA-256 `140998ee8066a070d1af1fcfa9f417f933f1ef022476d3bb87211874f75a5e89`); this part's reads, rules and decisions are unchanged; design digest `78d3d29626e42d64582631e37640a4c446d7a681420ad808f7224d075d92be5c`.

Design 10, written before any run of design 10: parts GRD and GRU reach their row by a move to a reference (protocol GRD) and the private input gains the two references (SHA-256 `fb42cc72ab97affe78a48dba93cd4623b466feec6fb390281bdd05334e1fdc07`); this part's reads, rules and decisions are unchanged; design digest `d21aa733ffa74957eadbf93a1a305f019fe8794a01b3fafac1740f0ba0494a99`.

Design 9, written before any run of design 9: parts QSR, GRD and GRU are added (protocol GRD) and the private input gains their rows (SHA-256 `fed1799b69d84958328ca8d9ed7cda4a3a79a8e746100d879fbedc4859ebca0a`); this part's reads, rules and decisions are unchanged; design digest `0838bc012de8ff5dd7c57dafe5f3e1b7591d5b0e029d80ac6a1acfaa7dfdd4b5`.

Design 8, written before any run of design 8: after every cell load or move of the player, the platform's wait (macOS and Linux 60 seconds, Windows 120; macOS had 30 in design 8's first commit, digest `88242476b407`, which no macOS run used) and then the plugin's snapshot, confirmed by the harness's retries (the run stops otherwise), before any probe call: CF9 version 2's gate. Linux's B6M of design 5 lost every read after loads of 31 to 36 seconds against the 30-second wait. Reads, rules and decisions are unchanged; design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`.

Design 5 (design 4's second commit), written before any run of these parts. Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private input
SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Outcome at best `observed`, labelled by
platform; no registry status changes from these runs. A rule an outcome supports goes to a Windows confirmation with
its own pre-registration. Design 6 adds part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins changed for those,
these parts are unchanged.

## Why

- B6S's chance-none outcome on Linux (10 loads) was a selection fault: its chance lists sat inside a parent list
  whose entry reaching them is gated at a level the actors never had, so most trials could not give the item at all.
  B6M keeps B6's two rules, reads and decision rules and changes only the cell and which lists count as trials.
- AQR row 16 of design 3 was a collection alias; the probe answers such an alias with `-1` (not a reference alias)
  and design 3's analysis counted that as an empty alias that agreed with its prediction. From this design the
  analysis reports it as `not_reference_alias` and does not judge it (AQR's outcomes on macOS stay as they were:
  that rule was open in both runs).

## Rules

| Rule | Part | Read as |
|---|---|---|
| `npc_leveled_entry_seeded_pick_v1` | B6M | as protocol B6 |
| `npc_leveled_item_chance_none_seeded_v1` | B6M | as protocol B6, on chance lists that are certain below (next section) |
| `quest_collection_alias_location_refs_v1` | AQC | a collection alias filled from a forced location by a ref type holds, while its quest runs, the distinct references the location's special reference rows of that type name, in first-row order |
| `world_actor_placed_position_v1` | APR | a placed actor in a cell never loaded stands at its stored position |

## Chosen before the run

- B6M: an interior cell whose placed leveled actors (unscripted, enabled, no alias, named by no earlier input) wear
  an outfit that lists as a direct item a chance list (chance none above 0, no maximum, no global) that is certain
  below: every entry at level 1 or less with entry chance 0, each a leaf or a list with chance none 0 that is again
  certain below. An outfit's items are each evaluated once, so such a list gives one of its leaves exactly when its
  chance none does not apply. Of the cells found, the one with the most such trials per load: 11 actors, one list
  each, chance none 25; every link of each actor's template chain names the same outfit. Each reference, its base
  and stored position, and the list (chance none, flags, entries) were re-read through the engine's record printer:
  all agree. Only lists marked certain are judged (design 2 and 3 inputs carry no mark and are judged as before).
- AQC: from the first master's quests that start with the game, every collection alias filled from a forced
  location by a ref type: 30, of which 2 have a quest or location a DLC overrides (left out). 28 kept (137 predicted
  members, one predicted empty, none above its alias's initial-fill maximum where one is set). Each alias block
  (collection id, maximum, alias id) and each predicted reference (placed, not deleted, carrying the ref type) was
  re-read through the engine's record printer: 28 of 28 agree; the location's rows themselves lie past the printer's
  window and were read by our own reader only.
- APR: 12 persistent, enabled, unscripted actors in 12 interior cells no experiment loads, drawn at random, plus
  B2X's 8 actors (4 interior, 4 exterior): 20. Every reference, base and stored position re-read through the record
  printer: 20 of 20 agree.

## Procedure

- AQC (read only): for each alias, AliasCollection (the quest's running flag and stage, the count, every member, the
  count again).
- APR (read only): RefInfo of each actor (found, disabled, loaded, position).
- B6M: protocol B6's procedure on the B6M cell (health raised, the console's load, 30 s, the cell read, then per actor
  reference, level, sex, inventory and the player's health).

## Decision rules

- AQC: an alias is judged when its quest runs and the read is complete (members read equal the count, the count the
  same at the end, every member a reference). **supports** when every judged alias holds exactly the predicted
  references in the predicted order and at least 8 were judged; **contradicts** when at least 2 judged aliases differ
  and they outnumber the agreeing ones; else open. The same members in another order are reported apart and count
  as differing.
- APR: an actor is judged when the read reference is the expected one. It agrees when every coordinate is within
  0.5 units of the stored one (B3's tolerance). **supports** when all agree and at least 12 were judged;
  **contradicts** on 2 or more disagreeing that outnumber the agreeing; else open. The largest difference is reported.
- B6M: protocol B6's rules over the B6M loads only (B6S and B6M samples are never pooled).

## What each outcome means

- The same outcome on two platforms goes to a Windows confirmation for that rule.
- Stays open in any case: collection aliases filled any other way, aliases a DLC overrides, actors in cells that were
  loaded, and chance lists nested under level-gated entries.

Expected time: a first launch of about 13 minutes (AQC about 2, APR about 1, B6M about 4, the rest launch and quit),
then about 8 minutes per further B6M load; ten B6M loads per platform.
