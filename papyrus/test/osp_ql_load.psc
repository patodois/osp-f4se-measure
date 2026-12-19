; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md), on a reference of the lab cell: its 3D load and its cell's attach each write one
; line (to the game's script log when they come before the hit counter is armed, as osp_tplog.Say does),
;     osp ev load|cellattach REF T
ScriptName osp_ql_load extends ObjectReference

Event OnLoad()
	osp_tplog.Say("load " + osp_tplog.IdOf(self) + " " + Utility.GetCurrentRealTime())
EndEvent

Event OnCellAttach()
	osp_tplog.Say("cellattach " + osp_tplog.IdOf(self) + " " + Utility.GetCurrentRealTime())
EndEvent
