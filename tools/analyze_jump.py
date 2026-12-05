#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""JUMP read-outs: the console output file of a jump run, read into numbers.

    python3 tools/analyze_jump.py RUN

Reads RUN/console.txt (the game's console output file, copied by the harness;
raw console text, never published) and RUN/plan.json, and writes
RUN/analysis-jump.json: for each read-out of the situation, in order, the
number the console printed after it, or null with the reason. The analysis
holds numbers, the method, counts and hashes, not the console's text. The
reader takes a value line to be one that ends `>> NUMBER` (the console's own
answer format for condition functions); `getpos`/`getangle` answer the same
way. A read-out is matched to its answer by the command's own echo when the
file holds every command's text, else by order when the counts agree, else
the read-outs are left null.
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


def analyse(run):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    reads = plan["experiment"].get("reads", [])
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
    (run / "analysis-jump.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("usage: analyze_jump.py RUN")
    outcome = analyse(sys.argv[1])
    got = sum(r["value"] is not None for r in outcome["readouts"])
    print(f"{got} of {outcome['read_count']} read-outs have a value ({outcome['alignment']})")
