# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF11's analysis (docs/cf11-preregistration.md): writes analysis-cf11.json in a run folder.

- P (the pre-pass): the player's settled height at each land point, and the points that rest within Z_TOL of no
  candidate of any family (`excluded`). Nothing is judged.
- LT and LU: CF8's land rules (EX1's protocol B1 at e96fecf) at every point except those the pre-pass excluded. The
  pre-pass is the earliest P run (by its first harness event) in the same runs folder that ended well with the same
  design and input; `--prepass RUN` names it for a recount. With no such run nothing is judged.
- B: CF8's narrowed template reading at `m1` (the templated item's share of the value: the copy's value less the
  record value of every other form its listing holds; a copy whose listing holds a form the input does not value is
  not valid) and at `r1` (the copies' totals, CF7's reading).
Records appear by role, never by form ID or name.
usage: analyze_cf11.py [--prepass RUN_P] RUN | --across OUT.json RUN_LT RUN_LU"""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_cf7 import copy_read
from experiment_core import write_json
import cf11_design as D
import cf8_design as C8

NAME = "analysis-cf11.json"


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _nums(words, n):
    if not words or len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


def _agrees(value, z):
    return any(abs(z - v) <= C8.Z_TOL for v in (value if isinstance(value, tuple) else (value,)))


def _verdict(n, enough, wrong):
    return "refuted" if wrong else "confirmed" if n >= enough else "inconclusive"


# ---------------------------------------------------------------------------------------------------- land

def land_points(found, reads, inputs):
    """One row per land read: role, kind, whether the player was placed (x and y within XY_TOL), the settled height,
    each candidate's offset, and whether it rests at any candidate."""
    cells = {c["role"]: c for c in inputs["land"]["cells"]}
    rows, health, tour = [], [], []
    for r in reads:
        q = r.get("question")
        if q == "land":
            w = _line(found, r, "player")
            v = _nums(w, 3) if w and len(w) == 7 else None
            placed = v is not None and abs(v[0] - r["x"]) <= C8.XY_TOL and abs(v[1] - r["y"]) <= C8.XY_TOL
            row = dict(role=r["role"], kind=r["kind"], spacing=r.get("spacing", 0), placed=placed)
            if placed:
                c = D.land_candidates(cells[r["cell"]], r["x"], r["y"])
                row.update(z=v[2], c=c, at_any=D.at_any_candidate(c, v[2]))
            rows.append(row)
        elif q == "tour_cell":
            w = _line(found, r, "ask")
            tour.append(bool(w and len(w) == 3 and w[1] == "1"))
        elif q == "health":
            v = _nums(_line(found, r, "values"), 3)
            if v is not None:
                health.append(v[2])
    rep = dict(unplaced=[x["role"] for x in rows if not x["placed"]],
               tour_cells=dict(read=len(tour), agree=sum(tour)),
               health=dict(answered=len(health), lowest_fraction=min(health) if health else None,
                           under_full=sum(1 for h in health if h < 1.0)))
    return rows, rep


def judge(rows, excluded):
    """CF8's decision rules (EX1's B1 at e96fecf) at the placed points the pre-pass did not exclude."""
    pts = [x for x in rows if x["placed"] and x["role"] not in excluded]
    V = {}
    for rule, kind, key, alts in D.LAND_RULES + (D.REPORTED_LAND,):
        judged = [p for p in pts if p["kind"] == kind and D.separates(p["c"], key, alts)]
        ok = [p for p in judged if _agrees(p["c"][key], p["z"])]
        alt = [p for p in judged if p not in ok and any(_agrees(p["c"][a], p["z"]) for a in alts)]
        need = D.MIN["quads"] if kind == "quad" else D.MIN["spacing"] if alts == ("spacing124",) else D.MIN["vertices"]
        V[rule] = dict(verdict="refuted" if len(alt) >= 2 and len(alt) > len(ok) else
                       "confirmed" if len(ok) == len(judged) and len(judged) >= need else "inconclusive",
                       judged=len(judged), needed=need, agree=len(ok), alternative=len(alt),
                       neither=sorted(p["role"] for p in judged if p not in ok and p not in alt))
        if rule == D.REPORTED_LAND[0]:
            V[rule]["reported_only"] = True
    return V


def point_table(rows):
    return [dict(role=x["role"], kind=x["kind"], spacing=x["spacing"], placed=x["placed"],
                 **({} if not x["placed"] else dict(
                     engine_offset=round(x["z"] - x["c"]["swne"], 2), other_split_offset=round(x["z"] - x["c"]["nwse"], 2),
                     at_any_candidate=x["at_any"]))) for x in rows]


def _first_event_ns(run):
    try:
        with open(run / "harness.jsonl") as f:
            return json.loads(f.readline())["time_ns"]
    except (OSError, ValueError, KeyError):
        return None


def find_prepass(run, e):
    """The earliest P run in the same runs folder that ended well with the same design and input, or None."""
    best = None
    for other in sorted(Path(run).parent.iterdir()):
        try:
            plan = json.loads((other / "plan.json").read_text())
            res = json.loads((other / "result.json").read_text())
        except (OSError, ValueError):
            continue
        o = plan.get("experiment") or {}
        if plan.get("name") != "cf11" or o.get("part") != "P" or res.get("success") is not True:
            continue
        if (o.get("design_sha256"), o.get("inputs_sha256")) != (e["design_sha256"], e["inputs_sha256"]):
            continue
        t = _first_event_ns(other)
        if t is not None and (best is None or t < best[0]):
            best = (t, other)
    return None if best is None else best[1]


def prepass_exclusions(prun, e):
    prun = Path(prun)
    plan = json.loads((prun / "plan.json").read_text())
    o = plan["experiment"]
    if o.get("part") != "P" or (o["design_sha256"], o["inputs_sha256"]) != (e["design_sha256"], e["inputs_sha256"]):
        raise ValueError("the pre-pass is a P run of the same design and input")
    data = (prun / "probe.log").read_bytes()
    rows, _ = land_points(probe_lines(data.decode("latin-1")), o["reads"], o["inputs"])
    excluded = sorted(x["role"] for x in rows if x["placed"] and not x["at_any"])
    return dict(run=prun.name, probe_log_sha256=hashlib.sha256(data).hexdigest(), excluded=excluded,
                placed=sum(x["placed"] for x in rows), points=len(rows))


def across(out, runs):
    """LT and LU of one input and design with the same pre-pass: confirmed when both confirm, refuted when both refute
    or one refutes and the other does not confirm, else inconclusive."""
    got = [json.loads((Path(r) / NAME).read_text()) for r in runs]
    if sorted(g["part"] for g in got) != ["LT", "LU"] or len({(g["design_sha256"], g["inputs_sha256"]) for g in got}) != 1:
        raise ValueError("--across takes one LT and one LU run of one design and input")
    if any(not g.get("prepass") for g in got) or len({g["prepass"]["probe_log_sha256"] for g in got}) != 1:
        raise ValueError("--across needs both launches judged with the same pre-pass")
    V = {}
    for rule in got[0]["verdicts"]:
        v = [g["verdicts"][rule]["verdict"] for g in got]
        V[rule] = dict(launches=v, verdict="confirmed" if v == ["confirmed"] * 2 else
                       "refuted" if "refuted" in v and "confirmed" not in v else "inconclusive",
                       reported_only=got[0]["verdicts"][rule].get("reported_only", False))
    result = dict(parts=[g["part"] for g in got], design_sha256=got[0]["design_sha256"],
                  inputs_sha256=got[0]["inputs_sha256"], prepass=got[0]["prepass"], verdicts=V)
    write_json(Path(out), result)
    return result


# ---------------------------------------------------------------------------------------------------- part B

def part_b(found, reads, inputs):
    m, r1 = inputs["containers"]
    known = {k["id"]: k for k in m["known"]}
    tid, tcount = m["templated"]["id"], m["templated"]["count"]
    rows = []
    for r in reads:
        if r.get("question") != "copy":
            continue
        x = copy_read(found.get(r["tag"], []))
        row = dict(container=r["container"], copy=r["copy"], answered=x["answered"],
                   found_own=x["found"] is not None and x["found"] >> 24 == 0xFF)
        if x["answered"]:
            row.update(weight=x["weight"], value=x["value"])
            lst = x.get("listing")
            row["listed"] = None if lst is None else len(lst)
            if r["container"] == "m1":
                unknown = 0 if lst is None else sum(1 for f in lst if f != tid and f not in known)
                row.update(templated_count=None if lst is None else lst.get(tid, 0), unvalued_forms=unknown)
                if lst is not None and not unknown:
                    rest_v = sum(n * known[f]["value"] for f, n in lst.items() if f != tid)
                    rest_w = sum(n * known[f]["weight"] for f, n in lst.items() if f != tid)
                    row.update(templated_value=x["value"] - rest_v, templated_weight=round(x["weight"] - rest_w, 2))
        ok = row["answered"] and row["found_own"]
        if r["container"] == "m1":
            ok = ok and row.get("templated_count") == tcount and "templated_value" in row
        row["valid"] = ok
        rows.append(row)
    groups = {}
    m_ok = [x for x in rows if x["container"] == "m1" and x["valid"]]
    mv = sorted({x["templated_value"] for x in m_ok})
    groups["m1"] = dict(valid=len(m_ok), needed=D.MIN["copies"], distinct_values=len(mv),
                        not_valid=dict(unanswered_or_not_own=sum(1 for x in rows if x["container"] == "m1" and not (x["answered"] and x["found_own"])),
                                       unvalued_form=sum(1 for x in rows if x["container"] == "m1" and x.get("unvalued_forms")),
                                       templated_count_differs=sum(1 for x in rows if x["container"] == "m1" and x.get("templated_count") not in (None, tcount))),
                        distinct_weights_reported=len({x["templated_weight"] for x in m_ok}))
    r_ok = [x for x in rows if x["container"] == "r1" and x["valid"]]
    rv = sorted({(round(x["weight"], 2), x["value"]) for x in r_ok})
    groups["r1"] = dict(valid=len(r_ok), needed=D.MIN["copies"], distinct_totals=len(rv))
    for g, n in (("m1", len(mv)), ("r1", len(rv))):
        c = groups[g]
        c["verdict"] = ("inconclusive" if c["valid"] < D.MIN["copies"] else "confirmed" if n > 1 else "refuted")
    both = [groups["m1"]["verdict"], groups["r1"]["verdict"]]
    V = {D.RULE_B: dict(groups=groups, verdict="confirmed" if both == ["confirmed"] * 2 else
                        "refuted" if "refuted" in both else "inconclusive")}
    return rows, V


# ---------------------------------------------------------------------------------------------------- both

def analyse(run, prepass=None):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf11-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
                  design_version=e["design_version"], preregistration_sha256=e.get("preregistration_sha256"),
                  inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
    else:
        data = log.read_bytes()
        found = probe_lines(data.decode("latin-1"))
        reads = e["reads"]
        result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                                   answered=sum(1 for r in reads if found.get(r["tag"])))
        if e["part"] in D.LAND_PARTS:
            rows, rep = land_points(found, reads, e["inputs"])
            result.update(points=point_table(rows), reported=rep)
            if e["part"] == "P":
                result["excluded"] = sorted(x["role"] for x in rows if x["placed"] and not x["at_any"])
            else:
                p = Path(prepass) if prepass else find_prepass(run, e)
                if p is None:
                    result.update(prepass=None, verdicts={}, reason="no pre-pass run: nothing judged")
                else:
                    pre = prepass_exclusions(p, e)
                    result.update(prepass=pre, verdicts=judge(rows, set(pre["excluded"])))
        else:
            rows, V = part_b(found, reads, e["inputs"])
            result.update(reads=rows, verdicts=V)
    write_json(run / NAME, result)
    return result


def main(argv):
    if len(argv) == 4 and argv[0] == "--across":
        a = across(argv[1], argv[2:])
        print("CF11 land across LT and LU: " + json.dumps({k: v["verdict"] for k, v in a["verdicts"].items()}))
        return 0
    prepass = None
    if len(argv) == 3 and argv[0] == "--prepass":
        prepass, argv = argv[1], argv[2:]
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf11.py [--prepass RUN_P] RUN | --across OUT.json RUN_LT RUN_LU")
    a = analyse(argv[0], prepass)
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    p = a.get("probe_log") or {}
    extra = f"; excluded {len(a['excluded'])}" if a["part"] == "P" else ""
    print(f"CF11 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered{extra}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
