# CF20 pre-registration (design version 3: part K)

Fixed before any run, with the design (`tools/cf20_design.py`, design version 3, design digest `69b4185bd406e1e469b49f834ceebf879e9ec1c62530de96fd794fb5b46e8dae`), the analysis
(`tools/analyze_cf20.py`) and the private input (`build/experiments/cf20.json`, SHA-256 `1b91a5f06dd35bbf75ab180c979595559e3ef16c4284f161b522be3eac17aba5`).
Original code is MIT OR Apache-2.0. Part K judges no rule of the engine: it checks the probe's revision 3
(`docs/probe-reads.md`) against known cases before any rule depends on it. One run from the level-1 test save, never
saved; first on Linux under Proton, then on native Windows. The probe and our second script are compiled from the
commit that holds this file and pinned by their SHA-256 in each run's sheet.

## The points

Chosen by our own reader of the first master. The interior cell holds no placed actor; its four references have no
script, no enable parent, no link and no scale, and no earlier input named them: a locked container (a lock record of
level 0), an unlocked container (no lock record), a movable item and a static at another rotation (30 to 150 degrees
apart about the vertical, at most 1,024 units apart). The two magic effects are the player rows of an earlier
exploration's effect part (named before: the known case here is the console's own read of the same effect in the same
run, not a rule). Two quests that start with the game and have an attached script, three weathers and one item, none
named before. The input's two falls (128 and 32 units) are no longer used.

## Checks

Each check is `pass`, `fail` (answered, not as below) or `unread` (no answer).

| Check | Pass when |
| --- | --- |
| `haseffect:ROLE` | the player's HasEffect (actor 20) equals the console's `player.hasmagiceffect` of the same effect read through the scratch global; `unread` when the console's read left the sentinel |
| `haseffect:not_effect` | `haseffect none` for a form that is not a magic effect |
| `sstate:ROLE` | the attached script found (its state reported); `sstate:no_script`: not found |
| `set_getiscurrentweather` | every global answered 0 or 1, at most one of them 1 |
| `removeitem` | the item's count is the start's plus 3 after the add, plus 1 after removing 2, the start's after removing 1 |
| `angle:player:AT` | answered for the player |
| `angle:target:AT` | the static's position within 1 unit and angles within 0.5 degree of its record |
| `angle:moved:cell` | answered for the movable reference (its record agreement reported: it may settle after the load) |
| `lockstate:ROLE` | answered for the container (what it says against the lock record is reported: that is the lock rules' question) |
| `lockwatch:ROLE` | registered |
| `lockset:ROLE:LOCK` | IsLocked right after equals the lock asked |
| `moveref:0` | the movable reference's position within 2 units of the static's right after (its angles reported: the move rule's question) |
| `moveref:1` | position as above and its angles within 0.5 degree of the static's right after |

`revision_3` is `pass` when every check passes, `fail` when any fails, `unread` otherwise. A `fail` or `unread`
check keeps its call out of every later design until its cause is found and the check passes in a new run. Reported,
never checked: the lock events our second script writes (whether a script's Lock raises one is a rule's question), the
movable reference's pose one second after each move.

## Versions 1 and 2, and version 3

Version 1 (design digest `461fd7bb594cccb824830912128224bcbbbc3db21697c0a545917e0b5b7a223d`, the same input) ran part
K once on Linux under Proton: all 37 calls answered and every check passed but the two falls (`fall:ROLE`: a rise of at
least half the raise, a landing within 16 units). Fall's first sample came 0.53 s after the raise, about 0.1 s between
samples whatever was asked, every sample within 0.12 units of where the player stood. The probe's Fall then read a
sample at once after the raise; version 2 (design digest
`2dca1d3963604bafd78f2f63e58f1d8f15f08f2a2ec52aeb146f32c3b6c622d3`) ran part F, Fall alone at 512 and 256 units, once
on Linux: that sample already equalled the height before the raise and every later one too. Fall was removed from the
probe (`docs/probe-reads.md`), and `walk_gravity_v1` stays parked. Version 3 is version 1's part K without the falls;
every other read, change and check is version 1's.

Expected time on Windows: one launch of about 15 minutes (35 probe calls, 33 console batches at 8 s, 5
minutes of waits, the 300 s launch).
