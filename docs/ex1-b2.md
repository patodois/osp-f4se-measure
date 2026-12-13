# EX1 protocol B2: holders never opened or loaded, and the player at the start (part B2R)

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

Design 2 (after the first macOS session): the pins below changed because B1 and B6 changed; this part's reads and
rules are unchanged. Design 3 adds parts AQR and XGC (protocol B3C), design 4 parts B2X and B2L (protocol B2X), design 5 parts AQC, APR and B6M (protocol B6M) design 6 part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins below changed for those, this part is unchanged.
Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private
input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Outcome at best `observed`,
labelled by platform (Linux under Proton); no registry status changes from this run.

## Rules

| Rule | Read as |
|---|---|
| `inventory_unopened_container_counts_v1` | GetItemCount on a container never opened answers its record's fixed entry counts |
| `inventory_start_records_v1` | a holder's first inventory is its record's entries (each count once) and nothing else |
| `inventory_outfit_worn_v1`, `npc_default_outfit_worn_v1` | an actor holds one of each armour of its default outfit and wears it |
| `inventory_carried_weight_v1` | the carried weight is the sum of count times the item record's weight |
| `av_base_records_v1` | an actor value's base starts at the race's plus the base's listed values |
| `av_npc_attributes_plus_four_v1` | an actor's listed attribute reads the listed sum plus 4 |
| `av_level_record_v1` | an untemplated actor with bit 7 of its flags clear is at its record's level |
| `vm_player_base_object_v1` | the player's reference has the player's actor base as its base object |
| `vm_keyword_records_v1` | HasKeyword answers from the base's and the race's keyword lists |

## Holders, chosen before the run

- 6 persistent placed containers of the first master whose base lists at least 2 fixed entries (leveled lists may
  stand beside them; 2 to 7 fixed entries each), no script on the container or its base, read by reference ID
  without loading their cells, none named by an earlier experiment's input; one item no container lists as the
  absent item.
- 6 persistent placed actors of the first master: untemplated bases with bit 7 of the flags clear, a default outfit
  holding armours, a race that lists keywords the base does not, and race or base values listing the seven
  attributes; no script, no enable parent, not initially disabled, not an alias's target, read by reference ID
  without loading their cells (RefInfo reports whether each is loaded).
  Each actor: 14 listed actor values (7 attributes, 7 others), 1 or 2 outfit armours, 0 to 2 fixed entries.
- The player: its reference, its base and level, its base's outfit.
- A table of item weights (record weights of the item kinds the rule reads) for the carried-weight sums.
- Every count, level, flag word and outfit list was read again through the engine's `record_dump` and agreed.

## Procedure

At the save's place, with no console change: the player's RefInfo, Level, Holds of each outfit item, Inventory.
Each container: Holds of each fixed entry and of the absent item first, then Inventory, in its own blocks. Each
actor: RefInfo, Level, Ask sex, Ask keyword (race's, base's when it has one, one of neither), Values of each listed
actor value, Holds of each outfit armour and each fixed entry, then Inventory alone.

## Decision rules

- A read is judged when it answers in its format. A holder is judged when all its listed reads were judged.
- Container counts: **supports** when every judged container's fixed counts equal the record's and the absent item
  counts 0, with at least 4 judged; **contradicts** when any judged container differs; else open.
- Start records: the same over containers and actors (an actor's expected count adds one when the item is also an
  outfit armour).
- Outfit worn (both rules): **supports** when every judged actor holds at least one of each outfit armour and
  IsEquipped answers 1, with at least 4 judged; **contradicts** when any differs; else open. The player's outfit is
  reported beside, not judged.
- Carried weight: a holder is judged when every item its Inventory lists has a weight in the table; the read weight
  agrees with the sum within 0.01 plus 1e-5. **supports** when all agree and at least 3 were judged; **contradicts**
  when any differs; else open.
- Base records: each judged non-attribute value's base (GetBaseValue) against the listed sum within 0.001;
  **supports** when all agree over at least 20 pairs; **contradicts** when any differs; else open.
- Attributes plus four: each judged attribute's base against the listed sum plus 4. **supports** when all agree over
  at least 24; **contradicts** when at least 2 equal the listed sum alone and they outnumber the plus-four reads;
  else open.
- Level: **supports** when every judged actor and the player read their record's level, with at least 4 actors;
  **contradicts** when any differs; else open.
- Player base: **supports** when the base read is the player's base; **contradicts** when it is another; open when
  unanswered.
- Keywords: an actor is judged when its keyword reads answered: race's and base's 1, neither's 0. **supports** when
  every judged actor agrees, with at least 4; **contradicts** when any differs; else open.

## What each outcome means

- The same outcome in both B2R reads (two sessions, two loads): reported as `observed` on Linux for that rule;
  supports and contradicts go to a Windows confirmation. Different outcomes: open.
- Stays open: whether an actor never loaded has drawn its leveled entries (no leveled entry is judged), outfits with
  leveled lists, templated actors, and the carried weight of anything whose weight the table lacks (weapons).

Expected time: about 9 minutes in front of the first B6S of each Linux session.
