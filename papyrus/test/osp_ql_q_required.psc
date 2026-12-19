; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md): the quest with a required alias nothing fills writes one line if it ever starts,
;     osp ev questinit required RUNNING T
ScriptName osp_ql_q_required extends Quest

Event OnQuestInit()
	osp_tplog.Say("questinit required " + (IsRunning() as int) + " " + Utility.GetCurrentRealTime())
EndEvent
