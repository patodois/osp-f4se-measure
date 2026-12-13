; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; The cell check plugin's diagnostic reads (docs/tp8-protocol.md), one script per read, so that a native one of them
; calls and the game lacks cannot keep the probe or another read from loading. Natives the probe already calls, from
; its stubs (sourced per line there): GetParentCell, GetFormID, Is3DLoaded, GetPositionZ, GetFormFromFile. The read is
; taken at once and after 0.25, 0.5, 1, 1.5, 2, 3 and 4 s of game time (the times of the probe's Settle), then the
; real seconds it took, as one line in the run's user log: `TAG where S0 ... S7 SECONDS`, each sample S three numbers:
; the player's height, the form ID of the player's cell (0 for none) and a mask of the aiCount references from aiFirst
; of asPlugin whose 3D is loaded (bit n for aiFirst + n).
ScriptName osp_cc_where

string Function Sample(string asPlugin, int aiFirst, int aiCount, bool abCount = false) global
	Actor p = Game.GetPlayer()
	Cell c = p.GetParentCell()
	int id = 0
	if c
		id = c.GetFormID()
	endif
	int mask = 0
	int bit = 1
	int n = 0
	while n < aiCount
		ObjectReference r = Game.GetFormFromFile(aiFirst + n, asPlugin) as ObjectReference
		if r && r.Is3DLoaded()
			if abCount
				mask += 1
			else
				mask += bit
			endif
		endif
		if !abCount
			bit *= 2
		endif
		n += 1
	endwhile
	return " " + p.GetPositionZ() + " " + id + " " + mask
EndFunction

Function Where(string asLog, string asTag, string asPlugin, int aiFirst, int aiCount) global
	float began = Utility.GetCurrentRealTime()
	string s = asTag + " where" + Sample(asPlugin, aiFirst, aiCount)
	int i = 0
	while i < 7
		if i < 2
			Utility.Wait(0.25)
		elseif i < 5
			Utility.Wait(0.5)
		else
			Utility.Wait(1.0)
		endif
		s = s + Sample(asPlugin, aiFirst, aiCount)
		i += 1
	endwhile
	Debug.TraceUser(asLog, "osp " + s + " " + (Utility.GetCurrentRealTime() - began), 0)
EndFunction

; The cell check plugin's version 2 (docs/tp9-protocol.md): as Where, the third number of each sample the count of the
; references with their 3D loaded instead of a mask (a cell there has 81): `TAG wheren S0 ... S7 SECONDS`.
Function WhereN(string asLog, string asTag, string asPlugin, int aiFirst, int aiCount) global
	float began = Utility.GetCurrentRealTime()
	string s = asTag + " wheren" + Sample(asPlugin, aiFirst, aiCount, true)
	int i = 0
	while i < 7
		if i < 2
			Utility.Wait(0.25)
		elseif i < 5
			Utility.Wait(0.5)
		else
			Utility.Wait(1.0)
		endif
		s = s + Sample(asPlugin, aiFirst, aiCount, true)
		i += 1
	endwhile
	Debug.TraceUser(asLog, "osp " + s + " " + (Utility.GetCurrentRealTime() - began), 0)
EndFunction
