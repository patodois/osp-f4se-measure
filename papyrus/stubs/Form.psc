; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Form_Script (copy 2025-08-31)
ScriptName Form extends ScriptObject Native

; For IT1 (docs/it1.md), listed on Form_Script (copy 2025-08-31):
; GetFormID, a member function: "Returns this form's form ID"
int Function GetFormID() native
; GetWeight, among the "F4SE Member Functions" (the script extender's addition; its script files are not opened):
; "Returns this form's weight as a float"
float Function GetWeight() native
; For C1 (docs/c1.md), listed on Form_Script (copy 2025-08-31):
; HasKeyword, a member function: "Returns if this form has the specified Keyword attached"
bool Function HasKeyword(Keyword akKeyword) native
; For AL1 (docs/al1.md), listed on Form_Script (copy 2024-12-29):
; GetGoldValue, a member function: "Returns this form's value in gold"
int Function GetGoldValue() native
