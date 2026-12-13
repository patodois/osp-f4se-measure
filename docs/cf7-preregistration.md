# CF7 pre-registration

Fixed before the run sheet existed, with the design (`tools/cf7_design.py`, design version 1, design digest
`aa658fe567ddf9283b2efebdbb515e5fa52a26dad78c88fc5b1ea154a78a20b4`), the analysis (`tools/analyze_cf7.py`) and the
private input (`build/experiments/cf7.json`, SHA-256
`88c3c5dc3702b911e510bff8b2faac50ce7471b6eee76bf1c0cc13acc6c930b6`).
Original code is MIT OR Apache-2.0. Each part is one run from the level-1 test save, never saved, on native Windows.

## Part A: nine rules EX1 supported on macOS, at new points

EX1's part B3R (docs/ex1-b3.md, macOS under Wine) supported nine pending rules of the engine's registry. CF7 reads
them again on the Windows bench at points no earlier input named, with the same route (the probe's RefInfo and
GlobalValue at the save's place, no console change, blocks of 8 calls each closed by a mark).

| Rule | Prediction (the engine's rule) |
| --- | --- |
| `vm_host_is_disabled_flag_v1` | IsDisabled answers the record's initially-disabled flag (0x800) |
| `vm_host_is_disabled_chain_v1`, `xesp_child_follows_parent_v1` | a child is disabled exactly when its parent's read state, inverted when bit 0 of its enable-parent flags is set, is disabled |
| `xesp_initial_state_chain_v1` | the same with the parent's record flag in place of its read state |
| `xesp_flag_bit0_opposite_v1` | over the children with bit 0 set: the inverted state |
| `xesp_child_own_flag_ignored_v1` | a child whose own record flag differs from the chain takes the chain, not its own flag |
| `vm_host_global_fltv_v1` | GetValue of a global answers its one stored float |
| `world_placed_position_v1`, `world_position_natives_v1` | a placed reference that is not an actor reads its record's position on every axis |

Points, chosen before the run by our own reader of the plugins and each fact read again through the engine's
`record_dump` (all agreed):

- 24 persistent references with no enable parent, none an enable parent: 12 initially disabled (10 of the first
  master, 2 of two later masters) and 12 enabled (9 and 3, each later one from a different master), at most one per
  cell in the first master; static, collection, furniture, activator, idle marker or light bases (no moveable
  static).
- 29 children with an enable parent, at most 4 a parent, 20 parents (8 of them parents EX1 read; their children are
  new): 12 whose parent is enabled and bit 0 set (chain: disabled), 10 whose parent is disabled and bit 0 clear
  (chain: disabled), 7 whose parent is enabled and bit 0 clear (chain: enabled). 6 children and 6 parents are of two
  later masters. Every child's own flag is clear (no child with its own flag set passed the selection), so 22 tell
  the chain from their own flag, and the own-flag rule is read as EX1 read it: a child whose own flag says enabled
  under a disabled chain.
- 32 globals with one stored float: 16 constant and 16 not (4 of each from later masters).
- None of the references, parents, children or globals has a script, a linked reference, an alias or a script
  property that names it in any of the seven masters, or a record a later master overrides; none was named by an
  earlier experiment's input or by EX1's.
- Positions are judged on references whose base kind is static, collection, furniture, activator, idle marker,
  light, door, container, terminal, texture set or flora (72 of the 73 references); others are reported.

Decision rules (a reference is judged when RefInfo answers the expected form; a global when it answers a number):

- Flag: `confirmed` when every judged reference's IsDisabled equals its record flag, at least 16 are judged and at
  least 8 of each class; `refuted` when any judged one differs; else `inconclusive`.
- Chain (both chain rules): a child is judged when it and its parent answered. `confirmed` when every judged child
  equals its chain value, at least 20 are judged and at least 8 of them tell the chain from their own flag;
  `refuted` when any differs; else `inconclusive`. Initial state: the same with the parent's record flag. Bit 0: the
  same over the children with bit 0 set, at least 6.
- Own flag ignored: over the judged children whose own flag differs from the initial chain, `confirmed` when none
  follows its own flag and at least 8 are judged; `refuted` when at least 2 follow it and they outnumber those that
  follow the chain; else `inconclusive`.
- Globals: a value agrees within 0.001 plus 1e-5 of the stored float. `refuted` when a constant global disagrees or
  more than half of the others do; `confirmed` when none disagrees and at least 24 are judged; else `inconclusive`,
  with the disagreeing roles reported (a script may set a global before the save).
- Positions (both rules): each judged reference within 0.5 units of its record on every axis. `confirmed` when all
  agree and at least 24 are judged; `refuted` when any differs; else `inconclusive`.

Reported only: the parents' own flags against IsDisabled, how many references were loaded, and which were not
answered.

## Part B: three of CF6's container readings, at new bases (first judged measurement)

CF6's part B left three readings inconclusive: every placed copy answered, but its form ID (the 0xFF index of a
reference placed during the run) printed as a negative number and CF6's analysis did not parse it. Read again with
the parse repaired (reported, not judged), the copies agreed with all three. CF7 judges them for the first time,
with CF6's route (the probe's InventoryPlaced: one copy of a base placed at the player, read after one second and
deleted, one a batch) at five container bases no earlier input named:

- `n1`, `n2`, `n3`: bases with at least one entry whose item has an object template with several combinations
  (8, 7 and 3 entries; 5, 1 and 1 templated, all weapons), each read on 8 copies;
- `c1`, `c2`: bases whose entries are all plain miscellaneous items (13 and 31 entries), each read on 4 copies.

A copy is valid when it answered and its found form ID carries the 0xFF index. A listing is the inventory's forms
with their counts summed by form.

| Rule | Prediction | Decision |
| --- | --- | --- |
| `inventory_container_listing_fixed_cf6_v1` | every valid copy of `n1`, `n2`, `n3` that lists lists exactly the record's forms and counts | `confirmed` when at least 16 listings are judged and all agree; `refuted` when any differs |
| `inventory_container_template_drawn_per_reference_cf6_v1` | the copies of each of `n1`, `n2`, `n3` read at least two different totals (weight to 0.01, value) | `confirmed` when all three have at least 6 valid copies and read `per_reference`; `refuted` when any reads `per_base` (all equal) |
| `inventory_container_fixed_only_copies_cf6_v1` | every valid copy of `c1` and `c2` reads its record's sums (weight within 0.01, value exact) | `confirmed` when at least 6 are valid and all agree; `refuted` when any differs |

Reported only: each templated copy's totals, and each copy that listed nothing.

## What any outcome does

Part A: each rule is a pending rule of the engine's registry that EX1 supported on macOS; a confirmation here, on
the Windows bench with this pre-registration, moves it to `supported`; a refutation is reported with its numbers
and the rule stays pending until a correction is measured as its own `observed` rule. Part B: these are first
judged measurements, so a confirmation enters the registry as `observed` at most; a refutation is reported with its
numbers. A run that fails is not judged. Nothing in this file changes after the run.
