; SPDX-License-Identifier: MIT
; Copyright (c) 2026 patodois. Our own minimal signature stub for compiling the talk stage's test scripts
; (papyrus/test/osp_ts_*.psc) with Caprica; it declares only what they call. Written from memory of the Fallout 4
; Creation Kit wiki's Scene_Script (not fetched for this change). The game runs its own script of this name; this
; file is never installed.
ScriptName Scene extends Form Native

; Start: starts this scene (changes the game)
Function Start() native
; IsPlaying: whether this scene is playing
bool Function IsPlaying() native
