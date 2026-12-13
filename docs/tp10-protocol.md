# TP on the quest lab version 4 (session tp-10)

Fixed before the run sheet existed, with the design (`tools/tp_design.py`, the quest lab version 4's pins and gates,
digest `bb623f036244255ecf8fb57f811b0f8bf8a0138df56ca405e2dcc5266ad5ab9e`, design version 104) and the analysis (`tools/analyze_tp.py`). The test plugin is the quest lab
version 4 (plugin SHA-256 `2e292c902bdc90969aef938c70797cb8bb8d0d65cb69f9b30b7dea7f8a82d6f0`, case file SHA-256
`d704f9010ab8aa268e3dc158f1a5f585bb50582e7d220d66698d4e78a003b064`, writer commit `a4bcaf0`): version 3's records,
editor IDs and scripts (128 records), its room's temporary references replaced by the walk gym's, field for field (tp-5
read the player at rest there, tp-8 and tp-4 in no 3 x 3 room); the entry point at (0, -256, 0). Version 3 added
stage 50 to q_entries: entry 0 on its own stage == 50, entry 1 on its own stage < 50, entry 2 with no condition (our
fragment script `osp_ql_frag_entries` gains `Frag_50_0` to `Frag_50_2`). Loaded in the test profile
([test-profile.md](test-profile.md)), alone, from a copy of the level-1 test save, never saved, on native Windows.
Every outcome is at best `observed`, labelled `profile: test`.

## Parts

- **Part 0** (the smoke cell): TP0 as in [tp1-protocol.md](tp1-protocol.md) (the two activations), after the cell
  check below.
- **Part 2**: TP2 as in [tp2-protocol.md](tp2-protocol.md) and G14 as in [tp4-protocol.md](tp4-protocol.md), after
  the cell check below, with two more G13 rounds (below). A second observation in a room where the player rests,
  labelled as such, never a confirmation.

## The cell check (revision 5)

Revision 3 ([tp4-protocol.md](tp4-protocol.md)) on this room, every part gated again: our plugin last at its index;
the 128 forms with their kinds; each of the 111 references' form, base, cell and position (within 0.5) and its
disabled flag as written (the box written initially disabled reads 1, every other 0); the quests not running and the
globals at their defaults; the player at the entry point in x and y (within 0.5), each of two reads 2 s apart within
2.0 of the floor's top (z 0) and within 1.0 of each other (tp-5 passed this rule in this room). Revision 4's two
settle traces at the entry point stay (reported). A definite mismatch stops the run; a run whose check did not pass
makes every group and reading `void`.

## G13 at stage 50

Two rounds of q_entries stage 50 (`QuestRound`: reset, start, set the stage; the quest's stage before it is 0). The
candidates of [tp2-protocol.md](tp2-protocol.md), read here on three entries:

| Candidate | Fragments that run |
| --- | --- |
| `first_after` (registry) | `50_0` |
| `every_after` | `50_0` and `50_2` |
| `first_before` | `50_1` |
| `every_before` (tp-3's reading) | `50_1` and `50_2` |
| `every` | `50_0`, `50_1` and `50_2` |

Stage 20 ([== 20, none]) cannot tell `first_before` from `every_before`; stage 50 can. These rounds join G13's others
(G12's and stage 20's) under TP2's decision rule.
