# AM2: what AM1 left on ammunition and on lists with a maximum count

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every AM2 run; the
design's SHA-256, `am2_design.design_digest()`, is written in each run's plan).
Runs on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from
a private input, `build/experiments/am2.json`, never from this repository;
cases appear here and in results by their roles only. Code:
`tools/am2_design.py`, `tools/am2_lists.py`, `tools/analyze_am2.py`.

## Questions

AM1 ([am1.md](am1.md)) left two models found after its data, and one weapon
whose ammunition list gave nothing. AM2 fixes them before its runs.

1. **Row 9, the ammunition that comes with a weapon.**
   - AM1's seventh weapon brought no ammunition. Its list has the use-all flag
     alone (4), and the weapon has no object template. Which of the two stops
     the ammunition?
   - An actor whose own record holds a weapon directly: one draw of the
     weapon's list, the larger of two draws (AM1's model after the data), or
     two draws?
   - A list entry of count 2 of a weapon: two draws per weapon (per unit),
     per round of the list, or per call?
   - IT1's weapons given to the player by `AddItem` brought no ammunition: is
     that AM1's rule (a weapon without a list brings none)?
2. **Row 7, the maximum count.** A use-all list with a maximum count (LVLM)
   whose entries name nested lists: does `first_forms` (AM1's model after its
   part B) hold, against `first_gave` and the other variants, on lists built to
   tell them apart?

## What the records say (read before the run)

Read with our own record reader from the seven official plugins:

- **A weapon with an object template whose list has the use-all flag alone.**
  Only one family of weapons has it, in one add-on; their list is one entry of
  count 1. A weapon of the same add-on without a template uses the same list:
  it is the control.
- **Weapons without a template whose list has flags 3** exist in the base
  game; with AM1's seventh, they separate the two causes.
- **A weapon in an outfit (case d).** No outfit in the seven plugins holds a
  weapon (every outfit holds armour only). The case does not occur in the
  game's data, so AM2 does not measure it.
- **A list entry of count 2 of a weapon (case e).** No list holds an entry of
  count 2 or more naming a weapon with an ammunition list (such entries name
  only thrown weapons, which have none). Lists of weapons do appear as nested
  entries of count 2. AM2 measures the rule on a single-weapon list given with a
  count of 2 (flags 0 and flags 3) and with a count of 1.
- **IT1's weapons given to the player** were melee weapons without an
  ammunition list: AM1's rule already says none. AM2 checks it once more.
- **Nested entries of LVLM lists.** In the official plugins the nested entries
  of LVLM lists have counts 1 to 3, never 4; AM2 covers counts 2 and 3 with
  one to three places left when the entry is reached.
- **A list global that is not constant (LVLG).** AM1 already measured one (set
  by the probe to 0 and to 50); AM2 adds no case.

## Parts

Each part is one run from the level-1 test save, never saved.

- **P, the pilot (reported only).** Every route once with few draws: a weapon
  of each plugin given to an empty container of that plugin (10 draws), a
  single-weapon list given with a count of 2 (10), actors placed from three
  bases (3 each), IT1's weapon given to the player (5), two LVLM lists (20).
  About 2 minutes.
- **A, the ammunition (row 9).** Six weapons given directly to an empty
  container (`Draws`, 200 each): the templated use-all weapon, two untemplated
  use-all weapons (the add-on's control and AM1's seventh again), three
  untemplated weapons whose list has flags 3. Three single-weapon list cases
  (200 each): flags 0 with counts 1 and 2, flags 3 with count 2. Actors placed
  from four bases whose own record holds a weapon directly (`PlacedMany`, 100
  each). IT1's weapon given to the player (`GiveRead`, 40). About 27 minutes.
- **B, the lists (row 7).** Ten use-all LVLM lists, 200 draws each. About 10
  minutes.

A record of an add-on is drawn into an empty container of the same add-on
(`Draws` finds both forms by one plugin name). The probe is unchanged.

## Safety by construction

Nothing in the design may kill or reload the player. `am2_design.safety()`
checks every step before the run, and `steps()` refuses a design it does not
pass:

- every command is a probe call of a safe function (`Draws`, `GiveRead`,
  `PlacedMany`, `Mark`, the probe's open and player reads) or the harness's own
  snapshot (`ospsnap`, a read); any other console command is refused;
- `GiveRead` only to the player, never to an actor;
- `PlacedMany` only of an actor base the input declares, at most 100 per call;
  each declared base must have aggression 0, no faction hostile to the
  player's, no script and no template flags. The input must state each of
  these, or the design refuses it;
- no explosive, no fall: nothing is fired or equipped, the player is never
  moved.

Placed actors are deleted by the probe one second after they appear. The
harness stops a run, before its next step, when the game writes a snapshot
nobody asked for (a load: death or reload); nothing more is sent.

## The ammunition (row 9): models and decision rules

For each case the models are exact distributions of the ammunition the holder
gains, computed before the run from the weapon's list under IT1's corrected
rules, as in AM1:

- `k=K`, K independent draws of the weapon's list, K = 0 to 6;
- `k=1 doubled`, one draw counted twice;
- `larger of two`, the larger by total count of two draws;
- models with the same distribution are one label (`k=1 = larger of two` for a
  list of one entry);
- a weapon without a list has the one model `k=0`.

The test is AM1's ordered test (outcomes sorted by total count in bins of at
least 5 expected, chi-square, P_MIN = 0.001; an outcome of probability 0
rejects). A case with fewer than 30 valid draws gives no verdict. A case's
verdict is AM1's (`confirmed`, `corrected`, `unexplained`, `several`;
`decided` or `several` without an expectation).

**The claims.**

| Claim | Cases | Rule |
| --- | --- | --- |
| The cause of AM1's seventh | the templated use-all weapon; three untemplated flags-3 weapons | each group's outcome is `none` (`k=0`) or `one draw` (`k=1`) when every case decides the same; `decided` with the cause in the table below; `unexplained` when a case is unexplained or the cases of a group differ; `inconclusive` otherwise |
| Untemplated use-all weapons bring none | the control and AM1's seventh | confirmed when both are confirmed (`k=0`); corrected when either is corrected or unexplained; inconclusive otherwise |
| An actor's own directly held weapon: the larger of two draws | four bases, 100 actors each | by model over the cases: a model holds when it is consistent in every case. Confirmed when `larger of two` alone holds; corrected when one other model alone holds; unexplained when none holds; inconclusive otherwise |
| A weapon a list gives: two draws per weapon | count 1 flags 0 (`k=2`), count 2 flags 0 and flags 3 (`k=4`) | as the second claim |
| IT1's melee weapon given to the player: none | one | as the second claim (`k=0`) |

| Templated use-all | Untemplated flags 3 | Cause |
| --- | --- | --- |
| none | one draw | the use-all flag alone stops the ammunition |
| one draw | none | a weapon without an object template brings none |
| none | none | either alone stops it |
| one draw | one draw | only the two together stop it |

For a list entry of count 2 the decision reads per unit when both count-2
cases give `k=4`, per round when flags 3 gives `k=4` and flags 0 gives `k=2`,
per call when both give `k=2`.

## The lists (row 7): variants and decision rules

Every list is evaluated exactly with IT1's evaluator under nine LVLM variants:
AM1's six (`ignored`, `first`, `pick_first`, `cap_after`, `first_gave`,
`first_passed`), and three fixed here:

- `first_forms`: M caps the distinct forms in the result, not the entries.
  Entries are taken in record order, each with its chance of nothing, until
  the result holds M forms. A nested entry of count N is N rounds of its list
  when that list has the each-count flag (2), else one round of count N. Each
  form given joins when it is already held (its count grows) or when fewer
  than M forms are held; otherwise it is dropped.
- `forms_all`: the same joining rule, but every entry is reached.
- `forms_round_stop`: as `first_forms`, but the remaining rounds of an entry
  stop once M forms are held.

The ten lists cover: a last entry that is a nested list of count 2 or 3 with
one to three places left; a nested entry before the last that shares a form
with an earlier entry; single forms with chances (where `first_forms` is
`first_gave`); C1's list again; and lists with a list-scope global (LVSG).

**The test.** A variant is consistent with a case when no observed outcome has
probability 0 under it and both IT1's goodness test on the outcomes and AM1's
ordered test on (distinct forms, total count) keep it at P_MIN. The second
test sees what IT1's pooling hides when a list has many rare outcomes.

**The claims.**

- **`first_forms`.** Confirmed when it is consistent in every judged case and
  every other variant is rejected in at least one; corrected when it is
  rejected somewhere and exactly one other variant is consistent everywhere;
  unexplained when none is; inconclusive otherwise.
- **`first_gave` in the engine's scope.** Three cases are within the rule the
  engine now uses (single forms or nested lists of count 1 that cannot repeat
  a form). Confirmed when `first_gave` is consistent in each and `ignored`,
  `first`, `pick_first` and `cap_after` are each rejected in at least one;
  corrected when it is rejected in one; inconclusive otherwise.

## Power

Simulated from the private input's exact models at the planned sizes, before
any run:

- **Ammunition.** In every case each wrong model is rejected in at least 95%
  of simulated samples (200 draws, 100 actors, 40 gifts). The actor claim
  gives the right verdict in 98 of 100 simulated runs with `larger of two`
  true, 99 with `k=1`, 100 with `k=2`, 99 with `k=1 doubled`.
- **Lists.** With each of the nine variants true, the `first_forms` verdict is
  the right one in 20 of 20 simulated runs; the scope verdict is the right one
  in 20 of 20 for each of `first_forms`, `cap_after`, `pick_first`, `first`
  and `ignored` true.

## What AM2 does not do

- No weapon in an outfit (none exists in the official plugins), no nested
  entry of count 4 (none exists), no literal entry of count 2 of a weapon with
  a list (none exists).
- No new LVLG case (AM1 measured one).
- No level other than 1, no vendor, no death drop, no container that
  respawns. It reads what a holder holds, not what an actor equips.
- The pilot's numbers are reported, never judged. Models found after seeing
  the data are reported, not judged.
