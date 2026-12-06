; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; DM1's hit counter (docs/dm1.md): our own script, attached to the player for one run by the console's
; AttachPapyrusScript (`player.aps osp_hits`; https://falloutck.uesp.net/wiki/AttachPapyrusScript, copy 2024-04-17:
; "this script should extend ObjectReference, or Actor if you are attaching it to an Actor"). It is the one script
; instance DM1 needs: hit and remote events go only to a script that registered for them, and a global function
; cannot register. The probe's global functions (papyrus/osp_probe.psc, the DM1 section) reach it by casting the
; player to this script, and keep in it the actors of the run (slots 0 to 7, slot 0 the player) and the actor values
; they read (by index, set by the probe; the forms come from the private input, never from this file).
;
; Every event writes one line to the run's user log through the probe's Put:
;     osp ev hit SEQ T TARGET AGGRESSOR AGGRESSORID SOURCEID PROJECTILEID POWER SNEAK BASH BLOCKED HEALTH
;     osp ev dying SEQ T SLOT KILLERSLOT KILLERID DEAD
;     osp ev death SEQ T SLOT KILLERSLOT KILLERID DEAD
; SEQ counts the events of this instance from 1; T is Utility.GetCurrentRealTime; TARGET, AGGRESSOR and KILLERSLOT
; are slots (-1: not a slot, or none); the IDs are form IDs as the script engine prints them (0: none); the four
; flags are OnHit's, 0 or 1; HEALTH is the target's health actor value when the event runs (-1: not read).
;
; Events and functions it uses (signatures in papyrus/stubs/, each with its public source): OnHit, RegisterForHitEvent
; and RegisterForRemoteEvent (ScriptObject), Actor.OnDying and Actor.OnDeath as remote events, Actor.IsDead,
; Form.GetFormID, ObjectReference.GetValue, Utility.GetCurrentRealTime, Game.GetPlayer.
ScriptName osp_hits extends Actor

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
	osp_probe.Put(Log, "ev hit " + Seq + " " + t + " " + target + " " + SlotOf(akAggressor) + " " + IdOf(akAggressor) + " " + IdOf(akSource) + " " + IdOf(akProjectile) + " " + (abPowerAttack as int) + " " + (abSneakAttack as int) + " " + (abBashAttack as int) + " " + (abHitBlocked as int) + " " + health)
EndEvent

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
