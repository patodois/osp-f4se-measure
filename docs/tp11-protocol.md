# TP on the bisection from the walk gym to the cell check plugin (session tp-11)

Fixed before the run sheet existed, with the design (`tools/tc_design.py`, version 3, part B, digest
`6088879c2ff82c33d9c2dd6afb13cdf0aba96c786b332c91eed6377d87a3bc05`) and the analysis (`tools/analyze_tc.py`, `analyse_v3`,
called by `tools/analyze_tp.py` for part B). A diagnosis, as [tp9-protocol.md](tp9-protocol.md). Loaded in the test
profile ([test-profile.md](test-profile.md)) from a copy of the level-1 test save, never saved, on native Windows.
First measurement only, labelled `profile: test`.

## Why

tp-5 read the player at rest in the walk gym (z 0.000008 at the entry point (0, -256, 0)). tp-9's room F, the gym's
room record and the same flat 9 x 9 floor with the entry marker at the same point and the same object IDs, held the
player about 65 units below the floor's top, with no reset. The rows below change the walk gym into room F one step
at a time, so the first row that does not hold names the change. The run itself also differs from tp-5's (probe
version, loose test scripts, the kit), so the gym's own plugin is the control, entered first and last.

## The plugins

Six test plugins of ours, loaded together in this order, each one room (cell object ID 0x800, entry marker 0x852 at
(0, -256, 0), every object ID the gym's); the first at the count of the game's own full plugins (7 here), the index
the walk gym had in tp-5. The bisection's generator is not in a repository, so its writer field carries the first 12
digits of its SHA-256, `f718b3e96e76`.

| Row | Plugin SHA-256 | Case SHA-256 | Changes from | The change |
|---|---|---|---|---|
| P0 | `38ffb7e4756af42eb68c150d1201b35b1e568f2e165df33bc1bc4323c88d6660` | `eedb079cf71a10893332e41ee360a8e6691bd6675a19c8e29f492f2961af1e8d` | | the walk gym, unchanged (writer `e0986db`) |
| B1 | `c045dba5622d389c83aad214c1201b96d6e873baaede3ca51590d7e0269b3e9d` | `1f38d4747d8fb65bd8a1beffb127995ad8f93f0139ae11751fabeb9414189c3a` | P0 | the room's and the references' editor IDs only |
| B2 | `0e07d877ec9871c21b492dc11eac2d6a461801ce2db5df557caa69e11245943a` | `1c971de096b1b3e4a93aea577a87c38cbcd801e69800be50ea7a294caee3455f` | B1 | one global record more (the plugin holds more than its room) |
| B3 | `3ad54f6d6c4100cd14a58afb37863ba7e661d485e8d1bec77c0208298a7dca6d` | `5084bb755d891233bcf56b9de56ed8a4c36a629ac961cc3f85569ac7d14cc0e5` | B1 | without the 25 references that are neither floor nor entry |
| B4 | `234590980dc2261d9c46366789fdaa0cf8dd230621425b3e1c96cd788f9a60c9` | `e01cc4fc1a417ca2744894e9ddfc0658041524fa2968b3eadf6dc607e6b7cdfb` | B3 | the three moved tiles flat and no room name: room F alone in its plugin |
| C2 | `ff0d401b3781ce8ec944d66ec5c95edd7f39b3e677065d357ac33a70a96bdca0` | `357fd4ce34aca3dda4d6088e4ae1da04edabf5a127fc81ee95c6c4e802f5f587` | B4 | room F as the first of four rooms in one plugin (tp-9's, writer `11c88234a761`) |

The harness is given C2 (`--test-plugin`, `--tp-part B`, `--test-plugin-index 7`); the design names the other five,
reads them from beside it with their side files, checks every pin above, and writes all six to the plugin list in
this order. None has scripts.

## Run B (one run, about 11 minutes of steps after the load)

Visits P0, B1, B2, B3, B4, C2, then P0 again. Each visit: `coc` to the row's room, 15 s; the player's position
(`Player`) twice, 2 s apart, as tp-5's first reads; the row's entry marker (`RefInfo`) and the player's room
(`Ask` with the subject `player` and the row's room: in it, and its form ID); one `Settle` trace (at once, then
0.25, 0.5, 1, 1.5, 2, 3 and 4 s of game time); after a wait of 6.5 s, the player's room again. The trace's wait is
6.5 s plus 0.25 s for each tile whose 3D a read counts (tp-9's lesson); this run counts none. Both room reads come
before the next room's load, so no read is judged by a sample taken after it. The only loose test script is the log
helper, as in tp-5; the analysis records the probe's SHA-256 and the count of loose scripts.

## Readings and decision rule

A visit is **void** when a read is missing, the entry marker is not the row's (its form ID, its room, its place), the
player is not in the row's room by either room read, the trace's line is not before the room read after it, or the
two `Player` reads are not at the entry point in x and y (within 0.5). Otherwise, over its ten heights (the two
`Player` reads and the trace's eight): it **holds** when every one is within 1.0 of z 0, **fails** when any is below
-2, and is **unclear** otherwise. Each row's outcome is its visit's; P0's second visit is the row `P0_again`.

| Outcome | Reading |
|---|---|
| P0 fails | `run`: the cause is in the run, not the plugin (probe version, loose scripts, several test plugins loaded, the kit); next is the tp-5 harness folder on P0 alone against the kit on P0 alone |
| P0 holds, P0_again fails | `drift`: state left by the earlier rooms |
| P0 or P0_again void or unclear (and neither case above) | `inconclusive` |
| P0 and P0_again hold | the first row of B1, B2, B3, B4, C2 (table order) that does not hold decides: fails names its change; void or unclear is `inconclusive` |
| B1 fails first | `editor_ids` |
| B2 fails first | `other_records` |
| B3 fails first | `extra_references` (then halved in a tp-12: the door, the boxes, the rest) |
| B4 fails first | `tiles_or_name` |
| C2 fails first | `more_cells` (more rooms in one plugin, or the block layout) |
| every row holds | `no_row_fails` (tp-9's room F holds here: its failure was that run's) |

## Prediction, stated before the run

None (`undecided`): our walk model cannot tell these rows apart.
