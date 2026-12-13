; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The alias script on our actor in the talk stage's priority 90 quest (docs/tp7-protocol.md).
;     osp ev talk init REF                 OnInit (REF: the alias's reference then, 0: none)
;     osp ev talk activate REF PLAYER T    OnActivate (PLAYER 1 when the player activated)
ScriptName osp_ts_alias_actor extends ReferenceAlias

Event OnInit()
	osp_tplog.Say("talk init " + osp_tplog.IdOf(GetReference()))
EndEvent

Event OnActivate(ObjectReference akActionRef)
	osp_tplog.Say("talk activate " + osp_tplog.IdOf(GetReference()) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent
