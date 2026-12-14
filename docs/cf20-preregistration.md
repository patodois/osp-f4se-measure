# CF20 pre-registration (design version 4: parts K and W)

Fixed before any run, with the design (`tools/cf20_design.py`, design version 4, design digest `d5db3ccf6ef425a39883cedde9b54e8f6ec69a35647818184ee41833a0f7cc0e`), the analysis
(`tools/analyze_cf20.py`) and the private input (`build/experiments/cf20.json`, SHA-256 `24c15f3c500e98aebe9bc21918d2dbf0ae2fce9bb22f942505b7b800c4d0683e`).
Original code is MIT OR Apache-2.0. Part K judges no rule of the engine: it checks the probe's revision 3
(`docs/probe-reads.md`) against known cases before any rule depends on it. One run from the level-1 test save, never
saved; first on Linux under Proton, then on native Windows. The probe and our second script are compiled from the
commit that holds this file and pinned by their SHA-256 in each run's sheet.

## The points

Chosen by our own reader of the first master. The interior cell holds no placed actor; its four references have no
script, no enable parent, no link and no scale, and no earlier input named them: a locked container (a lock record of
level 0), an unlocked container (no lock record), a movable item and a static at another rotation (30 to 150 degrees
apart about the vertical, at most 1,024 units apart). The two magic effects are the player rows of an earlier
exploration's effect part (named before: the known case here is the console's own read of the same effect in the same
run, not a rule). Two quests that start with the game and have an attached script, three weathers and one item, none
named before. The input's two falls (128 and 32 units) are no longer used.

## Checks

Each check is `pass`, `fail` (answered, not as below) or `unread` (no answer).

| Check | Pass when |
| --- | --- |
| `haseffect:ROLE` | the player's HasEffect (actor 20) equals the console's `player.hasmagiceffect` of the same effect read through the scratch global; `unread` when the console's read left the sentinel |
| `haseffect:not_effect` | `haseffect none` for a form that is not a magic effect |
| `sstate:ROLE` | the attached script found (its state reported); `sstate:no_script`: not found |
| `set_getiscurrentweather` | every global answered 0 or 1, at most one of them 1 |
| `removeitem` | the item's count is the start's plus 3 after the add, plus 1 after removing 2, the start's after removing 1 |
| `angle:player:AT` | answered for the player |
| `angle:target:AT` | the static's position within 1 unit and angles within 0.5 degree of its record |
| `angle:moved:cell` | answered for the movable reference (its record agreement reported: it may settle after the load) |
| `lockstate:ROLE` | answered for the container (what it says against the lock record is reported: that is the lock rules' question) |
| `lockwatch:ROLE` | registered |
| `lockset:ROLE:LOCK` | IsLocked right after equals the lock asked |
| `moveref:0` | the movable reference's position within 2 units of the static's right after (its angles reported: the move rule's question) |
| `moveref:1` | position as above and its angles within 0.5 degree of the static's right after |

`revision_3` is `pass` when every check passes, `fail` when any fails, `unread` otherwise. A `fail` or `unread`
check keeps its call out of every later design until its cause is found and the check passes in a new run. Reported,
never checked: the lock events our second script writes (whether a script's Lock raises one is a rule's question), the
movable reference's pose one second after each move.

## Part W

Part W runs part K's reads, changes and checks above in the same order, its `revision_3` included (the Windows gate of
the probe's revision 3), and between part K's reads at the save's place and its cell load three groups at the same
place. The input's sections `r` and `am` name the records; none was named before but EX1's four actor bases, read
again here as a replication on Windows.

### The removeitem half of `inventory_set_by_caller_v1`

Nine items of the first master, one or two of each of seven kinds (miscellaneous, component, aid, armour, note, key;
no book, no weapon), unscripted, with a name, not deleted. The console adds 5 of each, removes 2, removes 3, adds 2,
removes 9; each row's count is read with `Holds` before and after each step (all rows in one console batch per step).

| Outcome | When |
| --- | --- |
| `supports` | every judged removal leaves the count before less the count removed, never below 0, and each of the three removal steps is judged on at least 8 rows |
| `contradicts` | one judged removal leaves another count |
| `open` | otherwise |

A removal is judged when the counts before and after it both answered. The additions are reported (`additem_agrees`),
not judged: the additem half was EX1's.

### The ammunition

AM2's records, models and tests, unchanged (`tools/analyze_am2.py`, `tools/am2_lists.py`, docs/am2.md), with the
probe's `Draws` (into an empty container of the record's plugin placed disabled at the player) and `PlacedMany`.

- `inventory_weapon_ammo_two_draws_v1`: two weapons whose ammunition comes from a use-all list, each in a list of the
  same plugin holding only it (count 1, flags 3). Each list is drawn 200 times (expected `k=2`: the weapon and two
  draws of its ammunition list) and each weapon 200 times directly (expected `k=1`). `supports` when all four cases
  are `confirmed` at their expectation, `contradicts` when one is `corrected` or `unexplained`, `open` otherwise.
- `inventory_leveled_max_count_first_forms_v1`: eight lists of the first master with a maximum count, none named
  before, each drawn 200 times and tested against every list variant (AM2's `list_test`). A variant is separated from
  `first_forms` when its exact distribution differs from `first_forms`' by a total variation of at least 0.15 on one
  of the eight lists. `supports` when `first_forms` is consistent on every list and each separated variant is
  rejected on at least one; `contradicts` when `first_forms` is rejected on a list; `open` otherwise. The variants these
  lists do not separate (computed from the input before the run: `forms_all`, `forms_round_stop` and `first_gave`)
  are reported, never counted as decided.
- `inventory_weapon_ammo_actor_own_v1`: 100 actors of each of EX1's four bases placed at the player one at a time,
  each read and deleted (`PlacedMany`); AM2's actor claim (the larger of two draws): `confirmed` read as `supports`,
  `corrected` or `unexplained` as `contradicts`, otherwise `open`.

Power, simulated from the input before the run with AM2's samplers: each two-draw case rejects every other model in
1.0 of 30 samples, each actor base in 0.9 to 1.0 of 30, and the list rule reaches the right outcome in 1.0 of 30 for
`first_forms` and each separated variant.

### Waits and time

On Windows AM1's runs took 85 to 100 ms a draw and 1.25 s a placed actor. A Draws call waits 150 ms a draw plus 6 s,
a PlacedMany call 1.7 s an actor plus 6 s. One launch: 105 probe calls, 66 console batches at 7.3 s, 27 minutes of
waits, the 300 s launch, about 40 minutes.

## Versions 1 and 2, and version 3

Version 1 (design digest `461fd7bb594cccb824830912128224bcbbbc3db21697c0a545917e0b5b7a223d`, the same input) ran part
K once on Linux under Proton: all 37 calls answered and every check passed but the two falls (`fall:ROLE`: a rise of at
least half the raise, a landing within 16 units). Fall's first sample came 0.53 s after the raise, about 0.1 s between
samples whatever was asked, every sample within 0.12 units of where the player stood. The probe's Fall then read a
sample at once after the raise; version 2 (design digest
`2dca1d3963604bafd78f2f63e58f1d8f15f08f2a2ec52aeb146f32c3b6c622d3`) ran part F, Fall alone at 512 and 256 units, once
on Linux: that sample already equalled the height before the raise and every later one too. Fall was removed from the
probe (`docs/probe-reads.md`), and `walk_gravity_v1` stays parked. Version 3 is version 1's part K without the falls;
every other read, change and check is version 1's. Version 4 adds part W and changes nothing in part K.

Part K alone, expected time on Windows: one launch of about 15 minutes (35 probe calls, 33 console batches at 8 s, 5
minutes of waits, the 300 s launch).
