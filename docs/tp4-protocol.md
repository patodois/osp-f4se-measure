# TP on the quest lab version 2 (sessions tp-4 and tp-4b)

Fixed before the run sheet existed, with the design (`tools/tp_design.py`, the quest lab version 2's pins and gates,
digest `0b814fa43fc6b53f3dabc209c10a54eda83943f9ce7419284ee174693ddeae71`, design version 102) and the analysis (`tools/analyze_tp.py`).
The test plugin is the quest lab version 2 (plugin SHA-256
`401d469b97010fc8d85a10c28cb62b8d9500c40e23deb62ec1a9fdca201cafed`, case file SHA-256
`53d3a6e9627605e4351736057b262bd8215fd0499c6cef5824c82718022085fc`, writer commit `e0986db`): version 1's 23
records, editor IDs and scripts unchanged, and the room floored by a 3 x 3 grid of a solid tile of the base master
(eight references more, 31 records). Version 1's floor piece has no collision under the entry point, which is why
the player's height moved in tp-1 and tp-2. Loaded in the test profile ([test-profile.md](test-profile.md)), one
plugin per run, from a copy of the level-1 test save, never saved, on native Windows. Every outcome is at best
`observed`, labelled `profile: test`.

## Parts

- **Part 0** (the smoke cell): TP0 as in [tp1-protocol.md](tp1-protocol.md) (the two activations), after the cell
  check below.
- **Part 2**: TP2 as in [tp2-protocol.md](tp2-protocol.md), groups G9 to G13 with their candidates and decision
  rule unchanged, after the cell check below, then G14 (below), what tp-3 left open. G9 to G13's readings are a
  second observation on a solid floor, labelled as such, never a confirmation.

## G14: hiding a completed objective (`quest_objectives_v1`)

tp-3's G11 read objectives 10 and 20 shown, completed and failed as set, but objective 10, hidden after it was
completed, read neither shown nor completed: no pre-registered candidate named that. G14 asks it at new points,
after `QuestReset` of the objectives quest with start: objective 20 shown, completed, hidden, shown again; then
objective 10 shown, failed, hidden; one Objective read after each action (shown, completed, failed). The first two
reads must be (1, 0, 0) and (1, 1, 0), else `inconclusive`. Candidates on the third and fourth reads:

| Candidate | Hidden | Shown again |
|---|---|---|
| `kept` (the registry's) | (0, 1, 0) | (1, 1, 0) |
| `hide_clears_completed` | (0, 0, 0) | (1, 0, 0) |
| `hide_masks_completed` | (0, 0, 0) | (1, 1, 0) |

`observed` when exactly one agrees, else `inconclusive`. The failed objective hidden is reported, not judged.

## The cell check (revision 3)

Revision 2's check ([tp1-protocol.md](tp1-protocol.md)), with two changes:

- every reference of the case is read (14: version 1's six and the eight tiles), each with its form, base, cell
  and position (within 0.5);
- the height gates again: each of the two reads 2 s apart within 2.0 of the floor's top (z 0) and the two within
  1.0 of each other. Why these: the tiles' top face is at z 0 and the builder's walk model rests 1,053 points over
  the room, seams included, at z 0; the first read of tp-1's TP0, taken before the player fell through version 1's
  hole, was -0.56; 2.0 leaves room for the character controller's resting offset, which no run has measured on a
  solid floor yet, and 1.0 between the reads is revision 1's standing rule.

A definite mismatch stops the run; a check whose lines are not all in the log after 20 s lets the run go on and the
analysis judges it; a run whose check did not pass makes every group and reading `void`.

## Revision 4 (tp-4b, design version 102)

tp-4 (revision 3, design version 101) stopped at the cell check: every form, reference, quest and global as written,
but the player read at (0, -149.5, -119.6) and 2 s later (0, -156.7, -74.6). Every run on this room has read the player
below the floor's top and moving: tp-1 -0.6, -82.7, -78.8; tp-2 -70.0, -107.1, -93.6; tp-3 -69.7, -95.1, -109.4 (x and y
at the entry point exactly, on version 1's floor); tp-4 -119.6, -74.6, with y moving 7.2 units in 2 s, on version 2's.
All eleven heights lie between -120 and -0.6, and none rests: the floor does not hold the player at the entry point,
on either floor. No tolerance makes these reads a player at rest, so revision 4 does not loosen the gate; it reports
the player's position (x, y and height) instead of gating it, as revision 2 did for the height, because no reading of
parts 0 and 2 depends on where the player stands (every drive is the probe's, by form ID). It adds two `Settle` reads
of the probe at the entry point after the two stand reads, without a placement (its position at once and at 0.25,
0.5, 1, 1.5, 2, 3 and 4 s of game time): reported, to tell a player falling and being put back (heights spread
between the floor and about -120 within a second) from one held below the floor (heights steady). The rest of the
check, forms, references, quests and globals, still gates.

## Not here

The stage-entry hypothesis (`every_before`) needs a second stage whose condition reads its own quest's stage; version 2
has only q_entries stage 20, already read in tp-1, tp-2 and tp-3. It waits for a plugin that adds one.
