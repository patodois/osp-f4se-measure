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
