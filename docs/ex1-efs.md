# EX1 protocol EFS: magic effects at the start (part EFS)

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
