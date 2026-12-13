; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://www.creationkit.com/fallout4/index.php?title=ReferenceAlias_Script (the Fallout 4 wiki's older address;
; copy 2022-06-17; the newer address has no copy). For AL1 (docs/al1.md).
ScriptName ReferenceAlias extends Alias Native

; GetReference, a member function on ReferenceAlias_Script: "Attempts to retrieve the ObjectReference that this alias
; is pointing at"
ObjectReference Function GetReference() native
; For the test profile (docs/tp.md): OnActivate, which the alias receives for the reference it points at; written from
; memory of the same listing (not fetched again for this change)
Event OnActivate(ObjectReference akActionRef) native
