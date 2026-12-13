; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; A scene fragment script of the talk stage (docs/tp7-protocol.md): the scene's begin and end and each phase's.
;     osp ev scene choice begin|end T
;     osp ev scene choice phaseNbegin|phaseNend T
ScriptName osp_ts_scene_choice extends Scene

Function Fragment_Begin()
	osp_tplog.Say("scene choice begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_End()
	osp_tplog.Say("scene choice end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_Begin()
	osp_tplog.Say("scene choice phase0begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_00_End()
	osp_tplog.Say("scene choice phase0end " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_Begin()
	osp_tplog.Say("scene choice phase1begin " + Utility.GetCurrentRealTime())
EndFunction

Function Fragment_Phase_01_End()
	osp_tplog.Say("scene choice phase1end " + Utility.GetCurrentRealTime())
EndFunction
