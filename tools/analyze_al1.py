#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""AL1 analysis (docs/al1.md): the probe's alias reads judged against the engine's fills, and the twin leveled lists
drawn with and without the epic-chance global compared. Writes analysis-al1.json into the run.

The decision rules are docs/al1.md's, fixed before the first run. References are reported by their place in the
engine's list (or as created, or by role), never by form ID, in every field the summary takes."""
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import sys

from analyze_it1 import INTEGER, NUMBER, homogeneity, inventory_words, probe_lines
from experiment_core import write_json

GRID = 4096.0  # units of one exterior cell
LOADED_RADIUS = 2  # cells around the player's (the game's default 5 x 5 loaded grid)
JUDGED_PHASE = "t300"
P_DIFFERS = 0.001
P_SUGGESTIVE = 0.01
CREATED_BYTE = 0xFF


def _id(word):
    """A form ID as the probe writes it (a signed decimal) to the unsigned load-order form ID."""
    return int(word) % (1 << 32) if INTEGER.fullmatch(word) else None


def _num(word):
    return float(word) if NUMBER.fullmatch(word) else None


def parse_ref(words):
    """RefText's words to a dict, None for `0`, or 'malformed'."""
    if words == ["0"]:
        return None
    if len(words) != 8 or not all(NUMBER.fullmatch(w) for w in words):
        return "malformed"
    i = [_id(w) for w in words[:5]]
    if None in i:
        return "malformed"
    return dict(id=i[0], base=i[1], cell=i[2], disabled=i[3], loaded=i[4], pos=[_num(w) for w in words[5:8]])


def quest_state(words):
    if len(words) < 2 or not all(INTEGER.fullmatch(w) for w in words[:2]):
        return None
    return dict(running=int(words[0]), stage=int(words[1]))


def read_alias(lines, kind):
    """One alias read: dict(state, quest, ref | count, members, end)."""
    if not lines:
        return dict(state="no answer")
    k, w = lines[0]
    if kind == "ref":
        if k != "aliasref":
            return dict(state="malformed")
        if w == ["none"]:
            return dict(state="no quest")
        q = quest_state(w)
        if q is None:
            return dict(state="malformed")
        if w[2:] == ["-1"]:
            return dict(state="not a reference alias", quest=q)
        ref = parse_ref(w[2:])
        if ref == "malformed":
            return dict(state="malformed", quest=q)
        return dict(state="empty" if ref is None else "filled", quest=q, ref=ref)
    if k != "collection":
        return dict(state="malformed")
    if w == ["none"]:
        return dict(state="no quest")
    q = quest_state(w)
    if q is None or len(w) != 3 or not INTEGER.fullmatch(w[2]):
        return dict(state="malformed")
    count = int(w[2])
    if count == -1:
        return dict(state="not a collection alias", quest=q)
    members, end = [], None
    for kk, ww in lines[1:]:
        if kk == "member" and ww and INTEGER.fullmatch(ww[0]):
            members.append(parse_ref(ww[1:]))
        elif kk == "collectionend" and ww and INTEGER.fullmatch(ww[0]):
            end = int(ww[0])
    if any(m == "malformed" for m in members):
        return dict(state="malformed", quest=q, count=count)
    return dict(state="empty" if count == 0 else "filled", quest=q, count=count, members=members, end=end,
                complete=len(members) == min(count, 200) and end is not None)


def describe_ref(ref, t, targets):
    """A reference in neutral terms: its place in the engine's list, created, or which target's engine reference."""
    if ref is None:
        return "none"
    out = []
    refs = t["engine"].get("refs", [])
    if ref["id"] in refs:
        out.append(f"engine #{refs.index(ref['id'])}")
    if ref["id"] >> 24 == CREATED_BYTE:
        out.append("created")
    for role, other in targets.items():
        if other is not t and ref["id"] in other["engine"].get("refs", []):
            out.append("engine reference of " + role)
    return ", ".join(out) or "another reference"


def kendall(a, b):
    """Normalised Kendall distance between two orders of the same items (0 same, 1 reversed)."""
    pos = {x: i for i, x in enumerate(b)}
    seq = [pos[x] for x in a if x in pos]
    n = len(seq)
    if n < 2:
        return 0.0
    bad = sum(1 for i in range(n) for j in range(i + 1, n) if seq[i] > seq[j])
    return round(bad / (n * (n - 1) / 2), 4)


def orders(t):
    """The candidate orders named before the run (docs/al1.md)."""
    engine = list(t["engine"].get("refs", []))
    cands = {c["ref"]: c for c in t.get("candidates") or []}
    out = {"the engine's order": engine}
    if cands and set(cands) == set(engine):
        out["placement order"] = sorted(engine, key=lambda r: cands[r]["seq"])
    out["form ID order"] = sorted(engine)
    for name in list(out):
        out[name + " reversed"] = out[name][::-1]
    return out


def judge_collection(t, r):
    """Rows 1 and 2."""
    engine = t["engine"].get("refs", [])
    v = dict(state=r["state"], quest=r.get("quest"), count=r.get("count"), engine_count=len(engine))
    if r["state"] != "filled":
        v["verdict"] = "open: " + r["state"]
        if r["state"] == "empty":
            v["verdict"] = "empty" if t["engine"]["status"] in ("none",) else "open: empty at the judged read"
        return v
    ids = [m["id"] for m in r["members"]]
    v.update(members_read=len(ids), complete=r["complete"], end_count=r["end"],
             in_engine_list=sum(1 for i in ids if i in engine), not_in_engine_list=sum(1 for i in ids if i not in engine),
             engine_missing=sum(1 for e in engine if e not in ids),
             members=[dict(engine_index=engine.index(m["id"]) if m["id"] in engine else None,
                           created=m["id"] >> 24 == CREATED_BYTE, disabled=m["disabled"], loaded=m["loaded"])
                      for m in r["members"]])
    if t["engine"]["status"] == "open":
        v["verdict"] = "reported"
        return v
    same_set = sorted(ids) == sorted(engine)
    v["same_members"] = same_set
    v["count_matches"] = r["count"] == len(engine)
    named = orders(t)
    v["order"] = ([name for name, o in named.items() if o == ids] or ["another order"]) if same_set else None
    v["kendall_to"] = {name: kendall(ids, o) for name, o in named.items() if not name.endswith("reversed")} \
        if same_set else None
    if v["count_matches"] and same_set:
        v["verdict"] = "confirmed" if "the engine's order" in v["order"] else "confirmed, other order"
    else:
        v["verdict"] = "differs"
    return v


def grid(pos):
    return math.floor(pos[0] / GRID), math.floor(pos[1] / GRID)


def labels_for(t, ref, player, at):
    """Row 3's labels that hold for the chosen reference (docs/al1.md); several may hold together."""
    if ref is None:
        return ["empty"]
    engine = t["engine"]["refs"]
    cands = t.get("candidates") or []
    out = []
    if ref["id"] not in engine:
        return ["not a candidate"]
    if ref["id"] == engine[0]:
        out.append("engine first overall")
    by_seq = min(cands, key=lambda c: c["seq"]) if cands else None
    if by_seq and ref["id"] == by_seq["ref"]:
        out.append("placement first overall")
    if player and at:
        pg = grid(player)
        near = [c for c in cands if not c["interior"] and c["world"] == at["world"] and
                max(abs(grid(c["pos"])[0] - pg[0]), abs(grid(c["pos"])[1] - pg[1])) <= LOADED_RADIUS]
        if near:
            if ref["id"] == near[0]["ref"]:
                out.append("engine first among the loaded")
            if ref["id"] == min(near, key=lambda c: c["seq"])["ref"]:
                out.append("placement first among the loaded")
        same_world = [c for c in cands if not c["interior"] and c["world"] == at["world"]]
        if same_world:
            closest = min(same_world, key=lambda c: math.dist(c["pos"], player))
            if ref["id"] == closest["ref"]:
                out.append("closest to the player")
    return out or ["other"]


def judge_ref(t, r, targets, reads_by):
    """Rows 3 (outside the loaded cases), 4 and 5."""
    v = dict(state=r["state"], quest=r.get("quest"))
    ref = r.get("ref")
    if r["state"] in ("filled", "empty"):
        v["value"] = describe_ref(ref, t, targets)
        if ref:
            v.update(disabled=ref["disabled"], loaded=ref["loaded"])
    if r["state"] not in ("filled", "empty"):
        v["verdict"] = "open: " + r["state"]
        return v
    fill = t.get("fill")
    if fill == "created":
        if ref is None:
            v["verdict"] = "open: empty" if not (r.get("quest") or {}).get("running") else "differs: empty"
            return v
        v["created_byte"] = ref["id"] >> 24 == CREATED_BYTE
        v["base_matches"] = ref["base"] == t["created_base"]
        v["verdict"] = "confirmed" if v["created_byte"] and v["base_matches"] else "differs"
        return v
    if fill == "external":
        src = reads_by.get(t["source"])
        same = src is not None and src.get("ref") is not None and ref is not None and src["ref"]["id"] == ref["id"]
        v["equals_source"] = same
        v["equals_engine"] = ref is not None and ref["id"] in t["engine"]["refs"]
        v["verdict"] = ("confirmed" if same and v["equals_engine"] else "open: empty" if ref is None and not
                        (r.get("quest") or {}).get("running") else "differs")
        return v
    if ref is None:
        v["verdict"] = "open: empty, quest not running" if not (r.get("quest") or {}).get("running") else \
            "differs: empty"
        return v
    v["verdict"] = "confirmed" if ref["id"] == t["engine"]["refs"][0] and len(t["engine"]["refs"]) == 1 else (
        "differs" if t["engine"]["status"] == "one" else "reported")
    return v


def player_at(lines):
    if lines and lines[0][0] == "player" and len(lines[0][1]) >= 7:
        w = lines[0][1]
        return [_num(x) for x in w[:3]], int(float(w[6])) if _num(w[6]) is not None else None
    return None, None


def aliases(found, reads, inputs):
    targets = {t["role"]: t for t in inputs.get("targets", [])}
    loaded = {c["role"]: c for c in inputs.get("loaded", []) + inputs.get("cluster", [])}
    phases, out, starts, clocks, seen = {}, [], [], [], {}
    where = {}
    for r in reads:
        lines = found.get(r["tag"], [])
        if r["question"] == "clock":
            w = lines[0][1] if lines and lines[0][0] == "clock" else []
            clocks.append(dict(phase=r["phase"], real=_num(w[0]) if w else None,
                               game_days=_num(w[1]) if len(w) > 1 else None))
        elif r["question"] == "where":
            where[r["phase"]] = player_at(lines)
        elif r["question"] == "start":
            w = lines[0][1] if lines and lines[0][0] == "start" else None
            line = None if w is None else ["none"] if w == ["none"] else dict(zip(
                ("running_before", "stopped", "started", "running_after", "stage"),
                [int(x) if INTEGER.fullmatch(x) else None for x in w]))
            starts.append(dict(case=r["case"], target=r["target"], restart=r["restart"], line=line))
            # The case's reference aliases read in the same call, right after Start (version 3).
            names = r.get("aliases") or {}
            for k, ww in lines[1:]:
                if k != "startref" or not ww or ww[0] not in names:
                    continue
                quest = dict(running=line["running_after"], stage=line["stage"]) if isinstance(line, dict) else None
                if ww[1:] == ["-1"]:
                    got = dict(state="not a reference alias", quest=quest)
                else:
                    ref = parse_ref(ww[1:])
                    got = (dict(state="malformed", quest=quest) if ref == "malformed" else
                           dict(state="empty" if ref is None else "filled", quest=quest, ref=ref))
                phases.setdefault("start " + r["case"], {})[names[ww[0]]] = got
        elif r["question"] == "candidate":
            w = lines[0][1] if lines and lines[0][0] == "ref" else None
            ref = parse_ref(w) if w else "malformed"
            t = targets[r["target"]]
            if isinstance(ref, dict):
                record = next((c["pos"] for c in t.get("candidates") or [] if c["ref"] == ref["id"]), None)
                seen[(r["phase"], r["target"])] = dict(
                    found=True, loaded=ref["loaded"], disabled=ref["disabled"],
                    moved_from_record=None if record is None else round(math.dist(record, ref["pos"]), 1),
                    player_distance=None)
                seen[(r["phase"], r["target"])]["_pos"] = ref["pos"]
            else:
                seen[(r["phase"], r["target"])] = dict(found=False)
        elif r["question"] == "alias":
            t = targets[r["target"]]
            phases.setdefault(r["phase"], {})[r["target"]] = read_alias(lines, t["kind"])
    for phase, got in phases.items():
        case = loaded.get(phase.split(" ", 1)[1]) if " " in phase else None
        player = (where.get(phase) or where.get("before " + case["role"] if case else "") or (None, None))[0]
        for role, r in got.items():
            t = targets[role]
            if t["kind"] == "collection":
                v = judge_collection(t, r)
            else:
                v = judge_ref(t, r, targets, got)
                if t["row"] == 3:
                    v["labels"] = labels_for(t, r.get("ref"), player, (case or {}).get("at"))
                    if r["state"] in ("filled", "empty"):
                        v["verdict"] = "empty" if v["labels"] == ["empty"] else "fits " + " and ".join(v["labels"])
            c = seen.get((phase, role))
            if c is not None:
                c = dict(c)
                pos = c.pop("_pos", None)
                if pos and player:
                    c["player_distance"] = round(math.dist(pos, player), 1)
                v["candidate"] = c
            out.append(dict(phase=phase, target=role, row=t["row"], **v))
    return out, starts, clocks, {k: dict(position=v[0], level=v[1]) for k, v in where.items()}


def verdicts(rows, part):
    """One verdict per target (docs/al1.md): rows 1, 2 and 5 at t300; rows 3 and 4 after their loaded case."""
    out = {}
    if part == "C":  # every start of a cluster case is judged (docs/al1.md, version 4)
        for row in rows:
            if row["phase"].startswith("start "):
                out[row["target"] + " at " + row["phase"][6:]] = dict(
                    row=row["row"], phase=row["phase"], verdict=row["verdict"],
                    **({"labels": row["labels"]} if "labels" in row else {}))
        return out
    for row in rows:
        role, phase = row["target"], row["phase"]
        judged = (phase == "start " + _case_of(role, row) if row["row"] in (3, 4) and _case_of(role, row) else
                  phase == JUDGED_PHASE)
        if part == "P":
            judged = phase in ("t0", "start " + _case_of(role, row))
        if judged:
            out[role] = dict(row=row["row"], phase=phase, verdict=row["verdict"],
                             **({"labels": row["labels"]} if "labels" in row else {}))
    return out


_CASES = {}


def _case_of(role, row):
    return _CASES.get(role, "")


# ---------------------------------------------------------------------------- part 2: draws

def draw_lines(lines):
    """[(value, weight, ammo_value, ammo_count, ammo_forms, outcome)] from vdraw lines, outcome the non-ammo
    inventory as a sorted tuple of (form, count); and the start and end lines."""
    out, start, end = [], None, None
    for k, w in lines:
        if k == "vdrawstart":
            start = w
        elif k == "vdrawend":
            end = w
        elif k == "vdraw" and len(w) >= 6:
            try:
                value, weight, av, ac, na = int(w[1]), float(w[2]), int(w[3]), int(w[4]), int(w[5])
            except ValueError:
                out.append(None)
                continue
            ammo = {_id(x) for x in w[6:6 + na]}
            inv = inventory_words(w[6 + na:], False)
            if inv is None:
                out.append(None)
                continue
            items = tuple(sorted((f % (1 << 32), c) for f, c in inv if f % (1 << 32) not in ammo))
            out.append((value, weight, av, ac, len(ammo), items))
    return out, start, end


def compare(a, b):
    """The five measures of docs/al1.md between two samples of draws; (verdict, measures)."""
    def sample(draws, fn):
        return Counter(fn(d) for d in draws)
    measures = {
        "items": lambda d: d[5],
        "value_without_ammo": lambda d: d[0] - d[2],
        "weight": lambda d: round(d[1], 2),
        "ammo_count": lambda d: d[3],
        "nothing": lambda d: not d[5],
    }
    out = {}
    for name, fn in measures.items():
        same, p = homogeneity(sample(a, fn), sample(b, fn))
        out[name] = dict(p=None if p is None else round(p, 6), same=same)
    ps = [m["p"] for m in out.values() if m["p"] is not None]
    low = min(ps) if ps else None
    verdict = ("open: no draws" if low is None else "differs" if low < P_DIFFERS else
               "suggestive" if low < P_SUGGESTIVE else "no difference seen")
    return verdict, out


def summary(draws):
    ok = [d for d in draws if d]
    if not ok:
        return dict(n=0)
    nv = [d[0] - d[2] for d in ok]
    return dict(n=len(ok), malformed=len(draws) - len(ok), mean_value_without_ammo=round(sum(nv) / len(nv), 3),
                mean_weight=round(sum(d[1] for d in ok) / len(ok), 3),
                mean_ammo_count=round(sum(d[3] for d in ok) / len(ok), 3),
                with_ammo=sum(1 for d in ok if d[3] > 0), nothing=sum(1 for d in ok if not d[5]),
                distinct_items=len({d[5] for d in ok}), distinct_values=len(set(nv)))


def instance_control(*sides):
    """The value measure's control (docs/al1.md): the most distinct values without ammunition that one drawn set of
    items took, over the sides; above 1, the value reads more than the base forms."""
    most = 0
    for side in sides:
        if not side:
            continue
        seen = {}
        for d in side["draws"]:
            seen.setdefault(d[5], set()).add(d[0] - d[2])
        most = max([most] + [len(v) for k, v in seen.items() if k])
    return most


def draws_rows(found, reads, b, greads=None):
    """Part 2 (docs/al1.md): per pair, with against without at the record value; after the set test, the repeat
    against the record-value draws of the same list."""
    got = {}
    for r in reads:
        if r["question"] == "draws":
            d, start, end = draw_lines(found.get(r["tag"], []))
            got[(r["pair"], r["side"], r["phase"])] = dict(draws=[x for x in d if x], all=d, asked=r["draws"],
                                                            complete=end is not None, kind=r["kind"],
                                                            global_role=r["global_role"],
                                                            level=int(start[0]) if start and start[0] != "none" else None)
    rows = []
    for pair in b.get("pairs", []):
        role = pair["role"]
        for phase in ("record value", "pilot"):
            w, wo = got.get((role, "with_lvsg", phase)), got.get((role, "without", phase))
            if not w and not wo:
                continue
            verdict, measures = compare(w["draws"] if w else [], wo["draws"] if wo else [])
            rows.append(dict(pair=role, phase=phase, kind=pair["kind"], global_role=pair["global_role"],
                             global_record_value=b["globals"][pair["global_role"]].get("record_value"),
                             with_lvsg=summary(w["all"]) if w else None, without=summary(wo["all"]) if wo else None,
                             complete=bool(w and wo and w["complete"] and wo["complete"]),
                             measures=measures, verdict=verdict if phase == "record value" else "reported",
                             value_sees_instances=instance_control(w, wo)))
        after = got.get((role, "with_lvsg", "second value"))
        if after:
            before = got.get((role, "with_lvsg", "record value"))
            wo = got.get((role, "without", "record value"))
            g = b["globals"][pair["global_role"]]
            read_back = next((x["value"] for x in (greads or []) if x["global_role"] == pair["global_role"]
                              and x["phase"] == "after console set"), None)
            v1, m1 = compare(before["draws"] if before else [], after["draws"])
            v2, m2 = compare(after["draws"], wo["draws"] if wo else [])
            took = read_back is not None and read_back == g["second_value"]
            rows.append(dict(pair=role, phase="second value", kind=pair["kind"], global_role=pair["global_role"],
                             global_record_value=g.get("record_value"), global_second_value=g["second_value"],
                             global_read_back=read_back, after=summary(after["all"]), complete=after["complete"],
                             value_sees_instances=instance_control(after, before),
                             against_record_value=dict(verdict=v1 if took else "open: the global did not take the "
                                                       "value", measures=m1),
                             against_without=dict(verdict=v2, measures=m2)))
    return rows


def global_reads(found, reads):
    out = []
    for r in reads:
        lines = found.get(r["tag"], [])
        if r["question"] == "global":
            w = lines[0][1] if lines and lines[0][0] == "global" else None
            out.append(dict(global_role=r["global_role"], phase=r["phase"], asked=r.get("asked"),
                            value=None if not w or w == ["none"] else _num(w[0])))
        elif r["question"] == "setglobal":
            w = lines[0][1] if lines and lines[0][0] == "setglobal" else None
            out.append(dict(global_role=r["global_role"], phase="setvalue", asked=r.get("asked"),
                            before=_num(w[0]) if w and len(w) == 2 else None,
                            after=_num(w[1]) if w and len(w) == 2 else None))
    return out


def set_test(greads, b):
    """Whether each route changed the constant globals (docs/al1.md): the native SetValue on one, the console's `set`
    on every one; `changed` when the read-back value is the asked one."""
    def changed(g):
        if not g or g.get("value") is None:
            return None
        return g["value"] == g["asked"]
    st = b["set_test"]
    native = next((g for g in greads if g["global_role"] == st["global_role"] and g["phase"] == "after setvalue"), None)
    console = {g["global_role"]: g for g in greads if g["phase"] == "after console set"}
    # Version 1 (the first pilot) set by the console first, then SetValue to the same value: SetValue's read cannot
    # tell whether it changed anything.
    v1 = "native_value" not in st
    out = dict(setvalue=dict(global_role=st["global_role"], asked=st.get("native_value", st.get("value")),
                             read_back=native and native.get("value"), changed=None if v1 else changed(native)),
               console={role: dict(record_value=b["globals"][role].get("record_value"), asked=g["asked"],
                                   read_back=g.get("value"), changed=changed(g)) for role, g in console.items()})
    out["verdict"] = dict(setvalue="open: read after the console's set (version 1)" if v1 else
                          {True: "changed", False: "unchanged"}.get(out["setvalue"]["changed"], "open"),
                          console=("changed" if console and all(changed(g) for g in console.values()) else
                                   "unchanged" if console and not any(changed(g) for g in console.values()) else
                                   "mixed" if console else "open"))
    return out


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    experiment = plan["experiment"]
    reads, inputs = experiment["reads"], experiment["inputs"]
    part = experiment["part"]
    result = dict(method="probe user log (papyrus/osp_probe.psc) by tag; decision rules in docs/al1.md",
                  part=part, design_sha256=experiment["design_sha256"], design_version=experiment["design_version"],
                  reported_only=part == "P")
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run")
        write_json(run / "analysis-al1.json", result)
        return result
    data = log.read_bytes()
    found = probe_lines(data.decode("latin-1"))
    result["probe_log"] = dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                               lines=sum(len(v) for v in found.values()), calls=len(reads),
                               answered=sum(1 for r in reads if found.get(r["tag"])),
                               marks=sum(1 for k in found if k.startswith("m")))
    _CASES.clear()
    for c in inputs.get("loaded", []) if part != "C" else []:
        for role in c["reads"]:
            _CASES.setdefault(role, c["role"])
    rows, starts, clocks, where = aliases(found, reads, inputs)
    if rows:
        result.update(alias_rows=rows, starts=starts, clocks=clocks, player=where, verdicts=verdicts(rows, part))
        first = {}
        for row in rows:  # what changed for a target between its reads
            first.setdefault(row["target"], []).append((row["phase"], row.get("value") or row.get("count")))
        result["changes_between_reads"] = {k: v for k, v in first.items() if len({str(x[1]) for x in v}) > 1}
    b = inputs.get("b")
    if b and any(r["question"] in ("draws", "global") for r in reads):
        g = global_reads(found, reads)
        result["globals"] = g
        if any(x["phase"] in ("after console set", "after setvalue") for x in g):
            result["set_test"] = set_test(g, b)
        result["draws"] = draws_rows(found, reads, b, g)
        result["clocks"] = result.get("clocks") or [
            dict(phase=r["phase"], real=_num(found[r["tag"]][0][1][0]) if found.get(r["tag"]) else None)
            for r in reads if r["question"] == "clock"]
    write_json(run / "analysis-al1.json", result)
    return result


def main(argv):
    if len(argv) != 1:
        raise SystemExit("usage: analyze_al1.py RUN")
    a = analyse(argv[0])
    p = a.get("probe_log") or {}
    v = {k: x["verdict"] for k, x in a.get("verdicts", {}).items()}
    d = {f"{x['pair']} {x['phase']}": x.get("verdict") or x.get("against_record_value", {}).get("verdict")
         for x in a.get("draws", [])}
    print(f"AL1 part {a['part']}: {p.get('answered')} of {p.get('calls')} probe calls answered; aliases {v}; "
          f"draws {d}; set test {a.get('set_test', {}).get('verdict')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
