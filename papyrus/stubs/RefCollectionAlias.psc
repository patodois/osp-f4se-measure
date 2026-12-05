; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/RefCollectionAlias_Script (copy 2025-01-26). For AL1 (docs/al1.md).
ScriptName RefCollectionAlias extends Alias Native

; https://falloutck.uesp.net/wiki/GetCount_-_RefCollectionAlias (copy 2025-01-21): "Gets the number of refs in the
; collection"
int Function GetCount() native
; https://falloutck.uesp.net/wiki/GetAt_-_RefCollectionAlias (copy 2024-12-29): "Gets the ref at the given index in
; this collection"
ObjectReference Function GetAt(int aiIndex) native
