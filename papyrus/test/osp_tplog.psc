; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The test profile's log helper (docs/tp.md): global functions our test plugin's scripts call to write one line to the
; run's user log through the probe's Put, the log named by the hit counter on the player (papyrus/osp_hits.psc,
; attached and armed by the run before any drive). Before the counter is armed (a quest script's OnInit at the load),
; the line goes to the game's own script log with Debug.Trace, which the harness copies as papyrus.log.
; Every line is `osp ev KIND VALUE...`.
ScriptName osp_tplog

string Function LogOf() global
	osp_hits h = Game.GetPlayer() as osp_hits
	if h
		return h.LogName()
	endif
	return ""
EndFunction

Function Say(string asText) global
	string log = LogOf()
	if log != ""
		osp_probe.Put(log, "ev " + asText)
	else
		Debug.Trace("osp ev " + asText, 0)
	endif
EndFunction

; `frag QUEST NAME STAGE DONE RUNNING T`: a fragment ran.
Function Frag(Quest akQuest, string asQuest, string asName, int aiStage) global
	Say("frag " + asQuest + " " + asName + " " + akQuest.GetStage() + " " + (akQuest.GetStageDone(aiStage) as int) + " " + (akQuest.IsRunning() as int) + " " + Utility.GetCurrentRealTime())
EndFunction

; The form ID of a form as the script engine prints it, 0 for none.
int Function IdOf(Form akForm) global
	if akForm
		return akForm.GetFormID()
	endif
	return 0
EndFunction
