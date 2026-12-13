; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A scene fragment script of the talk stage (docs/tp7-protocol.md): the scene's begin and end and each phase's.
;     osp ev scene phases begin|end T
;     osp ev scene phases phaseNbegin|phaseNend T
ScriptName osp_ts_scene_phases extends Scene

Function Fragment_Begin()
	osp_tplog.Say("scene phases begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_End()
	osp_tplog.Say("scene phases end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_Begin()
	osp_tplog.Say("scene phases phase0begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_End()
	osp_tplog.Say("scene phases phase0end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_Begin()
	osp_tplog.Say("scene phases phase1begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_End()
	osp_tplog.Say("scene phases phase1end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_02_Begin()
	osp_tplog.Say("scene phases phase2begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_02_End()
	osp_tplog.Say("scene phases phase2end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_03_Begin()
	osp_tplog.Say("scene phases phase3begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_03_End()
	osp_tplog.Say("scene phases phase3end " + Utility.GetCurrentRealTime())
EndFunction
