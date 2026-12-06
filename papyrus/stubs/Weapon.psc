; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Weapon_Script (copy 2024-09-30): weapon base objects. For DM1 (docs/dm1.md).
ScriptName Weapon extends Form Native

; Fire, listed there: "Fires this weapon from the specified source object"
Function Fire(ObjectReference akSource, Ammo akAmmo) native
