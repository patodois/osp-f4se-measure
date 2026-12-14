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
; For C1 (docs/c1.md). Listed on Actor_Script (copy 2024-12-29), one line each there:
; GetActorBase: "Gets the ActorBase of the actor"
ActorBase Function GetActorBase() native
; GetFactionRank: "Retrieves this actor's rank in the specified faction"
int Function GetFactionRank(Faction akFaction) native
; SetFactionRank: "Sets this actor's rank in the specified faction, adding it to the faction if necessary"
Function SetFactionRank(Faction akFaction, int aiRank) native
; HasPerk: "Checks to see if this actor has the given Perk"
bool Function HasPerk(Perk akPerk) native
; IsDead: "Obtains whether this actor is dead or not"
bool Function IsDead() native
; IsInFaction: "Returns whether this actor is in the specified faction"
bool Function IsInFaction(Faction akFaction) native
; Kill: "Kills this actor with the specified actor as the guilty party" (the probe passes None)
Function Kill(Actor akKiller) native
; For DM1 (docs/dm1.md). Listed on Actor_Script (copy 2024-12-29), one line each there:
; IsEssential (https://falloutck.uesp.net/wiki/IsEssential_-_Actor, copy 2024-10-06): "Is this actor currently essential?"
bool Function IsEssential() native
; GetKiller (https://falloutck.uesp.net/wiki/GetKiller_-_Actor, copy 2024-10-04): "If this actor isn't dead, returns None"
Actor Function GetKiller() native
; IsBleedingOut: "Is this actor currently bleeding out?"
bool Function IsBleedingOut() native
; StartCombat (https://falloutck.uesp.net/wiki/StartCombat_-_Actor, copy 2024-10-05): "Attempts to get this actor to
; initiate combat with the target"; no default written here, the probe passes both
Function StartCombat(Actor akTarget, bool abPreferredTarget) native
; For DM1 version 2 (docs/dm1.md, after the pilot). Listed on Actor_Script (copy 2024-12-29), one line each there:
; IsInCombat: "Obtains whether this actor is in combat or not."
bool Function IsInCombat() native
; GetCombatTarget: "Obtains this actor's current combat target."
Actor Function GetCombatTarget() native
; GetEquippedWeapon: "Obtains the currently equipped weapon on this actor." (no default written here)
Weapon Function GetEquippedWeapon(int aiEquipIndex) native
; StopCombat: "Removes this actor from combat."
Function StopCombat() native
; https://falloutck.uesp.net/wiki/OnDying_-_Actor (copy 2024-09-27): "Event called when the actor begins dying"
Event OnDying(Actor akKiller) native
; https://falloutck.uesp.net/wiki/OnDeath_-_Actor (copy 2024-03-19): "Event called when the actor finishes dying"
Event OnDeath(Actor akKiller) native
; For EF1 (docs/ef1.md). Listed on Actor_Script (copy 2024-12-29), one line each there; the own page's copy where named:
; AddSpell (https://falloutck.uesp.net/wiki/AddSpell_-_Actor, copy 2024-12-29): "Adds the specified spell to this
; actor." (no default written here, the probe passes both)
bool Function AddSpell(Spell akSpell, bool abVerbose) native
; RemoveSpell: "Removes the specified spell from this actor." (its own page has no Wayback Machine copy)
bool Function RemoveSpell(Spell akSpell) native
; HasSpell: "Checks to see if this actor has the given Spell or Shout" (its own page has no Wayback Machine copy)
bool Function HasSpell(Form akForm) native
; HasMagicEffect (https://falloutck.uesp.net/wiki/HasMagicEffect_-_Actor, copy 2024-09-30): "Checks to see if this
; actor is currently being affected by the given Magic Effect."
bool Function HasMagicEffect(MagicEffect akEffect) native
; DispelSpell (https://falloutck.uesp.net/wiki/DispelSpell_-_Actor, copy 2024-12-29): "Will dispel all magic effects
; from this actor that came from the given spell."
bool Function DispelSpell(Spell akSpell) native
; AddPerk (https://falloutck.uesp.net/wiki/AddPerk_-_Actor, copy 2024-12-09): "Adds the specified Perk to this actor."
; (no default written here, the probe passes both)
Function AddPerk(Perk akPerk, bool abNotify) native
; RemovePerk (https://falloutck.uesp.net/wiki/RemovePerk_-_Actor, copy 2024-10-01): "Removes the specified perk from
; this actor."
Function RemovePerk(Perk akPerk) native
; For the cell check plugin (docs/tp8-protocol.md), written from memory of Actor_Script (not fetched, unverified;
; called only by papyrus/test/osp_cc_swim.psc, alone in its script):
; IsSwimming: whether this actor is swimming
bool Function IsSwimming() native
; For the probe's combat read (docs/probe-reads.md), with IsInCombat and GetCombatTarget above:
; GetCombatState (https://falloutck.uesp.net/wiki/GetCombatState_-_Actor, copy 2024-12-29; also listed on
; Actor_Script, copy 2024-12-29): "Gets the actor's current combat state"; "0: Not in combat", "1: In combat",
; "2: Searching"
int Function GetCombatState() native
; For the probe's revision 4 (docs/probe-reads.md). Names and parameters from Actor_Script (copy 2024-12-29; it writes
; no native flag); the notes are ours:
; GetSitState: the actor's sit state as the engine numbers it
int Function GetSitState() native
; GetFurnitureReference: the furniture the actor uses, if any
ObjectReference Function GetFurnitureReference() native
