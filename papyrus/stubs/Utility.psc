; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Utility_Script (copy 2024-12-30): global utility functions. For IT1 (docs/it1.md).
ScriptName Utility Native

; GetCurrentRealTime, among the global functions on Utility_Script: "the number of real-world seconds that have passed
; since the game has launched"
float Function GetCurrentRealTime() native global
; Wait, among the global functions on Utility_Script: "Pauses the script for at least the specified time (latent).
; Does not count time spent in a menu."
Function Wait(float afSeconds) native global
; For AL1 (docs/al1.md), GetCurrentGameTime, among the global functions on Utility_Script (copy 2024-10-01): "Obtains
; the current game time in terms of game days passed"
float Function GetCurrentGameTime() native global
