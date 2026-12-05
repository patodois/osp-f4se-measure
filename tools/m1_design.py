# SPDX-License-Identifier: MIT OR Apache-2.0
"""M1: the player's ground speed and jump, and the camera at rest (docs/m1.md).

No game record is named here: the player reference is the plugin's own
documented request value (docs/node-dump.md), the keys are physical scancodes
and the headings are console angles in degrees. The design is fixed in code so
that its hash, written in every plan, names the version that ran."""
import hashlib
import json

PLAYER = "00000014"
W, LEFT_SHIFT, SPACE, CAPS_LOCK = 0x11, 0x2A, 0x39, 0x3A
# Two key sets: the forward key alone, and with the left Shift held. Which one
# walks and which one runs is read from the speeds, not assumed.
GAITS = {"forward": [W], "forward_shift": [LEFT_SHIFT, W]}
DURATIONS = (0.75, 1.5, 2.25, 3.0)
AXES = ((0, 180), (90, 270))
JUMP_DELAYS = (0.05, 0.2, 0.35, 0.5, 0.65, 0.8)
JUMP_REPEATS = 2
BEFORE_MS, AFTER_MS, JUMP_SETTLE_MS, JUMP_PRESS_S = 1000, 1500, 2000, 0.1


# Version 2 (docs/m1.md, "Version 2"): the version-1 run showed obstacles about
# 240 units ahead of the save's spot at headings 0 and 90 (blocked pairs) and
# no speed difference with the left Shift held. Each pair now goes away first
# (180 then 0, 270 then 90) and returns, and the second key set is the forward
# key after one Caps Lock tap, tapped again after that set's last segment.
GAITS_V2 = {"forward": [W], "forward_after_caps_lock": [W]}
AXES_V2 = ((180, 0), (270, 90))
TOGGLE_V2 = dict(key=CAPS_LOCK, press_s=0.1, before_ms=1000, after_ms=1000, gaits=["forward_after_caps_lock"])
SAME_GAIT_MARGIN = 0.10


def make_design(version=2):
    if version == 2:
        return _design_v2()
    if version != 1:
        raise ValueError("M1 design versions: 1, 2")
    segments = []
    for gait in GAITS:
        for axis in AXES:
            for seconds in DURATIONS:
                for heading in axis:  # out and back: the player returns near the start
                    segments.append(dict(id=f"s{len(segments):03d}", gait=gait, keys=GAITS[gait],
                                         heading_deg=heading, seconds=seconds))
    jumps = [dict(id=f"j{len(segments)+i:03d}", delay_s=delay)
             for i, delay in enumerate(d for _ in range(JUMP_REPEATS) for d in JUMP_DELAYS)]
    design = dict(experiment="M1", version=1, player_form_id=PLAYER, gaits=GAITS, segments=segments,
                  jumps=jumps, before_ms=BEFORE_MS, after_ms=AFTER_MS, jump_settle_ms=JUMP_SETTLE_MS,
                  jump_key=SPACE, jump_press_s=JUMP_PRESS_S,
                  position_source="third_person root world translation of the player (schema-1 node dump)")
    design["sha256"] = hashlib.sha256(json.dumps(design, sort_keys=True).encode()).hexdigest()
    return design


def _design_v2():
    segments = []
    for gait in GAITS_V2:
        for axis in AXES_V2:
            for seconds in DURATIONS:
                for heading in axis:
                    segments.append(dict(id=f"s{len(segments):03d}", gait=gait, keys=GAITS_V2[gait],
                                         heading_deg=heading, seconds=seconds))
    jumps = [dict(id=f"j{len(segments)+i:03d}", delay_s=delay)
             for i, delay in enumerate(d for _ in range(JUMP_REPEATS) for d in JUMP_DELAYS)]
    design = dict(experiment="M1", version=2, player_form_id=PLAYER, gaits=GAITS_V2, segments=segments,
                  jumps=jumps, before_ms=BEFORE_MS, after_ms=AFTER_MS, jump_settle_ms=JUMP_SETTLE_MS,
                  jump_key=SPACE, jump_press_s=JUMP_PRESS_S, toggle=TOGGLE_V2,
                  same_gait_margin=SAME_GAIT_MARGIN,
                  position_source="third_person root world translation of the player (schema-1 node dump)")
    design["sha256"] = hashlib.sha256(json.dumps(design, sort_keys=True).encode()).hexdigest()
    return design


def steps(design):
    """Harness steps: a dump before every hold, one after the last.

    Dump k is taken with the console open (the world paused) after its batch
    turns the player to the heading of the hold that follows it; hold k runs
    between dump k and dump k+1, so dump k+1 is also the start of hold k+1."""
    player = design["player_form_id"]
    out = [dict(scene="rest_start", kind="scene", form_id=player, commands=["ospnodes"])]
    toggle = design.get("toggle")
    toggled = set(toggle["gaits"]) if toggle else set()
    def tap(name):
        return dict(hold=[toggle["key"]], seconds=toggle["press_s"], name=name,
                    before_ms=toggle["before_ms"], after_ms=toggle["after_ms"])
    state = False
    for segment in design["segments"]:
        out.append(dict(scene=segment["id"] + "_before", kind="nodes", form_id=player,
                        commands=[f"player.setangle z {segment['heading_deg']}", "ospnodes"]))
        if (segment["gait"] in toggled) != state:  # between two dumps; nothing moves
            state = not state
            out.append(tap("toggle_on" if state else "toggle_off"))
        out.append(dict(hold=list(segment["keys"]), seconds=segment["seconds"], name=segment["id"],
                        before_ms=design["before_ms"], after_ms=design["after_ms"]))
    out.append(dict(scene="segments_end", kind="nodes", form_id=player, commands=["ospnodes"]))
    if state:
        out.append(tap("toggle_off"))
    for jump in design["jumps"]:
        out.append(dict(hold=[design["jump_key"]], seconds=design["jump_press_s"], name=jump["id"],
                        before_ms=design["jump_settle_ms"], after_ms=int(round(jump["delay_s"]*1000))))
        out.append(dict(scene=jump["id"] + "_air", kind="nodes", form_id=player, commands=["ospnodes"]))
    out.append(dict(wait_ms=design["jump_settle_ms"]))  # the last jump lands before the camera dump
    out.append(dict(scene="rest_end", kind="scene", form_id=player, commands=["ospnodes"]))
    out.append(dict(quit=True))
    return out
