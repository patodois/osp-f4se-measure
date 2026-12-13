# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF15's analysis (docs/cf15-preregistration.md): one run of part A from the level-1 save. Each reference alias read
is judged against the engine's prediction fixed in the private input; an alias the probe answers is not a reference
alias (-1) is never judged as empty (CF9's open alias was a collection alias read that way). Records appear by role,
never by form ID or name.
usage: analyze_cf15.py RUN"""
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import sys

from analyze_it1 import INTEGER, probe_lines
from experiment_core import write_json
import cf15_design as D


def _lines(found, read, kind):
    return [w for k, w in found.get(read["tag"], []) if k == kind]


def _line(found, read, kind):
    xs = _lines(found, read, kind)
    return xs[0] if xs else None


def ref_text(words):
    """(form, base) of RefText's words, 0 for none; None when malformed."""
    if words == ["0"]:
        return 0
    if not words or len(words) != 8 or not all(INTEGER.fullmatch(w) for w in words[:5]):
        return None
    return int(words[0]) & 0xFFFFFFFF, int(words[1]) & 0xFFFFFFFF


def held(words):
    """An AliasRef answer: dict(state, running, form, base). state is 'no_quest', 'not_reference_alias', 'empty',
    'ref' or 'malformed'."""
    if words == ["none"]:
        return dict(state="no_quest")
    if not words or len(words) < 3 or not all(INTEGER.fullmatch(w) for w in words[:2]):
        return dict(state="malformed")
    running = int(words[0])
    if words[2:] == ["-1"]:
        return dict(state="not_reference_alias", running=running)
    r = ref_text(words[2:])
    if r is None:
        return dict(state="malformed", running=running)
    if r == 0:
        return dict(state="empty", running=running, form=0, base=0)
    return dict(state="ref", running=running, form=r[0], base=r[1])


def collection(found, read):
    """An AliasCollection answer: dict(state, running, members [form...])."""
    head = _line(found, read, "collection")
    if head == ["none"]:
        return dict(state="no_quest")
    if not head or len(head) != 3 or not all(INTEGER.fullmatch(w) for w in head):
        return dict(state="malformed")
    running, count = int(head[0]), int(head[2])
    if count == -1:
        return dict(state="not_collection_alias", running=running)
    members = []
    for w in _lines(found, read, "member"):
        r = ref_text(w[1:])
        members.append(None if r is None else r if r == 0 else r[0])
    end = _line(found, read, "collectionend")
    ok = len(members) == min(count, 200) and None not in members and end is not None
    return dict(state="collection" if ok else "malformed", running=running, count=count, members=members)


def _protocol(disagree, enough):
    """EX1's protocol, as CF9's: refuted when at least two judged cases disagree; confirmed when none does and enough
    were judged; inconclusive otherwise (one disagreeing case is reported)."""
    return "refuted" if disagree >= 2 else "confirmed" if not disagree and enough else "inconclusive"


def _tally(cases, minimum):
    judged = [c for c in cases if c["judged"]]
    bad = sum(1 for c in judged if not c["agree"])
    return dict(read=len(cases), judged=len(judged), agree=len(judged) - bad, disagree=bad,
                states=dict(Counter(c["state"] for c in cases)), verdict=_protocol(bad, len(judged) >= minimum))


def _plain(found, r, expect):
    """A reference alias of a quest read at the save: judged when the quest runs and the alias answers as a
    reference alias; agrees when it holds the expected reference."""
    h = held(_line(found, r, "aliasref"))
    judged = h["state"] in ("empty", "ref") and h.get("running") == 1
    return dict(role=r["role"], state=h["state"] if h.get("running", 1) == 1 else "quest_not_running",
                judged=judged, agree=judged and h["form"] == expect, held=h)


def _started(found, reads):
    """role -> (start words, {alias: held}) of each StartQuest call; judged when the quest was not running before
    and Start returned true."""
    out = {}
    for r in reads:
        if r.get("question") != "start":
            continue
        s = _line(found, r, "start")
        refs = {}
        for w in _lines(found, r, "startref"):
            if w and INTEGER.fullmatch(w[0]):
                a = int(w[0])
                refs[a] = dict(state="not_reference_alias") if w[1:] == ["-1"] else held(["1", "0"] + w[1:])
        ok = bool(s) and len(s) == 5 and all(INTEGER.fullmatch(x) for x in s) and s[0] == "0" and s[2] == "1"
        out[r["role"]] = dict(read=r, words=s, judged=ok, refs=refs)
    return out


def analyse_reads(found, reads, inputs):
    by_q = defaultdict(list)
    for r in reads:
        by_q[r.get("question")].append(r)
    V, rep = {}, {}
    starts = _started(found, reads)
    start_cases = defaultdict(list)
    for role, s in starts.items():
        for a in s["read"]["aliases"]:
            h = s["refs"].get(a["alias"], dict(state="malformed"))
            judged = s["judged"] and bool(a["judged"]) and h["state"] in ("empty", "ref")
            start_cases[a["rule"]].append(dict(role=f"{role}.{a['alias']}", state=h["state"] if s["judged"] else
                                               "start_not_judged", judged=judged,
                                               agree=judged and h["form"] == a["expect"]))
    # one-row location fills, at the save and at quest start
    cases = [_plain(found, r, r["expect"]) for r in by_q["location"]] + start_cases["location"]
    V[D.RULES["location"]] = _tally(cases, D.MIN["location"])
    # several rows, one reference (only new references judged)
    cases = []
    for r in by_q["distinct"]:
        c = _plain(found, r, r["expect"])
        c["judged"] = c["judged"] and bool(r["judged"])
        cases.append(c)
    V[D.RULES["distinct"]] = _tally(cases, D.MIN["distinct"])
    # shared location and ref type: per alias (which reference) and per group (the set of references)
    cases, groups = [], defaultdict(list)
    for r in by_q["shared"]:
        c = _plain(found, r, r["expect"])
        cases.append(c)
        groups[r["group"]].append((r, c))
    full = {g: xs for g, xs in groups.items() if all(c["judged"] for _, c in xs)}
    for g, xs in groups.items():
        if g not in full:
            for _, c in xs:
                c["judged"] = False
    t = _tally(cases, D.MIN["shared_aliases"])
    set_agree = sum(1 for xs in full.values() if sorted(c["held"]["form"] for _, c in xs) == xs[0][0]["members"])
    t.update(groups=len(groups), groups_judged=len(full), groups_same_set=set_agree,
             groups_same_order=sum(1 for xs in full.values() if all(c["agree"] for _, c in xs)))
    if len(full) < D.MIN["shared_groups"] and t["verdict"] == "confirmed":
        t["verdict"] = "inconclusive"
    V[D.RULES["shared"]] = t
    # placed references of the location's cells
    V[D.RULES["placed"]] = _tally([_plain(found, r, r["expect"]) for r in by_q["placed"]], D.MIN["placed"])
    # unique actors (and the player's base), at the save and at quest start
    cases = [_plain(found, r, r["expect"]) for r in by_q["unique"]] + start_cases["unique"]
    t = _tally(cases, D.MIN["unique"])
    pl = [c for r, c in zip(by_q["unique"], cases) if r["player"]]
    t.update(player_base_judged=sum(c["judged"] for c in pl), player_base_agree=sum(c["agree"] for c in pl))
    V[D.RULES["unique"]] = t
    # forced references: running quests hold it; a quest not running holds none
    cases = [_plain(found, r, r["expect"]) for r in by_q["forced"]] + start_cases["forced"]
    stopped = []
    for r in by_q["stopped"]:
        h = held(_line(found, r, "aliasref"))
        judged = h["state"] in ("empty", "ref") and h.get("running") == 0
        stopped.append(dict(role=r["role"], state=h["state"] if h.get("running", 0) == 0 else "quest_running",
                            judged=judged, agree=judged and h["form"] == 0))
    t = _tally(cases + stopped, D.MIN["forced"])
    running_judged = sum(c["judged"] for c in cases)
    t.update(running_judged=running_judged, stopped=_tally(stopped, 0))
    if running_judged < D.MIN["forced"] and t["verdict"] == "confirmed":
        t["verdict"] = "inconclusive"
    V[D.RULES["forced"]] = t
    # created references: the base, a run-time reference, the same at the start and at the end
    first = {r["role"]: held(_line(found, r, "aliasref")) for r in by_q["created"] if r["phase"] == "start"}
    cases = []
    for r in by_q["created"]:
        if r["phase"] != "end":
            continue
        a, b = first.get(r["role"], dict(state="malformed")), held(_line(found, r, "aliasref"))
        judged = a["state"] in ("empty", "ref") and b["state"] in ("empty", "ref") and a["running"] == b["running"] == 1
        agree = judged and a["state"] == "ref" and a["form"] >> 24 == D.CREATED_INDEX and a["base"] == r["object"] \
            and b["form"] == a["form"]
        cases.append(dict(role=r["role"], state=a["state"], judged=judged, agree=agree,
                          created_index=a.get("form", 0) >> 24 == D.CREATED_INDEX, same_base=a.get("base") == r["object"],
                          kept=judged and b["form"] == a["form"]))
    t = _tally(cases, D.MIN["created"])
    t.update(created_index=sum(c["created_index"] for c in cases if c["judged"]),
             same_base=sum(c["same_base"] for c in cases if c["judged"]), kept=sum(c["kept"] for c in cases))
    V[D.RULES["created"]] = t
    # borrowed aliases: the same reference as the alias they name, read in the same block
    src = {r["role"]: held(_line(found, r, "aliasref")) for r in by_q["source"]}
    cases = []
    for r in by_q["external"]:
        h, s = held(_line(found, r, "aliasref")), src.get(r["source"], dict(state="malformed"))
        judged = h["state"] in ("empty", "ref") and h.get("running") == 1 and s["state"] in ("empty", "ref")
        cases.append(dict(role=r["role"], state=h["state"], judged=judged, agree=judged and h["form"] == s["form"],
                          with_ref=judged and s["state"] == "ref"))
    t = _tally(cases, D.MIN["external"])
    t["with_reference"] = sum(c["with_ref"] for c in cases)
    t["with_reference_agree"] = sum(c["with_ref"] and c["agree"] for c in cases)
    if t["with_reference"] < D.MIN["external_with_ref"] and t["verdict"] == "confirmed":
        t["verdict"] = "inconclusive"
    V[D.RULES["external"]] = t
    # collections: the distinct rows of the type, in first-row order (here none)
    cases = []
    for r in by_q["collection"]:
        c = collection(found, r)
        judged = c["state"] == "collection" and c["running"] == 1
        cases.append(dict(role=r["role"], state=c["state"], judged=judged, agree=judged and c["members"] == r["expect"],
                          count=c.get("count")))
    t = _tally(cases, D.MIN["collections"])
    t["counts"] = sorted(c["count"] for c in cases if c["judged"])
    V[D.RULES["collection"]] = t
    # voice type: the held actor's base among the bases whose voice type the conditions name
    vin = {v["role"]: v for v in inputs["save"]["voice"]}
    cases = []
    for r in by_q["voice"]:
        h, v = held(_line(found, r, "aliasref")), vin[r["role"]]
        acc = {D.form_of(inputs, k) for k in v["accept"]}
        rej = {D.form_of(inputs, k) for k in v["reject"]}
        judged = h["state"] == "ref" and h.get("running") == 1 and h["base"] in acc | rej
        cases.append(dict(role=r["role"], state=h["state"] if h["state"] != "ref" or judged else "base_not_resolved",
                          judged=judged, agree=judged and h["base"] in acc))
    V[D.RULES["voice"]] = _tally(cases, D.MIN["voice"])
    # reported, never judged: CF9's open alias read both ways, the started quests, the player, the inventories
    ctl = {}
    for r in by_q["control_ref"]:
        ctl["as_reference_alias"] = held(_line(found, r, "aliasref"))["state"]
    for r in by_q["control_collection"]:
        c = collection(found, r)
        ctl.update(as_collection=c["state"], count=c.get("count"), members_as_predicted=c.get("members") == r["expect"])
    before = defaultdict(list)
    for r in by_q["before"]:
        before[r["role"]].append(held(_line(found, r, "aliasref"))["state"])
    after = defaultdict(list)
    for r in by_q["after"]:
        after[r["role"]].append(held(_line(found, r, "aliasref")).get("form"))
    rep["control"] = ctl
    rep["starts"] = {role: dict(start=s["words"], judged=s["judged"], before=before.get(role),
                                kept_at_end=[s["refs"].get(a["alias"], {}).get("form") for a in s["read"]["aliases"]]
                                == after.get(role)) for role, s in starts.items()}
    items = defaultdict(dict)
    for r in by_q["items"]:
        w = _line(found, r, "inventory")
        items[r["role"]][r["phase"]] = int(w[3]) if w and len(w) >= 4 and INTEGER.fullmatch(w[3]) else None
    rep["inventory_entries"] = dict(items)
    rep["player"] = [(_line(found, r, "player") or [])[:1] for r in by_q["where"]]
    rep["dropped"] = D.DROPPED
    return V, rep


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    result = dict(method="probe user log (papyrus/osp_probe.psc); predictions and decision criteria in "
                  "docs/cf15-preregistration.md", part=e["part"], design_sha256=e["design_sha256"],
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
        V, rep = analyse_reads(found, reads, e["inputs"])
        result.update(verdicts=V, reported=rep)
    write_json(run / "analysis-cf15.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_cf15.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    print(f"CF15 part A: {p.get('answered')} of {p.get('calls')} probe calls answered; verdicts {v}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
