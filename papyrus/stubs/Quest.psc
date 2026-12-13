; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Quest_Script (copy 2025-02-10)
ScriptName Quest extends Form Native

; https://falloutck.uesp.net/wiki/GetStage_-_Quest (listed on Quest_Script, copy 2025-02-10)
int Function GetStage() native
; https://falloutck.uesp.net/wiki/GetStageDone_-_Quest (listed on Quest_Script, copy 2025-02-10)
bool Function GetStageDone(int aiStage) native
; https://falloutck.uesp.net/wiki/IsRunning_-_Quest (listed on Quest_Script, copy 2025-02-10)
bool Function IsRunning() native
; https://falloutck.uesp.net/wiki/IsCompleted_-_Quest (listed on Quest_Script, copy 2025-02-10)
bool Function IsCompleted() native
; https://falloutck.uesp.net/wiki/IsObjectiveDisplayed_-_Quest (listed on Quest_Script, copy 2025-02-10)
bool Function IsObjectiveDisplayed(int aiObjective) native
; https://falloutck.uesp.net/wiki/IsObjectiveCompleted_-_Quest (listed on Quest_Script, copy 2025-02-10)
bool Function IsObjectiveCompleted(int aiObjective) native
; For AL1 (docs/al1.md), listed on https://falloutck.uesp.net/wiki/Quest_Script (copy 2024-12-18):
; GetAlias, a member function: "Obtains the Alias attached to this quest associated with the specified ID"
Alias Function GetAlias(int aiAliasID) native
; Start, a member function: "Starts this quest" (changes the game)
bool Function Start() native
; Stop, a member function: "Stops the quest" (changes the game)
Function Stop() native
; For the test profile (docs/test-profile.md, docs/tp.md): the stage setter, the reset and the two quest events our
; test scripts receive. Written from memory of the same public listing (Quest_Script, copy 2025-02-10, not fetched
; again for this change); the game's own log names a wrong signature at load, which the cell check reads.
; SetStage, a member function: "Sets the stage of this quest"; the result says whether the stage was set (changes the game)
bool Function SetStage(int aiStage) native
; Reset, a member function: "Resets this quest" to its state before it ran (changes the game)
Function Reset() native
; OnQuestInit, an event: sent when the quest starts, after its startup stages
Event OnQuestInit() native
; OnStageSet, an event: sent when a stage of the quest is set; the stage and the log entry index
Event OnStageSet(int auiStageID, int auiItemID) native
; For TP2 (docs/tp2-protocol.md): the objective setters and the failed state, written from memory of the same public
; listing (Quest_Script, not fetched for this change). A wrong signature makes the call fail at run time; the
; probe's line is then missing and the group is inconclusive.
; SetObjectiveDisplayed: shows or hides an objective (abForce: show it again when already shown) (changes the game)
Function SetObjectiveDisplayed(int aiObjective, bool abDisplayed, bool abForce) native
; SetObjectiveCompleted: marks an objective completed or not (changes the game)
Function SetObjectiveCompleted(int aiObjective, bool abCompleted) native
; SetObjectiveFailed: marks an objective failed or not (changes the game)
Function SetObjectiveFailed(int aiObjective, bool abFailed) native
; IsObjectiveFailed: whether an objective is failed
bool Function IsObjectiveFailed(int aiObjective) native
