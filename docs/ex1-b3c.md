# EX1 protocol B3C: quest aliases at the save, set globals, toggled enable parents (parts AQR and XGC)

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

Design 3, written before any run of AQR or XGC. Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Design 4 adds parts B2X and B2L (protocol B2X), design 5 parts AQC, APR and B6M (protocol B6M) design 6 part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins below changed for those, this part is unchanged.
Outcome at best `observed`, labelled by platform; no registry status changes from these runs. A rule an outcome
supports goes to a Windows confirmation with its own pre-registration.

## Rules

| Rule | Part | Read as |
|---|---|---|
| `quest_alias_location_ref_v1` | AQR | a reference alias filled from a forced location by a ref type holds the reference the location's special reference list names for that type, when exactly one row does |
| `quest_alias_location_ref_placed_v1` | AQR | when the list holds no row of the type: the one placed reference of a cell of that location carrying the type, else none |
| `quest_alias_location_ref_distinct_v1` | AQR | rows naming one reference count once (several rows, one reference: that reference; several references: none) |
| `quest_alias_unique_actor_ref_v1` | AQR | an alias filled by a unique actor holds the one placed actor of that base, else none |
| `vm_global_runtime_value_v1` | XGC | after the script sets a global, GetValue answers the value set |
| `xesp_script_change_propagates_v1` | XGC | after the console disables (enables) an enable parent, its child is disabled exactly when the parent's new state, inverted by bit 0, is disabled |

`xesp_child_flag_agrees_chain_v1` is not covered: B3's children carry no own initially-disabled flag (it stays open).

## Aliases, chosen before the run

From the first master's quests that start with the game (quest flag bit 0), every reference alias with no forced
reference, sorted by the four fills above: 179 under the first, 1 under the second, 134 under the third, 562 under
the fourth (none has alias conditions). Selected: 15 of the first, the 1 of the second, 15 of the third (12
predicting a reference, 3 none), 15 of the fourth (12 predicting a placed actor, 3 none), spread over different
quests; quests or locations a DLC overrides left out. Predictions were made with our own record reader and every
record used (alias block, location list, predicted reference, its cell's location) was re-read through the
engine's record printer: 46 of 46 agree (23 list rows of the third kind lie past the printer's 64-byte window and
were checked by size, the visible bytes and the predicted reference's own ref types).

## Procedure

AQR (reads only, at the save's place, first part of a CHAIN): AliasRef of each alias, which answers the quest's
running flag and stage and the alias's reference.

XGC (last part of a CHAIN, it changes the game): for each of B3's 16 non-constant globals, SetGlobal to its stored
value (whole part) plus 7, then GlobalValue. Then the console disables each of B3's 17 enable parents (closed-list
command `FORMID.disable`, one reference by its eight-digit form ID, no argument), 3 s, and RefInfo of each parent
and each of its 19 children; then the console enables the 17 parents, 3 s, and the same reads. The save is never
written.

## Decision rules

- An alias is judged when its quest reads running. It agrees when the reference read is the predicted one (or no
  reference when none is predicted).
- A global is judged when GlobalValue answers after the set; it agrees within 1e-3 + 1e-5 x value of the value set.
- A child read is judged when its parent read in the same state is in the commanded state (disabled after the
  disable, enabled after the enable; otherwise counted as "parent not toggled"). It agrees when its disabled flag
  equals the parent's read state, inverted when bit 0 is set.
- Each rule: **contradicts** when at least 2 judged cases disagree; **supports** when none disagrees and at least
  the minimum was judged (location-list rule 6, the other alias rules 4, globals 12, child reads 20); **open**
  otherwise. The second alias rule has one case and stays open by design.

## What each outcome means

The same outcome in two launches on one platform is reported as `observed` on that platform; nothing changes the
registry. Disagreements name the alias rule and counts only. A quest script may set an alias itself at the start
("no run set its fill" in the rules): such an alias reads against the rule and is reported, not excused.

## Expected time

AQR: 48 probe calls, about 2.5 minutes of waits. XGC: 110 probe calls and 2 console steps, about 5.5 minutes.
