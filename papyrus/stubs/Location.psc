; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; For C1 (docs/c1.md). The type is named in the parameter lists of ObjectReference_Script (IsInLocation(Location akLocation), GetCurrentLocation);
; its own page has no Wayback Machine copy (checked 2026-12-05), so it is declared as a form, as Form_Script
; (copy 2025-08-31) says of every form: "Native base script for every form in the game". No member is called.
ScriptName Location extends Form Native
