; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab (docs/tp.md): each fragment writes one line,
;     osp ev frag start NAME STAGE DONE RUNNING T
; (osp_tplog.Frag: NAME is the fragment's stage and log entry, STAGE the quest's current stage when it runs, DONE
; the fragment's own stage's done flag, RUNNING the quest's, T the real time). Nothing else.
ScriptName osp_ql_frag_start extends Quest

Function Frag_5()
	osp_tplog.Frag(self, "start", "5", 5)
EndFunction

Function Frag_10()
	osp_tplog.Frag(self, "start", "10", 10)
EndFunction
