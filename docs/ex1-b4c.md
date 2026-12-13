# EX1 protocol B4C: condition functions through the console (part B4C)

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

Design 6, written before any run of B4C. Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Design 7 adds parts MLT and MLR (protocol MLT); the pins
changed for those, this part is unchanged. Outcome at best `observed`, labelled by platform; no registry status
changes from these runs. A rule an outcome supports goes to a
Windows confirmation with its own pre-registration.

## Scope

The backlog's batch B4 lists twelve condition functions. C1 (Windows, published) already read 67, 70, 71, 74 and 359
by the console and by the Papyrus native; they are left out here. Function 1 (distance) needs placed references
loaded near the player and is left for a later design. B4C reads the other six: 47 (item count), 56 (quest
running), 58 (quest stage), 59 (stage done), 72 (is the reference's base) and 14 (actor value).

A read here settles the function's value at the save, through the console's own evaluation of the function. It
does not test a condition list in a quest's own context (a stage log entry, a run-on target other than the player
or none), which the rules' own planned measurements need; that half stays open.

## Rules

| Rule | Read as |
|---|---|
| `cond_fn_47_item_count_v1` | 47 on the player is the count of the item named that the player holds |
| `cond_fn_56_quest_running_v1` | 56 is 1 when the quest named runs, else 0; with the player as subject the same |
| `cond_fn_58_quest_stage_v1` | 58 is the quest's current stage; with the player as subject the same |
| `cond_fn_59_stage_done_v1` | 59 is 1 when the stage named of the quest named is done, else 0 |
| `cond_fn_72_reference_base_v1` | 72 on the player is 1 when the base named is the player's base, else 0 |
| `cond_fn_14_actor_value_v1` | 14 on the player is the current value of the actor value named |

## Route

C1's route 1: the console evaluates a condition function as the value of `set GLOBAL to [player.]FUNCTION ARGS`
into one scratch global of the game that no quest reads (the one EF1 and PK1 used), set first to a sentinel (-7);
the probe then reads the global (GlobalValue). A sentinel left means the line did not run: "not answered". The
console output file is not used: on this game build the game wrote no such file (Windows, 2026-12-05).

The closed console list (`tools/experiment_core.py`, pattern `set`) gains four function shapes, each a full match
with form IDs only: `[REF.]getitemcount FORM`, `[player.]getquestrunning FORM`, `[player.]getstage FORM` and
`getstagedone FORM STAGE` (a plain number). The design's safety check accepts a `set` only when it is the sentinel or
one of this input's rows, into this input's scratch global; nothing else is set.

The reference answer of each row is the Papyrus native of the same meaning, read through the probe before and after
the console reads: IsRunning, GetStage, GetStageDone, GetItemCount (Holds), the player's base (RefInfo), GetValue
(Values).

## Rows, chosen before the run

- 56: 8 quests that start with the game (each with at least two stages) and 4 that do not, chosen at random among the
  first master's quests no DLC overrides; 4 of the first again with the player as subject.
- 58: the same 8 and 2 of the 4; 4 again with the player as subject.
- 59: 6 further start-game quests, their lowest and their highest stage (12 rows).
- 47: the 2 items of the player's default outfit and 4 miscellaneous items the player's records do not list.
- 72: the player's base and 3 other actor bases.
- 14: the seven attributes, health and action points.

61 rows.

## Decision rules

- A row is judged when the console read is answered and the native answers the same value before and after (a value
  that changed during the run is reported as unstable, not judged). It agrees within 0.001.
- Per function: **supports** when every judged row agrees and at least the minimum were judged (47: 6, 56: 8, 58: 8,
  59: 8, 72: 4, 14: 9); **contradicts** when at least 2 judged rows disagree and they outnumber the agreeing ones;
  else open. The rows with the player as subject are also reported apart, and the number of distinct values seen
  (a function seen only at one value is reported as such).

## What each outcome means

- The same outcome on two platforms goes to a Windows confirmation for that rule.
- Stays open in any case: the condition's evaluation inside a quest's condition list, run-on targets other than the
  player or none, and subjects other than the player.

Expected time: one launch of about 20 minutes (B4C about 14, the rest launch and quit).
