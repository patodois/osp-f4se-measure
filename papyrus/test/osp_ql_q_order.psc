; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The quest lab's order quest, its own script (docs/tp.md): a variable the fragments set and read, and the stage event.
;     osp ev stageset order STAGE ITEM CURRENT T      OnStageSet (CURRENT: GetStage when the event runs)
;     osp ev init order object                        OnInit
ScriptName osp_ql_q_order extends Quest

int Shared = 0

Function SetShared(int aiValue)
	Shared = aiValue
EndFunction

int Function GetShared()
	return Shared
EndFunction

Event OnInit()
	osp_tplog.Say("init order object")
EndEvent

Event OnStageSet(int auiStageID, int auiItemID)
	osp_tplog.Say("stageset order " + auiStageID + " " + auiItemID + " " + GetStage() + " " + Utility.GetCurrentRealTime())
EndEvent
