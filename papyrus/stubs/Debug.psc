; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Debug_Script (copy 2024-12-08): a collection of global debug functions; the game writes a user log only
; while [Papyrus] bEnableLogging is on (https://falloutck.uesp.net/wiki/INI_Settings_(Papyrus), copy 2024-12-07).
ScriptName Debug Native

; https://falloutck.uesp.net/wiki/OpenUserLog_-_Debug (listed on Debug_Script, copy 2024-12-08): fails if the log is already open
bool Function OpenUserLog(string asLogName) native global debugOnly
; https://falloutck.uesp.net/wiki/TraceUser_-_Debug (listed on Debug_Script, copy 2024-12-08)
bool Function TraceUser(string asUserLog, string asTextToPrint, int aiSeverity) native global debugOnly
; For the test profile (docs/tp.md): Trace, listed on Debug_Script (copy 2024-12-08, not fetched again for this
; change): writes to the game's own script log; our test scripts use it before the run's user log is known
Function Trace(string asTextToPrint, int aiSeverity) native global debugOnly
