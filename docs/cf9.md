# CF9: confirmation batch 9

Original code is MIT OR Apache-2.0. Status: designed, not run. The design is fixed before the first run together with
its predictions, analysis and decision criteria in [cf9-preregistration.md](cf9-preregistration.md). That file's
SHA-256 is pinned in `tools/cf9_design.py` (`PREREGISTRATION_SHA256`) with the private input's (`INPUTS_SHA256`), and
the harness refuses to prepare a CF9 plan when either file differs. Both parts run on native Windows through the
probe ([harness.md](harness.md#jump-read-outs-through-the-probe)). Records and places come from a private input,
`build/experiments/cf9.json`, never from this repository: own-flag children, their parents and places by role (part
O); aliases, globals, enable parents and children by role (part X).

## Why

- CF7 confirmed the enable-chain rules but read the own-flag rule (`xesp_child_own_flag_ignored_v1`) only where a
  child's own flag was clear; the rule stayed pending. Part O reads the other direction at every reference of the
  seven masters that can show it and that no script names.
- EX1's design 3 supported three rules on macOS: reference aliases filled from one location-ref row, globals set at
  run time, and console toggles of enable parents reaching their children. Part X is their confirmation on the
  Windows bench at points no earlier input named.

Left out, with reasons: the alias readings EX1 contradicted or left open (several rows, the unique actor, the placed
variant): their selection or the engine's rule needs work first; B2R's and B6S's readings, whose contradictions are
classified as selection or read faults (a later batch with new selections).

## Part O (cell loads and console toggles)

From the level-1 save, never saved: the persistent pairs read at the save's place, their parents disabled from the
console and every pair read, then enabled and read; then for each other place the player's health raised and
restored (DM1's), the cell loaded, 120 seconds, the plugin's snapshot (design version 2: CF8's confirm-8 met a load
of about 90 seconds), the player and the health read, the pair read, toggled and read.

## Part X (probe calls and console toggles)

From the level-1 save, never saved, the player never moved: the aliases read; the enable parents and children read;
each global set to its stored value's whole part plus 7 and read back; the parents disabled from the console and
every pair read, then enabled and read. Calls go in blocks of 8, each closed by a mark.

## Safety

`cf9_design.safety` refuses any console command but the plugin's snapshot, probe calls on the part's list, a
console disable or enable of a listed enable parent (`FORMID.disable` or `.enable`, no argument; the console allowlist
takes no other form), SetGlobal only of a listed global to its listed value, and in part O the listed cell loads and
the player's health raised and restored. Nothing places or moves an actor other than the player, saves, fires or
equips.

## Result (2026-12-13, Windows)

Design version 2. Each part ran once on the iMac through the session kit (sessions confirm-11 and confirm-12), 50 of
50 and 179 of 179 probe calls answered; [results/cf9-windows-2026-12-13.json](../results/cf9-windows-2026-12-13.json).
A recount on the Mac from copies of the logs (byte-identical to the bench's) gave the bench's analysis files.

- Part O: `xesp_child_own_flag_ignored_v1` confirmed: 9 children of 5 parents judged (6 and 3 needed), every one
  of them on its chain (enabled), none on its own flag; after the toggles 18 of 18 reads followed the parent
  (reported).
- Part X: `vm_global_runtime_value_v1` confirmed (16 of 16 globals read back as set; 16 of 16 read their stored
  value before); `xesp_script_change_propagates_v1` confirmed (44 of 44 reads of 22 children after the toggles, 22
  telling the rule from a child that keeps its state); `quest_alias_location_ref_v1` inconclusive: 38 aliases of
  running quests judged (20 needed), 37 held the predicted reference, one was empty, which under the protocol leaves
  the rule open (two refute it); two quests were not running. Reported after the run, not judged: the empty alias
  is the only one of the 40 that is both a reference collection alias and carries a voice-type filter, and it is
  optional; the records do not say why it is empty.
