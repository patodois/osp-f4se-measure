; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; An info fragment of the talk stage (docs/tp7-protocol.md): its line began.
;     osp ev line choice1 SPEAKER T     Fragment_Begin (SPEAKER: the speaking reference, 0: none)
ScriptName osp_ts_info_choice_1 extends TopicInfo

Function Fragment_Begin(ObjectReference akSpeakerRef)
	osp_tplog.Say("line choice1 " + osp_tplog.IdOf(akSpeakerRef) + " " + Utility.GetCurrentRealTime())
EndFunction
