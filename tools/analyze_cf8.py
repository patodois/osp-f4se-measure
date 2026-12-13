# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF8's analysis (docs/cf8-preregistration.md): writes analysis-cf8.json in a run folder. Parts AT and AU: the land
decode, the quads' split and GetParentCell at cell borders, from the player's settled positions at new land points
(EX1's protocol B1 at e96fecf); `--across` joins the two launches. Part B: two
container readings at new bases, from placed copies whose form IDs carry the 0xFF index, and (reported only) the
ammunition of a base whose weapons carry an ammunition list. Records appear by role, never by form ID or name.
usage: analyze_cf8.py RUN | --across OUT.json RUN_AT RUN_AU"""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import NUMBER, probe_lines
from analyze_cf7 import copy_read, record_listing
from experiment_core import write_json
import cf8_design as D


def _verdict(n, enough, wrong):
    return "refuted" if wrong else "confirmed" if n >= enough else "inconclusive"


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _nums(words, n):
    if not words or len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


# ---------------------------------------------------------------------------------------------------- part A

def _agrees(value, z):
    return any(abs(z - v) <= D.Z_TOL for v in (value if isinstance(value, tuple) else (value,)))


def part_a(found, reads, inputs):
    """EX1's protocol B1 (e96fecf): a rule is judged at the points of its kind where every alternative it is judged
    against separates from its candidate by Z_SEP; confirmed only when every judged point agrees (and enough were
    judged); refuted only through an alternative (at least 2 points, more than agree); a point that agrees with no
    candidate leaves the rule inconclusive, never refuted."""
    cells = {c["role"]: c for c in inputs["land"]["cells"]}
    pts, borders, tour, health, unplaced = [], [], [], [], []
    last = None
    for r in reads:
        q = r.get("question")
        if q == "land":
            w = _line(found, r, "player")
            v = _nums(w, 3) if w and len(w) == 7 else None
            placed = v is not None and abs(v[0] - r["x"]) <= D.XY_TOL and abs(v[1] - r["y"]) <= D.XY_TOL
            last = dict(role=r["role"], placed=placed)
            if not placed:
                unplaced.append(r["role"])
            elif r["kind"] != "border":
                pts.append(dict(role=r["role"], kind=r["kind"], z=v[2],
                                c=D.land_candidates(cells[r["cell"]], r["x"], r["y"])))
        elif q == "border":
            w = _line(found, r, "ask")
            if last and last["role"] == r["role"] and last["placed"] and w and len(w) == 3:
                borders.append(dict(role=r["role"], inside=r["inside"], agrees=w[1] == "1"))
        elif q == "tour_cell":
            w = _line(found, r, "ask")
            tour.append(dict(cell=r["cell"], agrees=bool(w and len(w) == 3 and w[1] == "1")))
        elif q == "health":
            v = _nums(_line(found, r, "values"), 3)
            if v is not None:
                health.append(v[2])
    V = {}
    for rule, kind, key, alts in D.LAND_RULES:
        judged = [p for p in pts if p["kind"] == kind and D.separates(p["c"], key, alts)]
        ok = [p for p in judged if _agrees(p["c"][key], p["z"])]
        alt = [p for p in judged if p not in ok and any(_agrees(p["c"][a], p["z"]) for a in alts)]
        need = D.MIN["quads"] if kind == "quad" else D.MIN["spacing"] if alts == ("spacing124",) else D.MIN["vertices"]
        V[rule] = dict(verdict="refuted" if len(alt) >= 2 and len(alt) > len(ok) else
                       "confirmed" if len(ok) == len(judged) and len(judged) >= need else "inconclusive",
                       judged=len(judged), needed=need, agree=len(ok), alternative=len(alt),
                       neither=sorted(p["role"] for p in judged if p not in ok and p not in alt))
    bad = [x["role"] for x in borders if not x["agrees"]]
    V[D.RULES_A["cells"]] = dict(verdict=_verdict(len(borders), D.MIN["borders"], bad), judged=len(borders),
                                 needed=D.MIN["borders"], inside=sum(x["inside"] for x in borders), disagree=bad)
    off = [abs(p["z"] - p["c"]["swne"]) for p in pts if _agrees(p["c"]["swne"], p["z"])]
    reported = dict(
        off_every_candidate=[dict(role=p["role"], above_engine=round(p["z"] - p["c"]["swne"], 1)) for p in pts
                             if not any(_agrees(v, p["z"]) for v in p["c"].values())],
        largest_engine_offset=round(max(off, default=0.0), 2), unplaced=unplaced,
        tour_cells=dict(read=len(tour), agree=sum(x["agrees"] for x in tour)),
        health=dict(reads=sum(1 for r in reads if r.get("question") == "health"), answered=len(health),
                    lowest_fraction=min(health) if health else None, under_full=sum(1 for h in health if h < 1.0)))
    return V, reported


def across(out, runs):
    """The two launches (AT, AU) of one input and design: a rule is confirmed when both confirm it, refuted when
    both refute it or one refutes it and the other does not confirm it, else inconclusive."""
    got = [json.loads((Path(r) / "analysis-cf8.json").read_text()) for r in runs]
    if sorted(g["part"] for g in got) != ["AT", "AU"] or len({(g["design_sha256"], g["inputs_sha256"]) for g in got}) != 1:
        raise ValueError("--across takes one AT and one AU run of one design and input")
    V = {}
    for rule in got[0]["verdicts"]:
        v = [g["verdicts"][rule]["verdict"] for g in got]
        V[rule] = dict(launches=v, verdict="confirmed" if v == ["confirmed"] * 2 else
                       "refuted" if "refuted" in v and "confirmed" not in v else "inconclusive")
    result = dict(parts=[g["part"] for g in got], design_sha256=got[0]["design_sha256"],
                  inputs_sha256=got[0]["inputs_sha256"], verdicts=V)
    write_json(Path(out), result)
    return result


# ---------------------------------------------------------------------------------------------------- part B

def part_b(found, reads, inputs):
    by_role = {c["role"]: c for c in inputs["containers"]}
    rows = []
    for r in reads:
        if r.get("question") != "copy":
            continue
        x = copy_read(found.get(r["tag"], []))
        row = dict(container=r["container"], copy=r["copy"], answered=x["answered"],
                   found_own=x["found"] is not None and x["found"] >> 24 == 0xFF, w_fixed=r["w_fixed"],
                   v_fixed=r["v_fixed"])
        if x["answered"]:
            row.update(weight=x["weight"], value=x["value"])
            if r["w_fixed"] is not None:
                row.update(excess_weight=round(x["weight"] - r["w_fixed"], 4), excess_value=x["value"] - r["v_fixed"])
            lst = x.get("listing")
            row["listed"] = None if lst is None else len(lst)
            if r["container"].startswith("a") and lst:
                row.update(ammo_check(lst, by_role[r["container"]]))
        row["valid"] = row["answered"] and row["found_own"]
        rows.append(row)
    V = {}
    templ = [c["role"] for c in inputs["containers"] if c["role"].startswith("n")]
    cop = {}
    for role in templ:
        cs = [x for x in rows if x["container"] == role and x["valid"]]
        distinct = sorted({(round(x["weight"], 2), x["value"]) for x in cs})
        cop[role] = dict(valid=len(cs), distinct=len(distinct), judged=len(cs) >= D.MIN["copies"],
                         reading=None if len(cs) < D.MIN["copies"] else "per_reference" if len(distinct) > 1 else "per_base")
    j = [c for c in cop.values() if c["judged"]]
    V[D.RULES_B["copies"]] = dict(predicted="per_reference", verdict=_verdict(
        len(j), len(templ), [r for r, c in cop.items() if c["judged"] and c["reading"] != "per_reference"]),
        judged=len(j), needed=len(templ), cases=cop)
    ctl = [c["role"] for c in inputs["containers"] if c["role"].startswith("c")]
    f = [x for x in rows if x["container"] in ctl and x["valid"]]
    bad = [dict(container=x["container"], copy=x["copy"], excess_weight=x["excess_weight"], excess_value=x["excess_value"])
           for x in f if not (abs(x["excess_weight"]) <= D.WEIGHT_TOL and x["excess_value"] == 0)]
    V[D.RULES_B["control"]] = dict(verdict=_verdict(len(f), D.MIN["control"], bad), judged=len(f),
                                   needed=D.MIN["control"], disagree=bad)
    a = [x for x in rows if x["container"].startswith("a") and x["valid"]]
    reported = {D.REPORTED_B: dict(copies=len(a), listed=sum(1 for x in a if "record_forms_at_record_counts" in x),
                                   record_forms_at_record_counts=sum(1 for x in a if x.get("record_forms_at_record_counts")),
                                   ammo_in_range=sum(1 for x in a if x.get("ammo_in_range")),
                                   ammo_counts=[x.get("ammo_counts") for x in a])}
    return rows, V, reported


def ammo_check(listing, c):
    """The listing against AM1's rule: the record's forms at the record's counts, and each listed ammunition at a
    count within the sum of one draw per weapon entry (low x entries to high x entries); other forms named."""
    record = record_listing(c)
    ammo = {}
    for x in c["lists"]:
        lo, hi = ammo.get(x["ammo"], (0, 0))
        ammo[x["ammo"]] = (lo + x["low"] * x["entries"], hi + x["high"] * x["entries"])
    counts = {a: listing.get(a, 0) for a in ammo}
    return dict(record_forms_at_record_counts=all(listing.get(f) == n for f, n in record.items()),
                ammo_counts=sorted(counts.values()), ammo_in_range=all(lo <= counts[a] <= hi for a, (lo, hi) in ammo.items()),
                other_forms=sum(1 for f in listing if f not in record and f not in ammo))


# ---------------------------------------------------------------------------------------------------- both

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf8-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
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
            V, rep = part_a(found, reads, e["inputs"])
            result.update(verdicts=V, reported=rep)
        else:
            rows, V, rep = part_b(found, reads, e["inputs"])
            result.update(reads=rows, verdicts=V, reported=rep)
    write_json(run / "analysis-cf8.json", result)
    return result


def main(argv):
    if len(argv) == 4 and argv[0] == "--across":
        a = across(argv[1], argv[2:])
        print("CF8 land across AT and AU: " + json.dumps({k: v["verdict"] for k, v in a["verdicts"].items()}))
        return 0
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf8.py RUN | --across OUT.json RUN_AT RUN_AU")
    a = analyse(argv[0])
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    p = a.get("probe_log") or {}
    print(f"CF8 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
