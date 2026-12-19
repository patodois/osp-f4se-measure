; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab version 5 (docs/tp.md): each fragment writes one line,
;     osp ev frag flags NAME STAGE DONE RUNNING T
; (osp_tplog.Frag). Nothing else.
ScriptName osp_ql_frag_flags extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "flags", "10_0", 10)
EndFunction

Function Frag_20_0()
	osp_tplog.Frag(self, "flags", "20_0", 20)
EndFunction

Function Frag_30_0()
	osp_tplog.Frag(self, "flags", "30_0", 30)
EndFunction
