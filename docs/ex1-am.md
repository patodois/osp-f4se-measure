# EX1 protocol AM: weapon ammunition and maximum-count lists (parts AMD and AMO)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15. Design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`; private input SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`. Linux under
Proton only (the coordinator's order of 13/12). Outcome at best `observed`, labelled by platform; no registry status
changes from these runs. A rule an outcome supports goes to a Windows confirmation with its own pre-registration (the
inventory batch of the yield plan).

AM2 ([am2.md](am2.md), design 1, committed 2026-12-06) was written for exactly these rules, deployed and never run.
These parts run its cases and its decision rules unchanged (`tools/am2_lists.py`, `tools/analyze_am2.py`, brought
here as AM2 wrote them) under EX1's harness, with this bench's waits. Its cases were read from the records before
any run and no run read them since; one case (AM1's seventh weapon, again) was read by AM1, on purpose.

## Rules

| Rule | Part | Read as |
|---|---|---|
| `inventory_weapon_ammo_use_all_untemplated_v1` | AMD | the rule leaves open the ammunition of a weapon without an object template or whose ammunition list has the use-all flag; AM2 asks which of the two stops it |
| `inventory_weapon_ammo_two_draws_v1` | AMD | a weapon a leveled list gives brings two independent draws of its ammunition list (the range one direct gift gives, twice) |
| `inventory_leveled_max_count_first_forms_v1` | AMD | LVLM M on a use-all list caps the distinct forms of a round, entries in record order until M forms are held |
| `inventory_weapon_ammo_actor_own_v1` | AMO | the ammunition of a weapon an actor's own record holds directly: the larger of two draws of its list |

## Cases, chosen before the run (AM2's)

- AMD, by the probe's Draws into an empty container of the record's plugin, 200 draws each: one templated weapon whose
  list has the use-all flag alone; two untemplated weapons with a use-all list (the add-on's control and AM1's
  seventh); three untemplated weapons whose list has flags 3; three single-weapon lists (flags 0 given once, flags 0
  given twice, flags 3 given twice); ten use-all lists with a maximum count (the last entry a nested list of count 2
  or 3 with one to three places left, a nested entry before the last that shares a form with an earlier one, single
  forms with chances, three lists in the engine's measured scope).
- AMO, by the probe's PlacedMany, 100 actors of each of four bases whose own record holds a weapon directly, each
  base unaggressive, in no faction hostile to the player's, without script and without template flags (AM2's
  conditions, checked again by the safety check); each actor's inventory written at once and one second later, the
  actor deleted.

## Procedure

At the save's place, one launch each. AMD: the nine ammunition cases, then the ten lists; the harness stops the run
at once when the first call does not answer. AMO: the four bases; the same stop after the first. Waits: 0.12 s a
draw and 2 s a placed actor, plus 5 s a call (this bench drew 0.07 s a draw in design 14; Windows placed an actor
every 1.23 s in AM1).

## Decision rules (AM2's, unchanged)

- Ammunition models per case: `k=0` to `k=6` independent draws of the weapon's list, `k=1 doubled`, `larger of two`;
  AM1's ordered test, P_MIN 0.001, at least 30 valid draws.
- `inventory_weapon_ammo_use_all_untemplated_v1`: AM2's claim on the cause (the templated use-all weapon against the
  untemplated flags-3 weapons, each deciding `none` or `one draw`): decided (with the cause), unexplained or
  inconclusive; the rule asserts no value, so this is the reading reported, not a support. AM2's claim that the
  untemplated use-all weapons bring none is reported beside it.
- `inventory_weapon_ammo_two_draws_v1`: the flags-0 list given once, expected `k=2`: **supports** when confirmed,
  **contradicts** when corrected or unexplained, **open** otherwise. The two cases given twice are reported.
- `inventory_leveled_max_count_first_forms_v1`: AM2's `first_forms` claim over the ten lists: **supports** when
  confirmed (consistent in every list, every other variant rejected in one), **contradicts** when corrected or
  unexplained, **open** otherwise.
- `inventory_weapon_ammo_actor_own_v1`: AM2's claim over the four bases: **supports** when `larger of two` alone holds
  in every case, **contradicts** when another model alone holds or none does, **open** otherwise.

## What each outcome means

- **supports** on Linux: `observed` under Proton, to be confirmed on Windows by the inventory batch.
- Stays open in any case: weapons an outfit gives (no outfit holds one), list entries of more than one weapon (none
  with a list exists), what an actor equips or fires.

Expected time: AMD one launch of about 18 minutes (19 probe calls, 9.5 minutes of waits); AMO one launch of about
20 minutes (4 calls, 14 minutes of waits).
