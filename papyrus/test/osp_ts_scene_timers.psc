; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A scene fragment script of the talk stage (docs/tp7-protocol.md): the scene's begin and end and each phase's.
;     osp ev scene timers begin|end T
;     osp ev scene timers phaseNbegin|phaseNend T
ScriptName osp_ts_scene_timers extends Scene

Function Fragment_Begin()
	osp_tplog.Say("scene timers begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_End()
	osp_tplog.Say("scene timers end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_Begin()
	osp_tplog.Say("scene timers phase0begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_End()
	osp_tplog.Say("scene timers phase0end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_Begin()
	osp_tplog.Say("scene timers phase1begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_End()
	osp_tplog.Say("scene timers phase1end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_02_Begin()
	osp_tplog.Say("scene timers phase2begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_02_End()
	osp_tplog.Say("scene timers phase2end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_03_Begin()
	osp_tplog.Say("scene timers phase3begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_03_End()
	osp_tplog.Say("scene timers phase3end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_04_Begin()
	osp_tplog.Say("scene timers phase4begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_04_End()
	osp_tplog.Say("scene timers phase4end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_05_Begin()
	osp_tplog.Say("scene timers phase5begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_05_End()
	osp_tplog.Say("scene timers phase5end " + Utility.GetCurrentRealTime())
EndFunction
