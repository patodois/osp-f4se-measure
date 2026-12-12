# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF3 (docs/cf3.md): confirmation batch 3, the player's movement. M1's ground speeds and camera at rest are set as
predictions before this run, at points M1 never read (other keys, other hold times, other places on the floor and
headings), and the jump and a drop from rest are measured with their analysis fixed in advance (gravity is not
settled by M1). The predictions, tolerances and decision rules are fixed in docs/cf3-preregistration.md, whose
SHA-256 is pinned here (PREREGISTRATION_SHA256) and checked by the harness before any launch.

No record is named here and no private input is used: the player reference is the plugin's documented request
value, the keys are physical scancodes, the headings are console angles in degrees and the drop height is a console
position. M1's mechanisms only: node dumps with the console open (the world paused), timed key holds on native
Windows, a Caps Lock tap between two dumps, the jump key; plus `player.setpos z` (allowed since E1's list) for the
drops.
"""
import hashlib
import json
import math

VERSION = 1
PREREGISTRATION = "docs/cf3-preregistration.md"
PREREGISTRATION_SHA256 = "2b395f88e9ed843fb33ed19647845aee15123e9f9cd6314c30013ae95ed6f193"
PLAYER = "00000014"
W, A, S, D = 0x11, 0x1E, 0x1F, 0x20
SPACE, CAPS_LOCK, LEFT_CTRL = 0x39, 0x3A, 0x1D
# A key set, and where the rule expects it to move the player relative to the heading (clockwise degrees; M1's
# forward segments moved along the heading exactly). The bearing is reported, not judged.
KEYS = {"forward": [W], "back": [S], "left": [A], "right": [D], "forward_right": [W, D]}
OFFSET = {"forward": 0, "back": 180, "left": 270, "right": 90, "forward_right": 45}
DIRECTIONS = ("forward", "back", "left", "right")
# Hold times M1 never used (M1: 0.75, 1.5, 2.25 and 3.0 s). The longest run (about 1,010 units) stays within the
# 1,087 units M1 version 2 ran unblocked away from the save's spot.
HOLDS = {"run": (1.0, 1.6, 2.2, 2.8), "walk": (1.25, 2.0, 2.75, 3.5)}
SHORT_HOLDS = (0.25, 0.5)
DIAGONAL_HOLDS = (1.5, 2.5)
SNEAK_HOLDS = (1.5, 2.5)
# Each pair goes away first along bearing 180 or 270 (M1 version 2 found obstacles about 240 units ahead of the
# save's spot at bearings 0 and 90) and comes back along the opposite bearing.
OUT_BEARINGS = (180, 270)
BEFORE_MS, AFTER_MS = 1000, 1500          # M1's pauses around a hold
REST_MS = 3000                           # still, with the console closed, before a camera dump
TAP = dict(press_s=0.1, before_ms=1000, after_ms=1000)
# The pause after the jump key comes up (M1: 0.05 to 0.8 by 0.15); the sample's time runs from the key down to the
# console key down, about 0.13 to 0.70 s here, where M1 found the player in the air.
JUMP_DELAYS = (0.0, 0.07, 0.14, 0.21, 0.28, 0.36, 0.42, 0.49, 0.56)
JUMP_REPEATS = 2
JUMP_SETTLE_MS, JUMP_PRESS_S = 2000, 0.1
# The drop: the player put at z = DROP_Z (the save's floor is at z 0 to 0.13 in M1's four dumps; the jumps just
# before rise about 82 units at the same spot, so the capsule fits there), then the console closed without the
# harness's usual pause after a console key (`quick_close`) and opened again after the delay. The sample's time runs
# from the closing key down to the opening one: the console key's own 0.15 s hold plus the delay, about 0.21 to
# 0.37 s (a fall of 80 units at 1,122.6 units/s^2 ends after about 0.39 s). The shortest delay leaves 0.06 s (two frames or more) between the console key's release and its next press,
# so the game sees both; a missed press would send the batch name's letters to the game as movement keys.
DROP_Z = 80
DROP_DELAYS = (0.06, 0.08, 0.10, 0.12, 0.14, 0.16, 0.18, 0.20, 0.22)
DROP_REPEATS = 3
CONSOLE_KEY_S = 0.15      # the harness holds the console key 0.15 s (run_experiment.Console.action)
LAND_MS = 2000
REST_HEADINGS = dict(rest_start=45, rest_a=135, rest_b=225, rest_c=315, rest_d=20, rest_end=200)

# The predictions (docs/cf3-preregistration.md). The speeds are the walk and run words of the player's default
# movement-type record (MOVT SPED, f32), the same in its four directions; M1 v2 fitted 92.555 and 373.740.
PREDICTED = dict(walk=92.55000305175781, run=372.9800109863281, eye=120.48594, near=15.0, far=12000.0)
TOLERANCE = dict(per_keys=0.03, pooled=0.0125, eye=0.05, eye_horizontal=0.05, near=0.001, far=0.5)
MIN_DIRECTIONS = 3        # of 4 key directions judged, per gait, for a confirmation
MIN_EYE_DUMPS = 4         # of the 5 judged camera dumps
EYE_DUMPS = ("rest_start", "rest_a", "rest_b", "rest_c", "rest_d")
WALK_TAKEN = 0.5          # the walk block is judged only when its pooled slope is below half the run prediction
# Candidates written before the run for what is measured, never judged as rules here.
CANDIDATES = dict(
    gravity={"engine placeholder (9.81 x 69.99125)": 9.81 * 69.99125, "M1 v1 fit": 1122.6392116016973},
    apex={"jump height setting (90)": 90.0, "M1 v1 fit": 79.46508035396589},
    diagonal={"normalised (the gait's speed)": 1.0, "added (sqrt 2 x the gait's speed)": math.sqrt(2.0)},
    sneak_run={"sneaking movement type, run word": 205.0, "player sneak-melee type, run word": 30.0,
               "not sneaking (run)": PREDICTED["run"]},
    sneak_walk={"sneaking movement type, walk word": 90.0, "player sneak-melee type, walk word": 20.0,
                "not sneaking (walk)": PREDICTED["walk"]},
)
RULES = dict(walk="walk_speed_walk_movt_m1_v1", run="walk_speed_run_movt_m1_v1", eye="walk_eye_height_m1_v1",
             frustum="camera_frustum_near_far_m1_v1")


def _pairs(gait, key, holds, block):
    out = []
    for i, seconds in enumerate(holds):
        bearing = OUT_BEARINGS[i % 2]
        for leg, b in (("out", bearing), ("back", (bearing + 180) % 360)):
            out.append(dict(block=block, gait=gait, keys_name=key, keys=KEYS[key], seconds=seconds, leg=leg,
                            bearing_deg=b, heading_deg=(b - OFFSET[key]) % 360))
    return out


def make_design():
    blocks = []
    for gait in ("run", "walk"):
        segs = []
        for key in DIRECTIONS:
            segs += _pairs(gait, key, HOLDS[gait], gait)
        segs += [dict(s, block=gait + "_short") for s in _pairs(gait, "forward", SHORT_HOLDS, gait)]
        segs += [dict(s, block=gait + "_diagonal") for s in _pairs(gait, "forward_right", DIAGONAL_HOLDS, gait)]
        blocks.append(dict(name=gait, sneak=False, segments=segs))
    for gait in ("run", "walk"):
        segs = [dict(s, block="sneak_" + gait) for s in _pairs(gait, "forward", SNEAK_HOLDS, "sneak_" + gait)]
        blocks.append(dict(name="sneak_" + gait, sneak=True, segments=segs))
    n = 0
    for b in blocks:
        for s in b["segments"]:
            s["id"] = f"s{n:03d}"
            n += 1
    jumps = [dict(id=f"j{i:02d}", delay_s=d) for i, d in enumerate(x for _ in range(JUMP_REPEATS) for x in JUMP_DELAYS)]
    drops = [dict(id=f"d{i:02d}", delay_s=d) for i, d in enumerate(x for _ in range(DROP_REPEATS) for x in DROP_DELAYS)]
    design = dict(experiment="CF3", version=VERSION, player_form_id=PLAYER, blocks=blocks, jumps=jumps, drops=drops,
                  keys=KEYS, offsets=OFFSET, before_ms=BEFORE_MS, after_ms=AFTER_MS, rest_ms=REST_MS, tap=TAP,
                  jump_key=SPACE, jump_press_s=JUMP_PRESS_S, jump_settle_ms=JUMP_SETTLE_MS, drop_z=DROP_Z,
                  land_ms=LAND_MS, rest_headings=REST_HEADINGS, predicted=PREDICTED, tolerance=TOLERANCE,
                  min_directions=MIN_DIRECTIONS, min_eye_dumps=MIN_EYE_DUMPS, eye_dumps=list(EYE_DUMPS),
                  walk_taken=WALK_TAKEN, ground_dumps=dict(jump="rest_b", drop="rest_c"),
                  candidates=CANDIDATES, rules=RULES,
                  # The harness puts Caps Lock back as found after the run when a design taps it (M1 version 2).
                  toggle=dict(key=CAPS_LOCK, **TAP), sneak_key=LEFT_CTRL,
                  position_source="third_person root world translation of the player (node dumps)")
    design["sha256"] = design_digest(design)
    return design


def design_digest(design=None):
    """SHA-256 of the fixed design (everything but its own digest)."""
    design = design if design is not None else make_design()
    body = {k: v for k, v in design.items() if k != "sha256"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def steps(design):
    """Harness steps (experiment_core format, as M1's): node dumps with the console open, holds and taps with it
    closed. Every hold lies between two node dumps; a tap lies between a dump and the next segment's first dump."""
    player = design["player_form_id"]
    out = []

    def scene(name, kind="nodes", commands=("ospnodes",)):
        out.append(dict(scene=name, kind=kind, form_id=player, commands=list(commands)))

    def rest(name):
        # turned to a new heading, then still with the world running before the camera dump
        out.append(dict(commands=[f"player.setangle z {design['rest_headings'][name]}"]))
        out.append(dict(wait_ms=design["rest_ms"]))
        scene(name, "scene")

    def tap(key, name):
        t = design["tap"]
        out.append(dict(hold=[key], seconds=t["press_s"], name=name, before_ms=t["before_ms"],
                        after_ms=t["after_ms"]))

    def block(b):
        for s in b["segments"]:
            scene(s["id"] + "_before", "nodes", (f"player.setangle z {s['heading_deg']}", "ospnodes"))
            out.append(dict(hold=list(s["keys"]), seconds=s["seconds"], name=s["id"], before_ms=design["before_ms"],
                            after_ms=design["after_ms"]))
        scene(b["name"] + "_end")

    # The judged blocks first (speeds, then the camera dumps), then what is only measured: the jumps (M1's route),
    # the drops (a quick close of the console) and sneaking. A run that stops in the measured part keeps every dump
    # the judged rules use (docs/cf3-preregistration.md, "A run that stops").
    blocks = {b["name"]: b for b in design["blocks"]}
    rest("rest_start")
    block(blocks["run"])
    rest("rest_a")
    tap(design["toggle"]["key"], "caps_on")
    block(blocks["walk"])
    tap(design["toggle"]["key"], "caps_off")
    rest("rest_b")                                        # also the ground of the jumps
    for j in design["jumps"]:
        out.append(dict(hold=[design["jump_key"]], seconds=design["jump_press_s"], name=j["id"],
                        before_ms=design["jump_settle_ms"], after_ms=int(round(j["delay_s"] * 1000))))
        scene(j["id"] + "_air")
    out.append(dict(wait_ms=design["jump_settle_ms"]))   # the last jump lands
    rest("rest_c")                                        # also the floor of the drops
    for d in design["drops"]:
        out.append(dict(commands=[f"player.setpos z {design['drop_z']}"]))
        out.append(dict(wait_ms=int(round(d["delay_s"] * 1000)), quick_close=True))
        scene(d["id"] + "_air")
        out.append(dict(wait_ms=design["land_ms"]))
    rest("rest_d")
    tap(design["sneak_key"], "sneak_on")
    out.append(dict(wait_ms=design["rest_ms"]))
    scene("sneak_rest", "scene")
    block(blocks["sneak_run"])
    tap(design["toggle"]["key"], "sneak_caps_on")
    block(blocks["sneak_walk"])
    tap(design["toggle"]["key"], "sneak_caps_off")
    tap(design["sneak_key"], "sneak_off")
    rest("rest_end")
    out.append(dict(quit=True))
    return out


def segments(design):
    return [s for b in design["blocks"] for s in b["segments"]]


def expected_seconds(step_list, dump_s=7.0, batch_s=4.0, tap_s=None):
    """Game time the steps take on the bench, from M1's pace there: about 7 s a node dump batch with the console key
    and typing, about 4 s a batch without a dump, plus every wait, hold and pause."""
    total = 0.0
    for s in step_list:
        if "scene" in s:
            total += dump_s
        elif "commands" in s:
            total += batch_s
        elif "wait_ms" in s:
            total += s["wait_ms"] / 1000
        elif "hold" in s:
            total += s["before_ms"] / 1000 + s["seconds"] + s["after_ms"] / 1000
    return total


def describe(design=None):
    design = design or make_design()
    st = steps(design)
    return dict(segments=len(segments(design)), jumps=len(design["jumps"]), drops=len(design["drops"]),
                node_dumps=sum(s.get("kind") == "nodes" for s in st), scene_dumps=sum(s.get("kind") == "scene" for s in st),
                holds=sum("hold" in s for s in st), minutes=math.ceil(expected_seconds(st) / 60))


def speed_tolerance_simulation(trials=2000, seed=0, frame=0.033, hitch=0.01, truth=1.0):
    """The tolerance argument of docs/cf3-preregistration.md: a hold's effective length differs from the harness's
    key-down-to-key-up time by the game's frame phase at each end (uniform over one frame each), and now and then
    by a hitch (uniform within +-0.15 s); each key set is fitted as the analysis does (M1's residual rule excludes
    it otherwise) and the per-key-set and pooled relative errors are compared with the tolerances. `truth` scales the
    game's true speed against the prediction. Returns, per gait, the share of runs refuted (falsely when truth is 1)
    and the share inconclusive."""
    import numpy as np
    rng = np.random.default_rng(seed)
    out = {}
    for gait, intercept in (("walk", -2.0), ("run", -38.3)):
        v = PREDICTED[gait]
        x = np.repeat(np.array(HOLDS[gait]), 2)
        false = inconclusive = 0
        for _ in range(trials):
            fits, xs, ys, keys = [], [], [], []
            for k in range(len(DIRECTIONS)):
                e = rng.uniform(0, frame, len(x)) - rng.uniform(0, frame, len(x))
                e = e + (rng.random(len(x)) < hitch) * rng.uniform(-0.15, 0.15, len(x))
                y = v * truth * (x + e) + intercept
                m = np.c_[np.ones_like(x), x]
                b = np.linalg.lstsq(m, y, rcond=None)[0]
                if np.all(np.abs(y - m @ b) <= np.maximum(0.03 * y, 10.0)):
                    fits.append(b[1]); xs.append(x); ys.append(y); keys.append(k)
            if len(fits) < MIN_DIRECTIONS:
                inconclusive += 1
                continue
            pooled = pooled_slope([list(a) for a in xs], [list(a) for a in ys])
            if any(abs(f / v - 1) > TOLERANCE["per_keys"] for f in fits) or abs(pooled / v - 1) > TOLERANCE["pooled"]:
                false += 1
        out[gait] = dict(false_refutation=false / trials, inconclusive=inconclusive / trials)
    return out


def least_squares(rows, target):
    """Ordinary least squares in plain Python (the bench's Python has no numpy): returns the coefficients and the
    inverse of the normal matrix (None when singular)."""
    p = len(rows[0])
    m = [[sum(r[i] * r[j] for r in rows) for j in range(p)] + [1.0 if i == j else 0.0 for j in range(p)]
         + [sum(r[i] * t for r, t in zip(rows, target))] for i in range(p)]
    for c in range(p):
        pivot = max(range(c, p), key=lambda i: abs(m[i][c]))
        if abs(m[pivot][c]) < 1e-12:
            return None, None
        m[c], m[pivot] = m[pivot], m[c]
        f = m[c][c]
        m[c] = [v / f for v in m[c]]
        for i in range(p):
            if i != c and m[i][c]:
                g = m[i][c]
                m[i] = [a - g * b for a, b in zip(m[i], m[c])]
    return [m[i][-1] for i in range(p)], [m[i][p:2 * p] for i in range(p)]


def pooled_slope(xs, ys):
    """One slope over several key sets, each with its own intercept (least squares)."""
    rows, target = [], []
    for k, (x, y) in enumerate(zip(xs, ys)):
        for a, b in zip(x, y):
            row = [0.0] * len(xs) + [float(a)]
            row[k] = 1.0
            rows.append(row)
            target.append(float(b))
    return float(least_squares(rows, target)[0][-1])


def drop_spread_simulation(gravity, trials=2000, seed=0, frame=0.033, hitch=0.01, start=0.02):
    """The drop's spread in docs/cf3-preregistration.md: each sample's time is the harness's plus the frame phase at
    both console keys (and now and then a hitch up to 0.15 s late), from rest at DROP_Z with a constant start delay;
    the analysis's first fit (sqrt(2 x fall) against tau) on the samples above the floor. Returns the median and the
    relative standard deviation of the fitted gravity."""
    import numpy as np
    rng = np.random.default_rng(seed)
    taus = np.array([CONSOLE_KEY_S + d for _ in range(DROP_REPEATS) for d in DROP_DELAYS])
    out = []
    for _ in range(trials):
        e = rng.uniform(0, frame, len(taus)) - rng.uniform(0, frame, len(taus))
        e = e + (rng.random(len(taus)) < hitch) * rng.uniform(0, 0.15, len(taus))
        fall = 0.5 * gravity * np.clip(taus + e - start, 0, None) ** 2
        ok = (DROP_Z - fall > 2) & (fall > 0.5)
        if ok.sum() < 3:
            continue
        a = np.linalg.lstsq(np.c_[taus[ok], np.ones(ok.sum())], np.sqrt(2 * fall[ok]), rcond=None)[0][0]
        out.append(a * a)
    out = np.array(out)
    return dict(median=float(np.median(out)), relative_sd=float(out.std() / gravity), trials=len(out))
