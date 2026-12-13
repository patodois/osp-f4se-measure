# SPDX-License-Identifier: MIT OR Apache-2.0
"""The walk gym's analysis (docs/tp5-protocol.md): writes analysis-tp.json in a run folder of the test profile.

First measurements only: every placement's rest point and how it settled, beside our walk model's prediction where
the builder's table has one, and the readings the protocol names per station (classes, never verdicts). Nothing is
better than `observed`, labelled test profile; a run whose cell check did not pass makes every reading `void`.
Called by analyze_tp.py for part W. usage: analyze_tp.py RUN"""
import json
import math
from pathlib import Path

from experiment_core import write_json
import tp_design as D
import analyze_tp as A

PLACED = 1.0          # units: the first read is the placement (x, y and z within this of where it was placed)
SETTLED = 0.5         # units: the reads at 3 s and 4 s differ by less than this
STRAIGHT = 0.5        # units: a fall is straight when x and y end within this of the placement
FLOOR = 2.0           # units: at the floor (or at a top) within this
MODEL_Z, MODEL_XY = 2.0, 4.0   # agreement with our walk model's rest point (reported, not judged)


def settle_of(line, read):
    """The settle line's numbers: placement read, heights over 4 s, end point, real seconds; None when malformed."""
    if not line or line[0] != "settle" or len(line) != 14:
        return None
    v = [D._number(w) for w in line[1:]]
    if None in v:
        return None
    at = read["at"]
    out = dict(first=v[0:3], heights=v[2:10], rest=[v[10], v[11], v[9]], seconds=v[12])
    out["placed"] = all(abs(a - b) <= PLACED for a, b in zip(v[0:3], at))
    out["settled"] = abs(v[9] - v[8]) < SETTLED
    out["moved_xy"] = round(math.hypot(v[10] - at[0], v[11] - at[1]), 3)
    if read.get("model"):
        m = read["model"]
        out["model"] = dict(rest=m, dz=round(v[9] - m[2], 3), dxy=round(math.hypot(v[10] - m[0], v[11] - m[1]), 3),
                            start=read.get("model_start"))
        out["model"]["agrees"] = abs(out["model"]["dz"]) <= MODEL_Z and out["model"]["dxy"] <= MODEL_XY
    return out


def fall_class(s, top, floor=D.FLOOR_TOP):
    """straight (through to the floor, x and y unchanged), pushed (to the floor, moved off the line), on_top (at the
    top), other."""
    z = s["rest"][2]
    if abs(z - top) <= FLOOR:
        return "on_top"
    if abs(z - floor) <= FLOOR:
        return "straight" if s["moved_xy"] < STRAIGHT else "pushed"
    return "other"


def analyse(run, plan, own):
    reads = plan["experiment"]["reads"]
    drops = []
    for r in reads:
        if r["question"] != "settle":
            continue
        line = (own.get(r["tag"]) or [None])[0]
        s = settle_of(line, r)
        drops.append(dict(label=r["label"], station=r["station"], repeat=bool(r.get("repeat")), at=r["at"],
                          read=s, **{k: r[k] for k in ("offset", "role", "phase", "top", "face") if k in r}))
    valid = [d for d in drops if d["read"] and d["read"]["placed"]]
    first = {d["label"]: d for d in valid if not d["repeat"]}
    out = dict(drops=drops, counts=dict(asked=len(drops), answered=sum(d["read"] is not None for d in drops),
                                        placed=len(valid), settled=sum(d["read"]["settled"] for d in valid)))
    # Model agreement over the table's rows.
    rows = [d for d in valid if not d["repeat"] and "model" in d["read"]]
    out["model"] = dict(compared=len(rows), agree=sum(d["read"]["model"]["agrees"] for d in rows),
                        differ=[d["label"] for d in rows if not d["read"]["model"]["agrees"]])
    # Ramps: holds (rests where placed) or slides, per angle; the steepest holding and the gentlest sliding angle.
    ramps = {}
    for d in valid:
        if d["station"] == "ramp" and not d["repeat"]:
            angle = int(d["label"][4:].split("_")[0])
            ramps.setdefault(angle, []).append("holds" if d["read"]["moved_xy"] < 4.0 else "slides")
    holding = [a for a, v in ramps.items() if all(x == "holds" for x in v)]
    sliding = [a for a, v in ramps.items() if any(x == "slides" for x in v)]
    out["ramps"] = dict(by_angle={str(a): ramps[a] for a in sorted(ramps)},
                        steepest_holding=max(holding) if holding else None,
                        gentlest_sliding=min(sliding) if sliding else None)
    # The wall: the capsule's radius bracketed by straight and pushed falls beside its face.
    wall = [d for d in valid if d["station"] == "wall"]
    for d in wall:
        d["class"] = fall_class(d["read"], d["top"])
    touched = [d["offset"] for d in wall if d["offset"] > 0 and d["class"] in ("pushed", "on_top")]
    clear = [d["offset"] for d in wall if d["offset"] > 0 and d["class"] == "straight"]
    pushed_to = [round(d["read"]["rest"][1] - d["face"], 3) for d in wall if d["offset"] > 0 and d["class"] == "pushed"]
    out["wall"] = dict(classes={d["label"]: d["class"] for d in wall}, radius_above=max(touched) if touched else None,
                       radius_at_most=min(clear) if clear else None, pushed_to=pushed_to,
                       consistent=not (touched and clear and max(touched) >= min(clear)))
    # The door's line and the boxes: whether something stops a fall there.
    door = [d for d in valid if d["station"] == "door"]
    for d in door:
        d["class"] = fall_class(d["read"], top=float("inf"))
    out["door"] = dict(classes={d["label"]: d["class"] for d in door},
                       reading=None if not door else ("blocks" if any(d["class"] != "straight" for d in door)
                                                      else "nothing_on_the_line"))
    boxes = {}
    for d in valid:
        if d["station"] == "box":
            c = fall_class(d["read"], d["top"])
            boxes[d["label"]] = dict(cls=c, collision=None if c == "other" else c != "straight")
    out["boxes"] = boxes
    out["toggles"] = []
    for r in reads:
        if r["question"] == "toggle":
            line = (own.get(r["tag"]) or [None])[0]
            after = next((l for l in own.get(next(x["tag"] for x in reads if x["question"] == "refafter"
                                                  and x["role"] == r["role"] and x["enable"] == r["enable"]), [])), None)
            out["toggles"].append(dict(enable=r["enable"], line=line, ref_disabled=after[4] if after and len(after) == 9 else None))
    # Repeats: the same placement late in the run.
    out["repeats"] = {}
    for d in valid:
        if d["repeat"] and d["label"] in first:
            a, b = first[d["label"]]["read"]["rest"], d["read"]["rest"]
            out["repeats"][d["label"]] = dict(dz=round(b[2] - a[2], 3), dxy=round(math.hypot(b[0] - a[0], b[1] - a[1]), 3))
    return out


def summary(result):
    c = result.get("walk", {}).get("counts", {})
    w = result.get("walk", {})
    if result.get("void"):
        return "readings void (cell check)"
    return (f"placements {c.get('placed')}/{c.get('asked')} settled {c.get('settled')}; model agrees "
            f"{w['model']['agree']}/{w['model']['compared']}; ramps hold up to {w['ramps']['steepest_holding']}, "
            f"slide from {w['ramps']['gentlest_sliding']}; wall radius ({w['wall']['radius_above']}, "
            f"{w['wall']['radius_at_most']}]; door {w['door']['reading']}; boxes "
            + str({k: v['collision'] for k, v in w['boxes'].items()}))
