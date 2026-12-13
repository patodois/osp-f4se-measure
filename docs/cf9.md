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
