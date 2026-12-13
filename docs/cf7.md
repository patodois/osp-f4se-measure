# CF7: confirmation batch 7

Original code is MIT OR Apache-2.0. Status: run once (Result below); design fixed before the first run together with its
predictions, analysis and decision criteria in [cf7-preregistration.md](cf7-preregistration.md). That file's SHA-256
is pinned in `tools/cf7_design.py` (`PREREGISTRATION_SHA256`) with the private input's (`INPUTS_SHA256`), and the
harness refuses to prepare a CF7 plan when either file differs. Both parts run on native Windows through the probe
([harness.md](harness.md#jump-read-outs-through-the-probe)). Records come from a private input,
`build/experiments/cf7.json`, never from this repository: references, parents, children and globals by role (part
A), five container bases by role (`n1`, `n2`, `n3`, `c1`, `c2`; part B).

## Why

- EX1's part B3R (macOS under Wine) supported nine pending rules: the initial enable flag, the enable-parent chain
  (two rules), the initial chain, bit 0's inversion, a child's own flag ignored, a global's stored value, and a placed
  reference's position (two rules). An exploration changes no status; CF7 is their confirmation on the Windows bench,
  at points no earlier input named.
- CF6's part B left three container readings inconclusive because of a parse of the placed copies' form IDs, not
  the route. CF7 judges them for the first time, at bases no earlier input named.

Left out, with reasons: the current location (`world_current_location_parent_radius_no_lcsr_cf5_v1`, observed): the
rule speaks of interior places only, the two interior places whose parent location has a world radius were read by
CF4 and CF5, and an exterior place is outside the rule's statement. A child whose own record flag is set: none
passed the selection (each such child or its parent is named by a script or an alias), so the own-flag rule is read
as EX1 read it.

## Part A (reads only)

From the level-1 save, never saved, the player never moved and no console change:

1. the player read;
2. RefInfo of 24 references with no enable parent (12 initially disabled, 12 enabled);
3. RefInfo of each of 20 enable parents, each followed by its children (29 in all);
4. GlobalValue of 32 globals (16 constant);
5. the player read; `qqq`.

Calls go in blocks of 8, each closed by a mark (EX1's route).

## Part B (placed copies)

From the level-1 save, never saved, the player never moved: 8 copies of each of the three templated bases and 4 of
each of the two fixed-only bases placed at the player, each read after one second and deleted (`InventoryPlaced`),
one copy a batch; the player read; `qqq`.

## Expected time

Part A: 107 probe calls, 17 batches, about 8 minutes with the console overhead per batch. Part B: 34 probe calls,
35 batches, about 11 minutes. With the run sheet's smoke run, about 35 minutes of game.

## Running

```
python3 tools/run_experiment.py CF7 --cf7-part A --probe build/probe/osp_probe.pex   # then --cf7-part B
```

## Result (2026-12-13, Windows)

Both parts ran once on the iMac through the session kit, 107 of 107 and 34 of 34 probe calls answered;
[results/cf7-windows-2026-12-13.json](../results/cf7-windows-2026-12-13.json). Judged by the analysis pinned for the
run; a recount from the raw logs gave the same analysis files byte for byte.

- Part A, all nine rules confirmed: 24 of 24 flags; 29 of 29 children on the chain (22 that tell it from their own
  flag, 12 with bit 0 set, none following its own flag); 32 of 32 globals; 72 of 72 positions, largest difference
  0.0.
- `inventory_container_listing_fixed_cf6_v1`: refuted. 8 of 24 listings equal to the record; in the other 16 every
  record entry was there at its count, plus ammunition forms the record does not hold.
- `inventory_container_template_drawn_per_reference_cf6_v1`: confirmed (8, 5 and 7 distinct totals among 8 copies).
- `inventory_container_fixed_only_copies_cf6_v1`: confirmed, 8 of 8 at the record's sums.

After the run (reported, not judged): the refutation comes from the game, not the analysis. The extra forms are
items the copies hold: in two of the three bases, one for each weapon with an ammunition list (WEAP LNAM), of the kind
its list gives and at a count within its list's range in 32 of 32 cases (one at 100 in every copy, the others between
3 and 11 and different between copies), which is one draw of each weapon's list, as the engine's supported AM1 rule
for a weapon a container record holds says. The third base's weapon also has a list (3 to 7 rounds of the ammunition
its record already holds at 50): it listed 50 and nothing more in 8 of 8 copies, no draw, against that rule. The
reading left out the weapons' ammunition lists; CF6's bases held armor only, where it held. The distinct totals of the
base with no added ammunition (5 of 8) show the draw per reference without the ammunition counts.
