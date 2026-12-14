# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF10's analysis (docs/cf10-preregistration.md). Part A, one run: placed actors read loaded after a move (attributes,
level, action points, health, default outfit worn). Part B, one run: one load's leveled actors (level, entry matched,
chance lists present or not), written per role; the part B rules are judged across runs by `across`. Records appear
by role, never by form ID or name.
usage: analyze_cf10.py RUN | analyze_cf10.py across OUT RUN [RUN...]"""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, inventory_words, probe_lines
from analyze_cf7 import ref_words
from experiment_core import write_json
import cf10_design as D


def _line(found, read, kind):
    for k, words in found.get(read["tag"], []):
        if k == kind:
            return words
    return None


def _nums(words, n):
    if not words or len(words) < n or not all(NUMBER.fullmatch(w) for w in words[:n]):
        return None
    return [float(w) for w in words[:n]]


def _protocol(judged, disagree, enough):
    """EX1's protocol, as CF9's: refuted when at least two judged cases disagree; confirmed when none does and enough
    were judged; inconclusive otherwise (one disagreeing case is reported)."""
    return "refuted" if disagree >= 2 else "confirmed" if not disagree and enough else "inconclusive"


def _eq(a, b):
    return abs(a - b) <= D.BASE_ABS


def _ref(found, r):
    """The reference's words when it answers as the expected form, enabled and loaded; else None."""
    w = ref_words(_line(found, r, "ref"))
    return w if w is not None and w["form"] == r["expect_ref"] and not w["disabled"] and w["loaded"] else None


def _level(found, r):
    v = _line(found, r, "level")
    return int(v[0]) if v and INTEGER.fullmatch(v[0]) else None


def _health(found, reads):
    got = [_nums(_line(found, r, "values"), 3) for r in reads if r.get("question") == "health"]
    return dict(reads=len(got), answered=sum(g is not None for g in got),
                lowest_fraction=min((g[2] for g in got if g), default=None))


# ---------------------------------------------------------------------------------------------------- part A

def part_a(found, reads, inputs):
    loaded = {r["role"]: _ref(found, r) is not None for r in reads if r.get("question") == "ref"}
    base = defaultdict(dict)                  # role -> av -> (base read, listed)
    levels, worn = {}, defaultdict(list)
    for r in reads:
        role = r.get("role")
        if not loaded.get(role):
            continue
        q = r["question"]
        if q == "value":
            v = _nums(_line(found, r, "values"), 3)
            if v is not None:
                base[role][r["av"]] = (v[1], r["listed"])
        elif q == "level":
            levels[role] = (_level(found, r), r["expect_level"])
        elif q == "outfit":
            v = _line(found, r, "holds")
            if v and len(v) == 2 and all(INTEGER.fullmatch(x) for x in v):
                worn[role].append(int(v[0]) >= 1 and v[1] == "1")
    V = {}
    at = [(b, l) for avs in base.values() for av, (b, l) in avs.items() if av in D.ATTRIBUTES]
    plus4 = sum(1 for b, l in at if _eq(b, l + 4))
    V[D.RULES_A["plus_four"]] = dict(judged=len(at), actors=sum(1 for avs in base.values() if
        any(av in D.ATTRIBUTES for av in avs)), plus_four=plus4, listed_only=sum(1 for b, l in at if _eq(b, l)),
        verdict=_protocol(len(at), len(at) - plus4, len(at) >= D.MIN["attributes"]))
    lv = [(got, want) for got, want in levels.values() if got is not None]
    bad = sum(1 for got, want in lv if got != want)
    V[D.RULES_A["level"]] = dict(judged=len(lv), disagree=bad, verdict=_protocol(len(lv), bad, len(lv) >= D.MIN["actors"]))
    full = [role for role, xs in worn.items() if xs]
    bad = sum(1 for role in full if not all(worn[role]))
    for rule in D.RULES_A["outfit"]:
        V[rule] = dict(judged=len(full), armours=sum(len(worn[r]) for r in full), disagree=bad,
                       verdict=_protocol(len(full), bad, len(full) >= D.MIN["actors"]))
    ap = [_eq(avs[D.ACTION_POINTS][0], avs[D.ACTION_POINTS][1] + 60 + 10 * avs[D.AGILITY][0])
          for avs in base.values() if D.ACTION_POINTS in avs and D.AGILITY in avs]
    V[D.RULES_A["action_points"]] = dict(judged=len(ap), disagree=ap.count(False),
        verdict=_protocol(len(ap), ap.count(False), len(ap) >= D.MIN["actors"]))
    groups = defaultdict(list)
    for role, avs in base.items():
        if D.HEALTH_AV in avs and D.ENDURANCE in avs and levels.get(role, (None,))[0] is not None:
            h = avs[D.HEALTH_AV]
            groups[(levels[role][0], round(avs[D.ENDURANCE][0], 3))].append(round(h[0] - h[1], 3))
    multi = {k: v for k, v in groups.items() if len(v) >= 2}
    off = sum(len(v) - Counter(v).most_common(1)[0][1] for v in multi.values())
    judged = sum(len(v) for v in multi.values())
    V[D.RULES_A["health"]] = dict(groups=len(groups), compared_groups=len(multi), judged=judged, disagree=off,
        verdict=_protocol(judged, off, judged >= D.MIN["actors"]))
    rep = dict(actors=len(loaded), loaded=sum(loaded.values()),
               health_minus_listed=sorted({x for v in groups.values() for x in v}),
               action_points_listed=sorted({avs[D.ACTION_POINTS][1] for avs in base.values() if D.ACTION_POINTS in avs}),
               player_health=_health(found, reads))
    return V, rep


# ---------------------------------------------------------------------------------------------------- part B

def entry_matches(actor, level):
    """Indexes of the list's entries whose own level (bit 7 clear) equals the read level (EX1's)."""
    return [k for k, e in enumerate(actor["entries"]) if not e.get("pc_mult") and e.get("npc_level") == level]


def chance_trials(actor, items):
    """(lvld, present) per chance list of the actor's outfit (EX1's): present when the inventory holds a leaf."""
    held = {f & 0xFFFFFF for f, count, *_ in items if f >> 24 == 0 and count > 0}
    return [(c["lvld"], bool(held & set(c["leaves"]))) for c in actor.get("chance", [])]


def part_b(found, reads, inputs):
    acts = {a["role"]: a for a in inputs["b"]["actors"]}
    cell = None
    rows = defaultdict(dict)
    for r in reads:
        q = r.get("question")
        if q == "cell":
            v = _line(found, r, "ask")
            cell = v[1] == "1" if v and len(v) == 3 else None
        elif q == "ref":
            rows[r["role"]]["ref"] = _ref(found, r) is not None
        elif q == "level":
            rows[r["role"]]["level"] = _level(found, r)
        elif q == "inventory":
            v = _line(found, r, "inventory")
            items = inventory_words(v[3:], v[0] == "1") if v and len(v) >= 4 and v[0] in ("0", "1") else None
            rows[r["role"]]["items"] = items
    out = {}
    for role, row in rows.items():
        a = acts[role]
        x = dict(judged=bool(row.get("ref")))
        if x["judged"] and row.get("level") is not None:
            x.update(level=row["level"], entries=entry_matches(a, row["level"]))
        if x["judged"] and row.get("items") is not None:
            x["chance"] = chance_trials(a, row["items"])
        out[role] = x
    return dict(cell_loaded=cell, actors=out), dict(player_health=_health(found, reads))


def across(analyses):
    """Part B's verdicts over the runs' per-load rows (a load counts when its cell read as loaded)."""
    loads = [a["load"] for a in analyses if a.get("part") == "B" and a.get("load", {}).get("cell_loaded")]
    picks, nomatch, per_actor, trials = 0, 0, defaultdict(Counter), defaultdict(list)
    for load in loads:
        for role, x in load["actors"].items():
            if "entries" in x:
                picks += 1
                nomatch += not x["entries"]
                per_actor[role][tuple(x["entries"])] += 1
            for lvld, present in x.get("chance", []):
                trials[lvld].append(present)
    V = {}
    enough = len(loads) >= D.MIN["loads"] and picks >= D.MIN["entry_reads"]
    V[D.RULES_B["entry"]] = dict(loads=len(loads), judged=picks, no_entry=nomatch, actors=len(per_actor),
        actors_varying=sum(1 for c in per_actor.values() if len(c) > 1),
        entries_seen=sorted({k for c in per_actor.values() for m in c for k in m}),
        verdict=_protocol(picks, nomatch, enough))
    groups, verdict = {}, "confirmed" if trials else "inconclusive"
    for lvld, xs in sorted(trials.items()):
        n, p = len(xs), 1 - lvld / 100
        f = sum(xs) / n
        band = D.CHANCE_Z * math.sqrt(p * (1 - p) / n)
        inside = abs(f - p) <= band
        groups[str(lvld)] = dict(trials=n, present=sum(xs), fraction=round(f, 4), expected=p, band=round(band, 4),
                                 inside=inside)
        if n < D.MIN["chance_trials"] or len(loads) < D.MIN["loads"]:
            verdict = "inconclusive" if verdict == "confirmed" else verdict
        elif not inside:
            verdict = "refuted"
    V[D.RULES_B["chance"]] = dict(loads=len(loads), judged=sum(len(x) for x in trials.values()), groups=groups,
                                  verdict=verdict)
    return dict(runs=len(analyses), loads=len(loads), verdicts=V)


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf10-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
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
            load, rep = part_b(found, reads, e["inputs"])
            result.update(load=load, reported=rep)
    write_json(run / "analysis-cf10.json", result)
    return result


def main(argv):
    if len(argv) >= 3 and argv[0] == "across":
        a = across([json.loads((Path(r) / "analysis-cf10.json").read_text()) for r in argv[2:]])
        write_json(Path(argv[1]), a)
        print(f"CF10 part B across {a['runs']} runs ({a['loads']} loads): verdicts "
              f"{ {k: x['verdict'] for k, x in a['verdicts'].items()} }")
        return 0
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf10.py RUN | analyze_cf10.py across OUT RUN [RUN...]")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    if a["part"] == "A":
        v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
        print(f"CF10 part A: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    else:
        load = a.get("load") or {}
        acts = load.get("actors", {}).values()
        print(f"CF10 part B: {p.get('answered')} of {p.get('calls')} probe calls answered; cell loaded "
              f"{load.get('cell_loaded')}; actors judged {sum(1 for x in acts if x.get('judged'))}; chance trials "
              f"{sum(len(x.get('chance', [])) for x in acts)} (judged across runs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
