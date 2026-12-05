# IT1: items, inventories, leveled lists, the item natives and encumbrance

Original code is MIT OR Apache-2.0. Status: design and decision rules, fixed
before the first run (this file's first commit precedes every IT1 run; the
design's SHA-256, `it1_design.design_digest()`, is written in each run's
plan). Runs on native Windows; it reads through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)), the plugin's
player snapshots and, for movement, the player's schema-1 node dumps as M1
reads them ([m1.md](m1.md)).

## Questions

1. **Leveled-list draws.** What the game gives when a leveled item list is
   given to a holder, for each kind of list: one entry, a choice, a chance of
   nothing (LVLD), the flags (LVLF 0x01, 0x02, 0x04), a count above 1, an
   entry with LVLO byte 10 not zero, and the fields no public source explains
   (LVLM, LVLG, LLKC, LVSG, ONAM); whether the player's level changes it.
2. **Start inventories.** What the player, three placed actors (one whose
   base has no template, two whose base takes its inventory from a template)
   and three placed containers never opened hold when the save is loaded.
3. **Encumbrance.** What changes when the player's carried weight is one unit
   below, equal to and one unit above the carry weight: the probe's
   `IsOverEncumbered`, the snapshot's actor values, and the ground speed with
   the forward key held.
4. **The natives.** `GetItemCount`, `GetContainer` and `IsEquipped` before and
   after each of `AddItem`, `RemoveItem`, `RemoveAllItems`, `EquipItem`,
   `UnequipItem`, `Drop` and `DropObject`.

## How the draws are made, and why

The container resets the request names cannot be forced fast: a reset waits
for the game's reset timer and an unloaded place. IT1 gives the list itself
instead, in one session:

- **Draws** (the probe's `Draws`): one empty container is placed (initially
  disabled) at the player; each draw is `AddItem(list, count)` on it, the
  probe reads its whole inventory (`GetInventoryItems` with `GetItemCount` of
  each form, and `GetInventoryValue`), then `RemoveAllItems` empties it. 200
  draws per case and level. Each draw is a fresh evaluation of the list by the
  game, so the draws are independent unless the game's random source is not.
- **Spawns** (the probe's `Spawns`): for two cases, a container whose record
  holds only that list (one entry, count 1) is placed and read, then deleted,
  200 times. This is the path a container's own start takes; it is compared
  with the same case's draws.

The private input `build/experiments/it1.json` names the records (plugin file
name and ID within it), the item weights and values, the lists' fields and
entries as the master file writes them, the holders' records and their
templates. Its generator reads the game's master file, so it is not in this
repository (as for E1 and AV1). Cases, holders and items are roles (`single`,
`choice`, `i07`, ...).

## Design (tools/it1_design.py, version 1)

Three parts, each a separate run from the same level-1 save. The probe's calls
run only after their console batch, while the world runs; every long call
(Draws, Spawns, the natives, FillTo) is alone in its batch, followed by a mark
and a wait (a Draws or Spawns call waits 250 ms per draw plus 5 s; the natives
120 s in all;
FillTo 6 s).

- **Part P, the pilot (reported only, decides nothing).** Start inventories,
  10 draws of every case and 10 spawns of each spawn case, the natives'
  protocol, one fill to one unit above the carry weight. It shows whether each
  read answers and how long a draw takes (the times the probe writes).
- **Part A.** Snapshot `start`; the start inventories (player and the six
  holders), the runtime value of every global the lists name, the player
  line; then 200 draws of every case (player level 1); then 200 spawns of
  each spawn case.
- **Part B.** Snapshot `start`; (version 3) the start inventories as part A
  reads them; the natives' protocol and the player's
  inventory after it; then for each offset −1, 0, +1: `FillTo(offset)`, a
  snapshot `enc0..2`, the player's inventory, and 12 movement segments (the
  forward key held 1.5, 2.25 and 3.0 s at headings 180 then 0 and 270 then 90,
  M1 version 2's pairs and pauses, a node dump before each and one after the
  last); then for L = 10, 20, 30: `player.setlevel L`, a snapshot, the player
  line, and 200 draws of every case whose list or a list it nests has an
  entry above level 1.

The natives' protocol (one probe call in version 1, two in version 2; each
step is followed by a read right
away and one a second later, `Utility.Wait(1.0)`): a container C placed
(enabled) at the player and emptied; C.AddItem(misc, 5); C.RemoveItem(misc,
2); C.RemoveItem(misc, 2, player); C.AddItem(misc, 3); C.RemoveAllItems(player);
player.RemoveItem(misc, 100); R = player.PlaceAtMe(misc, persistent);
C.AddItem(R); R.Drop(); player.AddItem(R); player.DropObject(misc, 1);
player.AddItem(A); EquipItem(A); AddItem(B); EquipItem(B) (A and B share a
BOD2 slot); UnequipItem(B); EquipItem(U) (U, a third armour of that slot, not
held); AddItem(WA); EquipItem(WA); AddItem(WB); EquipItem(WB); DropObject(U)
(worn); RemoveItem(B); RemoveItem(WB) (worn); then every test item removed and
C deleted. Each read: the player's and C's count of misc, the player's count
and `IsEquipped` of A, B, U, WA and WB, and `GetContainer` of R (its form ID; 0
for none).

`FillTo(offset)` adds or removes whole units of one item of weight 1 so that
`GetInventoryWeight` comes to the carry weight actor value plus the offset,
and writes the item's weight, the units, and (weight, carry weight,
`IsOverEncumbered`) before, right after and one second later.

## Version 2 (after the pilot, before part A)

The pilot (part P, 2026-12-05, reported only) showed four things the design
and the analysis now follow; nothing else changed (counts, levels, waits and
thresholds are version 1's):

- `Game.GetFormFromFile` gave no reference for the six placed holders (they
  are temporary references of the save's place; the player was in it). The
  probe's `InventoryNear` finds each by its base and the position its record
  gives (`Game.FindClosestReferenceOfType`, 100 units), writes the reference's
  form ID and position, and the analysis reads a holder only when that form
  ID is the record's own.
- The natives' call with ten arguments never ran (no line and no script
  error); calls of up to eight arguments did. The protocol is now two calls,
  `NativesItems` (steps 0 to 11: the misc counts and `GetContainer` judged)
  and `NativesEquip` (a start read, then steps 12 to 25: the armour and weapon
  counts and `IsEquipped` judged), each with the same steps and reads.
- `GetInventoryItems` gives no array for a holder that holds nothing: a draw
  line with `-1` forms is the empty outcome, and `LEFT` −1 counts as empty.
- With LVLM 3 over six use-all entries, the ten pilot draws all gave the first
  three entries' items. A fourth LVLM variant is added: only the first LVLM
  eligible entries, in the record's order, are given.

## Version 3 (after part A, before part B)

Part A's start reads found none of the six holders: the test save's place is
not the place the private input assumed. Its maker loads a test cell from the
main menu; that cell holds containers and no actor, and has no encounter
zone. Draws do not depend on the place, so part A's draws stand; its start
reads are reported as not read. Version 3:

- part B begins with the start inventories (before anything it changes):
  three of the test cell's own containers never opened (found by base and
  record position, as in version 2) and three actors placed by the probe from
  their bases (`InventoryPlaced`: `PlaceAtMe` enabled, read one second later,
  deleted); a placed actor's start is the engine's placed-actor start;
- the level variant "held to the place's zone" is dropped (no zone), so part
  B's level draws compare the player's level only;
- nothing else changes.

## Decision rules (tools/analyze_it1.py; fixed before the run, not tuned)

The analysis code is committed before part A runs (with version 2); the
pilot decides nothing.

### 1. Draws

An outcome is the set of (item, count) the holder holds after one draw. A
draw is valid when its line parses, its counts are positive and the
holder held no form before it (the probe counts the forms left after the
previous emptying, `LEFT`, before each `AddItem`); the case's player level
is the `drawstart` level, and a case whose `drawend` level differs is not
judged.

**The rule as the engine writes it (H0, `inventory_leveled_list_v1`)**, with a
uniform choice: at level L, the entries whose level is at most L; only those of
the highest such level unless LVLF 0x01; every eligible entry when LVLF 0x04,
else one chosen uniformly; LVLD/100 the chance of nothing per round; a count N
gives N separate rounds when LVLF 0x02, else one round whose counts are
multiplied by N; an entry gives its count of its item, or its list given that
many times the same way. H0 ignores LVLO byte 10, LVLM, LVLG, LLKC, LVSG and
ONAM.

**Variants** (each case is tested under every combination of the variants
that can matter for its lists; the others stay at H0):

- level: the player's level (H0), or the player's level held to the save
  place's encounter zone bounds (1 to 5);
- byte 10: ignored (H0), or a chance of nothing for that entry of b/100 (b at
  most 100; above 100 every time), or b/100 for b at most 100 and ignored
  above;
- LVLG: ignored (H0), or the global's runtime value (read in part A) replaces
  LVLD;
- count: by LVLF 0x02 (H0), always N rounds, or always one round times N;
- LVLM (when not 0): ignored (H0), or only LVLM entries chosen uniformly among
  the eligible ones are given (with LVLF 0x04), or at most LVLM of the entries
  that gave something are kept, chosen uniformly, or (version 2) only the
  first LVLM eligible entries in the record's order are given.

For each variant the exact outcome distribution is computed. A variant is
**consistent** with a case when no observed outcome has probability 0 under it
and the chi-square goodness-of-fit test gives p ≥ 0.001; outcomes with
expected count below 5 are pooled into one bin (merged with the smallest bin
when the pool's expected count is still below 5); a variant with one possible
outcome is consistent only when every draw is that outcome.

Per case and level: *inconclusive* when fewer than 150 draws are valid;
*confirmed* when H0 is consistent; *corrected* when H0 is not and at least one
variant is (the result names them); *unexplained* when none is. The
distribution (each outcome's count and its H0 probability) is published.

What the undocumented fields do is read from these verdicts: a field "has no
effect seen on the counts" when H0 is consistent for a case that has it, and
"changes the draw" otherwise, with the variants that fit. LLKC, LVSG and ONAM
have no variant: only H0 is tested for them. A field that changes only an
item's instance (its modifications), not its base form, cannot show in these
reads.

**Spawns.** The spawn draws are judged by the same rules (level: the player's
or the zone's, which agree at level 1), and compared with the same case's draws
by a chi-square test of homogeneity (pooled as above): *same distribution*
when p ≥ 0.001.

### 2. Start inventories

The expected inventory is computed from the records as the engine writes it
(`inventory_start_records_v1`, `inventory_outfit_worn_v1`): a container holds
its record's entries (a list given once under H0 at level 1, so only its
possible outcomes are expected); an actor whose base has no template holds its
record's entries plus one of each outfit item, worn; the player holds its
outfit, worn. Per holder: *agrees* when the read equals the expectation (for a
holder with lists: the fixed entries exactly and the rest a possible H0
outcome; worn items `IsEquipped` 1 and others 0); *differs* otherwise, listing
the extra and missing items. The two templated actors, which the engine leaves
open, are compared with two candidates (their own base's entries and outfit;
their template's) and the result names which one agrees, if any. The player's
`GetInventoryWeight` is compared with the engine's carried weight (the sum of
count × record weight) and its item count with the engine's real-data test (2
items, both worn, weight 1); the carry weight actor value (probe and snapshot)
with 210.

### 3. Encumbrance

Per state (−1, 0, +1): the weight and carry weight the fill wrote, and
`IsOverEncumbered` right after and one second later. The speed is M1's: the
segment rows and out/back pairs of `analyze_m1.segments` and the speed fit of
`analyze_m1.speed` (its acceptance rules unchanged), per state. A state
**slows** the player when its speed is measured and below 0.9 × the −1 state's
speed. The verdict names, for "at carry weight" and "one above": whether
`IsOverEncumbered` is 1 (both reads) and whether the state slows. Actor values
in the snapshots that change between the three states are listed (with their
values) and the speeds are reported beside M1's run speed.

### 4. The natives

For each step, the expected 13 numbers come from the engine's rules
(`inventory_item_natives_v1`, `inventory_equip_natives_v1`) applied to the
first read (step 0) as the start: AddItem adds the count (a placed reference:
its base, and the reference is then in that holder); RemoveItem takes up to the
count and gives it to the fourth argument when one is named; RemoveAllItems
empties into its argument; EquipItem wears (adding one when none is held) and
takes off a worn armour sharing a BOD2 bit or a worn weapon; UnequipItem takes
it off; and, where the engine has no rule, the public wiki's words: `Drop`
moves the reference out of its container into the world (GetContainer then
none) and `DropObject` removes the count from the holder (a worn item is then
not worn). GetContainer is judged at steps 0 to 10 only (whether DropObject
drops the tracked reference is reported). A step **agrees** when every judged
number of its later read equals the expectation. Per native: *confirmed* when
each of its steps agrees, *corrected* otherwise (the result lists the numbers).
Reads where the right-away read differs from the later one are reported.

## Added after the runs (reported, not judged)

Added to the analysis after part B's run of 2026-12-05; they decide nothing:

- For a container: its `GetInventoryWeight` and `GetInventoryValue` against
  the sums of count × record weight and count × record value of its record's
  fixed entries (`records_sum`).
- A container whose listing has no array while its weight or value is not
  zero is marked `not listed` instead of being compared: the script
  extender's `GetInventoryItems` listed no form for the containers never
  opened, so the listing cannot show what they hold.

## What it does not do

- It does not save, and it starts from a level-1 save; every part leaves the
  save as found (the harness checks).
- It does not force a container's own reset, and it reads no vendor, crafting
  or modification. An item's instance (legendary or modified) is not read:
  only base forms and their counts.
- It names no record in this repository; roles are the operator's labels.
