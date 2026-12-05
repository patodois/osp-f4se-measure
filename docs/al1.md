# AL1: quest alias fills in a new game, and the epic-chance global of leveled lists

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every AL1 run; the
design's SHA-256, `al1_design.design_digest()`, is written in each run's plan).
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from a
private input, `build/experiments/al1.json`, never from this repository; the
input names every quest, alias, reference, list and global by a neutral role.

## Questions

Part 1, what the game puts in quest aliases, against an engine's fills (the
engine's list of references for each alias is in the private input, in the
engine's own order):

1. the workshop collection of the settlement parent quest: its count (the
   engine finds 37 with the add-ons) and every member in order;
2. the same collection of three add-on parent quests (the engine finds one
   member in two of them and four in the third), and of the add-on where the
   engine's search stays open (two candidates named);
3. the two reference aliases whose search leaves several candidates (51 and
   30): which one the game chose;
4. eight aliases whose search leaves one candidate: confirm it;
5. controls: an alias of a unique actor, two created aliases (one an object,
   one an actor), an external alias and the alias it takes its reference from.

Part 2, the epic-chance global of a leveled item list (LVSG): twin lists, the
same entries, flags, chances and keyword chances, one with the global and one
without, drawn side by side.

## What is read

The probe ([papyrus/osp_probe.psc](../papyrus/osp_probe.psc)) adds, with
stubs written from the public Creation Kit wiki (source per line in
`papyrus/stubs/`):

- `AliasRef`: `Quest.GetAlias(ID)` cast to a reference alias, then
  `GetReference()`; the line gives the quest's running state and stage and the
  reference (its form ID, base, parent place, disabled, 3D loaded, position),
  `0` for none.
- `AliasCollection`: the same cast to a collection alias, `GetCount()`, then
  `GetAt(i)` for every index (up to 200), then the count again.
- `StartQuest`: `Start()` on a quest; with restart, `Stop()` first and up to ten
  seconds for it to stop. Changes the game. From version 3 it also reads, in
  the same call right after `Start`, the case's reference aliases of that
  quest (`startref`).
- `Clock`: real seconds since launch and game days passed.
- `DrawsValue`: like IT1's draws (AddItem of the list into one placed empty
  container, read, emptied), each draw read with `GetInventoryValue`,
  `GetInventoryWeight`, the ammunition apart (the forms that cast to `Ammo`:
  their total count, `GetGoldValue` times count, their IDs) and the inventory.
  Changes the game.

## Design

Three runs (four from version 4), each a fresh game process, never saved
([al1_design.py](../tools/al1_design.py)).

- **P, pilot (reported only).** A new game started from the main menu (the
  startup console command loads the start place; no save is loaded: a new
  game, so quests that start with the game run; the probe step showed the
  same reads by this route and by a save). One read of every alias, one
  loaded case cut to one read, the global reads and set test, and ten draws of
  each side of the first pair. It tells which reads answer and how fast draws
  run before A and B.
- **A, aliases.** A new game from the main menu. Every alias is read right
  after the start (`t0`, after the probe's open and the load wait), again 60 s
  later (`t60`) and 300 s after `t0` (`t300`, the judged read). The wait: the
  settlement parents' start-up scripts loop over their workshops for some time
  (the engine's own replay saw the game's parent at a later stage than its
  own); 300 s covers their start on this slower machine, and `t0`/`t60` show
  what changes on the way. Then each loaded case, in order: the player is
  moved (a place loaded by the console, or `player.moveto` to a reference),
  30 s of wait, the case's aliases read (`before`), its quests started (one is
  stopped and started again, as it runs from the start), 10 s, read again
  (`after`, the judged read for rows 3 and 4).
  Why the loaded cases: every one-candidate alias picked and the second
  several-candidate alias sit in quests that do not start with the game, and
  their aliases carry the "in the loaded area" flag; at `t300` they can only
  be empty. A case moves the player to the candidate's area and starts the
  quest, so the alias can fill.
- **B, epic-chance global.** From the level-1 save (the same start as IT1 and
  C1). The three epic-chance globals read; six pairs of twin lists drawn,
  `with_lvsg` then `without`, 200 or 400 draws per side; the set test; the
  globals read again; then each pair's list with LVSG drawn again, as many
  times, with its global at the second value.

The epic-chance globals of the game are all constant (record flag 0x40).
Version 1 used three of them at their record values (10, 50 and 100), and a
set test of the console's `set GLOBAL to 100` and the native `SetValue(100)`.

**Version 2 (after the pilot, before A and B).** In the pilot the console's
`set` changed the 10-valued constant global: it read back 100 (the native
`SetValue` came after it and cannot be told apart). So part B now gives each
global a second value (100 becomes 0, 50 becomes 0, 10 becomes 100), set by
the console after the record-value draws and read back, and draws each list
with LVSG again at it. The set test runs the native `SetValue(50)` first, on
the 10-valued global, and reads it back, then the console's `set` of every
global. A constant flag that the console overrides is reported as such: the
request's "a global that is not constant" is met only in that sense.
In the pilot the room loaded by the console did not bring the first child
candidate's quest to start (`Start` returned false, the alias stayed empty). The
loaded cases now move the player to the engine's candidate reference itself
(`player.moveto`; an actor moves with its AI), and before the start the probe
reads that reference by its form ID (`RefInfo`: found, 3D loaded, disabled,
distance from its record position and from the player). The add-on robot
quest is no longer started: it has required aliases filled from a story event,
which a plain `Start` cannot give; its alias is read at `t0` to `t300` only.
The pilot of version 2 runs every row-4 case.

**Version 3 (after the second pilot, before A and B).** The second pilot found
the candidates of the four actor aliases loaded, near the player and enabled,
yet `Start` returned false for their quests; the game logged for one of them
that an event-scoped quest cannot be started outside the story manager. Of the
engine's one-candidate aliases, all but three belong to quests started by a
story event (the private input's census: script events and a location
change); the three left share one quest. That quest started, its scripts ran,
and six seconds later the game reverted (the probe's log closed; every later
read was lost). So: the cases of the event-scoped quests are dropped (their
aliases are still read at `t0` to `t300`; row 4 for them is open, with the
reason); the judged read of rows 3 and 4 is now the one `StartQuest` writes in
the same call, right after `Start`; and the case that reverted runs last in
part A. The native `SetValue` on the constant global was refused by the game
("cannot set the value of a constant", its script log); the console's `set`
had changed it in the first pilot.

**Version 4 (after A, before C).** In A, the move to the cluster of candidates
of the first several-candidate alias did not move the player (the target is
not a persistent reference; the player stayed where the previous case had put
it), so its labels could not be told apart there. Part C, a new game from the
main menu, moves the player to a persistent reference of the same world, then
sets the player's position (`player.setpos x`, `y`, `z`, 64 units above the
candidate) on one candidate of the cluster, waits 30 s, reads the alias, stops
and starts the quest (the alias read in the same call), then does the same on a
second candidate of the cluster, about 500 units away. At the first position
the closest candidate and the first among the loaded differ; at the second,
the closest changes and the first among the loaded does not. Each start of
part C is judged by row 3's rule.

## Decision rules

Fixed before the first run. References are compared by load-order form ID;
the summary names them by their place in the engine's list.

**Rows 1 and 2 (collections), judged at `t300`:**

- `confirmed`: the count equals the engine's, the members are the engine's
  set and their order is the engine's order;
- `confirmed, other order`: count and set agree, the order differs; the
  order is named among the engine's order, placement order (load order, then
  record order in the file), form-ID order and each reversed (every name that
  fits), or "another order", with the Kendall distance to each;
- `differs`: the count or the set differ (counts of missing and extra members
  given);
- `open: empty at the judged read` / `open: ...` when the alias is empty or
  the read did not answer;
- the add-on whose search stays open: `reported` (count, members, and how many
  of the two named candidates are in it).

**Row 3 (several candidates), judged at the read right after `Start` of its
loaded case (version 3; the `after` read 10 s later is reported).**
The labels below are tested; each one that holds is reported, the verdict is
"fits" with all of them:

- `engine first overall`: the engine's first candidate;
- `placement first overall`: the candidate placed first (load order, record
  order);
- `engine first among the loaded` / `placement first among the loaded`: the
  first, in the engine's or placement order, of the candidates in the same
  world as the player, not in an interior, within two exterior grid squares
  (4096 units) of the player's square;
- `closest to the player`: the nearest of the candidates in the player's
  world (3D distance from the player's read position);
- `empty`, `not a candidate`, or `other` when none holds.

The cases place the player on a candidate that is not the engine's first; for
the first alias it is not the first among the loaded either (for the second it
is the only candidate within reach), so the labels can be told apart. One reading
per alias decides nothing about a random choice; a fit is reported as a fit.

**Row 4 (one candidate), at the read right after `Start` (version 3; at
`t300` for an alias without a case):** `confirmed` when the reference is the engine's; `differs` for
another; `open: empty, quest not running` when the quest did not start;
`differs: empty` when it runs empty. The candidate's own read (`RefInfo`)
before the start is reported with it.

**Row 5, at `t300`:**

- unique actor: `confirmed` when the reference is the engine's;
- created: `confirmed` when the form ID's top byte is 0xFF (made at run time)
  and its base is the alias's create-object base;
- external: `confirmed` when the reference equals the source alias's at the
  same read and the engine's.

**Part 2, per pair at the record value, `with_lvsg` against `without`.** Five
measures, each by IT1's chi-square homogeneity test (pooled bins):

- the non-ammunition items drawn (form and count);
- the inventory value without the ammunition's value;
- the inventory weight (to 0.01);
- the ammunition count;
- whether nothing but ammunition (or nothing) was drawn.

The smallest p of the five decides: below 0.001 `differs` (the measures named),
0.001 to 0.01 `suggestive`, otherwise `no difference seen`.

At the second value (version 2), each list with LVSG is compared with its own
record-value draws (the global's value is the only change) and with its twin
without LVSG, by the same rule; when the global did not read back the second
value the first comparison is `open: the global did not take the value`. The
set test: per route, `changed` when the read-back value is the asked one,
`unchanged` when it is not (`mixed` when the console changed some globals
only).

Control of the value measure: for each pair, the most distinct values (without
ammunition) that one same set of drawn items took. Above 1, the value reads
more than the base forms (the instance's modifications); if it is 1 everywhere,
a `no difference seen` on value may only mean the value does not see them,
and is reported so.

Models found after seeing the data are reported, not judged.
