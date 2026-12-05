# SPDX-License-Identifier: MIT OR Apache-2.0
"""AV1 (docs/av1.md): level, XP and actor values read through the probe and the
snapshots. The design is fixed here; the records it names come from a private
input under build/ (`av1.json`), never from this file.

Two parts, each from the same level-1 save (the level cannot be lowered):

- A: the XP curve (GetXPForLevel), base values, XP given in known amounts
  (console) and as rewards (the game's script function), then value changes.
- B: the XP curve again, then `setlevel` through a list of levels with the
  player's derived values and the levels of relative-level actors read at each.

`sequence(part, inputs, log)` returns the harness sequence (experiment_core
format) and the list of reads: one dict per probe call, keyed by its tag
(`k0`, `k1`, ...), saying what it reads. The analysis (analyze_av1.py) finds
each line by its tag.
"""
import hashlib
import json
import re

from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("A", "B")
XP_LEVELS = tuple(range(0, 102))
LEVELS = tuple(range(1, 13)) + (20, 30, 50, 75, 100)
# Totals of XP given through the console from level 1 (each step adds the
# difference to the last): both sides of 200 and of 475 (the hypothesis's first
# two thresholds), then a jump over several levels.
XP_TOTALS = (10, 50, 100, 199, 200, 201, 474, 475, 476, 5476)
# XP rewards through Game.RewardPlayerXP: amount, direct (1: without the XP gain
# modifiers), and the Intelligence set through the console before it (None: unchanged).
# The amounts keep the product under the hypothesis away from a half, and tell
# floor, rounding and ceiling apart (17 x 1.03, 7 x 1.03, 2 x 1.3).
REWARDS = (
    dict(amount=100, direct=1, intelligence=None),
    dict(amount=100, direct=0, intelligence=None),
    dict(amount=17, direct=0, intelligence=None),
    dict(amount=7, direct=0, intelligence=None),
    dict(amount=100, direct=0, intelligence=10),
    dict(amount=2, direct=0, intelligence=None),
    dict(amount=100, direct=1, intelligence=None),
    dict(amount=3, direct=0, intelligence=1),
)
# One protocol per actor and actor value, each step one probe call in a batch of its own.
PROTOCOL = (("set", 50), ("damage", 10), ("restore", 4), ("mod", 7), ("set", 60), ("restore", 100),
            ("mod", -3), ("damage", 5))
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_CONSOLE_XP = 1500
WAIT_AFTER_SETLEVEL = 1500
WAIT_AFTER_SETAV = 500
WAIT_AFTER_ONE_CALL = 2500
WAIT_AFTER_REWARD = 3000
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
NEEDED_VALUES = ("experience", "health", "action_points", "carry_weight", "intelligence", "strength", "endurance",
                 "agility")


def _form(entry, what):
    plugin, ident = entry.get("plugin"), entry.get("id")
    if not isinstance(plugin, str) or not re.fullmatch(r"[A-Za-z0-9_ .-]{1,128}\.(?:esm|esp|esl)", plugin, re.I):
        raise ValueError(f"{what}: a plugin file name")
    if type(ident) is not int or not 0 < ident <= 0xFFFFFF:
        raise ValueError(f"{what}: an ID within its plugin (1 to 0xFFFFFF)")
    return [plugin, ident]


def check_inputs(inputs):
    """The private input's shape (names are the operator's); raises ValueError."""
    values = inputs.get("actor_values", {})
    for role in NEEDED_VALUES:
        if role not in values:
            raise ValueError(f"av1.json: actor_values needs {role}")
    for role, entry in values.items():
        if not ROLE.fullmatch(role):
            raise ValueError(f"av1.json: role {role!r}")
        _form(entry, role)
        if not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,99}", str(entry.get("editor_id", ""))):
            raise ValueError(f"av1.json: {role} needs its editor ID (the console takes it)")
    for group in ("references", "bases"):
        for role, entry in inputs.get(group, {}).items():
            if not ROLE.fullmatch(role) or role == "player":
                raise ValueError(f"av1.json: {group} role {role!r}")
            _form(entry, role)
    refs, bases = inputs.get("references", {}), inputs.get("bases", {})
    bv = inputs.get("base_values", {})
    for actor in bv.get("actors", []):
        if actor != "player" and actor not in refs:
            raise ValueError(f"av1.json: base_values actor {actor} is not a reference")
    for base in bv.get("placed", []):
        if base not in bases:
            raise ValueError(f"av1.json: base_values placed {base} is not a base")
    for av in bv.get("avs", []):
        if av not in values:
            raise ValueError(f"av1.json: base_values av {av} is not an actor value role")
    rel = inputs.get("relative", {})
    for ref in rel.get("references", []):
        if ref not in refs:
            raise ValueError(f"av1.json: relative reference {ref} is not a reference")
    for base in rel.get("placed", []):
        if base not in bases:
            raise ValueError(f"av1.json: relative placed {base} is not a base")
    ch = inputs.get("changes", {})
    for actor in ch.get("actors", []):
        if actor != "player" and actor not in refs:
            raise ValueError(f"av1.json: changes actor {actor} is not a reference")
    for av in ch.get("avs", []):
        if av not in values:
            raise ValueError(f"av1.json: changes av {av} is not an actor value role")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records)."""
    text = json.dumps(dict(version=VERSION, xp_levels=XP_LEVELS, levels=LEVELS, xp_totals=XP_TOTALS,
                           rewards=REWARDS, protocol=PROTOCOL), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


class _Builder:
    def __init__(self, inputs, log):
        self.inputs, self.log = inputs, log
        self.lines, self.reads, self.pending, self.marks = [], [], 0, 0

    def ref(self, actor):
        return ["player", 0] if actor == "player" else _form(self.inputs["references"][actor], actor)

    def av(self, role):
        return _form(self.inputs["actor_values"][role], role)

    def call(self, function, arguments, **meaning):
        tag = f"k{len(self.reads)}"
        self.lines.append(probe_command(function, self.log, tag, arguments))
        self.reads.append(dict(tag=tag, function=function, **meaning))
        self.pending += 1
        return tag

    def flush(self, wait=None):
        """A mark after a block of calls, then the wait the block needs."""
        if not self.pending:
            return
        self.lines.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.lines.append(f"wait {wait if wait is not None else probe_wait(self.pending + 1)}")
        self.pending = 0

    def console(self, *commands, wait):
        self.lines += list(commands) + [f"wait {wait}"]

    def snapshot(self, tag):
        self.lines.append(f"snapshot {tag}")

    def xp_curve(self, phase):
        for level in XP_LEVELS:
            self.call("XPForLevel", [level], question="xp_curve", phase=phase, level=level)
        self.flush()

    def player_xp(self, question, step):
        self.call("Player", [], question=question, step=step, read="player")
        self.call("Values", self.ref("player") + self.av("experience"), question=question, step=step,
                  read="experience")
        self.flush()


def sequence(part, inputs, log):
    """(text, reads) of one part: the harness sequence and what each probe call reads."""
    if part not in PARTS:
        raise ValueError("AV1 part is A or B")
    check_inputs(inputs)
    b = _Builder(inputs, log)
    values = inputs["actor_values"]
    b.lines += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}"]
    b.xp_curve(part)
    if part == "A":
        b.snapshot("start")
        bv = inputs.get("base_values", {})
        for actor in bv.get("actors", []):
            for av in bv.get("avs", []):
                b.call("Values", b.ref(actor) + b.av(av), question="base_values", actor=actor, av=av, placed=False)
        for base in bv.get("placed", []):
            for av in bv.get("avs", []):
                b.call("Placed", _form(inputs["bases"][base], base) + b.av(av), question="base_values",
                       actor=base, av=av, placed=True)
        b.call("Player", [], question="base_values", read="player")
        b.flush()
        given = 0
        exp = values["experience"]["editor_id"]
        for i, total in enumerate(XP_TOTALS):
            b.console(f"player.modav {exp} {total - given}", wait=WAIT_AFTER_CONSOLE_XP)
            given = total
            b.snapshot(f"xp{i}")
            b.player_xp("xp_console", i)
        intelligence = values["intelligence"]["editor_id"]
        for j, reward in enumerate(REWARDS):
            if reward["intelligence"] is not None:
                b.console(f"player.setav {intelligence} {reward['intelligence']}", wait=WAIT_AFTER_SETAV)
            b.call("RewardXP", [reward["amount"], reward["direct"]] + b.av("experience"), question="xp_reward",
                   step=j, amount=reward["amount"], direct=reward["direct"], intelligence=reward["intelligence"])
            b.flush(WAIT_AFTER_REWARD)
            b.snapshot(f"rw{j}")
            b.player_xp("xp_reward_after", j)
        ch = inputs.get("changes", {})
        n = 0
        for actor in ch.get("actors", []):
            for av in ch.get("avs", []):
                for k, (op, amount) in enumerate(PROTOCOL):
                    b.call("Change", b.ref(actor) + b.av(av) + [op, amount], question="changes", actor=actor,
                           av=av, step=k, op=op, amount=amount)
                    b.flush(WAIT_AFTER_ONE_CALL)
                    if actor == "player":
                        b.snapshot(f"ch{n}")
                    n += 1
    else:
        rel = inputs.get("relative", {})
        for level in LEVELS:
            b.console(f"player.setlevel {level}", wait=WAIT_AFTER_SETLEVEL)
            b.snapshot(f"l{level}")
            b.call("Player", [], question="levels", level=level, read="player")
            for role in ("health", "action_points", "carry_weight", "experience"):
                b.call("Values", b.ref("player") + b.av(role), question="levels", level=level, read=role)
            for ref in rel.get("references", []):
                b.call("Level", b.ref(ref), question="relative", level=level, actor=ref, placed=False)
            for base in rel.get("placed", []):
                b.call("Placed", _form(inputs["bases"][base], base) + ["none", 0], question="relative",
                       level=level, actor=base, placed=True)
            b.flush()
    b.lines.append("qqq")
    return "\n".join(b.lines) + "\n", b.reads
