; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Cell_Script (copy 2024-12-29), for C1 (docs/c1.md)
ScriptName Cell extends Form Native

; For the cell check plugin (docs/tp8-protocol.md), written from memory of Cell_Script (not fetched, unverified;
; each called only by its own script, papyrus/test/osp_cc_inside.psc and osp_cc_attached.psc):
; IsInterior: whether this cell is an interior
bool Function IsInterior() native
; IsAttached: whether this cell is attached (loaded into the world with its 3D)
bool Function IsAttached() native
