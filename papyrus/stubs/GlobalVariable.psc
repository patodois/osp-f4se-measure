; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/GlobalVariable_Script (copy 2024-12-30)
ScriptName GlobalVariable extends Form Native

; https://falloutck.uesp.net/wiki/GetValue_-_GlobalVariable (listed on GlobalVariable_Script, copy 2024-12-30)
float Function GetValue() native
; For C1 (docs/c1.md), listed on GlobalVariable_Script (copy 2024-12-30): "Sets this global variable's current value"
Function SetValue(float afNewValue) native
