; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab (docs/tp.md): each fragment writes one line,
;     osp ev frag objectives NAME STAGE DONE RUNNING T
; (osp_tplog.Frag: NAME is the fragment's stage and log entry, STAGE the quest's current stage when it runs, DONE
; the fragment's own stage's done flag, RUNNING the quest's, T the real time). Nothing else.
ScriptName osp_ql_frag_objectives extends Quest

Function Frag_10()
	osp_tplog.Frag(self, "objectives", "10", 10)
EndFunction

Function Frag_20()
	osp_tplog.Frag(self, "objectives", "20", 20)
EndFunction
