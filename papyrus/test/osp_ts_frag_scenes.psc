; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The talk stage's scene quest, its fragments (docs/tp7-protocol.md): stages 30 and 40 are the scene line's stage fields,
; 50 and 60 a phase's, 70 and 80 the phases scene's; 100 starts the timers scene, 110 the choice scene; stage 120's
; two entries are conditioned on the timers scene playing (fn 248 == 1, then == 0).
;     osp ev frag scenes NAME STAGE DONE RUNNING T   each fragment (osp_tplog.Frag)
;     osp ev scenestart NAME PLAYING T                after a fragment's Start of a scene
ScriptName osp_ts_frag_scenes extends Quest

Scene Property pSceneTimers Auto
Scene Property pSceneChoice Auto

Function StartScene(Scene akScene, string asName) global
	if akScene
		akScene.Start()
		osp_tplog.Say("scenestart " + asName + " " + (akScene.IsPlaying() as int) + " " + Utility.GetCurrentRealTime())
	else
		osp_tplog.Say("scenestart " + asName + " none")
	endif
EndFunction

Function Frag_30_0()
	osp_tplog.Frag(self, "scenes", "30_0", 30)
EndFunction

Function Frag_40_0()
	osp_tplog.Frag(self, "scenes", "40_0", 40)
EndFunction

Function Frag_50_0()
	osp_tplog.Frag(self, "scenes", "50_0", 50)
EndFunction

Function Frag_60_0()
	osp_tplog.Frag(self, "scenes", "60_0", 60)
EndFunction

Function Frag_70_0()
	osp_tplog.Frag(self, "scenes", "70_0", 70)
EndFunction

Function Frag_80_0()
	osp_tplog.Frag(self, "scenes", "80_0", 80)
EndFunction

Function Frag_100_0()
	osp_tplog.Frag(self, "scenes", "100_0", 100)
	StartScene(pSceneTimers, "timers")
EndFunction

Function Frag_110_0()
	osp_tplog.Frag(self, "scenes", "110_0", 110)
	StartScene(pSceneChoice, "choice")
EndFunction

Function Frag_120_0()
	osp_tplog.Frag(self, "scenes", "120_0", 120)
EndFunction

Function Frag_120_1()
	osp_tplog.Frag(self, "scenes", "120_1", 120)
EndFunction
