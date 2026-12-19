; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab version 5 (docs/tp.md): each fragment writes one line,
;     osp ev frag item NAME STAGE DONE RUNNING T
; (osp_tplog.Frag). Nothing else.
ScriptName osp_ql_frag_item extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "item", "10_0", 10)
EndFunction

Function Frag_10_1()
	osp_tplog.Frag(self, "item", "10_1", 10)
EndFunction

Function Frag_10_2()
	osp_tplog.Frag(self, "item", "10_2", 10)
EndFunction
