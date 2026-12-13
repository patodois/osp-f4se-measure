# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF7's analysis (docs/cf7-preregistration.md): writes analysis-cf7.json in a run folder. Part A: the nine rules
EX1's B3R reads supported on macOS, judged at new points (initial flags, enable-parent chains, globals, placed
positions). Part B: three container readings at new bases, from placed copies whose form IDs carry the 0xFF index
(read as unsigned: a negative number is that index read as a signed 32-bit integer). Records appear by role, never by
form ID or name. usage: analyze_cf7.py RUN"""
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, inventory_words, probe_lines
from experiment_core import write_json
import cf7_design as D


def _verdict(n, enough, wrong):
    return "refuted" if wrong else "confirmed" if n >= enough else "inconclusive"


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def ref_words(words):
    """dict of a `ref` line (form ID read as unsigned), None when unanswered or not a reference."""
    if not words or words == ["0"] or len(words) != 8 or not all(INTEGER.fullmatch(w) for w in words[:5]) or \
            not all(NUMBER.fullmatch(w) for w in words[5:]):
        return None
    return dict(form=int(words[0]) & 0xFFFFFFFF, disabled=int(words[3]), loaded=int(words[4]),
                pos=[float(w) for w in words[5:8]])


# ---------------------------------------------------------------------------------------------------- part A

def part_a(found, reads, inputs):
    refs, globs = {}, []
    for r in reads:
        q = r.get("question")
        if q in ("flag", "parent", "child"):
            w = ref_words(_line(found, r, "ref"))
            refs[(q, r["role"])] = dict(read=r, words=w, judged=w is not None and w["form"] == r["expect_ref"])
        elif q == "global":
            words = _line(found, r, "global") or []
            v = float(words[0]) if len(words) == 1 and NUMBER.fullmatch(words[0]) else None
            globs.append(dict(role=r["role"], constant=r["constant"], judged=v is not None,
                              agrees=v is not None and abs(v - r["fltv"]) <= D.GLOBAL_ABS + D.GLOBAL_REL * abs(r["fltv"])))
    V = {}
    # the initial flag: the flag references
    fl = [(x["read"]["flag"], x["words"]["disabled"], x["read"]["role"]) for (q, _), x in refs.items()
          if q == "flag" and x["judged"]]
    wrong = [role for f, d, role in fl if f != d]
    classes = min(sum(1 for f, _, _ in fl if f == 1), sum(1 for f, _, _ in fl if f == 0))
    V[D.RULES_A["flag"]] = dict(verdict=_verdict(len(fl) if classes >= D.MIN["flag_class"] else 0, D.MIN["flags"], wrong),
                                judged=len(fl), needed=D.MIN["flags"], smaller_class=classes, disagree=wrong)
    # parents' own flags: reported (eight of them EX1 also read)
    par = [(x["read"]["flag"], x["words"]["disabled"]) for (q, _), x in refs.items() if q == "parent" and x["judged"]]
    parents_reported = dict(judged=len(par), agree_with_flag=sum(1 for f, d in par if f == d))
    # the chain
    rows = []
    for (q, role), x in sorted(refs.items()):
        if q != "child" or not x["judged"]:
            continue
        p = refs.get(("parent", x["read"]["parent"]))
        if not p or not p["judged"]:
            continue
        r = x["read"]
        rows.append(dict(role=role, read=x["words"]["disabled"], chain=p["words"]["disabled"] ^ r["opposite"],
                         initial=r["parent_flag"] ^ r["opposite"], own=r["own_flag"], opposite=r["opposite"]))
    sep = [x for x in rows if x["initial"] != x["own"]]
    opp = [x for x in rows if x["opposite"]]
    enough = len(rows) if len(sep) >= D.MIN["xesp_separating"] else 0
    w_chain = [x["role"] for x in rows if x["read"] != x["chain"]]
    for rule in (D.RULES_A["chain"], D.RULES_A["follows"]):
        V[rule] = dict(verdict=_verdict(enough, D.MIN["xesp"], w_chain), judged=len(rows), separating=len(sep),
                       needed=D.MIN["xesp"], disagree=w_chain)
    w_init = [x["role"] for x in rows if x["read"] != x["initial"]]
    V[D.RULES_A["initial"]] = dict(verdict=_verdict(enough, D.MIN["xesp"], w_init), judged=len(rows),
                                   needed=D.MIN["xesp"], disagree=w_init)
    w_opp = [x["role"] for x in opp if x["read"] != x["chain"]]
    V[D.RULES_A["opposite"]] = dict(verdict=_verdict(len(opp), D.MIN["xesp_opposite"], w_opp), judged=len(opp),
                                    needed=D.MIN["xesp_opposite"], disagree=w_opp)
    own = sum(1 for x in sep if x["read"] == x["own"])
    chain_ok = sum(1 for x in sep if x["read"] == x["initial"])
    V[D.RULES_A["own"]] = dict(
        verdict="refuted" if own >= 2 and own > chain_ok else "confirmed" if own == 0 and len(sep) >= D.MIN["xesp_separating"]
        else "inconclusive", judged=len(sep), needed=D.MIN["xesp_separating"], follows_own_flag=own, follows_chain=chain_ok)
    # globals
    gj = [g for g in globs if g["judged"]]
    cbad = [g["role"] for g in gj if g["constant"] and not g["agrees"]]
    vbad = [g["role"] for g in gj if not g["constant"] and not g["agrees"]]
    nvar = sum(1 for g in gj if not g["constant"])
    gv = "refuted" if cbad or (nvar and 2 * len(vbad) > nvar) else \
        "confirmed" if not vbad and len(gj) >= D.MIN["globals"] else "inconclusive"
    V[D.RULES_A["globals"]] = dict(verdict=gv, judged=len(gj), needed=D.MIN["globals"], constant_disagree=cbad,
                                   other_disagree=vbad)
    # positions: every judged reference whose base kind is on the input's list
    pos = [(role, max(abs(a - b) for a, b in zip(x["words"]["pos"], x["read"]["pos"])))
           for (q, role), x in sorted(refs.items()) if x["judged"] and x["read"].get("pos")]
    pbad = [role for role, d in pos if d > D.POS_TOL]
    for rule in (D.RULES_A["placed"], D.RULES_A["natives"]):
        V[rule] = dict(verdict=_verdict(len(pos), D.MIN["positions"], pbad), judged=len(pos), needed=D.MIN["positions"],
                       disagree=pbad, largest_difference=round(max((d for _, d in pos), default=0.0), 4))
    loaded = sum(1 for x in refs.values() if x["judged"] and x["words"]["loaded"])
    reported = dict(parents=parents_reported, references_loaded=loaded,
                    unanswered=sorted(f"{q}:{role}" for (q, role), x in refs.items() if not x["judged"]),
                    globals_unanswered=sorted(g["role"] for g in globs if not g["judged"]))
    return V, reported


# ---------------------------------------------------------------------------------------------------- part B

def copy_read(lines):
    """found (unsigned form ID or None), answered, weight, value and the listing summed by form."""
    out = dict(found=None, answered=False)
    for kind, words in lines:
        if kind == "found" and words and INTEGER.fullmatch(words[0]):
            out["found"] = int(words[0]) & 0xFFFFFFFF
        elif kind == "inventory" and words and words != ["none"]:
            if len(words) < 3 or not NUMBER.fullmatch(words[1]) or not NUMBER.fullmatch(words[2]):
                continue
            ent = inventory_words(words[3:], words[0] == "1")
            listing = None
            if ent:
                listing = {}
                for f, c, *_ in ent:
                    if f:
                        listing[f & 0xFFFFFFFF] = listing.get(f & 0xFFFFFFFF, 0) + c
            out.update(answered=True, weight=float(words[1]), value=int(round(float(words[2]))), listing=listing)
    return out


def record_listing(c):
    out = {}
    for e in c["fixed"]:
        out[e["id"]] = out.get(e["id"], 0) + e["count"]
    return out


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
            row["listing_equals_record"] = None if not lst else lst == record_listing(by_role[r["container"]])
        row["valid"] = row["answered"] and row["found_own"]
        rows.append(row)
    V = {}
    templ = [c["role"] for c in inputs["containers"] if c["role"].startswith("n")]
    lst = [x for x in rows if x["container"] in templ and x["valid"] and x.get("listing_equals_record") is not None]
    V[D.RULES_B["listing"]] = dict(verdict=_verdict(len(lst), D.MIN["listings"],
                                                    [i for i, x in enumerate(lst) if not x["listing_equals_record"]]),
                                   judged=len(lst), needed=D.MIN["listings"],
                                   unlisted=sum(1 for x in rows if x["container"] in templ and x["valid"] and
                                                x.get("listing_equals_record") is None),
                                   disagree=[dict(container=x["container"], copy=x["copy"], listed=x["listed"])
                                             for x in lst if not x["listing_equals_record"]])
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
    return rows, V


# ---------------------------------------------------------------------------------------------------- both

def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf7-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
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
        if e["part"] == "A":
            V, rep = part_a(found, reads, e["inputs"])
            result.update(verdicts=V, reported=rep)
        else:
            rows, V = part_b(found, reads, e["inputs"])
            result.update(reads=rows, verdicts=V)
    write_json(run / "analysis-cf7.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf7.py RUN")
    a = analyse(argv[0])
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    p = a.get("probe_log") or {}
    print(f"CF7 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
