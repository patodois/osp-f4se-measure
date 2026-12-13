; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; DM1's hit counter (docs/dm1.md): our own script, attached to the player for one run by the console's
; AttachPapyrusScript (`player.aps osp_hits`; https://falloutck.uesp.net/wiki/AttachPapyrusScript, copy 2024-04-17:
; the page says a script attached to an actor extends Actor, so this one does). It is the one script
; instance DM1 needs: hit and remote events go only to a script that registered for them, and a global function
; cannot register. The probe's global functions (papyrus/osp_probe.psc, the DM1 section) reach it by casting the
; player to this script, and keep in it the actors of the run (slots 0 to 7, slot 0 the player) and the actor values
; they read (by index, set by the probe; the forms come from the private input, never from this file).
;
; Every event writes one line to the run's user log through the probe's Put:
;     osp ev hit SEQ T TARGET AGGRESSOR AGGRESSORID SOURCEID PROJECTILEID POWER SNEAK BASH BLOCKED HEALTH RADS
;     osp ev guard SEQ T HEALTH RADS HEALTH_AFTER RADS_AFTER DISARMED
;     osp ev dying SEQ T SLOT KILLERSLOT KILLERID DEAD
;     osp ev death SEQ T SLOT KILLERSLOT KILLERID DEAD
;     osp ev lock SEQ T REFID LOCKED LEVEL (probe revision 3: a reference the probe's LockWatch registered)
; SEQ counts the events of this instance from 1; T is Utility.GetCurrentRealTime; TARGET, AGGRESSOR and KILLERSLOT
; are slots (-1: not a slot, or none); the IDs are form IDs as the script engine prints them (0: none); the four
; flags are OnHit's, 0 or 1; HEALTH and RADS are the target's health and rads actor values when the event runs (-1:
; not read).
;
; The guard (version 2, after DM1's first pilot, where the player died of the radiation weapon's rads and the game
; reloaded its save mid-run): when a hit leaves the player (slot 0) under GuardHealth of its base health, or with
; GuardRads rads or more, the guard restores the player's health by its base (RestoreValue stops at no damage) and
; reads both again; if the health is still under half its base or the rads still at GuardRads or more, it takes the
; aggressor's items and stops its combat (RemoveAllItems, StopCombat; never the player's). It writes `ev guard`
; (DISARMED 1 when it did). The run's console resets the rads; the script does not try.
;
; Events and functions it uses (signatures in papyrus/stubs/, each with its public source): OnHit, RegisterForHitEvent
; and RegisterForRemoteEvent (ScriptObject), Actor.OnDying and Actor.OnDeath as remote events, Actor.IsDead,
; Form.GetFormID, ObjectReference.GetValue, GetBaseValue, RestoreValue and RemoveAllItems, Actor.StopCombat,
; Utility.GetCurrentRealTime, Game.GetPlayer; for the probe's revision 3 (docs/probe-reads.md) also
; ObjectReference.OnLockStateChanged as a remote event, IsLocked and GetLockLevel.
ScriptName osp_hits extends Actor

float GuardHealth = 0.3
float GuardRads = 500.0
string Log = ""
int Seq = 0
Actor[] Slots
ActorValue[] Avs

; Starts the instance for a run: the log, empty slots and actor values, the player in slot 0.
Function Arm(string asLog)
	Log = asLog
	Seq = 0
	Slots = new Actor[8]
	Avs = new ActorValue[20]
	Hold(0, Game.GetPlayer())
EndFunction

bool Function Armed()
	return Log != "" && Slots && Avs
EndFunction

; The run's user log, for our test plugin's scripts (papyrus/test/osp_tplog.psc): "" before Arm.
string Function LogName()
	return Log
EndFunction

Function SetAv(int aiIndex, ActorValue akAv)
	if Avs && aiIndex >= 0 && aiIndex < Avs.Length
		Avs[aiIndex] = akAv
	endif
EndFunction

ActorValue Function Av(int aiIndex)
	if Avs && aiIndex >= 0 && aiIndex < Avs.Length
		return Avs[aiIndex]
	endif
	return None
EndFunction

Actor Function Slot(int aiSlot)
	if Slots && aiSlot >= 0 && aiSlot < Slots.Length
		return Slots[aiSlot]
	endif
	return None
EndFunction

int Function SlotOf(ObjectReference akRef)
	if !akRef || !Slots
		return -1
	endif
	int i = 0
	while i < Slots.Length
		if Slots[i] && (Slots[i] as ObjectReference) == akRef
			return i
		endif
		i += 1
	endwhile
	return -1
EndFunction

; Puts an actor in a slot and registers for its next hit and for its dying and death events.
bool Function Hold(int aiSlot, Actor akActor)
	if !akActor || !Slots || aiSlot < 0 || aiSlot >= Slots.Length
		return false
	endif
	Slots[aiSlot] = akActor
	RegisterForHitEvent(akActor, None, None, None, -1, -1, -1, -1, true)
	RegisterForRemoteEvent(akActor, "OnDying")
	RegisterForRemoteEvent(akActor, "OnDeath")
	return true
EndFunction

; Empties a slot (the registrations stay; a later event names the slot -1).
Function Release(int aiSlot)
	if Slots && aiSlot > 0 && aiSlot < Slots.Length
		Slots[aiSlot] = None
	endif
EndFunction

int Function IdOf(Form akForm)
	if akForm
		return akForm.GetFormID()
	endif
	return 0
EndFunction

Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial)
	float t = Utility.GetCurrentRealTime()
	int target = SlotOf(akTarget)
	if target >= 0
		; One hit per registration: register again first, so the next hit is not missed.
		RegisterForHitEvent(akTarget, None, None, None, -1, -1, -1, -1, true)
	endif
	Seq += 1
	float health = -1.0
	Actor a = akTarget as Actor
	if a && Avs && Avs[0]
		health = a.GetValue(Avs[0])
	endif
	float rads = -1.0
	if a && Avs && Avs[16]
		rads = a.GetValue(Avs[16])
	endif
	osp_probe.Put(Log, "ev hit " + Seq + " " + t + " " + target + " " + SlotOf(akAggressor) + " " + IdOf(akAggressor) + " " + IdOf(akSource) + " " + IdOf(akProjectile) + " " + (abPowerAttack as int) + " " + (abSneakAttack as int) + " " + (abBashAttack as int) + " " + (abHitBlocked as int) + " " + health + " " + rads)
	if target == 0 && health >= 0.0
		float base = a.GetBaseValue(Avs[0])
		if health < base * GuardHealth || rads >= GuardRads
			Guard(a, akAggressor as Actor, health, rads, base)
		endif
	endif
EndEvent

Function Guard(Actor akPlayer, Actor akAggressor, float afHealth, float afRads, float afBase)
	akPlayer.RestoreValue(Avs[0], afBase)
	float health = akPlayer.GetValue(Avs[0])
	float rads = -1.0
	if Avs[16]
		rads = akPlayer.GetValue(Avs[16])
	endif
	int disarmed = 0
	if (health < afBase * 0.5 || rads >= GuardRads) && akAggressor && akAggressor != akPlayer
		akAggressor.RemoveAllItems(None, false)
		akAggressor.StopCombat()
		disarmed = 1
	endif
	Seq += 1
	osp_probe.Put(Log, "ev guard " + Seq + " " + Utility.GetCurrentRealTime() + " " + afHealth + " " + afRads + " " + health + " " + rads + " " + disarmed)
EndFunction

Function Died(string asKind, Actor akSender, Actor akKiller)
	float t = Utility.GetCurrentRealTime()
	Seq += 1
	int dead = -1
	if akSender
		dead = akSender.IsDead() as int
	endif
	osp_probe.Put(Log, "ev " + asKind + " " + Seq + " " + t + " " + SlotOf(akSender) + " " + SlotOf(akKiller) + " " + IdOf(akKiller) + " " + dead)
EndFunction

Event Actor.OnDying(Actor akSender, Actor akKiller)
	Died("dying", akSender, akKiller)
EndEvent

Event Actor.OnDeath(Actor akSender, Actor akKiller)
	Died("death", akSender, akKiller)
EndEvent

; Probe revision 3 (docs/probe-reads.md): registers this instance for one reference's lock state changes. The event's
; line is written when the game sends it; the registration itself changes nothing in the game. True when registered.
bool Function WatchLock(ObjectReference akRef)
	if !Armed() || !akRef
		return false
	endif
	return RegisterForRemoteEvent(akRef, "OnLockStateChanged")
EndFunction

Event ObjectReference.OnLockStateChanged(ObjectReference akSender)
	float t = Utility.GetCurrentRealTime()
	Seq += 1
	osp_probe.Put(Log, "ev lock " + Seq + " " + t + " " + IdOf(akSender) + " " + (akSender.IsLocked() as int) + " " + akSender.GetLockLevel())
EndEvent
