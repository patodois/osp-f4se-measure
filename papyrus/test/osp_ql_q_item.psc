; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois.
;
; Quest lab version 5 (docs/tp.md): the item quest's own stage event writes one line,
;     osp ev stageset item STAGE ITEM T
ScriptName osp_ql_q_item extends Quest

Event OnStageSet(int auiStageID, int auiItemID)
	osp_tplog.Say("stageset item " + auiStageID + " " + auiItemID + " " + Utility.GetCurrentRealTime())
EndEvent
