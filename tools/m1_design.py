# SPDX-License-Identifier: MIT OR Apache-2.0
"""M1: the player's ground speed and jump, and the camera at rest (docs/m1.md).

No game record is named here: the player reference is the plugin's own
documented request value (docs/node-dump.md), the keys are physical scancodes
and the headings are console angles in degrees. The design is fixed in code so
that its hash, written in every plan, names the version that ran."""
import hashlib
import json

PLAYER = "00000014"
W, LEFT_SHIFT, SPACE = 0x11, 0x2A, 0x39
# Two key sets: the forward key alone, and with the left Shift held. Which one
# walks and which one runs is read from the speeds, not assumed.
GAITS = {"forward": [W], "forward_shift": [LEFT_SHIFT, W]}
DURATIONS = (0.75, 1.5, 2.25, 3.0)
AXES = ((0, 180), (90, 270))
JUMP_DELAYS = (0.05, 0.2, 0.35, 0.5, 0.65, 0.8)
JUMP_REPEATS = 2
BEFORE_MS, AFTER_MS, JUMP_SETTLE_MS, JUMP_PRESS_S = 1000, 1500, 2000, 0.1


def make_design():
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


def steps(design):
    """Harness steps: a dump before every hold, one after the last.

    Dump k is taken with the console open (the world paused) after its batch
    turns the player to the heading of the hold that follows it; hold k runs
    between dump k and dump k+1, so dump k+1 is also the start of hold k+1."""
    player = design["player_form_id"]
    out = [dict(scene="rest_start", kind="scene", form_id=player, commands=["ospnodes"])]
    for segment in design["segments"]:
        out.append(dict(scene=segment["id"] + "_before", kind="nodes", form_id=player,
                        commands=[f"player.setangle z {segment['heading_deg']}", "ospnodes"]))
        out.append(dict(hold=list(segment["keys"]), seconds=segment["seconds"], name=segment["id"],
                        before_ms=design["before_ms"], after_ms=design["after_ms"]))
    out.append(dict(scene="segments_end", kind="nodes", form_id=player, commands=["ospnodes"]))
    for jump in design["jumps"]:
        out.append(dict(hold=[design["jump_key"]], seconds=design["jump_press_s"], name=jump["id"],
                        before_ms=design["jump_settle_ms"], after_ms=int(round(jump["delay_s"]*1000))))
        out.append(dict(scene=jump["id"] + "_air", kind="nodes", form_id=player, commands=["ospnodes"]))
    out.append(dict(wait_ms=design["jump_settle_ms"]))  # the last jump lands before the camera dump
    out.append(dict(scene="rest_end", kind="scene", form_id=player, commands=["ospnodes"]))
    out.append(dict(quit=True))
    return out
