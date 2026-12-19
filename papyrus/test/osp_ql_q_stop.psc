; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md): the stop quest's start and shutdown events each write one line,
;     osp ev questinit|shutdown stop STAGE DONE10 RUNNING T
ScriptName osp_ql_q_stop extends Quest

Event OnQuestInit()
	osp_tplog.Say("questinit stop " + GetStage() + " " + (GetStageDone(10) as int) + " " + (IsRunning() as int) + " " + Utility.GetCurrentRealTime())
EndEvent

Event OnQuestShutdown()
	osp_tplog.Say("shutdown stop " + GetStage() + " " + (GetStageDone(10) as int) + " " + (IsRunning() as int) + " " + Utility.GetCurrentRealTime())
EndEvent
