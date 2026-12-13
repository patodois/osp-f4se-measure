# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 2 reads (docs/probe-reads.md): the console calls and their log lines.

Four reads that change nothing: Distance, Combat, QuestProperty and QuestState of papyrus/osp_probe.psc. `call()`
gives the console line of one read (through situation.probe_command, so it passes the closed list), and `parse()`
reads the words of one log line (as analyze_it1.probe_lines splits it: kind, then the words after the kind) into a
dict, or None when the line is malformed. A `none` line parses to {"found": False}.
"""
import re

from situation import probe_command

INTEGER = re.compile(r"-?[0-9]+")
NUMBER = re.compile(r"-?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?")
NO_SPACE = "-"
# kind of the log line -> probe function
KINDS = {"distance": "Distance", "combat": "Combat", "qprop": "QuestProperty", "queststate": "QuestState"}
COMBAT_STATES = {0: "not in combat", 1: "in combat", 2: "searching"}


def ref_arguments(ref):
    """("player", 0), ("slot", N) or (plugin, form ID within it) from a ref given as one of those pairs."""
    plugin, number = ref
    if not isinstance(plugin, str) or not isinstance(number, int) or number < 0:
        raise ValueError("a reference is (plugin or `player` or `slot`, a whole number)")
    return [plugin, number]


def call(function, log, tag, *arguments):
    """The console line of one revision 2 read. Distance(ref_a, ref_b); Combat(ref) (a ref may be ("slot", N));
    QuestProperty(plugin, quest_id, script, prop) with the script's full name, at most two namespace parts
    (`A:B:Name`); QuestState(plugin, quest_id, stage)."""
    if function == "Distance":
        a, b = arguments
        if "slot" in (a[0], b[0]):
            raise ValueError("Distance takes no slot")
        args = ref_arguments(a) + ref_arguments(b)
    elif function == "Combat":
        (a,) = arguments
        args = ref_arguments(a)
    elif function == "QuestProperty":
        plugin, quest, script, prop = arguments
        parts = script.split(":")
        if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"[A-Za-z0-9_]{1,128}", p) for p in parts + [prop]):
            raise ValueError("a script name has at most two namespace parts, and every part and the property are plain")
        spaces = [NO_SPACE] * (3 - len(parts)) + parts[:-1]
        args = [plugin, quest, *spaces, parts[-1], prop]
    elif function == "QuestState":
        plugin, quest, stage = arguments
        args = [plugin, quest, stage]
    else:
        raise ValueError(f"{function}: not a revision 2 read")
    return probe_command(function, log, tag, args)


def _var(words):
    """TYPE VALUE of VarText."""
    if words == ["none"]:
        return dict(type="none", value=None)
    if not words:
        return None
    kind, rest = words[0], words[1:]
    if kind == "bool" and rest in (["0"], ["1"]):
        return dict(type="bool", value=rest[0] == "1")
    if kind in ("int", "form") and len(rest) == 1 and INTEGER.fullmatch(rest[0]):
        return dict(type=kind, value=int(rest[0]))
    if kind == "float" and len(rest) == 1 and NUMBER.fullmatch(rest[0]):
        return dict(type="float", value=float(rest[0]))
    if kind in ("string", "object", "other"):
        return dict(type=kind, value=" ".join(rest))  # the log's split loses runs of spaces
    return None


def parse(kind, words):
    """One revision 2 line (kind, words after the kind) as a dict, None when malformed."""
    if kind not in KINDS:
        return None
    if words == ["none"]:
        return dict(found=False)
    ints = lambda ws: all(INTEGER.fullmatch(w) for w in ws)
    if kind == "distance":
        if len(words) == 3 and NUMBER.fullmatch(words[0]) and ints(words[1:]):
            return dict(found=True, distance=float(words[0]), cell_a=int(words[1]), cell_b=int(words[2]))
    elif kind == "combat":
        if len(words) == 5 and ints(words) and words[1] in ("0", "1") and words[4] in ("0", "1"):
            return dict(found=True, actor=int(words[0]), in_combat=words[1] == "1", state=int(words[2]),
                        target=int(words[3]), dead=words[4] == "1")
    elif kind == "queststate":
        if len(words) == 3 and ints(words) and words[0] in ("0", "1") and words[2] in ("0", "1"):
            return dict(found=True, running=words[0] == "1", stage=int(words[1]), stage_done=words[2] == "1")
    elif kind == "qprop":
        if len(words) >= 3 and ints(words[:3]) and words[0] in ("0", "1") and words[2] in ("0", "1"):
            head = dict(found=True, running=words[0] == "1", stage=int(words[1]), script=words[2] == "1")
            if not head["script"]:
                return head if len(words) == 3 else None
            var = _var(words[3:])
            return None if var is None else dict(head, **var)
    return None
