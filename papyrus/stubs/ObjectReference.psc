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
; The following are listed on ObjectReference_Script (copy 2024-12-28); names and parameters from there, notes ours:
; GetBaseValue: reads an actor value's base
float Function GetBaseValue(ActorValue akAV) native
; SetValue: sets an actor value (changes the game)
Function SetValue(ActorValue akAV, float afValue) native
; ModValue: adds to an actor value (changes the game)
Function ModValue(ActorValue akAV, float afAmount) native
; DamageValue: damages an actor value (changes the game)
Function DamageValue(ActorValue akAV, float afDamage) native
; RestoreValue: takes back damage on an actor value, not past none (changes the game)
Function RestoreValue(ActorValue akAV, float afAmount) native
; PlaceAtMe: places copies of a form where this reference stands and gives back the last one; no defaults are written
; here, the probe passes every argument
ObjectReference Function PlaceAtMe(Form akFormToPlace, int aiCount, bool abForcePersist, bool abInitiallyDisabled, bool abDeleteWhenAble) native
; https://falloutck.uesp.net/wiki/Delete_-_ObjectReference (page copy 2024-12-14): a native; we delete only references
; the run placed, the only ones the page says it removes
Function Delete() native
; For IT1 (docs/it1.md). Listed on ObjectReference_Script (copy 2024-12-28); names and parameters from there, notes ours:
; GetItemCount: reads how many of an item the reference holds
int Function GetItemCount(Form akItem) native
; GetInventoryValue: reads the summed value of what the reference holds
int Function GetInventoryValue() native
; GetContainer: reads which container holds this reference (None: none)
ObjectReference Function GetContainer() native
; RemoveAllItems: empties the reference, optionally into another (changes the game)
Function RemoveAllItems(ObjectReference akTransferTo, bool abKeepOwnership) native
; DropObject: drops an item the reference holds (changes the game); the listing gives no return value
Function DropObject(Form akObject, int aiCount) native
; Drop: drops this reference out of its container (changes the game)
Function Drop(bool abSilent) native
; https://falloutck.uesp.net/wiki/AddItem_-_ObjectReference (page copy 2024-12-29): a base object adds a newly
; created item; a reference is moved from its place or container (aiCount must then be 1); no defaults written here
Function AddItem(Form akItemToAdd, int aiCount, bool abSilent) native
; https://falloutck.uesp.net/wiki/RemoveItem_-_ObjectReference (page copy 2024-10-01): removes at most aiCount of a base
; object; akOtherContainer receives what is removed; no defaults written here
Function RemoveItem(Form akItemToRemove, int aiCount, bool abSilent, ObjectReference akOtherContainer) native
; Listed among the "F4SE Member Functions" on ObjectReference_Script (copy 2024-12-28): the script extender's own
; additions to this script, which the probe's runs load (docs/harness.md); the extender's script files are not opened.
; GetInventoryItems: lists the forms the reference holds
Form[] Function GetInventoryItems() native
; GetInventoryWeight: reads the weight the reference carries
float Function GetInventoryWeight() native
; For C1 (docs/c1.md). Listed on ObjectReference_Script (copy 2024-12-28); names and parameters from there, notes ours:
; GetCurrentLocation: reads the location the reference is in
Location Function GetCurrentLocation() native
; GetParentCell: reads the cell the reference is in
Cell Function GetParentCell() native
; HasKeyword: whether the reference carries a keyword
bool Function HasKeyword(Keyword akKeyword) native
; IsInLocation: whether the reference is in a location or one inside it
bool Function IsInLocation(Location akLocation) native
; FindAllReferencesWithKeyword: lists the loaded references near this one that carry a keyword (or all of a list)
ObjectReference[] Function FindAllReferencesWithKeyword(Form akKeywordOrList, float afRadius) native
; GetBaseObject: reads the reference's base form
Form Function GetBaseObject() native
; IsDisabled: whether the reference is disabled
bool Function IsDisabled() native
; For AL1 (docs/al1.md), listed on ObjectReference_Script (copy 2024-12-28):
; Is3DLoaded, a member function: whether the reference's 3D is loaded
bool Function Is3DLoaded() native
; For DM1 (docs/dm1.md). Listed on ObjectReference_Script (copy 2024-12-28); names and parameters from there, notes ours:
; MoveTo: moves the reference onto another, with an offset and optionally its rotation (changes the game); no
; defaults written here, the probe passes every argument
Function MoveTo(ObjectReference akTarget, float afXOffset, float afYOffset, float afZOffset, bool abMatchRotation) native
; Disable: disables the reference (changes the game)
Function Disable(bool abFadeOut) native
; For DM1 version 2. Listed on ObjectReference_Script (copy 2024-12-28): GetDistance: reads the distance from this
; reference to another
float Function GetDistance(ObjectReference akOther) native
; For the test profile (docs/tp.md), written from memory of ObjectReference_Script (not fetched again for this change):
; Activate, a member function: activates this reference as if another reference did; the result says whether it was
; activated (changes the game)
bool Function Activate(ObjectReference akActivator, bool abDefaultProcessingOnly) native
; OnActivate, an event: sent when this reference is activated
Event OnActivate(ObjectReference akActionRef) native
; For the walk gym (docs/tp5-protocol.md), written from memory of ObjectReference_Script (not fetched for this change):
; Enable: enables this object (abFadeIn: fade it in) (changes the game)
Function Enable(bool abFadeIn) native
; For the probe's revision 3 (docs/probe-reads.md). Names and parameters from ObjectReference_Script (copy 2024-12-28;
; it writes no native flag or defaults, the probe passes every argument); the notes are ours:
; IsLocked: whether the reference's lock is locked
bool Function IsLocked() native
; GetLockLevel: reads the reference's lock level
int Function GetLockLevel() native
; GetOpenState: reads the reference's open state as a number
int Function GetOpenState() native
; GetScale: reads the reference's scale
float Function GetScale() native
; Lock: locks or unlocks the reference (changes the game)
Function Lock(bool abLock, bool abAsOwner) native
; SetPosition: puts the reference at a position (changes the game)
Function SetPosition(float afX, float afY, float afZ) native
; OnLockStateChanged, an event: sent when the reference's lock changes state. Our second script
; receives it as a remote event (ScriptObject.RegisterForRemoteEvent).
Event OnLockStateChanged() native
; For the probe's revision 4 (docs/probe-reads.md). Names and parameters from ObjectReference_Script (copy 2024-12-28;
; it writes no native flag or defaults, the probe passes every argument); the notes are ours:
; IsActivationBlocked: whether the reference's activation is blocked
bool Function IsActivationBlocked() native
; BlockActivation: blocks or unblocks the reference's activation (changes the game)
Function BlockActivation(bool abBlocked, bool abHideActivateText) native
; IsFurnitureInUse: whether the furniture reference is in use (abIgnoreReserved: reservations not counted)
bool Function IsFurnitureInUse(bool abIgnoreReserved) native
; RemoveKeyword: removes a keyword from the reference at run time (changes the game)
Function RemoveKeyword(Keyword akKeyword) native
