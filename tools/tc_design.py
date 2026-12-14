# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP on the cell check plugin (docs/tp8-protocol.md): why the player does not rest in our cells. Four cells of one
plugin with the same solid floor and entry point, differing only in the cell's data flags and water height, each
entered in turn: the cell check in report mode (nothing gates), then two traces at the entry point of where the player
is, whether it swims, its cell and whether that cell is interior and attached, and which floor references have their
3D, at once and over 4 s of game time.

The probe's Settle and the four diagnostic reads (papyrus/test/osp_cc_*.psc, one script each, so that a native the
game lacks cannot stop the probe or another read from loading) are started in one batch and run side by side.

Two versions of the plugin, one file name, told apart by their pins: version 1 (tp-8, docs/tp8-protocol.md), cells A,
B, D and E differing in flags and water height; version 2 (tp-9, docs/tp9-protocol.md), cells F, G, H and I with the
walk gym's cell record, differing in floor extent, entry point and the entry marker's place in the cell's order.
Version 2 drops the swim read (tp-8's script log: the game has no such native) and counts the floor references with
their 3D (its first cell has 81, past a mask's bits).

`steps(part, inputs, log)` returns the harness steps and the reads, as tp_design does.
"""
import hashlib
import json
import math
import re
from pathlib import Path

import tp_design
from experiment_core import parse_sequence
from situation import PROBE, probe_command

VERSION = 1
PARTS = ("C",)
PROTOCOL = "docs/tp8-protocol.md"
PROTOCOL_SHA256 = "25b02e9b0f0a82df2dd7aea9657753f98a32d68c2379d83512758c56a2d7cf4b"
PLUGIN_FILE = "osp_test_cellcheck.esp"
PLUGIN_SHA256 = "3252df2801d63a2bab82ddbdd49c8466e1af6e6626035035ee318c9a18be98f8"
CASE_SHA256 = "09c7ae2510c9b2ee7cadc61102ba66f93d459b4b825d1ec4fee7f193dff9c7d9"
# The builder's generator is not in a repository: the writer field carries the first 12 hexadecimal digits of its
# SHA-256 instead of a commit (docs/tp8-protocol.md).
WRITER_COMMIT = "fbd6bdd24b56"
KINDS = dict(CELL="cell", REFR="reference")
# The cells, by role, in the order of the case, and the visits: each once, then B and A again in reverse.
CELLS = ("cell_a", "cell_b", "cell_d", "cell_e")
VISITS = ("cell_a", "cell_b", "cell_d", "cell_e", "cell_b", "cell_a")
FLOORS = 9                    # each cell's floor tiles, the references after its entry point, in object ID order
TRACES = 2
# Our diagnostic scripts, installed with the plugin for the run (the plugin itself has none).
EXTRA_SCRIPTS = ("osp_cc_where", "osp_cc_swim", "osp_cc_inside", "osp_cc_attached")
READS = (("osp_cc_where", "Where", "where"), ("osp_cc_swim", "Swim", "swim"), ("osp_cc_inside", "Inside", "inside"),
         ("osp_cc_attached", "Attached", "attached"))
TRACE_GAME_MS = 4000
WAIT_PER_TRACE = TRACE_GAME_MS + 2500
# The readings' thresholds (docs/tp8-protocol.md).
REST = dict(top=tp_design.FLOOR_TOP, within=tp_design.REST_TOLERANCE, still=tp_design.STILL_TOLERANCE)
SINK = 20.0                   # below the floor's top by more than this at any sample: `sinks`
SWIM_MAJORITY = 0.5           # a trace swims when more than this share of its samples read 1


def design_digest():
    text = json.dumps(dict(version=VERSION, parts=PARTS, plugin=PLUGIN_SHA256, case=CASE_SHA256, writer=WRITER_COMMIT,
                           cells=CELLS, visits=VISITS, floors=FLOORS, traces=TRACES, scripts=EXTRA_SCRIPTS,
                           reads=READS, trace=TRACE_GAME_MS, wait=WAIT_PER_TRACE, rest=REST, sink=SINK,
                           swim=SWIM_MAJORITY,
                           check=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE, tp_design.WAIT_AFTER_LOAD]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ------------------------------------------------------------------------------------------- version 2 (tp-9)

V2_VERSION = 2
V2_PROTOCOL = "docs/tp9-protocol.md"
V2_PROTOCOL_SHA256 = "ea49aa79c624205bca4320b17119edc3b319f14e9c72de2cf42ef7ab4fe87f80"
V2_PLUGIN_SHA256 = "ff0d401b3781ce8ec944d66ec5c95edd7f39b3e677065d357ac33a70a96bdca0"
V2_CASE_SHA256 = "357fd4ce34aca3dda4d6088e4ae1da04edabf5a127fc81ee95c6c4e802f5f587"
V2_WRITER_COMMIT = "11c88234a761"   # the first 12 digits of the version 2 generator's SHA-256 (not in a repository)
V2_CELLS = ("cell_f", "cell_g", "cell_h", "cell_i")
V2_VISITS = ("cell_f", "cell_g", "cell_h", "cell_i", "cell_i", "cell_f")
V2_EXTRA_SCRIPTS = ("osp_cc_where", "osp_cc_inside", "osp_cc_attached")
V2_READS = (("osp_cc_where", "WhereN", "wheren"), ("osp_cc_inside", "Inside", "inside"),
            ("osp_cc_attached", "Attached", "attached"))
# The single-cause readings (the builder's, docs/tp9-protocol.md): which cells do not rest under each cause.
V2_CAUSES = dict(all_hold=(), other_geometry=("cell_f", "cell_g", "cell_h", "cell_i"),
                 floor_extent=("cell_g", "cell_h", "cell_i"), entry_spot=("cell_h",), marker_order=("cell_i",))


def v2_digest():
    text = json.dumps(dict(version=V2_VERSION, parts=PARTS, plugin=V2_PLUGIN_SHA256, case=V2_CASE_SHA256,
                           writer=V2_WRITER_COMMIT, cells=V2_CELLS, visits=V2_VISITS, scripts=V2_EXTRA_SCRIPTS,
                           reads=V2_READS, causes=V2_CAUSES, traces=TRACES, trace=TRACE_GAME_MS,
                           wait=WAIT_PER_TRACE, rest=REST, sink=SINK,
                           check=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE, tp_design.WAIT_AFTER_LOAD]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _v2(inputs):
    return bool(inputs) and inputs.get("version") == V2_VERSION


def _v3(inputs):
    return bool(inputs) and inputs.get("version") in (V3_VERSION, V4_VERSION)


def _v4(inputs):
    return bool(inputs) and inputs.get("version") == V4_VERSION


def protocol_of(part, inputs=None):
    if _v4(inputs) or part in V4_PARTS:
        return V4_PROTOCOL, V4_PROTOCOL_SHA256
    if _v3(inputs) or part in V3_PARTS:
        return V3_PROTOCOL, V3_PROTOCOL_SHA256
    return (V2_PROTOCOL, V2_PROTOCOL_SHA256) if _v2(inputs) else (PROTOCOL, PROTOCOL_SHA256)


def version_of(part, inputs=None):
    if _v4(inputs) or part in V4_PARTS:
        return V4_VERSION
    if _v3(inputs) or part in V3_PARTS:
        return V3_VERSION
    return V2_VERSION if _v2(inputs) else VERSION


def digest_of(part, inputs=None):
    if _v4(inputs) or part in V4_PARTS:
        return v4_digest()
    if _v3(inputs) or part in V3_PARTS:
        return v3_digest()
    return v2_digest() if _v2(inputs) else design_digest()


def make_inputs(plugin, mod_index, part="C"):
    """Per cell: its editor ID, flags and water height (reported), its form ID, its references (base, position), its
    entry point and its floor references' first object ID. Part B is version 3 (make_inputs_v3)."""
    if part in V3_PARTS:
        return make_inputs_v3(plugin, mod_index)
    if part in V4_PARTS:
        return make_inputs_v3(plugin, mod_index, V4_VERSION)
    pins = {(PLUGIN_SHA256, CASE_SHA256): VERSION, (V2_PLUGIN_SHA256, V2_CASE_SHA256): V2_VERSION}
    version = pins.get((plugin["sha256"], plugin["case_sha256"]))
    if version is None or plugin["file"] != PLUGIN_FILE:
        raise ValueError("the cell check design is fixed for the plugins named in tools/tc_design.py")
    v2 = version == V2_VERSION
    if type(mod_index) is not int or not 1 <= mod_index <= 0xFD:
        raise ValueError("the test plugin's load-order index is 1..253")
    case = json.loads(Path(plugin["case_file"]).read_bytes())
    forms = {}
    for f in plugin["ids"]:
        if f["signature"] not in KINDS:
            raise ValueError("a form kind the cell check design does not read: " + f["signature"])
        forms[f["role"]] = dict(id=tp_design._object_id(f["object_id"]), kind=KINDS[f["signature"]],
                                editor_id=f.get("editor_id"))
    masters = [m if isinstance(m, str) else m.get("file") for m in case.get("masters", [])]

    def load_order_id(base):
        source, _, rest = base.partition(":")
        if source not in masters:
            raise ValueError("a reference's base is in a master the case does not name")
        return (masters.index(source) << 24) | tp_design._object_id(rest)

    cells = {}
    for c in case["cells"]:
        role = c["role"]
        if role not in forms or not re.fullmatch(r"ospcc2?[a-z]", str(forms[role]["editor_id"] or ""), re.I):
            raise ValueError("a cell of the case is not one of ours")
        refs, roles = {}, []
        for r in c["references"]:
            refs[r["role"]] = dict(id=forms[r["role"]]["id"], base=load_order_id(r["base"]),
                                   position=[float(v) for v in r["position"]])
            roles.append(r["role"])
        entry = [r for r in roles if r.endswith("_entry")]
        floors = sorted((r for r in roles if "_floor_" in r), key=lambda r: refs[r]["id"])
        if len(entry) != 1 or (len(floors) != FLOORS and not v2) or not floors or [refs[r]["id"] for r in floors] != list(
                range(refs[floors[0]]["id"], refs[floors[0]]["id"] + len(floors))):
            raise ValueError("a cell lacks its entry point or its floor references in a row")
        cells[role] = dict(editor_id=forms[role]["editor_id"], id=forms[role]["id"], flags=c.get("flags"),
                           water_height=float(c["water_height"]), refs=refs, ref_roles=roles, entry_role=entry[0],
                           first_floor=refs[floors[0]]["id"], floors=len(floors),
                           entry_order=roles.index(entry[0]),
                           floor_tops=sorted({refs[r]["position"][2] for r in floors}))
    if tuple(sorted(cells)) != (V2_CELLS if v2 else CELLS):
        raise ValueError("the case's cells are not the four the design names")
    extra = dict(version=V2_VERSION, writer_commit=V2_WRITER_COMMIT, extra_scripts=list(V2_EXTRA_SCRIPTS),
                 reads=[list(r) for r in V2_READS]) if v2 else dict(extra_scripts=list(EXTRA_SCRIPTS))
    return dict(design="tc", plugin=PLUGIN_FILE, mod_index=mod_index, forms=forms, cells=cells,
                load_order_base=mod_index << 24, visits=list(V2_VISITS if v2 else VISITS), **extra)


def visit_inputs(inputs, role):
    """One cell's inputs in the shape tp_design.cell_gate reads, in report mode (x, y and height not gated)."""
    c = inputs["cells"][role]
    forms = {r: f for r, f in inputs["forms"].items() if r == role or r in c["refs"]}
    return dict(plugin=inputs["plugin"], mod_index=inputs["mod_index"], forms=forms, refs=c["refs"],
                ref_roles=c["ref_roles"], entry_role=c["entry_role"], cell_id=c["id"],
                load_order_base=inputs["load_order_base"], xy_gate=False, rest_gate=False)


# ------------------------------------------------------------------------------------------- batches

class _Builder(tp_design._Builder):
    def read(self, script, function, arguments, **meaning):
        tag = f"k{len(self.reads)}"
        line = probe_command(function, self.log, tag, arguments).replace(f'"{PROBE}.', f'"{script}.', 1)
        self.text.append(line)
        self.reads.append(dict(tag=tag, function=function, script=script, **meaning))
        self.pending += 1


def visit(b, n, role):
    c = b.inputs["cells"][role]
    b.flush()
    b.text += [f"coc {c['editor_id']}"]
    b.wait(tp_design.WAIT_AFTER_LOAD)
    if n == 0:
        b.text += ["snapshot cell"]
    m = dict(visit=n, cell=role)
    b.call("Player", [], question="stand", phase="first", **m)
    b.flush(tp_design.STAND_MS)
    b.call("Player", [], question="stand", phase="second", **m)
    b.flush()
    for r in [role] + c["ref_roles"]:
        b.call("FormKind", [b.plugin, b.inputs["forms"][r]["id"]], question="formkind", role=r, **m)
    b.flush()
    for r in c["ref_roles"]:
        b.call("RefInfo", [b.plugin, c["refs"][r]["id"]], question="ref", role=r, **m)
    b.flush()
    for t in range(TRACES):
        b.call("Settle", [], question="settle", trace=t, **m)
        for script, function, kind in b.inputs.get("reads", READS):
            args = [b.plugin, c["first_floor"], c["floors"]] if kind in ("where", "wheren") else []
            b.read(script, function, args, question=kind, trace=t, **m)
        b.pending = 0
        b.wait(WAIT_PER_TRACE)


def steps(part, inputs, log):
    if (part in V3_PARTS and _v3(inputs) and not _v4(inputs)) or (part in V4_PARTS and _v4(inputs)):
        return steps_v3(part, inputs, log)
    if part not in PARTS or inputs.get("design") != "tc" or _v3(inputs):
        raise ValueError("the cell check plugin runs part C")
    b = _Builder(inputs, log)
    b.text += [probe_command("Open", b.log, "open")]
    b.wait(tp_design.WAIT_AFTER_OPEN)
    for n, role in enumerate(inputs["visits"]):
        visit(b, n, role)
    b.call("Player", [], question="where_end", phase="end")
    b.flush(tp_design.WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("TP refused by the cell check design's safety check: " + "; ".join(refused))
    return st, b.reads


SAFE = ("open", "mark", "player", "formkind", "refinfo", "settle")
CALL = re.compile(r'cgf "(osp_probe|osp_cc_where|osp_cc_swim|osp_cc_inside|osp_cc_attached)\.([a-z]+)" "[^"]*"'
                  r'(?: "[^"]*")?((?: (?:"[^"]*"|-?[0-9]+))*)$')


def safety(step_list, inputs):
    """Every console command is the snapshot, the load of one of our four cells, a probe call on SAFE (with our plugin
    where it names one), or one of our four diagnostic reads (Where on our plugin)."""
    out = []
    cocs = {f"coc {c['editor_id']}".casefold() for c in inputs["cells"].values()}
    ours = {(s.casefold(), f.casefold()) for s, f, _ in inputs.get("reads", READS)}
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low == "ospsnap" or low in cocs:
                continue
            m = CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command the cell check design does not send: {c.split(' ')[0]}")
            elif m.group(1) == "osp_probe" and m.group(2) not in SAFE:
                out.append(f"step {n}: probe function {m.group(2)} is not on the cell check design's list")
            elif m.group(1) != "osp_probe" and (m.group(1), m.group(2)) not in ours:
                out.append(f"step {n}: a diagnostic read outside its own script")
            elif m.group(2) in ("formkind", "refinfo", "where", "wheren") and f'"{PLUGIN_FILE}"' not in low:
                out.append(f"step {n}: a call on a plugin other than ours")
    return out


def describe(inputs):
    part = V4_PARTS[0] if _v4(inputs) else V3_PARTS[0] if _v3(inputs) else "C"
    st, reads = steps(part, inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    wait = tp_design.wait_seconds(st)
    return {part: dict(reads=len(reads), visits=len(inputs["visits"]), batches=batches,
                      wait_minutes=math.ceil(wait / 60),
                      expected_minutes=math.ceil((wait + tp_design.BATCH_OVERHEAD_S * batches) / 60))}


# ------------------------------------------------------------------------------------------- version 3 (tp-11)
# The bisection (docs/tp11-protocol.md), part B: six single-room test plugins loaded together, from the walk gym
# (whose room held the player in tp-5) one change at a time to the cell check plugin's version 2 (whose first room,
# tp-9's F, did not). Each room is entered once, in table order, then the walk gym's again; per visit the player's
# position twice, the entry marker, the player's room by the probe's Ask (before and after the Settle trace), and one
# Settle trace. No diagnostic script of ours and no 3D count: the only loose test script is the log helper, as in
# tp-5. A trace's wait is 6.5 s plus 0.25 s for each tile whose 3D it counts (tp-9's lesson); here it counts none.

V3_VERSION = 3
V3_PARTS = ("B",)
V3_PROTOCOL = "docs/tp11-protocol.md"
V3_PROTOCOL_SHA256 = "e8e4cadd23c7c489ee6f12b744ecfba44cc12eb989dcea9ecc93981187a34e44"
V3_WRITER_COMMIT = "f718b3e96e76"   # the first 12 digits of the bisection generator's SHA-256 (not in a repository)
# The rows in load order: label, plugin file, plugin and case SHA-256, writer field, the room's cell role, the row it
# changes from (None: the control). The first row loads at the count of the game's own full plugins (7 here), as the
# walk gym did in tp-5; the cell check plugin is the one the harness is given (--test-plugin), loaded last.
V3_ROWS = (
    ("P0", "osp_test_walkgym.esp", "38ffb7e4756af42eb68c150d1201b35b1e568f2e165df33bc1bc4323c88d6660",
     "eedb079cf71a10893332e41ee360a8e6691bd6675a19c8e29f492f2961af1e8d", "e0986db", "gym", None),
    ("B1", "osp_test_bisect1.esp", "c045dba5622d389c83aad214c1201b96d6e873baaede3ca51590d7e0269b3e9d",
     "1f38d4747d8fb65bd8a1beffb127995ad8f93f0139ae11751fabeb9414189c3a", V3_WRITER_COMMIT, "gym", "P0"),
    ("B2", "osp_test_bisect2.esp", "0e07d877ec9871c21b492dc11eac2d6a461801ce2db5df557caa69e11245943a",
     "1c971de096b1b3e4a93aea577a87c38cbcd801e69800be50ea7a294caee3455f", V3_WRITER_COMMIT, "gym", "B1"),
    ("B3", "osp_test_bisect3.esp", "3ad54f6d6c4100cd14a58afb37863ba7e661d485e8d1bec77c0208298a7dca6d",
     "5084bb755d891233bcf56b9de56ed8a4c36a629ac961cc3f85569ac7d14cc0e5", V3_WRITER_COMMIT, "gym", "B1"),
    ("B4", "osp_test_bisect4.esp", "234590980dc2261d9c46366789fdaa0cf8dd230621425b3e1c96cd788f9a60c9",
     "e01cc4fc1a417ca2744894e9ddfc0658041524fa2968b3eadf6dc607e6b7cdfb", V3_WRITER_COMMIT, "gym", "B3"),
    ("C2", PLUGIN_FILE, V2_PLUGIN_SHA256, V2_CASE_SHA256, V2_WRITER_COMMIT, "cell_f", "B4"),
)
V3_VISITS = ("P0", "B1", "B2", "B3", "B4", "C2", "P0")
# What the first failing row (in table order, every row before it holding) says the cause is.
V3_CAUSES = dict(B1="editor_ids", B2="other_records", B3="extra_references", B4="tiles_or_name", C2="more_cells")
V3_ENTRY = (0.0, -256.0, 0.0)  # every room's entry marker (checked against each case)
V3_HOLD = 1.0                  # holds: every height within this of the floor's top (z 0)
V3_FAIL = -2.0                 # fails: any height below this
V3_COUNTED_TILES = 0
V3_WAIT_PER_TRACE = TRACE_GAME_MS + 2500 + 250 * V3_COUNTED_TILES


def v3_digest():
    text = json.dumps(dict(version=V3_VERSION, parts=V3_PARTS, rows=V3_ROWS, visits=V3_VISITS, causes=V3_CAUSES,
                           entry=V3_ENTRY, hold=V3_HOLD, fail=V3_FAIL, counted=V3_COUNTED_TILES,
                           trace=TRACE_GAME_MS, wait=V3_WAIT_PER_TRACE, scripts=[],
                           check=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE, tp_design.WAIT_AFTER_LOAD]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


def _room_of(info, label, cell_role, mod_index):
    """One row's room from its plugin's side files: the cell's editor ID and form ID, the entry marker's ID and place,
    the floor tiles' count and the references' count."""
    import test_profile
    case = json.loads(Path(info["case_file"]).read_bytes())
    ids = {f["role"]: f for f in info["ids"]}
    cell = next((c for c in case["cells"] if c["role"] == cell_role), None)
    if cell is None or cell_role not in ids or ids[cell_role]["signature"] != "CELL":
        raise ValueError(f"{label}: the case has no room {cell_role}")
    editor_id = str(ids[cell_role].get("editor_id") or "")
    if not re.fullmatch(r"osp[a-z0-9]{1,12}", editor_id, re.I):
        raise ValueError(f"{label}: the room is not one of ours")
    entry = [r for r in cell["references"] if r["role"] == "entry" or r["role"].endswith("_entry")]
    if len(entry) != 1 or entry[0]["role"] not in ids:
        raise ValueError(f"{label}: the room lacks its entry marker")
    if [float(v) for v in entry[0]["position"]] != list(V3_ENTRY):
        raise ValueError(f"{label}: the entry marker is not at the design's entry point")
    tiles = [r for r in cell["references"] if re.match(r"(?:[a-z]_)?(?:floor|dip|curb)", r["role"])]
    if not test_profile.TEST_PLUGIN.fullmatch(info["file"]):
        raise ValueError(f"{label}: not a test plugin")
    return dict(label=label, file=info["file"], mod_index=mod_index, cell_role=cell_role, editor_id=editor_id,
                cell_id=tp_design._object_id(ids[cell_role]["object_id"]),
                entry_id=tp_design._object_id(ids[entry[0]["role"]]["object_id"]),
                tiles=len(tiles), references=len(cell["references"]))


def make_inputs_v3(plugin, mod_index, version=None):
    """The rows: the plugin given (the last row's pins: version 3 the cell check plugin's version 2, version 4 the
    split's seventh room) and the others beside it under build/, each checked against its pins and its side files;
    their load-order indexes from mod_index (the first row's) on."""
    import test_profile
    version = version or V3_VERSION
    table, visits = (V4_ROWS, V4_VISITS) if version == V4_VERSION else (V3_ROWS, V3_VISITS)
    if (plugin["file"], plugin["sha256"], plugin["case_sha256"]) != table[-1][1:4]:
        raise ValueError("part %s is given the last row's plugin (tools/tc_design.py)" %
                         (V4_PARTS[0] if version == V4_VERSION else V3_PARTS[0]))
    if type(mod_index) is not int or not 1 <= mod_index <= 0xFD - len(table) + 1:
        raise ValueError("the first test plugin's load-order index is 1..%d" % (0xFD - len(table) + 1))
    folder = Path(plugin["path"]).parent
    rows, rooms = [], {}
    for n, (label, file, sha, case_sha, writer, cell_role, parent) in enumerate(table):
        info = plugin if file == plugin["file"] else test_profile.load_test_plugin(folder/file, sha)
        if info["case_sha256"] != case_sha:
            raise ValueError(f"{label}: the case file is not the one the design pins")
        if info["scripts"]:
            raise ValueError(f"{label}: the bisection's plugins have no scripts")
        rows.append(dict(label=label, file=file, sha256=info["sha256"], bytes=info["bytes"], case_sha256=case_sha,
                         writer_commit=writer, mod_index=mod_index + n, parent=parent))
        rooms[label] = _room_of(info, label, cell_role, mod_index + n)
    return dict(design="tc", version=version, plugin=table[-1][1], mod_index=mod_index,
                last_index=mod_index + len(table) - 1, plugins=rows, rooms=rooms, visits=list(visits),
                extra_scripts=[], writer_commit=table[-1][4])


def visit_v3(b, n, label):
    r = b.inputs["rooms"][label]
    b.flush()
    b.text += [f"coc {r['editor_id']}"]
    b.wait(tp_design.WAIT_AFTER_LOAD)
    if n == 0:
        b.text += ["snapshot cell"]
    m = dict(visit=n, room=label)
    b.call("Player", [], question="stand", phase="first", **m)
    b.flush(tp_design.STAND_MS)
    b.call("Player", [], question="stand", phase="second", **m)
    b.flush()
    b.call("RefInfo", [r["file"], r["entry_id"]], question="entry", **m)
    b.call("Ask", ["player", r["file"], 0, "cell", r["cell_id"]], question="room", phase="before", **m)
    b.flush()
    b.call("Settle", [], question="settle", trace=0, **m)
    b.pending = 0
    b.wait(V3_WAIT_PER_TRACE)
    b.call("Ask", ["player", r["file"], 0, "cell", r["cell_id"]], question="room", phase="after", **m)
    b.flush()


def steps_v3(part, inputs, log):
    b = _Builder(dict(inputs, plugin=inputs["plugin"]), log)
    b.text += [probe_command("Open", b.log, "open")]
    b.wait(tp_design.WAIT_AFTER_OPEN)
    for n, label in enumerate(inputs["visits"]):
        visit_v3(b, n, label)
    b.call("Player", [], question="where_end", phase="end")
    b.flush(tp_design.WAIT_AT_END)
    b.text.append("qqq")
    st = parse_sequence("\n".join(b.text) + "\n")
    refused = safety_v3(st, inputs)
    if refused:
        raise ValueError("TP refused by the bisection's safety check: " + "; ".join(refused))
    return st, b.reads


V3_SAFE = ("open", "mark", "player", "refinfo", "settle", "ask")
ASK_ROOM = re.compile(r' "k[0-9]+" "player" "([a-z0-9_]+\.esp)" 0 "cell" ([0-9]+)$')


def safety_v3(step_list, inputs):
    """Every console command is the snapshot, the load of one of the six rooms, or a probe call on V3_SAFE: RefInfo
    on a row's entry marker, Ask only the player's room against a row's room."""
    out = []
    rooms = inputs["rooms"].values()
    cocs = {f"coc {r['editor_id']}".casefold() for r in rooms}
    entries = {f'"{r["file"]}" {r["entry_id"]}'.casefold() for r in rooms}
    cells = {(r["file"].casefold(), r["cell_id"]) for r in rooms}
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low == "ospsnap" or low in cocs:
                continue
            m = tp_design.PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command the bisection does not send: {c.split(' ')[0]}")
            elif m.group(1) not in V3_SAFE:
                out.append(f"step {n}: probe function {m.group(1)} is not on the bisection's list")
            elif m.group(1) == "refinfo" and not any(low.endswith(" " + e) for e in entries):
                out.append(f"step {n}: RefInfo on a reference other than a row's entry marker")
            elif m.group(1) == "ask":
                a = ASK_ROOM.search(low)
                if not a or (a.group(1), int(a.group(2))) not in cells:
                    out.append(f"step {n}: Ask other than the player's room against a row's room")
    return out


# ------------------------------------------------------------------------------------------- version 4 (tp-12)
# The split (docs/tp12-protocol.md), part S: which of the walk gym's 25 references that are neither floor nor entry
# lets the floor hold. Seven single-room plugins, each tp-11's failing B3 plus one group of the 25 (S1 to S6, every
# one of the 25 once) or a minimal room (S7: a 3 x 3 floor, the entry and one high flat tile); the walk gym loads
# first, at the index it had in tp-5, and is visited last as the control. Visits and reads as version 3.

V4_VERSION = 4
V4_PARTS = ("S",)
V4_PROTOCOL = "docs/tp12-protocol.md"
V4_PROTOCOL_SHA256 = "bcafab5b49c5aa00adc7d849b5698fc07687decd30f3194fd543c4fb2efb2892"
V4_WRITER_COMMIT = "57f25fb60cf3"   # the first 12 digits of the split generator's SHA-256 (not in a repository)
V4_ROWS = (V3_ROWS[0],) + tuple(
    (f"S{n}", f"osp_test_split{n}.esp", sha, case, V4_WRITER_COMMIT, "room" if n == 7 else "gym", None if n == 7 else "B3")
    for n, sha, case in (
        (1, "e7ed6042242ecaa2c58df5fe836272f95634becd1ffbaf8698c039b9a67187fd",
         "227f727f68e5a0c80a0f720720c9581b7daf430028fac8bb9b16ea436210bd6a"),
        (2, "1f9c87a6a002975e2bd5f325f305345a52997c57f65e93c7bc1d8befcdeed73a",
         "df1f56dab5e124e732745e2a302399ce91f0ea2346a7528ba73909c4e12bdebe"),
        (3, "a4be16b635d8452ece611f08fd0e676257f2c7738d2e2faa0e72f31815e75071",
         "1f713f0e5e5de2570640a6dd82d60b8e0166a4b60508bf932eeddf99f912bbe1"),
        (4, "940d79cfbc1cab8c2e9b855ee85a6d86ef93bddd52a4991a07b5808c5d90841b",
         "0127861a608b960df8870ecc948956da81ec0dd1f895fbc3ecbc5b80f69c5f71"),
        (5, "28e1ae31ee4472b0504a3fa648ad8d06940d2dcc8129b839d3353472fbedd0e7",
         "d7ec8a27e19f1f9646ad048e76d7ae3c0488d2965c453f71fd4544fb5d876321"),
        (6, "f6a78f7927070b46cd0d0efa48c1e11896eb3b1712d791b8368fe42b26846e75",
         "768841ef013c37d735e51f19e3584b8d6f14d944fd3321b7093b8e85664d7867"),
        (7, "4c383e8ad98a87c16838dd553e4da5a4464a2fe339fb276095e330a8c7b7cd62",
         "43eaf5d1afcaa729a389cd3f951bf1e6448916c6182ff54c31c61ff6dfcbe68c")))
V4_VISITS = ("S1", "S2", "S3", "S4", "S5", "S6", "S7", "P0")
V4_GROUPS = ("S1", "S2", "S3", "S4", "S5", "S6")     # the 25, one group each; S7 is the minimal room
# The readings by which of S1 to S6 hold (the builder's table, fixed before the run); any other set: `other`.
V4_READINGS = (("geometry_height", ("S2", "S3", "S4", "S5")), ("door", ("S5",)), ("turned", ("S3", "S4")),
               ("none_hold", ()))
V4_PREDICTION = dict(S1="fails", S2="holds", S3="holds", S4="holds", S5="holds", S6="fails", S7="holds")
# The plugins the harness may be given (--test-plugin) for this module's designs: each version's last row.
GIVEN_FILES = (PLUGIN_FILE, V4_ROWS[-1][1])
ALL_PARTS = PARTS + V3_PARTS + V4_PARTS


def v4_digest():
    text = json.dumps(dict(version=V4_VERSION, parts=V4_PARTS, rows=V4_ROWS, visits=V4_VISITS, groups=V4_GROUPS,
                           readings=V4_READINGS, prediction=V4_PREDICTION, entry=V3_ENTRY, hold=V3_HOLD,
                           fail=V3_FAIL, counted=V3_COUNTED_TILES, trace=TRACE_GAME_MS, wait=V3_WAIT_PER_TRACE,
                           scripts=[], check=[tp_design.STAND_MS, tp_design.POSITION_TOLERANCE,
                                              tp_design.WAIT_AFTER_LOAD]),
                      sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()
