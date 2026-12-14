# CF17 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf17_design.py`, design version 1, design digest
`1ab1b3834585c0e3e2963c23d79714a9573691cd4e334c521e11f3adb9c6a58b`), the analysis (`tools/analyze_cf17.py`) and the
private input (`build/experiments/cf17.json`, SHA-256
`d5725d0048f6790cb4c40843d02e159db5630bc8b17540b6c6befdaa3cd99181`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, on native Windows (no
translation layer), from a fresh checkout at the commit that holds this file. Probe revision 1 reads only; the
deployed probe is the pinned one.

## The points

Chosen before the run by our own reader of the seven masters, which follows the engine's model of quest aliases
(`crates/fo4-vm`) and of the world's persistent references (`crates/fo4-scene`), with a fixed seed. The engine binary
is not run in this batch; each prediction is the model's answer for the record facts read. Left out everywhere: every
quest alias an earlier private input read, every reference an earlier input named, quests a later master overrides,
aliases with fill conditions or another fill. A reference alias is judged when its quest runs at the read and the
probe answers it as a reference alias; an answer of `-1` (not a reference alias) and a quest not running are reported
and never judged.

- Location: 30 one-row reference aliases of 12 quests of the first master that start with the game, each predicted
  reference placed and not deleted.
- Created: 16 created reference aliases of 15 quests, every one whose created object is a leveled list (4: they give
  1, 1, 1 and 5 records, nested lists followed), the rest spread over quests.
- Collections: the 11 collection aliases (5 quests of two later masters) filled from a forced location by a ref type
  of which the location's special reference list holds no row; 48 predicted members (1 to 7 an alias). For each, the
  placed references of the location's cells without the type in their own list (kind b), and those of child
  locations' cells with the type (kind a; one alias has child locations, none of their references carries the type),
  so an extra member is classed.
- SAS alive: 64 placed persistent actors of the first master without header flag 0x200, not disabled initially,
  spread over the 235 such actors no earlier input named (none with the flag is left).
- SAS persistent: the load cell is the exterior cell of the main worldspace, with an editor ID, whose 5 x 5 window
  holds at least 60 enabled and 3 initially disabled persistent non-actor references (no enable parent, no scripts,
  not deleted or ignored, a base whose model is not an editor marker's and that is not flagged as one, so that a
  loaded one has 3D of its own; 66 cells qualify), the lightest by the window's persistent references (433). Read: 32
  enabled references spread over the window's 79, the window's 4 disabled ones, and 16 enabled references three or
  four squares from the cell (reported). EX1's three load cells hold 5 to 10 such references in their windows, too
  few.

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `quest_alias_location_ref_v1` | 30 aliases | the alias holds the one placed reference its location's row of the alias's ref type names |
| `quest_alias_created_reference_v1` | 16 aliases, at the start and at the end of the part | a reference made at run time (load-order byte 0xFF), the same at both reads; its base is not part of this rule (the engine's created reference has none) |
| `quest_alias_created_reference_base_v1` | the same 16 | the reference's base is the alias's created object, and for a leveled list one of the records the list gives, never the list |
| `quest_collection_alias_location_placed_v1` | 11 collection aliases | the members are exactly the placed, not deleted references carrying the type in their own list whose position falls in a cell of the location (child locations not counted); order not predicted |
| `damage_alive_at_start_v1` | 64 actors | alive (IsDead false) |
| `world_persistent_refs_drawn_in_square_v1` | 36 references in the window | after the load, an enabled one is loaded (Is3DLoaded 1, not disabled); an initially disabled one stays disabled and not loaded |

## Decision

For every rule (EX1's protocol, as CF9's): refuted when at least two judged cases disagree; confirmed when none
disagrees and the minimum is judged; inconclusive otherwise (one disagreeing case is reported).

| Rule | Judged case | Agrees when | Minimum judged |
| --- | --- | --- | --- |
| `quest_alias_location_ref_v1` | quest running, a reference alias answer | the held reference is the predicted one | 20 |
| `quest_alias_created_reference_v1` | the quest running at both reads, reference alias answers | a reference held at the start with load-order byte 0xFF, the same at the end | 6 |
| `quest_alias_created_reference_base_v1` | a case the created rule judged with a reference made at run time | the base is the created object; for a leveled list, one of the records it gives | 12, of which 3 leveled |
| `quest_collection_alias_location_placed_v1` | quest running, a collection answer | the set of members is the predicted set | 8 |
| `damage_alive_at_start_v1` | DeadRef answered for the predicted reference, not disabled at the read | IsDead 0 | 40 |
| `world_persistent_refs_drawn_in_square_v1` | RefInfo answered for the reference, the player's read after the load answered, and the reference's square within 2 squares of the player's square as read | enabled: not disabled and loaded; initially disabled: disabled and not loaded | 20 enabled |

The window is taken from the player's position as read after the load, not from the input's cell: a reference of
the input's window outside the read one is reported (`outside_by_read`) with the ring, never judged.

Reported, not judged: each location alias's predicted reference read with RefInfo in the same block (whether it is in
memory, enabled and loaded, to explain an alias that disagrees); for collections, how many aliases miss a predicted
member and how many hold an extra one of kind a, kind b or other, and whether the members come in form ID order; for
created references, how many of the leveled ones have the list itself as base; actors read disabled; the ring
(references three or four squares away: how many read loaded); the control.

Out of scope, stated so: the members' order in a collection; what a created reference carries (scripts, level);
whether an actor dead at the read died after the start (the level-1 save is minutes into the game: such a death
counts as a disagreement, and the actors are read before anything moves the player); persistent references whose
base has no 3D of its own (decals, idle markers, markers).

## Control (reported, not judged)

CF15's empty one-row alias, read again as a reference alias, as a collection alias, and with RefInfo of its predicted
reference.

## Early checks

The harness stops the run when the probe wrote no line for the first block's 8 reads within 60 s
(`assert_answered`), and when the player's read after the load lies within 2048 units of the read at the start
(`assert_moved`, 60 s). A run stopped by either is not judged.

## Time

226 probe calls in 37 batches; the waits 13 minutes (120 s after the load); expected 1372 seconds = waits + 8 s per
batch + 300 s for the launch, 23 minutes; budget 27 minutes; timeout 1860 seconds.
