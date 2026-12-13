# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP on the cell check plugin (docs/tp8-protocol.md): why the player does not rest in our cells. Four cells of one
plugin with the same solid floor and entry point, differing only in the cell's data flags and water height, each
entered in turn: the cell check in report mode (nothing gates), then two traces at the entry point of where the player
is, whether it swims, its cell and whether that cell is interior and attached, and which floor references have their
3D, at once and over 4 s of game time.

The probe's Settle and the four diagnostic reads (papyrus/test/osp_cc_*.psc, one script each, so that a native the
game lacks cannot stop the probe or another read from loading) are started in one batch and run side by side.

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


def protocol_of(part):
    return PROTOCOL, PROTOCOL_SHA256


def version_of(part):
    return VERSION


def digest_of(part):
    return design_digest()


def make_inputs(plugin, mod_index):
    """Per cell: its editor ID, flags and water height (reported), its form ID, its references (base, position), its
    entry point and its floor references' first object ID."""
    if plugin["sha256"] != PLUGIN_SHA256 or plugin["case_sha256"] != CASE_SHA256 or plugin["file"] != PLUGIN_FILE:
        raise ValueError("the cell check design is fixed for the plugin named in tools/tc_design.py")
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
        if role not in forms or not re.fullmatch(r"ospcc[a-z]", str(forms[role]["editor_id"] or ""), re.I):
            raise ValueError("a cell of the case is not one of ours")
        refs, roles = {}, []
        for r in c["references"]:
            refs[r["role"]] = dict(id=forms[r["role"]]["id"], base=load_order_id(r["base"]),
                                   position=[float(v) for v in r["position"]])
            roles.append(r["role"])
        entry = [r for r in roles if r.endswith("_entry")]
        floors = sorted((r for r in roles if "_floor_" in r), key=lambda r: refs[r]["id"])
        if len(entry) != 1 or len(floors) != FLOORS or [refs[r]["id"] for r in floors] != list(
                range(refs[floors[0]]["id"], refs[floors[0]]["id"] + FLOORS)):
            raise ValueError("a cell lacks its entry point or its nine floor references in a row")
        cells[role] = dict(editor_id=forms[role]["editor_id"], id=forms[role]["id"], flags=int(c["flags"]),
                           water_height=float(c["water_height"]), refs=refs, ref_roles=roles, entry_role=entry[0],
                           first_floor=refs[floors[0]]["id"], floor_tops=sorted({refs[r]["position"][2] for r in floors}))
    if tuple(sorted(cells)) != CELLS:
        raise ValueError("the case's cells are not the four the design names")
    return dict(design="tc", plugin=PLUGIN_FILE, mod_index=mod_index, forms=forms, cells=cells,
                load_order_base=mod_index << 24, visits=list(VISITS))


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
        for script, function, kind in READS:
            args = [b.plugin, c["first_floor"], FLOORS] if kind == "where" else []
            b.read(script, function, args, question=kind, trace=t, **m)
        b.pending = 0
        b.wait(WAIT_PER_TRACE)


def steps(part, inputs, log):
    if part not in PARTS or inputs.get("design") != "tc":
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
    ours = {(s.casefold(), f.casefold()) for s, f, _ in READS}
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
            elif m.group(2) in ("formkind", "refinfo", "where") and f'"{PLUGIN_FILE}"' not in low:
                out.append(f"step {n}: a call on a plugin other than ours")
    return out


def describe(inputs):
    st, reads = steps("C", inputs, "osp_" + "0" * 32)
    batches = sum(1 for s in st if "commands" in s)
    wait = tp_design.wait_seconds(st)
    return {"C": dict(reads=len(reads), visits=len(inputs["visits"]), batches=batches,
                      wait_minutes=math.ceil(wait / 60),
                      expected_minutes=math.ceil((wait + tp_design.BATCH_OVERHEAD_S * batches) / 60))}
