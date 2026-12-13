# SPDX-License-Identifier: MIT OR Apache-2.0
"""The talk stage's analysis (docs/tp7-protocol.md): writes analysis-tp.json in a run folder of the test profile.

A smoke: what each drive produced (our scripts' lines after it, by kind), and the readings the protocol names, each
a class, never a verdict; nothing better than `observed`, labelled test profile; a run whose cell check did not pass
makes every reading `void`. Called by analyze_tp.py for part T. usage: analyze_tp.py RUN"""
import tp_design as D

DRIVES = ("start", "console", "gate", "stageset", "activate", "stop")


def attribute(lines, reads):
    """As analyze_tp.attribute, with the talk stage's drives: each `ev` line goes to the last drive's mark before it."""
    by_tag = {r["tag"]: r for r in reads}
    own, events, current = {}, {"before": []}, "before"
    for source, tag, kind, words in lines:
        if source != "probe":
            continue
        if tag == "ev":
            events.setdefault(current, []).append([kind] + words)
            continue
        own.setdefault(tag, []).append([kind] + words)
        read = by_tag.get(tag)
        if read and read["question"] in DRIVES and current != tag:
            current = tag
            events.setdefault(tag, [])
    return own, events


def _drive(reads, question, **match):
    return next((r for r in reads if r["question"] == question and all(r.get(k) == v for k, v in match.items())), None)


def _after(reads, events, read):
    """The lines our scripts wrote after this drive until the next one."""
    return events.get(read["tag"], []) if read else None


def _state(reads, own, phase):
    out = {}
    for r in reads:
        if r.get("phase") != phase or r["question"] not in ("running", "stage", "stagedone"):
            continue
        line = (own.get(r["tag"]) or [[None]])[0]
        q = out.setdefault(r["quest"], dict(done={}))
        if r["question"] == "stagedone":
            q["done"][str(r["stage"])] = line[1] if len(line) > 1 else None
        else:
            q[r["question"]] = line[1] if len(line) > 1 else None
    return out


def _frags(evs, quest):
    return [e[2] for e in evs or [] if e[0] == "frag" and len(e) > 2 and e[1] == quest]


def analyse(run, plan, own, events):
    reads, inputs = plan["experiment"]["reads"], plan["experiment"]["inputs"]
    actor_id = inputs["load_order_base"] | inputs["actor"]["id"]
    out = dict(events={r["tag"]: dict(question=r["question"], **{k: r[k] for k in ("quest", "stage", "nth", "place")
                                                                  if k in r}, lines=events.get(r["tag"], []))
                       for r in reads if r["question"] in DRIVES})
    out["events"]["before"] = dict(question="before", lines=events.get("before", []))
    # The actor: there, loaded, alive, its base ours.
    actor = []
    for r in reads:
        if r["question"] == "actor":
            line = (own.get(r["tag"]) or [None])[0]
            if line and line[0] == "deadref" and len(line) == 12:
                ref = line[4:]
                actor.append(dict(dead=line[1], disabled=line[2], loaded=line[3],
                                  ours=int(ref[0]) & 0xFFFFFFFF == actor_id,
                                  base_ours=int(ref[1]) & 0xFFFFFFFF == inputs["actor"]["base"],
                                  in_cell=int(ref[2]) & 0xFFFFFFFF == inputs["load_order_base"] | inputs["cell_id"],
                                  position=[D._number(w) for w in ref[5:8]]))
            else:
                actor.append(dict(line=line))
    out["actor"] = dict(reads=actor, reading=None if not actor else (
        "there_loaded_alive" if all(a.get("ours") and a.get("base_ours") and a.get("in_cell") and a["loaded"] == "1"
                                    and a["dead"] == "0" and a["disabled"] == "0" for a in actor)
        else "not_as_written"))
    # The alias of the priority 90 quest holds the actor (StartQuest's startref line and our alias script's init).
    call = _drive(reads, "startcall", quest="q_high")
    lines = own.get(call["tag"], []) if call else []
    held = [l for l in lines if l[0] == "startref"]
    start_high = _after(reads, events, _drive(reads, "start", quest="q_high"))
    out["alias"] = dict(startref=held[0][1:] if held else None,
                        holds_actor=bool(held) and len(held[0]) > 2 and int(held[0][2]) & 0xFFFFFFFF == actor_id,
                        init=[e for e in start_high or [] if e[0] == "talk" and e[1] == "init"])

    def hello(evs):
        said = [e for e in evs or [] if e[0] == "line" and len(e) > 2 and e[1] == "hello"]
        return dict(lines=said, by_actor=any(int(float(e[2])) & 0xFFFFFFFF == actor_id for e in said))
    places = [r for r in reads if r["question"] == "console" and r.get("place")]   # hello, marker, greeting
    near = places[0] if places else None
    far, close = hello(start_high), hello(_after(reads, events, near))
    out["hello"] = dict(at_entry=far, near=close, reading="near" if close["by_actor"] and not far["by_actor"]
                        else "at_entry" if far["by_actor"] else "none")
    # The phases scene with its quest, its gate, its line and stage fields.
    s_start = _after(reads, events, _drive(reads, "start", quest="q_scenes")) or []
    s_gate = _after(reads, events, _drive(reads, "gate")) or []
    began = [e for e in s_start if e[0] == "scene" and e[1] == "phases"]
    out["phases"] = dict(after_start=[e[:3] for e in s_start], after_gate=[e[:3] for e in s_gate],
                         begins_with_quest=any(e[2] == "begin" for e in began),
                         waits_for_gate=not any(e[0] == "scene" and e[2] == "phase1end" for e in s_start),
                         line_fields=[f for f in _frags(s_start + s_gate, "scenes") if f in ("30_0", "40_0")],
                         phase_fields=[f for f in _frags(s_start + s_gate, "scenes") if f in ("50_0", "60_0")],
                         scene_fields=[f for f in _frags(s_start + s_gate, "scenes") if f in ("70_0", "80_0")],
                         ended=any(e[0] == "scene" and e[1] == "phases" and e[2] == "end" for e in s_start + s_gate),
                         state=_state(reads, own, "gate"))
    out["phases"]["actor_speaks"] = "40_0" in out["phases"]["line_fields"] or "30_0" in out["phases"]["line_fields"]
    # The timers scene: phase times, fn 248's entry at stage 120 (twice), the distance completion.
    t100 = _after(reads, events, _drive(reads, "stageset", stage=100)) or []
    t120a = _after(reads, events, _drive(reads, "stageset", stage=120, nth=1)) or []
    t120b = _after(reads, events, _drive(reads, "stageset", stage=120, nth=2)) or []
    t_marker = _after(reads, events, places[1]) if len(places) > 1 else []
    timeline = [e for e in t100 + t120a + (t_marker or []) + t120b if e[0] == "scene" and e[1] == "timers"]
    times = {e[2]: D._number(e[3]) for e in timeline if len(e) > 3}
    begin = times.get("begin")
    out["timers"] = dict(started=[e for e in t100 if e[0] == "scenestart"],
                         phases={k: (round(v - begin, 3) if v is not None and begin is not None else None)
                                 for k, v in times.items()},
                         stage120=[_frags(t120a, "scenes"), _frags(t120b, "scenes")],
                         ended_after_move=any(e[2] == "end" for e in t_marker or [] if e[0] == "scene"),
                         phase5_before_move=any(e[2] == "phase5end" for e in t100 + t120a if e[0] == "scene"))
    # The greeting picked: whose stage fields ran after each activation.
    greet = {}
    for nth in (1, 2):
        evs = _after(reads, events, _drive(reads, "activate", nth=nth)) or []
        high, low = _frags(evs, "high"), _frags(evs, "low")
        greet[str(nth)] = dict(high=high, low=low, alias=[e for e in evs if e[0] == "talk"],
                               result=next((l for l in own.get(_drive(reads, "activatecall", nth=nth)["tag"], [])
                                            if l[0] == "activate"), None),
                               reading="high" if high and not low else "low" if low and not high
                               else "both" if high else "none",
                               state=_state(reads, own, f"greeting{nth}"))
    out["greeting"] = greet
    return out


def summary(result):
    if result.get("void"):
        return "readings void (cell check)"
    t = result["talk"]
    return (f"actor {t['actor']['reading']}; alias holds it {t['alias']['holds_actor']}; hello {t['hello']['reading']}; "
            f"phases begin with quest {t['phases']['begins_with_quest']}, line fields {t['phases']['line_fields']}, "
            f"ended {t['phases']['ended']}; timers stage 120 {t['timers']['stage120']}; greeting "
            f"{t['greeting']['1']['reading']} then {t['greeting']['2']['reading']}")
