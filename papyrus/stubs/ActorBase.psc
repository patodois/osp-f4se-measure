; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/ActorBase_Script (copy 2024-12-29), for C1 (docs/c1.md)
ScriptName ActorBase extends Form Native

; https://falloutck.uesp.net/wiki/GetSex_-_ActorBase (page copy 2024-10-06): -1 none, 0 male, 1 female
int Function GetSex() native
