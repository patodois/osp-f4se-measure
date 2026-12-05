#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""JUMP read-outs: the probe's log of a jump run, read into numbers.

    python3 tools/analyze_jump.py RUN
    python3 tools/analyze_jump.py compare RUN ENGINE_TIMELINE [--tsv OUT]

Reads RUN/probe.log (the user log our script probe wrote, copied by the
harness; raw, never published) and RUN/plan.json, and writes
RUN/analysis-jump.json: for each read-out of the situation, in order, the
number the probe wrote before the changes and after them, or null with the
reason; with traced changes, the player after each change. Each line of the
probe is `osp TAG KIND VALUE...` (papyrus/osp_probe.psc); a line is matched to
its read-out by its tag, never by order. The analysis holds numbers, the
method, counts and hashes, not the log's text.

`compare` puts the real game's answers after the changes beside the engine's
at the end of its jumped run (the engine's run timeline, `--timeline` of
play_run): one row per read-out, `read engine game same`, and the counts.

The console output file reader (`readouts`, `>> NUMBER` lines) is kept for a
build that writes the file; 1.10.163 wrote none (observed live, 2026-12-05).
"""
import hashlib
import json
from pathlib import Path
import re
import sys

VALUE = re.compile(r">>\s*(-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?)\s*$")
METHOD = "console output file (scof) read after the run; value lines end in '>> NUMBER'"


def _norm(text):
    return " ".join(text.casefold().split())


def readouts(text, reads):
    """The value of each read-out (dicts with `command`), in order, with how the
    file was aligned. Pure: no game text in what it returns."""
    lines = text.splitlines()
    values = [(i, float(m.group(1))) for i, line in enumerate(lines) if (m := VALUE.search(line))]
    echoes, start = [], 0
    for r in reads:
        wanted = _norm(r["command"])
        found = next((i for i in range(start, len(lines)) if _norm(lines[i]).endswith(wanted)
                      and VALUE.search(lines[i]) is None), None)
        if found is None:
            echoes = None
            break
        echoes.append(found); start = found + 1
    out = []
    if echoes is not None and reads:
        bounds = echoes[1:] + [len(lines)]
        for r, a, b in zip(reads, echoes, bounds):
            hit = next((v for i, v in values if a < i < b), None)
            out.append(dict(read=r["read"], command=r["command"], value=hit,
                            reason=None if hit is not None else "no value line between its echo and the next"))
        return "echo", out
    if reads and len(values) == len(reads):
        return "order", [dict(read=r["read"], command=r["command"], value=v, reason=None)
                         for r, (_, v) in zip(reads, values)]
    why = (f"{len(values)} value lines for {len(reads)} read-outs and no echo of every command"
           if reads else "no read-outs asked")
    return None, [dict(read=r["read"], command=r["command"], value=None, reason=why) for r in reads]


PROBE_METHOD = ("user log of the game's script engine written by our probe (papyrus/osp_probe.psc), called by "
                "the console's call-a-global-function command; lines matched by tag")
# Tags and kinds are matched without case: the game's script engine keeps one
# spelling per string whatever the case asked (a tag `b4` came back `B4`,
# observed live 2026-12-05).
PROBE_LINE = re.compile(r"\bosp ([a-z][a-z0-9]{0,15}) ([a-z]+)((?: \S+)+)\s*$", re.I)
NUMBER_WORD = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?")
KIND = {"Stage": "stage", "StageDone": "stagedone", "Running": "running", "Completed": "completed",
        "ObjectiveDisplayed": "objective", "ObjectiveCompleted": "objectivedone", "Player": "player",
        "GlobalValue": "global", "ValueOf": "av"}


def probe_lines(text):
    """tag -> (kind, [words]) of every probe line; a repeated tag keeps its
    first line and is counted."""
    found, repeated = {}, 0
    for line in text.splitlines():
        m = PROBE_LINE.search(line)
        if not m:
            continue
        tag = m.group(1).casefold()
        if tag in found:
            repeated += 1
            continue
        found[tag] = (m.group(2).casefold(), m.group(3).split())
    return found, repeated


def probe_value(found, tag, read):
    """(value, reason) of one read-out in one phase."""
    probe = read["probe"]
    if tag not in found:
        return None, "no line of this read-out in the probe's log"
    kind, words = found[tag]
    if kind != KIND[probe["function"]]:
        return None, f"the line under this tag is a {kind} line"
    if words == ["none"]:
        return None, "the probe found no form of that kind for the plugin and ID given"
    field = probe.get("field", 0)
    if field >= len(words) or not NUMBER_WORD.fullmatch(words[field]):
        return None, "the probe's line has no number in that place"
    return float(words[field]), None


def analyse_probe(run, plan, result):
    reads = plan["experiment"].get("reads", [])
    log = run / "probe.log"
    if not log.is_file():
        result.update(probe_log=None, reason="no probe log in the run",
                      readouts=[dict(read=r["read"], function=r["probe"]["function"], before=None, after=None,
                                     reason_before="no probe log", reason_after="no probe log") for r in reads],
                      counts=dict(before=0, after=0, reads=len(reads)))
        return result
    data = log.read_bytes()
    text = data.decode("latin-1")
    found, repeated = probe_lines(text)
    out = []
    for i, r in enumerate(reads):
        before, why_before = probe_value(found, f"b{i}", r)
        after, why_after = probe_value(found, f"a{i}", r)
        out.append(dict(read=r["read"], function=r["probe"]["function"], before=before, after=after,
                        reason_before=why_before, reason_after=why_after))
    trace = []
    for k, change in enumerate(plan["experiment"]["probe"].get("changes", [])
                               if plan["experiment"]["probe"].get("trace_changes") else []):
        tag = f"c{k}"
        words = found.get(tag, ("", []))[1]
        numbers = [float(w) for w in words if NUMBER_WORD.fullmatch(w)]
        trace.append(dict(change=k, verb=change.split()[0].rsplit(".", 1)[-1],
                          axis=change.split()[1] if len(change.split()) > 2 else None,
                          player=numbers if len(numbers) == 7 else None,
                          reason=None if len(numbers) == 7 else "no player line after this change"))
    result.update(probe_log=dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                                 lines=len(text.splitlines()), probe_lines=len(found), repeated_tags=repeated,
                                 opened="open" in found, before_done="bdone" in found, after_done="adone" in found),
                  readouts=out, trace=trace,
                  counts=dict(before=sum(r["before"] is not None for r in out),
                              after=sum(r["after"] is not None for r in out), reads=len(out)))
    return result


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    reads = plan["experiment"].get("reads", [])
    if plan["experiment"].get("readout") == "probe":
        result = dict(method=PROBE_METHOD, situation_sha256=plan["experiment"].get("situation_sha256"),
                      applied=plan["experiment"].get("applied", []),
                      not_applied=plan["experiment"].get("not_applied", []), read_count=len(reads),
                      position_order=plan["experiment"].get("position_order"),
                      extra_changes=len(plan["experiment"].get("extra_changes", [])))
        analyse_probe(run, plan, result)
        _positions(run, result)
        (run / "analysis-jump.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
        return result
    console = run / "console.txt"
    result = dict(method=METHOD, situation_sha256=plan["experiment"].get("situation_sha256"),
                  applied=plan["experiment"].get("applied", []),
                  not_applied=plan["experiment"].get("not_applied", []), read_count=len(reads))
    if not console.is_file():
        found = json.loads((run / "console-file.json").read_text()) if (run / "console-file.json").is_file() else {}
        result.update(console_file=None, reason=found.get("reason", "no console output file in the run"),
                      alignment=None, readouts=[dict(read=r["read"], command=r["command"], value=None,
                                                     reason="no console output file") for r in reads])
    else:
        data = console.read_bytes()
        text = data.decode("latin-1")
        alignment, values = readouts(text, reads)
        result.update(console_file=dict(sha256=hashlib.sha256(data).hexdigest(), bytes=len(data),
                                        lines=len(text.splitlines()),
                                        value_lines=sum(1 for l in text.splitlines() if VALUE.search(l))),
                      alignment=alignment, readouts=values)
    _positions(run, result)
    (run / "analysis-jump.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def _positions(run, result):
    # The player's position after the jump the existing way: the third-person
    # root's world translation in the schema-1 node dump of the player.
    for name, key in (("loaded_player", "player_position_before_changes"),
                      ("jumped_player", "player_position_after_jump")):
        dump = run / (name + ".nodes.json")
        if dump.is_file():
            from analyze_m1 import position
            xyz = position(json.loads(dump.read_text()))
            result[key] = dict(
                xyz=xyz, method="third_person root world translation of the player (schema-1 node dump)")
    for tag in ("jumped", "read"):
        snapshot = run / (tag + ".json")
        if snapshot.is_file():
            player = json.loads(snapshot.read_text()).get("player", {})
            result.setdefault("snapshots", {})[tag] = dict(level=player.get("level"))


def engine_state(text):
    """What the engine's jumped run ended with, from its run timeline
    (tab-separated: label, quest, stage, objective, player lines)."""
    labels, started, stopped, stages, done, objectives, player = {}, set(), set(), {}, set(), {}, None
    for line in text.splitlines():
        f = line.split("\t")
        if f[0] == "label" and len(f) > 2:
            labels[f[2].casefold()] = f[1]
        elif f[0] == "quest" and len(f) > 3:
            if f[3] == "Started":
                started.add(f[2]); stopped.discard(f[2])
            elif f[3] == "Stopped":
                stopped.add(f[2])
        elif f[0] == "stage" and len(f) > 3:
            stages[f[2]] = int(f[3]); done.add((f[2], int(f[3])))
        elif f[0] == "objective" and len(f) > 5 and f[4] == "displayed":
            objectives[(f[2], int(f[3]))] = f[5] == "true"
        elif f[0] == "player" and len(f) > 6:
            player = [float(x) for x in f[4:7]]
    return dict(labels=labels, started=started, stopped=stopped, stages=stages, done=done,
                objectives=objectives, player=player)


def _key(word, labels):
    if ":" in word:
        plugin, _, rest = word.partition(":")
        return plugin.casefold() + ":" + rest.split("/")[0].upper().zfill(8)
    return labels.get(word.casefold())


def engine_answer(read, st):
    """The engine's answer to a read-out at the end of its run, or None when the
    timeline cannot say (running = started and not stopped; stage = the last
    stage set, 0 if none; objective = its last displayed state)."""
    w = read.split()[1:]
    kind = w[0]
    if kind in ("x", "y", "z"):
        return st["player"]["xyz".index(kind)] if st["player"] else None
    if kind in ("angle", "level", "global", "av", "var", "completed", "objectivedone"):
        return None
    q = _key(w[1], st["labels"])
    if q is None:
        return None
    if kind == "running":
        return 1.0 if q in st["started"] and q not in st["stopped"] else 0.0
    if kind == "stage":
        return float(st["stages"].get(q, 0))
    if kind == "stagedone":
        return 1.0 if (q, int(w[2])) in st["done"] else 0.0
    if kind == "objective":
        return 1.0 if st["objectives"].get((q, int(w[2]))) else 0.0
    return None


def compare(analysis, timeline_text):
    """Rows (read, engine, game before, game after, same) and counts by kind."""
    st = engine_state(timeline_text)
    rows, kinds = [], {}
    for r in analysis["readouts"]:
        engine = engine_answer(r["read"], st)
        game = r.get("after", r.get("value"))
        kind = r["read"].split()[1]
        same = None
        if engine is not None and game is not None:
            same = abs(engine - game) <= (1.0 if kind in ("x", "y", "z") else 1e-6)
            kinds.setdefault(kind, dict(same=0, differ=0))["same" if same else "differ"] += 1
        rows.append(dict(read=r["read"], engine=engine, game_before=r.get("before"), game=game, same=same))
    counts = dict(rows=len(rows), both=sum(x["same"] is not None for x in rows),
                  same=sum(x["same"] is True for x in rows), differ=sum(x["same"] is False for x in rows),
                  game_missing=sum(x["game"] is None for x in rows), engine_missing=sum(x["engine"] is None for x in rows))
    return rows, counts, kinds


def _number_text(v):
    return "-" if v is None else f"{v:g}"


def main(argv):
    if len(argv) >= 3 and argv[0] == "compare":
        run, timeline = Path(argv[1]), Path(argv[2])
        analysis = json.loads((run / "analysis-jump.json").read_text())
        rows, counts, kinds = compare(analysis, timeline.read_text())
        if "--tsv" in argv:
            out = Path(argv[argv.index("--tsv") + 1])
            out.write_text("read\tengine\tgame_before\tgame_after\tsame\n" + "".join(
                f"{x['read']}\t{_number_text(x['engine'])}\t{_number_text(x['game_before'])}\t"
                f"{_number_text(x['game'])}\t{'-' if x['same'] is None else int(x['same'])}\n" for x in rows))
        print(json.dumps(dict(counts=counts, by_kind=kinds)))
        return 0
    if len(argv) != 1:
        raise SystemExit("usage: analyze_jump.py RUN | compare RUN ENGINE_TIMELINE [--tsv OUT]")
    outcome = analyse(argv[0])
    if "counts" in outcome:
        c = outcome["counts"]
        print(f"{c['before']} of {c['reads']} read-outs have a value before the changes, {c['after']} after (probe)")
    else:
        got = sum(r["value"] is not None for r in outcome["readouts"])
        print(f"{got} of {outcome['read_count']} read-outs have a value ({outcome.get('alignment')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
