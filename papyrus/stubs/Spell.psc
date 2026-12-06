; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; For EF1 (docs/ef1.md). https://falloutck.uesp.net/wiki/Spell_Script (copy 2025-01-21): spells are forms.
ScriptName Spell extends Form Native

; https://falloutck.uesp.net/wiki/Cast_-_Spell (copy 2024-12-29): "Casts this spell from the specified object
; reference, optionally toward a target object reference." (no default written here, the probe passes both)
Function Cast(ObjectReference akSource, ObjectReference akTarget) native
