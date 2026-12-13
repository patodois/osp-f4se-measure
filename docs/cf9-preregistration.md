# CF9 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf9_design.py`, design version 2, design digest
`b1f64427109b95341b2d02485bde52a73ed355fdc5faab1ba5603b58d6030dea`), the analysis (`tools/analyze_cf9.py`) and the private input (`build/experiments/cf9.json`, SHA-256
`9a4408c9c44e786e228bdf21fa7bc45a30d38e659a9c4b83754d1273a0c6c848`).
Original code is MIT OR Apache-2.0. Each part is one run from the level-1 test save, never saved, on native Windows
(no translation layer), from a fresh checkout at the commit that holds this file. Part O runs in one session, part X
in another.

## Part O: a child's own flag against its enable chain, the direction CF7 did not read

`xesp_child_own_flag_ignored_v1` (pending) says a child with an enable parent takes the chain (its parent's state,
inverted when bit 0 of its enable-parent flags is set) and ignores its own initially-disabled flag. CF7 confirmed the
chain rules but read the own-flag rule only where the own flag was clear and the chain said disabled; EX1's B3R read
it the same way. CF9 reads the other direction: children whose own flag is set while their chain starts enabled.

| Rule | Prediction (the engine's rule) |
| --- | --- |
| `xesp_child_own_flag_ignored_v1` | each such child reads enabled (the chain), not disabled (its own flag) |

Points, chosen before the run by our own reader of the plugins and each fact read again through the engine's
`record_dump` (all agreed): every placed child in the seven masters whose own flag is set and whose chain starts
enabled, that is a reference (not an actor), carries no script, whose parent has no enable parent and no script, and
that no script property, alias or later master's override names, child or parent. 11 were found; 2 are left out
because a script property names their parent. The 9 read: 6 persistent children (5 under one parent, 1 under
another, both parents in later masters) read at the save's place, and 3 children that are not persistent, one per
parent, in three exterior cells of the first master, each read after its cell (or a named cell next to it) is loaded
from the console. 7 of the 9 carry a linked reference (CF7 left linked references out; here no other child exists).

Route: from the level-1 save, the player read; the 6 persistent children and their 2 parents read through RefInfo
(EX1's B3R route), then the 2 parents disabled from the console (`FORMID.disable`, EX1's XGC route) and every pair
read, then enabled and read. For each of the three exterior places: the player's health raised to 5,000 and restored
(DM1's), the cell loaded, 120 seconds, the plugin's snapshot (confirmed, or the run stops), the player and the
health read, the pair read, disabled, read, enabled and read. One read, one batch: no probe call shares a batch
with a console command. (Design version 2, before any CF9 run: CF8's first run met a load of about 90 seconds
with EX1's 30-second wait; nothing else changed.)

Decision (a child is judged when RefInfo answers its expected form and its parent's; its chain is the parent's read
state inverted by bit 0; it tells the rule from its own flag when that chain is enabled):

- `confirmed` when no judged child that tells them apart reads disabled, at least 6 are judged and they have at
  least 3 parents;
- `refuted` when at least 2 read disabled and they outnumber those that read their chain;
- else `inconclusive`.

Reported only: how many children were loaded, whether each parent read its record flag, the children after each
toggle (their parent's toggled state inverted by bit 0, the rule below), the places reached and the player's health.

## Part X: three rules EX1's design 3 supported on macOS, at new points

EX1's design 3 (macOS under Wine, part AQR read only and part XGC last) supported three pending rules: 15 of 15
reference aliases filled from their location's one location-ref row (`quest_alias_location_ref_v1`), 16 of 16
globals set at run time read back as set (`vm_global_runtime_value_v1`), and 38 of 38 child reads after a console
disable or enable of their parents following the toggled parent (`xesp_script_change_propagates_v1`). An exploration
changes no status; CF9 reads them again on the Windows bench at points no earlier input named.

| Rule | Prediction (the engine's rule) |
| --- | --- |
| `quest_alias_location_ref_v1` | an alias of a running start-game quest that is filled from a location alias and a location-ref type with one matching row holds that row's reference |
| `vm_global_runtime_value_v1` | a global set through the script interface reads back the value set |
| `xesp_script_change_propagates_v1` | after the console disables or enables a parent, each child reads the parent's new state inverted by bit 0 |

Points, chosen before the run by our own reader of the plugins, each fact read again through the engine's
`record_dump` (all agreed; EX1's alias selector checks each alias the same way):

- 40 reference aliases of 37 start-game quests of the first master, each filled from a forced location alias and a
  location-ref type with exactly one row in that location, with no conditions on the alias, none an alias EX1 read
  (13 of the quests had another alias read by EX1), none predicting a reference an earlier input named;
- 16 non-constant globals with one stored float (12 of the first master, 4 of four later masters; 14 stored at 0,
  one at 0.25, one at 80), none hard-coded (form ID under 0x800), none named by a script property, an alias or a
  later override, none read by an earlier input; each set to its stored value's whole part plus 7;
- 22 children with an enable parent, none read by an earlier input, at most 3 a parent, 13 parents (9 of them read
  by CF7 or EX1; 4 of later masters): 11 under an enabled parent with bit 0 clear, 8 under a disabled parent with bit
  0 clear, 3 under an enabled parent with bit 0 set; every own flag clear; no script, link, alias or override names a
  child or a parent.

Route: from the level-1 save, never saved, the player never moved: the 40 aliases read (AliasRef: the quest's
running flag and the alias's reference); the 13 parents and 22 children read (RefInfo); each global set (SetGlobal)
and read back (GlobalValue) in the same block; the 13 parents disabled from the console and every pair read, then
enabled and read. Calls go in blocks of 8, each closed by a mark.

Decision rules (EX1's protocol for these three rules: one disagreeing case is reported, two refute):

- Aliases: an alias is judged when its quest is running. `confirmed` when every judged alias holds the predicted
  reference and at least 20 are judged; `refuted` when at least 2 hold another (or none); else `inconclusive`.
- Globals: a global is judged when GlobalValue answers after the set; it agrees within 0.001 plus 1e-5 of the value
  set. `confirmed` when all agree and at least 12 are judged; `refuted` when at least 2 disagree; else
  `inconclusive`.
- Toggles: a child read is judged when its parent answered in the toggled state (disabled after disable, enabled
  after enable); it agrees when the child reads that state inverted by bit 0; it tells the rule from a child that
  keeps its state when that differs from the child's read before the toggles. `confirmed` when all agree, at least
  32 reads of at least 16 children are judged and at least 16 tell; `refuted` when at least 2 disagree; else
  `inconclusive`.

Reported only: aliases of quests not running, empty aliases, each global's read before the set against its stored
value, and the children's reads before the toggles against their chain (CF7's supported rule).

## What any outcome does

A confirmation moves the rule to `supported` in the engine's registry, within the scope this file states (part O:
children of script-free parents with their own flag set; part X: one-row location-ref aliases, globals set through
the script interface, console toggles of script-free parents). A refutation is reported with its numbers and the
rule stays pending until a correction is measured as its own `observed` rule. A run that fails is not judged.
Nothing in this file changes after the run.
