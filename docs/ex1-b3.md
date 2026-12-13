# EX1 protocol B3: enable flags, enable parents, globals and placed positions (part B3R)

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
labelled by platform (macOS under Wine); no registry status changes from this run.

## Rules

| Rule | Read as |
|---|---|
| `vm_host_is_disabled_flag_v1` | IsDisabled answers the record's initially-disabled flag (0x800) |
| `vm_host_is_disabled_chain_v1`, `xesp_child_follows_parent_v1` | a child with an enable parent is disabled exactly when its parent's state, inverted when bit 0 of the enable-parent flags is set, is disabled |
| `xesp_initial_state_chain_v1` | at the start the chain is computed from the parent's record flag |
| `xesp_flag_bit0_opposite_v1` | bit 0 inverts the parent's state |
| `xesp_child_own_flag_ignored_v1` | a child's own record flag does not decide its state |
| `vm_host_global_fltv_v1` | GetValue of a global answers its stored float |
| `world_placed_position_v1`, `world_position_natives_v1` | a placed reference that is not an actor stands at its record's position, as GetPositionX, Y and Z answer it |

## References and globals, chosen before the run

- 16 persistent placed references of the first master (static, collection, moveable static, furniture, activator,
  idle marker or light bases): 8 initially disabled and 8 enabled, at most one per cell, 14 in interiors. None has an
  enable parent or is one, a script, a linked reference or an alias that names it, and none was named by an earlier
  experiment's input.
- 19 persistent children with an enable parent, each with a distinct parent (both plain placed references with no
  script, the parent with no enable parent of its own): 6 whose parent is disabled and bit 0 clear, 6 whose parent
  is enabled and bit 0 set, 3 whose parent is disabled and bit 0 set, 4 whose parent is enabled and bit 0 clear.
  All 19 children are initially enabled by their own flag, so 12 tell the chain from their own flag.
- 24 globals of the first master with one stored float, none named by a script property we found: 8 constant and 16
  not.
- Every flag, position, enable-parent word and stored float was read again through the engine's `record_dump` and
  agreed.

## Procedure

At the save's place, with no console change: RefInfo of each flag reference; RefInfo of each child's parent then of
the child; GlobalValue of each global. Blocks of 8 calls, each closed by a mark.

## Decision rules

- A reference is judged when RefInfo answers the expected form. A global is judged when it answers a number.
- Flag: **supports** when every judged reference's IsDisabled equals its record flag, at least 12 were judged and at
  least 6 of each class; **contradicts** when any judged one differs; else open.
- Chain (both chain rules): a child is judged when it and its parent answered. Its chain value is the parent's read
  IsDisabled, inverted when bit 0 is set. **supports** when every judged child equals its chain value, at least 14
  were judged and at least 4 of them tell the chain from their own flag; **contradicts** when any differs; else
  open. Initial state: the same with the parent's record flag in place of its read value. Bit 0: the same over the
  children with bit 0 set (at least 2).
- Own flag ignored: over the children whose own flag differs from the initial chain, **supports** when none follows
  its own flag (at least 4 judged); **contradicts** when at least 2 follow it and they outnumber those that follow the
  chain; else open.
- Globals: a value agrees within 0.001 plus 1e-5 of the stored float. **contradicts** when a constant global
  disagrees or more than half of the others do; **supports** when none disagrees and at least 20 were judged; else
  open, with the disagreeing roles reported (a script may have set them before the save).
- Positions: each judged reference (the flag references, the children and the parents) within 0.5 units of its
  record's position on every axis. **supports** when all agree and at least 12 were judged; **contradicts** when any
  differs; else open.

## What each outcome means

- The same outcome in both B3R reads (two launches): reported as `observed` on macOS for that rule; supports and
  contradicts both go to a Windows confirmation with its own pre-registration. Different outcomes: open.
- Stays open: references or globals a script changes during play (the save is 2 minutes into a new game, so start-up
  scripts may already have run: a disagreement there is reported, not explained), enable parents that are actors,
  chains longer than one step, and bit 1 of the enable-parent flags (`xesp_flag_bit1_not_presence_v1`) and a script's
  change spreading down a chain (`xesp_script_change_propagates_v1`), which need a change and are left for a later
  design.

Expected time: about 4 minutes in front of each B1 launch.
