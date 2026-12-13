; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The talk stage's quest of priority 90, its fragments (docs/tp7-protocol.md): stages 10 and 20 are its greeting
; line's stage fields (set when the line begins and ends).
;     osp ev frag high NAME STAGE DONE RUNNING T     each fragment (osp_tplog.Frag)
ScriptName osp_ts_frag_high extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "high", "10_0", 10)
EndFunction

Function Frag_20_0()
	osp_tplog.Frag(self, "high", "20_0", 20)
EndFunction
