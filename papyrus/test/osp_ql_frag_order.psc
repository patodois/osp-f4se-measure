; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The quest lab's order quest, its fragments (docs/tp.md): fragment order (a stage set inside a fragment) and fragment
; instance (a variable kept from one fragment to a later one, here and on the quest's own script osp_ql_q_order).
;     osp ev frag order NAME STAGE DONE RUNNING T     each fragment (osp_tplog.Frag)
;     osp ev nest order before STAGE                  Frag_10, before its SetStage(20)
;     osp ev nest order after RESULT STAGE DONE20     Frag_10, after it
;     osp ev var order 20 MINE                        Frag_20: this script's variable
;     osp ev var order 30 MINE SHARED                 Frag_30: this script's variable and the quest script's (-1: no cast)
ScriptName osp_ql_frag_order extends Quest

int Mine = 0

Function Frag_10()
	osp_tplog.Frag(self, "order", "10", 10)
	Mine = 7
	osp_ql_q_order o = (self as Quest) as osp_ql_q_order
	if o
		o.SetShared(11)
	endif
	osp_tplog.Say("nest order before " + GetStage())
	bool set = SetStage(20)
	osp_tplog.Say("nest order after " + (set as int) + " " + GetStage() + " " + (GetStageDone(20) as int))
EndFunction

Function Frag_20()
	osp_tplog.Frag(self, "order", "20", 20)
	osp_tplog.Say("var order 20 " + Mine)
EndFunction

Function Frag_30()
	osp_tplog.Frag(self, "order", "30", 30)
	int shared = -1
	osp_ql_q_order o = (self as Quest) as osp_ql_q_order
	if o
		shared = o.GetShared()
	endif
	osp_tplog.Say("var order 30 " + Mine + " " + shared)
EndFunction
