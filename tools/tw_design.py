# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP on the walk gym (docs/tp5-protocol.md): our walk gym test plugin's cell check, then where the player comes to
rest after it is placed by the console over the gym's stations, read by the probe at once and over 4 s of game time.

No movement key is pressed: every reading is a placement (`player.setpos` x, y, z, the console open, so the world
does not run between them) and a settle read (the probe's Settle). The stations' heights and the points come from the
plugin's case file and from the builder's drop table (our walk model's prediction for each point), both under build/
beside the plugin and pinned here; the points that need a key hold (step climbing, ramp walking, stop positions at a
wall or the door) are tp-6's (docs/tp5-protocol.md, "Not here").

`steps(part, inputs, log)` returns the harness steps and the reads, as tp_design does.
"""
import csv
import hashlib
import io
import json
import math
import re
from pathlib import Path

import tp_design
from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 1
PARTS = ("W",)
PROTOCOL = "docs/tp5-protocol.md"
PROTOCOL_SHA256 = "8f998434a416551c5af535ff4354a003c0c28c3cf403de8523b8be87cd8c5e6a"
PLUGIN_FILE = "osp_test_walkgym.esp"
PLUGIN_SHA256 = "38ffb7e4756af42eb68c150d1201b35b1e568f2e165df33bc1bc4323c88d6660"
CASE_SHA256 = "eedb079cf71a10893332e41ee360a8e6691bd6675a19c8e29f492f2961af1e8d"
WRITER_COMMIT = "e0986db"
DROPS_FILE = "osp_test_walkgym.drops.tsv"     # the builder's drop table, beside the plugin under build/
DROPS_SHA256 = "44aebb875b1ce087e4cf403fdaf8a4c4b9e22f0dcd5f98413273bdf8517e646c"
CELL = "ospwgRoom"
ENTRY = "entry"
KINDS = dict(CELL="cell", REFR="reference")
# Waits (ms): the settle read takes 4 s of game time after the console closes; its line is in the log a little later.
SETTLE_GAME_MS = 4000
WAIT_PER_DROP = SETTLE_GAME_MS + 2500
WAIT_PER_TOGGLE = 3000
CLEARANCE = 40                # units above the surface a placement starts at, where the table's start is higher
# The table's rows read here, by label pattern; the rows before the steps (`_before`) and in front of the wall and
# the door (`_south`) are starting points for tp-6's key holds.
TABLE_ROWS = re.compile(r"entry|step[0-9]+_top|ramp[0-9]+_[+-][0-9]+|slab[0-9]+_(?:on|under)|dip[0-9]+|curb[0-9]+")
# Started CLEARANCE above the higher of the surface under the point and the model's rest height (no long falls).
LOWERED = re.compile(r"ramp[0-9]+_[+-][0-9]+|slab[0-9]+_on")
# Placements beside a wall's north face (y = face + d), above its top: the capsule's radius, bracketed by which ones
# fall straight down and which are pushed off the edge (d < 0: over the top itself).
WALL_OFFSETS = (-16, 4, 12, 20, 28, 36, 44)
# Placements over the door's line (x offsets from its origin), above it: whether anything there stops a fall.
DOOR_OFFSETS = (-64, -32, 0, 32, 64)
ABOVE = 44                    # units above a wall's, a box's or the door's placement height
DOOR_HEIGHT = 300             # the door's placements start here (the door's height is not in the case)
REPEATS = ("entry", "step32_top", "ramp45_+0", "slab120_under", "curb8")
TILE = dict(half=128.0, thick=32.0)   # the solid tile: 256 x 256, 32 thick, its top face at the reference's z


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, plugin=PLUGIN_SHA256, case=CASE_SHA256, writer=WRITER_COMMIT,
                           drops=DROPS_SHA256, cell=CELL, entry=ENTRY, settle=SETTLE_GAME_MS, wait=WAIT_PER_DROP,
                           toggle=WAIT_PER_TOGGLE, clearance=CLEARANCE, rows=TABLE_ROWS.pattern,
                           lowered=LOWERED.pattern, wall=WALL_OFFSETS, door=DOOR_OFFSETS, above=ABOVE,
                           door_height=DOOR_HEIGHT, repeats=REPEATS, tile=TILE,
                           gate=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE, tp_design.FLOOR_TOP,
                                 tp_design.REST_TOLERANCE, tp_design.STILL_TOLERANCE]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def protocol_of(part, inputs=None):
    return PROTOCOL, PROTOCOL_SHA256


def version_of(part, inputs=None):
    return VERSION


def digest_of(part, inputs=None):
    return design_digest()


# ------------------------------------------------------------------------------------------- inputs

def _table(path):
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != DROPS_SHA256:
        raise ValueError("the walk gym's drop table is not the one pinned in tools/tw_design.py")
    rows = list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))
    return {r["label"]: r for r in rows}


def make_inputs(plugin, mod_index):
    """The walk gym's inputs: our forms and references (base, position, disabled), and the drops, each a placement
    (x, y, z) with what it reads and, for the table's rows, our walk model's rest point."""
    if plugin["sha256"] != PLUGIN_SHA256 or plugin["case_sha256"] != CASE_SHA256 or plugin["file"] != PLUGIN_FILE:
        raise ValueError("the walk gym design is fixed for the plugin named in tools/tw_design.py")
    if type(mod_index) is not int or not 1 <= mod_index <= 0xFD:
        raise ValueError("the test plugin's load-order index is 1..253")
    case = json.loads(Path(plugin["case_file"]).read_bytes())
    table = _table(Path(plugin["path"]).parent/DROPS_FILE)
    forms = {}
    for f in plugin["ids"]:
        if f["signature"] not in KINDS:
            raise ValueError("a form kind the walk gym design does not read: " + f["signature"])
        forms[f["role"]] = dict(id=tp_design._object_id(f["object_id"]), kind=KINDS[f["signature"]])
    masters = [m if isinstance(m, str) else m.get("file") for m in case.get("masters", [])]

    def load_order_id(base):
        source, _, rest = base.partition(":")
        if source not in masters:
            raise ValueError("a reference's base is in a master the case does not name")
        return (masters.index(source) << 24) | tp_design._object_id(rest)

    refs, roles = {}, []
    (cell,) = case["cells"]
    for r in cell["references"]:
        refs[r["role"]] = dict(id=forms[r["role"]]["id"], base=load_order_id(r["base"]),
                               position=[float(v) for v in r["position"]],
                               rotation=[float(v) for v in r.get("rotation", (0, 0, 0))],
                               disabled=bool(r.get("disabled", False)))
        roles.append(r["role"])
    for role in (ENTRY, "wall_face", "box_disabled", "box_enabled", "door"):
        if role not in refs:
            raise ValueError("the case lacks the role " + role)
    drops = []
    for label, row in table.items():
        if not TABLE_ROWS.fullmatch(label):
            continue
        x, y, z = (float(row[k]) for k in ("x", "y", "z"))
        if LOWERED.fullmatch(label):
            z = min(z, math.ceil(max(float(row["surface_z"]), float(row["rest_z"]))) + CLEARANCE)
        drops.append(dict(label=label, station=re.match(r"[a-z]+", label).group(0), at=[x, y, z],
                          model=[float(row[k]) for k in ("rest_x", "rest_y", "rest_z")],
                          model_start=float(row["z"])))
    wall = refs["wall_face"]["position"]
    face, top = wall[1] + TILE["thick"] / 2, wall[2] + TILE["half"]
    for d in WALL_OFFSETS:
        drops.append(dict(label=f"wall{d:+d}", station="wall", at=[wall[0], face + d, top + ABOVE], offset=d,
                          face=face, top=top))
    box_top = {role: refs[role]["position"][2] + TILE["half"] for role in ("box_disabled", "box_enabled")}
    door = refs["door"]["position"]
    doors = [dict(label=f"door{d:+d}", station="door", at=[door[0] + d, door[1], DOOR_HEIGHT], offset=d,
                  floor=door[2]) for d in DOOR_OFFSETS]
    by_label = {d["label"]: d for d in drops}
    for label in REPEATS:
        if label not in by_label:
            raise ValueError("a repeated point is not in the table: " + label)
    return dict(design="tw", plugin=PLUGIN_FILE, mod_index=mod_index, forms=forms, refs=refs, ref_roles=roles,
                entry_role=ENTRY, rest_gate=True, cell_id=forms["gym"]["id"], load_order_base=mod_index << 24,
                drops=drops, doors=doors, box_top=box_top, repeats=list(REPEATS))


# ------------------------------------------------------------------------------------------- batches

def _number(v):
    text = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if text == "-0" else text


class _Builder(tp_design._Builder):
    def drop(self, d, **meaning):
        """The placement (three setpos lines) and the settle read, in one batch: the console runs the lines in order,
        and the settle read's later reads count game time only, after the console closes."""
        self.flush()
        x, y, z = d["at"]
        self.text += [f"player.setpos x {_number(x)}", f"player.setpos y {_number(y)}", f"player.setpos z {_number(z)}"]
        self.call("Settle", [], question="settle", label=d["label"], station=d["station"], **meaning)
        self.pending = 0
        self.wait(WAIT_PER_DROP)

    def toggle(self, role, enable):
        self.flush()
        self.call("Toggle", [self.plugin, self.id(role), enable], question="toggle", role=role, enable=enable)
        self.call("RefInfo", [self.plugin, self.id(role)], question="refafter", role=role, enable=enable)
        self.flush(WAIT_PER_TOGGLE)


def _box(inputs, role, phase):
    p = inputs["refs"][role]["position"]
    return dict(label=f"{role}_{phase}", station="box", at=[p[0], p[1], inputs["box_top"][role] + ABOVE], role=role,
                phase=phase, top=inputs["box_top"][role], floor=tp_design.FLOOR_TOP)


def start(b):
    b.text += [probe_command("Open", b.log, "open")]
    b.wait(tp_design.WAIT_AFTER_OPEN)
    b.text += [f"coc {CELL}"]
    b.wait(tp_design.WAIT_AFTER_LOAD)
    b.text += ["snapshot cell"]


def cell_check(b):
    b.call("Player", [], question="stand", phase="first")
    b.flush(tp_design.STAND_MS)
    b.call("Player", [], question="stand", phase="second")
    b.flush()
    for role, f in b.inputs["forms"].items():
        b.call("FormKind", [b.plugin, f["id"]], question="formkind", role=role)
    b.flush()
    for role in b.inputs["ref_roles"]:
        b.call("RefInfo", [b.plugin, b.id(role)], question="ref", role=role)
    b.flush()
    b.call("Mark", [], question="cellcheck")
    b.flush()
    b.text.append("gate cell")


def part_w(b):
    inputs = b.inputs
    for d in inputs["drops"]:
        b.drop(d, **{k: v for k, v in d.items() if k not in ("label", "station", "at")}, at=d["at"])
    for d in inputs["doors"]:
        b.drop(d, **{k: v for k, v in d.items() if k not in ("label", "station", "at")}, at=d["at"])
    # The boxes: the one written initially disabled, the enabled one, then the enabled one disabled at run time
    # (the probe's Toggle) and enabled again.
    for role, phase in (("box_disabled", "written"), ("box_enabled", "written")):
        d = _box(inputs, role, phase)
        b.drop(d, **{k: v for k, v in d.items() if k not in ("label", "station", "at")}, at=d["at"])
    for enable, phase in ((0, "disabled"), (1, "enabled")):
        b.toggle("box_enabled", enable)
        d = _box(inputs, "box_enabled", phase)
        b.drop(d, **{k: v for k, v in d.items() if k not in ("label", "station", "at")}, at=d["at"])
    by_label = {d["label"]: d for d in inputs["drops"]}
    for label in inputs["repeats"]:
        d = dict(by_label[label], label=label)
        b.drop(d, **{k: v for k, v in d.items() if k not in ("label", "station", "at")}, at=d["at"], repeat=True)


def steps(part, inputs, log):
    if part not in PARTS or inputs.get("design") != "tw":
        raise ValueError("the walk gym runs part W")
    b = _Builder(inputs, log)
    start(b)
    cell_check(b)
    part_w(b)
    b.call("Player", [], question="where", phase="end")
    b.flush(tp_design.WAIT_AT_END)
    b.text.append("qqq")
    st = []
    for chunk in "\n".join(b.text).split("\ngate cell\n"):
        if st:
            st.append(dict(gate="cell"))
        st += parse_sequence(chunk + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("TP refused by the walk gym's safety check: " + "; ".join(refused))
    return st, b.reads


SAFE = ("open", "mark", "player", "formkind", "refinfo", "settle", "toggle")
SETPOS = re.compile(r"player\.setpos ([xyz]) (-?[0-9]{1,4}(?:\.[0-9]{1,2})?)")
BOUNDS = dict(x=(-1152, 1152), y=(-1152, 1152), z=(-50, 400))


def safety(step_list, inputs):
    """Every console command is the snapshot, the load of our cell, a setpos of the player inside the gym (x and y
    within the floor, z from -50 to 400), or a probe call on SAFE with our plugin as its plugin; Toggle only on the
    box the design disables."""
    out = []
    toggle = f'"{PLUGIN_FILE}" {inputs["forms"]["box_enabled"]["id"]} '.casefold()
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low in ("ospsnap", f"coc {CELL}".casefold()):
                continue
            m = SETPOS.fullmatch(low)
            if m:
                lo, hi = BOUNDS[m.group(1)]
                if not lo <= float(m.group(2)) <= hi:
                    out.append(f"step {n}: a placement outside the gym")
                continue
            m = tp_design.PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command the walk gym does not send: {c.split(' ')[0]}")
            elif m.group(1) not in SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the walk gym's list")
            elif m.group(1) == "toggle" and not re.search(r' "k[0-9]+" ' + re.escape(toggle) + r'[01]$', low):
                out.append(f"step {n}: Toggle on a reference other than the box the design disables")
            elif m.group(1) not in ("open", "mark", "player", "settle") and f'"{PLUGIN_FILE}"' not in low:
                out.append(f"step {n}: a probe call on a plugin other than ours")
    return out


def describe(inputs):
    st, reads = steps("W", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    wait = tp_design.wait_seconds(st)
    return {"W": dict(reads=len(reads), drops=sum(r["question"] == "settle" for r in reads), batches=batches,
                      wait_minutes=math.ceil(wait / 60),
                      expected_minutes=math.ceil((wait + tp_design.BATCH_OVERHEAD_S * batches) / 60))}
