# EX1 protocol B6: leveled actors across loads (part B6S)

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

Design 2 (after the first macOS session, before any B6S run): the player's health is also read after the load and
in every actor's block, recorded and never judged; the reads and rules are otherwise unchanged. Design 3 adds parts AQR and XGC (protocol B3C), design 4 parts B2X and B2L (protocol B2X), design 5 parts AQC, APR and B6M (protocol B6M) design 6 part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins below changed for those, this part is unchanged.
Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private
input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Outcome at best `observed`,
labelled by platform (Linux under Proton); no registry status changes from this run.

## Rules

| Rule | Read as |
|---|---|
| `npc_leveled_entry_seeded_pick_v1` | each leveled list an actor reaches yields one of its stored entries per load (the engine's own pick is a seeded hash and is not expected to match the game's) |
| `npc_leveled_item_chance_none_seeded_v1` | a leveled item list in an actor's outfit whose chance-none byte is not zero gives nothing that percent of the time |

## Actors, chosen before the run

- One interior cell of the first master, not the test save's place and named by no earlier experiment's input,
  whose 14 placed actors (none persistent, none with an enable parent, a script or an alias) all reach a
  leveled actor list through their bases: 6 reach a list of 9 entries, 5 one of 7 and 3 one of 3 (three lists). Every
  entry is an actor base; all but one entry of each of the two longer lists store their own level with bit 7 clear
  and distinct, so the read level names the entry; the last entry of those two lists is scaled by the player's level
  (bit 7 set).
- 9 of the actors wear an outfit that reaches leveled item lists with chance-none 50: 21 lists in all (3 actors with
  1, 6 with 3), no two lists of one outfit sharing an item, so a held item names its list.
- The actors' bases and templates store aggression 0 or 1 and no script. Their factions' relations to the player are
  not checked, so the player's health is raised to 5,000 before the load (DM1's) and each launch ends within minutes.
- Every entry list, entry level and flag word and every chance-none byte was read again through the engine's
  `record_dump` and agreed.

## Procedure

Each launch is one sample: from the test save (never saved), the health raised, the console's load of the cell,
30 s, the parent cell read, then for each actor in a fixed order RefInfo, Level, Ask sex and Inventory (each actor in
its own block). Ten launches over two sessions.

## Decision rules

- An actor's read is judged in a load when the cell read names the cell and RefInfo answers the expected reference,
  enabled. A load counts when its cell read names the cell.
- Entry pick: an actor-load's level matches the entries whose stored level (bit 7 clear) equals it; when none does,
  it matches the list's entries scaled by the player's level, which no read level rules out (counted apart as
  unresolved). **supports** (the premise of one stored entry per load) when every judged actor-load matches at least
  one entry, over at least 30 judged actor-loads and 5 loads; **contradicts** when any judged actor-load matches
  none; else open. Reported beside, not
  judged: per actor, how many distinct entries the loads showed, and how many actors showed only the list's first
  entry (the one a level-1 player qualifies for; the engine's pick does not weigh entry levels).
- Chance none: one trial per actor-load and listed chance list; present when the actor holds any item the list can
  give. For each chance-none value, the fraction present against 1 minus chance-none over 100, inside a band of
  2.576 standard deviations (binomial, normal approximation). **supports** when every value with at least 20 trials
  is inside its band and none has fewer; **contradicts** when a value with at least 20 trials is outside its band;
  else open.
- Both rules are judged only over the B6S runs together (`tools/analyze_ex1.py --across`).

## What each outcome means

- supports: reported as `observed` on Linux; a Windows confirmation with its own pre-registration follows. The pick
  itself stays open by design (the engine's seed is not the game's).
- contradicts: the pending rule's premise failed on Linux; the Windows bench confirms before anything changes.
- Stays open: lists whose entries share a level, entries scaled by the player's level (bit 7 set), chance-none values
  other than 50, and actors that are persistent or already loaded before the save.

Expected time: about 6 minutes per launch, ten launches.
