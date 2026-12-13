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
; For IT1 (docs/it1.md). Listed on ObjectReference_Script (copy 2024-12-28), one line each there:
; GetItemCount: "Returns how many of the specified item is in this object's inventory"
int Function GetItemCount(Form akItem) native
; GetInventoryValue: "Gets the value of all items in this object's inventory"
int Function GetInventoryValue() native
; GetContainer: "Obtains the container this reference is in, if any"
ObjectReference Function GetContainer() native
; RemoveAllItems: "Removes all items from this container, optionall[y] transferring them to another one"
Function RemoveAllItems(ObjectReference akTransferTo, bool abKeepOwnership) native
; DropObject: "Drops the specified object from this object's inventory"; the listing gives no return value
Function DropObject(Form akObject, int aiCount) native
; Drop: "Drops this object from the container that it is in"
Function Drop(bool abSilent) native
; https://falloutck.uesp.net/wiki/AddItem_-_ObjectReference (page copy 2024-12-29): a base object adds a newly
; created item; a reference is moved from its place or container (aiCount must then be 1); no defaults written here
Function AddItem(Form akItemToAdd, int aiCount, bool abSilent) native
; https://falloutck.uesp.net/wiki/RemoveItem_-_ObjectReference (page copy 2024-10-01): "removes no more than aiCount"
; of a base object; akOtherContainer receives what is removed; no defaults written here
Function RemoveItem(Form akItemToRemove, int aiCount, bool abSilent, ObjectReference akOtherContainer) native
; Listed among the "F4SE Member Functions" on ObjectReference_Script (copy 2024-12-28): the script extender's own
; additions to this script, which the probe's runs load (docs/harness.md); the extender's script files are not opened.
; GetInventoryItems: "Returns all the inventory items for this reference"
Form[] Function GetInventoryItems() native
; GetInventoryWeight: "Returns inventory weight for this reference"
float Function GetInventoryWeight() native
; For C1 (docs/c1.md). Listed on ObjectReference_Script (copy 2024-12-28), one line each there:
; GetCurrentLocation: "Obtains this reference's current location"
Location Function GetCurrentLocation() native
; GetParentCell: "Obtains the cell this object is currently in"
Cell Function GetParentCell() native
; HasKeyword: "Returns if this reference has the specified Keyword in its list of keywords"
bool Function HasKeyword(Keyword akKeyword) native
; IsInLocation: "Returns true if the object is currently in that location or a child of that location"
bool Function IsInLocation(Location akLocation) native
; FindAllReferencesWithKeyword: "Finds all references with the given keyword or matching all keywords in the given
; list in the loaded area within the given radius of the calling ref and returns an array of them"
ObjectReference[] Function FindAllReferencesWithKeyword(Form akKeywordOrList, float afRadius) native
; GetBaseObject: "Obtains this reference's base object."
Form Function GetBaseObject() native
; IsDisabled: "Is this object currently disabled?"
bool Function IsDisabled() native
; For AL1 (docs/al1.md), listed on ObjectReference_Script (copy 2024-12-28):
; Is3DLoaded, a member function: "Checks to see if this reference's 3D data is currently loaded or not"
bool Function Is3DLoaded() native
; For DM1 (docs/dm1.md). Listed on ObjectReference_Script (copy 2024-12-28), one line each there:
; MoveTo: "Moves this object to the same location as the passed-in reference, offset by the specified amount"; no
; defaults written here, the probe passes every argument
Function MoveTo(ObjectReference akTarget, float afXOffset, float afYOffset, float afZOffset, bool abMatchRotation) native
; Disable: "Disables this object"
Function Disable(bool abFadeOut) native
; For DM1 version 2. Listed on ObjectReference_Script (copy 2024-12-28): GetDistance: "Calculates the distance
; between this object and the passed in one."
float Function GetDistance(ObjectReference akOther) native
; For the test profile (docs/tp.md), written from memory of ObjectReference_Script (not fetched again for this change):
; Activate, a member function: "Activates this item with the specified reference as the activator"; the result says
; whether it was activated (changes the game)
bool Function Activate(ObjectReference akActivator, bool abDefaultProcessingOnly) native
; OnActivate, an event: sent when this reference is activated
Event OnActivate(ObjectReference akActionRef) native
; For the walk gym (docs/tp5-protocol.md), written from memory of ObjectReference_Script (not fetched for this change):
; Enable: enables this object (abFadeIn: fade it in) (changes the game)
Function Enable(bool abFadeIn) native
