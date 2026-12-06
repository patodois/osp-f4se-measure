# AM1: the ammunition that comes with a weapon, and lists with a maximum count and chances

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every AM1 run; the
design's SHA-256, `am1_design.design_digest()`, is written in each run's plan).
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from
a private input, `build/experiments/am1.json`, never from this repository;
cases appear here and in results by their roles only.

## Questions

1. **Row 4, the ammunition that comes with a weapon.** C1 ([c1.md](c1.md))
   saw ammunition with a weapon given by a single-weapon list (60 to 140
   rounds in steps of 10 with one weapon, 2 to 10 with another) and with the
   same weapons given directly to a container (30 to 70, and 1 to 5). What
   rule gives the amount, and does it hold for a weapon given to the player,
   to an actor, and in an actor's or a container's start inventory?
2. **Row 7, the maximum count.** A use-all list with a maximum count (LVLM)
   whose entries carry chances of nothing (byte 10 of the entry): which of
   the candidate rules gives its draws, among them C1's "the first M that gave
   something", found after C1's data and fixed here before AM1's runs.
3. **Row 7, a list global that is not constant.** Does a list's global (LVLG)
   replace its chance of nothing (LVLD) with the global's value at run time,
   for a global whose record is not constant, set by the probe; and again for
   IT1's constant global, set by the console's `set` (AL1: the script's
   `SetValue` is refused on a constant global, the console's `set` takes)?

## What the records say (read before the run)

A weapon record holds, besides its own ammunition (DNAM), the form of a
leveled item list in its LNAM subrecord: a list of ammunition, which this
design calls the weapon's ammunition list. The private input reads it with our
own record reader. C1's ranges are exactly those lists' ranges: the first
weapon's list gives one entry of 30, 40, 50, 60 or 70, the second's 1 to 5. So
one draw of the list matches C1's direct gifts and two draws match C1's
listed gifts. That reading came after C1's data; AM1 tests it with the rule
fixed here, on weapons C1 did not use.

Some weapons' lists differ from their own ammunition (the list gives another
kind), some nest a list of counts (ten or thirty draws of a list of 3 to 7),
some use entries with a byte 10 above 100, and some weapons have no list.

## Parts

Each part is one run from the level-1 test save, never saved.

- **P, the pilot (reported only).** Each route once with few draws: two
  weapons given to the empty container and one single-weapon list (10 draws
  each), a weapon given to the player and to a placed actor (5 gifts each),
  actors placed from a base whose record holds a weapon (3), containers placed
  from a base that holds one (5), an LVLM list (20 draws), and each global set
  (the probe's global to 0, the constant global by the console's `set` to 0),
  read back and its list drawn (10). About 3 minutes. It shows the new probe functions'
  lines, the start inventories of the player and of the placed actor, and the
  read-backs.
- **A, the ammunition (row 4).** Nine weapons given to the empty container one
  at a time (`Draws`, 200 draws each), one of them again with a count of 2; five
  single-weapon lists drawn into it (200 each), two weapons given 40 times to
  the player and one 40 times to a placed actor (`GiveRead`), 40 actors placed
  from each of four bases whose record holds a weapon, directly or by a list
  (`PlacedMany`), and 100 containers placed from each of two bases whose record
  holds a weapon (`Spawns`). About 24 minutes.
- **B, the lists (row 7).** Four use-all LVLM lists, 200 draws each; the
  non-constant global read at the start, the list it governs and an LVLM list
  that nests it drawn 200 times at its starting value, then set by the probe
  to 0 and to 50, each read back, both lists drawn 200 times at each value and
  the global read again after; IT1's constant-global list drawn 200 times with
  its global set by the console to 0 and to 50, read back. About 12 minutes.

`GiveRead` (new): one holder, the player or one actor placed from a base,
waits a second, writes its start inventory, then gives the weapon (`AddItem`)
and writes the holder's inventory after each gift, and removes every form whose
count rose above its start count, so each gift starts from the same
inventory. `PlacedMany` (new): places actors of a base one at a time, writes
each inventory at once and one second later, and deletes the actor. Both call
only natives the probe already used. The bases placed are friendly, without
template, without script, and hold no ammunition in their own record.

## The ammunition (row 4): models and decision rules

For each case the models are exact distributions of the ammunition the holder
gains (ammunition forms only; for `GiveRead` less the start counts), computed
before the run from the weapon's list under IT1's corrected rules (byte 10 up
to 100 is the entry's chance of nothing, above 100 ignored; a list global's run
time value replaces LVLD):

- `k=K`, K independent draws of the weapon's list, K = 0 to 4 (a gift of 2 is
  part of K);
- `k=1 doubled`, one draw counted twice;
- for a weapon whose list gives another kind than its own ammunition, each of
  these again with the kind of its own ammunition (`..., DNAM kind`);
- a weapon without a list has the one model `k=0`.

**The test.** IT1's goodness test pools every outcome expected fewer than 5
times into one bin; with a wide count range (a sum of ten uniform draws gives
41 counts) that makes one bin and no test. AM1's ammunition test sorts the
outcomes by their total count and cuts them into contiguous bins of at least 5
expected each (the remainder joins the last bin), then IT1's chi-square with
P_MIN = 0.001; an outcome of probability 0 under a model rejects it, as in IT1.
A case with fewer than 30 valid draws gives no verdict.

**A case's verdict.** `confirmed`: the expected model is the one consistent
model. `corrected`: it is rejected and another is consistent. `unexplained`:
every model is rejected. `several`: more than one is consistent. For a case
with no expectation (a gift of 2, the player, an actor, the starts):
`decided` when exactly one model is consistent, `several` otherwise.

**The claims.**

| Claim | Cases | Rule |
| --- | --- | --- |
| A weapon given directly to a container brings one draw of its list | seven weapons with a list, a count of 1 | confirmed when every case is confirmed (`k=1`); corrected when any is corrected or unexplained; inconclusive otherwise |
| A weapon without a list brings no ammunition | two direct, one listed | the same, with `k=0` |
| A weapon given by a list brings two draws of its list | four lists of a weapon with a list | the same, with `k=2` |
| The open cases | a gift of 2, the player, an actor, actors' and containers' starts | reported with the model each decides, no expectation |

Two cases name the weapon's own kind against its list's kind, one a list of
counts with entries above 100, one a use-all list of counts with a nested list
and a chance of nothing.

**Power.** Simulated from the private input's exact models, 40 samples per
pair at the planned sizes: every model is rejected with probability 1.00
whenever another is true, in every case, except one pair: with a weapon whose
list is a sum of ten draws given 40 times to the player, a true `k=1 doubled`
leaves `k=2` unrejected (0.08; a doubled truth shows as every count even, which
the analysis reports). A true model is rejected by chance in 1 of 40 simulated
samples at 40 gifts and in none at 100 or 200 draws.

## The lists (row 7): models and decision rules

Every list is evaluated exactly with IT1's evaluator, under each pair of an
LVLG variant and an LVLM variant:

- LVLM: `ignored`, `first` (the first M entries in record order), `pick_first`,
  `cap_after` (IT1's two), `first_gave` (entries in record order, each rolled
  against its chance of nothing; the first M that gave something are kept), and
  `first_passed` (the same, but an entry takes a place when its own roll
  passes, even if the list it names then gives nothing);
- LVLG: `replaces` (the value read from the game replaces LVLD), `record` (the
  global's record value replaces LVLD), `ignored` (LVLD).

The global's value used is the probe's read before the draws (the read-back),
never the value asked.

**Verdicts.** Each draw case lists the consistent pairs under IT1's goodness
test (its draws are few outcomes, where IT1's pooling works).

- **LVLM.** Over every judged case of a use-all list with LVLM (with LVLG
  `replaces`), an LVLM variant holds when it is consistent in every case.
  `first_gave` is confirmed when it alone holds, corrected when another alone
  holds, unexplained when none holds, inconclusive when several do.
- **LVLG.** Over every case at a value other than the record's, `replaces` is
  confirmed when it is consistent everywhere (with some LVLM variant) and
  `record` and `ignored` are each rejected somewhere; corrected when
  `replaces` fails and another holds; unexplained when none holds.

**Power.** Simulated from the private input: with each LVLM variant true, the
LVLM verdict is the right one in at least 39 of 40 simulated runs (the six
variants separate in the two lists with chances on every entry; C1's list and
a list with one entry per draw add the rest). With each of the 18 pairs true,
the LVLG verdict is the right one in at least 19 of 20 simulated runs. The
constant global's list has one entry, so it cannot separate LVLM variants
there; its LVLG verdict is pooled with the probe's.

## What AM1 does not do

- No level other than 1 (the save's), and no actor's own level beyond the read.
- No container that respawns, no vendor, no death drop.
- It reads what a holder holds, not what an actor equips or fires.
- The pilot's numbers are reported, never judged.
- Models found after seeing the data are reported, not judged.

## Models added after the runs (reported, not judged)

The decision rules above are unchanged; these models were written after
seeing the data and are reported beside the verdicts, never as verdicts.

- **`first_forms` (LVLM).** M caps the distinct forms in the result, not the
  entries. Entries are taken in record order, each with its chance of nothing,
  until the result holds M forms; later entries are not reached. A nested
  list's entry of count N is N rounds of that list, and within the entry each
  form joins the result when it is already there (its count grows) or when a
  place is free; otherwise it is dropped. With entries of one item each it is
  `first_gave`. Part B's four cases whose last entry is a nested list with a
  count of 2 or 3 rejected every pre-set rule (a single form from that entry,
  sometimes with a count of 2 or 3); this model fits all eight cases.
- **The larger of two draws (ammunition).** For actors whose own record holds
  the weapon directly, the counts lean high: one draw fits poorly, the larger
  (by count) of two draws of LNAM fits. It is reported for every case with a
  list.

A next experiment should fix both before running, together with the weapon
whose use-all LNAM list gave no ammunition (the use-all flag alone, or no
object template).
