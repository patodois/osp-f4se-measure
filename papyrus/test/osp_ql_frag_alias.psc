; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab (docs/tp.md): each fragment writes one line,
;     osp ev frag alias NAME STAGE DONE RUNNING T
; (osp_tplog.Frag: NAME is the fragment's stage and log entry, STAGE the quest's current stage when it runs, DONE
; the fragment's own stage's done flag, RUNNING the quest's, T the real time). Nothing else.
ScriptName osp_ql_frag_alias extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "alias", "10_0", 10)
EndFunction

Function Frag_10_1()
	osp_tplog.Frag(self, "alias", "10_1", 10)
EndFunction

Function Frag_20_0()
	osp_tplog.Frag(self, "alias", "20_0", 20)
EndFunction

Function Frag_20_1()
	osp_tplog.Frag(self, "alias", "20_1", 20)
EndFunction
