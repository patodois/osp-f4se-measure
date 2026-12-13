# EX1 protocol GRD: quests running at the start, and which references the game draws around the player (parts QSR, GRD and GRU)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15: parts AMD and AMO are added (protocol AM) and the private input gains AM2's input (SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`); this part's reads, rules and decisions are unchanged; design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`.

Design 14, written before any run of design 14: part LVL is added (protocol LVL) and the private input gains its rows (SHA-256 `390d81601c4c27d2776b1053dd16943c32d015999f9848a9a45bb9570596da8e`); this part's reads, rules and decisions are unchanged; design digest `023e151c593f3055692da079d9336bfa03415a1ee1a59a4f883c145b92bc6047`.

Design 13, written before any run of design 13: part INV is added (protocol INV) and the private input gains its rows (SHA-256 `3eac6af38ac3cb17f4f81758d24296c0c64eab37be499658d4b0857d60566dc4`); this part's reads, rules and decisions are unchanged; design digest `7772dc28d118e28946079a6aa1f275666cfb834fa94f4b168ea521a386592dcb`.

Design 12, written before any run of design 12: part SAS is added (protocol SAS) and the private input gains its rows (SHA-256 `816c09c8fb7f9f228520cfafb932344c9f03bad0aad99b10b64c750c242c395d`); this part's reads, rules and decisions are unchanged; design digest `63ab1606dc421394976358020d619c09e5698c8d1dbe27504a11a4a2749ef1a5`.

Design 11, written after design 10's first GRD run (macOS) and during its first GRU run (Linux), before any run of
design 11. Design digest `78d3d29626e42d64582631e37640a4c446d7a681420ad808f7224d075d92be5c`; private input SHA-256 `140998ee8066a070d1af1fcfa9f417f933f1ef022476d3bb87211874f75a5e89`. Designs 9 (digest `0838bc012de8`) and 10 (digest
`d21aa733ffa7`) are kept below where they still hold; see "Change in design 10" and "Change in design 11". Outcome at best `observed`, labelled by
platform; no registry status changes from these runs. A rule an outcome supports goes to a Windows confirmation with
its own pre-registration.

## Rules

| Rule | Read as |
|---|---|
| `quest_start_game_enabled_v1` | at a new game's start exactly the quests whose DNAM flags carry bit 0 are started |
| `world_load_exterior_grid_v1` | a placed reference within N grid squares (4,096 units) of the player's square on both axes has its 3D loaded once the player's square brings it within range; N is the caller's |
| `world_persistent_refs_drawn_in_square_v1` | a persistent placed reference (not an actor) of the worldspace whose stored position lies in a loaded square is drawn there when active, and an initially disabled one is not |

Routes: `Running` (Quest.IsRunning) and `RefInfo` (ObjectReference.Is3DLoaded and IsDisabled, with the reference's
cell and position), both read-only probe functions earlier parts used; the console's cell load (B1's first cell, as
B1T loads it) and the console's position of the player (`player.setpos`, B1T's), both already on the closed list.
No change to the probe, the plugin or the command list. The harness gains one check (design 11): a plan step that
reads two of the probe's position lines and stops the run when the player moved less than 2,048 units between them.

## Quests, chosen before the run (QSR)

- The first master's quests after the official plugins' overrides: 1,329, of which 272 carry DNAM bit 0.
- 64 quests with the bit, spread evenly over them in ID order, and 32 without it, spread the same way. One `Running`
  read each, at the save's place, before any console change.
- The test save is two minutes into a new game, so a script may already have started or stopped a quest. That
  limits what this part can show: a flagged quest that runs agrees; one that does not run leaves the rule open (it
  may have been stopped since); the 32 quests without the bit are reported (running or not), never judged.

## Squares, chosen before the run (GRD and GRU)

- The main worldspace's rows of 15 consecutive grid squares, kept when every square holds a placed reference of a
  static, moveable static, collection, tree, furniture, container, activator, door or misc item base with no script,
  no enable parent, not initially disabled and none of the two flags that draw a reference from afar (0x8000, 0x10000);
  when the 9 squares the player stands on (the 4th to the 12th) each have a point whose 3 x 3 vertices rise at most 48
  with the ground above the water (the worldspace's default height where a cell stores none); and when four squares
  off the row (two squares off on both axes twice, three off once, two off on the other side once) hold such a
  reference too. Of 892 rows that qualify, the one with no placed actor in the 15 x 5 band around it and the most
  persistent references; none named by an earlier experiment's input.
- Targets: one such reference per square of the row (13: the 2nd to the 14th, the one nearest the square's centre),
  the four off the row, and 9 persistent placed references (not actors) of the band (three squares either side of the
  row), with no script, no enable parent and neither far-drawing flag, spread in ID order. The band holds no initially
  disabled one, so that half of the persistent rule stays open.
- Stops: the 9 squares of the row out (west to east), then 4 back (from the 11th to the 8th). GRU takes the 13 stops
  in the reverse order.
- The way to the row (design 11): for each order, B1's first cell (main worldspace, no placed actor in its 3 x 3 block),
  then hops of at most 3 squares, each at the flattest 3 x 3 vertex point of its square above the water, on the path
  that costs least when each hop costs 4 plus the placed actors in the 3 x 3 block around it, ending within 3 squares
  of the order's first stop: 10 hops for each order (at most 11 placed actors around one hop).
- The game's settings on both exploration benches: `uGridsToLoad=5` (a window of 5 x 5 squares: N = 2 predicted).

## Procedure

The player's health is raised to 5,000 (DM1's). GRD: the console loads B1's first cell, the platform's wait and the
gate (design 8), the player's reference and parent cell read; the harness stops the run when the player's read lies
within 2,048 units of its read at the start. At each hop: the console restores the player's health, sets z, x, y,
then z again (128 above the point's highest vertex or the water), the platform's wait and the gate, the player's
reference and health read; after the first hop the harness stops the run when the player's read lies within 2,048
units of its read after the load. At each stop (one square from the last, or at most 3 from the last hop): the console restores
the player's health, sets z, x, y, then z again (128 above the highest of the point's 3 x 3 vertices), the
platform's wait (macOS and Linux 60 seconds, Windows 120) and the gate; then the player's reference, every target's
reference (all 26 at every stop) and the player's health. QSR: one `Running` per quest.

## Decision rules

- **Start quests.** A flagged quest is judged when `Running` answers. **supports** when every judged flagged quest
  runs and at least 30 were judged; else **open** (never contradicts here, see above).
- **Grid.** A stop is judged when the player's read lies in the stop's square. A temporary target is drawn when its
  read answers with Is3DLoaded 1; not drawn when its reference is not found (its cell not in memory) or answers 0.
  For each candidate N (1 to 4) and two window shapes (square: both axes within N; disc: within N of the stop's square
  by the distance between squares), a target is judged at a stop when its square is inside the window (it must be
  drawn) or has never been inside the window of any judged stop so far, nor of a square the player stood on before
  the stops (the load and the hops, as read; it must not be). Targets the window left
  behind are reported (still drawn or not), never judged: the rule says when a reference loads, not when it unloads.
  - **supports** when a square window explains every judged read, with at least 8 judged stops, 60 judged reads,
    4 reads at the window's edge inside (distance N) and 4 just outside it (distance N + 1, never yet inside);
    the N found is reported against the settings' 2;
  - **contradicts** when no square window from 1 to 4 explains every judged read (with at least 8 judged stops);
    the disc that explains them, if any, is reported;
  - else open.
- **Persistent references.** With the N the grid found (2 when none), an active persistent target is judged as a
  temporary one is (drawn inside the window, not drawn when never yet inside it); an initially disabled one must read
  disabled and not drawn wherever it is. **supports** when every judged read agrees, with at least 20 judged reads
  and 6 inside the window; **contradicts** when any judged read disagrees; else open.

## Change in design 10 (after design 9's first GRD run)

Design 9 loaded B1's first cell, 30 squares from the row, and then set the player's position on the first stop in
one console batch (z, x, y, z): two long moves in a row. On macOS the game exited within the 60-second wait after
that batch (the run's only answered reads came before it; nothing judged, its readings are not used). Design 10
reaches the row by the console's move to a persistent reference in the first stop's square, the route MLT's long
moves took on macOS without loss, so every later position change is one square or less. The approach's window
counts as already passed over. The rows, stops, targets, reads and decision rules are otherwise unchanged; QSR is
unchanged (its macOS runs of design 9 stand for design 9).

## Change in design 11 (after design 10's first runs)

Design 10's GRD run on macOS answered all 368 calls and passed all 14 gates, and judged nothing: every read of the
player, after the move to the approach reference and at each of the 13 stops, gave the save's own place and cell
(the same x and y to the sixth decimal; z within 0.001), and every target's read was the same at every stop. The
first GRU run on Linux showed the same in its probe log. Settled from that run's data:

- The reads are not stale: they are live probe calls written at different times after each gate (not the plugin's
  snapshots, which hold no position), and the start read differs from the later ones (z 0.084 against 0.132).
- Not the console's selection: every move names `player.` explicitly.
- Not the syntax: the batches are character for character those of MLT (`player.moveto` with a load-order ID) and
  B1T (`player.setpos` z, x, y, z), which moved the player on both benches.
- What differs from every run that moved: the first move of design 10 was a move to a persistent static with the
  far-LOD flag, from the save's interior cell; MLT moved only to persistent markers, B1T and design 9 loaded an
  exterior cell first. After that move no later position change took effect either, so the run's data show a player
  held in place from the first move on; the runs do not show why (no console output is recorded), and design 11
  does not rely on an answer: it takes only routes that moved the player before (B1T's cell load, then B1T's
  position changes, at most 3 squares at a time).

Design 11 also stops a run in its first minutes when the player does not move (two checks: after the cell load and
after the first hop), instead of a full run that judges nothing. Rows, stops, targets, reads and decision rules are
otherwise unchanged; QSR is unchanged.

## What each outcome means

- The same outcome in GRD and GRU (and on both benches) goes to a Windows confirmation for that rule, with the
  settings' window size named.
- Stays open in any case: a new game's very first instant (QSR reads two minutes in), quests without the bit, how
  long a load takes, when references unload (reported only), references with a script or an enable parent, interior
  cells, and other worldspaces.

Expected time: QSR one launch of about 12 minutes (4.8 minutes of waits); GRD or GRU one launch of about 60 minutes
(43 minutes of waits, the rest console batches, launch and quit).
