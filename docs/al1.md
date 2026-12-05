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
  seconds for it to stop. Changes the game.
- `Clock`: real seconds since launch and game days passed.
- `DrawsValue`: like IT1's draws (AddItem of the list into one placed empty
  container, read, emptied), each draw read with `GetInventoryValue`,
  `GetInventoryWeight`, the ammunition apart (the forms that cast to `Ammo`:
  their total count, `GetGoldValue` times count, their IDs) and the inventory.
  Changes the game.

## Design

Three runs, each a fresh game process, never saved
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
  globals read again; one list (`repeat_after_set`) drawn again 200 or 400
  times.

The epic-chance globals of the game are all constant (record flag 0x40), so
the request's "a global that is not constant, at two values" cannot be met by
setting a value. The design does what fits: three globals of record values
10, 50 and 100 (each pair uses one), and the set test, which tries the
console's `set GLOBAL to 100` and the native `SetValue(100)` on the 10-valued
global and reads it back after each. If neither changes it, the repeat is a
reproducibility check of the same list at the same value, and the global's
value is varied only across lists.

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

**Row 3 (several candidates), judged at the `after` read of its loaded case.**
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

**Row 4 (one candidate), at the `after` read:** `confirmed` when the
reference is the engine's; `differs` for another; `open: empty, quest not
running` when the quest did not start; `differs: empty` when it runs empty.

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
0.001 to 0.01 `suggestive`, otherwise `no difference seen`. After the set test,
the repeated list is compared with its own record-value draws and with its twin
by the same rule. The set test: `changed` when either route reads back the
asked value, `unchanged` when both read the record value.

Models found after seeing the data are reported, not judged.
