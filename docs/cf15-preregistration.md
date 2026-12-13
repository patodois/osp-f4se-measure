# CF15 pre-registration

Fixed before the run sheets existed, with the design (`tools/cf15_design.py`, design version 1, design digest
`31f2b58df49f2e2b664d5b004367156cbde3dd54a1138bdc20965ab3f84d4675`), the analysis (`tools/analyze_cf15.py`) and the private input (`build/experiments/cf15.json`, SHA-256
`fb7d08a4b58cbd7e3659c6106b82f4798d85d08c74390d82d1bfd1d3213b4a89`).
Original code is MIT OR Apache-2.0. One run of part A from the level-1 test save, never saved, the player never moved,
on native Windows (no translation layer), from a fresh checkout at the commit that holds this file. Probe revision 1
reads only; the deployed probe is the pinned one.

## The points

Chosen before the run by our own reader of the seven masters, which follows the engine's model of quest aliases
(`crates/fo4-vm`, quest aliases: the location-ref rows of a forced location, the several-row readings, the placed
references of the location's cells, unique actors, forced, created and borrowed references, collections) with the
player's base given as the caller's assumption. The engine binary is not run in this batch; each prediction is the
model's answer for the record facts read. Left out everywhere: every quest and alias an earlier private input read,
every reference an earlier input named (as a prediction or a read), quests a later master overrides, and aliases
with fill conditions (except the voice-type aliases). Quests read at the save are quests that start with the game,
except where a section says otherwise. A reference alias is judged when its quest runs at the read and the probe
answers it as a reference alias; an answer of `-1` (not a reference alias) is reported and never judged, and a quest
not running is reported and never judged (except the stopped forced aliases below).

## Rules and predictions

| Rule | Points | Prediction (the engine's model) |
| --- | --- | --- |
| `quest_alias_location_ref_v1` | 30 aliases read at the save, 2 right after a quest start | the alias holds the one placed reference its location's row of the alias's ref type names |
| `quest_alias_location_ref_distinct_v1` | 20 aliases (16 judged: 1 of quests that start with the game, the rest of quests that do not, judged only if running) | several rows of the type, one reference: the alias holds it |
| `quest_alias_location_ref_shared_v1` | 49 aliases in 16 groups (2 to 6 per group) | the aliases sharing a location and a ref type, in alias ID order, hold the distinct references of the rows in first-row order |
| `quest_alias_location_ref_placed_v1` | 16 aliases | no row of the type: the alias holds the one placed, not deleted reference of a cell of the location that carries the type in its own location-ref list |
| `quest_alias_unique_actor_ref_v1` | 24 aliases at the save (6 whose unique actor is the player's base), 17 right after a quest start | the one placed actor of the base; for the player's base the player's reference |
| `quest_alias_forced_reference_v1` | 16 aliases of running quests at the save, 1 right after a quest start; 10 aliases of quests that do not start with the game | the forced reference; a quest not running holds none |
| `quest_alias_created_reference_v1` | 12 aliases | a reference made at run time (load-order byte 0xFF) whose base is the alias's created object, the same at the start and at the end of the run |
| `quest_alias_external_live_v1` | 24 borrowing aliases naming 16 aliases | the borrowing alias holds what the named alias holds when read (both in one block) |
| `quest_collection_alias_location_refs_v1` | 14 collection aliases of later masters | the distinct rows of the type in first-row order; every one of these has no row of its type, so each is empty |
| `cond_fn_426_voice_type_v1` | 3 aliases | the held actor's base has a voice type the conditions name (a voice type, or the voice types of a list) |

Quests started (AL1's criteria for a safe start: no story event, no script, no scene that begins on quest start, no
alias that adds packages, spells, factions or created objects, not started with the game, not overridden): 8
quests, 20 aliases read in the StartQuest call (18 judged; the rest predict a reference an earlier input
named and are reported). One alias adds items to its reference: that reference's inventory is read before and after
(reported).

## Decision

For every rule (EX1's protocol, as CF9's): refuted when at least two judged cases disagree; confirmed when none
disagrees and the minimum is judged; inconclusive otherwise (one disagreeing case is reported).

| Rule | Judged case | Agrees when | Minimum judged |
| --- | --- | --- | --- |
| `quest_alias_location_ref_v1` | quest running, a reference alias answer; for a start, the quest not running before and Start true | the held reference is the predicted one (none disagrees) | 20 |
| `quest_alias_location_ref_distinct_v1` | as above, new references only | as above | 4 |
| `quest_alias_location_ref_shared_v1` | every alias of its group judged | each alias holds its predicted reference (the group's set of references reported apart) | 12 aliases in 4 groups |
| `quest_alias_location_ref_placed_v1` | as for the one-row rule | as above | 10 |
| `quest_alias_unique_actor_ref_v1` | as for the one-row rule | as above | 20 |
| `quest_alias_forced_reference_v1` | running: as above; the stopped aliases when their quest reads not running | the forced reference; none for a quest not running | 10 of running quests |
| `quest_alias_created_reference_v1` | the quest running at both reads | a reference held, load-order byte 0xFF, base the created object, the same reference at the end | 6 |
| `quest_alias_external_live_v1` | the borrower's quest running, both answers reference aliases | the same reference (or both none) | 8, of which 3 with a reference held by the named alias |
| `quest_collection_alias_location_refs_v1` | quest running, a collection answer | the members, in order, are the predicted ones (here none) | 8 |
| `cond_fn_426_voice_type_v1` | quest running, an actor held whose base is in the input's accepted or refused set (bases with a voice type of their own, no template for traits) | the base is in the accepted set | 2 |

Out of scope, stated so: what a forced alias holds after ForceRefTo or Clear; whether a created reference carries
its scripts, its level or dies; several or no placed actor of a unique base, and several or no row of the one-row
reading (the engine leaves them undetermined); the alias flags and other conditions of the location readings; the
order of members in collections that hold several (none is predicted here).

## Control (reported, not judged)

CF9 left `quest_alias_location_ref_v1` open on one alias that read empty. Its fill block is a collection alias's,
which AliasRef answers `-1`. Read again: AliasRef (expected `-1`) and AliasCollection (expected one member, the
reference of its one row).

## Dropped (no case the existing tools can judge)

- `quest_alias_match_conditions_v1`: the condition-only aliases of quests that start with the game carry the loaded
  area or closest flags, functions the engine does not evaluate, or whole-set functions; AL1 found the clean one-match
  cases in quests that start only from a story event or in a quest that reverts the game.
- `cond_fn_561_ref_type_v1`: every alias that carries it is in a quest that starts from a story event or runs scripts;
  none starts safely, and the console's closed list has no read of it.

## Time

300 probe calls in 54 batches; the waits 16 minutes; expected 1660 seconds = waits + 8 s per
batch + 300 s for the launch, 28 minutes; budget 32 minutes; timeout 2160 seconds.
