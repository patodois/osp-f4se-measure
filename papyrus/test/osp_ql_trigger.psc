; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md), on the trigger box's base: each trigger event writes one line,
;     osp ev trigger enter|leave base REF PLAYER T
; (REF the box's form ID, PLAYER 1 when the action reference is the player).
ScriptName osp_ql_trigger extends ObjectReference

Event OnTriggerEnter(ObjectReference akActionRef)
	osp_tplog.Say("trigger enter base " + osp_tplog.IdOf(self) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent

Event OnTriggerLeave(ObjectReference akActionRef)
	osp_tplog.Say("trigger leave base " + osp_tplog.IdOf(self) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent
