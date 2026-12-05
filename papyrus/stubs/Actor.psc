; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Actor_Script (copy 2024-12-29)
ScriptName Actor extends ObjectReference Native

; https://falloutck.uesp.net/wiki/GetLevel_-_Actor (listed on Actor_Script, copy 2024-12-29)
int Function GetLevel() native
; For IT1 (docs/it1.md). Listed on Actor_Script (copy 2024-12-29), one line each there:
; IsEquipped: "Is the specified object equipped on this actor?"
bool Function IsEquipped(Form akItem) native
; EquipItem: "Equips the specified item on this actor" (the third parameter's name as the listing spells it)
Function EquipItem(Form akItem, bool abPreventRemoval, bool abSlient) native
; UnequipItem: "Unequips an item from this actor"
Function UnequipItem(Form akItem, bool abPreventEquip, bool abSilent) native
; IsOverEncumbered: "Is this actor over encumbered?"
bool Function IsOverEncumbered() native
