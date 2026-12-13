; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling papyrus/osp_probe.psc
; with Caprica; it declares only what the probe calls. Written from the public Creation Kit wiki (sources
; per line; the live site sits behind a browser check, so each page was read from its Wayback Machine copy,
; date given). The editor-only flag Hidden of the wiki's definition line is left out (no flags file).
; Nothing here is copied from a vendor or script-extender source file. The game runs its own script
; of this name; this file is never installed.
; https://falloutck.uesp.net/wiki/ScriptObject_Script (copy 2024-12-11): the native base of every script.
ScriptName ScriptObject Native

; For DM1 (docs/dm1.md), the hit and remote events, received by our own script papyrus/osp_hits.psc. Listed on
; ScriptObject_Script (copy 2024-12-11); each line here as that listing gives it, no defaults written.
; https://falloutck.uesp.net/wiki/RegisterForHitEvent_-_ScriptObject (copy 2024-12-07): "Registers this script to
; receive a single OnHit event matching the filters given to this function"; "Registration is removed after the first
; matching hit. You have to re-register to get another hit."
Function RegisterForHitEvent(ScriptObject akTarget, ScriptObject akAggressorFilter, Form akSourceFilter, Form akProjectileFilter, int aiPowerFilter, int aiSneakFilter, int aiBashFilter, int aiBlockFilter, bool abMatch) native
; https://falloutck.uesp.net/wiki/RegisterForRemoteEvent_-_ScriptObject (copy 2024-12-09): "Registers this script to
; receive the specified event from the source object whenever that source object receives the event"; the event name
; "must be a raw string literal". The page gives no return value; declared bool here because DM1's first pilot
; (2026-12-05) logged a type mismatch at both calls (the result assigned to an untyped temporary) with no return
; declared: the game's own error, not a vendor file, says the native returns a value. The return is ignored.
bool Function RegisterForRemoteEvent(ScriptObject akEventSource, ScriptEventName asEventName) native
; https://falloutck.uesp.net/wiki/OnHit_-_ScriptObject (copy 2024-09-28): "Event called when a target is hit by a
; weapon or projectile"; "This event only fires once"
Event OnHit(ObjectReference akTarget, ObjectReference akAggressor, Form akSource, Projectile akProjectile, bool abPowerAttack, bool abSneakAttack, bool abBashAttack, bool abHitBlocked, string apMaterial) native
; For the test profile (docs/tp.md): OnInit, listed on ScriptObject_Script (copy 2024-12-11, not fetched again for
; this change): "Event called when the script has been created and all its properties have been initialized"
Event OnInit() native
; For the probe's reads of quest script properties (docs/probe-reads.md). Listed among the member functions (not the
; "F4SE Member Functions") of ScriptObject_Script (copy 2024-12-11), each line as that listing gives it:
; https://falloutck.uesp.net/wiki/CastAs_-_ScriptObject (copy 2024-12-29): "Attempts to cast this script as a different
; script, but without adding a dependency on the calling script"; returns "The casted script, if possible, otherwise
; None"; "If the script doesn't exist, or isn't attached to the form in question the function will simply return None"
ScriptObject Function CastAs(string asScriptName) native
; GetPropertyValue, listed on ScriptObject_Script (copy 2024-12-11): "Obtains the value of a property on this script by
; name." (its own page has no Wayback Machine copy; what it does for a name the script does not declare is not given)
Var Function GetPropertyValue(string asPropertyName) native
