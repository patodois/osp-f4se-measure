# TP on the cell check plugin (session tp-8)

Fixed before the run sheet existed, with the design (`tools/tc_design.py`, digest `0db2ae884452658442acca7babd3fc5c9c43706c6b62845771e426b6082238ef`) and the analysis
(`tools/analyze_tc.py`, called by `tools/analyze_tp.py` for part C). A diagnosis, not a measurement of a rule: why the
player does not rest in our cells. tp-1 to tp-4 read the player below the floor's top at every read (between -120 and
-0.6) and moving, on two floor models; tp-4 stopped at its cell check ([tp4-protocol.md](tp4-protocol.md), revision
4). Loaded in the test profile ([test-profile.md](test-profile.md)), alone, from a copy of the level-1 test save,
never saved, on native Windows. First measurement only, labelled `profile: test`.

## The plugin

The cell check plugin (plugin SHA-256 `3252df2801d63a2bab82ddbdd49c8466e1af6e6626035035ee318c9a18be98f8`, case file
SHA-256 `09c7ae2510c9b2ee7cadc61102ba66f93d459b4b825d1ec4fee7f193dff9c7d9`; its generator is not in a repository, so
the writer field carries the first 12 digits of the generator's SHA-256, `fbd6bdd24b56`): 44 records, four interior
cells, each with the same 3 x 3 floor of the solid tile of the base master (tops at z 0) and the same entry point
(0, -160, 0). The cells differ only in their data flags and their water height:

| Cell | Flags | Water height |
|---|---|---|
| A | interior (0x1), as our earlier cells | the float maximum, as our earlier cells |
| B | interior (0x1) | 0.0 |
| D | 0x401, the combination of the base master's holding cells | the float maximum |
| E | interior and has water (0x3) | 0.0 |

The builder's census of the base master: every interior cell a player walks in stores water height 0.0, has-water
flag or not; the float maximum appears only with flags 0x401, in cells without a navigation mesh. Our earlier cells
combine flags 0x1 with the float maximum, which no cell of the base master does.

## Run C (one run, about 11 minutes of steps after the load)

Visits A, B, D, E, then B and A again (a second visit of the two cells the decision rests on, in reverse order). Each
visit:

1. `coc` to the cell, 15 s.
2. The cell check in report mode (nothing gates): the player's position twice, 2 s apart; the cell and its ten
   references with their kinds; each reference's form, base, cell and position (within 0.5).
3. Two traces at the entry point, without a placement: in one batch, the probe's `Settle` (the player's position at
   once, the height after 0.25, 0.5, 1, 1.5, 2, 3 and 4 s of game time, x and y at the end) and four diagnostic reads
   at the same times, each in its own script (`papyrus/test/osp_cc_*.psc`) so that a native the game lacks cannot
   stop the probe or another read from loading:
   - `Where`: the player's height, the form ID of the player's cell, and which of the nine floor references have
     their 3D loaded. Natives the probe already calls, from its sourced stubs.
   - `Swim`: whether the player is swimming. **Unverified**: the native is written from memory.
   - `Inside`: whether the player's cell is an interior. **Unverified**, from memory.
   - `Attached`: whether the player's cell is attached. **Unverified**, from memory.
   A diagnostic read is `void` when the game's script log names its script (a native it lacks is logged there, and
   the call then returns nothing, which would read as 0) or its line is missing.

Not read: the water height the game gives the player's cell and the height of the ground below the player. No
script native for either is known from memory; a guess would be a wrong signature.

## Readings (`tools/analyze_tc.py`)

- A visit is `void` when its cell check finds a mismatch or lacks lines, when the player is not in the cell it was
  sent to at every sample, or when a trace's line is missing. Else it `rests` when all 16 heights of its two traces lie
  within 2.0 of the floor's top (z 0) and each trace's heights within 1.0 of each other (revision 3's numbers), else
  `no_rest`; it `sinks` when any height is more than 20 below the floor's top; it `swims` when more than half of its
  16 swim samples read 1.
- A cell's outcome is its visits' when they agree, `varies` when they do not, `void` when one is.
- Reported for each visit: the stand reads, the heights, the cell's form ID, the floor's 3D mask (all nine loaded at
  every sample or not), interior and attached.

## Decision rule (the water height as the cause)

- `refuted` when B (water height 0.0) does not rest.
- `supported` when A does not rest and B rests, and the swim read, where valid, reads swimming in A and not in B.
- `inconclusive` otherwise: A rests (the fault does not reproduce), A or B void or varying, or the rest outcomes fit
  and the swim read does not.

If refuted, the floor's 3D and the cell's attachment are the next candidates (the builder's second), read here and
reported, not judged.

## Predictions, stated before the run (the builder's, if the water height is the cause)

| Cell | Prediction |
|---|---|
| A | as our earlier cells: no rest, swimming |
| B | rests at z 0, not swimming |
| D | none (the meaning of the flag 0x400 is not read) |
| E | swimming at the surface; heights near A's if A swims |

D's and E's outcomes are reported against these, not judged.
