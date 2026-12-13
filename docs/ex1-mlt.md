# EX1 protocol MLT: the console's move to a placed marker, and the current location (parts MLT and MLR)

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

Design 7, written before any run of MLT or MLR. Design digest `dc2aaff2c33f01fec042fd4a741db60e4d3a8363acbbe3e803935e444994a0aa`; private input SHA-256 `7d357310f5393feda7c3ef240beac4093eaafc41f69c051639f7cce0c4970118`. Outcome at
best `observed`, labelled by platform; no registry status changes from these runs. A rule an outcome supports goes
to a Windows confirmation with its own pre-registration.

## Rules

| Rule | Read as |
|---|---|
| `world_moveto_target_v1` | a move to a placed reference with no offset puts the receiver at the target's position, in the target's cell, and it stays there until something moves it |
| `world_location_native_v1` | GetCurrentLocation answers the location (XLCN) of the receiver's parent cell; a cell without one is left undetermined |

The rule `world_moveto_target_v1` is about the Papyrus native MoveTo. Here the move is the console's
`player.moveto`, already on the closed list (design 4); the receiver is the player. That is a change of route: a
supported outcome says what the console's move does, and the Windows confirmation reads the native from a script.

## Stops, chosen before the run

- Persistent placed references of the first master whose base is one of the game's two plain marker bases, not
  disabled at start, with no script data, no enable parent and no location ref type, and named by nothing in the
  seven official plugins: no quest's forced fill, no script data holding their ID, no DLC override (3,963 such
  markers, 766 of them named somewhere, left out). None named by an earlier experiment's input, and no cell whose
  name marks it as a test, holding or unused cell.
- Each marker's cell: its own cell in an interior; in the main worldspace, the exterior cell whose grid square holds
  its stored position. The cell's location is its XLCN after DLC overrides.
- Four groups of 6, spread over the candidates in ID order, one marker per cell, distinct locations within a group:
  interiors with a location (979 candidates), interiors without (9), exteriors with (1,035), exteriors without
  (670). 24 stops, taken in the order interior with, interior without, exterior with, exterior without, six times.
- Every stop's marker, base, flags, stored position and its cell's XLCN were checked through the engine's record
  printer: all 24 agree.

## Procedure

The player's health is raised to 5,000 (DM1's). At each stop the console restores the player's health to full and
moves the player to the marker (`player.moveto`, no offset); 30 s for the cell to load. Then the probe reads the
player's reference (cell and position), asks the player's current location (IsInLocation against the stop's location;
for a stop without one, the last location of the run, or the worldspace's; the answer read is GetCurrentLocation's
form ID), and reads the marker's reference; one block later it reads the player's reference again and the player's
health (recorded, never judged). MLR takes the same stops in the reverse order, so a stop without a location follows
a different stop than in MLT.

## Decision rules

- **Move.** A stop is judged when the marker's reference is found and reads within 0.5 of its stored position (a
  marker away from it leaves the rule's case open, counted apart). It agrees when the player's first read is in the
  marker's cell, x and y within 2 and the height within 4 of the marker's. The named alternative is that the player
  lands at the marker's x and y and settles to another height (falls or is lifted): same cell, x and y within 2, the
  height more than 4 away.
  - **contradicts** when any judged stop is in another cell or more than 2 away in x or y; or when the alternative
    explains at least 2 stops and more than the rule does;
  - **supports** when every judged stop agrees and at least 12 were judged;
  - else open.
  The second read (the player still within 2 of the first, same cell) is reported.
- **Location.** A stop with a location is judged when the location read is answered and the player's first read is
  in the marker's cell. It agrees when GetCurrentLocation is the cell's location.
  - **supports** when every judged stop agrees and at least 8 were judged;
  - **contradicts** when any judged stop disagrees;
  - else open.
  Stops without a location are reported by what the game answered: none, the last location of the run, the
  worldspace's location, or another one.

## What each outcome means

- The same outcome in MLT and MLR, on two platforms, goes to a Windows confirmation for that rule (through the
  native, for the move).
- Stays open in any case: moves with an offset, targets that are actors or move themselves, the moment of the call
  itself (the first read comes 30 s later), and locations of cells the rule leaves undetermined.

Expected time: one launch of about 30 minutes (19 minutes of waits, 78 console batches, the rest launch and quit).
