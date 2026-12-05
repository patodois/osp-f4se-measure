; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The measuring probe (docs/harness.md, "JUMP read-outs through the probe"): global functions the
; harness calls from a console batch with the game's call-a-global-function command, each writing
; one line to a user log of the game's script engine. No plugin file, no quest, no property, no
; event: the script is loose in the game's script folder only for the length of one run.
;
; Forms come in as a plugin file name and the form's ID within it (decimal), never as a load-order
; ID, so a line means the same thing in any load order. Every line is
;     osp TAG KIND VALUE...     or     osp TAG KIND none
; TAG is the harness's (phase letter and read-out number), KIND names the read, VALUE is the
; game's answer as the script engine prints it; `none` means the form was not found or is not of
; the kind asked. Booleans are written as 0 or 1.
;
; Functions it calls (signatures in papyrus/stubs/, each with its public source):
; Debug.OpenUserLog, Debug.TraceUser, Game.GetFormFromFile, Game.GetPlayer, Quest.GetStage,
; Quest.GetStageDone, Quest.IsRunning, Quest.IsCompleted, Quest.IsObjectiveDisplayed,
; Quest.IsObjectiveCompleted, ObjectReference.GetPositionX/Y/Z, ObjectReference.GetAngleX/Y/Z,
; ObjectReference.GetValue, Actor.GetLevel, GlobalVariable.GetValue; for AV1 (docs/av1.md) also
; ObjectReference.GetBaseValue, GetValuePercentage, SetValue, ModValue, DamageValue, RestoreValue, PlaceAtMe,
; Delete, Game.GetXPForLevel and Game.RewardPlayerXP.
;
; Reads and changes. The JUMP read-outs call only reads. AV1 also calls the four functions marked
; "changes the game" below: they change actor values, the player's XP or place a disabled actor, in a
; session that is never saved.
ScriptName osp_probe

Function Put(string asLog, string asText) global
	Debug.TraceUser(asLog, "osp " + asText, 0)
EndFunction

Quest Function QuestOf(string asPlugin, int aiId) global
	return Game.GetFormFromFile(aiId, asPlugin) as Quest
EndFunction

; Opens the run's user log (its name is the harness's, one per run) and marks it.
Function Open(string asLog) global
	Debug.OpenUserLog(asLog)
	Put(asLog, "open open 1")
EndFunction

Function Mark(string asLog, string asTag) global
	Put(asLog, asTag + " mark 1")
EndFunction

Function Stage(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " stage " + q.GetStage())
	else
		Put(asLog, asTag + " stage none")
	endif
EndFunction

Function StageDone(string asLog, string asTag, string asPlugin, int aiId, int aiStage) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " stagedone " + (q.GetStageDone(aiStage) as int))
	else
		Put(asLog, asTag + " stagedone none")
	endif
EndFunction

Function Running(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " running " + (q.IsRunning() as int))
	else
		Put(asLog, asTag + " running none")
	endif
EndFunction

Function Completed(string asLog, string asTag, string asPlugin, int aiId) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " completed " + (q.IsCompleted() as int))
	else
		Put(asLog, asTag + " completed none")
	endif
EndFunction

Function ObjectiveDisplayed(string asLog, string asTag, string asPlugin, int aiId, int aiObjective) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " objective " + (q.IsObjectiveDisplayed(aiObjective) as int))
	else
		Put(asLog, asTag + " objective none")
	endif
EndFunction

Function ObjectiveCompleted(string asLog, string asTag, string asPlugin, int aiId, int aiObjective) global
	Quest q = QuestOf(asPlugin, aiId)
	if q
		Put(asLog, asTag + " objectivedone " + (q.IsObjectiveCompleted(aiObjective) as int))
	else
		Put(asLog, asTag + " objectivedone none")
	endif
EndFunction

; The player's position (x y z), angles about x, y and z, and level, in one line.
Function Player(string asLog, string asTag) global
	Actor p = Game.GetPlayer()
	Put(asLog, asTag + " player " + p.GetPositionX() + " " + p.GetPositionY() + " " + p.GetPositionZ() + " " + p.GetAngleX() + " " + p.GetAngleY() + " " + p.GetAngleZ() + " " + p.GetLevel())
EndFunction

Function GlobalValue(string asLog, string asTag, string asPlugin, int aiId) global
	GlobalVariable g = Game.GetFormFromFile(aiId, asPlugin) as GlobalVariable
	if g
		Put(asLog, asTag + " global " + g.GetValue())
	else
		Put(asLog, asTag + " global none")
	endif
EndFunction

; An actor value of a reference; the reference `player` (as the plugin name) is the player.
Function ValueOf(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId) global
	ObjectReference r
	if asRefPlugin == "player"
		r = Game.GetPlayer()
	else
		r = Game.GetFormFromFile(aiRefId, asRefPlugin) as ObjectReference
	endif
	ActorValue av = Game.GetFormFromFile(aiAvId, asAvPlugin) as ActorValue
	if r && av
		Put(asLog, asTag + " av " + r.GetValue(av))
	else
		Put(asLog, asTag + " av none")
	endif
EndFunction

ObjectReference Function RefOf(string asRefPlugin, int aiRefId) global
	if asRefPlugin == "player"
		return Game.GetPlayer()
	endif
	return Game.GetFormFromFile(aiRefId, asRefPlugin) as ObjectReference
EndFunction

ActorValue Function AvOf(string asAvPlugin, int aiAvId) global
	return Game.GetFormFromFile(aiAvId, asAvPlugin) as ActorValue
EndFunction

string Function Triple(ObjectReference r, ActorValue av) global
	return "" + r.GetValue(av) + " " + r.GetBaseValue(av) + " " + r.GetValuePercentage(av)
EndFunction

; An actor value of a reference as three numbers: GetValue, GetBaseValue, GetValuePercentage.
Function Values(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if r && av
		Put(asLog, asTag + " values " + Triple(r, av))
	else
		Put(asLog, asTag + " values none")
	endif
EndFunction

; The total XP needed to obtain a level (the game's own function).
Function XPForLevel(string asLog, string asTag, int aiLevel) global
	Put(asLog, asTag + " xpfor " + Game.GetXPForLevel(aiLevel))
EndFunction

; The level of an actor reference (`player` or plugin + id).
Function Level(string asLog, string asTag, string asRefPlugin, int aiRefId) global
	Actor a = RefOf(asRefPlugin, aiRefId) as Actor
	if a
		Put(asLog, asTag + " level " + a.GetLevel())
	else
		Put(asLog, asTag + " level none")
	endif
EndFunction

; Changes the game: one of set, mod, damage, restore on an actor value of a reference, with the three
; numbers of Values before and after it in one line.
Function Change(string asLog, string asTag, string asRefPlugin, int aiRefId, string asAvPlugin, int aiAvId, string asOp, int aiAmount) global
	ObjectReference r = RefOf(asRefPlugin, aiRefId)
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if !(r && av)
		Put(asLog, asTag + " change none")
		return
	endif
	string before = Triple(r, av)
	float amount = aiAmount as float
	if asOp == "set"
		r.SetValue(av, amount)
	elseif asOp == "mod"
		r.ModValue(av, amount)
	elseif asOp == "damage"
		r.DamageValue(av, amount)
	elseif asOp == "restore"
		r.RestoreValue(av, amount)
	else
		Put(asLog, asTag + " change none")
		return
	endif
	Put(asLog, asTag + " change " + before + " " + Triple(r, av))
EndFunction

; Changes the game: rewards the player XP through the game's own function (aiDirect 1: ignoring the
; XP gain modifiers), with the player's XP actor value and level before and after it in one line.
Function RewardXP(string asLog, string asTag, int aiAmount, int aiDirect, string asAvPlugin, int aiAvId) global
	Actor p = Game.GetPlayer()
	ActorValue av = AvOf(asAvPlugin, aiAvId)
	if !av
		Put(asLog, asTag + " reward none")
		return
	endif
	string before = "" + p.GetValue(av) + " " + p.GetLevel()
	Game.RewardPlayerXP(aiAmount, aiDirect != 0)
	Put(asLog, asTag + " reward " + before + " " + p.GetValue(av) + " " + p.GetLevel())
EndFunction

; Changes the game: places one initially disabled actor of a base at the player, writes its level and,
; with an actor value given (aiAvId not 0), its three numbers of Values, then deletes it.
Function Placed(string asLog, string asTag, string asBasePlugin, int aiBaseId, string asAvPlugin, int aiAvId) global
	Form akBase = Game.GetFormFromFile(aiBaseId, asBasePlugin)
	if !akBase
		Put(asLog, asTag + " placed none")
		return
	endif
	ObjectReference r = Game.GetPlayer().PlaceAtMe(akBase, 1, false, true, true)
	Actor a = r as Actor
	if !a
		if r
			r.Delete()
		endif
		Put(asLog, asTag + " placed none")
		return
	endif
	string text = asTag + " placed " + a.GetLevel()
	ActorValue av = None
	if aiAvId != 0
		av = AvOf(asAvPlugin, aiAvId)
		if av
			text = text + " " + Triple(a, av)
		endif
	endif
	a.Delete()
	Put(asLog, text)
EndFunction
