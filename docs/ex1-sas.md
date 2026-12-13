# EX1 protocol SAS: the start state read in one launch (part SAS)

Design 17, written before any run of design 17: part EFS takes its expected rows from effects without conditions at either level, in several cells (protocol EFS); the private input changes for it only (SHA-256 `b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb`); this part's reads, rules and decisions are unchanged; design digest `a6bc857928488c1db9944cd165c640ee37ce1b4582a698670c35b7bb4d8aa8e7`.

Design 16, written before any run of design 16: part EFS is added (protocol EFS) and the private input gains its rows (SHA-256 `b5a4b2e8349cd3fc9244c0f8d527d82eee6fed24c43330c36690c9b88b61e342`); this part's reads, rules and decisions are unchanged; design digest `b0c5514a4518885ab88d0a964a9708975c9b56408e736d47823c011c94a6e086`.

Design 15, written before any run of design 15: parts AMD and AMO are added (protocol AM) and the private input gains AM2's input (SHA-256 `039ab4b60aed428e81024e3626105861bfa633a24c2f4401afb53a80540ddb7f`); this part's reads, rules and decisions are unchanged; design digest `0a444d2062c715ed7e7175b8b4f1e42cd17a44c1cbb4b67330716a0b96e11647`.

Design 14, written before any run of design 14: part LVL is added (protocol LVL) and the private input gains its rows (SHA-256 `390d81601c4c27d2776b1053dd16943c32d015999f9848a9a45bb9570596da8e`); this part's reads, rules and decisions are unchanged; design digest `023e151c593f3055692da079d9336bfa03415a1ee1a59a4f883c145b92bc6047`.

Design 13, written before any run of design 13: part INV is added (protocol INV) and the private input gains its rows (SHA-256 `3eac6af38ac3cb17f4f81758d24296c0c64eab37be499658d4b0857d60566dc4`); this part's reads, rules and decisions are unchanged; design digest `7772dc28d118e28946079a6aa1f275666cfb834fa94f4b168ea521a386592dcb`.

Design 12, written before any run of design 12. Design digest `63ab1606dc421394976358020d619c09e5698c8d1dbe27504a11a4a2749ef1a5`; private input SHA-256 `816c09c8fb7f9f228520cfafb932344c9f03bad0aad99b10b64c750c242c395d`. Linux under
Proton only (the coordinator's order of 13/12: no macOS or Windows runs of this part). Outcome at best `observed`,
labelled by platform; no registry status changes from these runs. A rule an outcome supports goes to a Windows
confirmation with its own pre-registration (the new-game start batch of the yield plan).

## Rules

| Rule | Read as |
|---|---|
| `damage_alive_at_start_v1` | at the start of a new game every placed actor whose record lacks header flag 0x200 is alive (IsDead false); one with the flag is left open |
| `world_persistent_refs_drawn_in_square_v1` | a persistent placed reference (not an actor) of the worldspace whose stored position lies in a loaded square is drawn there when active, and an initially disabled one is not |

Routes: `DeadRef` (Actor.IsDead, IsDisabled, Is3DLoaded and the reference's text) and `RefInfo`, read-only probe
functions earlier experiments used (AM1, EX1); the console's load of B1's first cell (B1T's, already on the closed
list; explore-16 loaded it on Linux and read the player in its square). No change to the probe, the plugin or the
command list. The harness gains one check: a plan step that stops the run when the probe wrote no line for the tags
of the first block of reads (`assert_answered`); design 11's `assert_moved` stops it when the player did not move
after the load.

## Actors, chosen before the run

- The first master's persistent placed actors (866): enabled (no initially disabled flag), no enable parent, none
  named by an earlier experiment's input.
- 64 without header flag 0x200, spread evenly in ID order over the 477 that qualify; every one with the flag (19),
  reported and never judged.
- The test save is two minutes into a new game: a script may have killed an actor since. A judged actor read dead is
  counted against the rule (its record is checked before the result is read so).

## References, chosen before the run

- The main worldspace's persistent placed references that are not actors (no actor or leveled actor base), with no
  script, no enable parent and neither far-drawing flag, none named by an earlier input.
- In the window: stored square within 2 of B1's first cell's square on both axes (uGridsToLoad=5 on the exploration
  benches: a 5 x 5 window, N = 2): 32 enabled ones spread in ID order over the 176 there, and every initially disabled
  one (1).
- Outside it: 16 enabled ones 3 or 4 squares away, spread the same way over 840, reported and never judged.

## Procedure

At the save's place, before any console change: one `DeadRef` per selected actor, in blocks of 8. The harness waits
for the first block's lines and stops the run within its first minutes when any is missing. Then the player's health
is raised to 5,000 (DM1's), the console loads B1's first cell, the platform's wait (60 seconds on Linux) and the gate
(design 8), and the player's reference is read; the harness stops the run when the player's read lies within 2,048
units of its read at the start. Then one `RefInfo` per selected reference, the player's reference again and the
player's health.

## Decision rules

- Alive at the start: an actor is judged when its line is answered and it is not read disabled. **supports** when
  every judged actor is read alive and at least 40 were judged; **contradicts** when any judged actor is read dead;
  otherwise open. The flagged actors are reported (count read dead), never judged.
- Persistent references: the window is placed on the player's square as read after the load. An enabled reference
  in the window is judged and agrees when read enabled and 3D loaded; an initially disabled one there agrees when
  read disabled and not 3D loaded. **supports** when every judged one agrees and at least 20 enabled ones were
  judged; **contradicts** when any judged one disagrees; otherwise open. References outside the window are reported
  (count read 3D loaded), never judged: the rule does not say what lies outside it.

## What each outcome means

- **supports** on Linux: `observed` under Proton, to be confirmed on Windows by the new-game start batch.
- **contradicts**: the disagreeing records are read before anything else is said; a contradiction goes to Windows as
  a contradiction to confirm.
- Stays open in any case: actors of the other official plugins, actors not persistent, the initially disabled half of
  the persistent rule (one case in the window), squares outside this window, and how the references look.

Expected time: one launch of about 16 minutes (137 probe calls, 7.8 minutes of waits, 27 console batches, launch and
quit).
