# EX1 protocol EFS: magic effects at the start (part EFS)

Design 17, written after explore-23 (design 16, Linux) and before any run of design 17. Design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`;
private input SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`.

- Explore-23 is void for the rule. Its rows took "without conditions" from the spell entry only, while the engine
  also counts the magic effect's own conditions (a conditioned effect is open, not expected 1): 12 of its 14 expected
  rows, the player's included, were in that case. Its one judged expected row (the player's, read 0) is such a row,
  so it is no evidence against the rule. Its two judged controls read 0 as expected. Its cell load did land (the
  player's read named the cell), but design 16's stop on a move under 2,048 units ended the run, because that cell's
  origin lies 1,434 units from the save's place.
- Rows of design 17: an expected row's effect has no conditions on its spell entry or on the magic effect itself.
  The first master holds 32 placed actors that qualify (untemplated, unscripted, enabled, no enable parent), in 21
  cells, at most one or a few per cell, most of them in cells full of hostile actors. Kept: the one qualifying actor
  in each of 9 cells without a hostile crowd (7 interiors, 2 exteriors): 9 expected rows (the minimum is 8) and one
  control per actor, plus 2 player controls at the save's place (the first is the early stop).
- Procedure: per cell, the player's health restored, the console's load, the platform's wait and the gate, the
  player's reference read, then that cell's rows. No move stop; an actor's row is judged only when the player's read
  after its cell's load names that cell.
- Decision rule and outcomes as below. Expected time: one launch of about 29 minutes (nine loads at the platform's 60-second wait).

Design 16, written before any run of design 16. Design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`; private input SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`. Linux under
Proton only (the coordinator's order of 13/12). Outcome at best `observed`, labelled by platform; no registry status
changes from these runs. A supported outcome goes to a Windows confirmation with its own pre-registration.

## Rule

`effect_start_effects_v1`: an actor's active magic effects at the start are those of its start spells' entries
without conditions (the spells of its base's and its race's SPLO lists), and no other: HasMagicEffect is 0 for any
other magic effect the run did not apply.

## Rows, chosen before the run

- 27 rows of (holder, magic effect, expected value), from the first master's records: 14 effects of a start spell's
  entry without conditions (expected 1) and 13 controls, effects that none of the holder's start spells lists, with
  or without conditions (expected 0; other races' abilities).
- Holders: the player (1 effect, 2 controls), read at the save's place, and 11 placed actors of one interior cell (its
  untemplated, unscripted, enabled actors with no enable parent, unaggressive but for one; 13 effects, 11 controls).
  None of these actors or cells is named by an earlier input.

## Procedure

At the save's place, per player row: B4C's scratch global set by the console to the sentinel and then to the
holder's HasMagicEffect of the effect (`set ... to REF.hasmagiceffect FORM`, the closed list's pattern), read back by
the probe's GlobalValue; the harness stops the run at once when the first read does not answer. Then the player's
health raised, the console's load of the cell, the platform's wait and the gate, the player's reference (the run
stops when the player did not move), and each actor row the same way. The player's health is read at the end.

## Decision rule

- A row is judged when the global no longer holds the sentinel; it agrees when the read equals the expected value.
- **supports**: every judged row agrees, at least 8 effects and 8 controls judged. **contradicts**: any judged row
  disagrees. **open**: otherwise.

## What each outcome means

- **supports** on Linux: `observed` under Proton, to be confirmed on Windows.
- Stays open in any case: entries with conditions (the engine leaves them open), leveled spell lists, actors whose
  state changed since the start in ways the save holds (the player has played the save's first minutes; the cell's
  actors are read on its first load).

Expected time: one launch of about 19 minutes (31 probe calls, 64 console batches, one cell load).
