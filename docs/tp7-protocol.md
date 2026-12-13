# TP on the talk stage (session tp-7)

Fixed before the run sheet existed, with the design (`tools/tt_design.py`, digest
`cd4f9b093253ff3d8e7359bc5f555f405df03e9e841d59cd4ecf4cb42a8947a6`), the analysis (`tools/analyze_tt.py`, called by
`tools/analyze_tp.py` for part T) and our scripts for the plugin (`papyrus/test/osp_ts_*.psc`). The test plugin is our
talk stage (plugin SHA-256 `b9dfb32868d9c3d253721e5a38375ab1b2858c838dab5941e7f4c2ddd51f59f8`, case file SHA-256
`aa0e82a817ddfed05c304166e481353f2bb14f0b2c8e59fbd26403a780255507`, writer commit `0a95653`): one interior cell
floored by the solid tile, one actor of ours (a templated actor base with a voice type of ours; the template's flags
and the voice type are not measured), a quest of priority 90 and one of priority 10, each with a greeting for the
actor whose line sets stages 10 and 20 of its quest, a hello line with a fragment on the priority 90 quest, and a
scene quest with three scenes. Loaded in the test profile ([test-profile.md](test-profile.md)), alone, from a copy
of the level-1 test save, never saved, on native Windows. A smoke: readings, never verdicts, at best `observed`,
labelled `profile: test`.

## Method

No key but the console's. Drives: the probe's `StartQuest`, `StageSet`, `SetGlobal`, `QuestStop` and `ActivateRef`
(the player activates the actor), each after a mark, and console placements of the player on the floor
(`player.setpos` x, y, z 0, and `player.setangle z` toward the actor). Our scripts log every quest fragment, every
info fragment's begin (with the speaker), every scene's begin, end and phase edges, and the actor alias's init and
activation. Each line of ours after a drive's mark belongs to that drive.

## Run T (one run, about 12 minutes of steps after the load)

1. The cell check (revision 3 of [tp4-protocol.md](tp4-protocol.md), on this cell): our plugin last at its index;
   the 54 forms resolve with their kinds as the probe names them (`form` for topics, lines, scenes, the voice type
   and the actor base; `reference` for the actor's reference); the eleven references' form, base, cell and position
   (within 0.5); no quest of ours running; the global at its default; the player at the entry point, resting on the
   floor (each height read within 2.0 of z 0, the two within 1.0). The actor's reference is read apart (step 2), not
   gated: an actor may turn or settle after the load.
2. The actor: `DeadRef` twice, 5 s apart (dead, disabled, 3D loaded, form, base, cell, position).
3. The hello: the priority 90 quest started (its alias holds the actor: `StartQuest`'s alias read and the alias
   script's init); 10 s at the entry point (384 from the actor); then the player 150 in front of the actor, facing
   it, 15 s; the quest's state.
4. The phases scene: the scene quest started (its scene is flagged to begin with the quest); 8 s; the quest's state;
   the gate global set to 1 (the scene's phase 1 completes on it); 20 s; the state (stages 30 and 40 are the scene
   line's stage fields, 50 and 60 a phase's, 70 and 80 the scene's).
5. The timers scene: stage 100 (its fragment starts the scene); 3 s; stage 120 (its two entries are conditioned on
   that scene playing, 1 then 0); 14 s; the player placed 100 from the marker (the last phase completes when the
   player is within 350 of it); 6 s; stage 120 again; the state.
6. The greeting: the priority 10 quest started (both running); the player 150 in front of the actor, facing it;
   the actor activated; 12 s; both quests' state; the priority 90 quest stopped; the actor activated again; 12 s;
   the state. Last, because an activation opens the dialogue, which may wait for input.

## Readings (`tools/analyze_tt.py`)

- The actor: `there_loaded_alive` when both reads give our reference, our base, our cell, loaded, not disabled, not
  dead; else `not_as_written`.
- The alias: whether the started quest's alias holds the actor; the alias script's init lines.
- The hello: `at_entry`, `near` or `none`, by the hello fragment's line with the actor as speaker.
- The phases scene: whether it begins with its quest, whether it waits for the gate, the stage fields run (line,
  phase, scene), whether it ended; the actor speaks when the scene line's stage fields run.
- The timers scene: its start, each phase edge's time from its begin, which stage 120 entry ran each time, whether
  it ended after the move (and not before).
- The greeting: after each activation, whose greeting's stage fields ran (`high`, `low`, `both` or `none`), the
  alias's activation line and the activation's result.

## What the harness lacks (the choice scene and the rest of the cell)

The choice scene and the four choices need menu input: a step that presses one key while no console is open (the
activation key, a choice's key, the key that leaves the dialogue), with a screenshot of the menu before it, inside
the test profile. CF3's key holds are native key presses, but only on CF3's design and never in the test profile;
the harness has no read of the dialogue menu (which slot holds which choice) other than a screenshot. The voice type
and the template's flags have no probe read: whether a line is silent or voiced, and what the template gives the
actor, are left to that later session.
