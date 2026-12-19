# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP4's analysis (docs/tp4-preregistration.md), part 4 on the quest lab version 5: the readings of groups G15 to G19
from the probe's lines and our scripts' `ev` lines, and each rule's outcome against the engine's reading. A group's
reading is `observed` when its reads answered and its own checks hold (the quest started, the control stage ran, the
player stood where the move put it); else `inconclusive` with why. Every verdict carries `profile: test`. Our records
by role; no record of the game is named. Called by analyze_tp.analyse."""
import tp_design as D

TOLERANCE = 2.0     # units: the player read where a move put it (x and y)


def _first(own, read, kind):
    return next((l[1:] for l in own.get(read["tag"], []) if l[0] == kind), None)


def _role_of(inputs, ref_id):
    for role, r in inputs["refs"].items():
        if inputs["load_order_base"] | r["id"] == ref_id:
            return role
    return None


def _ref(words):
    """The reference's load-order form ID from a RefText (0 for none), or None when unreadable."""
    try:
        return int(words[0]) & 0xFFFFFFFF
    except (TypeError, ValueError, IndexError):
        return None


def _same(word, ref_id):
    """A script's form ID word (signed, as the script engine prints it) is the load-order form ID ref_id."""
    try:
        return int(word) & 0xFFFFFFFF == ref_id
    except (TypeError, ValueError):
        return False


def _drive(reads, events, group, question, **match):
    rs = [r for r in reads if r.get("group") == group and r["question"] == question
          and all(r.get(k) == v for k, v in match.items())]
    return events.get(rs[0]["tag"], []) if rs else []


def _out(group, reading=None, why=None, **more):
    out = dict(group=group, profile="test", **more)
    out.update(dict(verdict="observed", reading=reading) if why is None else dict(verdict="inconclusive", why=why))
    return out


def g15(reads, own, inputs):
    start = next(r for r in reads if r.get("group") == "G15" and r["question"] == "startcall")
    line = _first(own, start, "start")
    held = {}
    for r in reads:
        if r.get("group") == "G15" and r["question"] == "aliasref":
            w = _first(own, r, "aliasref")
            held[r["alias"]] = None if not w or len(w) < 3 or w[2] == "-1" else _role_of(inputs, _ref(w[2:])) or (
                "empty" if _ref(w[2:]) == 0 else "other")
    group = dict(group="G15", profile="test", start_line=line, held={str(k): v for k, v in held.items()})
    if not line or len(line) < 4 or line[3] != "1" or None in held.values() or len(held) != 4:
        why = "the quest did not start or an alias read is missing"
        for k in ("conditions", "order", "disabled"):
            group[k] = _out("G15", why=why)
        return group
    a0, a1, a2, a3 = (held[k] for k in range(4))
    group["conditions"] = _out("G15", "matched" if a0 == "r_search" else "empty" if a0 == "empty" else "other")
    multi = inputs["tp4"]["multi"]
    group["order"] = _out("G15", {multi[0]: "first_placed", multi[1]: "middle", multi[2]: "last_placed"}.get(
        a1, "empty" if a1 == "empty" else "other"))
    pair = (a2, a3)
    group["disabled"] = _out("G15", {("empty", "r_hidden"): "flag_decides", ("empty", "empty"): "never",
                                     ("r_hidden", "r_hidden"): "always"}.get(pair, "other"))
    return group


def g16(reads, own, events, inputs):
    alias = next(r for r in reads if r.get("group") == "G16" and r["question"] == "aliasref")
    w = _first(own, alias, "aliasref")
    ran = {}
    for r in reads:
        if r.get("group") == "G16" and r["question"] == "stageset":
            ran[r["stage"]] = f"{r['stage']}_0" in [e[2] for e in events.get(r["tag"], [])
                                                     if e[0] == "frag" and len(e) >= 3 and e[1] == "flags"]
    more = dict(alias_words=w, ran={str(k): v for k, v in ran.items()})
    if not w or _role_of(inputs, _ref(w[2:])) != "r_marker":
        return _out("G16", why="alias 0 does not hold r_marker", **more)
    if not ran.get(30):
        return _out("G16", why="the control stage's fragment did not run", **more)
    if not ran.get(20):
        return _out("G16", "swap_differs", **more)
    return _out("G16", "alias_param" if ran.get(10) else "not_alias", **more)


def g17(reads, own, events, inputs):
    """OnLoad and OnCellAttach of r_load at the cell's load (before any drive), the trigger box's enter and leave on
    its base script and on q_trig's alias script, with the player moved in and out. OnLoad is judged only when the cell
    check read r_load's 3D as loaded; else it is inconclusive (an activator of ours has no model)."""
    load_id = inputs["load_order_base"] | inputs["refs"]["r_load"]["id"]
    trig_id = inputs["load_order_base"] | inputs["refs"]["r_trigger"]["id"]
    before = events.get("before", [])
    load = any(e[0] == "load" and len(e) >= 2 and _same(e[1], load_id) for e in before)
    attach = any(e[0] == "cellattach" and len(e) >= 2 and _same(e[1], load_id) for e in before)
    info = next((r for r in reads if r["question"] == "ref" and r.get("role") == "r_load"), None)
    w = _first(own, info, "ref") if info else None
    loaded3d = None if not w or len(w) < 5 else w[4] == "1"
    moves, trig = {}, {}
    for r in reads:
        if r.get("group") != "G17":
            continue
        if r["question"] == "console":
            evs = [e for e in events.get(r["tag"], []) if e[0] == "trigger" and len(e) >= 5]
            trig[r["move"]] = {(e[1], e[2]) for e in evs if _same(e[3], trig_id) and e[4] == "1"}
        elif r["question"] == "moved":
            pw = _first(own, r, "player")
            moves[r["move"]] = [D._number(x) for x in pw[:2]] if pw and len(pw) >= 2 else None
    want, at = [], {}
    for move in D.G17_MOVES:
        at.update(dict(move))
        want.append(dict(at))
    alias = next(r for r in reads if r.get("group") == "G17" and r["question"] == "aliasref")
    aw = _first(own, alias, "aliasref")
    out = dict(group="G17", profile="test", load_3d=loaded3d, alias_holds=aw,
               trigger={str(k): sorted(v) for k, v in trig.items()}, moves={str(k): v for k, v in moves.items()})
    out["load"] = (_out("G17", why="r_load's 3D was not read as loaded") if loaded3d is not True
                   else _out("G17", "delivered" if load else "not_delivered"))
    out["cellattach"] = _out("G17", "delivered" if attach else "not_delivered")
    bad = [n for n, x in enumerate(want) if not moves.get(n) or None in moves[n]
           or abs(moves[n][0] - x["x"]) > TOLERANCE or abs(moves[n][1] - x["y"]) > TOLERANCE]
    if bad:
        why = f"the player was not where move {bad[0]} put it"
        out["trigger"], out["alias"] = _out("G17", why=why), _out("G17", why=why)
        return out
    def pair(holder):
        enter, leave = ("enter", holder) in trig.get(0, set()), ("leave", holder) in trig.get(1, set())
        if enter and leave:
            return _out("G17", "delivered")
        if not (enter or leave):
            return _out("G17", "not_delivered")
        return _out("G17", why="one of enter and leave only")
    out["trigger"] = pair("base")
    if not aw or len(aw) < 3 or not _same(aw[2], trig_id):
        out["alias"] = _out("G17", why="the alias does not hold the trigger box")
    else:
        out["alias"] = pair("alias")
    return out


def _quest(reads, own, group, phase):
    got = {}
    for r in reads:
        if r.get("group") == group and r.get("phase") == phase and r["question"] in ("running", "stage", "stagedone"):
            w = _first(own, r, r["question"])
            got[r["question"]] = w[0] if w else None
    return got


def g18(reads, own, events):
    init = [e for e in _drive(reads, events, "G18", "drive", case="init") + _drive(reads, events, "G18", "reset")
            if e[:2] == ["questinit", "stop"]]
    call = next(r for r in reads if r.get("group") == "G18" and r["question"] == "startcall" and r["case"] == "running")
    line = _first(own, call, "start")
    again = [e for e in events.get(next(r["tag"] for r in reads if r.get("group") == "G18" and r["question"] == "start"
                                         and r.get("case") == "running"), []) if e[:2] == ["questinit", "stop"]]
    after = _quest(reads, own, "G18", "after_start")
    shutdown = [e for e in _drive(reads, events, "G18", "drive", case="shutdown") + _drive(reads, events, "G18", "stop")
                if e[:2] == ["shutdown", "stop"]]
    stopped = _quest(reads, own, "G18", "stopped")
    req = next(r for r in reads if r.get("group") == "G18" and r["question"] == "startcall" and r["case"] == "required")
    req_line = _first(own, req, "start")
    req_run = _first(own, next(r for r in reads if r.get("phase") == "required"), "running")
    req_init = [e for e in events.get(next(r["tag"] for r in reads if r.get("group") == "G18" and r["question"] == "start"
                                           and r.get("case") == "required"), []) if e[:2] == ["questinit", "required"]]
    out = dict(group="G18", profile="test", first_init=len(init), start_line=line, after_start=after,
               shutdown=shutdown, stopped=stopped,
               required_reads=dict(start_line=req_line, running=req_run, questinit=len(req_init)))
    if not req_line or len(req_line) < 4 or not req_run:
        out["required"] = _out("G18", why="the required quest's start or running read is missing")
    else:
        started = req_line[2] == "1" or req_run[0] == "1" or bool(req_init)
        out["required"] = _out("G18", "starts" if started else "fails")
    if not init or None in after.values() or len(after) != 3:
        out["start"] = _out("G18", why="the quest's first start or the reads after Start are missing")
    elif after["running"] != "1":
        out["start"] = _out("G18", "stopped", result=line)
    elif again or after["stage"] != "10" or after["stagedone"] != "1":
        out["start"] = _out("G18", "restarted", result=line)
    else:
        out["start"] = _out("G18", "running_unchanged", result=line)
    if None in stopped.values() or len(stopped) != 3 or stopped["running"] != "0":
        out["shutdown"] = _out("G18", why="the quest did not read stopped")
    elif not shutdown:
        out["shutdown"] = _out("G18", "not_delivered")
    else:
        out["shutdown"] = _out("G18", "delivered_kept" if stopped["stagedone"] == "1" else "not_kept")
    return out


def g19(reads, own, events):
    st = next(r for r in reads if r.get("group") == "G19" and r["question"] == "stageset")
    evs = events.get(st["tag"], [])
    items = [e[3] for e in evs if e[:2] == ["stageset", "item"] and len(e) >= 4 and e[2] == "10"]
    seen = [e[2] for e in evs if e[0] == "frag" and len(e) >= 3 and e[1] == "item"]
    more = dict(items=items, fragments=seen)
    if len(items) != 1:
        return _out("G19", why=f"{len(items)} stage events", **more)
    return _out("G19", {"1": "selected_entry", "0": "first_entry", "2": "last_entry"}.get(items[0], "other"), **more)


def groups(reads, own, events, inputs):
    return dict(G15=g15(reads, own, inputs), G16=g16(reads, own, events, inputs), G17=g17(reads, own, events, inputs),
                G18=g18(reads, own, events), G19=g19(reads, own, events))


def rules(groups_):
    """Each TP4 rule's outcome: `agrees` when every sub-reading it names is observed and one of the engine's,
    `departs` when all are observed and one is not the engine's, `inconclusive` otherwise. At best observed (test
    profile)."""
    out = {}
    for rule, (name, keys, engine, others) in D.TP4_RULES.items():
        g = groups_.get(name) or {}
        keys = keys if isinstance(keys, tuple) else (keys,)
        xs = [(f"{name}.{k}" if k else name, (g.get(k) if k else g) or {}) for k in keys]
        row = dict(group=name, parts=list(keys), engine=list(engine), named=list(others), profile="test",
                   readings=[x.get("reading") for _, x in xs])
        open_ = [(w, x) for w, x in xs if x.get("verdict") != "observed"]
        if open_:
            w, x = open_[0]
            row.update(verdict="inconclusive", outcome="inconclusive", why=f"{w}: {x.get('why') or x.get('verdict')}")
        elif all(r in engine for r in row["readings"]):
            row.update(verdict="observed", outcome="agrees")
        else:
            row.update(verdict="observed", outcome="departs",
                       reading=[r for r in row["readings"] if r not in engine][0])
        out[rule] = row
    return out
