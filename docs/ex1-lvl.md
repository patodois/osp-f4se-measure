# EX1 protocol LVL: leveled item lists (part LVL)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15: parts AMD and AMO are added (protocol AM) and the private input gains AM2's input (SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`); this part's reads, rules and decisions are unchanged; design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`.

Design 14, written before any run of design 14. Design digest `023e151c593f3055692da079d9336bfa03415a1ee1a59a4f883c145b92bc6047`; private input SHA-256 `390d81601c4c27d2776b1053dd16943c32d015999f9848a9a45bb9570596da8e`. Linux under
Proton only (the coordinator's order of 13/12). Outcome at best `observed`, labelled by platform; no registry status
changes from these runs. A rule an outcome supports goes to a Windows confirmation with its own pre-registration (the
inventory batch of the yield plan). IT1 (docs/it1.md, Windows) drew the same lists; this part reads the cases inside
the rule's determined scope again under Proton, at two player levels.

## Rule

`inventory_leveled_list_v1`: a leveled item list given N times gives, at the holder's level (a container's: the
player's), the entries whose level is at or below it, only those of the highest such level unless LVLF bit 0 is set;
every eligible entry when bit 2 is set, else one; N separate rounds when bit 1 is set, else one round whose counts
are multiplied by N; each entry's count times; a nested list given the same way.

The other three leveled-list rules of the plain-work pool are not read here: `npc_leveled_list_flags_v1` asks for an
overlay plugin (none on the benches), `npc_leveled_item_flag_use_all_v1` found no human actor base whose outfit list
is a use-all list inside the determined scope, and `inventory_leveled_max_count_first_forms_v1` needs lists with a
maximum count (outside this rule's scope, and IT1 judged its one such case already).

## Cases, chosen before the run

- IT1's private input (version 3): the cases whose list tree holds no chance of nothing between 1 and 99, no maximum
  count, no global, no keyword chance, no epic chance, no override name and no entry with byte 10 set: 8 of its 18
  (one entry; a choice of three; that choice given 3 at once; a choice of three with bit 1 given 3 at once; a use-all
  list; entries at five levels with flags 0; entries at five levels with bits 0 and 1; a choice of three with bits 0
  and 1). 7 lists, 23 items, all from the first master.
- The two cases with an entry above level 1 are drawn again at player level 20.

## Procedure

At the save's place, with the probe's Draws (IT1's call, unchanged: a container of IT1's holder base placed disabled at
the player and emptied; per draw the list added N times, the container's inventory written and emptied; the
container deleted at the end): each case 100 times; the harness stops the run at once when the first case's call
does not answer. Then the console sets the player's level to 20, the player's level is read, and the two level cases
are drawn 100 times again.

## Decision rule

- A call is judged when it wrote its start line, at least 50 valid draws and the same player level at its start and
  end. The engine's reading of the case at that level (IT1's evaluator under its H0, `tools/analyze_it1.py`) gives
  the outcomes the list can give.
- A case agrees when every valid draw is one of those outcomes. The rule does not say how a choice is made: the
  frequencies are reported with IT1's goodness test against an even choice, never judged.
- **supports**: every judged call agrees and at least 6 were judged. **contradicts**: any judged call holds a draw
  outside. **open**: otherwise.

## What each outcome means

- **supports** on Linux: `observed` under Proton, to be confirmed on Windows by the inventory batch.
- Stays open in any case: actors' levels (only a container's, which is the player's, is read), chances of nothing,
  maximum counts, globals and the other fields outside the determined scope, and how a choice is drawn.

Expected time: one launch of about 13 minutes (13 probe calls, 5.4 minutes of waits, 17 console batches, launch and
quit).
