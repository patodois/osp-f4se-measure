; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; An alias script of the quest lab's alias quest (docs/tp.md, TP2).
;     osp ev alias init TAG REF       OnInit (REF: the alias's reference then, 0: none)
ScriptName osp_ql_alias extends ReferenceAlias

int Property pTag Auto

Event OnInit()
	osp_tplog.Say("alias init " + pTag + " " + osp_tplog.IdOf(GetReference()))
EndEvent
