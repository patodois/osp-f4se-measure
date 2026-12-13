# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 2 and 3 calls (docs/probe-reads.md): the console calls and their log lines.

Revision 2: four reads that change nothing, Distance, Combat, QuestProperty and QuestState of papyrus/osp_probe.psc.
Revision 3: four more reads (HasEffect, LockState, Angle, ScriptState), a registration of our second script for lock
events (LockWatch, whose events come back as `ev lock` lines, read by `lock_events()`), and three calls that change the
game (LockSet, MoveRef, Fall). `call()`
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
KINDS = {"distance": "Distance", "combat": "Combat", "qprop": "QuestProperty", "queststate": "QuestState",
         # revision 3
         "haseffect": "HasEffect", "lockstate": "LockState", "angle": "Angle", "sstate": "ScriptState",
         "lockwatch": "LockWatch", "lockset": "LockSet", "moveref": "MoveRef", "fall": "Fall"}
REVISION_3 = ("HasEffect", "LockState", "Angle", "ScriptState", "LockWatch", "LockSet", "MoveRef", "Fall")
# the calls that change the game (a design's safety names each one it makes)
CHANGES_GAME = ("LockSet", "MoveRef", "Fall")
FALL_LIMITS = dict(height=(1, 2048), samples=(1, 60), ms=(10, 1000))
COMBAT_STATES = {0: "not in combat", 1: "in combat", 2: "searching"}


def ref_arguments(ref):
    """("player", 0), ("slot", N) or (plugin, form ID within it) from a ref given as one of those pairs."""
    plugin, number = ref
    if not isinstance(plugin, str) or not isinstance(number, int) or number < 0:
        raise ValueError("a reference is (plugin or `player` or `slot`, a whole number)")
    return [plugin, number]


def script_parts(script):
    """SPACE1, SPACE2, NAME of a script name with at most two namespace parts (`-` for a part left out)."""
    parts = script.split(":")
    if not 1 <= len(parts) <= 3 or not all(re.fullmatch(r"[A-Za-z0-9_]{1,128}", p) for p in parts):
        raise ValueError("a script name has at most two namespace parts, and every part is plain")
    return [NO_SPACE] * (3 - len(parts)) + parts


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
    elif function == "HasEffect":
        actor, effect = arguments
        if actor[0] == "slot" or effect[0] in ("slot", "player"):
            raise ValueError("HasEffect takes an actor (plugin or `player`) and a magic effect (plugin)")
        args = ref_arguments(actor) + ref_arguments(effect)
    elif function in ("LockState", "Angle", "LockWatch"):
        (ref,) = arguments
        if ref[0] == "slot":
            raise ValueError(f"{function} takes no slot")
        args = ref_arguments(ref)
    elif function == "LockSet":
        ref, lock = arguments
        if ref[0] in ("slot", "player") or lock not in (0, 1):
            raise ValueError("LockSet takes a reference by plugin (never the player) and 0 or 1")
        args = ref_arguments(ref) + [lock]
    elif function == "MoveRef":
        ref, target, match = arguments
        if ref[0] in ("slot", "player") or target[0] == "slot" or match not in (0, 1):
            raise ValueError("MoveRef moves a reference by plugin (never the player) onto a reference, match 0 or 1")
        args = ref_arguments(ref) + ref_arguments(target) + [match]
    elif function == "ScriptState":
        plugin, form, alias, script = arguments
        if not isinstance(form, int) or form < 0 or not isinstance(alias, int) or alias < -1:
            raise ValueError("ScriptState takes a form ID and an alias ID (-1: the form itself)")
        args = [plugin, form, alias, *script_parts(script)]
    elif function == "Fall":
        height, samples, ms = arguments
        for name, value in zip(("height", "samples", "ms"), (height, samples, ms)):
            low, high = FALL_LIMITS[name]
            if not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"Fall: {name} outside {low} to {high}")
        args = [height, samples, ms]
    else:
        raise ValueError(f"{function}: not a revision 2 or 3 call")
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


POSE = ("id", "cell", "x", "y", "z", "ax", "ay", "az", "scale")
LOCK = ("id", "locked", "level", "open", "loaded")


def _pose(words):
    if len(words) == 9 and all(INTEGER.fullmatch(w) for w in words[:2]) and all(NUMBER.fullmatch(w) for w in words[2:]):
        return dict(zip(POSE, [int(w) for w in words[:2]] + [float(w) for w in words[2:]]))
    return None


def _lock(words):
    if len(words) == 5 and all(INTEGER.fullmatch(w) for w in words) and words[1] in ("0", "1") and words[4] in ("0", "1"):
        d = dict(zip(LOCK, map(int, words)))
        d["locked"], d["loaded"] = d["locked"] == 1, d["loaded"] == 1
        return d
    return None


def lock_events(text):
    """Our second script's `ev lock SEQ T REFID LOCKED LEVEL` lines, in the log's order: [dict]; malformed lines are
    left out (counted by the caller if needed)."""
    out = []
    for line in text.splitlines():
        words = line.split()
        if "osp" not in words:
            continue
        words = words[words.index("osp") + 1:]
        if words[:2] != ["ev", "lock"] or len(words) != 7:
            continue
        seq, t, ref, locked, level = words[2:]
        if INTEGER.fullmatch(seq) and NUMBER.fullmatch(t) and INTEGER.fullmatch(ref) and locked in ("0", "1") \
                and INTEGER.fullmatch(level):
            out.append(dict(seq=int(seq), t=float(t), ref=int(ref), locked=locked == "1", level=int(level)))
    return out


def parse(kind, words):
    """One revision 2 or 3 line (kind, words after the kind) as a dict, None when malformed."""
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
    elif kind == "haseffect":
        if len(words) == 4 and ints(words) and all(w in ("0", "1") for w in words[1:]):
            return dict(found=True, actor=int(words[0]), has=words[1] == "1", dead=words[2] == "1",
                        loaded=words[3] == "1")
    elif kind == "lockstate":
        d = _lock(words)
        return None if d is None else dict(found=True, **d)
    elif kind == "angle":
        d = _pose(words)
        return None if d is None else dict(found=True, **d)
    elif kind == "sstate":
        if words == ["0"]:
            return dict(found=True, script=False)
        if words[:1] == ["1"] and len(words) <= 2:
            return dict(found=True, script=True, state=words[1] if len(words) == 2 else "")
    elif kind == "lockwatch":
        d = _lock(words[:5])
        if d is not None and len(words) == 6 and words[5] in ("0", "1"):
            return dict(found=True, registered=words[5] == "1", **d)
    elif kind == "lockset":
        before, after = _lock(words[:5]), _lock(words[5:])
        if before and after and len(words) == 10:
            return dict(found=True, before=before, after=after)
    elif kind == "moveref":
        if len(words) == 28 and words[27] in ("0", "1"):
            poses = [_pose(words[k:k + 9]) for k in (0, 9, 18)]
            if all(poses):
                return dict(found=True, before=poses[0], after=poses[1], later=poses[2], match=words[27] == "1")
    elif kind == "fall":
        if len(words) >= 6 and all(NUMBER.fullmatch(w) for w in words) and INTEGER.fullmatch(words[3]) \
                and INTEGER.fullmatch(words[5]):
            n = int(words[5])
            rest = words[6:]
            if n >= 1 and len(rest) == 2 * n:
                return dict(found=True, x=float(words[0]), y=float(words[1]), z0=float(words[2]),
                            height=int(words[3]), t0=float(words[4]),
                            samples=[(float(rest[2 * k]), float(rest[2 * k + 1])) for k in range(n)])
    return None
