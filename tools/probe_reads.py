# SPDX-License-Identifier: MIT OR Apache-2.0
"""The probe's revision 2, 3 and 4 calls (docs/probe-reads.md): the console calls and their log lines.

Revision 2: four reads that change nothing, Distance, Combat, QuestProperty and QuestState of papyrus/osp_probe.psc.
Revision 3: four more reads (HasEffect, LockState, Angle, ScriptState), a registration of our second script for lock
events (LockWatch, whose events come back as `ev lock` lines, read by `lock_events()`), and two calls that change the
game (LockSet, MoveRef). Revision 4: three more reads (Activation, Furniture, SitState) and two more calls that
change the game (ActivationSet, KeywordRemove). `call()`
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
         "lockwatch": "LockWatch", "lockset": "LockSet", "moveref": "MoveRef",
         # revision 4
         "activation": "Activation", "activationset": "ActivationSet", "furniture": "Furniture",
         "sitstate": "SitState", "kwremove": "KeywordRemove"}
REVISION_3 = ("HasEffect", "LockState", "Angle", "ScriptState", "LockWatch", "LockSet", "MoveRef")
REVISION_4 = ("Activation", "ActivationSet", "Furniture", "SitState", "KeywordRemove")
# the calls that change the game (a design's safety names each one it makes)
CHANGES_GAME = ("LockSet", "MoveRef", "ActivationSet", "KeywordRemove")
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
    elif function in ("LockState", "Angle", "LockWatch", "Activation", "Furniture", "SitState"):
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
    elif function == "ActivationSet":
        ref, block = arguments
        if ref[0] in ("slot", "player") or block not in (0, 1):
            raise ValueError("ActivationSet takes a reference by plugin (never the player) and 0 or 1")
        args = ref_arguments(ref) + [block]
    elif function == "KeywordRemove":
        ref, keyword = arguments
        if ref[0] in ("slot", "player") or keyword[0] in ("slot", "player"):
            raise ValueError("KeywordRemove takes a reference by plugin (never the player) and a keyword by plugin")
        args = ref_arguments(ref) + ref_arguments(keyword)
    elif function == "ScriptState":
        plugin, form, alias, script = arguments
        if not isinstance(form, int) or form < 0 or not isinstance(alias, int) or alias < -1:
            raise ValueError("ScriptState takes a form ID and an alias ID (-1: the form itself)")
        args = [plugin, form, alias, *script_parts(script)]
    else:
        raise ValueError(f"{function}: not a revision 2, 3 or 4 call")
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


def _activation(words):
    """ID BLOCKED LOADED (revision 4's ActivationText) as a dict, None when malformed."""
    if len(words) == 3 and all(INTEGER.fullmatch(w) for w in words) and all(w in ("0", "1") for w in words[1:]):
        return dict(id=int(words[0]), blocked=words[1] == "1", loaded=words[2] == "1")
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
    """One revision 2, 3 or 4 line (kind, words after the kind) as a dict, None when malformed."""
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
    elif kind == "activation":
        d = _activation(words)
        return None if d is None else dict(found=True, **d)
    elif kind == "activationset":
        before, after = _activation(words[:3]), _activation(words[3:])
        if before and after and len(words) == 6:
            return dict(found=True, before=before, after=after)
    elif kind == "furniture":
        if len(words) == 4 and ints(words) and all(w in ("0", "1") for w in words[1:]):
            return dict(found=True, id=int(words[0]), in_use=words[1] == "1", in_use_unreserved=words[2] == "1",
                        loaded=words[3] == "1")
    elif kind == "sitstate":
        if len(words) == 3 and ints(words):
            return dict(found=True, actor=int(words[0]), state=int(words[1]), furniture=int(words[2]))
    elif kind == "kwremove":
        if len(words) == 4 and ints(words) and all(w in ("0", "1") for w in words[1:]):
            return dict(found=True, id=int(words[0]), before=words[1] == "1", after=words[2] == "1", base=words[3] == "1")
    elif kind == "moveref":
        if len(words) == 28 and words[27] in ("0", "1"):
            poses = [_pose(words[k:k + 9]) for k in (0, 9, 18)]
            if all(poses):
                return dict(found=True, before=poses[0], after=poses[1], later=poses[2], match=words[27] == "1")
    return None
