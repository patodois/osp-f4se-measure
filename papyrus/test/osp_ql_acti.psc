; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The quest lab's activator script (docs/tp.md): on the activator base and, with one value changed, on one of its two
; references. Declared: pDeclared, pShared and pKeyword as properties with variables; pNoVariable as a property with
; no variable behind it (its Get returns 99, and it has no Set); pUndeclared, which the plugin sets, is left out on
; purpose. Every value as the script sees it:
;     osp ev acti init REF DECLARED SHARED NOVARIABLE KEYWORD                OnInit
;     osp ev acti activate REF DECLARED SHARED NOVARIABLE KEYWORD PLAYER T   OnActivate
; (REF and KEYWORD are form IDs, 0: none; PLAYER 1 when the player activated).
ScriptName osp_ql_acti extends ObjectReference

int Property pDeclared Auto
int Property pShared Auto
Keyword Property pKeyword Auto

int Property pNoVariable
	int Function Get()
		return 99
	EndFunction
EndProperty

string Function Values()
	return GetFormID() + " " + pDeclared + " " + pShared + " " + pNoVariable + " " + osp_tplog.IdOf(pKeyword)
EndFunction

Event OnInit()
	osp_tplog.Say("acti init " + Values())
EndEvent

Event OnActivate(ObjectReference akActionRef)
	osp_tplog.Say("acti activate " + Values() + " " + ((akActionRef == Game.GetPlayer()) as int) + " " + Utility.GetCurrentRealTime())
EndEvent
