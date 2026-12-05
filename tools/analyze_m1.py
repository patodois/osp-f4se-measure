#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Analyse an M1 run: ground speed per key set, jump arc, camera at rest.

The decision rules are docs/m1.md, fixed before the first run; the thresholds
below are those rules and must not be tuned to a result. Positions are the
third-person root's world translation in the run's schema-1 dumps (the first
-person root is reported beside it as a cross-check); times are the harness's
monotonic clock (key down to key up for holds; jump key down to console key
down for the jump arc). Writes analysis-m1.json in the run folder."""
import argparse
import json
import math
from pathlib import Path

from analysis_common import fit
from experiment_core import write_json

LEVEL_DZ = 16.0            # |dz| allowed over a ground segment (units)
PAIR_TOLERANCE = (0.05, 10.0)  # out/back distances agree within 5 % + 10 units
ANTIPARALLEL_DEG = 170.0   # out and back displacements at least this far apart
MIN_PAIRS, MIN_DURATIONS = 3, 3
RESIDUAL = (0.03, 10.0)    # speed fit: every |residual| <= max(3 % of d, 10 units)
AIRBORNE = 2.0             # a jump sample counts when the feet are this far above the ground
MIN_AIR, MIN_AIR_DELAYS, AIR_RMS = 6, 4, 5.0
FIRST_PERSON_HORIZONTAL = 30.0  # camera within this horizontal distance of the root: first person
NEAR_TOLERANCE = 0.5       # frustum near word within 0.5 units of the window's 5
RULES = {"walk": ("walk_speed_walk_v1", 100.0), "run": ("walk_speed_run_v1", 350.0),
         "gravity": ("walk_gravity_v1", 9.81 * 69.99125), "eye": ("walk_eye_height_v1", 120.0)}
CONFIRM = {"walk": 0.05, "run": 0.05, "gravity": 0.05, "eye": 2.0}


def scalar(value):
    number = value.get("decimal") if isinstance(value, dict) else None
    return float(number) if type(number) in (int, float) and math.isfinite(number) else None


def root(dump, view):
    for row in dump.get("roots", []):
        if row.get("view") == view:
            nodes = (row.get("tree") or {}).get("nodes") or []
            if nodes and nodes[0].get("index") == 0 and nodes[0].get("parent_index") is None:
                return nodes[0]
    return None


def translation(node):
    if not node:
        return None
    values = [scalar(v) for v in (node.get("world") or {}).get("translation", [])]
    return values if len(values) == 3 and None not in values else None


def position(dump, view="third_person"):
    return translation(root(dump, view))


def load(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    events = [json.loads(line) for line in (run / "harness.jsonl").read_text().splitlines() if line.strip()]
    dumps = {}
    for path in run.glob("*.nodes.json"):
        dumps[path.name[:-len(".nodes.json")]] = json.loads(path.read_text())
    scenes = {}
    for path in run.glob("*.scene.json"):
        scenes[path.name[:-len(".scene.json")]] = json.loads(path.read_text())
    return plan, events, dumps, scenes


def holds(events):
    return {e["name"]: e for e in events if e.get("event") == "hold"}


def console_after(events, after_ns):
    """First console-open key press at or after a monotonic time."""
    opened = [e for e in events if e.get("event") == "console_open" and type(e.get("key_down_ns")) is int
              and e["key_down_ns"] >= after_ns]
    return min(opened, key=lambda e: e["key_down_ns"]) if opened else None


def angle(a, b):
    dot = a[0]*b[0] + a[1]*b[1]
    norm = math.hypot(*a) * math.hypot(*b)
    return math.degrees(math.acos(max(-1.0, min(1.0, dot / norm)))) if norm else None


def segments(design, events, dumps):
    held = holds(events)
    ids = [s["id"] for s in design["segments"]]
    rows = []
    for index, segment in enumerate(design["segments"]):
        before = dumps.get(segment["id"] + "_before")
        after_name = ids[index + 1] + "_before" if index + 1 < len(ids) else "segments_end"
        after = dumps.get(after_name)
        hold = held.get(segment["id"])
        row = dict(id=segment["id"], gait=segment["gait"], heading_deg=segment["heading_deg"],
                   requested_s=segment["seconds"], held_s=hold.get("held_s") if hold else None)
        start, end = (position(before) if before else None), (position(after) if after else None)
        first = [position(d, "first_person") if d else None for d in (before, after)]
        if start is None or end is None or row["held_s"] is None:
            row.update(accepted=False, reason="position or hold time missing")
            rows.append(row)
            continue
        delta = [end[i] - start[i] for i in range(3)]
        row.update(dx=delta[0], dy=delta[1], dz=delta[2], distance=math.hypot(delta[0], delta[1]))
        if None not in first:
            other = math.hypot(first[1][0]-first[0][0], first[1][1]-first[0][1])
            row["first_person_root_distance"] = other
        rows.append(row)
    # Out/back pairs: consecutive segments with the same gait, duration and axis.
    for out, back in zip(rows[0::2], rows[1::2]):
        reasons = []
        for row in (out, back):
            if "distance" not in row:
                reasons.append("missing")
            elif abs(row["dz"]) > LEVEL_DZ:
                reasons.append("not level")
            elif row["distance"] <= 0:
                reasons.append("no displacement")
        if not reasons:
            spread = abs(out["distance"] - back["distance"])
            if spread > PAIR_TOLERANCE[0] * max(out["distance"], back["distance"]) + PAIR_TOLERANCE[1]:
                reasons.append("out and back distances disagree (blocked)")
            separation = angle((out["dx"], out["dy"]), (back["dx"], back["dy"]))
            out["pair_angle_deg"] = back["pair_angle_deg"] = separation
            if separation is None or separation < ANTIPARALLEL_DEG:
                reasons.append("out and back not antiparallel")
        for row in (out, back):
            row.setdefault("accepted", not reasons)
            if reasons:
                row["accepted"] = False
                row.setdefault("reason", "; ".join(reasons))
    return rows


def speed(rows, gait):
    accepted = [r for r in rows if r["gait"] == gait and r.get("accepted")]
    durations = {r["requested_s"] for r in accepted}
    result = dict(gait=gait, accepted_segments=len(accepted), durations=sorted(durations),
                  planned_segments=sum(r["gait"] == gait for r in rows))
    if len(accepted) < 2 * MIN_PAIRS or len(durations) < MIN_DURATIONS:
        result.update(measured=False, reason="too few accepted out/back pairs or durations")
        return result
    model = fit([[1.0, r["held_s"]] for r in accepted], [r["distance"] for r in accepted])
    c, v = model["coefficients"]
    residual = model["max_abs_residual"]
    worst = max(abs(r["distance"] - (c + v * r["held_s"])) - max(RESIDUAL[0] * r["distance"], RESIDUAL[1])
                for r in accepted)
    result.update(speed_units_per_s=v, intercept_units=c, max_abs_residual=residual,
                  measured=worst <= 0,
                  reason=None if worst <= 0 else "a residual exceeds max(3 % of distance, 10 units)")
    return result


def jumps(design, events, dumps):
    held = holds(events)
    ground_dump = dumps.get("segments_end")
    ground = position(ground_dump) if ground_dump else None
    rows = []
    for jump in design["jumps"]:
        hold, dump = held.get(jump["id"]), dumps.get(jump["id"] + "_air")
        row = dict(id=jump["id"], requested_delay_s=jump["delay_s"])
        point = position(dump) if dump else None
        opened = console_after(events, hold["down_ns"]) if hold and type(hold.get("down_ns")) is int else None
        if point is None or opened is None or ground is None:
            row.update(used=False, reason="position, ground or timing missing")
        else:
            row.update(tau_s=(opened["key_down_ns"] - hold["down_ns"]) / 1e9, height=point[2] - ground[2],
                       horizontal=math.hypot(point[0] - ground[0], point[1] - ground[1]))
            row["used"] = row["height"] > AIRBORNE
            if not row["used"]:
                row["reason"] = "on the ground"
        rows.append(row)
    used = [r for r in rows if r.get("used")]
    result = dict(samples=rows, airborne=len(used), ground_z=ground[2] if ground else None)
    if len(used) < MIN_AIR or len({r["requested_delay_s"] for r in used}) < MIN_AIR_DELAYS:
        result.update(measured=False, reason="too few airborne samples or delays")
        return result
    model = fit([[1.0, r["tau_s"], r["tau_s"] ** 2] for r in used], [r["height"] for r in used])
    a, b, c = model["coefficients"]
    residual, rms = model["max_abs_residual"], model["rms_residual"]
    gravity = -2.0 * c
    apex = a - b * b / (4 * c) if c else None
    disc = b * b - 4 * c * a
    takeoff = ((-b + math.sqrt(disc)) / (2 * c)) if c and disc >= 0 else None
    result.update(gravity_units_per_s2=gravity, apex_height=apex, takeoff_tau_s=takeoff,
                  quadratic=dict(a=a, b=b, c=c), rms_residual=rms, max_abs_residual=residual,
                  measured=rms <= AIR_RMS and gravity > 0,
                  reason=None if rms <= AIR_RMS and gravity > 0 else "rms residual over 5 units or no fall")
    return result


def camera(scene):
    observed = ((scene.get("camera") or {}).get("camera") or {})
    feet = position(scene)
    lens = [scalar(v) for v in observed.get("frustum_left_right_top_bottom_near_far", [])]
    world = translation(dict(world=observed.get("world") or {}))
    row = dict(state_id=(scene.get("camera") or {}).get("state_id"),
               camera_complete=(scene.get("camera") or {}).get("complete"),
               frustum_near=lens[4] if len(lens) == 6 else None, frustum_far=lens[5] if len(lens) == 6 else None,
               world_fov=scalar((scene.get("camera") or {}).get("world_fov_raw") or {}),
               first_person_fov=scalar((scene.get("camera") or {}).get("first_person_fov_raw") or {}))
    if feet and world:
        row.update(offset=[world[i] - feet[i] for i in range(3)],
                   horizontal_offset=math.hypot(world[0] - feet[0], world[1] - feet[1]))
        row["first_person_by_offset"] = row["horizontal_offset"] <= FIRST_PERSON_HORIZONTAL
    return row


def verdict(key, value):
    rule, assumed = RULES[key]
    tolerance = CONFIRM[key] * assumed if key != "eye" else CONFIRM[key]
    return dict(rule=rule, assumed=assumed, measured=value,
                outcome="confirms" if abs(value - assumed) <= tolerance else "corrects")


def analyse(run):
    plan, events, dumps, scenes = load(run)
    design = plan["experiment"]["design"]
    rows = segments(design, events, dumps)
    gaits = {gait: speed(rows, gait) for gait in design["gaits"]}
    measured = sorted((g for g in gaits.values() if g["measured"]), key=lambda g: g["speed_units_per_s"])
    labels, same_gait = {}, None
    if len(measured) == 2:
        labels = {"walk": measured[0], "run": measured[1]}
        margin = design.get("same_gait_margin")  # version 2: two key sets this close are one gait
        if margin is not None:
            slow, fast = measured[0]["speed_units_per_s"], measured[1]["speed_units_per_s"]
            same_gait = fast - slow <= margin * fast
            if same_gait:
                labels = {}
    verdicts = {k: verdict(k, g["speed_units_per_s"]) | dict(keys=g["gait"]) for k, g in labels.items()}
    arc = jumps(design, events, dumps)
    if arc.get("measured"):
        verdicts["gravity"] = verdict("gravity", arc["gravity_units_per_s2"])
    cameras = {name: camera(scene) for name, scene in sorted(scenes.items())}
    eyes = [c["offset"][2] for c in cameras.values() if c.get("first_person_by_offset")]
    if eyes and len(eyes) == len(cameras):
        verdicts["eye"] = verdict("eye", sum(eyes) / len(eyes))
    nears = {c.get("frustum_near") for c in cameras.values()}
    near = dict(values=sorted(n for n in nears if n is not None),
                measured=len(nears) == 1 and None not in nears,
                rule="window_near_clip_assumed_v1", window_value=5.0, reference_frame_value=15.0)
    if near["measured"]:
        value = near["values"][0]
        verdicts["near"] = dict(rule=near["rule"], assumed=5.0, measured=value,
                                outcome="confirms" if abs(value - 5.0) <= NEAR_TOLERANCE else "corrects")
    analysis = dict(experiment="m1", design_sha256=design.get("sha256"), segments=rows, gaits=gaits,
                    gait_labels={k: g["gait"] for k, g in labels.items()}, same_gait=same_gait,
                    design_version=design.get("version"), jump=arc, cameras=cameras,
                    near_clip=near, verdicts=verdicts,
                    thresholds=dict(level_dz=LEVEL_DZ, pair_tolerance=PAIR_TOLERANCE,
                                    antiparallel_deg=ANTIPARALLEL_DEG, residual=RESIDUAL,
                                    airborne=AIRBORNE, air_rms=AIR_RMS,
                                    first_person_horizontal=FIRST_PERSON_HORIZONTAL, near=NEAR_TOLERANCE))
    write_json(Path(run) / "analysis-m1.json", analysis)
    return analysis


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args(argv)
    analysis = analyse(args.run)
    summary = dict(gaits={k: {f: v.get(f) for f in ("measured", "speed_units_per_s", "accepted_segments", "reason")}
                          for k, v in analysis["gaits"].items()},
                   jump={f: analysis["jump"].get(f) for f in ("measured", "gravity_units_per_s2", "apex_height",
                                                               "airborne", "reason")},
                   cameras=analysis["cameras"], verdicts=analysis["verdicts"])
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
