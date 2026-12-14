# CF26 pre-registration (design version 1: parts R and K4)

Fixed before any run, with the design (`tools/cf26_design.py`, design version 1, design digest `f38f9ecabb187c582e3a352e9b54dcdfe1ab82c4fe4664d002ab4031faa45a44`), the
analysis (`tools/analyze_cf26.py`) and the private input (`build/experiments/cf26.json`, SHA-256 `d6df7fa53a8837f12d0b312bd9c11c3ac0b25b68bb4a123135edef6dc6acaa24`). Original
code is MIT OR Apache-2.0. One run from the level-1 test save, never saved. On Linux under Proton an outcome is
`observed`, labelled by platform, and no registry status changes; native Windows decides, with this file unchanged.
The probe (revision 4) is compiled from the commit that holds this file and pinned by its SHA-256 in each run's sheet.

## Input

Six interior cells (see [cf26.md](cf26.md#cells) for the criteria). Three empty cells: 11 BlockActivation targets
(6, 5 and 0 per cell), 9 activation controls (read only), 13 furniture references, 12 RemoveKeyword targets (4 per
cell, 5 distinct keywords), each with a control keyword its base lacks (2 distinct). Three inhabited cells: 26 actors
(10, 8 and 8) and 56 furniture references (17, 24 and 15). One form ID with no record; one furniture reference of the
first cell as the reference that is not an actor.

## K4: the known cases

Reads: at the save's place, ActivationSet of the player (unblock), KeywordRemove of the player (the first target's
keyword), Activation and Furniture of the form ID with no record; in the first cell, SitState of the furniture
reference. Each is known to answer `none` (the probe refuses the player and a missing form, and a furniture reference
is not an actor). Inside the cells: every Activation read in a cell that landed is known to read the reference loaded;
the first KeywordRemove of each row is known to read `before` and `base` as the base's own keywords (1 for a target, 0
for a control), from `vm_keyword_records_v1` (supported).

Decision: K4 **agrees** when every answered known case agrees and the save's place rows all answered; **disagrees**
when one does not; **incomplete** otherwise. The four rules below are judged only when K4 agrees; otherwise each is
`open`, with the outcomes they would have had reported beside.

## vm_activation_blocked_state_v1

Rule: IsActivationBlocked answers the first argument of the run's last BlockActivation on the reference, false before
any.

Rows: a target is read unblocked (Activation), blocked (ActivationSet 1, its before and after), read again, unblocked
(ActivationSet 0, its before and after) and read again; a control is read at the same three times. A target is judged
when all its reads answered in a cell that landed; it agrees when the seven values are 0, 0, 1, 1, 1, 0, 0. A control
is judged when its three reads answered; it agrees when all are 0.

Decision: **supports** when every judged row agrees with at least 8 targets and 8 controls judged; **contradicts**
when one disagrees (its role reported); **open** otherwise. Reported: how many targets read unblocked at the end.

## vm_keyword_runtime_v1 (its RemoveKeyword half)

Rule: after RemoveKeyword(k) on an object, HasKeyword(k) answers false on that object, whether or not its base carries
the keyword, and the change lasts.

Rows: a target (the base carries the keyword) is judged when its two KeywordRemove calls answered in a cell that
landed; it agrees when the reference reads without the keyword right after the first call and before and after the
second. A control (a keyword the base lacks) is judged when its call answered; it agrees when the reference reads
without the keyword after.

Decision: **supports** when every judged row agrees with at least 8 targets and 8 controls judged; **contradicts**
when one disagrees; **open** otherwise. Reported, not judged: the base's own HasKeyword after each change.

## vm_sit_state_v1

Rule: GetSitState answers 3 while the actor sits in a furniture reference and 0 otherwise (the transitional values
are not modelled).

Rows: the player at the save's place (one read) and each listed actor of the inhabited cells (two reads, before and
after the cell's Furniture reads). An actor is judged when both reads answered with the same state and the same
furniture reference and its pose names the cell (the cell landed); the player's row when it answered. It agrees when
the state is 3 with a furniture reference named (GetFurnitureReference) or 0 without one.

Decision: **supports** when every judged row agrees with at least 3 sitting and 3 not sitting; **contradicts** when
one disagrees; **open** otherwise. Reported: the count of each state judged, rows not judged and why.

## vm_furniture_in_use_v1 (without the player sitting)

Rule: IsFurnitureInUse answers true exactly while someone sits in the furniture reference, false otherwise; the
reserved argument changes nothing.

Rows: every furniture reference of an empty cell, judged when it answered loaded in a cell that landed, agrees when
both reads (reservations counted, then ignored) are 0. A furniture reference of an inhabited cell named by a judged
sitting actor of that cell, judged when it answered loaded, agrees when both reads are 1. The inhabited cells' other
furniture references are reported (how many read in use), not judged: an actor not listed may use them.

Decision: **supports** when every judged row agrees with at least 8 empty rows and 3 occupied rows judged;
**contradicts** when one disagrees; **open** otherwise. Reported: the rows where the two reads differ.

## Reported, never judged

The player's rads when each cell lands and when its reads end, the player's health, the level at the start and the
end, rows not judged and why. When a cell's first rads read (on landing) is above 50, that read and every later row
of the run are marked "read under radiation" in the report, so a lost load is explained at once; the mark changes no
judgement.

## What each outcome means

- On Linux: `observed` under Proton, to be decided on native Windows with the same rows.
- On native Windows: supports confirms the rule at these points; contradicts refutes it as written, the disagreeing
  rows by role. A failed run is not judged.
