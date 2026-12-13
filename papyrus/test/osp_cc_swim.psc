; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The cell check plugin's diagnostic reads (docs/tp8-protocol.md), one script per read, so that a native one of them
; calls and the game lacks cannot keep the probe or another read from loading. Unverified: Actor.IsSwimming, written
; from memory (not fetched); if the game lacks it, the script engine logs an error naming this script and the read is
; void. The read is taken at once and after 0.25, 0.5, 1, 1.5, 2, 3 and 4 s of game time (the times of the probe's
; Settle), then the real seconds it took, as one line in the run's user log: `TAG swim V0 ... V7 SECONDS`, each V 1 or
; 0.
ScriptName osp_cc_swim

string Function Sample() global
	Actor p = Game.GetPlayer()
	return " " + (p.IsSwimming() as int)
EndFunction

Function Swim(string asLog, string asTag) global
	float began = Utility.GetCurrentRealTime()
	string s = asTag + " swim" + Sample()
	int i = 0
	while i < 7
		if i < 2
			Utility.Wait(0.25)
		elseif i < 5
			Utility.Wait(0.5)
		else
			Utility.Wait(1.0)
		endif
		s = s + Sample()
		i += 1
	endwhile
	Debug.TraceUser(asLog, "osp " + s + " " + (Utility.GetCurrentRealTime() - began), 0)
EndFunction
