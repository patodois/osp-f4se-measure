# TP: the test profile on the quest lab

The first sessions of the test profile ([test-profile.md](test-profile.md)) on our quest lab test plugin. The design
is `tools/tp_design.py`, the analysis `tools/analyze_tp.py`, the protocol [tp1-protocol.md](tp1-protocol.md)
(its SHA-256, the plugin's, its case file's and the writer's commit pinned in the design and checked before launch).

Both parts open the user log, attach the hit counter to the player and arm it (`player.aps osp_hits`, `HitsArm`),
move the player to our cell (`coc`), take a light snapshot, run the cell check and stop on a definite mismatch
(the gate). Then:

- **TP0** (the smoke cell): the player activates each activator reference (the activator has no model) by the
  probe's `ActivateRef`; the script on it logs what it sees. Nothing else changes.
- **TP1** (a first measurement): groups G1 to G8 of the protocol, each round alone in its batch.
- **TP2** (part 2, [tp2-protocol.md](tp2-protocol.md), pinned separately): groups G9 to G13: a reference's own
  script entry against its base's, the alias quest (forced references, alias properties, the alias's OnActivate),
  objectives, condition functions 56, 72 and 47 with their run-on subjects, and tp-1's log entry reading as a
  hypothesis at new stages. The probe gained `Objective` and `SetCount`; SetCount is refused on any holder or item
  but the two the case's own fn 47 condition names.
- **TP3** (part 3, [tp3-preregistration.md](tp3-preregistration.md), pinned separately, the quest lab version 4
  only): G1 to G14 in one launch under one pre-registration, each registry rule's engine reading against the
  reading earlier runs observed (named candidates: G1's `every_before`, G11's `hide_clears_completed`), with the
  outcome per rule (`agrees`, `departs`, `inconclusive`) and its route in the game as installed. At best observed;
  no registry status moves from it.
  Ran clean on Linux under Proton, 2026-12-14 ([TP3](../results/tp3-linux-proton-test-profile-2026-12-14.json), run at
  8621cb3; a recount on a copy of the run gave its analysis byte for byte): 405 of 405 calls, the room check passed.
  18 rules agree with the engine; 6 depart as predicted: the log entry reading `every_before` (two rules), the
  fragment instance `not_kept`, the stage event `before_fragment`, a reference's own script entry
  `reference_replaces`, and `hide_clears_completed` for objectives. Each departure goes to the game as installed on
  Windows before any engine change.

Our scripts (`papyrus/test/`, MIT, our own) are the ones the plugin's `.scripts.json` names, plus the log helper
`osp_tplog`. Every line is `osp ev KIND ...` in the run's user log through the hit counter's log name
(`osp_hits.LogName`), or in the game's script log (`papyrus.log`) before the counter is armed. Compile them with
the probe and the hit counter, from `papyrus\` as the working folder:

```bat
Caprica.exe -g fallout4 --ignorecwd -i "stubs;.;test" -o ..\build\probe osp_probe.psc
Caprica.exe -g fallout4 --ignorecwd -i "stubs;.;test" -o ..\build\probe osp_hits.psc
Caprica.exe -g fallout4 --ignorecwd -i "stubs;.;test" -o ..\build\probe test\osp_tplog.psc
```

(and each other `test\*.psc`). Caprica writes a source's subfolder into the output path, so the test scripts land
in `build\probe\test\`, where the harness looks for them; the script names inside stay plain (`osp_tplog`). The stubs gained Quest's SetStage, Reset, OnQuestInit and OnStageSet,
ObjectReference's Activate and OnActivate, ReferenceAlias's OnActivate, ScriptObject's OnInit, Debug.Trace and an
Activator type, each written from memory of the public wiki page it names.

The probe's new functions (all on our plugin's records): `FormKind`, `StageSet`, `QuestRound`, `QuestReset`,
`QuestStop`, `ActivateRef`. The closed console list gained `startquest`, `stopquest` and `resetquest` of an editor ID
that begins with `osp`.

Expected minutes from `tp_design.describe`: TP0 about 4 after the load, TP1 about 21, TP2 about 11 (PK1's 8 s a
batch included).

## Runs

- **tp-1** (design version 1): TP0 and TP1 ran clean (install restored, plugin at its index, both activations
  answered), and both stayed `void`: the analysis read the cell check as incomplete. The first height read's tag
  came back in upper case (the script engine shares one copy of each string whatever its case) and version 1 matched
  tags in lower case only. Read again with that fixed, the check still fails on the player's height (82.1 and 30.5
  units between reads 2 s apart, x and y unchanged), so the runs stay `void` by version 1's rule.
- **tp-2** (design version 2): the same parts after [the protocol's revision 2](tp1-protocol.md): log lines read
  case-insensitively, and the height reported instead of gated. Both runs clean, cell check passed, every call
  answered ([TP0](../results/tp0-test-profile-2026-12-13.json), [TP1](../results/tp1-test-profile-2026-12-13.json)).
  G5 and G8 carry one verdict per function or reading, not one for the group (the harness's summary line of design
  version 2 printed `None` for them; the analysis now prints each). G1 fits no candidate, as in tp-1: TP2's G13
  tests the reading its data suggests.
- **tp-3** (TP2, part 2 only): after tp-2, on the same plugin bytes. Clean run, room check passed, 88 of 88 calls
  ([TP2](../results/tp2-test-profile-2026-12-13.json)). G13 observed `every_before` (10 of 10 rounds), which accounts
  for G1's pattern in tp-1 and tp-2. G11's objectives are inconclusive: the first three actions read as set, but the
  last (objective 10 hidden after it was completed) read it neither shown nor completed, where `as_set` predicted
  completed kept; the probe's calls all linked and acted, so the stubs' signatures are not the cause. A candidate
  "hiding clears completed" needs its own pre-registered rounds.
- **tp-4** (the quest lab version 2, [tp4-protocol.md](tp4-protocol.md)): the floor replaced by a grid of a solid
  tile; part 0 with the cell check's revision 3 (every reference of the case, the height gated again), and part 2
  for what tp-3 left open (G14: an objective hidden after it was completed, at new points).
- **tp-5** (the walk gym, [tp5-protocol.md](tp5-protocol.md), part W): a second test plugin of ours, alone in its run.
  The cell check, then where the player comes to rest when placed by the console over steps, ramps, slabs, dips,
  a curb, beside a wall, over the door's line and over the boxes (one written disabled, one disabled and enabled
  again at run time), against our walk model's predictions; no movement key. First measurements only.
  Ran clean ([TPW](../results/tpw-test-profile-2026-12-13.json)): the player at rest at the entry point, 76 of 76
  placements settled; ramps hold up to 45 degrees, the capsule's radius in (4, 12], boxes collide only while enabled.
- **tp-7** (the talk stage, [tp7-protocol.md](tp7-protocol.md), part T): a third test plugin of ours, alone in its
  run. A smoke: the actor of ours there and loaded, its hello, the scene that begins with its quest, the timers
  scene, and the greeting picked between quests of priorities 90 and 10, driven by the probe and console
  placements only; the choice scene waits for a menu-input step the harness does not have.
- **tp-4b** (the quest lab version 2, [tp4-protocol.md](tp4-protocol.md), revision 4): tp-4 stopped at its cell
  check, the player below the floor and moving as in every earlier run; the player's position reported, not gated,
  with two settle traces at the entry point.
  Ran clean ([TP0](../results/tp0-test-profile-2026-12-13-lab2.json),
  [TP2](../results/tp2-test-profile-2026-12-13-lab2.json)): 70 and 114 calls answered, the room check passed, both
  activations 1. Every TP2 verdict repeats tp-3's, G11's objectives inconclusive on the same reads; G14 observed
  `hide_clears_completed`. The traces show the player put back on the entry point (an exact 0.0) and sinking to
  between -69 and -125 again within a second, never at rest.
- **tp-8** (the cell check plugin, [tp8-protocol.md](tp8-protocol.md), part C): a diagnosis. Four cells with the same
  floor and entry point, differing in their data flags and water height, each entered and read in report mode, with
  traces of the player's height, swim state, cell and the floor's 3D; the water height as the cause is supported or
  refuted by a rule fixed before the run.
  Ran clean ([TPC](../results/tpc-test-profile-2026-12-13.json)): no room rests, the floor's 3D loaded, the rooms
  interior and attached; the water height refuted; the swim native does not exist in the script engine.
- **tp-9** (the cell check plugin version 2, [tp9-protocol.md](tp9-protocol.md), part C): tp-8 refuted the water
  height and found the floor's 3D loaded; four cells with the walk gym's cell record, varying the floor's extent, the
  entry point and the entry marker's place in the order; the cause read from which cells do not rest.
  Ran clean ([TPC](../results/tpc-test-profile-2026-12-13-v2.json)): no cell rests, F included (no rest on its
  second visit; its first is void, the count of its 81 floor references' 3D taking 21 s, so the last samples came
  after the next cell's load). Inconclusive by the rule fixed before the run; read without that visit, every cell
  fails, the pattern of `other_geometry` (exploratory). The gym's room record and floor do not hold the player here,
  while the walk gym's plugin does.
- **tp-10** (the quest lab version 4, [tp10-protocol.md](tp10-protocol.md)): version 3's records in the walk gym's
  room, where tp-5 read the player at rest; parts 0 and 2 with the player's position and height gated again (revision
  5), G13 at a second stage reading its own quest's stage ([== 50, < 50, none]) and G14 again.
  Ran clean ([TP0](../results/tp0-test-profile-2026-12-13-lab4.json),
  [TP2](../results/tp2-test-profile-2026-12-13-lab4.json)): the player rests in this room (z 0.000008, every trace
  sample), the gate passed; every TP2 verdict as tp-3's and tp-4b's, G13 `every_before` in 12 of 12 rounds with the
  new stage, G14 `hide_clears_completed`; G11's objectives still inconclusive on the same reads.
- **tp-11** (the bisection, [tp11-protocol.md](tp11-protocol.md), part B): six single-room test plugins loaded
  together, from the walk gym (the control, entered first and last) one change at a time to tp-9's room F; the first
  row that does not hold names the change, by a rule fixed before the run. No diagnostic script of ours and no 3D
  count; the player's room read by the probe before and after the trace.
  Ran clean ([TPB](../results/tpb-test-profile-2026-12-13.json)): the walk gym holds on both visits, so the run is not
  the cause; the editor IDs and an extra record hold; removing the gym's 25 references that are neither floor nor
  entry makes the room fail (z about -63), and the later rows fail too. Observed: `extra_references`.
- **tp-12** (the split, [tp12-protocol.md](tp12-protocol.md), part S): which of the walk gym's 25 references that are
  neither floor nor entry let its floor hold: seven single-room plugins, each tp-11's failing room plus one group (or a
  minimal room with one high tile), the walk gym visited last as the control; the reading from which groups hold,
  the builder's prediction (`geometry_height`) fixed before the run.
