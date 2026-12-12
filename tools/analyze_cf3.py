#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF3 analysis (docs/cf3.md): one run against the predictions fixed in docs/cf3-preregistration.md before it.

    python3 tools/analyze_cf3.py RUN

Judged (confirmed, refuted or inconclusive): the walk and run ground speeds in four key directions, and the camera's
height over the feet and its frustum's near and far words at rest. Measured, never judged (`observed` at best): the
drop's acceleration from rest, the jump's arc, the start of a hold (short holds), a diagonal and sneaking. Positions
are the player's third-person root in node dumps taken with the console open; times are the harness's monotonic
clock, as M1's. Writes RUN/analysis-cf3.json.
"""
import json
import math
from pathlib import Path
import sys

from analyze_m1 import angle, camera, console_after, holds, load, position, LEVEL_DZ, PAIR_TOLERANCE, \
    ANTIPARALLEL_DEG, RESIDUAL, AIRBORNE
from experiment_core import write_json
import cf3_design

ROBUST = (4.0, 3.0)      # a fall sample is set aside when its residual exceeds 4 x the median absolute one and 3 units
MIN_FALL, MIN_FALL_DELAYS, FALL_RMS = 10, 5, 3.0
MIN_JUMP, MIN_JUMP_DELAYS = 8, 5
CANDIDATE_TOLERANCE = 0.05   # a measured value "fits" a written candidate within 5 % (3 % for speeds)
GRAVITY_FLOOR = 0.01         # the drop's gravity fits a candidate within 2 standard errors of its fit, at least 1 %
SPEED_CANDIDATE_TOLERANCE = 0.03


def _lsq(features, outcomes):
    coef, inverse = cf3_design.least_squares([[float(v) for v in f] for f in features], [float(y) for y in outcomes])
    if coef is None:
        raise ValueError("singular fit")
    r = [y - sum(c * v for c, v in zip(coef, f)) for f, y in zip(features, outcomes)]
    dof = len(outcomes) - len(coef)
    s2 = sum(e * e for e in r) / dof if dof > 0 else None
    se = [math.sqrt(max(s2 * inverse[i][i], 0.0)) if s2 is not None else None for i in range(len(coef))]
    return [float(c) for c in coef], [float(v) for v in r], se


# ------------------------------------------------------------------------------------------------ ground speeds

def segment_rows(design, events, dumps):
    """M1's segment reading: displacement between a segment's dump and the next dump of its block; out/back pairs
    accepted by M1's rules (level, distances agree, antiparallel)."""
    held = holds(events)
    rows = []
    for b in design["blocks"]:
        ids = [s["id"] for s in b["segments"]]
        for i, s in enumerate(b["segments"]):
            after = ids[i + 1] + "_before" if i + 1 < len(ids) else b["name"] + "_end"
            start, end = (position(dumps[n]) if n in dumps else None for n in (s["id"] + "_before", after))
            hold = held.get(s["id"])
            row = dict(id=s["id"], block=s["block"], gait=s["gait"], keys_name=s["keys_name"], leg=s["leg"],
                       heading_deg=s["heading_deg"], expected_bearing_deg=s["bearing_deg"], requested_s=s["seconds"],
                       held_s=hold.get("held_s") if hold else None)
            if start is None or end is None or row["held_s"] is None:
                row.update(accepted=False, reason="position or hold time missing")
            else:
                d = [end[k] - start[k] for k in range(3)]
                row.update(dx=d[0], dy=d[1], dz=d[2], distance=math.hypot(d[0], d[1]),
                           bearing_deg=math.degrees(math.atan2(d[0], d[1])) % 360 if math.hypot(d[0], d[1]) else None)
            rows.append(row)
    for out, back in zip(rows[0::2], rows[1::2]):
        reasons = []
        for r in (out, back):
            if "distance" not in r:
                reasons.append("missing")
            elif abs(r["dz"]) > LEVEL_DZ:
                reasons.append("not level")
            elif r["distance"] <= 0:
                reasons.append("no displacement")
        if not reasons:
            if abs(out["distance"] - back["distance"]) > PAIR_TOLERANCE[0] * max(out["distance"], back["distance"]) \
                    + PAIR_TOLERANCE[1]:
                reasons.append("out and back distances disagree (blocked)")
            sep = angle((out["dx"], out["dy"]), (back["dx"], back["dy"]))
            out["pair_angle_deg"] = back["pair_angle_deg"] = sep
            if sep is None or sep < ANTIPARALLEL_DEG:
                reasons.append("out and back not antiparallel")
        for r in (out, back):
            if reasons:
                r["accepted"] = False
                r["reason"] = "; ".join(dict.fromkeys(reasons))
            else:
                r.setdefault("accepted", True)
    return rows


def line(rows):
    """distance = v x held + c over accepted rows: measured when two pairs over two hold times are accepted and every
    residual is within M1's rule (3 % of the distance or 10 units)."""
    ok = [r for r in rows if r.get("accepted")]
    out = dict(accepted_segments=len(ok), planned_segments=len(rows), hold_times=sorted({r["requested_s"] for r in ok}))
    if len(ok) < 4 or len(out["hold_times"]) < 2:
        return dict(out, judged=False, reason="fewer than two accepted pairs over two hold times")
    (c, v), res, se = _lsq([[1.0, r["held_s"]] for r in ok], [r["distance"] for r in ok])
    worst = max(abs(e) - max(RESIDUAL[0] * r["distance"], RESIDUAL[1]) for e, r in zip(res, ok))
    out.update(speed=v, speed_se=se[1], intercept=c, max_abs_residual=max(map(abs, res)), judged=worst <= 0,
               reason=None if worst <= 0 else "a residual exceeds max(3 % of distance, 10 units)")
    offsets = [((r["bearing_deg"] - r["heading_deg"]) + 180) % 360 - 180 for r in ok if r.get("bearing_deg") is not None]
    out["bearing_minus_heading_deg"] = [round(x, 3) for x in offsets]
    return out


def speed_rule(gait, rows, design):
    pred, tol = design["predicted"][gait], design["tolerance"]
    keys = {}
    for k in cf3_design.DIRECTIONS:
        keys[k] = line([r for r in rows if r["block"] == gait and r["keys_name"] == k])
        if keys[k]["judged"]:
            keys[k]["relative_error"] = keys[k]["speed"] / pred - 1
            keys[k]["within"] = abs(keys[k]["relative_error"]) <= tol["per_keys"]
    judged = [k for k in cf3_design.DIRECTIONS if keys[k]["judged"]]
    out = dict(rule=design["rules"][gait], predicted=pred, tolerance_per_keys=tol["per_keys"],
               tolerance_pooled=tol["pooled"], directions=keys, judged_directions=len(judged))
    if judged:
        xs = [[r["held_s"] for r in rows if r["block"] == gait and r["keys_name"] == k and r.get("accepted")] for k in judged]
        ys = [[r["distance"] for r in rows if r["block"] == gait and r["keys_name"] == k and r.get("accepted")] for k in judged]
        pooled = cf3_design.pooled_slope(xs, ys)
        out.update(pooled_speed=pooled, pooled_relative_error=pooled / pred - 1)
    if gait == "walk" and judged and out["pooled_speed"] >= design["walk_taken"] * design["predicted"]["run"]:
        # the Caps Lock tap did not take: the block ran; nothing about walking is judged
        return dict(out, verdict="inconclusive", refuted_by=[], reason="the walk block moved at least half the run "
                    "prediction: the Caps Lock tap did not take")
    wrong = [k for k in judged if not keys[k]["within"]]
    pooled_wrong = judged and abs(out["pooled_relative_error"]) > tol["pooled"]
    out["verdict"] = ("refuted" if wrong or pooled_wrong else
                      "confirmed" if len(judged) >= design["min_directions"] else "inconclusive")
    out["refuted_by"] = wrong + (["pooled"] if pooled_wrong else [])
    return out


def fits(value, candidates, tolerance):
    return [name for name, c in candidates.items() if value is not None and abs(value / c - 1) <= tolerance]


def nearest(value, candidates):
    return min(candidates, key=lambda name: abs(value / candidates[name] - 1)) if value is not None else None


def measured_speeds(rows, design, speed):
    """Short holds, the diagonal and sneaking: reported against the candidates written before the run."""
    out = {}
    for gait in ("run", "walk"):
        fwd = speed[gait]["directions"]["forward"]
        short = [r for r in rows if r["block"] == gait + "_short"]
        if fwd.get("judged"):
            for r in short:
                if "distance" in r:
                    r["residual_from_forward_line"] = r["distance"] - (fwd["intercept"] + fwd["speed"] * r["held_s"])
        out[gait + "_short"] = dict(segments=short, forward_line=dict(speed=fwd.get("speed"), intercept=fwd.get("intercept")))
        diag = line([r for r in rows if r["block"] == gait + "_diagonal"])
        if diag.get("speed") is not None:
            diag["ratio_to_gait_speed"] = diag["speed"] / design["predicted"][gait]
            diag["fits"] = fits(diag["ratio_to_gait_speed"], design["candidates"]["diagonal"], SPEED_CANDIDATE_TOLERANCE)
            diag["nearest"] = nearest(diag["ratio_to_gait_speed"], design["candidates"]["diagonal"])
        out[gait + "_diagonal"] = diag
        sneak = line([r for r in rows if r["block"] == "sneak_" + gait])
        sneak["fits"] = fits(sneak.get("speed"), design["candidates"]["sneak_" + gait], SPEED_CANDIDATE_TOLERANCE)
        sneak["nearest"] = nearest(sneak.get("speed"), design["candidates"]["sneak_" + gait])
        out["sneak_" + gait] = sneak
    return out


# ------------------------------------------------------------------------------------------------ camera

def camera_rule(design, scenes):
    pred, tol = design["predicted"], design["tolerance"]
    rows = {}
    for name in list(design["eye_dumps"]) + ["sneak_rest", "rest_end"]:
        if name not in scenes:
            rows[name] = dict(present=False)
            continue
        c = camera(scenes[name])
        c["present"] = True
        c["judged"] = name in design["eye_dumps"] and bool(c.get("camera_complete")) and "offset" in c
        if c["judged"]:
            c["eye_within"] = (abs(c["offset"][2] - pred["eye"]) <= tol["eye"]
                               and c["horizontal_offset"] <= tol["eye_horizontal"])
            c["frustum_within"] = (c.get("frustum_near") is not None and c.get("frustum_far") is not None
                                   and abs(c["frustum_near"] - pred["near"]) <= tol["near"]
                                   and abs(c["frustum_far"] - pred["far"]) <= tol["far"])
        rows[name] = c
    judged = [n for n in design["eye_dumps"] if rows[n].get("judged")]
    out = {}
    for key, rule, field in (("eye", design["rules"]["eye"], "eye_within"), ("frustum", design["rules"]["frustum"], "frustum_within")):
        wrong = [n for n in judged if not rows[n][field]]
        out[key] = dict(rule=rule, judged=len(judged), disagree=wrong,
                        verdict="refuted" if wrong else "confirmed" if len(judged) >= design["min_eye_dumps"] else "inconclusive")
    out["eye"].update(predicted=pred["eye"], tolerance=tol["eye"])
    out["frustum"].update(predicted=[pred["near"], pred["far"]], tolerance=[tol["near"], tol["far"]])
    out["dumps"] = rows
    return out


# ------------------------------------------------------------------------------------------------ drops and jumps

def drop_times(events, name):
    """World-run time of a drop sample: from the console key that closed the console after the drop's setpos batch
    to the one that opened it for the sample's dump (both key-down times of the harness)."""
    k = next((i for i, e in enumerate(events) if e.get("event") == "scene" and e.get("tag") == name), None)
    if k is None:
        return None
    opened = next((i for i in range(k, -1, -1) if events[i].get("event") == "console_open"), None)
    if opened is None:
        return None
    closed = next((i for i in range(opened, -1, -1) if events[i].get("event") == "console_closed"), None)
    if closed is None:
        return None
    a, b = events[closed].get("key_down_ns"), events[opened].get("key_down_ns")
    return (b - a) / 1e9 if type(a) is int and type(b) is int else None


def drops(design, events, dumps, scenes):
    floor_dump = scenes.get(design["ground_dumps"]["drop"])
    floor = position(floor_dump) if floor_dump else None
    top = float(design["drop_z"])
    samples = []
    for d in design["drops"]:
        name = d["id"] + "_air"
        p = position(dumps[name]) if name in dumps else None
        tau = drop_times(events, name)
        row = dict(id=d["id"], requested_s=d["delay_s"], tau_s=tau)
        if p is None or tau is None or floor is None:
            row.update(used=False, reason="position, floor or timing missing")
        else:
            row.update(z=p[2], fall=top - p[2], above_floor=p[2] - floor[2],
                       horizontal=math.hypot(p[0] - floor[0], p[1] - floor[1]))
            row["used"] = row["above_floor"] > AIRBORNE and row["fall"] > 0.5
            if not row["used"]:
                row["reason"] = "on the floor" if row["above_floor"] <= AIRBORNE else "not yet falling"
        samples.append(row)
    out = dict(samples=samples, floor_z=floor[2] if floor else None, top_z=top,
               height=top - floor[2] if floor else None, candidates=design["candidates"]["gravity"])

    def solve(rows):
        # sqrt(2 x fall) = sqrt(g) x (tau - tau0): a line in tau; g is the slope squared
        (b, a), _, se = _lsq([[1.0, r["tau_s"]] for r in rows], [math.sqrt(2 * r["fall"]) for r in rows])
        g, t0 = a * a, -b / a if a else None
        res = [r["z"] - (top - 0.5 * g * max(r["tau_s"] - t0, 0.0) ** 2) for r in rows]
        return dict(gravity=g, gravity_se=2 * abs(a) * se[1] if se[1] is not None else None, tau0_s=t0,
                    rms_residual=math.sqrt(sum(e * e for e in res) / len(res)), residuals=res)

    used = [r for r in samples if r.get("used")]
    if len(used) < 3:
        return dict(out, identified=False, reason="fewer than three falling samples")
    first = solve(used)
    mad = sorted(abs(e) for e in first["residuals"])[len(used) // 2]
    kept = [r for r, e in zip(used, first["residuals"]) if not (abs(e) > ROBUST[0] * mad and abs(e) > ROBUST[1])]
    second = solve(kept) if len(kept) >= 3 else first
    for r in used:
        r["set_aside"] = r not in kept
    ok = (len(kept) >= MIN_FALL and len({r["requested_s"] for r in kept}) >= MIN_FALL_DELAYS
          and second["rms_residual"] <= FALL_RMS and second["gravity"] > 0)
    out.update(first_fit={k: v for k, v in first.items() if k != "residuals"},
               fit={k: v for k, v in second.items() if k != "residuals"}, kept=len(kept), set_aside=len(used) - len(kept),
               identified=ok, reason=None if ok else "too few samples or delays, or rms residual over 3 units",
               fits=[name for name, c in design["candidates"]["gravity"].items()
                     if abs(second["gravity"] - c) <= max(2 * (second["gravity_se"] or 0.0), GRAVITY_FLOOR * c)],
               nearest=nearest(second["gravity"], design["candidates"]["gravity"]))
    return out


def jumps(design, events, dumps, scenes, gravity=None):
    ground_dump = scenes.get(design["ground_dumps"]["jump"])
    ground = position(ground_dump) if ground_dump else None
    held = holds(events)
    samples = []
    for j in design["jumps"]:
        hold, dump = held.get(j["id"]), dumps.get(j["id"] + "_air")
        p = position(dump) if dump else None
        opened = console_after(events, hold["down_ns"]) if hold and type(hold.get("down_ns")) is int else None
        row = dict(id=j["id"], requested_delay_s=j["delay_s"])
        if p is None or opened is None or ground is None:
            row.update(used=False, reason="position, ground or timing missing")
        else:
            row.update(tau_s=(opened["key_down_ns"] - hold["down_ns"]) / 1e9, height=p[2] - ground[2],
                       horizontal=math.hypot(p[0] - ground[0], p[1] - ground[1]))
            row["used"] = row["height"] > AIRBORNE
            if not row["used"]:
                row["reason"] = "on the ground"
        samples.append(row)
    used = [r for r in samples if r.get("used")]
    out = dict(samples=samples, airborne=len(used), ground_z=ground[2] if ground else None,
               apex_candidates=design["candidates"]["apex"])
    if len(used) < 3:
        return dict(out, identified=False, reason="fewer than three airborne samples")
    (a, b, c), res, se = _lsq([[1.0, r["tau_s"], r["tau_s"] ** 2] for r in used], [r["height"] for r in used])
    g = -2 * c
    out["free_fit"] = dict(gravity=g, gravity_se=2 * se[2] if se[2] is not None else None,
                           apex=a - b * b / (4 * c) if c else None, rms_residual=math.sqrt(sum(e * e for e in res) / len(res)),
                           max_abs_residual=max(map(abs, res)))
    out["identified"] = (len(used) >= MIN_JUMP and len({r["requested_delay_s"] for r in used}) >= MIN_JUMP_DELAYS
                         and g > 0)
    if gravity and gravity.get("identified"):
        gd, sd = gravity["fit"]["gravity"], gravity["fit"]["gravity_se"]
        (alpha, beta), res2, _ = _lsq([[1.0, r["tau_s"]] for r in used], [r["height"] + gd / 2 * r["tau_s"] ** 2 for r in used])
        ta = beta / gd
        out["with_drop_gravity"] = dict(gravity=gd, apex=alpha + beta * beta / (2 * gd), apex_tau_s=ta,
                                        rms_residual=math.sqrt(sum(e * e for e in res2) / len(res2)))
        sj = out["free_fit"]["gravity_se"]
        if sj is not None and sd is not None:
            out["consistent_with_drop"] = abs(g - gd) <= 3 * math.sqrt(sj * sj + sd * sd)
    apex = (out.get("with_drop_gravity") or out["free_fit"])["apex"]
    out["apex_fits"] = fits(apex, design["candidates"]["apex"], CANDIDATE_TOLERANCE)
    return out


# ------------------------------------------------------------------------------------------------ whole run

def analyse(run):
    run = Path(run)
    plan, events, dumps, scenes = load(run)
    e = plan["experiment"]
    design = e["design"]
    rows = segment_rows(design, events, dumps)
    speed = {g: speed_rule(g, rows, design) for g in ("walk", "run")}
    cam = camera_rule(design, scenes)
    fall = drops(design, events, dumps, scenes)
    arc = jumps(design, events, dumps, scenes, fall)
    verdicts = {design["rules"][g]: speed[g]["verdict"] for g in ("walk", "run")}
    verdicts[design["rules"]["eye"]] = cam["eye"]["verdict"]
    verdicts[design["rules"]["frustum"]] = cam["frustum"]["verdict"]
    outcome = json.loads((run / "result.json").read_text()) if (run / "result.json").is_file() else {}
    stopped_early = outcome.get("success") is False and design["ground_dumps"]["jump"] not in scenes
    if stopped_early:
        # a run that stops before the camera dump after the walk block is not judged (docs/cf3-preregistration.md)
        verdicts = {rule: "not judged" for rule in verdicts}
    result = dict(experiment="cf3", design_sha256=design.get("sha256"), design_version=design.get("version"),
                  run_succeeded=outcome.get("success"), run_failure=outcome.get("failure"), stopped_early=stopped_early,
                  preregistration_sha256=e.get("preregistration_sha256"), verdicts=verdicts,
                  speeds=speed, camera=cam, measured=dict(drop=fall, jump=arc, **measured_speeds(rows, design, speed)),
                  segments=rows,
                  thresholds=dict(level_dz=LEVEL_DZ, pair_tolerance=PAIR_TOLERANCE, antiparallel_deg=ANTIPARALLEL_DEG,
                                  residual=RESIDUAL, airborne=AIRBORNE, robust=ROBUST, fall_rms=FALL_RMS,
                                  gravity_fit=dict(standard_errors=2, floor=GRAVITY_FLOOR),
                                  candidate=CANDIDATE_TOLERANCE, speed_candidate=SPEED_CANDIDATE_TOLERANCE))
    write_json(run / "analysis-cf3.json", result)
    return result


def summary_line(a):
    d, j = a["measured"]["drop"], a["measured"]["jump"]
    g = (d.get("fit") or {}).get("gravity")
    sp = {k: round(a["speeds"][k].get("pooled_speed") or float("nan"), 3) for k in ("walk", "run")}
    return (f"CF3: verdicts {a['verdicts']}; pooled speeds {sp}; drop gravity "
            f"{'%.1f' % g if g is not None else None} (identified {d.get('identified')}); jump free-fit gravity "
            f"{'%.1f' % j['free_fit']['gravity'] if j.get('free_fit') else None}")


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf3.py RUN")
    print(summary_line(analyse(argv[0])))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
