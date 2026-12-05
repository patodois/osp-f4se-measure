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
; https://falloutck.uesp.net/wiki/GetValuePercentage_-_ObjectReference (page copy 2024-12-30): from 0 to 1
float Function GetValuePercentage(ActorValue akAV) native
; The following are listed on ObjectReference_Script (copy 2024-12-28), one line each there:
; GetBaseValue: "Gets the base value of the specified actor value"
float Function GetBaseValue(ActorValue akAV) native
; SetValue: "Sets the specified actor value"
Function SetValue(ActorValue akAV, float afValue) native
; ModValue: "Modifies the specified actor value"
Function ModValue(ActorValue akAV, float afAmount) native
; DamageValue: "Damages the given actor value"
Function DamageValue(ActorValue akAV, float afDamage) native
; RestoreValue: "Restores damage done to the actor value (up to 0 damage)"
Function RestoreValue(ActorValue akAV, float afAmount) native
; PlaceAtMe: "Places x copies of the passed in form at this object's current position, returning the last one
; created"; no defaults are written here, the probe passes every argument
ObjectReference Function PlaceAtMe(Form akFormToPlace, int aiCount, bool abForcePersist, bool abInitiallyDisabled, bool abDeleteWhenAble) native
; https://falloutck.uesp.net/wiki/Delete_-_ObjectReference (page copy 2024-12-14): "native"; only references created
; in game can actually be deleted
Function Delete() native
