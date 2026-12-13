; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The alias script on the alias that points at the activator reference (docs/tp.md, TP2).
;     osp ev alias init TAG REF                  OnInit
;     osp ev alias activate TAG REF PLAYER T     OnActivate (PLAYER 1 when the player activated)
ScriptName osp_ql_alias_acti extends ReferenceAlias

int Property pTag Auto

Event OnInit()
	osp_tplog.Say("alias init " + pTag + " " + osp_tplog.IdOf(GetReference()))
EndEvent

Event OnActivate(ObjectReference akActionRef)
	osp_tplog.Say("alias activate " + pTag + " " + osp_tplog.IdOf(GetReference()) + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent
