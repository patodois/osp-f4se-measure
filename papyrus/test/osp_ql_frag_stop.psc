; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab version 5 (docs/tp.md): each fragment writes one line,
;     osp ev frag stop NAME STAGE DONE RUNNING T
; (osp_tplog.Frag). Nothing else.
ScriptName osp_ql_frag_stop extends Quest

Function Frag_10()
	osp_tplog.Frag(self, "stop", "10", 10)
EndFunction
