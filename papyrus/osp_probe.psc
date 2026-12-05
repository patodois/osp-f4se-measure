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
; ObjectReference.GetValue, Actor.GetLevel, GlobalVariable.GetValue.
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
