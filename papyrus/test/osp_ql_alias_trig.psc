; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md), on the alias that holds the trigger box: each trigger event writes one line,
;     osp ev trigger enter|leave alias REF PLAYER T
ScriptName osp_ql_alias_trig extends ReferenceAlias

Event OnTriggerEnter(ObjectReference akActionRef)
	osp_tplog.Say("trigger enter alias " + osp_tplog.IdOf(GetReference()) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent

Event OnTriggerLeave(ObjectReference akActionRef)
	osp_tplog.Say("trigger leave alias " + osp_tplog.IdOf(GetReference()) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent
