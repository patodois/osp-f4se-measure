; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/ObjectReference_Script (copy 2024-12-28)
ScriptName ObjectReference extends Form Native

; https://falloutck.uesp.net/wiki/GetPositionX_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetPositionX() native
; https://falloutck.uesp.net/wiki/GetPositionY_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetPositionY() native
; https://falloutck.uesp.net/wiki/GetPositionZ_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetPositionZ() native
; https://falloutck.uesp.net/wiki/GetAngleX_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetAngleX() native
; https://falloutck.uesp.net/wiki/GetAngleY_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetAngleY() native
; https://falloutck.uesp.net/wiki/GetAngleZ_-_ObjectReference (listed on ObjectReference_Script, copy 2024-12-28)
float Function GetAngleZ() native
; https://falloutck.uesp.net/wiki/GetValue_-_ObjectReference (page copy 2024-10-06; also listed on ObjectReference_Script)
float Function GetValue(ActorValue akAV) native
