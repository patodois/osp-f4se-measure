; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/Game_Script (copy 2025-04-15)
ScriptName Game Native

; https://falloutck.uesp.net/wiki/GetFormFromFile_-_Game (page copy 2024-12-31): "native global"
Form Function GetFormFromFile(int aiFormID, string asFilename) native global
; https://falloutck.uesp.net/wiki/GetPlayer_-_Game (listed on Game_Script, copy 2025-04-15)
Actor Function GetPlayer() native global
; https://falloutck.uesp.net/wiki/GetXPForLevel_-_Game (page copy 2024-10-05): "native global"; the total XP needed to
; obtain the level, not the XP between two levels
int Function GetXPForLevel(int auiLevel) native global
; https://falloutck.uesp.net/wiki/RewardPlayerXP_-_Game (listed among the global functions on Game_Script, copy
; 2024-12-31): "optionally ignoring any XP gain modifiers"; no default is written here, the probe passes both
Function RewardPlayerXP(int auiXPAmount, bool abDirect) native global
; https://falloutck.uesp.net/wiki/FindClosestReferenceOfType_-_Game (listed on Game_Script, copy 2025-04-15): "Finds
; the closest reference of a given base object within a given radius of a location"
ObjectReference Function FindClosestReferenceOfType(Form arBaseObject, float afX, float afY, float afZ, float afRadius) native global
