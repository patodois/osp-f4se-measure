# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF23's analysis (docs/cf23.md, decision rules in docs/cf23-preregistration.md): PK1's reader and item arithmetic
(tools/analyze_pk1.py) on CF23's run, its six rules, the control's gate and the clearing doses reported. Usage:
analyze_cf23.py RUN; writes RUN/analysis-cf23.json."""
import hashlib
import json
import math
from pathlib import Path
import sys

import analyze_pk1 as A
import cf23_design as D
import pk1_design as P
from experiment_core import write_json

ROUNDINGS = dict(exact=lambda d: d, floor=math.floor, up=math.ceil)
ORDERS = ("descending", "ascending", "descending_ties_reversed", "multiply_first")


def ordered(es, order):
    """The engine's order (descending priority, ties ascending by perk and entry), and its alternatives."""
    if order == "descending":
        return sorted(es, key=lambda e: (-e["sort"][0],) + tuple(e["sort"][1:]))
    if order == "descending_ties_reversed":
        return sorted(es, key=lambda e: e["sort"], reverse=True)
    return A.ordered(es, order)


def apply(value, es, order, fn, av):
    for e in ordered(es, order):
        value = A.apply(value, [e], "ascending", fn, av)
    return value


def predictions(inputs, roles, variants, fn14_av, rounding="exact"):
    """Per candidate: (rate, duration, total), the total cut at RADS_RAISE (the clearing after the control reads the
    rads stop at 0); `variants` maps a name to dict(tabs, order, fn, mag, dur, rounding)."""
    it = inputs["item"]
    out = {}
    for name, v in variants.items():
        m = A.entries(inputs, roles, 29, v.get("tabs", "holder"), item=True) if v.get("mag", True) else []
        d = A.entries(inputs, roles, 30, v.get("tabs", "holder"), item=True) if v.get("dur", True) else []
        av = {"fn14_av": fn14_av}
        order = v.get("order", "descending")
        rate = apply(it["mag"], m, order, v.get("fn"), av)
        dur = ROUNDINGS[v.get("rounding", rounding)](apply(it["dur"], d, order, v.get("fn"), av))
        out[name] = dict(rate=rate, duration=dur, total=min(max(rate, 0) * max(dur, 0), D.RADS_RAISE))
    return out


def consumed(x):
    """The item's act line: added (count up by one) and used (back to the count before)."""
    a = (x or {}).get("act")
    try:
        return a is not None and len(a) == 4 and a[0] == "1" and int(a[2]) == int(a[1]) + 1 and int(a[3]) == int(a[1])
    except ValueError:
        return False


def read(run, name):
    """PK1's item read; a case whose rads never moved is read as a total of 0 when its item was consumed."""
    x, why = A.item_read(run, name)
    if why == "rads never moved" and consumed(x):
        r = run.read_of(name)
        if r.get("dur_av") is not None and (x["fn14_av"] is None or abs(x["fn14_av"] - r["dur_av"]) > 0.01):
            return x, "function 14's actor value was not read back at the asked value"
        x = dict(x, total=x["start"] - x["end"], never_moved=True)
        why = None
    return x, why


def item_case(run, name, roles, variants, gate, rounding="exact", skip=None):
    x, why = read(run, name)
    why = skip or gate or why or run.held_ok(name, roles)
    preds = predictions(run.inputs, roles, variants, (x or {}).get("fn14_av") or 0.0, rounding)
    c = A.case(None if x is None else x["total"], {k: v["total"] for k, v in preds.items()}, A.total_tol, None, why)
    c["read"] = x
    c["rates"] = {k: round(v["rate"], 4) for k, v in preds.items()}
    c["durations"] = {k: round(v["duration"], 4) for k, v in preds.items()}
    if "fits" in c and x.get("slope") is not None:
        c["fits"] = [k for k in c["fits"] if preds[k]["duration"] < 1 or
                     abs(-x["slope"] - preds[k]["rate"]) <= A.SLOPE_REL * max(abs(preds[k]["rate"]), 1)]
    return c


def clear_end(run, name):
    tr = run.tracks.get(name + "_clear")
    s = A.series(tr, "rads") if tr else []
    return round(s[-1][1], 4) if s else None


def gate_of(run):
    """The control: the item alone removed its 60 a second for 5 s (total within PK1's tolerance), and its clearing
    ended within CLEAR_END of 0 (the rads stop at 0)."""
    x, why = A.item_read(run, D.CONTROL)
    it = run.inputs["item"]
    want = min(it["mag"] * it["dur"], D.RADS_RAISE)
    end = clear_end(run, D.CONTROL)
    out = dict(control=x, expected_total=want, clear_end=end)
    if why or abs(x["total"] - want) > A.total_tol(want):
        out["fails"] = "the control did not remove the item's total (" + (why or f"{x['total']:.3f}") + ")"
    elif end is None or abs(end) > D.CLEAR_END:
        out["fails"] = "the clearing after the control did not end at 0 (the rads may not stop at 0)"
    return out


def verdict_duration(cases):
    """The duration entry point: confirmed when every judged case fits only applied models (the rounding of a duration
    that is not whole seconds is reported: the engine leaves it open)."""
    v = A.verdict(cases, "applied", ("applied_floor", "applied_up", "none"))
    common = set(v.get("fit_by_every_case", []))
    applied = {"applied", "applied_floor", "applied_up"}
    if v["verdict"] in ("confirmed", "corrected", "inconclusive") and common and common <= applied:
        v.update(verdict="confirmed", rounding=sorted(common))
        v.pop("model", None)
        v.pop("reason", None)
    return v


def rules(run):
    i = run.inputs
    g = gate_of(run)
    gate = g.get("fails")
    C = {}

    def add(rule, name, c):
        C.setdefault(rule, {})[name] = c

    mag = {"applied": {}, "none": {"mag": False}}
    add(D.RULES["magnitude"], "item_mag_1", item_case(run, "item_mag_1", ["mag_1"], mag, gate))
    add(D.RULES["magnitude"], "item_mag_4", item_case(run, "item_mag_4", ["mag_4"], mag, gate))
    fn2 = {"add": {}, "set": {"fn": {2: "set"}}, "multiply": {"fn": {2: "multiply"}}, "none": {"mag": False, "dur": False}}
    add(D.RULES["add"], "item_mag_1", item_case(run, "item_mag_1", ["mag_1"], fn2, gate))
    add(D.RULES["add"], "item_mag_4", item_case(run, "item_mag_4", ["mag_4"], fn2, gate))
    dur = {"applied": {}, "applied_floor": {"rounding": "floor"}, "applied_up": {"rounding": "up"},
           "none": {"dur": False}}
    add(D.RULES["duration"], "item_dur_1", item_case(run, "item_dur_1", ["dur_1"], dur, gate))
    add(D.RULES["tab"], "item_mag_12", item_case(run, "item_mag_12", ["mag_1", "mag_2"],
                                                 {"holder": {}, "ignored": {"tabs": "ignored"}}, gate))
    orders = {o: {"order": o} for o in ORDERS}
    for name, roles in (("item_mag_4_mul", ["mag_4", "mag_mul"]), ("item_mag_1_mul", ["mag_1", "mag_mul"])):
        add(D.RULES["order"], name, item_case(run, name, roles, orders, gate))
    out = {}
    for key, engine, others in (("magnitude", "applied", ("none",)), ("add", "add", ("set", "multiply", "none")),
                                ("tab", "holder", ("ignored",)), ("order", "descending", ORDERS[1:])):
        out[D.RULES[key]] = A.verdict(C[D.RULES[key]], engine, others)
    vd = verdict_duration(C[D.RULES["duration"]])
    out[D.RULES["duration"]] = vd
    # Function 14 on the duration, at the rounding the duration case settled (one model), else left out.
    r = vd.get("rounding") or []
    rounding = {"applied": "exact", "applied_floor": "floor", "applied_up": "up"}.get(r[0]) if len(r) == 1 else None
    fn14 = {"one_plus": {}, "times": {"fn": {14: "times"}}, "plus": {"fn": {14: "plus"}}, "none": {"dur": False}}
    for name in ("item_dur_av_0", "item_dur_av_50"):
        add(D.RULES["fn14"], name, item_case(run, name, ["dur_av"], fn14, gate, rounding or "exact",
                                             None if rounding else "the duration's rounding is not settled"))
    out[D.RULES["fn14"]] = A.verdict(C[D.RULES["fn14"]], "one_plus", ("times", "plus", "none"))
    out[D.RULES["fn14"]]["rounding"] = rounding
    reported = dict(gate=g, clear_ends={c[0]: clear_end(run, c[0]) for c in D.CASES})
    return out, reported


def cell(run, name, raise_way, use):
    """Part R's cell, reported (never judged): the rads the use met, their highest and last value in its track, the fall
    and its rate while the item's effect was read on, whether the item was used (the probe's count line, or the item's
    count at the track's end for the console's use), the raise's doses consumed, the clearing's end."""
    tr = run.tracks.get(name)
    out = dict(raise_way=raise_way, use=use)
    if not tr:
        return dict(out, read=None, reason="the use's track was not answered")
    s = A.series(tr, "rads")
    if not s:
        return dict(out, read=None, reason="no rads in the use's track")
    vals = [v for _, v in s]
    k = max(range(len(vals)), key=vals.__getitem__)
    on = [p["t"] for p in tr["points"] if p.get("kind") == "me" and p.get("has") == 1]
    off = [p["t"] for p in tr["points"] if p.get("kind") == "me" and p.get("has") == 0]
    low = min(vals[k:])
    t_low = next(t for t, v in s[k:] if v == low)       # the rate stops where the rads reach their lowest
    rate = A.slope(s, on[0], min(on[-1], t_low)) if on else None
    acts = [a["result"] for a in tr["acts"] if a["n"] == 1]
    out.update(start=round(vals[0], 4), highest=round(vals[k], 4), highest_t=round(s[k][0], 3),
               lowest_after=round(low, 4), lowest_t=round(t_low, 3), end=round(vals[-1], 4),
               fall=round(vals[k] - low, 4), effect_on=[round(on[0], 3), round(on[-1], 3)] if on else None,
               effect_reads=dict(on=len(on), off=len(off)), rate_while_on=None if rate is None else round(-rate, 4),
               end_count=(tr.get("end") or {}).get("count"))
    if use == "U1":
        out["used"] = bool(acts) and consumed(dict(act=acts[0]))
        out["act"] = acts[0] if acts else None
    else:
        out["used"] = out["end_count"] == 0     # the console's additem of one, then equipitem: none left
    doses = [x for x in run.reads if x.get("case", "").startswith(name + "_dose")]
    if doses:
        used = [consumed(dict(act=next((a["result"] for a in (run.tracks.get(x["case"]) or {}).get("acts", [])
                                         if a["n"] == 1), None))) for x in doses]
        out["doses"] = dict(asked=len(doses), consumed=sum(used))
    out["clear_end"] = clear_end(run, name)
    out["lowered"] = out["fall"] > 1.0 and bool(on)
    return out


def pilot(run):
    """Part R: every cell, in the design's order, with the rads the run began with."""
    start = run.tracks.get("start")
    cells = {r + u: cell(run, r + u, r, u) for r in D.RAISES for u in D.USES}
    return dict(start_rads=(A.series(start, "rads") or [(0, None)])[-1][1] if start else None,
                item=dict(rate=run.inputs["item"]["mag"], seconds=run.inputs["item"]["dur"]), cells=cells,
                lowered=sorted(k for k, c in cells.items() if c.get("lowered")))


def analyse(run, write=True):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): EfTrack with the hit counter's actor values, AddPerk "
                         "and RemovePerk by the probe; PK1's item arithmetic (tools/analyze_pk1.py); decision rules "
                         "in docs/cf23-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    if not (run / "probe.log").is_file():
        result.update(probe_log=None, reason="no probe log in the run")
    else:
        r = A.Run(run)
        result["probe_log"] = dict(sha256=hashlib.sha256(r.log_bytes).hexdigest(), bytes=len(r.log_bytes),
                                   calls=len(r.reads), answered=sum(1 for x in r.reads if r.found.get(x["tag"])))
        if e["part"] == "R":
            result["route_pilot"] = pilot(r)
            result["method"] += "; part R, the route pilot, reported and never judged (docs/cf23-route-pilot-preregistration.md)"
        else:
            result["verdicts"], result["reported"] = rules(r)
        result["last_answered"] = A.last_answered(r)
    if write:
        write_json(run / "analysis-cf23.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf23.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    g = (a.get("reported") or {}).get("gate") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    if a["part"] == "R":
        rp = a.get("route_pilot") or {}
        print(f"CF23 part R (pilot, not judged): {p.get('answered')} of {p.get('calls')} probe calls answered; the item "
              f"lowered the rads in {rp.get('lowered')}")
        return 0
    print(f"CF23 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; control "
          f"{'held' if g and not g.get('fails') else 'failed: ' + str(g.get('fails'))}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
