# TP on the split of the walk gym's other references (session tp-12)

Fixed before the run sheet existed, with the design (`tools/tc_design.py`, version 4, part S, digest
`0945e72769822b260ed6095df6cdafea09026f6cc57e88c28f7c9b63fde4e037`) and the analysis (`tools/analyze_tc.py`, `decide_v4`, called
by `tools/analyze_tp.py` for part S). A diagnosis, as [tp11-protocol.md](tp11-protocol.md), whose visits, reads and
outcome rule this keeps. Loaded in the test profile ([test-profile.md](test-profile.md)) from a copy of the level-1
test save, never saved, on native Windows. First measurement only, labelled `profile: test`.

## Why

tp-11 observed `extra_references`: the walk gym's room holds the player (z 0.000008) and the same room without its 25
references that are neither floor nor entry does not (a steady -63 to -70 at the entry point, from the first read after
the load). None of the 25 lies under or near the entry point (the nearest is 384 units away in x and y), so their
effect is not local. The builder's leading hypothesis, not measured: the room's collision space is sized from the
geometry it holds, the floor alone reaching only z 0 and the 25 raising its top to 256.

## The plugins

Eight test plugins of ours loaded together in this order: the walk gym first (plugin SHA-256
`38ffb7e4756af42eb68c150d1201b35b1e568f2e165df33bc1bc4323c88d6660`, case `eedb079cf71a10893332e41ee360a8e6691bd6675a19c8e29f492f2961af1e8d`, writer
`e0986db`), at the count of the game's own full plugins (7 here), the index it had in tp-5 and tp-11; then seven
single-room plugins. S1 to S6 are tp-11's B3 (the gym's floor and entry, every object ID the gym's) plus one group of
the 25, each of the 25 in exactly one group, added after the floor and entry in the gym's order; S7 is a minimal room.
The split's generator is not in a repository, so its writer field carries the first 12 digits of its SHA-256,
`57f25fb60cf3`. The builder's note with the room list, predictions and reading rule (private, it names our files)
has SHA-256 `b42c843967b13a19b49f6a4e321e1f6a2be17b7eba1b26196ebd4bcdd1ec1cc9`.

| Row | Plugin SHA-256 | Case SHA-256 | B3 plus | Predicted |
|---|---|---|---|---|
| S1 | `e7ed6042242ecaa2c58df5fe836272f95634becd1ffbaf8698c039b9a67187fd` | `227f727f68e5a0c80a0f720720c9581b7daf430028fac8bb9b16ea436210bd6a` | the 7 steps (flat, top 64) | fails |
| S2 | `1f9c87a6a002975e2bd5f325f305345a52997c57f65e93c7bc1d8befcdeed73a` | `df1f56dab5e124e732745e2a302399ce91f0ea2346a7528ba73909c4e12bdebe` | the 7 slabs (flat, top 172) | holds |
| S3 | `a4be16b635d8452ece611f08fd0e676257f2c7738d2e2faa0e72f31815e75071` | `1f713f0e5e5de2570640a6dd82d60b8e0166a4b60508bf932eeddf99f912bbe1` | the 6 ramps (turned, top 222) | holds |
| S4 | `940d79cfbc1cab8c2e9b855ee85a6d86ef93bddd52a4991a07b5808c5d90841b` | `0127861a608b960df8870ecc948956da81ec0dd1f895fbc3ecbc5b80f69c5f71` | the wall, the blade and the enabled box (turned, top 256) | holds |
| S5 | `28e1ae31ee4472b0504a3fa648ad8d06940d2dcc8129b839d3353472fbedd0e7` | `d7ec8a27e19f1f9646ad048e76d7ae3c0488d2965c453f71fd4544fb5d876321` | the door (its own base, top 172) | holds |
| S6 | `f6a78f7927070b46cd0d0efa48c1e11896eb3b1712d791b8368fe42b26846e75` | `768841ef013c37d735e51f19e3584b8d6f14d944fd3321b7093b8e85664d7867` | the box written initially disabled (top 256) | fails |
| S7 | `4c383e8ad98a87c16838dd553e4da5a4464a2fe339fb276095e330a8c7b7cd62` | `43eaf5d1afcaa729a389cd3f951bf1e6448916c6182ff54c31c61ff6dfcbe68c` | none: a minimal room, a 3 x 3 floor, the entry and one flat tile at (256, 256, 300); top 300 | holds |

The harness is given S7 (`--test-plugin`, `--tp-part S`, `--test-plugin-index 7`); the design names the other seven,
reads them from beside it with their side files, checks every pin above, and writes all eight to the plugin list in
this order. None has scripts.

## Run S (one run, about 13 minutes of steps after the load)

Visits S1 to S7 in order, then the walk gym last as the control. Each visit as in tp-11: `coc` to the row's room, 15
s; `Player` twice, 2 s apart; the row's entry marker (`RefInfo`) and the player's room (`Ask`); one `Settle` trace; after
6.5 s, the player's room again. No 3D count and no diagnostic script: the log helper is the only loose test script.

## Readings and decision rule

A visit is void, holds, fails or is unclear by tp-11's rule (void: a read missing, the entry marker not the row's,
the player not in the row's room by either room read, the trace's line not before the room read after it, or the two
`Player` reads not at the entry point in x and y; else over its ten heights: holds when every one is within 1.0 of
z 0, fails when any is below -2, else unclear).

- The control: the walk gym fails: `control_fails` (the rooms' pattern is not read: the run or state left by the
  earlier rooms); void or unclear: `inconclusive`.
- Any of S1 to S7 void or unclear: `inconclusive`.
- Otherwise `observed`, with the reading by which of S1 to S6 hold:

| S1 to S6 that hold | Reading |
|---|---|
| S2, S3, S4, S5 | `geometry_height` (the room's geometry must reach above the player) |
| S5 only | `door` (a different base or collision kind) |
| S3 and S4 only | `turned` (turned references) |
| all six, S7 fails | `named_references` (references with editor IDs, or any reference beyond floor and entry) |
| all six, S7 holds | `all_hold` |
| none | `none_hold` |
| any other set | `other` (tp-13 halves inside the holding groups by height) |

Two flags beside the reading: `disabled_counts` (S6 holds: a reference written disabled counts too) and
`minimal_floor` (S7 holds: the 3 x 3 floor plus one high tile is enough for later test rooms).

## Prediction, stated before the run (the builder's)

S2, S3, S4, S5 and S7 hold; S1 and S6 fail (`geometry_height`, with `minimal_floor`). `supported` only by exactly this
pattern over S1 to S7; any other pattern refutes it.
