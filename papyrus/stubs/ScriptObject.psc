; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/ScriptObject_Script (copy 2024-12-11): the native base of every script.
ScriptName ScriptObject Native

; For DM1 (docs/dm1.md), the hit and remote events, received by our own script papyrus/osp_hits.psc. Names and
; parameters from ScriptObject_Script (copy 2024-12-11), no defaults written; the notes are ours.
; https://falloutck.uesp.net/wiki/RegisterForHitEvent_-_ScriptObject (copy 2024-12-07): we use it to get one hit event
; for a target; the page says one registration serves one hit, so our script registers again after each.
Function RegisterForHitEvent(ScriptObject akTarget, ScriptObject akAggressorFilter, Form akSourceFilter, Form akProjectileFilter, int aiPowerFilter, int aiSneakFilter, int aiBashFilter, int aiBlockFilter, bool abMatch) native
; https://falloutck.uesp.net/wiki/RegisterForRemoteEvent_-_ScriptObject (copy 2024-12-09): we use it so that our script
; receives another object's events (death, lock changes); the event name is written as a literal in our calls. The
; page gives no return value; declared bool here because DM1's first pilot
; (2026-12-05) logged a type mismatch at both calls (the result assigned to an untyped temporary) with no return
; declared: the game's own error, not a vendor file, says the native returns a value. The return is ignored.
bool Function RegisterForRemoteEvent(ScriptObject akEventSource, ScriptEventName asEventName) native
; https://falloutck.uesp.net/wiki/OnHit_-_ScriptObject (copy 2024-09-28): the hit event our script counts, one per
; registration.
Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial) native
; For the test profile (docs/tp.md): OnInit, listed on ScriptObject_Script (copy 2024-12-11, not fetched again for
; this change): our test scripts use it to start once their properties are set.
Event OnInit() native
; For the probe's reads of quest script properties (docs/probe-reads.md). Names and parameters from the member
; functions (not the script extender's) of ScriptObject_Script (copy 2024-12-11); the notes are ours.
; https://falloutck.uesp.net/wiki/CastAs_-_ScriptObject (copy 2024-12-29): we use it to reach a script attached to a
; form by the script's name; the page says the answer is None when no such script is attached.
ScriptObject Function CastAs(string asScriptName) native
; GetPropertyValue, listed on ScriptObject_Script (copy 2024-12-11): we use it to read a named property of a script
; (its own page has no Wayback Machine copy; what it does for a name the script does not declare is not given).
Var Function GetPropertyValue(string asPropertyName) native
; For the probe's revision 3 (docs/probe-reads.md). GetState, listed among the member functions of ScriptObject_Script
; (copy 2024-12-11): we use it to read which state a script instance is in.
string Function GetState() native
