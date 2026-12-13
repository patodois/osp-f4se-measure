; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A quest fragment script of our test plugin's quest lab (docs/tp.md): each fragment writes one line,
;     osp ev frag cond NAME STAGE DONE RUNNING T
; (osp_tplog.Frag: NAME is the fragment's stage and log entry, STAGE the quest's current stage when it runs, DONE
; the fragment's own stage's done flag, RUNNING the quest's, T the real time). Nothing else.
ScriptName osp_ql_frag_cond extends Quest

Function Frag_10_0()
	osp_tplog.Frag(self, "cond", "10_0", 10)
EndFunction

Function Frag_10_1()
	osp_tplog.Frag(self, "cond", "10_1", 10)
EndFunction

Function Frag_20_0()
	osp_tplog.Frag(self, "cond", "20_0", 20)
EndFunction

Function Frag_20_1()
	osp_tplog.Frag(self, "cond", "20_1", 20)
EndFunction

Function Frag_30_0()
	osp_tplog.Frag(self, "cond", "30_0", 30)
EndFunction

Function Frag_30_1()
	osp_tplog.Frag(self, "cond", "30_1", 30)
EndFunction

Function Frag_40_0()
	osp_tplog.Frag(self, "cond", "40_0", 40)
EndFunction

Function Frag_40_1()
	osp_tplog.Frag(self, "cond", "40_1", 40)
EndFunction

Function Frag_50_0()
	osp_tplog.Frag(self, "cond", "50_0", 50)
EndFunction

Function Frag_50_1()
	osp_tplog.Frag(self, "cond", "50_1", 50)
EndFunction

Function Frag_60_0()
	osp_tplog.Frag(self, "cond", "60_0", 60)
EndFunction

Function Frag_60_1()
	osp_tplog.Frag(self, "cond", "60_1", 60)
EndFunction

Function Frag_100_0()
	osp_tplog.Frag(self, "cond", "100_0", 100)
EndFunction

Function Frag_100_1()
	osp_tplog.Frag(self, "cond", "100_1", 100)
EndFunction

Function Frag_101_0()
	osp_tplog.Frag(self, "cond", "101_0", 101)
EndFunction

Function Frag_101_1()
	osp_tplog.Frag(self, "cond", "101_1", 101)
EndFunction

Function Frag_102_0()
	osp_tplog.Frag(self, "cond", "102_0", 102)
EndFunction

Function Frag_102_1()
	osp_tplog.Frag(self, "cond", "102_1", 102)
EndFunction

Function Frag_103_0()
	osp_tplog.Frag(self, "cond", "103_0", 103)
EndFunction

Function Frag_103_1()
	osp_tplog.Frag(self, "cond", "103_1", 103)
EndFunction

Function Frag_104_0()
	osp_tplog.Frag(self, "cond", "104_0", 104)
EndFunction

Function Frag_104_1()
	osp_tplog.Frag(self, "cond", "104_1", 104)
EndFunction

Function Frag_105_0()
	osp_tplog.Frag(self, "cond", "105_0", 105)
EndFunction

Function Frag_105_1()
	osp_tplog.Frag(self, "cond", "105_1", 105)
EndFunction

Function Frag_200_0()
	osp_tplog.Frag(self, "cond", "200_0", 200)
EndFunction

Function Frag_200_1()
	osp_tplog.Frag(self, "cond", "200_1", 200)
EndFunction

Function Frag_210_0()
	osp_tplog.Frag(self, "cond", "210_0", 210)
EndFunction

Function Frag_210_1()
	osp_tplog.Frag(self, "cond", "210_1", 210)
EndFunction

Function Frag_300_0()
	osp_tplog.Frag(self, "cond", "300_0", 300)
EndFunction

Function Frag_300_1()
	osp_tplog.Frag(self, "cond", "300_1", 300)
EndFunction
