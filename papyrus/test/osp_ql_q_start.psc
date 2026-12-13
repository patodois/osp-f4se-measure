; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The quest lab's start quest, its own script (docs/tp.md): when OnQuestInit runs against the startup stage's fragment,
; and a remote event from another quest of ours (the order quest, object ID 0x810 of our test plugin).
;     osp ev init start object                                  OnInit
;     osp ev questinit start STAGE DONE5 RUNNING T             OnQuestInit
;     osp ev register start RESULT                             the remote registration, in OnQuestInit
;     osp ev remote start SENDER STAGE ITEM T                  the order quest's OnStageSet, received here
ScriptName osp_ql_q_start extends Quest

Event OnInit()
	osp_tplog.Say("init start object")
EndEvent

Event OnQuestInit()
	osp_tplog.Say("questinit start " + GetStage() + " " + (GetStageDone(5) as int) + " " + (IsRunning() as int) + " " + Utility.GetCurrentRealTime())
	Quest order = Game.GetFormFromFile(0x810, "osp_test_questlab.esp") as Quest
	bool registered = false
	if order
		registered = RegisterForRemoteEvent(order, "OnStageSet")
	endif
	osp_tplog.Say("register start " + (registered as int))
EndEvent

Event Quest.OnStageSet(Quest akSender, int auiStageID, int auiItemID)
	osp_tplog.Say("remote start " + osp_tplog.IdOf(akSender) + " " + auiStageID + " " + auiItemID + " " + Utility.GetCurrentRealTime())
EndEvent
