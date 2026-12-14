# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF12's analysis (docs/cf12-preregistration.md), one run: each condition function read by the console into the
scratch global and judged against the engine's prediction written in the plan's reads; the Papyrus natives read by the
probe (Ask keyword for vm_keyword_records_v1, RefInfo's base for the two base rules) judged the same way; the other
native reads reported beside them. Records appear by role, never by form ID or name.
usage: analyze_cf12.py RUN"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, probe_lines
from experiment_core import write_json
import cf12_design as D


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _num(words, k=0):
    return float(words[k]) if words and len(words) > k and NUMBER.fullmatch(words[k]) else None


def _protocol(judged, disagree, enough):
    """EX1's protocol, as CF9's and CF10's: refuted when at least two judged cases disagree; confirmed when none does
    and enough were judged; inconclusive otherwise (one disagreeing case is reported)."""
    return "refuted" if disagree >= 2 else "confirmed" if not disagree and enough else "inconclusive"


def _same(a, b):
    return a is not None and b is not None and abs(a - b) <= D.TOLERANCE


def console_value(found, r):
    """The scratch global after the line, or None: no answer, or the sentinel left (the line did not run)."""
    v = _num(_line(found, r, "global"))
    return None if v is None or _same(v, D.SENTINEL) else v


def ask_words(found, r):
    """(subject form ID, [values...]) of an Ask line, or None."""
    w = _line(found, r, "ask")
    if not w or w == ["none"] or not all(INTEGER.fullmatch(x) for x in w):
        return None
    return int(w[0]) & 0xFFFFFFFF, [int(x) for x in w[1:]]


def ref_info(found, r):
    """dict of a RefInfo line (form, base, cell, disabled, loaded), None when unanswered or not a reference."""
    w = _line(found, r, "ref")
    if not w or w == ["0"] or len(w) != 8 or not all(INTEGER.fullmatch(x) for x in w[:5]):
        return None
    return dict(form=int(w[0]) & 0xFFFFFFFF, base=int(w[1]) & 0xFFFFFFFF, cell=int(w[2]) & 0xFFFFFFFF,
                disabled=int(w[3]), loaded=int(w[4]))


def picks_state(found, reads):
    """Per picked role: `verified` (own base 1, previous base 0), `stuck` (0 then 1: the previous pick still held),
    `no answer` (either read left the sentinel or was not written) or `other` (judged by function 72, but the pick
    is not taken as verified for its other rows)."""
    pair = defaultdict(dict)
    for r in reads:
        if r.get("question") == "cond" and r["rule"] == "fn72" and r.get("pick"):
            pair[r["pick"]][r["case"]] = console_value(found, r)
    out = {}
    for role, p in pair.items():
        own, prev = p.get("own base"), p.get("previous base")
        out[role] = "no answer" if own is None or prev is None else "verified" if (own, prev) == (1, 0) else \
            "stuck" if (own, prev) == (0, 1) else "other"
    return out


def gates(found, reads):
    """Per place: the player's parent cell read as the place's cell (the move reached it)."""
    out = {}
    for r in reads:
        if r.get("question") == "ask" and r.get("gate"):
            a = ask_words(found, r)
            out[r["place"]] = bool(a and a[0] == D.PLAYER_REF and a[1][:1] == [1])
    return out


def judge(found, reads):
    pk, gate = picks_state(found, reads), gates(found, reads)
    cases = defaultdict(list)              # rule -> [(judged, agrees, read)]
    reported = defaultdict(Counter)
    sentinel = Counter()
    for r in reads:
        q, rule = r.get("question"), r.get("rule")
        if q == "cond":
            v = console_value(found, r)
            if v is None:
                sentinel[rule] += 1
            if rule == "fn72" and r.get("pick"):
                ok = pk.get(r["pick"]) in ("verified", "other")
            elif r.get("pick"):
                ok = pk.get(r["pick"]) == "verified"
            elif r.get("place"):
                ok = gate.get(r["place"], False)
            else:
                ok = True
            judged = ok and v is not None
            cases[rule].append((judged, judged and _same(v, r["expect"]), r, v))
        elif q == "ask":
            a = ask_words(found, r)
            want = D.PLAYER_REF if r["subject"] == "player" else None
            mine = a is not None and (want is None or a[0] == want)
            if rule == "keywords":
                judged = mine and len(a[1]) == 2
                cases[rule].append((judged, judged and a[1][0] == r["expect"], r, a))
                if judged:
                    reported["keywords_base_form"][f"{r['case']}: base {a[1][1]}"] += 1
            elif mine and a[1] and r.get("expect") is not None:
                reported["papyrus_" + rule]["agrees" if a[1][0] == r["expect"] else "differs"] += 1
            else:
                reported["papyrus_" + rule]["no answer"] += 1
        elif q == "ref":
            w = ref_info(found, r)
            judged = w is not None and w["form"] == r["expect_ref"]
            cases[rule].append((judged, judged and w["base"] == r["expect_base"], r, w))
            if judged and r.get("expect_cell"):
                reported["refinfo_cell"]["agrees" if w["cell"] == r["expect_cell"] else "differs"] += 1
                reported["refinfo_loaded"][str(w["loaded"])] += 1
        elif q == "global":
            v = _num(_line(found, r, "global"))
            reported["papyrus_fn74"]["agrees" if _same(v, r["expect"]) else "differs" if v is not None else "no answer"] += 1
        elif q == "values" and r.get("value") is not None:
            v = _num(_line(found, r, "values"))
            reported["papyrus_fn14"]["agrees" if _same(v, r["value"]) else "differs" if v is not None else "no answer"] += 1
    return pk, gate, cases, reported, sentinel


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc): the scratch global after the console's set (C1's "
                  "route) and the Papyrus natives; predictions and decision criteria in docs/cf12-preregistration.md",
                  part=e["part"], design_sha256=e["design_sha256"], design_version=e["design_version"],
                  preregistration_sha256=e.get("preregistration_sha256"), inputs_sha256=e.get("inputs_sha256"))
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
    else:
        data = log.read_bytes()
        found = probe_lines(data.decode("latin-1"))
        reads = e["reads"]
        result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data), calls=len(reads),
                                   answered=sum(1 for r in reads if found.get(r["tag"])))
        pk, gate, cases, reported, sentinel = judge(found, reads)
        V = {}
        for key, rule in D.RULES.items():
            cs = cases.get(key, [])
            judged = [c for c in cs if c[0]]
            bad = [c for c in judged if not c[1]]
            V[rule] = dict(cases=len(cs), judged=len(judged), disagree=len(bad),
                           disagreeing=[dict(subject=c[2].get("subject") if c[2].get("subject") != "selected" else
                                             c[2].get("pick"), case=c[2].get("case"), expect=c[2].get("expect"),
                                             read=c[3] if not isinstance(c[3], dict) else c[3].get("base"))
                                        for c in bad],
                           verdict=_protocol(len(judged), len(bad), len(judged) >= D.MIN[key]))
        result.update(verdicts=V, reported=dict(
            picks=dict(Counter(pk.values())), places_reached=sum(gate.values()), places=len(gate),
            sentinel_left={k: n for k, n in sentinel.items()},
            natives={k: dict(c) for k, c in sorted(reported.items())}))
    write_json(run / "analysis-cf12.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf12.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    rep = a.get("reported") or {}
    print(f"CF12 part A: {p.get('answered')} of {p.get('calls')} probe calls answered; places reached "
          f"{rep.get('places_reached')} of {rep.get('places')}; picks {rep.get('picks')}; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
