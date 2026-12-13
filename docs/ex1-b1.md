# EX1 protocol B1: the land under the player (parts B1T and B1U)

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

Design 2, written after the first macOS session and before any run of design 2. Design 3 adds parts AQR and XGC (protocol B3C), design 4 parts B2X and B2L (protocol B2X), design 5 parts AQC, APR and B6M (protocol B6M) design 6 part B4C (protocol B4C) and design 7 parts MLT and MLR (protocol MLT); the pins below changed for those, this part is unchanged.
Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`
(`tools/ex1_design.py`, `design_digest()`); private input SHA-256
`7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118` (`build/experiments/ex1.json`). Outcome at best
`observed`, labelled by platform (macOS under Wine); no registry status changes from this run.

## Rules

| Rule | Read as |
|---|---|
| `land_vhgt_units_8_v1` | stored height steps are 8 units |
| `land_vhgt_row_accumulation_v1` | the stored bytes accumulate along each row from the row's first byte |
| `land_grid_origin_southwest_v1` | the vertex grid starts at the cell's south-west corner |
| `land_grid_spacing_128_v1` | vertices are 128 units apart (33 per side over 4,096) |
| `land_quad_diagonal_sw_ne_v1`, `land_quad_diagonal_nw_se_v1` | the two candidate triangle splits of a grid square |
| `play_cast_settles_on_ground_v1` | a character dropped onto the ground rests with its feet on it |
| `world_cell_natives_v1` | the parent cell switches at the multiples of 4,096 |

`world_placed_position_v1`, the ninth rule of the backlog's batch B1, is read in part B3R (protocol B3).

## Points, chosen before the run

- Three exterior cells of the main world, among its 755 named ones: no placed actor in the 3 x 3 block of cells
  around, no water height stored, at least 23 twisted grid squares (the splits 16 or more apart) and 11 flat ones;
  none named by an earlier experiment's input.
- Per cell, 22 points: 10 vertices (rise to each of the 8 neighbours at most 16, and at least 4 alternative readings
  at least 16 units from the engine's height), 8 grid-square centres (the two splits at least 12 apart, rise across
  the square at most 0.4) and 4 border points (the west and the south edge, 8 units inside and 8 outside, at the row
  or column with the gentlest ground). Vertices and centres at least 200 units apart.
- Every vertex and centre point was dropped through the engine's walker (`fo4-unpack walk --drops`): kept only when
  the ground is the top surface, no placed object's surface lies above it or less than 64 below, and the dropped
  character rests within 1 unit of it. Of 187 candidate points, the first that passed in each kind were kept.
- The 35 x 35 heights of each cell (its vertices and the neighbours' ring) are the engine's reading: 295 ground
  heights the walker gave at vertices were compared with them and all agreed.

## Procedure

The player's health is raised to 5,000 (DM1's). For each cell: the console's load, 30 s, the parent cell read and
the player's health read. For each point: the console restores the player's health to full, sets z, x, y, then z
again (z is 128 above the higher of the engine's two split heights at the point; for a border point 64 above the
highest of the nine nearest vertices), waits 5 s, and the probe reads the player's position and health; at a border
point it also reads whether the parent cell is the cell expected (own cell inside, the neighbour outside). B1U runs
the same points with the cells and points in the reverse order. The health reads are recorded (count, lowest
fraction, reads under full health), never judged.

### Change in design 2 (after the first macOS session)

Design 1 set the player 64 above the highest of all candidate heights, which with the 16-unit reading is about
twice the ground height: drops of about 1,450 units. In the first macOS session the player's health was raised
once, seven points were read, and the eighth drop ended the character; the game loaded a save and the harness
stopped the run (nothing judged; its readings are not used here). Design 2 changes only how the player is set at a
point: 128 above the engine's two split heights, health restored to full before each point, health read after it.
The points, candidates and decision rules are unchanged. An alternative whose height is above the console's z can
still be the game's ground: the player then rests on it (counted for the alternative) or does not rest at the
rule's height (counted against the rule); a point is never counted for a rule because of the lower start.

## Candidate readings

At a point inside a cell, every candidate is a height from the cell's grid: `swne` and `nwse` (the engine's heights
under each split), and for each alternative reading of the same bytes the nearer of its two splits: `units4` and
`units16` (steps of 4 or 16), `north` and `east` (the grid mirrored, starting at the north or the east edge),
`colfirst` (the first row accumulates along the row, then each column down) and `stream` (one running sum over the
stored order), `spacing124` (33 vertices spread over 4,096 at 124.1 apart).

## Decision rules

- A point is judged when the read x and y are within 2 units of the console's. A candidate agrees within 4 units.
- A point tells a rule from its alternatives when the rule's candidate is at least 16 units from each alternative.

| Rule | Points | Rule's candidate | Alternatives |
|---|---|---|---|
| units 8 | vertices | `swne` | `units4`, `units16` |
| row accumulation | vertices | `swne` | `colfirst`, `stream` |
| origin south-west | vertices | `swne` | `north`, `east` |
| spacing 128 | vertices | `swne` | `spacing124` |
| diagonal sw_ne | centres | `swne` | `nwse` |
| diagonal nw_se | centres | `nwse` | `swne` |

- **supports**: every judged telling point agrees with the rule's candidate, and at least 6 were judged.
- **contradicts**: at least 2 judged telling points agree with an alternative and not the rule, and they outnumber
  the points that agree with the rule.
- **open**: otherwise (too few judged, or points that agree with no candidate).
- Settling: a point is on the ground when its height lies between the two splits' heights, 4 units either side.
  **contradicts** when at least 2 judged points rest more than 32 above or 64 below both (the registry's band);
  **supports** when every judged point is on the ground and at least 12 were judged; else open.
- Cell borders: **supports** when every judged border read names the expected cell and at least 6 were judged;
  **contradicts** when any judged read names another; else open.

## What each outcome means

- The same outcome in B1T and B1U: reported as `observed` on macOS for that rule (a rule that is `supports` goes to a
  Windows confirmation with its own pre-registration; a rule that is `contradicts` goes there as a contradiction to
  confirm). Different outcomes in the two runs: open.
- Stays open in any case: heights away from these three cells, cells with water, and what the player's capsule does
  on slopes steeper than these points'. The diagonal rules are alternatives: at most one of them can be supported.

Expected time: one launch of about 21 minutes (B3R about 4, B1T about 14, the rest launch and quit), twice.
