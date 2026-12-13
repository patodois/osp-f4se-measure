; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab (docs/tp.md): each fragment writes one line,
;     osp ev frag entries NAME STAGE DONE RUNNING T
; (osp_tplog.Frag: NAME is the fragment's stage and log entry, STAGE the quest's current stage when it runs, DONE
; the fragment's own stage's done flag, RUNNING the quest's, T the real time). Nothing else.
ScriptName osp_ql_frag_entries extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "entries", "10_0", 10)
EndFunction

Function Frag_10_1()
	osp_tplog.Frag(self, "entries", "10_1", 10)
EndFunction

Function Frag_10_2()
	osp_tplog.Frag(self, "entries", "10_2", 10)
EndFunction

Function Frag_20_0()
	osp_tplog.Frag(self, "entries", "20_0", 20)
EndFunction

Function Frag_20_1()
	osp_tplog.Frag(self, "entries", "20_1", 20)
EndFunction

Function Frag_30_0()
	osp_tplog.Frag(self, "entries", "30_0", 30)
EndFunction

Function Frag_40_0()
	osp_tplog.Frag(self, "entries", "40_0", 40)
EndFunction

Function Frag_40_1()
	osp_tplog.Frag(self, "entries", "40_1", 40)
EndFunction

; Version 3 on (docs/tp10-protocol.md): stage 50, [own stage == 50, own stage < 50, none].
Function Frag_50_0()
	osp_tplog.Frag(self, "entries", "50_0", 50)
EndFunction

Function Frag_50_1()
	osp_tplog.Frag(self, "entries", "50_1", 50)
EndFunction

Function Frag_50_2()
	osp_tplog.Frag(self, "entries", "50_2", 50)
EndFunction
