# EX1: first explorations on the Linux and macOS benches

EX1 reads, in the running game, what the engine registry's pending rules of the reads backlog assert, on the two
exploration benches (Linux under Proton, macOS under Wine). It follows the bench policy: an exploration is labelled
by its platform, its outcome is at best `observed`, and it only generates hypotheses. **No EX1 run changes a
registry status.** A rule an exploration supports goes to a confirmation run on the Windows bench, with its own
pre-registration, before any verdict changes.

Everything EX1 sends goes through probe routes earlier experiments used (RefInfo, GlobalValue, Level, Values,
Inventory, Holds, Ask for sex, keyword and cell, Player) and console commands already on the harness's closed list
(the console's cell load, the player's console position, the player's health raised and restored as DM1 did, and
restored before each land point). No
probe function, plugin or command list changed for it.

## Parts

| Part | What it does | Read only | Rules (protocol) |
|---|---|---|---|
| `B2R` | at the save's place: the player's reference, level, outfit and inventory; 6 placed containers never opened and 6 placed actors never loaded, read by reference ID | yes | 10 ([ex1-b2.md](ex1-b2.md)) |
| `B3R` | at the save's place: 16 persistent references by their record flag, 20 enable-parent children with their parents, 24 globals | yes | 8 ([ex1-b3.md](ex1-b3.md)) |
| `B6S` | one interior cell with 14 placed leveled actors, loaded by the console; each actor's reference, level, sex and inventory | no | 2, judged across launches ([ex1-b6.md](ex1-b6.md)) |
| `B1T`, `B1U` | three exterior cells; 66 points set by the console above the ground, the settled position read, and the parent cell beside two cell borders per cell | no | 8 ([ex1-b1.md](ex1-b1.md)) |

`B1U` is `B1T` with the cells and points in the reverse order (a second load of the same points). `B2R` and `B3R`
only read, so they lead a CHAIN launch (`tools/launch_share.py`, `ex1` is chainable) in front of a part that loads a
cell. Each protocol is fixed before any run; its SHA-256 and the private input's are pinned in
`tools/ex1_design.py` (`PROTOCOLS`, `INPUTS_SHA256`) and checked by the harness before launch.

| `AQR` | at the save's place: 46 reference aliases of quests that start with the game (AliasRef) | yes | 4 ([ex1-b3c.md](ex1-b3c.md)) |
| `XGC` | B3's 16 non-constant globals set and read back; B3's 17 enable parents disabled then enabled by the console, parents and children read | no (last of a CHAIN) | 2 ([ex1-b3c.md](ex1-b3c.md)) |
| `B2X` | at the save's place: 8 actors never loaded, their level and the base values of the seven attributes, health and action points | yes | 5 ([ex1-b2x.md](ex1-b2x.md)) |
| `B2L` | B2R's 6 actors, the player moved to each in turn (its cell loads): values, outfit worn, inventory and carried weight | no (last of a CHAIN) | 7 ([ex1-b2x.md](ex1-b2x.md)) |
| `AQC` | at the save's place: 28 collection aliases of quests that start with the game (AliasCollection) | yes | 2 ([ex1-b6m.md](ex1-b6m.md)) |
| `APR` | at the save's place: 20 persistent actors of cells never loaded, their position (RefInfo) | yes | 1 ([ex1-b6m.md](ex1-b6m.md)) |
| `B6M` | B6S on another interior cell: 11 leveled actors whose outfits list a chance list certain below | no | 4, judged across launches ([ex1-b6m.md](ex1-b6m.md)) |
| `B4C` | at the save's place: 61 condition function reads (47, 56, 58, 59, 72, 14) by the console into a scratch global, against the Papyrus natives | no (sets the scratch global) | 1 ([ex1-b4c.md](ex1-b4c.md)) |
| `MLT`, `MLR` | the player moved by the console to 24 placed markers in turn (interiors and exteriors, with and without a location): the player's cell and position against the marker's, and the current location | no (moves the player) | 2 ([ex1-mlt.md](ex1-mlt.md)) |

Design 3 adds `AQR` and `XGC` and one closed-list change: the console verbs `disable` and `enable`, accepted only as
`FORMID.disable` or `FORMID.enable` with an eight-digit form ID and no argument (`tools/experiment_core.py`); the
design's safety check further limits them to B3's enable parents. It also aligns the analysis with protocols B1 and
B2: where a rule names an alternative (B1's vertex rules, B2's attributes plus four), reads that agree with neither
the rule nor the alternative leave the rule open (design 1 and 2 code counted them against the rule).

Design 4 adds `B2X` and `B2L` (protocol B2X): the derived values B2R found (attributes plus four on bases with ACBS
bit 0x10, action points from agility, health) as hypotheses named `hyp_`, and B2's outfit and carried-weight rules
read with the actors loaded. One closed-list use is added to the design's safety check: `player.moveto FORMID`, only
to B2R's actors (the verb was already on the closed list).

Design 5 adds `AQC`, `APR` and `B6M` (protocol B6M): B6's rules on a cell whose chance lists are reached at any
level (design 3's B6S lists were gated at a level its actors never had), collection aliases, and placed actors'
positions. AQR's analysis no longer counts a `-1` answer (not a reference alias) as an empty alias.

Design 6 adds `B4C` (protocol B4C): the backlog's batch B4 less what C1 read, through C1's console route (`set` of a
scratch global, read by the probe). The closed list's `set` pattern gains four read-only function shapes, form IDs
only: `[REF.]getitemcount FORM`, `[player.]getquestrunning FORM`, `[player.]getstage FORM`, `getstagedone FORM
STAGE`; the design's safety check accepts only the input's rows into the input's scratch global.

Design 7 adds `MLT` and `MLR` (protocol MLT): the console's move of the player to placed markers no script or quest
names (`world_moveto_target_v1`, through the console instead of the native) and the player's current location
there (`world_location_native_v1`); MLR takes the stops in the reverse order. No closed-list change: the design's
safety check accepts `player.moveto` only to B2's actors and MLT's markers, and Ask gains the location read (the
probe's IsInLocation and GetCurrentLocation, both reads). The analysis of B2X now keeps protocol B2X's minimum of 6
actors for the action-points hypothesis (design 4 code lowered it to B2L's 4 when fewer were judged).

A load with no read after it (analysis only, design unchanged): on Linux, five of ten B6M launches of design 5 met a
cell load that ended 31 to 36 seconds after the console's `coc`, past the 30-second wait; every probe call after it
went unanswered (the console's key out of step; the end snapshot needed the harness's retry) and the runs still ended
well. The analysis now lists each load (a cell load or a move of the player) with the reads after it and how many
answered, and a run in which no read answers after a load, there or later, is not OK: its analysis says so and exits
3, so the harness fails the run and the kit's step with it.

Design 8 puts CF9 version 2's gate after every cell load or move of the player: the platform's wait (macOS and Linux 60 seconds, Windows 120; `ex1_design.LOAD_WAITS`, chosen by the harness from the platform it runs on and recorded in the plan) and then the plugin's snapshot, confirmed by the harness's retries, before any probe call. On Linux, five of ten B6M launches of design 5 met loads of 31 to 36 seconds; the console's key went out of step at 30 seconds and every later read was lost, while the end snapshot's retry put the console back in step. Design 8's second commit, before any macOS run of it, raised macOS from 30 to 60 seconds: an MLT launch of design 7 on macOS lost every read after its sixth move of 24 the same way. Its digest differs from the first commit's, which the Linux sessions explore-9 and explore-10 run; the Linux plan is otherwise the same. `describe(inputs, platform)` gives each part's expected seconds as the waits, plus the console batches times the platform's cost per batch (macOS 5.7 s, Linux 8.0 s, Windows 7 s assumed), plus 300 seconds for the launch.

Design 9 adds `QSR`, `GRD` and `GRU` (protocol GRD, [ex1-grd.md](ex1-grd.md)): Running of 64 quests that start with a
new game and 32 that do not (read only, at the save's place: `quest_start_game_enabled_v1`), and the player set by
the console along a row of 15 exterior squares of the main worldspace, 9 stops out and 4 back (GRU in the reverse
order), with every target's Is3DLoaded read at every stop: one placed reference per square, four off the row and 9
persistent references (`world_load_exterior_grid_v1`, `world_persistent_refs_drawn_in_square_v1`). No closed-list
change: the safety check accepts the console's load of the part's start cell (B1's first) and `player.setpos` as
before. The private input gains their rows; every protocol names the new input and digest.

Design 10 changes how GRD and GRU reach their row: a console move of the player to a persistent reference in the
first stop's square instead of a cell load 30 squares away and one long position change, after which the game
exited on macOS (protocol GRD, "Change in design 10"). Every protocol names the new input and digest.

Design 17: part EFS's expected rows exclude effects with conditions of their own, over 9 cells (explore-23,
design 16, is void for the rule; see the protocol).

Design 16: part EFS (protocol [ex1-efs.md](ex1-efs.md)) reads the magic effects active at the start through
the console's HasMagicEffect into B4C's scratch global.

Design 15: parts AMD and AMO (protocol [ex1-am.md](ex1-am.md)) run AM2's never-run cases and decision rules
under Proton: weapon ammunition, maximum-count lists and actors' own weapons.

Design 14: part LVL (protocol [ex1-lvl.md](ex1-lvl.md)) draws IT1's leveled lists inside the rule's determined
scope under Proton, at two player levels.

Design 13: part INV (protocol [ex1-inv.md](ex1-inv.md)) reads IT1's item and equip natives under Proton and the
player's carried weight after the console adds known items.

Design 12: part SAS (protocol [ex1-sas.md](ex1-sas.md)) reads placed actors' dead state at the save's place and,
after B1's first cell is loaded, persistent placed references in and around the loaded window; the harness
stops the run in its first minutes when the first block of reads is not answered (`assert_answered`). The
grid-window test (GRD, GRU) is parked after design 11's Linux run.

Design 11: design 10's move to a reference left the player at the save's place for the whole run (every read the
same; protocol GRD, "Change in design 11"). GRD and GRU now load B1's first cell and reach the row in hops of
at most 3 squares by the console's position, and the harness stops a run in its first minutes when the player's
read did not move after the load or the first hop (plan step `assert_moved`).

| `QSR` | at the save's place: Running of 64 quests with DNAM bit 0 and 32 without | yes | 1 ([ex1-grd.md](ex1-grd.md)) |
| `EFS` | HasMagicEffect of start-spell effects and controls: the player at the save's place, then placed actors of several cells after each load | no | 1 ([ex1-efs.md](ex1-efs.md)) |
| `AMD` | at the save's place: AM2's weapons and single-weapon lists drawn for their ammunition, and its maximum-count lists | no | 3 ([ex1-am.md](ex1-am.md)) |
| `AMO` | at the save's place: 100 actors of each of AM2's four bases holding a weapon, inventories read | no | 1 ([ex1-am.md](ex1-am.md)) |
| `LVL` | at the save's place: IT1's leveled-list draws inside the rule's determined scope, at the save's level and at level 20 | no | 1 ([ex1-lvl.md](ex1-lvl.md)) |
| `INV` | at the save's place: IT1's item and equip natives, then 6 known items added to the player and its carried weight read | no | 4 ([ex1-inv.md](ex1-inv.md)) |
| `SAS` | at the save's place: 83 placed actors' dead state; then B1's first cell loaded and 49 persistent references read | no | 2 ([ex1-sas.md](ex1-sas.md)) |
| `GRD`, `GRU` | B1's first cell, hops of at most 3 squares, then the player set at 13 stops along a row of exterior squares (out and back; GRU reversed): which of 26 references are drawn at each | no (moves) | 2 ([ex1-grd.md](ex1-grd.md)) |

## Where each part runs

- Linux bench: `B2R` + `B6S` (B2 and B6). B6 needs about ten separate loads and the Linux bench has the longest record
  of clean launches; `B2R` rides in front of the first `B6S` of each session, so B2 is read twice across two loads.
- macOS bench: `B3R` + `B1T`, then `B3R` + `B1U` (B3 and B1). The land tour is one long launch with many console
  positions; the macOS bench runs it twice in two orders, and `B3R` is read twice.

No batch is split between the benches, so their runs never duplicate.

## Design 2 (after the first macOS session)

The first macOS launch (B3R + B1T, design 1) judged B3R and stopped B1T at its eighth point: design 1 set the player
above every candidate height (drops of about 1,450 units) with the health raised once, and the repeated falls ended
the character; the game loaded a save and the harness stopped. Design 2 sets the player 128 above the engine's two
split heights, restores the health before each point and reads it after each point (B1), and reads the health after
the load and in every actor's block (B6S). Points, candidates, reads and decision rules are otherwise unchanged;
the protocols say what changed and are pinned again, with the private input (which now also names the health
actor value for the probe). B3R's design-1 outcome stands as that run's exploration
([../results/ex1-macos-wine-2026-12-13.json](../results/ex1-macos-wine-2026-12-13.json)).

## Commands

```sh
python3 tools/run_experiment.py EX1 --ex1-part B3R --probe build/probe/osp_probe.pex --dry-run
python3 tools/run_experiment.py CHAIN --part "EX1 --ex1-part B2R --probe build/probe/osp_probe.pex" \
    --part "EX1 --ex1-part B6S --probe build/probe/osp_probe.pex"
python3 tools/analyze_ex1.py build/windows-runs/RUN
python3 tools/analyze_ex1.py --across build/ex1-across.json RUN1 RUN2 ...
```

The private input `build/experiments/ex1.json` is made outside this repository from the master files with our own
read-only record reader for the selection; every fact a prediction rests on (record flags, positions, enable-parent
words, global values, container entries, actor levels and flags, leveled entries, chance-none bytes, land heights)
was read again through the engine's readers (`record_dump`, `fo4-unpack walk --drops`) and agreed.
