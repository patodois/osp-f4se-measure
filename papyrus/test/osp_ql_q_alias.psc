; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The quest lab's alias quest, its own script (docs/tp.md, TP2): the four properties the plugin sets, as read at start.
;     osp ev props alias MARKER_ALIAS_REF ACTI_ALIAS_REF OTHER_MARKER COUNT     OnQuestInit (form IDs, 0: none)
ScriptName osp_ql_q_alias extends Quest

ReferenceAlias Property pMarkerAlias Auto
ReferenceAlias Property pActiAlias Auto
ObjectReference Property pOtherMarker Auto
int Property pCount Auto

Event OnQuestInit()
	int marker = 0
	if pMarkerAlias
		marker = osp_tplog.IdOf(pMarkerAlias.GetReference())
	endif
	int acti = 0
	if pActiAlias
		acti = osp_tplog.IdOf(pActiAlias.GetReference())
	endif
	osp_tplog.Say("props alias " + marker + " " + acti + " " + osp_tplog.IdOf(pOtherMarker) + " " + pCount)
EndEvent
