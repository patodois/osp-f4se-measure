# SPDX-License-Identifier: MIT OR Apache-2.0
"""EX1 (docs/ex1.md): the design's steps and safety, the harness's plan and pins, CHAIN with a read-only part in
front, and the analysis of synthetic probe logs (no game data: every record and height here is made up)."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import experiment_core as core
import ex1_design as D
import analyze_ex1 as A
import launch_share
import run_experiment as harness

LOG = "osp_" + "a" * 32


def heights(seed=7):
    """35 x 35 heights (the cell's vertices and a ring) from made-up bytes, accumulated by rows in units of 8."""
    rng = random.Random(seed)
    b = [[rng.randint(-6, 6) for _ in range(35)] for _ in range(35)]
    h, col = [[0.0] * 35 for _ in range(35)], 100.0
    for r in range(35):
        col += b[r][0]; acc = col; h[r][0] = acc * 8
        for c in range(1, 35):
            acc += b[r][c]; h[r][c] = acc * 8
    return h


def land_cell(role, gx, gy, cell, seed):
    return dict(role=role, coc=f"Cell{role}", cell=cell, grid=[gx, gy], heights=heights(seed))


def land_points(cells):
    pts = []
    for c in cells:
        gx, gy = c["grid"]
        X0, Y0 = 4096 * gx, 4096 * gy
        v = q = 0
        for r in range(2, 31, 3):
            for k in range(2, 31, 3):
                x, y = X0 + 128 * k, Y0 + 128 * r
                if v < 6:
                    pts.append(dict(kind="vertex", x=float(x), y=float(y))); v += 1
                cc = D.land_candidates(c, x + 64, y + 64)
                if q < 6 and abs(cc["swne"] - cc["nwse"]) >= D.Z_SEP:
                    pts.append(dict(kind="quad", x=float(x + 64), y=float(y + 64))); q += 1
        for inside, cid in ((1, c["cell"]), (0, c["cell"] + 1)):
            pts.append(dict(kind="border", x=float(X0 + (8 if inside else -8)), y=float(Y0 + 1024), z=5000.0,
                            expect_cell=cid, inside=inside))
        for n, p in enumerate(pts):
            p.setdefault("cell", c["role"]); p.setdefault("role", f"{c['role']}p{n:02d}")
    return pts


def am2_input():
    """AM2's shape (docs/am2.md) in synthetic records: a DLC and the first master."""
    dlc = "DLCworkshop01.esm"
    def lst(i, entries, plugin="Fallout4.esm", **more):
        out = dict(id=0x4000 + i, plugin=plugin, lvld=0, lvlm=0, lvlf=3, lvlg=None, llkc=0, lvsg=[], onam=0, entries=entries)
        out.update(more); return out
    def e(item=None, count=1, b10=0, lst_=None):
        out = dict(level=1, count=count, b10=b10); out.update(dict(item=item) if item else dict(list=lst_)); return out
    def actor(i, plugin="Fallout4.esm"):
        return dict(id=0x9000 + i, plugin=plugin, level=1, aggression=0, enemy_to_player=False, script=False, template_flags=0)
    items = dict(wt=dict(id=0x8011, plugin=dlc, type="WEAP", lnam="lone", templated=True),
                 wu=dict(id=0x8012, plugin=dlc, type="WEAP", lnam="lone", templated=False),
                 w3=dict(id=0x8013, type="WEAP", lnam="l59", templated=False),
                 w4=dict(id=0x8014, type="WEAP", lnam="l59", templated=False),
                 wl=dict(id=0x8015, type="WEAP", lnam="l37", templated=True),
                 ad=dict(id=0x8021, plugin=dlc, type="AMMO"), a1=dict(id=0x8022, type="AMMO"), a2=dict(id=0x8023, type="AMMO"),
                 m1=dict(id=0x8031, type="MISC"), m2=dict(id=0x8032, type="MISC"), m3=dict(id=0x8033, type="MISC"),
                 m4=dict(id=0x8034, type="MISC"))
    lists = dict(lone=lst(1, [e("ad")], plugin=dlc, lvlf=4), l59=lst(2, [e("a1", c) for c in (5, 6, 7, 8, 9)]),
                 l37=lst(3, [e("a2", c) for c in (3, 4, 5, 6, 7)]), lw3=lst(4, [e("wl")]), lw0=lst(5, [e("wl")], lvlf=0),
                 pick=lst(6, [e("m2"), e("m3"), e("m4")]),
                 lf=lst(7, [e("m1", b10=50), e(lst_="pick", count=3)], lvlf=4, lvlm=2),
                 ls=lst(8, [e("m1", b10=50), e("m2", b10=50), e("m3", b10=50), e("m1")], lvlf=4, lvlm=2),
                 lsh=lst(9, [e("m2", b10=50), e(lst_="pick", b10=30), e("m1"), e("m4")], lvlf=4, lvlm=2))
    d = lambda role, w, g, **k: dict(role=role, kind="direct", weapon=w, group=g, part="A", **k)
    cases = [d("direct_tu", "wt", "templated_use_all"), d("direct_uu", "wu", "untemplated_use_all", expect="k=0"),
             d("direct_u3", "w3", "untemplated_flags3"), d("direct_u4", "w4", "untemplated_flags3"),
             dict(role="listed_f0_1", kind="listed", weapon="wl", list="lw0", group="list_count", part="A", expect="k=2"),
             dict(role="listed_f0_2", kind="listed", weapon="wl", list="lw0", count=2, group="list_count", part="A", expect="k=4"),
             dict(role="listed_f3_2", kind="listed", weapon="wl", list="lw3", count=2, group="list_count", part="A", expect="k=4")]
    cases += [dict(role=f"own_{n}", kind="start_actor", weapon=w, actor=f"act{n}", group="actor_own", part="A")
              for n, w in ((1, "w3"), (2, "wl"), (3, "w4"))]
    lv = [dict(role=f"lvlm_{n}", list=l, part="B", scope=l == "ls") for n, l in enumerate(["lf", "ls", "lsh"] * 3)]
    return dict(plugins={"Fallout4.esm": 0, dlc: 1}, holders={"Fallout4.esm": 0x8001, dlc: 0x8002}, items=items,
                lists=lists, actors={f"act{n}": actor(n, dlc if n == 2 else "Fallout4.esm") for n in (1, 2, 3)},
                ammo_cases=cases, lvlm_cases=lv)


def make_inputs():
    cells = [land_cell("t1", -3, 2, 0x100, 1), land_cell("t2", 4, -1, 0x200, 2), land_cell("t3", 0, 5, 0x300, 3)]
    pts = []
    for c in cells:
        pts += [p for p in land_points([c])]
    for n, p in enumerate(pts):
        p["role"] = f"p{n:03d}"
    _inputs = dict(
        plugins={"Fallout4.esm": 0}, plugin="Fallout4.esm", health="Health", health_av=0x700,
        aqr=[dict(role=f"a{n:02d}", quest=0x5000 + n // 2, alias=n % 7, rule=r, predict=0 if n in (9, 14) else 0x6000 + n)
             for n, r in enumerate([1] * 7 + [2] + [3] * 4 + [4] * 4)],
        b3r=dict(
            flag_refs=[dict(role=f"f{n:02d}", ref=0x1000 + n, flag=int(n < 8), pos=[n * 10.0, 5.0, -2.5]) for n in range(16)],
            xesp=[dict(role=f"x{n:02d}", ref=0x2000 + n, parent=0x3000 + n, parent_flag=pf, opposite=op, own_flag=0,
                       xesp_flags=op, pos=[1.0, 2.0, 3.0], parent_pos=[4.0, 5.0, 6.0])
                  for n, (pf, op) in enumerate([(1, 0)] * 6 + [(0, 1)] * 6 + [(1, 1)] * 4 + [(0, 0)] * 4)],
            globals=[dict(role=f"g{n:02d}", id=0x4000 + n, fltv=float(n) / 2, constant=int(n < 8)) for n in range(24)]),
        b2r=dict(
            player=dict(ref=0x14, base=0x7, level=1, outfit=[dict(id=0x5001, weight=1.0)]),
            containers=[dict(role=f"c{n}", ref=0x6000 + n, base=0x6100 + n, absent=0x6900,
                             fixed=[dict(id=0x6200 + n, count=2, weight=0.5), dict(id=0x6300, count=1, weight=1.0)])
                        for n in range(6)],
            actors=[dict(role=f"a{n}", ref=0x7000 + n, base=0x7100 + n, level=6, acbs_flags=0, sex=n % 2,
                         attrs=[dict(av=0x2c2 + k, attribute=1, race=0.0, base=0.0) for k in range(7)]
                         + [dict(av=0x2d4 + k, attribute=0, race=40.0, base=100.0 + k) for k in range(4)],
                         outfit=[dict(id=0x7200 + n, weight=3.0)], cnto=[dict(id=0x7300, count=1)],
                         kw_race=0x7400, kw_base=0x7401, kw_neither=0x7402) for n in range(6)],
            weights={str(0x5001): 1.0, str(0x6200): 0.5, str(0x6300): 1.0}),
        b6s=dict(coc="CellLeveled", cell=0x8000, actors=[
            dict(role=f"s{n:02d}", ref=0x8100 + n, base=0x8200, list=0x8300,
                 entries=[dict(level=1, id=0x8400, npc_level=2, pc_mult=0), dict(level=9, id=0x8401, npc_level=9, pc_mult=0)],
                 chance=[dict(id=0x8500, lvld=50, leaves=[0x8600]), dict(id=0x8501, lvld=50, leaves=[0x8601])])
            for n in range(8)]),
        b1t=dict(cells=cells, points=pts),
        b2x=[dict(role=f"x{n}", ref=0x9000 + n, base=0x9100 + n, level=6 if n < 6 else 1 + n, acbs_flags=0x10 if n < 6 else 0,
                  values=[dict(av=0x2c2 + k, listed=float((n + k) % 3), attribute=1) for k in range(7)]
                  + [dict(av=0x2d4, listed=100.0 + 20 * n, attribute=0), dict(av=0x2d5, listed=50.0, attribute=0)])
             for n in range(8)],
        apr=[dict(role=f"p{n:02d}", ref=0xA000 + n, base=0xA100, interior=1, pos=[10.0 * n, -4.0, 2.5]) for n in range(14)],
        aqc=[dict(role=f"q{n:02d}", quest=0xB000 + n, alias=n % 3, almi=0,
                  predict=[] if n == 9 else [0xB100 + 4 * n + k for k in range(1 + n % 3)]) for n in range(10)],
        b6m=dict(coc="CellLeveledTwo", cell=0xC000, actors=[
            dict(role=f"m{n:02d}", ref=0xC100 + n, base=0xC200, list=0xC300,
                 entries=[dict(level=1, id=0xC400, npc_level=2, pc_mult=0)],
                 chance=[dict(id=0xC500, lvld=25, leaves=[0xC600, 0xC601], certain=1)]) for n in range(10)]),
        b4c=dict(scratch=dict(edid="gScratch", id=0xD000), sentinel=-7, rows=(
            [dict(fn=56, quest=0xD100 + n) for n in range(8)] + [dict(fn=56, quest=0xD100, prefix=1)]
            + [dict(fn=58, quest=0xD100 + n) for n in range(8)] + [dict(fn=59, quest=0xD100 + n, stage=10 * n) for n in range(8)]
            + [dict(fn=47, item=0xD200 + n) for n in range(6)] + [dict(fn=72, base=0x7 if n == 0 else 0xD300 + n) for n in range(4)]
            + [dict(fn=14, av=0x2C2 + n, av_edid=f"Value{n}") for n in range(9)])),
        mlt=dict(world_xlcn=0xE300, stops=[
            dict(role=f"t{n:02d}", ref=0xE000 + n, cell=0xE100 + n, xlcn=0xE200 + n if n % 2 == 0 else None,
                 interior=n < 8, pos=[100.0 * n, 50.0, 10.0]) for n in range(16)]),
        qsr=[dict(role=f"q{n:02d}", quest=0xF000 + n, flagged=n < 40) for n in range(56)],
        am2=am2_input(),
        efs=dict(rows=[dict(role=f"e{n:02d}", ref="player", mgef=0xFA80 + n, expect=n % 2, at="save") for n in range(3)]
                 + [dict(role=f"e{n:02d}", ref=0xFA10 + n // 2, mgef=0xFA80 + n, expect=n % 2, at="cell",
                         cell=0xFA00 + n // 6, coc=f"CellEf{n // 6}") for n in range(3, 20)]),
        lvl=dict(holder=0xF900, level=20, draws=60, level_cases=["levels", "all_levels"],
                 items={f"j{n}": dict(id=0xF910 + n) for n in range(6)},
                 lists={"l0": dict(id=0xF920, lvlf=0, lvld=0, lvlm=0, entries=[dict(level=1, count=1, b10=0, item="j0")]),
                        "l1": dict(id=0xF921, lvlf=0, lvld=0, lvlm=0,
                                   entries=[dict(level=1, count=1, b10=0, item=f"j{n}") for n in (1, 2, 3)]),
                        "l2": dict(id=0xF922, lvlf=2, lvld=0, lvlm=0,
                                   entries=[dict(level=1, count=1, b10=0, item=f"j{n}") for n in (1, 2)]),
                        "l3": dict(id=0xF923, lvlf=4, lvld=0, lvlm=0,
                                   entries=[dict(level=1, count=2, b10=0, item="j4"), dict(level=1, count=1, b10=0, list="l0")]),
                        "l4": dict(id=0xF924, lvlf=0, lvld=0, lvlm=0,
                                   entries=[dict(level=v, count=1, b10=0, item=f"j{k}") for k, v in ((1, 1), (2, 1), (5, 10))]),
                        "l5": dict(id=0xF925, lvlf=1, lvld=0, lvlm=0,
                                   entries=[dict(level=v, count=1, b10=0, item=f"j{k}") for k, v in ((1, 1), (5, 10))])},
                 cases=[dict(role="single", list="l0", count=1), dict(role="choice", list="l1", count=1),
                        dict(role="rounds", list="l2", count=3), dict(role="use_all", list="l3", count=1),
                        dict(role="levels", list="l4", count=1), dict(role="all_levels", list="l5", count=1)]),
        inv=dict(natives=dict(holder=0xF800, misc=0xF801, armour_a=0xF802, armour_b=0xF803, armour_unheld=0xF804,
                              weapon_a=0xF805, weapon_b=0xF806),
                 weights=[dict(role=f"w{n}", item=0xF810 + n, kind=("MISC", "ARMO", "ALCH")[n % 3], weight=0.5 * (n + 1),
                               count=n + 1) for n in range(6)]),
        sas=dict(coc="CellSa", coc_cell=0xF700, coc_square=[3, 5],
                 actors=[dict(role=f"d{n}", ref=0xF710 + n, dead_flag=False) for n in range(44)]
                 + [dict(role=f"f{n}", ref=0xF760 + n, dead_flag=True) for n in range(3)],
                 persistent=[dict(role=f"p{n}", ref=0xF780 + n, square=[3 + n % 5 - 2, 5 + n // 5 % 5 - 2],
                                  disabled=False, kind="in") for n in range(22)]
                 + [dict(role="pd", ref=0xF7A0, square=[4, 6], disabled=True, kind="in")]
                 + [dict(role=f"r{n}", ref=0xF7B0 + n, square=[3 + 3 + n % 2, 5], disabled=False, kind="ring") for n in range(4)]),
        grd=dict(grid_n=2, row=[0, 2],
                 start=dict(coc="CellGa", coc_cell=0xF600, coc_square=[-6, -4], hops=[
                     dict(square=[gx, gy], cell=0xF610 + k, x=4096.0 * gx + 2048, y=4096.0 * gy + 2048, z=700.0)
                     for k, (gx, gy) in enumerate(((-3, -2), (0, 0), (2, 1)))]),
                 start_reverse=dict(coc="CellGb", coc_cell=0xF601, coc_square=[13, -3], hops=[
                     dict(square=[gx, gy], cell=0xF620 + k, x=4096.0 * gx + 2048, y=4096.0 * gy + 2048, z=700.0)
                     for k, (gx, gy) in enumerate(((10, -1), (8, 1)))]),
                 stops=[dict(role=f"s{k:02d}", leg="out" if k < 9 else "back", square=[gx, 2], cell=0xF100 + gx,
                             x=4096.0 * gx + 2048, y=4096.0 * 2 + 2048, z=600.0)
                        for k, gx in enumerate(list(range(3, 12)) + [10, 9, 8, 7])],
                 targets=[dict(role=f"g{gx:02d}", kind="row", ref=0xF200 + gx, square=[gx, 2],
                               pos=[4096.0 * gx + 100, 4096.0 * 2 + 100, 5.0]) for gx in range(1, 14)]
                 + [dict(role=f"o{n}", kind="off_row", ref=0xF300 + n, square=[gx, gy],
                         pos=[4096.0 * gx + 100, 4096.0 * gy + 100, 5.0])
                    for n, (gx, gy) in enumerate(((5, 4), (9, 4), (7, 5), (6, 0)))],
                 persistent=[dict(role=f"p{gx:02d}", ref=0xF400 + gx, square=[gx, 3], disabled=gx == 6,
                                  pos=[4096.0 * gx + 300, 4096.0 * 3 + 300, 5.0]) for gx in range(2, 14)]))
    for n, r in enumerate(_inputs["b4c"]["rows"]):
        r["role"] = f"c{n:02d}"
    return _inputs


INPUTS = make_inputs()


class DesignTests(unittest.TestCase):
    def test_every_command_fits_the_closed_list_and_tags_are_unique(self):
        for part in D.PARTS:
            st, reads = D.steps(part, INPUTS, LOG)
            for s in st:
                for c in s.get("commands", []):
                    core.validate_command(c)
            self.assertEqual(len({r["tag"] for r in reads}), len(reads))
            self.assertEqual(D.safety(st, INPUTS), [])
            moves = D.moves(st)
            self.assertEqual(moves, part not in D.READ_ONLY_PARTS, part)
            self.assertEqual(launch_share.read_only(st) == [], part in D.READ_ONLY_PARTS, part)

    def test_disable_and_enable_are_closed(self):
        core.validate_command("0012abcd.disable"); core.validate_command("0012abcd.enable")
        for bad in ("player.disable", "0012abcd.disable 1", "disable", "12abcd.enable", "0012abcd.markfordelete"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_command(bad)
        st, _ = D.steps("XGC", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertEqual(sum(c.endswith(".disable") for c in cmds), len({x["parent"] for x in INPUTS["b3r"]["xesp"]}))
        bad = [dict(commands=["00009999.disable"])]
        self.assertTrue(D.safety(bad, INPUTS))
        bad = [dict(commands=['cgf "osp_probe.SetGlobal" "osp_' + "0" * 32 + '" "k1" "Fallout4.esm" 1234567 8'])]
        self.assertTrue(D.safety(bad, INPUTS))

    def test_land_candidates(self):
        c = INPUTS["b1t"]["cells"][0]
        gx, gy = c["grid"]
        x, y = 4096 * gx + 128 * 5, 4096 * gy + 128 * 7
        v = D.land_candidates(c, x, y)
        self.assertAlmostEqual(v["swne"], v["nwse"])
        self.assertAlmostEqual(v["swne"], D.height(c["heights"], 7, 5))
        self.assertAlmostEqual(v["units4"][0], v["swne"] / 2)
        self.assertAlmostEqual(v["north"][0], D.height(c["heights"], 25, 5))
        self.assertAlmostEqual(v["east"][0], D.height(c["heights"], 7, 27))
        # the first row reads the same under both alternative accumulations; the first column under colfirst differs
        x0 = 4096 * gx + 128 * 9
        w = D.land_candidates(c, x0, 4096 * gy)
        self.assertAlmostEqual(w["colfirst"][0], w["swne"])
        self.assertAlmostEqual(w["stream"][0], w["swne"])
        # a quad's centre lies on both diagonals' shared edge only when the twist is zero
        q = D.land_candidates(c, x + 64, y + 64)
        h = lambda r, k: D.height(c["heights"], r, k)
        self.assertAlmostEqual(q["swne"], (h(7, 5) + h(8, 6)) / 2)
        self.assertAlmostEqual(q["nwse"], (h(8, 5) + h(7, 6)) / 2)
        # design 2: the start is LIFT above the engine's higher split, not above every candidate
        self.assertAlmostEqual(D.lift_height(c, x + 64, y + 64), max(q["swne"], q["nwse"]) + D.LIFT)
        self.assertLessEqual(D.LIFT, 128.0)

    def test_health_is_restored_before_each_point_and_read_after_it(self):
        steps, reads = D.steps("B1T", INPUTS, LOG)
        cmds = [c for s in steps for c in s.get("commands", [])]
        lands = [r for r in reads if r["question"] == "land"]
        health = [r for r in reads if r["question"] == "health"]
        self.assertEqual(len(health), len(lands) + len(INPUTS["b1t"]["cells"]))
        self.assertEqual(sum(1 for c in cmds if c == "player.restoreav Health 1000000"), len(lands) + 1)
        for k, c in enumerate(cmds):
            if c.startswith("player.setpos z") and cmds[k - 1].startswith("player.restoreav"):
                self.assertTrue(cmds[k + 1].startswith("player.setpos x"))
        tags = [r["tag"] for r in reads]
        for r in lands:
            self.assertEqual(reads[tags.index(r["tag"]) + 1]["question"], "health")
        b6 = [r for r in D.steps("B6S", INPUTS, LOG)[1] if r["question"] == "health"]
        self.assertEqual(len(b6), len(INPUTS["b6s"]["actors"]) + 1)
        self.assertEqual(D.safety(steps, INPUTS), [])

    def test_refusals(self):
        bad = json.loads(json.dumps(INPUTS))
        bad["b3r"]["xesp"] = [x for x in bad["b3r"]["xesp"] if x["parent_flag"] ^ x["opposite"] == x["own_flag"]]
        with self.assertRaisesRegex(ValueError, "tell the chain"):
            D.steps("B3R", bad, LOG)
        bad = json.loads(json.dumps(INPUTS))
        bad["b2r"]["actors"][0]["acbs_flags"] = 0x80
        with self.assertRaisesRegex(ValueError, "bit 7"):
            D.steps("B2R", bad, LOG)
        bad = json.loads(json.dumps(INPUTS))
        bad["b2r"]["containers"][0]["absent"] = bad["b2r"]["containers"][0]["fixed"][0]["id"]
        with self.assertRaisesRegex(ValueError, "absent item"):
            D.steps("B2R", bad, LOG)
        bad = json.loads(json.dumps(INPUTS))
        bad["b1t"]["points"][0]["x"] += 9000
        with self.assertRaisesRegex(ValueError, "outside its cell"):
            D.steps("B1T", bad, LOG)
        with self.assertRaisesRegex(ValueError, "part"):
            D.steps("B7", INPUTS, LOG)

    def test_safety_refuses_other_commands(self):
        st, _ = D.steps("B6S", INPUTS, LOG)
        st = json.loads(json.dumps(st))
        st[1].setdefault("commands", []).extend(["coc SomewhereElse", "player.additem f 1",
                                                 f'cgf "osp_probe.Kill" "{LOG}" "k1" 1', "player.setpos x abc"])
        why = " ".join(D.safety(st, INPUTS))
        self.assertIn("cell load the input does not list", why)
        self.assertIn("not allowed", why)

    def test_reverse_order_reads_the_same_points(self):
        _, t = D.steps("B1T", INPUTS, LOG)
        _, u = D.steps("B1U", INPUTS, LOG)
        roles = lambda rs: sorted(r["role"] for r in rs if r.get("question") == "land")
        self.assertEqual(roles(t), roles(u))
        self.assertNotEqual([r.get("role") for r in t], [r.get("role") for r in u])

    def test_describe(self):
        d = D.describe(INPUTS)
        self.assertEqual(set(d), set(D.PARTS))
        self.assertTrue(all(v["reads"] > 0 for v in d.values()))

    def test_design_8_gates_every_load(self):
        """After every cell load or move of the player: the platform's wait, then the plugin's snapshot (the harness
        confirms it with its retries), then the probe calls; parts without a load are unchanged."""
        for platform, wait in (("macos", 60000), ("linux", 60000), ("windows", 120000)):
            for part in ("B6M", "B6S", "MLT", "MLR", "B2L", "B1T"):
                st, _ = D.steps(part, INPUTS, LOG, platform)
                loads = [k for k, x in enumerate(st) if any(c.startswith(("coc ", "player.moveto ")) for c in x.get("commands", []))]
                self.assertTrue(loads, part)
                for n, k in enumerate(loads, 1):
                    j = k + 1
                    while "wait_ms" in st[j]:
                        j += 1
                    self.assertEqual(sum(x["wait_ms"] for x in st[k + 1:j]), wait, (platform, part))
                    self.assertEqual((st[j]["commands"], st[j]["tag"]), (["ospsnap"], f"load-{n}"), (platform, part))
                    self.assertTrue(all(c.startswith("cgf") for c in st[j + 1]["commands"]), (platform, part))
        self.assertEqual(D.steps("B3R", INPUTS, LOG, "linux"), D.steps("B3R", INPUTS, LOG, "macos"))
        with self.assertRaises(ValueError):
            D.steps("B6M", INPUTS, LOG, "other")
        mac, lin = D.describe(INPUTS), D.describe(INPUTS, "linux")
        st, _ = D.steps("MLT", INPUTS, LOG, "linux")
        batches = sum(1 for x in st if "commands" in x)
        self.assertEqual(lin["MLT"]["batches"], batches)
        self.assertEqual(lin["MLT"]["expected_seconds"], round(D.wait_seconds(st) + 8.0 * batches + 300))
        self.assertGreater(lin["MLT"]["expected_seconds"], mac["MLT"]["expected_seconds"])


class PlanTests(unittest.TestCase):
    def plan(self, part, inputs_sha=None, protocol_sha=None):
        raw = json.dumps(INPUTS).encode()
        protocols = {k: (p, protocol_sha or hashlib.sha256((harness.ROOT / p).read_bytes()).hexdigest())
                     for k, (p, _) in D.PROTOCOLS.items()}
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            prepared = tmp / "prepared"; prepared.mkdir()
            (prepared / "ex1.json").write_bytes(raw)
            pex = tmp / "osp_probe.pex"; pex.write_bytes(b"pex")
            saves = tmp / "Saves"; saves.mkdir(); (saves / "a.fos").write_bytes(b"s")
            args = mock.Mock(experiment="ex1", prepared=prepared, ex1_part=part, probe=pex, documents=tmp,
                             output=tmp / "out", settings_list=None, game_dir=None, saves_dir=None, highball=tmp)
            profile = dict(platform="windows", loader=str(pex), game=str(pex))
            with mock.patch.object(harness, "WINDOWS", True), mock.patch.object(harness, "LINUX", False), \
                 mock.patch.object(harness, "load_windows_profile", return_value=profile), \
                 mock.patch.object(harness, "load_launch_profile", return_value=profile), \
                 mock.patch.object(harness, "saves_directory", return_value=saves), \
                 mock.patch.object(D, "INPUTS_SHA256", inputs_sha or hashlib.sha256(raw).hexdigest()), \
                 mock.patch.object(D, "PROTOCOLS", protocols):
                return harness.prepare_plan(args)

    def test_the_plan_records_the_platform_load_wait(self):
        e = self.plan("B6M")["experiment"]
        self.assertEqual((e["load_platform"], e["load_wait_ms"]), ("windows", 120000))
        st, _ = D.steps("B6M", INPUTS, LOG, "linux")
        self.assertIn(dict(wait_ms=60000), st)

    def test_plan(self):
        for part in D.PARTS:
            e = self.plan(part)["experiment"]
            self.assertEqual((e["name"], e["part"], e["design_sha256"]), ("ex1", part, D.design_digest()))
        self.assertIn("ex1", harness.PROBE_EXPERIMENTS)
        self.assertIn("ex1", launch_share.CHAINABLE)

    def test_pins(self):
        with self.assertRaisesRegex(ValueError, "input fixed"):
            self.plan("B2R", inputs_sha="1" * 64)
        with self.assertRaisesRegex(ValueError, "protocol fixed"):
            self.plan("B2R", protocol_sha="1" * 64)

    def test_the_pinned_protocols_are_the_files(self):
        for path, digest in D.PROTOCOLS.values():
            text = (harness.ROOT / path).read_bytes()
            self.assertEqual(hashlib.sha256(text).hexdigest(), digest, path)
            self.assertIn(D.INPUTS_SHA256, text.decode(), path)
            self.assertIn(D.design_digest(), text.decode(), path)

    def test_chain_takes_a_read_only_part_first_only(self):
        reads, moves = self.plan("B2R"), self.plan("B6S")
        for p in (reads, moves):
            p.update(save="s", documents="d", saves_directory="v", game_directory="g", plugin_build_sha256="1",
                     plugin_installed_sha256="1", profile=dict(platform="windows"))
        self.assertEqual(launch_share.check_chain([reads, moves])["parts"], ["EX1 part B2R", "EX1 part B6S"])
        with self.assertRaisesRegex(ValueError, "not a read"):
            launch_share.check_chain([moves, reads])

    def test_the_command_line_takes_every_part(self):
        for part in D.PARTS:  # stops later for the missing probe, never at the part's name
            err = io.StringIO()
            with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
                harness.main(["EX1", "--ex1-part", part, "--dry-run"])
            self.assertNotIn("invalid choice", err.getvalue(), part)
        err = io.StringIO()
        with contextlib.redirect_stderr(err), self.assertRaises(SystemExit):
            harness.main(["EX1", "--ex1-part", "B9Z", "--dry-run"])
        self.assertIn("invalid choice", err.getvalue())

    def test_cli_refusals(self):
        with self.assertRaises(SystemExit):
            harness.main(["AV1", "--ex1-part", "B6S", "--dry-run"])
        with self.assertRaises(SystemExit):
            harness.main(["EX1", "--dry-run"])  # no --probe


def write_run(folder, part, lines, inputs=INPUTS):
    steps, reads = D.steps(part, inputs, LOG)
    plan = dict(name="ex1", steps=steps, experiment=dict(name="ex1", part=part, design_version=D.VERSION,
                design_sha256=D.design_digest(), inputs=inputs, inputs_sha256="2" * 64, reads=reads,
                protocols_sha256={k: "3" * 64 for k in D.PROTOCOLS}, probe=dict(log=LOG, pex_sha256="0" * 64)))
    (folder / "plan.json").write_text(json.dumps(plan))
    (folder / "probe.log").write_text("\n".join(f"[12/13/2026 - 03:00:00PM] osp {l}" for l in lines) + "\n")
    return reads


def lid(x):
    return x  # the first master's load-order index is 0


def b3_lines(reads, own=False, glob_off=()):
    out, parents = [], {}
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "flag":
            out.append(f"{t} ref {r['expect_ref']} 1 2 {r['flag']} 0 {r['pos'][0]} {r['pos'][1]} {r['pos'][2]}")
        elif q == "parent":
            parents[r["role"]] = r["flag"]
            out.append(f"{t} ref {r['expect_ref']} 1 2 {r['flag']} 0 4.0 5.0 6.0")
        elif q == "child":
            d = r["own_flag"] if own else parents[r["role"]] ^ r["opposite"]
            out.append(f"{t} ref {r['expect_ref']} 1 2 {d} 0 1.0 2.0 3.0")
        elif q == "global":
            out.append(f"{t} global {r['fltv'] + (5 if r['role'] in glob_off else 0)}")
        elif q == "where":
            out.append(f"{t} player 1 2 3 0 0 0 1")
    return out


def b2_lines(reads, plus=4):
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "player_ref":
            out.append(f"{t} ref 20 {r['expect_base']} 1 0 1 0 0 0")
        elif q in ("player_level", "actor_level"):
            out.append(f"{t} level {r['expect_level']}")
        elif q == "av":
            got = r["listed"] + (plus if r["attribute"] else 0)
            out.append(f"{t} values {got} {got} 1")
        elif q in ("container_entry", "container_absent", "actor_entry"):
            out.append(f"{t} holds {r['count']} -1")
        elif q in ("actor_outfit", "player_outfit"):
            out.append(f"{t} holds 1 1")
        elif q == "player_inventory":
            out.append(f"{t} inventory 1 1.0 5 1 {0x5001} 1 1")
        elif q == "container_inventory":
            out.append(f"{t} inventory 0 2.0 7 2 {0x6200} 2 {0x6300} 1")
        elif q == "keyword":
            out.append(f"{t} ask 99 {r['expect']} {r['expect']}")
        elif q == "actor_sex":
            out.append(f"{t} ask 99 0")
    return out


def model_base(r, by_role, flag_plus=4, ap_extra=60, health_step=0):
    """The fake game's base of a Values read under protocol B2X's hypotheses."""
    if r["attribute"]:
        return r["listed"] + flag_plus if r["flag"] else max(r["listed"], 1.0)
    if r["av"] == D.ACTION_POINTS:
        return r["listed"] + ap_extra + 10 * model_base(by_role[r["role"]][D.AGILITY], by_role, flag_plus)
    if r["av"] == D.HEALTH_AV and r["flag"]:
        return r["listed"] + 50 + health_step * int(r["role"][1:] or 0)
    return r["listed"]


def b2x_lines(reads, **kw):
    by_role = {}
    for r in reads:
        if r.get("question") in ("x_av", "l_av"):
            by_role.setdefault(r["role"], {})[r["av"]] = r
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q in ("x_ref", "l_ref"):
            out.append(f"{t} ref {r['expect_ref']} 1 2 0 1 0 0 0")
        elif q in ("x_level", "l_level"):
            out.append(f"{t} level {r['expect_level']}")
        elif q in ("x_av", "l_av"):
            b = model_base(r, by_role, **kw)
            out.append(f"{t} values {b} {b} 1")
        elif q == "l_outfit":
            out.append(f"{t} holds 1 1")
        elif q == "l_inventory":
            out.append(f"{t} inventory 1 2.0 5 1 {0x5001} 2 1")
        elif q == "health":
            out.append(f"{t} values 500 500 1")
    return out


def b1_lines(reads, inputs, diagonal="swne", lost=()):
    cells = {c["role"]: c for c in inputs["b1t"]["cells"]}
    pts = {p["role"]: p for p in inputs["b1t"]["points"]}
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "land":
            p = pts[r["role"]]
            z = 9999.0 if p["kind"] == "border" else D.land_candidates(cells[p["cell"]], p["x"], p["y"])[diagonal]
            if r["role"] in lost:
                z += 300
            out.append(f"{t} player {r['x']} {r['y']} {z} 0 0 0 1")
        elif q == "border":
            out.append(f"{t} ask 20 1 {r['expect_cell']}")
        elif q == "health":
            out.append(f"{t} values 4990.5 5000.0 0.9981" if r.get("at") in lost else f"{t} values 5000.0 5000.0 1.0")
    return out


def b6_lines(reads, inputs, level=2, present=(True, False)):
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "cell":
            out.append(f"{t} ask 20 1 {r['expect_cell']}")
        elif q == "s_ref":
            out.append(f"{t} ref {r['expect_ref']} 1 2 0 1 0 0 0")
        elif q == "s_level":
            out.append(f"{t} level {level}")
        elif q == "s_sex":
            out.append(f"{t} ask 99 0")
        elif q == "s_inventory":
            items = [i for i, keep in zip((0x8600, 0x8601), present) if keep]
            out.append(f"{t} inventory 1 1.0 1 {len(items)} " + " ".join(f"{i} 1 1" for i in items))
    return out


def b4c_lines(reads, wrong=(), silent=(), drift=()):
    """The fake game: natives answer 1, 20, 1, 2, base 7, 5.0; the console gives the same unless told otherwise."""
    nat = {56: 1.0, 58: 20.0, 59: 1.0, 47: 2.0, 14: 5.0}
    rows = {r["role"]: r for r in INPUTS["b4c"]["rows"]}
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "native":
            v = nat.get(r["fn"], 0) + (1 if r["role"] in drift and r["at"] == "after" else 0)
            if r["fn"] == 56:
                out.append(f"{t} running {int(v)}")
            elif r["fn"] == 58:
                out.append(f"{t} stage {int(v)}")
            elif r["fn"] == 59:
                out.append(f"{t} stagedone {int(v)}")
            elif r["fn"] == 47:
                out.append(f"{t} holds {int(v)} 0")
            elif r["fn"] == 72:
                out.append(f"{t} ref 20 7 1 0 1 0 0 0")
            else:
                out.append(f"{t} values {v} {v} 1")
        elif q == "console":
            fn = r["fn"]
            v = float(rows[r["role"]]["base"] == 7) if fn == 72 else nat[fn]
            v = -7 if r["role"] in silent else v + (1 if r["role"] in wrong else 0)
            out.append(f"{t} global {v}")
    return out


def aqc_lines(reads, order=(), short=()):
    out = []
    for r in reads:
        if r.get("question") == "collection":
            m = list(reversed(r["expect"])) if r["role"] in order else r["expect"]
            m = m[:-1] if r["role"] in short else m
            out.append(f"{r['tag']} collection 1 10 {len(m)}")
            out += [f"{r['tag']} member {k} {f} 77 88 0 0 1.0 2.0 3.0" for k, f in enumerate(m)]
            out.append(f"{r['tag']} collectionend {len(m)}")
    return out


def apr_lines(reads, moved=()):
    out = []
    for r in reads:
        if r.get("question") == "placed_actor":
            x, y, z = r["pos"]
            x += 300.0 if r["role"] in moved else 0.2
            out.append(f"{r['tag']} ref {r['expect_ref']} 77 88 0 0 {x} {y} {z}")
    return out


def mlt_lines(reads, fall=(), shift=(), wrong_loc=(), none_answer="previous"):
    """The player lands on each marker (fall: 300 units lower; shift: 40 units off in x); the location answered is
    the stop's, and for a stop without one the last stop's location (or none, or the worldspace's)."""
    out = []
    for r in reads:
        q, role = r.get("question"), r.get("role")
        if q == "m_target":
            x, y, z = r["pos"]
            out.append(f"{r['tag']} ref {r['expect_ref']} 59 {r['cell']} 0 1 {x} {y} {z}")
        elif q == "m_player":
            t = next(t for t in INPUTS["mlt"]["stops"] if t["role"] == role)
            x, y, z = t["pos"]
            out.append(f"{r['tag']} ref 20 7 {r['cell']} 0 1 {x + (40 if role in shift else 0)} {y} {z - (300 if role in fall else 0)}")
        elif q == "m_location":
            loc = r["xlcn"] if r["xlcn"] else {"previous": r["previous"] or 0, "none": 0, "world": r["world"]}[none_answer]
            out.append(f"{r['tag']} ask 20 1 {999 if role in wrong_loc else loc}")
        elif q == "health":
            out.append(f"{r['tag']} values 5000 5000 1")
    return out


def qsr_lines(reads, stopped=(), controls_running=()):
    out = []
    for r in reads:
        if r.get("question") == "q_running":
            on = (r["flagged"] and r["role"] not in stopped) or (not r["flagged"] and r["role"] in controls_running)
            out.append(f"{r['tag']} running {int(on)}")
    return out


AM_TRUTH = dict(templated_use_all="k=0", untemplated_use_all="k=0", untemplated_flags3="k=1", actor_own="larger of two",
                list_count="k=2", lvlm="first_forms")


def efs_lines(reads, wrong=(), silent=(), astray=()):
    out = []
    for r in reads:
        if r.get("question") == "efs_player":
            c = r["cell"] + (1 if r["cell"] in astray else 0)
            out.append(f"{r['tag']} ref 20 7 {c} 0 1 0 0 0")
        if r.get("question") == "efs":
            v = -7 if r["role"] in silent else (1 - r["expect"] if r["role"] in wrong else r["expect"])
            out.append(f"{r['tag']} global {v}")
    return out


def am_lines(reads, truth=AM_TRUTH, seed=5):
    import random
    import am2_lists
    import analyze_am2
    s = INPUTS["am2"]; rng = random.Random(seed)
    def rid(role):
        it = s["items"][role]
        return (s["plugins"][it.get("plugin", "Fallout4.esm")] << 24) | it["id"]
    inv = lambda pairs: " ".join([str(len(pairs))] + [f"{f} {c}" for f, c in pairs])
    out = []
    for r in reads:
        t = r["tag"]
        if r.get("question") == "lvlm":
            d = am2_lists.Lists2(s, dict(b10="chance_none_to_100", lvlg="replaces", lvlm=truth["lvlm"]), 1, {}).give(r["list"], 1)
            out.append(f"{t} drawstart 1 1.0 -1")
            for k, o in enumerate(analyze_am2._sample(d, r["draws"], rng).elements()):
                out.append(f"{t} draw {k} -1 1 {inv([(rid(x), c) for x, c in o])}")
            out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
        elif r.get("question") == "ammo":
            case = next(c for c in s["ammo_cases"] if c["role"] == r["case"])
            models = analyze_am2.ammo_models(s, case)
            want = truth[case["group"]]
            if case["group"] == "list_count" and case.get("count", 1) == 2 and want == "k=2":
                want = "k=4"
            label = next(x for x in models if want in x.split(" = "))
            sample = list(analyze_am2._sample(models[label], r["draws"], rng).elements())
            w = (rid(case["weapon"]), case.get("count", 1))
            if case["kind"] == "start_actor":
                out.append(f"{t} pstart 1 1.0")
                for k, o in enumerate(sample):
                    held = [w] + [(rid(x), c) for x, c in o]
                    out.append(f"{t} pnow {k} {inv(held)}"); out.append(f"{t} pdraw {k} 2 {inv(held)}")
                out.append(f"{t} pend {r['draws']} 1 52.0")
            else:
                out.append(f"{t} drawstart 1 1.0 -1")
                for k, o in enumerate(sample):
                    out.append(f"{t} draw {k} 0 10 {inv([w] + [(rid(x), c) for x, c in o])}")
                out.append(f"{t} drawend {r['draws']} 1 50.0 -1")
    return out


def lvl_lines(reads, outside=(), level=1, raised=20):
    import random
    import analyze_it1 as I
    s = INPUTS["lvl"]; rng = random.Random(7); cases = {c["role"]: c for c in s["cases"]}
    ids = {r: it["id"] for r, it in s["items"].items()}
    out, now = [], level
    for r in reads:
        if r.get("question") == "level":
            now = raised; out.append(f"{r['tag']} player 0 0 0 0 0 0 {now}")
        elif r.get("question") == "draws":
            c = cases[r["case"]]
            dist = I.Evaluator(s, {}, now).give(c["list"], c["count"])
            outs, weights = zip(*[(o, float(p)) for o, p in dist.items() if p])
            out.append(f"{r['tag']} drawstart {now} 10.0 0")
            for k in range(r["draws"]):
                o = list(rng.choices(outs, weights)[0])
                if r["case"] in outside and k == 3:
                    o = [("j5", 1)]
                inv = " ".join(f"{ids[role]} {n}" for role, n in o)
                out.append(f"{r['tag']} draw {k} 0 7 {len(o)} {inv}".rstrip())
            out.append(f"{r['tag']} drawend {r['draws']} {now} 40.0 0")
    return out


def inv_lines(reads, wrong_step=None, heavy=(), short=()):
    import analyze_it1 as I
    code = dict(untracked=-2, none=0, player=20, C=777)
    def enc(st):
        return " ".join(str(code[st[k]] if k == "container" else st[k]) for k in I.FIELDS)
    out, have, weight = [], {}, 10.0
    for r in reads:
        q = r.get("question")
        if q == "natives":
            st = {k: 0 for k in I.FIELDS}; st["container"] = "untracked"
            steps = range(0, 12) if r["call"] == "items" else [I.EQUIP_START] + list(range(12, 26))
            for k in steps:
                if k in I.STEPS:
                    st = I.STEPS[k][2](st)
                if k == wrong_step:
                    st = dict(st, a_worn=1 - st["a_worn"])
                out.append(f"{r['tag']} native {k} {enc(st)} {enc(st)}")
        elif q == "i_inv":
            if r["at"] not in ("start", "natives"):
                w = next(x for x in INPUTS["inv"]["weights"] if x["role"] == r["at"])
                weight += w["count"] * w["weight"] + (1.0 if w["role"] in heavy else 0)
            out.append(f"{r['tag']} inventory 1 {weight} 100 0")
        elif q == "i_holds":
            w = next(x for x in INPUTS["inv"]["weights"] if x["role"] == r["role"])
            n = 2 if r["at"] == "start" else 2 + w["count"] - (1 if w["role"] in short else 0)
            out.append(f"{r['tag']} holds {n} 0")
    return out


def sas_lines(reads, dead=(), unloaded=(), player=(3, 5)):
    out = []
    for r in reads:
        q = r.get("question")
        if q == "s_dead":
            d = int(r["dead_flag"] or r["role"] in dead)
            out.append(f"{r['tag']} deadref {d} 0 0 ref 20 7 99 0 0 1.0 2.0 3.0")
        elif q == "s_player":
            out.append(f"{r['tag']} ref 20 7 99 0 1 {4096.0 * player[0] + 300} {4096.0 * player[1] + 300} 50.0")
        elif q == "s_pers":
            if r["disabled"]:
                st = "1 0"
            else:
                near = max(abs(r["square"][0] - player[0]), abs(r["square"][1] - player[1])) <= 2
                st = "0 1" if near and r["role"] not in unloaded else "0 0"
            out.append(f"{r['tag']} ref {r['expect_ref']} 5 99 {st} {4096.0 * r['square'][0]} {4096.0 * r['square'][1]} 9.0")
        elif q == "health":
            out.append(f"{r['tag']} values 5000.0 5000.0 1.0")
    return out


def grd_lines(reads, n=2, shape="square", keep_behind=True, early=(), off_stop=(), stuck=False):
    """Each target drawn when its square is within n of the stop's square (square: both axes; disc: the distance
    between square corners), and kept drawn behind once drawn (keep_behind); persistent ones disabled when flagged
    so. early: targets drawn one square before the window reaches them; off_stop: stops where the player is elsewhere."""
    out, drawn = [], set()
    for r in reads:
        q = r.get("question")
        if q == "g_route":
            gx, gy = r["square"]
            if not stuck:
                out.append(f"{r['tag']} ref 20 7 99 0 1 {4096.0 * gx + 100} {4096.0 * gy + 100} 600.0")
            else:
                out.append(f"{r['tag']} ref 20 7 99 0 1 -1792.0 -1344.0 0.13")
        elif q == "g_start":
            out.append(f"{r['tag']} ask 20 1 {r['expect_cell']}")
        if q == "g_player":
            gx, gy = r["square"]
            if r["stop"] in off_stop:
                gx += 5
            out.append(f"{r['tag']} ref 20 7 {r['cell']} 0 1 {4096.0 * gx + 2048} {4096.0 * gy + 2048} 600.0")
        elif q == "g_target":
            dx, dy = abs(r["at"][0] - r["square"][0]), abs(r["at"][1] - r["square"][1])
            d = max(dx, dy) if shape == "square" else (dx * dx + dy * dy) ** 0.5
            inside = d <= n or (r["role"] in early and d <= n + 1)
            if inside:
                drawn.add(r["role"])
            on = inside or (keep_behind and r["role"] in drawn)
            disabled = int(r.get("disabled", False))
            if disabled:
                on = False
            if r["kind"] == "temporary" and not on and r["role"] not in drawn:
                out.append(f"{r['tag']} ref 0")
            else:
                out.append(f"{r['tag']} ref {r['expect_ref']} 9 77 {disabled} {int(on)} 1.0 2.0 3.0")
        elif q == "health":
            out.append(f"{r['tag']} values 5000 5000 1")
    return out


def b6m_lines(reads, present):
    out = []
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "cell":
            out.append(f"{t} ask 20 1 {r['expect_cell']}")
        elif q == "s_ref":
            out.append(f"{t} ref {r['expect_ref']} 1 2 0 1 0 0 0")
        elif q == "s_level":
            out.append(f"{t} level 2")
        elif q == "s_sex":
            out.append(f"{t} ask 99 0")
        elif q == "s_inventory":
            keep = present(r["role"])
            out.append(f"{t} inventory 1 1.0 1 {int(keep)} " + (f"{0xC600} 1 1" if keep else ""))
    return out


def aqr_lines(reads, wrong=(), stopped=()):
    out = []
    for r in reads:
        if r.get("question") == "alias":
            run = "0" if r["role"] in stopped else "1"
            ref = r["expect_ref"] + (1 if r["role"] in wrong else 0)
            text = "0" if ref == 0 else f"{ref} 77 88 0 1 1.0 2.0 3.0"
            out.append(f"{r['tag']} aliasref {run} 10 {text}")
    return out


def xgc_lines(reads, stuck=(), wrong=()):
    out, state = [], {}
    for r in reads:
        t, q = r["tag"], r.get("question")
        if q == "setglobal":
            out.append(f"{t} setglobal {r['fltv']} {r['new']}")
        elif q == "global_after":
            out.append(f"{t} global {r['new'] + (1 if r['role'] in wrong else 0)}")
        elif q == "toggled_parent":
            d = int(r["state"] == "disable") if r["role"] not in stuck else 0
            state[r["role"]] = d
            out.append(f"{t} ref {r['expect_ref']} 1 2 {d} 0 0 0 0")
        elif q == "toggled_child":
            d = int(state[r["role"]] != bool(r["opposite"])) ^ (1 if r["role"] in wrong else 0)
            out.append(f"{t} ref {r['expect_ref']} 1 2 {d} 0 0 0 0")
    return out


class AnalysisTests(unittest.TestCase):
    def run_part(self, part, make):
        with tempfile.TemporaryDirectory() as d:
            _, reads = D.steps(part, INPUTS, LOG)
            write_run(Path(d), part, make(reads))
            return A.analyse(d)

    def test_qsr(self):
        a = self.run_part("QSR", qsr_lines)["rules"]["quest_start_game_enabled_v1"]
        self.assertEqual((a["judged"], a["running"], a["controls"], a["outcome"]), (40, 40, 16, "supports"))
        b = self.run_part("QSR", lambda r: qsr_lines(r, stopped=("q03",), controls_running=("q50",)))["rules"]
        b = b["quest_start_game_enabled_v1"]
        self.assertEqual((b["not_running"], b["controls_running"], b["outcome"]), (1, 1, "open"))
        st, reads = D.steps("QSR", INPUTS, LOG)
        self.assertFalse(D.moves(st))
        self.assertEqual(sum(r.get("question") == "q_running" for r in reads), 56)

    def test_efs(self):
        a = self.run_part("EFS", efs_lines)["rules"]["effect_start_effects_v1"]
        self.assertEqual((a["judged"], a["has_judged"], a["controls_judged"], a["outcome"]), (20, 10, 10, "supports"))
        b = self.run_part("EFS", lambda r: efs_lines(r, wrong=("e05",)))["rules"]["effect_start_effects_v1"]
        self.assertEqual((b["wrong"], b["outcome"]), (1, "contradicts"))
        c = self.run_part("EFS", lambda r: efs_lines(r, silent=("e04", "e06", "e08")))["rules"]["effect_start_effects_v1"]
        self.assertEqual((c["unanswered"], c["outcome"]), (3, "open"))
        d = self.run_part("EFS", lambda r: efs_lines(r, wrong=("e05",), astray=(0xFA00,)))["rules"]["effect_start_effects_v1"]
        self.assertEqual((d["not_in_cell"], d["wrong"], d["judged"]), (3, 0, 17))
        st, reads = D.steps("EFS", INPUTS, LOG)
        cmds = [x for s_ in st for x in s_.get("commands", [])]
        self.assertEqual(sum(x.startswith("coc ") for x in cmds), 4)
        self.assertFalse(any("assert_moved" in x for x in st))
        k = next(k for k, x in enumerate(st) if "assert_answered" in x)
        self.assertLess(k, next(k for k, x in enumerate(st) if any(c.startswith("coc ") for c in x.get("commands", []))))
        bad = json.loads(json.dumps(INPUTS)); bad["efs"]["rows"][5]["expect"] = 2
        with self.assertRaisesRegex(ValueError, "expect 0 or 1"):
            D.steps("EFS", bad, LOG)

    def test_am(self):
        a = self.run_part("AMD", am_lines)["rules"]
        u = a["inventory_weapon_ammo_use_all_untemplated_v1"]
        self.assertEqual((u["outcome"], u["cause"]), ("decided", "the use-all flag alone stops the ammunition"))
        self.assertEqual(a["inventory_weapon_ammo_two_draws_v1"]["outcome"], "supports")
        self.assertEqual(a["inventory_leveled_max_count_first_forms_v1"]["outcome"], "supports")
        o = self.run_part("AMO", am_lines)["rules"]["inventory_weapon_ammo_actor_own_v1"]
        self.assertEqual(o["outcome"], "supports")
        other = dict(AM_TRUTH, templated_use_all="k=1", untemplated_flags3="k=0", actor_own="k=1", lvlm="first_gave")
        b = self.run_part("AMD", lambda r: am_lines(r, other))["rules"]
        self.assertEqual(b["inventory_weapon_ammo_use_all_untemplated_v1"]["cause"],
                         "a weapon without an object template brings none")
        self.assertNotEqual(b["inventory_leveled_max_count_first_forms_v1"]["outcome"], "supports")
        self.assertEqual(self.run_part("AMO", lambda r: am_lines(r, other))["rules"]
                         ["inventory_weapon_ammo_actor_own_v1"]["outcome"], "contradicts")
        st, reads = D.steps("AMO", INPUTS, LOG)
        self.assertEqual(sum('"osp_probe.placedmany"' in c.casefold() for x in st for c in x.get("commands", [])), 3)
        bad = json.loads(json.dumps(INPUTS)); bad["am2"]["actors"]["act1"]["script"] = True
        with self.assertRaisesRegex(ValueError, "script"):
            D.steps("AMO", bad, LOG)

    def test_lvl(self):
        a = self.run_part("LVL", lvl_lines)["rules"]["inventory_leveled_list_v1"]
        self.assertEqual((a["judged"], a["wrong"], a["outcome"]), (8, 0, "supports"))
        self.assertEqual(sorted(x["level"] for x in a["cases"] if x["case"] == "levels"), [1, 20])
        b = self.run_part("LVL", lambda r: lvl_lines(r, outside=("levels",)))["rules"]["inventory_leveled_list_v1"]
        self.assertEqual((b["wrong"], b["outcome"]), (1, "contradicts"))   # at level 20 that item is the top entry
        st, reads = D.steps("LVL", INPUTS, LOG)
        k = next(k for k, x in enumerate(st) if "assert_answered" in x)
        self.assertLess(sum(x.get("wait_ms", 0) for x in st[:k]), 60000)
        bad = json.loads(json.dumps(INPUTS)); bad["lvl"]["lists"]["l1"]["lvld"] = 50
        with self.assertRaisesRegex(ValueError, "determined scope"):
            D.steps("LVL", bad, LOG)

    def test_inv(self):
        a = self.run_part("INV", inv_lines)["rules"]
        self.assertEqual([a[k]["outcome"] for k in D.RULES["inv"]], ["supports"] * 4)
        self.assertEqual(a["inventory_carried_weight_v1"]["judged"], 6)
        self.assertTrue(all(isinstance(v, dict) and "outcome" in v for v in a.values()))   # every entry a rule
        b = self.run_part("INV", lambda r: inv_lines(r, wrong_step=13, heavy=("w2",), short=("w4",)))["rules"]
        self.assertEqual(b["inventory_equip_natives_v1"]["outcome"], "contradicts")
        self.assertEqual(b["inventory_item_natives_v1"]["outcome"], "supports")
        self.assertEqual(b["inventory_carried_weight_v1"]["outcome"], "contradicts")
        self.assertEqual(b["inventory_set_by_caller_v1"]["outcome"], "contradicts")
        st, reads = D.steps("INV", INPUTS, LOG)
        self.assertEqual(sum(1 for x in st for c in x.get("commands", []) if c.startswith("player.additem ")), 6)
        k = next(k for k, x in enumerate(st) if "assert_answered" in x)
        self.assertLess(sum(x.get("wait_ms", 0) for x in st[:k]), 120000)   # within the first two minutes of waits
        bad = json.loads(json.dumps(INPUTS)); bad["inv"]["weights"][0]["item"] = 0xF801
        with self.assertRaisesRegex(ValueError, "none of the natives"):
            D.steps("INV", bad, LOG)

    def test_sas(self):
        a = self.run_part("SAS", sas_lines)["rules"]
        al, pe = a["damage_alive_at_start_v1"], a["world_persistent_refs_drawn_in_square_v1"]
        self.assertEqual((al["judged"], al["dead"], al["flagged"], al["flagged_dead"], al["outcome"]), (44, 0, 3, 3, "supports"))
        self.assertEqual((pe["player_square"], pe["judged"], pe["wrong"], pe["disabled_judged"], pe["ring"], pe["outcome"]),
                         ([3, 5], 22, 0, 1, 4, "supports"))
        b = self.run_part("SAS", lambda r: sas_lines(r, dead=("d7",), unloaded=("p3",)))["rules"]
        self.assertEqual(b["damage_alive_at_start_v1"]["outcome"], "contradicts")
        self.assertEqual(b["world_persistent_refs_drawn_in_square_v1"]["outcome"], "contradicts")
        st, reads = D.steps("SAS", INPUTS, LOG)
        self.assertEqual([c for s in st for c in s.get("commands", []) if c.startswith("coc ")], ["coc CellSa"])
        kinds = [k for s in st for k in ("assert_answered", "assert_moved") if k in s]
        self.assertEqual(kinds, ["assert_answered", "assert_moved"])
        first = next(s["assert_answered"] for s in st if "assert_answered" in s)
        self.assertEqual(first["tags"], [r["tag"] for r in reads if r.get("question") == "s_dead"][:D.BLOCK])
        self.assertLess(next(k for k, s in enumerate(st) if "assert_answered" in s), 8)

    def test_the_harness_lists_probe_tags_not_yet_answered(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.log"
            self.assertEqual(harness.probe_missing(f, ["k1", "k2"]), ["k1", "k2"])
            f.write_text("[x] osp k1 deadref 0 0 0 ref 1\n[x] osp K2 deadref none\n")
            self.assertEqual(harness.probe_missing(f, ["k1", "k2", "k3"]), ["k3"])

    def test_grd_finds_the_window_and_judges_persistent_references(self):
        a = self.run_part("GRD", grd_lines)["rules"]
        g, p = a["world_load_exterior_grid_v1"], a["world_persistent_refs_drawn_in_square_v1"]
        self.assertEqual((g["window"], g["judged_stops"], g["outcome"]), ("square2", 13, "supports"))
        self.assertEqual(g["fits"]["square2"]["wrong"], 0)
        self.assertGreater(g["fits"]["square1"]["wrong"], 0); self.assertGreater(g["fits"]["square3"]["wrong"], 0)
        self.assertGreater(g["fits"]["disc2"]["wrong"], 0)     # the off-row targets two squares off on both axes
        self.assertEqual((p["n"], p["wrong"], p["outcome"]), (2, 0, "supports"))
        b = self.run_part("GRD", lambda r: grd_lines(r, n=3))["rules"]["world_load_exterior_grid_v1"]
        self.assertEqual((b["window"], b["outcome"]), ("square3", "supports"))
        c = self.run_part("GRD", lambda r: grd_lines(r, shape="disc"))["rules"]["world_load_exterior_grid_v1"]
        self.assertNotEqual(c["outcome"], "supports")
        d = self.run_part("GRD", lambda r: grd_lines(r, early=("g07",)))["rules"]["world_load_exterior_grid_v1"]
        self.assertEqual(d["fits"]["square2"]["wrong"], 1)
        e = self.run_part("GRD", lambda r: grd_lines(r, keep_behind=False))["rules"]
        self.assertEqual(e["world_load_exterior_grid_v1"]["outcome"], "supports")
        f = self.run_part("GRD", lambda r: grd_lines(r, off_stop=("s00",)))["rules"]["world_load_exterior_grid_v1"]
        self.assertEqual(f["judged_stops"], 12)

    def test_grd_moves_only_by_the_console_position_and_gates_each_stop(self):
        st, reads = D.steps("GRD", INPUTS, LOG, "linux")
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertEqual([c for c in cmds if c.startswith("coc ")], ["coc CellGa"])
        self.assertFalse([c for c in cmds if c.startswith("player.moveto")])
        self.assertEqual([c for s in D.steps("GRU", INPUTS, LOG)[0] for c in s.get("commands", []) if c.startswith("coc ")], ["coc CellGb"])
        asserts = [s["assert_moved"] for s in st if "assert_moved" in s]
        self.assertEqual(len(asserts), 2)                     # after the load, after the first hop
        self.assertEqual(asserts[0]["start"], "k0")
        self.assertEqual(asserts[1]["start"], asserts[0]["tag"])
        self.assertEqual(sum(1 for s in st if str(s.get("tag", "")).startswith("load-")), 1 + 3 + 13)
        first = next(k for k, s in enumerate(st) if "assert_moved" in s)
        self.assertLess(first, 20)                            # within the first minutes of the run
        long = json.loads(json.dumps(INPUTS)); long["grd"]["start"]["hops"][1]["square"] = [5, 0]
        long["grd"]["start"]["hops"][1]["x"] = 4096.0 * 5 + 2048
        with self.assertRaisesRegex(ValueError, "longer than"):
            D.steps("GRD", long, LOG)
        self.assertTrue(all(D.SETPOS.fullmatch(c) for c in cmds if c.startswith("player.setpos")))
        u = D.steps("GRU", INPUTS, LOG)[1]
        self.assertEqual([r["stop"] for r in u if r.get("question") == "g_player"],
                         [r["stop"] for r in reads if r.get("question") == "g_player"][::-1])
        bad = json.loads(json.dumps(INPUTS)); bad["grd"]["targets"][0]["square"] = [99, 99]
        with self.assertRaises(ValueError):
            D.steps("GRD", bad, LOG)
        far = json.loads(json.dumps(INPUTS)); del far["grd"]["start"]["hops"][1:]
        with self.assertRaisesRegex(ValueError, "first stop lies more than"):
            D.steps("GRD", far, LOG)

    def test_the_harness_reads_the_player_moved_from_the_probe_log(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.log"
            f.write_text("[x] osp k0 player -1792.000000 -1344.000000 0.08 0 0 225 1\n")
            self.assertIsNone(harness.probe_positions(f, "k0", "k5"))
            f.write_text(f.read_text() + "[x] osp K5 ref 20 7 9 0 1 -1792.000000 -1344.000000 0.13\n")
            self.assertEqual(harness.probe_positions(f, "k0", "k5"), ((-1792.0, -1344.0), (-1792.0, -1344.0)))
            f.write_text(f.read_text() + "[x] osp k7 ref 20 7 9 0 1 -40000.0 -8000.0 0.13\n")
            (a, b) = harness.probe_positions(f, "k5", "k7")
            self.assertGreater(abs(b[0] - a[0]), D.MOVED_MIN)

    def test_aqr(self):
        a = self.run_part("AQR", aqr_lines)["rules"]
        self.assertEqual(a["quest_alias_location_ref_v1"]["outcome"], "supports")
        self.assertEqual(a["quest_alias_location_ref_placed_v1"]["outcome"], "open")
        self.assertEqual(a["quest_alias_location_ref_distinct_v1"]["outcome"], "supports")
        self.assertEqual(a["quest_alias_unique_actor_ref_v1"]["outcome"], "supports")
        self.assertEqual(a["quest_alias_location_ref_distinct_v1"]["predicted_empty"], 1)
        b = self.run_part("AQR", lambda r: aqr_lines(r, wrong=("a12", "a13")))["rules"]
        self.assertEqual(b["quest_alias_unique_actor_ref_v1"]["outcome"], "contradicts")
        c = self.run_part("AQR", lambda r: aqr_lines(r, stopped=("a00", "a01")))["rules"]
        self.assertEqual(c["quest_alias_location_ref_v1"]["running"], 5)
        self.assertEqual(c["quest_alias_location_ref_v1"]["outcome"], "open")

    def test_b2x(self):
        a = self.run_part("B2X", b2x_lines)["rules"]
        for rule in ("av_npc_attributes_plus_four_v1", "hyp_attr_flag_clear_floor_one", "hyp_action_points_agility",
                     "hyp_health_flag_clear_listed", "hyp_health_same_level_endurance"):
            self.assertEqual(a[rule]["outcome"], "supports", rule)
        self.assertEqual(a["av_npc_attributes_plus_four_v1"]["judged"], 42)
        self.assertEqual(a["hyp_attr_flag_clear_floor_one"]["judged"], 14)
        b = self.run_part("B2X", lambda r: b2x_lines(r, flag_plus=0, ap_extra=50, health_step=1))["rules"]
        self.assertEqual(b["av_npc_attributes_plus_four_v1"]["outcome"], "contradicts")
        self.assertEqual(b["hyp_action_points_agility"]["outcome"], "contradicts")
        self.assertEqual(b["hyp_health_same_level_endurance"]["outcome"], "contradicts")

    def test_b2x_keeps_its_own_action_points_minimum(self):
        # five B2X actors judged (one reference not found): protocol B2X asks 6, so the rule stays open
        def lines(reads):
            out = b2x_lines(reads)
            tag = next(r["tag"] for r in reads if r.get("question") == "x_ref" and r["role"] == "x0")
            return [l for l in out if not l.startswith(tag + " ")]
        inputs = json.loads(json.dumps(INPUTS)); inputs["b2x"] = inputs["b2x"][:6]
        with tempfile.TemporaryDirectory() as d:
            _, reads = D.steps("B2X", inputs, LOG)
            write_run(Path(d), "B2X", lines(reads), inputs)
            a = A.analyse(d)["rules"]
        self.assertEqual(a["hyp_action_points_agility"]["judged"], 5)
        self.assertEqual(a["hyp_action_points_agility"]["outcome"], "open")

    def test_b2l_moves_the_player_to_each_actor_and_judges_the_loaded_reads(self):
        st, reads = D.steps("B2L", INPUTS, LOG)
        cmds = [c for s in st for c in s.get("commands", [])]
        self.assertEqual([c for c in cmds if ".moveto " in c], [f"player.moveto {a['ref']:08x}" for a in INPUTS["b2r"]["actors"]])
        self.assertTrue(D.safety([dict(commands=["player.moveto 00009999"])], INPUTS))
        a = self.run_part("B2L", b2x_lines)["rules"]
        for rule in ("hyp_attr_flag_clear_floor_one", "hyp_action_points_agility", "inventory_outfit_worn_v1",
                     "npc_default_outfit_worn_v1", "inventory_carried_weight_v1"):
            self.assertEqual(a[rule]["outcome"], "supports", rule)
        self.assertEqual(a["loaded"]["loaded"], 6)
        self.assertEqual(a["av_npc_attributes_plus_four_v1"]["outcome"], "open")

    def test_b4c(self):
        a = self.run_part("B4C", b4c_lines)["rules"]
        for rule in D.RULES["b4c"]:
            self.assertEqual(a[rule]["outcome"], "supports", rule)
        self.assertEqual(a["cond_fn_72_reference_base_v1"]["values"], 2)
        self.assertEqual(a["cond_fn_56_quest_running_v1"]["prefixed"], 1)
        b = self.run_part("B4C", lambda r: b4c_lines(r, wrong=("c17", "c18"), silent=("c00",), drift=("c30",)))["rules"]
        self.assertEqual(b["cond_fn_59_stage_done_v1"]["outcome"], "contradicts")
        self.assertEqual(b["cond_fn_56_quest_running_v1"]["answered"], 8)
        self.assertEqual(b["cond_fn_47_item_count_v1"]["unstable"], 1)

    def test_b4c_sets_only_the_scratch_global_to_its_rows(self):
        st, _ = D.steps("B4C", INPUTS, LOG)
        sets = [c for s in st for c in s.get("commands", []) if c.startswith("set ")]
        self.assertEqual(len(sets), 2 * len(INPUTS["b4c"]["rows"]))
        self.assertIn("set gScratch to getstagedone 0000d101 10", sets)
        self.assertIn("set gScratch to player.getquestrunning 0000d100", sets)
        self.assertTrue(D.moves(st))
        for bad in ("set gScratch to 5", "set gOther to getstage 0000d100", "set gScratch to getstage 0000d999",
                    "set gScratch to player.getitemcount 0000d2ff"):
            self.assertTrue(D.safety([dict(commands=[bad])], INPUTS), bad)

    def test_the_condition_reads_are_closed_and_nothing_writes(self):
        for ok in ("set gscratch to player.getitemcount 0001eed7", "set gscratch to 0012abcd.getitemcount 0001eed7",
                   "set gscratch to getquestrunning 0001ed62", "set gscratch to player.getquestrunning 0001ed62",
                   "set gscratch to getstage 0001ed62", "set gscratch to player.getstage 0001ed62",
                   "set gscratch to getstagedone 0001ed62 10", "set gscratch to player.getisid 00000007",
                   "set gscratch to player.getvalue strength"):
            core.validate_command(ok)
        for bad in ("set gscratch to getstage mq101", "set gscratch to getquestrunning mq101",
                    "set gscratch to getstagedone 0001ed62", "set gscratch to getstagedone 0001ed62 10 1",
                    "set gscratch to 0012abcd.getstagedone 0001ed62 10", "set gscratch to 0012abcd.getstage 0001ed62",
                    "set gscratch to player.getitemcount caps001", "set gscratch to player.getitemcount 0001eed7 5",
                    "set gscratch to getstage 0001ed62 + 1", "set gscratch to player.additem 0001eed7 1",
                    "set gscratch to player.removeitem 0001eed7 1", "set gscratch to setstage 0001ed62 10",
                    "set gscratch to startquest 0001ed62", "set gscratch to stopquest 0001ed62",
                    "set gscratch to resetquest 0001ed62", "set gscratch to completequest 0001ed62",
                    "set gscratch to player.setav strength 10", "set gscratch to player.getitemcount",
                    "player.removeitem 0001eed7 1", "startquest 0001ed62",
                    "stopquest 0001ed62", "resetquest 0001ed62", "completequest 0001ed62", "setobjectivecompleted 0001ed62 10 1",
                    "set gscratch to getstage 0001ed62\nsetstage 0001ed62 10",
                    "set gscratch to getstage 0001ed62; setstage 0001ed62 10"):
            with self.assertRaises(ValueError, msg=bad):
                core.validate_command(bad.replace("\\n", "\n"))
        # the EX1 safety check refuses the jump's writing kinds that the closed list keeps for other experiments
        # (setstage, additem and removeallitems stay on the shared list for the jump, IT1 and DM1; EX1 never types them)
        for bad in ("setstage 0001ed62 10", "getstage 0001ed62", "player.removeallitems", "player.additem 0001eed7 1"):
            self.assertTrue(D.safety([dict(commands=[bad])], INPUTS), bad)

    def test_aqc(self):
        a = self.run_part("AQC", aqc_lines)["rules"]["quest_collection_alias_location_refs_v1"]
        self.assertEqual((a["outcome"], a["judged"], a["agree"]), ("supports", 10, 10))
        b = self.run_part("AQC", lambda r: aqc_lines(r, order=("q02", "q05")))["rules"]["quest_collection_alias_location_refs_v1"]
        self.assertEqual((b["outcome"], b["other_order"]), ("contradicts", 2))
        c = self.run_part("AQC", lambda r: aqc_lines(r, short=("q01",)))["rules"]["quest_collection_alias_location_refs_v1"]
        self.assertEqual(c["agree"], 9)

    def test_mlt(self):
        a = self.run_part("MLT", mlt_lines)["rules"]
        m, l = a["world_moveto_target_v1"], a["world_location_native_v1"]
        self.assertEqual((m["outcome"], m["judged"], m["held_at_second_read"]), ("supports", 16, 16))
        self.assertEqual((l["outcome"], l["judged"], l["cells_without_location"]), ("supports", 8, {"previous": 8}))
        self.assertEqual(self.run_part("MLT", lambda r: mlt_lines(r, none_answer="world"))["rules"]
                         ["world_location_native_v1"]["cells_without_location"], {"world": 8})
        b = self.run_part("MLT", lambda r: mlt_lines(r, fall=("t00", "t01", "t02")))["rules"]["world_moveto_target_v1"]
        self.assertEqual((b["outcome"], b["height_only"]), ("open", 3))
        c = self.run_part("MLT", lambda r: mlt_lines(r, fall=[f"t{n:02d}" for n in range(9)]))["rules"]
        self.assertEqual(c["world_moveto_target_v1"]["outcome"], "contradicts")
        d = self.run_part("MLT", lambda r: mlt_lines(r, shift=("t03",), wrong_loc=("t04",)))["rules"]
        self.assertEqual(d["world_moveto_target_v1"]["outcome"], "contradicts")
        self.assertEqual(d["world_location_native_v1"]["outcome"], "contradicts")

    def test_mlr_takes_the_stops_in_reverse_and_only_moves_to_listed_markers(self):
        cmds = lambda part: [c for s in D.steps(part, INPUTS, LOG)[0] for c in s.get("commands", []) if ".moveto " in c]
        want = [f"player.moveto {t['ref']:08x}" for t in INPUTS["mlt"]["stops"]]
        self.assertEqual(cmds("MLT"), want)
        self.assertEqual(cmds("MLR"), want[::-1])
        _, reads = D.steps("MLR", INPUTS, LOG)
        prev = {r["role"]: r["previous"] for r in reads if r.get("question") == "m_location"}
        self.assertEqual((prev["t15"], prev["t14"], prev["t13"]), (None, None, 0xE200 + 14))
        self.assertTrue(D.safety([dict(commands=["player.moveto 0000e999"])], INPUTS))
        ask = lambda what: f'cgf "osp_probe.Ask" "{LOG}" "k1" "player" "Fallout4.esm" 0 "{what}" 1'
        self.assertEqual(D.safety([dict(commands=[ask("location")])], INPUTS), [])
        for bad in ("kill", "setrank", "where"):
            self.assertTrue(D.safety([dict(commands=[ask(bad)])], INPUTS), bad)
        bad = json.loads(json.dumps(INPUTS)); bad["mlt"]["stops"][1]["ref"] = bad["mlt"]["stops"][0]["ref"]
        with self.assertRaisesRegex(ValueError, "distinct markers"):
            D.steps("MLT", bad, LOG)

    def test_apr(self):
        a = self.run_part("APR", apr_lines)["rules"]["world_actor_placed_position_v1"]
        self.assertEqual((a["outcome"], a["judged"]), ("supports", 14))
        b = self.run_part("APR", lambda r: apr_lines(r, moved=("p01", "p02")))["rules"]["world_actor_placed_position_v1"]
        self.assertEqual(b["outcome"], "contradicts")

    def test_aqr_does_not_count_a_collection_alias_as_empty(self):
        def lines(reads):
            out = aqr_lines(reads)
            tag = next(r["tag"] for r in reads if r.get("role") == "a09")
            return [l if not l.startswith(tag + " ") else f"{tag} aliasref 1 10 -1" for l in out]
        a = self.run_part("AQR", lines)["rules"]
        row = a["quest_alias_location_ref_distinct_v1"]
        self.assertEqual(row.get("not_reference_alias"), 1)
        self.assertEqual(row["predicted_empty"], 0)

    def test_a_load_with_no_read_answered_after_it_is_not_ok(self):
        """Linux's B6M (design 5): loads that ended after the 30-second wait lost every read after the cell load, and
        the run still ended well. Such a run is not OK: the analysis says so and exits 3 (the harness fails it)."""
        import contextlib, io
        _, reads = D.steps("B6M", INPUTS, LOG)
        start = [f"{r['tag']} player 1 2 3 0 0 0 1" for r in reads if r.get("question") == "where"][:1]
        with tempfile.TemporaryDirectory() as d:
            write_run(Path(d), "B6M", start + b6m_lines(reads, lambda role: True))
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(A.main([d]), 0)
            loads = json.loads((Path(d) / "analysis-ex1.json").read_text())["loads"]
            self.assertEqual((loads["count"], loads["ok"], loads["without_answer"]), (1, True, 0))
        with tempfile.TemporaryDirectory() as d:
            write_run(Path(d), "B6M", start)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(A.main([d]), 3)
            self.assertIn("NOT OK: no probe call answered after load 1 of 1", out.getvalue())
            loads = json.loads((Path(d) / "analysis-ex1.json").read_text())["loads"]
            self.assertEqual((loads["ok"], loads["lost_from"]), (False, 1))
        # several loads (B2L moves): one load without an answer and later loads answered stays OK (reported); a run
        # whose last loads answer nothing is not
        _, reads = D.steps("B2L", INPUTS, LOG)
        actors = sorted({r["role"] for r in reads if r.get("question") == "l_ref"})
        full = b2x_lines(reads)
        keep = lambda drop: [l for l in full if not any(r["tag"] == l.split()[0] and r.get("role") in drop and
                                                       r.get("question", "").startswith("l_") for r in reads)]
        for drop, ok, lost in ((actors[:1], True, None), (actors[-2:], False, len(actors) - 1)):
            with tempfile.TemporaryDirectory() as d:
                write_run(Path(d), "B2L", [l for l in keep(drop) if not l.split()[0] in
                          {r["tag"] for r in reads if r.get("question") in ("health", "where")} or not lost])
                with contextlib.redirect_stdout(io.StringIO()):
                    code = A.main([d])
                loads = json.loads((Path(d) / "analysis-ex1.json").read_text())["loads"]
                self.assertEqual((loads["count"], loads["ok"], loads["lost_from"], code),
                                 (len(actors), ok, lost, 0 if ok else 3))

    def test_b6m_across_judges_its_own_cell(self):
        with tempfile.TemporaryDirectory() as root:
            runs = []
            for n in range(8):
                d = Path(root) / f"r{n}"; d.mkdir()
                _, reads = D.steps("B6M", INPUTS, LOG)
                cmds = [c for s in D.steps("B6M", INPUTS, LOG)[0] for c in s.get("commands", [])]
                self.assertIn("coc CellLeveledTwo", cmds)
                write_run(d, "B6M", b6m_lines(reads, lambda role, n=n: (int(role[1:]) + n) % 4 != 0))
                A.analyse(d); runs.append(d)
            out = A.across(Path(root) / "across.json", runs)["b6"]
            g = out["npc_leveled_item_chance_none_seeded_v1"]
            self.assertEqual((g["outcome"], g["judged"], g["groups"]["25"]["present"]), ("supports", 80, 60))

    def test_xgc(self):
        a = self.run_part("XGC", xgc_lines)["rules"]
        self.assertEqual(a["vm_global_runtime_value_v1"]["outcome"], "supports")
        self.assertEqual(a["vm_global_runtime_value_v1"]["before_is_stored"], 16)
        self.assertEqual(a["xesp_script_change_propagates_v1"]["outcome"], "supports")
        self.assertEqual(a["xesp_script_change_propagates_v1"]["judged"], 40)
        b = self.run_part("XGC", lambda r: xgc_lines(r, wrong=("x00", "g10")))["rules"]
        self.assertEqual(b["xesp_script_change_propagates_v1"]["outcome"], "contradicts")
        self.assertEqual(b["vm_global_runtime_value_v1"]["disagree"], 1)
        c = self.run_part("XGC", lambda r: xgc_lines(r, stuck=("x01",)))["rules"]
        self.assertEqual(c["xesp_script_change_propagates_v1"]["parent_not_toggled"], 1)

    def test_b3_supports_and_contradicts(self):
        a = self.run_part("B3R", b3_lines)["rules"]
        for rule in ("vm_host_is_disabled_flag_v1", "vm_host_is_disabled_chain_v1", "xesp_child_follows_parent_v1",
                     "xesp_initial_state_chain_v1", "xesp_flag_bit0_opposite_v1", "xesp_child_own_flag_ignored_v1",
                     "vm_host_global_fltv_v1", "world_placed_position_v1"):
            self.assertEqual(a[rule]["outcome"], "supports", rule)
        b = self.run_part("B3R", lambda r: b3_lines(r, own=True, glob_off=("g00",)))["rules"]
        self.assertEqual(b["xesp_child_own_flag_ignored_v1"]["outcome"], "contradicts")
        self.assertEqual(b["vm_host_is_disabled_chain_v1"]["outcome"], "contradicts")
        self.assertEqual(b["vm_host_global_fltv_v1"]["outcome"], "contradicts")

    def test_b2(self):
        a = self.run_part("B2R", b2_lines)["rules"]
        for rule in D.RULES["b2"]:
            self.assertEqual(a[rule]["outcome"], "supports", rule)
        b = self.run_part("B2R", lambda r: b2_lines(r, plus=0))["rules"]
        self.assertEqual(b["av_npc_attributes_plus_four_v1"]["outcome"], "contradicts")
        # protocol B2: attributes off by something other than 4 (none at the listed sum) leave the rule open
        c = self.run_part("B2R", lambda r: b2_lines(r, plus=3))["rules"]
        self.assertEqual(c["av_npc_attributes_plus_four_v1"]["outcome"], "open")

    def test_b1(self):
        a = self.run_part("B1T", lambda r: b1_lines(r, INPUTS))["rules"]
        self.assertEqual(a["land_quad_diagonal_sw_ne_v1"]["outcome"], "supports")
        self.assertEqual(a["land_quad_diagonal_nw_se_v1"]["outcome"], "contradicts")
        self.assertEqual(a["world_cell_natives_v1"]["outcome"], "supports")
        self.assertEqual(a["play_cast_settles_on_ground_v1"]["outcome"], "supports")
        b = self.run_part("B1U", lambda r: b1_lines(r, INPUTS, diagonal="nwse"))["rules"]
        self.assertEqual(b["land_quad_diagonal_nw_se_v1"]["outcome"], "supports")
        lost = [p["role"] for p in INPUTS["b1t"]["points"] if p["kind"] == "quad"][:2]
        c = self.run_part("B1T", lambda r: b1_lines(r, INPUTS, lost=lost))["rules"]
        self.assertEqual(c["play_cast_settles_on_ground_v1"]["outcome"], "contradicts")
        # a vertex that agrees with no candidate leaves the vertex rules open (protocol B1), not contradicted
        odd = [p["role"] for p in INPUTS["b1t"]["points"] if p["kind"] == "vertex"][:1]
        d = self.run_part("B1T", lambda r: b1_lines(r, INPUTS, lost=odd))["rules"]
        self.assertEqual(d["land_vhgt_units_8_v1"]["outcome"], "open")
        h = self.run_part("B1T", lambda r: b1_lines(r, INPUTS, lost=lost))["health"]
        self.assertEqual((h["answered"], h["under_full"]), (h["reads"], 2))
        self.assertAlmostEqual(h["lowest_fraction"], 0.9981)

    def test_b6_across(self):
        with tempfile.TemporaryDirectory() as root:
            runs = []
            for n in range(6):
                d = Path(root) / f"r{n}"; d.mkdir()
                _, reads = D.steps("B6S", INPUTS, LOG)
                write_run(d, "B6S", b6_lines(reads, INPUTS, present=(n % 2 == 0, True)))
                A.analyse(d); runs.append(d)
            out = A.across(Path(root) / "across.json", runs)["b6"]
            self.assertEqual(out["npc_leveled_entry_seeded_pick_v1"]["outcome"], "supports")
            self.assertEqual(out["npc_leveled_entry_seeded_pick_v1"]["first_entry_only"], 8)
            # one list present in half the loads, the other always: the second is outside the band
            self.assertEqual(out["npc_leveled_item_chance_none_seeded_v1"]["outcome"], "contradicts")
            d = Path(root) / "odd"; d.mkdir()
            _, reads = D.steps("B6S", INPUTS, LOG)
            write_run(d, "B6S", b6_lines(reads, INPUTS, level=5))
            A.analyse(d)
            out = A.across(Path(root) / "across2.json", runs + [d])["b6"]
            self.assertEqual(out["npc_leveled_entry_seeded_pick_v1"]["outcome"], "contradicts")

    def test_scaled_entries_match_any_level(self):
        a = dict(entries=[dict(npc_level=2, pc_mult=0), dict(npc_level=9, pc_mult=0), dict(npc_level=1000, pc_mult=1)])
        self.assertEqual(A.entry_matches(a, 9), [1])
        self.assertEqual(A.entry_matches(a, 4), [2])
        self.assertEqual(A.entry_matches(dict(entries=a["entries"][:2]), 4), [])


if __name__ == "__main__":
    unittest.main()
