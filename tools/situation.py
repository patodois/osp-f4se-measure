#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""A situation file as a console batch for the real game: a jump, a test aid.

The situation format is the engine's (osp-fo4, spec/play.md, "Jumping to a
situation"): one directive a line after `osp-situation 1`. The same file the
engine expands into its run's switches is turned here into the console
commands the harness types (docs/harness.md, JUMP), so both sides reach the
situation from a fresh state by the same forced changes. What the console
cannot express is reported as not applied, never dropped. `read` lines become
calls of our script probe (papyrus/osp_probe.psc), each writing one line to a
user log of the game's script engine (docs/harness.md, "JUMP read-outs through
the probe"; analyze_jump.py reads it), once before the changes and once after.
The first way, console read-outs written to a console output file, is kept
(`readout="console"`) but unused: on 1.10.163 the game wrote no such file
(observed live on Windows, 2026-12-05).

    python3 tools/situation.py batch FILE [--load-order FILE] [--readout console]   # prints the sequence

A record is `plugin:XXXXXXXX`, optionally `/EDITOR_ID`; the console gets the
editor ID where it needs one (a cell to load, an actor value, a global) and
otherwise the load-order form ID (the plugin's index from --load-order, a
JSON object of plugin file name to index; Fallout4.esm is 00 by default).
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

MAGIC = "osp-situation"
VERSION = 1
MAX_BYTES = 64 * 1024
MAX_DIRECTIVES = 4096
WORD = re.compile(r"[A-Za-z0-9_.-]{1,128}")
EDITOR_ID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
KEY = re.compile(r"([A-Za-z0-9_ .-]+\.(?:esm|esp|esl)):([0-9A-Fa-f]{1,8})", re.I)
NUMBER = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?")
# Waits around the jump (milliseconds): after a cell load, after the forced
# changes before the read-outs, and before the closing snapshot.
WAIT_AFTER_LOAD = 10000
# From the menu the load is the startup command; the new-game capture comes
# before the world is in place.
WAIT_AFTER_MENU_LOAD = 20000
WAIT_AFTER_CHANGES = 5000
WAIT_AFTER_READS = 1000
# The probe's calls queue in the game's script engine and run while the world
# runs (the console closed): a wait after each block of calls, by its size.
PROBE = "osp_probe"
PROBE_LOG = re.compile(r"osp_[0-9a-f]{32}")
# After each change when the changes are traced (one read of the player).
WAIT_AFTER_TRACED_CHANGE = 1500
WAIT_AFTER_OPEN = 2000


def probe_wait(calls):
    """Milliseconds to wait after a block of probe calls (at most a minute)."""
    return min(60000, 5000 + 20 * calls)


class Record:
    def __init__(self, token):
        key, _, editor = token.partition("/")
        match = KEY.fullmatch(key)
        if not match:
            raise ValueError(f"{token}: a record as plugin:XXXXXXXX[/EDITOR_ID]")
        if editor and not EDITOR_ID.fullmatch(editor):
            raise ValueError(f"{token}: an editor ID of letters, digits and _")
        self.plugin = match.group(1).casefold()
        self.plugin_file = match.group(1)  # as written: the probe passes the file name on
        self.object_id = int(match.group(2), 16) & 0x00FFFFFF
        self.editor_id = editor or None

    def key(self):
        return f"{self.plugin}:{self.object_id:08X}"

    def form_id(self, load_order):
        """The load-order form ID the console takes (full plugins only)."""
        index = load_order.get(self.plugin)
        if index is None:
            raise ValueError(f"{self.key()}: plugin {self.plugin} has no index in the load order given")
        if not 0 <= index <= 0xFD:
            raise ValueError(f"{self.plugin}: a full plugin index 00-FD")
        return f"{index:02X}{self.object_id:06X}"


def _number(text):
    if not NUMBER.fullmatch(text):
        raise ValueError(f"{text}: a finite number")
    value = float(text)
    if value != value or value in (float("inf"), float("-inf")):
        raise ValueError(f"{text}: a finite number")
    return value


def _editor_id(text):
    if not EDITOR_ID.fullmatch(text):
        raise ValueError(f"{text}: an editor ID of letters, digits and _")
    return text


def _quest(text):
    """A quest: its editor ID (as the engine's --then and the console take it) or a record."""
    return Record(text) if ":" in text else _editor_id(text)


def _holder(text):
    return "player" if text == "player" else Record(text)


def parse(text, name="situation"):
    """The directives of a situation file, each with its line as written."""
    if len(text.encode()) > MAX_BYTES:
        raise ValueError(f"{name}: a situation file of more than {MAX_BYTES} bytes")
    rows = []
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if line:
            rows.append((number, line))
    if not rows or rows[0][1] != f"{MAGIC} {VERSION}":
        raise ValueError(f"{name}: not a situation file: the first line is not `{MAGIC} {VERSION}`")
    out, starts = [], 0
    for number, line in rows[1:]:
        w = line.split()
        def want(k, usage):
            if len(w) != k:
                raise ValueError(f"{name} line {number}: expected `{usage}`")
        try:
            kind = w[0]
            if kind == "label":
                d = ("label", " ".join(w[1:]))
            elif kind == "start":
                want(6, "start SPACE X Y Z HEADING"); starts += 1
                d = ("start", Record(w[1]), [_number(x) for x in w[2:5]], _number(w[5]))
            elif kind == "cell":
                want(2, "cell CELL"); d = ("cell", Record(w[1]))
            elif kind == "stage":
                want(3, "stage QUEST N")
                if not re.fullmatch(r"[0-9]{1,9}", w[2]): raise ValueError(f"{w[2]}: a stage number")
                d = ("stage", _editor_id(w[1]), int(w[2]))
            elif kind == "item":
                want(4, "item HOLDER ITEM N")
                if not re.fullmatch(r"-?[0-9]{1,9}", w[3]): raise ValueError(f"{w[3]}: a whole count")
                d = ("item", _holder(w[1]), Record(w[2]), int(w[3]))
            elif kind == "av":
                want(4, "av HOLDER AV N"); d = ("av", _holder(w[1]), Record(w[2]), _number(w[3]))
            elif kind == "level":
                want(2, "level N")
                if not re.fullmatch(r"[0-9]{1,5}", w[1]) or not 1 <= int(w[1]) <= 65535:
                    raise ValueError(f"{w[1]}: a level from 1")
                d = ("level", int(w[1]))
            elif kind == "actor":
                want(6, "actor REF SPACE X Y Z")
                d = ("actor", Record(w[1]), Record(w[2]), [_number(x) for x in w[3:6]])
            elif kind == "global":
                want(3, "global GLOBAL VALUE"); d = ("global", Record(w[1]), _number(w[2]))
            elif kind == "perk":
                want(2, "perk PERK"); d = ("perk", Record(w[1]))
            elif kind == "faction":
                want(4, "faction HOLDER FACTION RANK")
                if not re.fullmatch(r"-?[0-9]{1,3}", w[3]): raise ValueError(f"{w[3]}: a rank")
                d = ("faction", _holder(w[1]), Record(w[2]), int(w[3]))
            elif kind == "lock":
                want(3, "lock REF LEVEL")
                if not re.fullmatch(r"[0-9]{1,3}", w[2]) or int(w[2]) > 255: raise ValueError(f"{w[2]}: a lock level 0-255")
                d = ("lock", Record(w[1]), int(w[2]))
            elif kind == "unlock":
                want(2, "unlock REF"); d = ("unlock", Record(w[1]))
            elif kind == "weather":
                want(2, "weather WEATHER"); d = ("weather", Record(w[1]))
            elif kind == "hour":
                want(2, "hour H"); h = _number(w[1])
                if not 0 <= h < 24: raise ValueError(f"{w[1]}: an hour from 0 to under 24")
                d = ("hour", h)
            elif kind == "seek":
                want(3, "seek RECORD SECONDS")
                if _number(w[2]) < 0: raise ValueError("seek takes seconds, 0 or more")
                d = ("seek", w[1], _number(w[2]))
            elif kind == "read":
                if not 2 <= len(w) <= 4 or not all(WORD.fullmatch(x) or KEY.fullmatch(x.partition("/")[0]) for x in w[1:]):
                    raise ValueError("expected `read WHAT [ARGUMENTS]`")
                d = ("read", w[1:])
            else:
                raise ValueError(f"unknown directive `{kind}`")
        except ValueError as error:
            message = str(error)
            raise ValueError(message if message.startswith(name + " line") else f"{name} line {number}: {message}") from None
        if len(out) >= MAX_DIRECTIVES:
            raise ValueError(f"{name} line {number}: more than {MAX_DIRECTIVES} directives")
        out.append((line, d))
    if starts > 1:
        raise ValueError(f"{name}: more than one start")
    return out


def console_angle(heading):
    """The console's angle about z for the engine's heading (degrees, 0 along +X,
    90 along +Y). Assumed, not measured: the console counts clockwise from +Y."""
    return round((90.0 - heading) % 360.0, 4)


def _fmt(value):
    text = f"{value:.4f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def _ref(holder, load_order):
    return "player" if holder == "player" else holder.form_id(load_order)


def _quest_text(quest, load_order):
    return quest.form_id(load_order) if isinstance(quest, Record) else quest


def _read(words, load_order):
    """The console command of a `read` directive, or a reason it has none."""
    what, rest = words[0], words[1:]
    def need(k):
        if len(rest) != k: raise ValueError(f"read {what} takes {k} argument(s)")
    if what == "stage":
        need(1); return f"getstage {_quest_text(_quest(rest[0]), load_order)}"
    if what == "stagedone":
        need(2); return f"getstagedone {_quest_text(_quest(rest[0]), load_order)} {int(rest[1])}"
    if what == "running":
        need(1); return f"getquestrunning {_quest_text(_quest(rest[0]), load_order)}"
    if what == "objective":
        need(2); return f"getobjectivedisplayed {_quest_text(_quest(rest[0]), load_order)} {int(rest[1])}"
    if what == "objectivedone":
        need(2); return f"getobjectivecompleted {_quest_text(_quest(rest[0]), load_order)} {int(rest[1])}"
    if what == "var":
        need(2); return f"getvmquestvariable {_quest_text(_quest(rest[0]), load_order)} {_editor_id(rest[1])}"
    if what == "global":
        need(1); r = Record(rest[0])
        if not r.editor_id: raise ValueError("read global needs the global's editor ID (plugin:XXXXXXXX/EDITOR_ID)")
        return f"getglobalvalue {r.editor_id}"
    if what == "av":
        need(2); r = Record(rest[1])
        if not r.editor_id: raise ValueError("read av needs the actor value's editor ID")
        return f"{_ref(_holder(rest[0]), load_order)}.getav {r.editor_id}"
    if what in ("x", "y", "z"):
        need(0); return f"player.getpos {what}"
    if what == "angle":
        need(0); return "player.getangle z"
    if what == "pos":
        raise ValueError("read pos is three reads: read x, read y, read z")
    if what in ("completed", "level"):
        raise ValueError(f"read {what} has no console read-out in the harness's list")
    raise ValueError(f"unknown read `{what}`")


# What the probe's Player line holds, in order (papyrus/osp_probe.psc).
PLAYER_FIELDS = {"x": 0, "y": 1, "z": 2, "angle": 5, "level": 6}


def _probe_form(text, what):
    if ":" not in text:
        raise ValueError(f"the probe takes {what} as plugin:XXXXXXXX (the game's script functions find "
                         "no form by editor ID)")
    r = Record(text)
    return [r.plugin_file, r.object_id]


def probe_read(words):
    """The probe call of a `read` directive: dict(function, arguments, field),
    or a ValueError saying why the probe cannot read it. Forms go to the probe
    as plugin file name and the ID within it, never as a load-order ID."""
    what, rest = words[0], words[1:]
    def need(k):
        if len(rest) != k: raise ValueError(f"read {what} takes {k} argument(s)")
    def call(function, arguments, field=0):
        return dict(function=function, arguments=arguments, field=field)
    quests = {"stage": "Stage", "running": "Running", "completed": "Completed"}
    numbered = {"stagedone": "StageDone", "objective": "ObjectiveDisplayed", "objectivedone": "ObjectiveCompleted"}
    if what in quests:
        need(1); return call(quests[what], _probe_form(rest[0], "a quest"))
    if what in numbered:
        need(2)
        if not re.fullmatch(r"[0-9]{1,9}", rest[1]): raise ValueError(f"{rest[1]}: a stage or objective number")
        return call(numbered[what], _probe_form(rest[0], "a quest") + [int(rest[1])])
    if what == "var":
        raise ValueError("the probe reads no quest variable: no script function of the game reads one by name")
    if what == "global":
        need(1); return call("GlobalValue", _probe_form(rest[0], "a global"))
    if what == "av":
        need(2)
        holder = ["player", 0] if rest[0] == "player" else _probe_form(rest[0], "a reference")
        return call("ValueOf", holder + _probe_form(rest[1], "an actor value"))
    if what in PLAYER_FIELDS:
        need(0); return call("Player", [], PLAYER_FIELDS[what])
    if what == "pos":
        raise ValueError("read pos is three reads: read x, read y, read z")
    raise ValueError(f"unknown read `{what}`")


def probe_command(function, log, tag, arguments=()):
    """The console line that calls one probe function: strings quoted, numbers decimal."""
    if not PROBE_LOG.fullmatch(log) or not re.fullmatch(r"[a-z][a-z0-9]{0,15}", tag):
        raise ValueError("the probe's log is the harness's own name and a tag is a short word")
    words = [f'"{PROBE}.{function}"', f'"{log}"']
    if function != "Open":
        words.append(f'"{tag}"')
    for a in arguments:
        if isinstance(a, int):
            words.append(str(a))
        elif re.fullmatch(r"[A-Za-z0-9_ .-]{1,128}", a):
            words.append(f'"{a}"')
        else:
            raise ValueError(f"{a}: not a plain name")
    return "cgf " + " ".join(words)


POSITION_ORDER = "xyza"


def compile_batch(directives, load_order=None, readout="probe", position_order=POSITION_ORDER):
    """The console commands of a situation: `load` (a cell to load, typed alone
    before a wait), `changes` (in the file's order), `reads` (each with its
    directive: the probe's call, or the console's command when readout is
    "console") and `not_applied` (each directive that cannot be expressed,
    with why). position_order is the order of the start's three position
    commands and its angle (a for the angle), a test aid of its own."""
    if readout not in ("probe", "console"):
        raise ValueError("readout is probe or console")
    if sorted(position_order) != sorted(POSITION_ORDER):
        raise ValueError("position order is a permutation of x, y, z and a")
    order = {"fallout4.esm": 0}
    order.update({str(k).casefold(): int(v) for k, v in (load_order or {}).items()})
    load, changes, reads, not_applied, applied = [], [], [], [], []
    cell = next((d[1] for _, d in directives if d[0] == "cell"), None)
    for line, d in directives:
        kind = d[0]
        try:
            if kind in ("label", "cell"):
                continue
            if kind == "start":
                space, pos, heading = d[1], d[2], d[3]
                target = cell.editor_id if cell and cell.editor_id else space.editor_id
                if not target:
                    raise ValueError("the console loads a cell by its editor ID: give cell CELL/EDITOR_ID")
                load.append(f"coc {_editor_id(target)}")
                one = {axis: f"player.setpos {axis} {_fmt(v)}" for axis, v in zip("xyz", pos)}
                one["a"] = f"player.setangle z {_fmt(console_angle(heading))}"
                changes += [one[k] for k in position_order]
            elif kind == "stage":
                changes.append(f"setstage {d[1]} {d[2]}")
            elif kind == "item":
                changes.append(f"{_ref(d[1], order)}.additem {d[2].form_id(order)} {d[3]}")
            elif kind == "av":
                if not d[2].editor_id: raise ValueError("the console sets an actor value by its editor ID")
                changes.append(f"{_ref(d[1], order)}.setav {d[2].editor_id} {_fmt(d[3])}")
            elif kind == "level":
                changes.append(f"player.setlevel {d[1]}")
            elif kind == "actor":
                ref = d[1].form_id(order)
                changes.append(f"{ref}.moveto player")
                changes += [f"{ref}.setpos {axis} {_fmt(v)}" for axis, v in zip("xyz", d[3])]
            elif kind == "global":
                if not d[1].editor_id: raise ValueError("the console sets a global by its editor ID")
                changes.append(f"set {d[1].editor_id} to {_fmt(d[2])}")
            elif kind == "perk":
                changes.append(f"player.addperk {d[1].form_id(order)}")
            elif kind == "faction":
                changes.append(f"{_ref(d[1], order)}.addtofaction {d[2].form_id(order)} {d[3]}")
            elif kind == "lock":
                changes.append(f"{d[1].form_id(order)}.lock {d[2]}")
            elif kind == "unlock":
                changes.append(f"{d[1].form_id(order)}.unlock")
            elif kind == "weather":
                changes.append(f"fw {d[1].form_id(order)}")
            elif kind == "hour":
                changes.append(f"set gamehour to {_fmt(d[1])}")
            elif kind == "seek":
                raise ValueError("a recorded input of our window has no counterpart in the real game")
            elif kind == "read":
                if readout == "console":
                    reads.append(dict(read=line, command=_read(d[1], order)))
                else:
                    reads.append(dict(read=line, probe=probe_read(d[1])))
                continue
            applied.append(line)
        except ValueError as error:
            not_applied.append(dict(directive=line, why=str(error)))
    return dict(load=load, changes=changes, reads=reads, not_applied=not_applied, applied=applied, readout=readout)


def startup_lines(batch, console_file=None):
    """The lines a from-menu jump runs from the main menu (the game's startup
    console command): the cell load."""
    if console_file is not None and not re.fullmatch(r"osp_[0-9a-f]{32}_console\.txt", console_file):
        raise ValueError("the console output file is the harness's own name")
    if not batch["load"]:
        raise ValueError("a jump from the menu needs a cell to load (start or cell)")
    return list(batch["load"])


def sequence_text(batch, name, from_menu=False, trace_changes=False):
    """The harness sequence (experiment_core.parse_sequence). With the probe
    (the default), `name` is the run's user log: the cell load alone, the
    probe opened and every read made once (tags b0, b1, ...), the changes
    (with trace_changes, a read of the player after each, tags c0, c1, ...),
    the jumped snapshot, every read again (a0, a1, ...), the read snapshot.
    With the console read-out, `name` is the console output file."""
    if batch.get("readout", "console") == "console":
        if trace_changes:
            raise ValueError("tracing the changes needs the probe")
        return console_sequence_text(batch, name, from_menu)
    if not PROBE_LOG.fullmatch(name):
        raise ValueError("the probe's log is the harness's own name")
    if from_menu:
        startup_lines(batch)
        lines = [f"wait {WAIT_AFTER_MENU_LOAD}"]
    else:
        lines = list(batch["load"])
        if batch["load"]:
            lines.append(f"wait {WAIT_AFTER_LOAD}")
    def reads(phase):
        calls = [probe_command(r["probe"]["function"], name, f"{phase}{i}", r["probe"]["arguments"])
                 for i, r in enumerate(batch["reads"])]
        calls.append(probe_command("Mark", name, phase + "done"))
        return calls + [f"wait {probe_wait(len(calls))}"]
    # The log is opened before any line goes to it: the calls run apart.
    lines += [probe_command("Open", name, "open"), f"wait {WAIT_AFTER_OPEN}"]
    lines += reads("b")
    for k, change in enumerate(batch["changes"]):
        lines.append(change)
        if trace_changes:
            # The call runs only after its batch, so it gets a batch of its
            # own and a wait before the next change (observed live: a read in
            # the next change's batch saw that change too, 2026-12-05).
            lines += [f"wait {WAIT_AFTER_TRACED_CHANGE}", probe_command("Player", name, f"c{k}"),
                      f"wait {WAIT_AFTER_TRACED_CHANGE}"]
    lines += [f"wait {WAIT_AFTER_CHANGES}", "snapshot jumped"]
    lines += reads("a")
    lines += ["snapshot read", "qqq"]
    return "\n".join(lines) + "\n"


def console_sequence_text(batch, console_file, from_menu=False):
    """The console read-out's sequence (unused on 1.10.163): the console output
    file first, the cell load alone, the changes, the read-outs between two
    snapshots. From the menu, the load is the startup line instead, and the
    output file is followed by the wait after the load. The file name is
    quoted: unquoted, typed or batched, the game wrote no file (observed live
    on Windows, 2026-12-05)."""
    if not re.fullmatch(r"osp_[0-9a-f]{32}_console\.txt", console_file):
        raise ValueError("the console output file is the harness's own name")
    if from_menu:
        startup_lines(batch, console_file)
        lines = [f'scof "{console_file}"', f"wait {WAIT_AFTER_MENU_LOAD}"]
    else:
        lines = [f'scof "{console_file}"'] + batch["load"]
        if batch["load"]:
            lines.append(f"wait {WAIT_AFTER_LOAD}")
    lines += batch["changes"]
    lines += [f"wait {WAIT_AFTER_CHANGES}", "snapshot jumped"]
    lines += [r["command"] for r in batch["reads"]]
    lines += [f"wait {WAIT_AFTER_READS}", "snapshot read", "qqq"]
    return "\n".join(lines) + "\n"


def read_file(path):
    data = Path(path).read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError(f"{path}: a situation file of more than {MAX_BYTES} bytes")
    return parse(data.decode("utf-8"), Path(path).name), hashlib.sha256(data).hexdigest()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    b = sub.add_parser("batch", help="print the harness sequence of a situation file")
    b.add_argument("file", type=Path)
    b.add_argument("--load-order", type=Path)
    b.add_argument("--readout", choices=("probe", "console"), default="probe")
    b.add_argument("--trace-changes", action="store_true")
    b.add_argument("--position-order", default=POSITION_ORDER)
    args = parser.parse_args(argv)
    try:
        directives, digest = read_file(args.file)
        order = json.loads(args.load_order.read_text()) if args.load_order else None
        batch = compile_batch(directives, order, args.readout, args.position_order)
        print(f"# situation sha256 {digest}")
        for row in batch["not_applied"]:
            print(f"# not applied: {row['directive']} ({row['why']})")
        name = "osp_" + "0" * 32 + ("_console.txt" if args.readout == "console" else "")
        sys.stdout.write(sequence_text(batch, name, trace_changes=args.trace_changes))
    except (OSError, ValueError) as error:
        parser.exit(2, str(error) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
