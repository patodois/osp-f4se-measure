# EX1 protocol B2X: derived actor values and B2 with its actors loaded (parts B2X and B2L)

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

Design 4, written after the design 2 and 3 sessions on macOS and Linux and before any run of B2X or B2L. Design
digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Outcome at
best `observed`, labelled by platform; no registry status changes from these runs. A rule an outcome supports goes to
a Windows confirmation with its own pre-registration. Design 5 adds parts AQC, APR and B6M (protocol B6M) design 6
part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins changed for those, this part is unchanged.

## Why

Part B2R, read at the save's place on macOS and Linux with the same numbers, left five rules contradicted or open for
reasons that are not the rules': the actors had never been loaded (outfit worn: items held, nothing equipped; carried
weight: negative totals), and the values that differed from the listed sums were all derived ones. Those reads
suggest the hypotheses below; they are named `hyp_` because no registry rule states them yet.

## Rules and hypotheses

| Name | Part | Read as |
|---|---|---|
| `av_npc_attributes_plus_four_v1` | B2X, B2L | on a base whose ACBS flags carry bit 0x10, each of the seven attributes' base value is the race's and the base's listed sum plus 4 |
| `hyp_attr_flag_clear_floor_one` | B2X, B2L | with bit 0x10 clear, each attribute's base value is the listed sum, raised to 1 when the sum is below 1 |
| `hyp_action_points_agility` | B2X, B2L | the action points' base value is the listed sum plus 60 plus 10 times the agility base value read |
| `hyp_health_flag_clear_listed` | B2X, B2L | with bit 0x10 clear, the health base value is the listed sum |
| `hyp_health_same_level_endurance` | B2X, B2L | with bit 0x10 set, two actors of the same level and the same endurance base value read show the same health base value minus listed sum |
| `inventory_outfit_worn_v1`, `npc_default_outfit_worn_v1` | B2L | a loaded actor holds and has equipped every armour of its default outfit |
| `inventory_carried_weight_v1` | B2L | a loaded actor's carried weight is the sum over its inventory of count times the item's listed weight |

## Actors, chosen before the run

- B2X: the first master's placed actors that are enabled, carry no script, have no alias and were named by no earlier
  experiment's input, whose base has no template and a fixed level (bit 7 clear). Taken: every one whose base has bit
  0x10 set and a nonzero listed attribute (9 references, 5 bases), every one with bit 0x10 clear (3), and 3 more with
  the bit set at levels not yet covered; one reference per base. 8 actors: 6 with the bit set (levels 3 to 50, two
  pairs at the same level), 2 with it clear. Each reference and base (flags, level, no template, base named) was
  re-read through the engine's record printer: 8 of 8 agree.
- B2L: B2R's six actors (5 with the bit set, 1 with it clear), unchanged.

## Procedure

- B2X (read only, at the save's place, first part of a CHAIN): per actor its reference, level, and the value and base
  value of the seven attributes, health and action points. Nothing is moved or loaded.
- B2L (last part of the CHAIN): the player's health is raised to 5,000 (DM1's). For each B2R actor in turn: the
  console restores the player's health, moves the player to the actor (its cell loads), waits 30 s; the probe reads
  the actor's reference (enabled, loaded), level, the listed values (value and base value), each default-outfit
  armour (count, equipped), the inventory (carried weight and items), then the player's health (recorded, never
  judged). The only new console command is the player's move to a reference, accepted only for B2R's actors.

## Decision rules

- A B2X actor is judged when its reference reads as the expected one and enabled; a B2L actor when it also reads as
  loaded. Base values agree within 0.001.
- Attributes plus four: **supports** when every judged attribute of a bit-set actor agrees and at least 12 were
  judged; **contradicts** when the reads that disagree outnumber the agreeing ones and at least 2 agree with the listed
  sum alone (the alternative); else open.
- Flag clear, floor one: judged over every attribute of a bit-clear actor (at least 7); alternatives the listed sum,
  the sum plus 1 and the sum plus 4. Same supports and contradicts rule as above, against the best alternative.
- Action points: **supports** when every judged actor agrees and at least 6 (B2X) or 4 (B2L) were judged;
  **contradicts** when at least 2 disagree and they outnumber the agreeing; else open.
- Health, flag clear: **supports** when every judged bit-clear actor agrees (at least 1); **contradicts** on 2 or more
  disagreeing that outnumber the agreeing; else open.
- Health, same level and endurance: **contradicts** when any group of 2 or more actors of one level and one endurance
  shows two different differences; **supports** when at least one such group exists and none differs; else open. All
  differences are reported with their level and endurance, so a formula can be proposed for a later design.
- Outfit worn: **supports** when every armour of every judged actor is held and equipped and at least 4 actors were
  judged; **contradicts** on 2 or more actors with an armour not held or not equipped that outnumber the others.
- Carried weight: an actor is judged when every inventory item's weight is in the private weight table (else it is
  counted as unjudged); the read total agrees within the design's weight tolerances. **supports** with at least 2
  judged and none disagreeing; **contradicts** on 2 or more disagreeing that outnumber the agreeing.

## What each outcome means

- The same outcome on two platforms (macOS and Linux) goes to a Windows confirmation for that rule or hypothesis; a
  hypothesis that is supported there still needs a registry rule written before it can count.
- Stays open in any case: actors with templates or levelled bases, scripted actors, and every derived value other
  than these three.
- Risk: B2L loads up to six cells with the player present. With health at 5,000 and restored before each move, a death
  is unlikely; if the game loads a save the harness stops the run and nothing of it is judged.

Expected time: one launch of about 18 minutes (B2X about 5, B2L about 10, the rest launch and quit).
