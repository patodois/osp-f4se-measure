# EX1 protocol GRD: quests running at the start, and which references the game draws around the player (parts QSR, GRD and GRU)

Design 10, written after design 9's first GRD run (macOS) and before any other GRD or GRU run. Design digest
`d21aa733ffa74957eadbf93a1a305f019fe8794a01b3fafac1740f0ba0494a99`; private input SHA-256 `fb42cc72ab97affe78a48dba93cd4623b466feec6fb390281bdd05334e1fdc07`. Design 9 (digest `0838bc012de8`, input `fed1799b69d8`) is
kept below where it still holds; see "Change in design 10". Outcome at best `observed`, labelled by
platform; no registry status changes from these runs. A rule an outcome supports goes to a Windows confirmation with
its own pre-registration.

## Rules

| Rule | Read as |
|---|---|
| `quest_start_game_enabled_v1` | at a new game's start exactly the quests whose DNAM flags carry bit 0 are started |
| `world_load_exterior_grid_v1` | a placed reference within N grid squares (4,096 units) of the player's square on both axes has its 3D loaded once the player's square brings it within range; N is the caller's |
| `world_persistent_refs_drawn_in_square_v1` | a persistent placed reference (not an actor) of the worldspace whose stored position lies in a loaded square is drawn there when active, and an initially disabled one is not |

Routes: `Running` (Quest.IsRunning) and `RefInfo` (ObjectReference.Is3DLoaded and IsDisabled, with the reference's
cell and position), both read-only probe functions earlier parts used; the console's move of the player to a
reference (`player.moveto`, MLT's) and the console's position of the player (`player.setpos`), both already on the
closed list; the safety check accepts a move only to MLT's markers, B2's actors and the two approach references. No change to the probe, the plugin or the command list.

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
- Approach references (design 10): for each order, the lowest-ID persistent placed static of the main worldspace
  whose stored position lies in that order's first stop square, with no script, no enable parent and not initially
  disabled (one in each square; neither is a target).
- The game's settings on both exploration benches: `uGridsToLoad=5` (a window of 5 x 5 squares: N = 2 predicted).

## Procedure

The player's health is raised to 5,000 (DM1's). GRD: the console moves the player to the approach reference of the
order (from the save's place), the platform's wait and the gate (design 8), the player's reference and health read.
At each stop (one square from the last, or the approach's own square): the console restores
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
  drawn) or has never been inside the window of any judged stop so far, nor of the approach (it must not be). Targets the window left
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

## What each outcome means

- The same outcome in GRD and GRU (and on both benches) goes to a Windows confirmation for that rule, with the
  settings' window size named.
- Stays open in any case: a new game's very first instant (QSR reads two minutes in), quests without the bit, how
  long a load takes, when references unload (reported only), references with a script or an enable parent, interior
  cells, and other worldspaces.

Expected time: QSR one launch of about 12 minutes (4.8 minutes of waits); GRD or GRU one launch of about 45 minutes
(32 minutes of waits, 87 console batches, the rest launch and quit).
