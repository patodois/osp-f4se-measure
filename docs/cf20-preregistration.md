# CF20 pre-registration (design version 2: parts K and F)

Fixed before any run, with the design (`tools/cf20_design.py`, design version 2, design digest `2dca1d3963604bafd78f2f63e58f1d8f15f08f2a2ec52aeb146f32c3b6c622d3`), the analysis
(`tools/analyze_cf20.py`) and the private input (`build/experiments/cf20.json`, SHA-256 `1b91a5f06dd35bbf75ab180c979595559e3ef16c4284f161b522be3eac17aba5`).
Original code is MIT OR Apache-2.0. Parts K and F judge no rule of the engine: it checks the probe's revision 3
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
named before. Falls of 128 units (40 samples 50 ms apart) and 32 units (20 samples).

## Checks

Each check is `pass`, `fail` (answered, not as below) or `unread` (no answer).

| Check | Pass when |
| --- | --- |
| `haseffect:ROLE` | the player's HasEffect (actor 20) equals the console's `player.hasmagiceffect` of the same effect read through the scratch global; `unread` when the console's read left the sentinel |
| `haseffect:not_effect` | `haseffect none` for a form that is not a magic effect |
| `sstate:ROLE` | the attached script found (its state reported); `sstate:no_script`: not found |
| `set_getiscurrentweather` | every global answered 0 or 1, at most one of them 1 |
| `removeitem` | the item's count is the start's plus 3 after the add, plus 1 after removing 2, the start's after removing 1 |
| `fall:ROLE` | its samples in time order after the raise; the highest at least half the raise above where the player stood; never rising by more than 0.5 after it; the last within 16 units of where the player stood |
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
movable reference's pose one second after each move, the falls' heights against time.

## Version 1's run and version 2

Version 1 (design digest `461fd7bb594cccb824830912128224bcbbbc3db21697c0a545917e0b5b7a223d`, the same input) ran part
K once on Linux under Proton: all 37 calls answered and every check passed but the two falls. Fall's first sample came
0.53 s after the raise, about 0.1 s between samples whatever was asked, every sample within 0.12 units of where the
player stood: a fall of 128 units is over in about 0.6 s, so a rise could not be told from none. The probe's Fall now
reads sample 0 at once after the raise and caps the raise at 512 units (`docs/probe-reads.md`). Version 2 keeps part K
(its falls' waits now allow 0.1 s a sample) and adds part F: the player's level and pose, then Fall alone at 512 units
(20 samples) and 256 units (15 samples), 50 ms asked, the player's pose and level again. Part F's checks are the
`fall:ROLE` and `angle:player:AT` rows above; the console's count and weather checks belong to part K only.

Expected time on Windows: part K one launch of about 15 minutes (37 probe calls, 35 console batches at
8 s, 6 minutes of waits, the 300 s launch); part F about 7 minutes.
