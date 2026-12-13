# SPDX-License-Identifier: MIT OR Apache-2.0
"""EX1 (docs/ex1.md): first explorations of the engine registry's pending rules that reads alone can settle, run on
the Linux (Proton) and macOS (Wine) benches. An exploration never changes a registry status: its outcome is at best
`observed` on the platform that ran it, and a confirmation on the Windows bench follows before any verdict changes.
Every read goes through a probe route earlier experiments already used (no change to the probe, the plugin or the
harness's command list). The reads, the points, the candidate readings, the decision rules and the minimums are fixed
in four protocols written before any run (docs/ex1-b1.md, docs/ex1-b2.md, docs/ex1-b3.md, docs/ex1-b6.md), whose
SHA-256 are pinned here (PROTOCOLS) with the private input's (INPUTS_SHA256); the harness refuses to prepare an EX1
plan when any differs. The records and points come from a private input under build/ (`ex1.json`), never from this
file.

Five parts, each a separate stretch of one launch from the level-1 test save, never saved:

- B2R (reads only, at the save's place): the player's reference, level and inventory; placed containers never opened
  and placed actors never loaded, read by reference ID (Holds of each record entry and of one item they do not list,
  then Inventory; actors also Level, Values of each actor value their race or base lists, Ask sex and keyword).
- B3R (reads only, at the save's place): RefInfo of persistent references (initially disabled or enabled by their
  record flag, and enable-parent children with their parents) and GlobalValue of globals.
- B6S (one cell load): the player's health raised (DM1's), the console's load of one interior cell whose placed
  actors are leveled, then each actor's RefInfo, Level, Ask sex and Inventory. Run once per launch; launches are the
  samples across loads.
- B1T and B1U (cell loads and console positions): the player taken to three exterior cells; at each listed point the
  console sets the player above the ground (z first, then x and y, then z again), and after a settle the probe reads
  the player's position (and, at points beside a cell border, the parent cell). B1U is B1T in the reverse order.

B2R and B3R only read, so either can lead a CHAIN launch (tools/launch_share.py) in front of B6S or B1T/B1U.
`steps(part, inputs, log)` returns the harness steps and the reads (one dict per probe call, keyed by its tag `k0`...,
with what was fixed before the run); `safety(steps, inputs)` returns every reason the steps could harm the player or
the save; `steps` refuses a design it does not pass.
"""
import hashlib
import json
import math
import re

from experiment_core import parse_sequence
from situation import probe_command, probe_wait

VERSION = 17
PARTS = ("B2R", "B3R", "B6S", "B1T", "B1U", "AQR", "XGC", "B2X", "B2L", "AQC", "APR", "B6M", "B4C", "MLT", "MLR",
         "QSR", "GRD", "GRU", "SAS", "INV", "LVL", "AMD", "AMO", "EFS")
READ_ONLY_PARTS = ("B2R", "B3R", "AQR", "B2X", "AQC", "APR", "QSR")
# The four protocols, fixed before any session sheet existed (path, SHA-256).
PROTOCOLS = {
    "b1": ("docs/ex1-b1.md", "8dbf1d1157d7258553c4b8830f8087a4003487acad49001b27c197fac88bc5db"),
    "b2": ("docs/ex1-b2.md", "28ed259f395898af674933eb53cbbab4864771a4208bd0e0296817a30200d13f"),
    "b3": ("docs/ex1-b3.md", "0af9330b5ca4d8739610def02e852ba03c1b6766f1686a7eebed51d4536d827e"),
    "b6": ("docs/ex1-b6.md", "e80d23892630b0ba8d9b32e246bb653e1ceee863a7c1e01aea000d80e1c01afd"),
    "b4c": ("docs/ex1-b4c.md", "8cdb8e3e1ad70a5d88cb3ee9989a3d4cc416846291644afc90de80d29a53e465"),
    "b6m": ("docs/ex1-b6m.md", "5a23bda80b0d78e56df80b4203cd796420f3cd8a000e3dc800bef38e0257b736"),
    "b2x": ("docs/ex1-b2x.md", "f9e9b88b173715fc148c53b9bef8ab358c4d21c8bcd0fa5596ae157cf256457a"),
    "mlt": ("docs/ex1-mlt.md", "f8d0618d942e7596f5b23ceb68bb2b6bb1c02164c4d8f8f770746d7f8248ef7d"),
    "b3c": ("docs/ex1-b3c.md", "3fd88e686048e430b61c92b51438a20029f6c3bdd8c2e7b6633303ec537f6325"),
    "grd": ("docs/ex1-grd.md", "e85e20ba81d9e6afa9af3ffb67a819b9a71012a19fcb3a652b18046702a3ac25"),
    "efs": ("docs/ex1-efs.md", "295b7c045f9976a12eab06418cdf0a433515d90bdc49f1b3766c44dc48ab0729"),
    "am": ("docs/ex1-am.md", "01f5c8b264aa2f2588d6ba02e38b8f50a76f1b5b600751116f668a204fb5fc0d"),
    "lvl": ("docs/ex1-lvl.md", "3366f90ed7ca6bb4527f276ab2c489b61d68ffdd245858c194bc41489e6236ad"),
    "inv": ("docs/ex1-inv.md", "7a7098d7ff111ee913107e4641ab57038afb9ffaada5a0971b0b51120da8d025"),
    "sas": ("docs/ex1-sas.md", "0fbc934d0d214d48be09b53f586543f8db473212d5c593a3943c14d4203d7cd3"),
}
# The private input build/experiments/ex1.json, fixed with the protocols (each names its SHA-256).
INPUTS_SHA256 = "b4977c756eea1812e1ee7e245911f2d4cafe58c213398dabd418a61e9912c0fb"
PLAYER_REF = 0x14
WAIT_AFTER_OPEN = 2000
WAIT_AFTER_LOAD = 30000     # CF1's, DM1's and CF4's wait after a cell load (design 7 and before; design 8: LOAD_WAITS)
# Design 8: the wait after a cell load or a move of the player, by platform, then the plugin's snapshot, which the
# harness confirms with its retries (CF9 version 2's gate). Linux's B6M (design 5) met loads of 31 to 36 s: the
# console's key went out of step at 30 s and every later read was lost; the snapshot's retry puts it back in step.
# Second commit, before any macOS run of design 8: macOS 60 s too (an MLT launch of design 7 lost every read after
# its sixth move of 24, the same way); a key lost in a load would otherwise type the gate's characters into the world.
LOAD_WAITS = dict(macos=60000, linux=60000, windows=120000)
LOAD_GATE = "snapshot"
WAIT_AFTER_CONSOLE = 3000
WAIT_PER_CALL = 2500        # the slowest probe call seen on the benches, per call of a block
WAIT_SETTLE = 5000          # after the console's last position: a fall of at most LIFT
WAIT_AT_END = 10000
BLOCK = 8                   # probe calls in one block (one mark)
CELL_HEALTH = 5000          # DM1's: the player's health raised before the loads (no god mode)
LIFT = 128.0                # the console's height above the higher of the engine's two diagonal heights (design 2)
# Tolerances and minimums (the protocols).
Z_TOL = 4.0                 # a settled height agrees with a candidate within this
Z_SEP = 16.0                # two candidates are told apart at a point when they differ by at least this
XY_TOL = 2.0                # the read x and y of a judged point are within this of the console's
POS_TOL = 0.5               # a placed reference's read position against its record's
GLOBAL_ABS, GLOBAL_REL = 1e-3, 1e-5
WEIGHT_ABS, WEIGHT_REL = 0.01, 1e-5
MIN = dict(land_points=6, land_vertices=12, land_quads=12, borders=6, flags=12, flag_class=6, xesp=14, xesp_separating=4,
           xesp_opposite=2, globals=20, positions=12, actors=4, av_pairs=20, attributes=24, containers=4,
           entry_loads=5, entry_reads=30, chance_trials=20, alias_one_row=6, alias_other=4, global_sets=12,
           toggles=20, b2x_attributes=12, b2x_clear_attributes=7, b2x_actors=6, b2l_actors=4, b2l_carried=2,
           collections=8, actor_positions=12, cond_47=6, cond_56=8, cond_58=8, cond_59=8, cond_72=4, cond_14=9, mlt_targets=12, loc_cells=8,
           start_quests=30, start_alive=40, start_persistent_in=20, inv_weights=5, lvl_cases=6, lvl_draws=50, am_direct=6, am_lvlm=8, am_bases=3, efs_has=8, efs_controls=8, grid_stops=8, grid_near=4, grid_far=4, grid_reads=60, persistent_reads=20, persistent_in=6)
GRID_CANDIDATES = (1, 2, 3, 4)   # design 9: the load window's half-width in squares the grid rule's caller names
SQUARE = 4096.0
HOP_MAX = 3        # design 11: squares between two console positions of the player on GRD's way to its row
MOVED_MIN = 2048   # design 11: units the player's read must move after the first load and the first hop, or the run stops
COND_FUNCTIONS = (47, 56, 58, 59, 72, 14)
AGILITY, ENDURANCE, HEALTH_AV, ACTION_POINTS = 0x2C7, 0x2C4, 0x2D4, 0x2D5
AUTO_STATS = 0x10           # the base's ACBS flag the plus-four hypothesis splits on (design 4, from B2R's reads)
MOVETO = re.compile(r"player\.moveto ([0-9a-f]{8})")
CHANCE_Z = 2.576            # the two-sided 99% band of a binomial fraction (normal approximation)
LAND_CANDIDATES = ("swne", "nwse", "units4", "units16", "north", "east", "colfirst", "stream", "spacing124")
SAFE_FUNCTIONS = ("open", "player", "mark", "ask", "refinfo", "globalvalue", "level", "values", "inventory", "holds",
                  "aliasref", "setglobal", "aliascollection", "running", "stage", "stagedone", "deadref")
GLOBAL_STEP = 7             # XGC: each non-constant global is set to its stored value (whole part) plus this
ALIAS_RULES = {1: "quest_alias_location_ref_v1", 2: "quest_alias_location_ref_placed_v1",
               3: "quest_alias_location_ref_distinct_v1", 4: "quest_alias_unique_actor_ref_v1"}
TOGGLE = re.compile(r"[0-9a-f]{8}\.(disable|enable)")
SAFE_ASK = ("sex", "keyword", "cell", "location")
PLUGINS = ("Fallout4.esm", "DLCRobot.esm", "DLCworkshop01.esm", "DLCCoast.esm", "DLCworkshop02.esm",
           "DLCworkshop03.esm", "DLCNukaWorld.esm")
RULES = dict(
    mlt=("world_moveto_target_v1", "world_location_native_v1"),
    b4c=("cond_fn_47_item_count_v1", "cond_fn_56_quest_running_v1", "cond_fn_58_quest_stage_v1",
         "cond_fn_59_stage_done_v1", "cond_fn_72_reference_base_v1", "cond_fn_14_actor_value_v1"),
    b6m=("npc_leveled_entry_seeded_pick_v1", "npc_leveled_item_chance_none_seeded_v1",
         "quest_collection_alias_location_refs_v1", "world_actor_placed_position_v1"),
    b2x=("av_npc_attributes_plus_four_v1", "hyp_attr_flag_clear_floor_one", "hyp_action_points_agility",
         "hyp_health_flag_clear_listed", "hyp_health_same_level_endurance", "inventory_outfit_worn_v1",
         "npc_default_outfit_worn_v1", "inventory_carried_weight_v1"),
    b3c=("quest_alias_location_ref_v1", "quest_alias_location_ref_placed_v1", "quest_alias_location_ref_distinct_v1",
         "quest_alias_unique_actor_ref_v1", "xesp_script_change_propagates_v1", "vm_global_runtime_value_v1"),
    b1=("land_vhgt_row_accumulation_v1", "land_vhgt_units_8_v1", "land_grid_origin_southwest_v1",
        "land_grid_spacing_128_v1", "land_quad_diagonal_sw_ne_v1", "land_quad_diagonal_nw_se_v1",
        "play_cast_settles_on_ground_v1", "world_cell_natives_v1", "world_placed_position_v1"),
    b2=("inventory_unopened_container_counts_v1", "inventory_start_records_v1", "inventory_outfit_worn_v1",
        "inventory_carried_weight_v1", "npc_default_outfit_worn_v1", "av_base_records_v1",
        "av_npc_attributes_plus_four_v1", "av_level_record_v1", "vm_player_base_object_v1", "vm_keyword_records_v1"),
    b3=("vm_host_is_disabled_flag_v1", "vm_host_is_disabled_chain_v1", "xesp_child_follows_parent_v1",
        "xesp_initial_state_chain_v1", "xesp_flag_bit0_opposite_v1", "xesp_child_own_flag_ignored_v1",
        "vm_host_global_fltv_v1", "world_position_natives_v1"),
    b6=("npc_leveled_entry_seeded_pick_v1", "npc_leveled_item_chance_none_seeded_v1"),
    grd=("quest_start_game_enabled_v1", "world_load_exterior_grid_v1", "world_persistent_refs_drawn_in_square_v1"),
    sas=("damage_alive_at_start_v1", "world_persistent_refs_drawn_in_square_v1"),
    lvl=("inventory_leveled_list_v1",),
    amd=("inventory_weapon_ammo_use_all_untemplated_v1", "inventory_weapon_ammo_two_draws_v1",
         "inventory_leveled_max_count_first_forms_v1"),
    amo=("inventory_weapon_ammo_actor_own_v1",),
    efs=("effect_start_effects_v1",),
    inv=("inventory_item_natives_v1", "inventory_equip_natives_v1", "inventory_carried_weight_v1",
         "inventory_set_by_caller_v1"),
)
NATIVE_ROLES = ("misc", "armour_a", "armour_b", "armour_unheld", "weapon_a", "weapon_b")
WAIT_AFTER_NATIVES = 60000   # IT1's (120 s for its two calls), per call
MS_PER_DRAW, DRAW_MARGIN_MS, WAIT_AFTER_SETLEVEL = 250, 5000, 1500   # IT1's
# Design 15 (AMD, AMO): AM2's cases (its private input, never run); the waits per draw and per placed actor are this
# bench's (Linux draws took 0.07 s each in design 14, Windows placed an actor every 1.23 s in AM1), not AM2's.
AM_MS_PER_DRAW, AM_MS_PER_PLACED, AM_DRAWS, AM_PLACED = 120, 2000, 200, 100
WEIGHT_KINDS = ("MISC", "KEYM", "BOOK", "NOTE", "AMMO", "ARMO", "ALCH")
ROLE = re.compile(r"[a-z][a-z0-9_]{0,31}")
EDID = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,99}")
PROBE_CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "osp_[0-9a-f]{32}"(.*)')
SETPOS = re.compile(r"player\.setpos [xyz] -?[0-9]+(?:\.[0-9]+)?")


# ---------------------------------------------------------------------------------------------------- the land

def grid_index(cell, x, y):
    """(u, v): the point's place in the cell's vertex grid (columns from the west edge, rows from the south)."""
    gx, gy = cell["grid"]
    return (x - 4096.0 * gx) / 128.0, (y - 4096.0 * gy) / 128.0


def height(h, r, c):
    """The engine's height of vertex (row r, column c); rows and columns -1 and 33 are the neighbours' ring."""
    return h[r + 1][c + 1]


def _tri(h, u, v, diagonal):
    i, j = min(int(math.floor(u)), 31), min(int(math.floor(v)), 31)
    fu, fv = u - i, v - j
    h00, h10, h01, h11 = h(j, i), h(j, i + 1), h(j + 1, i), h(j + 1, i + 1)
    if diagonal == "swne":
        if fu >= fv:
            return h00 + fu * (h10 - h00) + fv * (h11 - h10)
        return h00 + fv * (h01 - h00) + fu * (h11 - h01)
    if fu + fv <= 1.0:
        return h00 + fu * (h10 - h00) + fv * (h01 - h00)
    return h11 + (1.0 - fu) * (h01 - h11) + (1.0 - fv) * (h10 - h11)


def raw_bytes(cell):
    """(offset, b): the stored offset (with the first byte) and the 33 x 33 signed bytes the engine's heights imply
    under row accumulation and units of 8 (b[0][0] folded into the offset)."""
    h = lambda r, c: height(cell["heights"], r, c) / 8.0
    b = [[0.0] * 33 for _ in range(33)]
    for r in range(33):
        for c in range(33):
            if c:
                b[r][c] = h(r, c) - h(r, c - 1)
            elif r:
                b[r][0] = h(r, 0) - h(r - 1, 0)
    return h(0, 0), b


def alternative_grid(cell, name):
    """A 33 x 33 height function (row, column) for an alternative reading of the same stored bytes."""
    base = lambda r, c: height(cell["heights"], r, c)
    if name in ("swne", "nwse", "spacing124"):
        return base
    if name == "units4":
        return lambda r, c: base(r, c) / 2.0
    if name == "units16":
        return lambda r, c: base(r, c) * 2.0
    if name == "north":
        return lambda r, c: base(32 - r, c)
    if name == "east":
        return lambda r, c: base(r, 32 - c)
    off, b = raw_bytes(cell)
    if name == "colfirst":
        # the first row's bytes accumulate along the row, then each column's bytes down the column
        top = [off + sum(b[0][1:k + 1]) for k in range(33)]
        return lambda r, c: 8.0 * (top[c] + sum(b[m][c] for m in range(1, r + 1)))
    if name == "stream":
        # one running sum over the stored order, never reset at a row
        flat, acc = [], off
        for r in range(33):
            for c in range(33):
                if r or c:
                    acc += b[r][c]
                flat.append(acc)
        return lambda r, c: 8.0 * flat[33 * r + c]
    raise ValueError(name)


def land_candidates(cell, x, y):
    """Every candidate height at (x, y) of a point inside the cell: the two diagonals of the engine's heights and,
    for each alternative reading, the nearer of its two diagonals' heights (so an alternative is never told apart by
    the diagonal alone)."""
    u, v = grid_index(cell, x, y)
    if not (0.0 <= u <= 32.0 and 0.0 <= v <= 32.0):
        raise ValueError("a land point outside its cell")
    out = {}
    for name in LAND_CANDIDATES:
        g = alternative_grid(cell, name)
        if name in ("swne", "nwse"):
            out[name] = _tri(g, u, v, name)
            continue
        uu, vv = (u * 128.0 / (4096.0 / 33.0), v * 128.0 / (4096.0 / 33.0)) if name == "spacing124" else (u, v)
        uu, vv = min(uu, 32.0), min(vv, 32.0)
        out[name] = (_tri(g, uu, vv, "swne"), _tri(g, uu, vv, "nwse"))
    return out


def candidate_values(c):
    return [x for v in c.values() for x in (v if isinstance(v, tuple) else (v,))]


def lift_height(cell, x, y):
    """Design 2: LIFT above the higher of the engine's two diagonals. Design 1 set the player above the highest of
    every candidate (up to about twice the ground height with the 16-unit reading) and the repeated falls ended the
    character in the first macOS run. An alternative above this height can still be the game's ground: the player
    then rests on it (counted for the alternative) or does not rest at the engine's height (counted against the
    rule); it is never counted for the rule (docs/ex1-b1.md)."""
    c = land_candidates(cell, x, y)
    return max(c["swne"], c["nwse"]) + LIFT


# ---------------------------------------------------------------------------------------------------- inputs

def _ident(value, what):
    if type(value) is not int or not 0 < value <= 0xFFFFFF:
        raise ValueError(f"ex1.json: {what} needs an ID within its plugin (1 to 0xFFFFFF)")
    return value


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _roles(rows, what):
    roles = [r.get("role") for r in rows]
    if not all(isinstance(r, str) and ROLE.fullmatch(r) for r in roles) or len(set(roles)) != len(roles):
        raise ValueError(f"ex1.json: {what} need distinct short roles")


def load_order_id(inputs, ident):
    return (inputs["plugins"][inputs["plugin"]] << 24) | ident


def check_inputs(inputs, part):
    order = inputs.get("plugins")
    if not isinstance(order, dict) or order.get("Fallout4.esm") != 0 or any(
            p not in PLUGINS or type(i) is not int or not 0 <= i < 0xFE for p, i in order.items()):
        raise ValueError("ex1.json: plugins maps each official plugin used to its load-order index (the first is 0)")
    if inputs.get("plugin") != "Fallout4.esm":
        raise ValueError("ex1.json: the records named are in the first master")
    if not EDID.fullmatch(inputs.get("health", "")):
        raise ValueError("ex1.json: health names the health actor value for the console")
    _ident(inputs.get("health_av"), "health_av")
    return dict(B2R=check_b2, B3R=check_b3, B6S=check_b6, B1T=check_b1, B1U=check_b1, AQR=check_aqr,
                XGC=check_b3, B2X=check_b2x, B2L=check_b2, AQC=check_aqc, APR=check_apr,
                B6M=lambda x: check_b6(x, "b6m"), B4C=check_b4c, MLT=check_mlt, MLR=check_mlt, QSR=check_qsr, SAS=check_sas, INV=check_inv, LVL=check_lvl,
                AMD=lambda x: check_am(x, "AMD"), AMO=lambda x: check_am(x, "AMO"), EFS=check_efs,
                GRD=check_grd, GRU=check_grd)[part](inputs)


def check_mlt(inputs):
    s = inputs.get("mlt") or {}
    stops = s.get("stops") or []
    if not stops:
        raise ValueError("ex1.json: MLT needs its stops")
    _roles(stops, "MLT stops")
    _ident(s.get("world_xlcn"), "the main worldspace's location")
    for t in stops:
        _ident(t.get("ref"), t["role"]); _ident(t.get("cell"), t["role"])
        if t.get("xlcn") is not None:
            _ident(t["xlcn"], t["role"])
        if not isinstance(t.get("interior"), bool):
            raise ValueError(f"ex1.json: {t['role']}: whether the stop is an interior")
        if not isinstance(t.get("pos"), list) or len(t["pos"]) != 3 or not all(_number(x) for x in t["pos"]):
            raise ValueError(f"ex1.json: {t['role']}: the marker's stored position")
    if len({t["ref"] for t in stops}) != len(stops):
        raise ValueError("ex1.json: MLT stops name distinct markers")
    return inputs


def check_qsr(inputs):
    rows = inputs.get("qsr") or []
    _roles(rows, "QSR quests")
    for q in rows:
        _ident(q.get("quest"), q["role"])
        if not isinstance(q.get("flagged"), bool):
            raise ValueError(f"ex1.json: {q['role']}: whether the quest's DNAM carries bit 0")
    if sum(q["flagged"] for q in rows) < MIN["start_quests"] or len({q["quest"] for q in rows}) != len(rows):
        raise ValueError("ex1.json: QSR names distinct quests, at least the minimum of them flagged")
    return inputs


def check_sas(inputs):
    """Design 12: placed actors read at the save's place (with and without header flag 0x200), then B1's first cell
    loaded and persistent placed references read (stored square within the window, or 3 to 4 squares away)."""
    s = inputs.get("sas") or {}
    actors, pers = s.get("actors") or [], s.get("persistent") or []
    _roles(actors + pers, "SAS rows")
    for a in actors:
        _ident(a.get("ref"), a["role"])
        if not isinstance(a.get("dead_flag"), bool):
            raise ValueError(f"ex1.json: {a['role']}: whether the record carries header flag 0x200")
    if not EDID.fullmatch(s.get("coc", "")):
        raise ValueError("ex1.json: SAS needs its cell's console name")
    _ident(s.get("coc_cell"), "SAS's cell")
    sq = s.get("coc_square")
    if not (isinstance(sq, list) and len(sq) == 2 and all(type(x) is int for x in sq)):
        raise ValueError("ex1.json: SAS's cell square")
    for p in pers:
        _ident(p.get("ref"), p["role"])
        if p.get("kind") not in ("in", "ring") or not isinstance(p.get("disabled"), bool) or not (
                isinstance(p.get("square"), list) and len(p["square"]) == 2):
            raise ValueError(f"ex1.json: {p['role']}: kind (in or ring), initially disabled, stored square")
        d = max(abs(p["square"][0] - sq[0]), abs(p["square"][1] - sq[1]))
        if (p["kind"] == "in") != (d <= 2) or d > 4:
            raise ValueError(f"ex1.json: {p['role']}: its square does not match its kind")
    if sum(not a["dead_flag"] for a in actors) < MIN["start_alive"] or \
            sum(p["kind"] == "in" and not p["disabled"] for p in pers) < MIN["start_persistent_in"] or \
            len({x["ref"] for x in actors + pers}) != len(actors + pers):
        raise ValueError("ex1.json: SAS names distinct references, at least the minimum of each kind")
    return inputs


def check_inv(inputs):
    """Design 13: IT1's natives (a container base and six items) and weight rows (an item of a kind whose weight the
    rule reads, its record weight and the count the console adds)."""
    s = inputs.get("inv") or {}
    n, rows = s.get("natives") or {}, s.get("weights") or []
    for r in ("holder",) + NATIVE_ROLES:
        _ident(n.get(r), f"INV's natives {r}")
    _roles(rows, "INV weight rows")
    for w in rows:
        _ident(w.get("item"), w["role"])
        if w.get("kind") not in WEIGHT_KINDS or not _number(w.get("weight")) or not w["weight"] > 0 or \
                type(w.get("count")) is not int or not 1 <= w["count"] <= 10:
            raise ValueError(f"ex1.json: {w['role']}: a kind the weight rule reads, its weight and a count of 1 to 10")
    items = [w["item"] for w in rows]
    if len(rows) < MIN["inv_weights"] or len(set(items)) != len(items) or set(items) & {n[r] for r in NATIVE_ROLES}:
        raise ValueError("ex1.json: INV names distinct weight items, none of the natives' items, at least the minimum")
    return inputs


def check_lvl(inputs):
    """Design 14: IT1's leveled-list cases inside the rule's determined scope (lists, items, cases, the holder base),
    the cases drawn again at a second player level, the draws per call."""
    s = inputs.get("lvl") or {}
    _ident(s.get("holder"), "LVL's holder")
    lists, items, cases = s.get("lists") or {}, s.get("items") or {}, s.get("cases") or []
    for role, it in items.items():
        _ident(it.get("id"), f"LVL item {role}")
    for role, l in lists.items():
        _ident(l.get("id"), f"LVL list {role}")
        if 0 < (l.get("lvld") or 0) < 100 or l.get("lvlm") or l.get("lvlg") or l.get("llkc") or l.get("lvsg") or \
                l.get("onam") or any(e.get("b10") for e in l["entries"]):
            raise ValueError(f"ex1.json: LVL list {role} lies outside the rule's determined scope")
        for e in l["entries"]:
            if (e.get("item") not in items) if "item" in e else (e.get("list") not in lists):
                raise ValueError(f"ex1.json: LVL list {role} names an entry the input does not hold")
    for c in cases:
        if c.get("list") not in lists or type(c.get("count")) is not int or not 1 <= c["count"] <= 10:
            raise ValueError("ex1.json: LVL case: a list of the input and a count of 1 to 10")
    roles = {c["role"] for c in cases}
    if len(cases) < MIN["lvl_cases"] or len(roles) != len(cases) or not set(s.get("level_cases") or []) <= roles or \
            type(s.get("draws")) is not int or not MIN["lvl_draws"] <= s["draws"] <= 200 or \
            type(s.get("level")) is not int or not 2 <= s["level"] <= 100:
        raise ValueError("ex1.json: LVL's cases, level cases, draws and second level")
    return inputs


def check_am(inputs, part):
    """Design 15: AM2's private input (docs/am2.md, its own shape check) under `am2`; AMD draws its direct, listed and
    maximum-count cases, AMO places actors of its bases (each unaggressive, in no faction hostile to the player's,
    without script or template flags: AM2's own conditions, checked again by the safety check)."""
    import am2_design
    s = inputs.get("am2")
    if not isinstance(s, dict):
        raise ValueError("ex1.json: AMD and AMO need AM2's input under am2")
    am2_design.check_inputs(s)
    direct = [c for c in s["ammo_cases"] if c["kind"] in ("direct", "listed") and "A" in c["part"]]
    own = [c for c in s["ammo_cases"] if c["kind"] == "start_actor"]
    if part == "AMD" and (len(direct) < MIN["am_direct"] or len(s["lvlm_cases"]) < MIN["am_lvlm"]):
        raise ValueError("ex1.json: AMD needs at least the minimum of direct or listed cases and of maximum-count lists")
    if part == "AMO" and len({c["actor"] for c in own}) < MIN["am_bases"]:
        raise ValueError("ex1.json: AMO needs at least the minimum of actor bases")
    return inputs


def check_efs(inputs):
    """Design 16: rows of (holder, magic effect, expected 0 or 1, where read): the player at the save's place, placed
    actors of a cell after its load; B4C's scratch global and sentinel carry the reads. Design 17: each actor row names
    its cell (form ID and editor ID), several cells in turn."""
    s = inputs.get("efs") or {}
    if not (inputs.get("b4c") or {}).get("scratch"):
        raise ValueError("ex1.json: EFS reads through B4C's scratch global")
    rows = s.get("rows") or []
    _roles(rows, "EFS rows")
    for r in rows:
        if r.get("ref") != "player":
            _ident(r.get("ref"), r["role"])
        _ident(r.get("mgef"), r["role"])
        if r.get("expect") not in (0, 1) or r.get("at") not in ("save", "cell") or (r["at"] == "save") != (r["ref"] == "player"):
            raise ValueError(f"ex1.json: {r['role']}: expect 0 or 1, the player at the save's place, actors in the cell")
        if r["at"] == "cell":
            _ident(r.get("cell"), r["role"])
            if not isinstance(r.get("coc"), str) or not re.fullmatch(r"[a-z][a-z0-9_]{0,99}", r["coc"].casefold()):
                raise ValueError(f"ex1.json: {r['role']}: an actor row names its cell by editor ID")
    if sum(r["expect"] for r in rows) < MIN["efs_has"] or sum(1 - r["expect"] for r in rows) < MIN["efs_controls"]:
        raise ValueError("ex1.json: EFS needs at least the minimum of effects expected and of controls")
    return inputs


def efs_expression(inputs, r):
    who = "player" if r["ref"] == "player" else f"{load_order_id(inputs, r['ref']):08x}"
    return f"{who}.hasmagiceffect {load_order_id(inputs, r['mgef']):08x}"


def efs_commands(inputs):
    s = inputs.get("efs") or {}
    if not s:
        return set()
    b = inputs["b4c"]
    g = b["scratch"]["edid"].casefold()
    return {f"set {g} to {b['sentinel']}"} | {f"set {g} to {efs_expression(inputs, r)}" for r in s["rows"]}


def check_grd(inputs):
    s = inputs.get("grd") or {}
    if s.get("grid_n") not in GRID_CANDIDATES:
        raise ValueError("ex1.json: GRD needs the INI's grid half-width")
    stops, targets, pers = s.get("stops") or [], s.get("targets") or [], s.get("persistent") or []
    _roles(stops, "GRD stops"); _roles(targets + pers, "GRD targets")
    def square(v, what):
        if not (isinstance(v, list) and len(v) == 2 and all(type(x) is int for x in v)):
            raise ValueError(f"ex1.json: {what}: its grid square")
    for t in stops:
        square(t.get("square"), t["role"]); _ident(t.get("cell"), t["role"])
        if t.get("leg") not in ("out", "back") or not all(map(_number, (t.get("x"), t.get("y"), t.get("z")))):
            raise ValueError(f"ex1.json: {t['role']}: its leg and console position")
        if [math.floor(t["x"] / SQUARE), math.floor(t["y"] / SQUARE)] != t["square"]:
            raise ValueError(f"ex1.json: {t['role']}: the position lies outside its square")
    for t in targets + pers:
        _ident(t.get("ref"), t["role"]); square(t.get("square"), t["role"])
        if not isinstance(t.get("pos"), list) or len(t["pos"]) != 3 or not all(map(_number, t["pos"])):
            raise ValueError(f"ex1.json: {t['role']}: the stored position")
        if [math.floor(t["pos"][0] / SQUARE), math.floor(t["pos"][1] / SQUARE)] != t["square"]:
            raise ValueError(f"ex1.json: {t['role']}: the stored position lies outside its square")
    for t in pers:
        if not isinstance(t.get("disabled"), bool):
            raise ValueError(f"ex1.json: {t['role']}: whether it is initially disabled")
    for key, first in (("start", stops[:1]), ("start_reverse", stops[-1:])):
        a = s.get(key) or {}
        if not EDID.fullmatch(a.get("coc", "")) or not first:
            raise ValueError(f"ex1.json: GRD's {key} needs its cell's console name")
        _ident(a.get("coc_cell"), key); square(a.get("coc_square"), key)
        prev = a["coc_square"]
        for h in a.get("hops") or []:
            square(h.get("square"), key); _ident(h.get("cell"), key)
            if not all(map(_number, (h.get("x"), h.get("y"), h.get("z")))) or \
                    [math.floor(h["x"] / SQUARE), math.floor(h["y"] / SQUARE)] != h["square"]:
                raise ValueError(f"ex1.json: {key}: a hop's console position lies outside its square")
            if max(abs(h["square"][0] - prev[0]), abs(h["square"][1] - prev[1])) > HOP_MAX:
                raise ValueError(f"ex1.json: {key}: a hop longer than {HOP_MAX} squares")
            prev = h["square"]
        if not a.get("hops") or max(abs(first[0]["square"][0] - prev[0]), abs(first[0]["square"][1] - prev[1])) > HOP_MAX:
            raise ValueError(f"ex1.json: {key}: the first stop lies more than {HOP_MAX} squares from the last hop")
    if sum(t["leg"] == "out" for t in stops) < MIN["grid_stops"] or len({t["ref"] for t in targets + pers}) != len(targets + pers):
        raise ValueError("ex1.json: GRD needs its stops out and distinct targets")
    return inputs


def check_b4c(inputs):
    s = inputs.get("b4c") or {}
    if not EDID.fullmatch((s.get("scratch") or {}).get("edid", "")) or type(s.get("sentinel")) is not int:
        raise ValueError("ex1.json: B4C's scratch global (editor ID and id) and its sentinel")
    _ident(s["scratch"].get("id"), "the scratch global")
    rows = s.get("rows") or []
    _roles(rows, "condition reads")
    need = {47: "item", 56: "quest", 58: "quest", 59: "quest", 72: "base", 14: "av"}
    for r in rows:
        if r.get("fn") not in need:
            raise ValueError(f"ex1.json: {r['role']}: a condition function of design 6")
        _ident(r.get(need[r["fn"]]), r["role"])
        if r["fn"] == 59 and type(r.get("stage")) is not int:
            raise ValueError(f"ex1.json: {r['role']}: the stage")
        if r["fn"] == 14 and not EDID.fullmatch(r.get("av_edid", "")):
            raise ValueError(f"ex1.json: {r['role']}: the actor value's editor ID")
    return inputs


def b4c_expression(inputs, r):
    """The console's expression of one B4C row (closed pattern `set` in tools/experiment_core.py)."""
    f = lambda x: f"{load_order_id(inputs, x):08x}"
    pre = "player." if r.get("prefix") else ""
    return {47: lambda: f"player.getitemcount {f(r.get('item', 0))}", 56: lambda: f"{pre}getquestrunning {f(r.get('quest', 0))}",
            58: lambda: f"{pre}getstage {f(r.get('quest', 0))}", 59: lambda: f"getstagedone {f(r.get('quest', 0))} {r.get('stage')}",
            72: lambda: f"player.getisid {f(r.get('base', 0))}", 14: lambda: f"player.getvalue {r.get('av_edid', '').casefold()}"}[r["fn"]]()


def b4c_commands(inputs):
    """Every `set` command B4C may type: the sentinel and one per row, all into the input's scratch global."""
    s = inputs.get("b4c") or {}
    if not s:
        return set()
    g = s["scratch"]["edid"].casefold()
    return {f"set {g} to {s['sentinel']}"} | {f"set {g} to {b4c_expression(inputs, r)}" for r in s["rows"]}


def check_aqc(inputs):
    rows = inputs.get("aqc") or []
    _roles(rows, "collection aliases")
    for a in rows:
        _ident(a.get("quest"), a["role"])
        if type(a.get("alias")) is not int or not isinstance(a.get("predict"), list):
            raise ValueError(f"ex1.json: {a['role']}: the alias id and the predicted references")
        for f in a["predict"]:
            _ident(f, a["role"])
    return inputs


def check_apr(inputs):
    rows = inputs.get("apr") or []
    _roles(rows, "placed actors")
    for a in rows:
        _ident(a.get("ref"), a["role"])
        if not isinstance(a.get("pos"), list) or len(a["pos"]) != 3 or not all(_number(x) for x in a["pos"]):
            raise ValueError(f"ex1.json: {a['role']}: the stored position")
    return inputs


def check_b2x(inputs):
    rows = inputs.get("b2x") or []
    _roles(rows, "B2X actors")
    if len(rows) < MIN["b2x_actors"]:
        raise ValueError("ex1.json: too few B2X actors")
    for a in rows:
        _ident(a.get("ref"), a["role"])
        if a.get("acbs_flags", 0) & 0x80 or type(a.get("level")) is not int:
            raise ValueError(f"ex1.json: {a['role']}: a base with bit 7 clear and its level")
        avs = {v["av"] for v in a.get("values", [])}
        if not {AGILITY, ENDURANCE, HEALTH_AV, ACTION_POINTS} <= avs or not all(_number(v["listed"]) for v in a["values"]):
            raise ValueError(f"ex1.json: {a['role']}: the listed attributes, health and action points")
    return inputs


def check_aqr(inputs):
    rows = inputs.get("aqr") or []
    _roles(rows, "aliases")
    for a in rows:
        _ident(a.get("quest"), a["role"])
        if type(a.get("alias")) is not int or not 0 <= a["alias"] < 1 << 16 or a.get("rule") not in ALIAS_RULES:
            raise ValueError(f"ex1.json: {a['role']}: an alias ID and a rule 1 to 4")
        if a.get("predict") != 0:
            _ident(a.get("predict"), a["role"])
    return inputs


def check_b3(inputs):
    s = inputs.get("b3r") or {}
    flags, xesp, globs = s.get("flag_refs", []), s.get("xesp", []), s.get("globals", [])
    _roles(flags, "flag references"); _roles(xesp, "enable-parent children"); _roles(globs, "globals")
    for f in flags:
        _ident(f.get("ref"), f["role"])
        if f.get("flag") not in (0, 1) or len(f.get("pos") or []) != 3 or not all(map(_number, f["pos"])):
            raise ValueError(f"ex1.json: {f['role']}: flag 0 or 1 and its record's position")
    if sum(f["flag"] for f in flags) < MIN["flag_class"] or sum(1 - f["flag"] for f in flags) < MIN["flag_class"]:
        raise ValueError("ex1.json: too few references of one flag class")
    for x in xesp:
        _ident(x.get("ref"), x["role"]); _ident(x.get("parent"), x["role"])
        if any(x.get(k) not in (0, 1) for k in ("parent_flag", "opposite", "own_flag")):
            raise ValueError(f"ex1.json: {x['role']}: parent_flag, opposite and own_flag are 0 or 1")
        if (x["xesp_flags"] & 1) != x["opposite"]:
            raise ValueError(f"ex1.json: {x['role']}: opposite is bit 0 of the stored flags")
    sep = [x for x in xesp if (x["parent_flag"] ^ x["opposite"]) != x["own_flag"]]
    if len(sep) < MIN["xesp_separating"] or sum(x["opposite"] for x in xesp) < MIN["xesp_opposite"]:
        raise ValueError("ex1.json: too few children that tell the chain from their own flag")
    for g in globs:
        _ident(g.get("id"), g["role"])
        if not _number(g.get("fltv")) or g.get("constant") not in (0, 1):
            raise ValueError(f"ex1.json: {g['role']}: its stored value and constant flag")
    return inputs


def check_b2(inputs):
    s = inputs.get("b2r") or {}
    p, conts, acts = s.get("player") or {}, s.get("containers", []), s.get("actors", [])
    if p.get("ref") != PLAYER_REF or not isinstance(p.get("base"), int):
        raise ValueError("ex1.json: the player's reference and base")
    _roles(conts, "containers"); _roles(acts, "actors")
    if len(conts) < MIN["containers"] or len(acts) < MIN["actors"]:
        raise ValueError("ex1.json: too few containers or actors")
    for c in conts:
        _ident(c.get("ref"), c["role"]); _ident(c.get("absent"), c["role"])
        if not c.get("fixed") or any(type(e.get("count")) is not int or e["count"] < 1 for e in c["fixed"]):
            raise ValueError(f"ex1.json: {c['role']}: its record's fixed entries with counts")
        if c["absent"] in {e["id"] for e in c["fixed"]}:
            raise ValueError(f"ex1.json: {c['role']}: the absent item is listed")
    for a in acts:
        _ident(a.get("ref"), a["role"])
        if a.get("acbs_flags", 0) & 0x80 or type(a.get("level")) is not int:
            raise ValueError(f"ex1.json: {a['role']}: an untemplated base with bit 7 clear and its level")
        if not a.get("attrs") or not a.get("outfit"):
            raise ValueError(f"ex1.json: {a['role']}: listed actor values and outfit armours")
        for k in ("kw_race", "kw_neither"):
            _ident(a.get(k), a["role"])
    if not isinstance(s.get("weights"), dict):
        raise ValueError("ex1.json: the item weight table")
    return inputs


def check_b6(inputs, key="b6s"):
    s = inputs.get(key) or {}
    if not EDID.fullmatch(s.get("coc", "")):
        raise ValueError("ex1.json: the cell B6S loads")
    _ident(s.get("cell"), "the B6S cell")
    acts = s.get("actors", [])
    _roles(acts, "B6S actors")
    if not acts:
        raise ValueError("ex1.json: B6S needs its actors")
    for a in acts:
        _ident(a.get("ref"), a["role"])
    return inputs


def check_b1(inputs):
    s = inputs.get("b1t") or {}
    cells, points = s.get("cells", []), s.get("points", [])
    _roles(cells, "land cells"); _roles(points, "land points")
    by = {c["role"]: c for c in cells}
    for c in cells:
        if not EDID.fullmatch(c.get("coc", "")) or len(c.get("grid") or []) != 2:
            raise ValueError(f"ex1.json: {c['role']}: its console name and grid square")
        _ident(c.get("cell"), c["role"])
        h = c.get("heights")
        if not (isinstance(h, list) and len(h) == 35 and all(len(row) == 35 and all(map(_number, row)) for row in h)):
            raise ValueError(f"ex1.json: {c['role']}: 35 x 35 heights (the cell's vertices and the neighbours' ring)")
    for p in points:
        c = by.get(p.get("cell"))
        if c is None or p.get("kind") not in ("vertex", "quad", "border") or not all(map(_number, (p.get("x"), p.get("y")))):
            raise ValueError(f"ex1.json: {p.get('role')}: a cell, a kind and a position")
        if p["kind"] == "border":
            _ident(p.get("expect_cell"), p["role"])
            if not _number(p.get("z")):
                raise ValueError(f"ex1.json: {p['role']}: a border point names its console height")
        else:
            land_candidates(c, p["x"], p["y"])
    if sum(p["kind"] == "vertex" for p in points) < MIN["land_vertices"] or sum(
            p["kind"] == "quad" for p in points) < MIN["land_quads"] or sum(p["kind"] == "border" for p in points) < MIN["borders"]:
        raise ValueError("ex1.json: too few land points of a kind")
    return inputs


def design_digest():
    """SHA-256 of the fixed design (constants only, no records; the protocols' pins are not part of it, since each
    protocol names this digest)."""
    text = json.dumps(dict(version=VERSION, parts=PARTS, read_only=READ_ONLY_PARTS,
        waits=[WAIT_AFTER_OPEN, WAIT_AFTER_LOAD, WAIT_AFTER_CONSOLE, WAIT_PER_CALL, WAIT_SETTLE, WAIT_AT_END, BLOCK],
        load_waits=LOAD_WAITS, load_gate=LOAD_GATE,
        cell_health=CELL_HEALTH, lift=LIFT, tolerances=[Z_TOL, Z_SEP, XY_TOL, POS_TOL, GLOBAL_ABS, GLOBAL_REL,
        WEIGHT_ABS, WEIGHT_REL], minimums=MIN, chance_z=CHANCE_Z, land=LAND_CANDIDATES, safe=SAFE_FUNCTIONS,
        safe_ask=SAFE_ASK, rules=RULES, grid=GRID_CANDIDATES, square=SQUARE, hop=HOP_MAX, moved=MOVED_MIN,
        am=[AM_MS_PER_DRAW, AM_MS_PER_PLACED, AM_DRAWS, AM_PLACED]), sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()


# ---------------------------------------------------------------------------------------------------- the steps

class _Builder:
    def __init__(self, inputs, log, load_wait=WAIT_AFTER_LOAD):
        self.inputs, self.log, self.plugin = inputs, log, inputs["plugin"]
        self.text, self.reads, self.pending, self.marks = [], [], 0, 0
        self.load_wait, self.loads = load_wait, 0

    def call(self, function, arguments, **meaning):
        tag = f"k{len(self.reads)}"
        self.text.append(probe_command(function, self.log, tag, arguments))
        self.reads.append(dict(tag=tag, function=function, **meaning))
        self.pending += 1
        if self.pending >= BLOCK:
            self.flush()
        return tag

    def wait(self, milliseconds):
        while milliseconds > 0:
            self.text.append(f"wait {min(60000, milliseconds)}")
            milliseconds -= 60000

    def flush(self, wait=None):
        if not self.pending:
            return
        self.text.append(probe_command("Mark", self.log, f"m{self.marks}"))
        self.marks += 1
        self.wait(wait if wait is not None else max(probe_wait(self.pending + 1), WAIT_PER_CALL * (self.pending + 1)))
        self.pending = 0

    def console(self, *commands, wait=WAIT_AFTER_CONSOLE):
        self.flush()
        self.text += list(commands)
        self.wait(wait)

    def load(self, *commands):
        """A cell load or a move of the player (with the commands of its batch), the platform's wait, then the
        plugin's snapshot (confirmed by the harness's retries, or the run stops) before any probe call (design 8)."""
        self.console(*commands, wait=self.load_wait)
        self.loads += 1
        self.text.append(f"snapshot load-{self.loads}")

    def health(self):
        h = self.inputs["health"]
        self.console(f"player.setav {h} {CELL_HEALTH}", f"player.restoreav {h} 1000000")

    def refill(self):
        return f"player.restoreav {self.inputs['health']} 1000000"

    def assert_moved(self, start, tag, min_units):
        """Design 11: the harness reads the probe's lines for start and tag and stops the run at once when the player's
        position moved less than min_units between them (no console move took effect)."""
        self.flush()
        self.text.append(dict(assert_moved=dict(start=start, tag=tag, min_units=min_units, timeout_ms=60000)))

    def assert_answered(self, tags):
        """Design 12: the harness waits for the probe's lines of these tags and stops the run at once when any is
        missing after the timeout (the probe or the console did not answer)."""
        self.flush()
        self.text.append(dict(assert_answered=dict(tags=list(tags), timeout_ms=60000)))

    def read_health(self, **meaning):
        """The player's health (value, base, percentage) through the probe: recorded, never judged."""
        return self.call("Values", ["player", 0, self.plugin, self.inputs["health_av"]], question="health", **meaning)


def part_b3(b):
    i, s = b.inputs, b.inputs["b3r"]
    for f in s["flag_refs"]:
        b.call("RefInfo", [b.plugin, f["ref"]], question="flag", role=f["role"], expect_ref=load_order_id(i, f["ref"]),
               flag=f["flag"], pos=f["pos"])
    for x in s["xesp"]:
        b.call("RefInfo", [b.plugin, x["parent"]], question="parent", role=x["role"],
               expect_ref=load_order_id(i, x["parent"]), flag=x["parent_flag"], pos=x.get("parent_pos"))
        b.call("RefInfo", [b.plugin, x["ref"]], question="child", role=x["role"], expect_ref=load_order_id(i, x["ref"]),
               parent_flag=x["parent_flag"], opposite=x["opposite"], own_flag=x["own_flag"], pos=x.get("pos"))
    for g in s["globals"]:
        b.call("GlobalValue", [b.plugin, g["id"]], question="global", role=g["role"], fltv=g["fltv"],
               constant=g["constant"])
    b.flush()


def part_aqr(b):
    """Read only: each selected reference alias of a quest that starts with the game, through AliasRef (the quest's
    running flag and stage come in the same line; an alias of a quest not running is not judged)."""
    i = b.inputs
    for a in i["aqr"]:
        b.call("AliasRef", [b.plugin, a["quest"], a["alias"]], question="alias", role=a["role"], rule=a["rule"],
               expect_ref=load_order_id(i, a["predict"]) if a["predict"] else 0)
    b.flush()


def part_xgc(b):
    """The changing part (last of a CHAIN): B3's non-constant globals set through the probe and read back; then
    every enable parent of B3 disabled by the console and parents and children read, then enabled and read."""
    i, s = b.inputs, b.inputs["b3r"]
    for g in s["globals"]:
        if not g["constant"]:
            new = int(g["fltv"]) + GLOBAL_STEP
            b.call("SetGlobal", [b.plugin, g["id"], new], question="setglobal", role=g["role"], fltv=g["fltv"], new=new)
            b.call("GlobalValue", [b.plugin, g["id"]], question="global_after", role=g["role"], new=new)
    b.flush()
    parents = sorted({x["parent"] for x in s["xesp"]})
    for state in ("disable", "enable"):
        b.console(*[f"{load_order_id(i, p):08x}.{state}" for p in parents])
        for x in s["xesp"]:
            b.call("RefInfo", [b.plugin, x["parent"]], question="toggled_parent", role=x["role"], state=state,
                   expect_ref=load_order_id(i, x["parent"]))
            b.call("RefInfo", [b.plugin, x["ref"]], question="toggled_child", role=x["role"], state=state,
                   expect_ref=load_order_id(i, x["ref"]), opposite=x["opposite"], own_flag=x["own_flag"],
                   parent_flag=x["parent_flag"])
        b.flush()


def part_b2x(b):
    """Read only, at the save: B2X's actors (never loaded), level and the listed attributes, health and action
    points (base and value), for the hypotheses protocol B2X fixes."""
    i = b.inputs
    for a in i["b2x"]:
        b.call("RefInfo", [b.plugin, a["ref"]], question="x_ref", role=a["role"], expect_ref=load_order_id(i, a["ref"]))
        b.call("Level", [b.plugin, a["ref"]], question="x_level", role=a["role"], expect_level=a["level"])
        for v in a["values"]:
            b.call("Values", [b.plugin, a["ref"], b.plugin, v["av"]], question="x_av", role=a["role"], av=v["av"],
                   attribute=v["attribute"], listed=v["listed"], flag=int(bool(a["acbs_flags"] & AUTO_STATS)),
                   level=a["level"])
        b.flush()


def part_b2l(b):
    """Last part of a CHAIN (it loads cells): the player is moved to each B2 actor in turn (its cell loads), health
    restored first; then the actor's reference, level, listed values, outfit armours (count and equipped) and
    inventory are read with the actor loaded."""
    i, s = b.inputs, b.inputs["b2r"]
    b.health()
    for a in s["actors"]:
        b.load(b.refill(), f"player.moveto {load_order_id(i, a['ref']):08x}")
        b.call("RefInfo", [b.plugin, a["ref"]], question="l_ref", role=a["role"], expect_ref=load_order_id(i, a["ref"]))
        b.call("Level", [b.plugin, a["ref"]], question="l_level", role=a["role"], expect_level=a["level"])
        for v in a["attrs"]:
            b.call("Values", [b.plugin, a["ref"], b.plugin, v["av"]], question="l_av", role=a["role"], av=v["av"],
                   attribute=v["attribute"], listed=v["race"] + v["base"],
                   flag=int(bool(a["acbs_flags"] & AUTO_STATS)), level=a["level"])
        for o in a["outfit"]:
            b.call("Holds", [b.plugin, a["ref"], b.plugin, o["id"]], question="l_outfit", role=a["role"], item=o["id"])
        b.flush()
        b.call("Inventory", [b.plugin, a["ref"]], question="l_inventory", role=a["role"])
        b.read_health(at=a["role"])
        b.flush()


def part_b2(b):
    i, s = b.inputs, b.inputs["b2r"]
    p = s["player"]
    b.call("RefInfo", [b.plugin, PLAYER_REF], question="player_ref", expect_base=load_order_id(i, p["base"]))
    b.call("Level", ["player", 0], question="player_level", expect_level=p.get("level"))
    for o in p.get("outfit", []):
        b.call("Holds", ["player", 0, b.plugin, o["id"]], question="player_outfit", item=o["id"])
    b.call("Inventory", ["player", 0], question="player_inventory")
    b.flush()
    for c in s["containers"]:
        for e in c["fixed"]:
            b.call("Holds", [b.plugin, c["ref"], b.plugin, e["id"]], question="container_entry", role=c["role"],
                   item=e["id"], count=e["count"])
        b.call("Holds", [b.plugin, c["ref"], b.plugin, c["absent"]], question="container_absent", role=c["role"],
               item=c["absent"], count=0)
        b.flush()
        b.call("Inventory", [b.plugin, c["ref"]], question="container_inventory", role=c["role"])
        b.flush()
    for a in s["actors"]:
        b.call("RefInfo", [b.plugin, a["ref"]], question="actor_ref", role=a["role"], expect_ref=load_order_id(i, a["ref"]))
        b.call("Level", [b.plugin, a["ref"]], question="actor_level", role=a["role"], expect_level=a["level"])
        b.call("Ask", ["ref", b.plugin, a["ref"], "sex", 0], question="actor_sex", role=a["role"], expect_sex=a.get("sex"))
        for k, want in (("kw_race", 1), ("kw_base", 1), ("kw_neither", 0)):
            if a.get(k):
                b.call("Ask", ["ref", b.plugin, a["ref"], "keyword", a[k]], question="keyword", role=a["role"],
                       source=k, expect=want)
        for v in a["attrs"]:
            b.call("Values", [b.plugin, a["ref"], b.plugin, v["av"]], question="av", role=a["role"], av=v["av"],
                   attribute=v["attribute"], listed=v["race"] + v["base"])
        for o in a["outfit"]:
            b.call("Holds", [b.plugin, a["ref"], b.plugin, o["id"]], question="actor_outfit", role=a["role"], item=o["id"])
        for e in a.get("cnto", []):
            b.call("Holds", [b.plugin, a["ref"], b.plugin, e["id"]], question="actor_entry", role=a["role"], item=e["id"],
                   count=e["count"])
        b.flush()
        b.call("Inventory", [b.plugin, a["ref"]], question="actor_inventory", role=a["role"])
        b.flush()


def part_aqc(b):
    """Read only: each selected collection alias of a quest that starts with the game, through AliasCollection (the
    quest's running flag and stage, the count, every member, the count again)."""
    i = b.inputs
    for a in i["aqc"]:
        b.call("AliasCollection", [b.plugin, a["quest"], a["alias"]], question="collection", role=a["role"],
               expect=[load_order_id(i, f) for f in a["predict"]], almi=a.get("almi"))
    b.flush()


def part_apr(b):
    """Read only: placed persistent actors of cells no experiment loaded, their position (RefInfo)."""
    i = b.inputs
    for a in i["apr"]:
        b.call("RefInfo", [b.plugin, a["ref"]], question="placed_actor", role=a["role"],
               expect_ref=load_order_id(i, a["ref"]), pos=a["pos"], interior=a.get("interior"))
    b.flush()


def part_b4c(b):
    """The condition functions through the console: every row's native read (a block), then per row the scratch
    global set to the sentinel and to the function's value and read back, then the native reads again."""
    i, s = b.inputs, b.inputs["b4c"]
    def natives(at):
        for r in s["rows"]:
            fn, m = r["fn"], dict(question="native", role=r["role"], fn=r["fn"], at=at)
            if fn == 56:
                b.call("Running", [b.plugin, r["quest"]], **m)
            elif fn == 58:
                b.call("Stage", [b.plugin, r["quest"]], **m)
            elif fn == 59:
                b.call("StageDone", [b.plugin, r["quest"], r["stage"]], **m)
            elif fn == 47:
                b.call("Holds", ["player", 0, b.plugin, r["item"]], **m)
            elif fn == 72:
                b.call("RefInfo", [b.plugin, PLAYER_REF], expect_base=load_order_id(i, r["base"]), **m)
            else:
                b.call("Values", ["player", 0, b.plugin, r["av"]], **m)
        b.flush()
    natives("before")
    g = s["scratch"]["edid"]
    for r in s["rows"]:
        b.console(f"set {g} to {s['sentinel']}", f"set {g} to {b4c_expression(i, r)}")
        b.call("GlobalValue", [b.plugin, s["scratch"]["id"]], question="console", role=r["role"], fn=r["fn"],
               prefix=int(bool(r.get("prefix"))), sentinel=s["sentinel"])
        b.flush()
    natives("after")


def part_mlt(b, reverse=False):
    """Last part of a CHAIN (it moves the player): the player moved by the console to each stop's placed marker in
    turn (its cell loads), health restored first; then the player's reference, its current location (asked against
    the stop's location, or the last stop's, or the worldspace's), the marker's reference, and the player's reference
    again one block later. MLR takes the stops in the reverse order."""
    i, s = b.inputs, b.inputs["mlt"]
    b.health()
    prev = None
    for t in (list(reversed(s["stops"])) if reverse else s["stops"]):
        m = dict(role=t["role"], interior=t["interior"], cell=load_order_id(i, t["cell"]))
        b.load(b.refill(), f"player.moveto {load_order_id(i, t['ref']):08x}")
        b.call("RefInfo", [b.plugin, PLAYER_REF], question="m_player", at="first", **m)
        b.call("Ask", ["player", b.plugin, 0, "location", t["xlcn"] or prev or s["world_xlcn"]], question="m_location",
               xlcn=load_order_id(i, t["xlcn"]) if t.get("xlcn") else None,
               previous=load_order_id(i, prev) if prev else None, world=load_order_id(i, s["world_xlcn"]), **m)
        b.call("RefInfo", [b.plugin, t["ref"]], question="m_target", expect_ref=load_order_id(i, t["ref"]), pos=t["pos"], **m)
        b.flush()
        b.call("RefInfo", [b.plugin, PLAYER_REF], question="m_player", at="second", **m)
        b.read_health(at=t["role"])
        b.flush()
        prev = t.get("xlcn") or prev


def part_b6(b, key="b6s"):
    i, s = b.inputs, b.inputs[key]
    b.health()
    b.load(f"coc {s['coc']}")
    b.call("Ask", ["player", b.plugin, 0, "cell", s["cell"]], question="cell", expect_cell=load_order_id(i, s["cell"]))
    b.read_health(at="load")
    b.flush()
    for a in s["actors"]:
        b.call("RefInfo", [b.plugin, a["ref"]], question="s_ref", role=a["role"], expect_ref=load_order_id(i, a["ref"]))
        b.call("Level", [b.plugin, a["ref"]], question="s_level", role=a["role"])
        b.call("Ask", ["ref", b.plugin, a["ref"], "sex", 0], question="s_sex", role=a["role"])
        b.call("Inventory", [b.plugin, a["ref"]], question="s_inventory", role=a["role"])
        b.read_health(at=a["role"])
        b.flush()


def _fmt(v):
    return f"{v:.1f}"


def part_qsr(b):
    """Read only, at the save's place: Running of each selected quest (with and without DNAM bit 0)."""
    for q in b.inputs["qsr"]:
        b.call("Running", [b.plugin, q["quest"]], question="q_running", role=q["role"], flagged=q["flagged"])
    b.flush()


def part_sas(b):
    """Design 12. At the save's place (read only): DeadRef of each selected placed actor; the run stops at once
    (harness) when the first block does not answer. Then the console's load of B1's first cell (the player's health
    raised first), the platform's wait and the gate, the player's reference (the run stops when it did not move), every
    selected persistent reference's, and the player's again."""
    i, s = b.inputs, b.inputs["sas"]
    first = []
    for a in s["actors"]:
        tag = b.call("DeadRef", [b.plugin, a["ref"]], question="s_dead", role=a["role"], dead_flag=a["dead_flag"])
        if len(first) < BLOCK:
            first.append(tag)
            if len(first) == BLOCK:
                b.assert_answered(first)
    b.flush()
    b.health()
    b.load(f"coc {s['coc']}")
    tag = b.call("RefInfo", [b.plugin, PLAYER_REF], question="s_player", at="loaded", square=s["coc_square"])
    b.assert_moved("k0", tag, MOVED_MIN)
    for p in s["persistent"]:
        b.call("RefInfo", [b.plugin, p["ref"]], question="s_pers", role=p["role"], kind=p["kind"], disabled=p["disabled"],
               square=p["square"], expect_ref=load_order_id(i, p["ref"]))
    b.call("RefInfo", [b.plugin, PLAYER_REF], question="s_player", at="after")
    b.read_health(at="sas")
    b.flush()


def part_inv(b):
    """Design 13, at the save's place. The player's inventory and each weight row's count read (the run stops at once
    when this first block does not answer); IT1's natives in two calls (a container placed at the player and its and
    the player's counts through AddItem, RemoveItem, RemoveAllItems, Drop and DropObject; armours and weapons equipped
    and unequipped on the player; every test item removed at the end); the player's inventory again; then per weight
    row the console adds its count to the player, and the row's count and the player's inventory are read."""
    i, s = b.inputs, b.inputs["inv"]
    n = s["natives"]
    first = [b.call("Inventory", ["player", 0], question="i_inv", at="start")]
    for w in s["weights"]:
        first.append(b.call("Holds", ["player", 0, b.plugin, w["item"]], question="i_holds", role=w["role"], at="start"))
    b.assert_answered(first)
    b.call("NativesItems", [b.plugin, n["holder"], n["misc"]], question="natives", call="items")
    b.flush(WAIT_AFTER_NATIVES)
    b.call("NativesEquip", [b.plugin] + [n[r] for r in NATIVE_ROLES[1:]], question="natives", call="equip")
    b.flush(WAIT_AFTER_NATIVES)
    b.call("Inventory", ["player", 0], question="i_inv", at="natives")
    b.flush()
    for w in s["weights"]:
        b.console(f"player.additem {load_order_id(i, w['item']):08x} {w['count']}")
        b.call("Holds", ["player", 0, b.plugin, w["item"]], question="i_holds", role=w["role"], at="added")
        b.call("Inventory", ["player", 0], question="i_inv", at=w["role"])
        b.flush()


def part_lvl(b):
    """Design 14, at the save's place: IT1's Draws (a container of the holder base placed disabled at the player and
    emptied; per draw the list added, the container's inventory written and emptied again; the container deleted at
    the end) of each case, at the save's level; the harness stops the run at once when the first case does not
    answer. Then the console sets the player's level and the cases with an entry above level 1 are drawn again."""
    s = b.inputs["lvl"]
    def draw(c, phase):
        tag = b.call("Draws", [b.plugin, s["holder"], s["lists"][c["list"]]["id"], c["count"], s["draws"]],
                     question="draws", case=c["role"], draws=s["draws"], phase=phase)
        b.flush(s["draws"] * MS_PER_DRAW + DRAW_MARGIN_MS)
        return tag
    cases = {c["role"]: c for c in s["cases"]}
    for k, c in enumerate(s["cases"]):
        tag = draw(c, "save")
        if k == 0:
            b.assert_answered([tag])
    b.console(f"player.setlevel {s['level']}", wait=WAIT_AFTER_SETLEVEL)
    b.call("Player", [], question="level", level=s["level"])
    b.flush()
    for role in s["level_cases"]:
        draw(cases[role], f"level{s['level']}")


def part_efs(b):
    """Design 16. At the save's place: per player row the scratch global set to the sentinel and then to the player's
    HasMagicEffect of the row's effect, read back by the probe (the run stops at once when the first read does not
    answer). Then the player's health raised and, per cell in the rows' order (design 17), the console's load, the
    platform's wait and the gate, the player's reference (its cell read; design 16's stop on a move under 2,048 units
    is dropped: explore-23 loaded its cell 1,434 units from the save's place) and that cell's rows the same way."""
    i, s, k = b.inputs, b.inputs["efs"], b.inputs["b4c"]
    g = k["scratch"]["edid"]
    def row(r):
        b.console(f"set {g} to {k['sentinel']}", f"set {g} to {efs_expression(i, r)}")
        tag = b.call("GlobalValue", [b.plugin, k["scratch"]["id"]], question="efs", role=r["role"], expect=r["expect"],
                     at=r["at"], sentinel=k["sentinel"], cell=r.get("cell"))
        b.flush()
        return tag
    first = True
    for r in s["rows"]:
        if r["at"] == "save":
            tag = row(r)
            if first:
                b.assert_answered([tag]); first = False
    b.health()
    cells = []
    for r in s["rows"]:
        if r["at"] == "cell" and r["cell"] not in cells:
            cells.append(r["cell"])
    for c in cells:
        group = [r for r in s["rows"] if r.get("cell") == c]
        b.console(b.refill())
        b.load(f"coc {group[0]['coc']}")
        b.call("RefInfo", [b.plugin, PLAYER_REF], question="efs_player", at="loaded", cell=c)
        for r in group:
            row(r)
    b.read_health(at="efs")
    b.flush()


def _am_draws(b, rec, count, n, **meaning):
    s = b.inputs["am2"]
    plugin = rec.get("plugin", "Fallout4.esm")
    tag = b.call("Draws", [plugin, s["holders"][plugin], rec["id"], count, n], draws=n, count=count, **meaning)
    b.flush(n * AM_MS_PER_DRAW + DRAW_MARGIN_MS)
    return tag


def part_amd(b):
    """Design 15, at the save's place: AM2's part A draws (docs/am2.md) and its part B lists, each by the probe's Draws
    into an empty container of the record's plugin placed disabled at the player: the weapons given directly and the
    single-weapon lists (200 draws each), then the use-all lists with a maximum count (200 each). The harness stops the
    run at once when the first call does not answer."""
    s = b.inputs["am2"]
    first = True
    for c in s["ammo_cases"]:
        if c["kind"] not in ("direct", "listed") or "A" not in c["part"]:
            continue
        rec = s["items"][c["weapon"]] if c["kind"] == "direct" else s["lists"][c["list"]]
        tag = _am_draws(b, rec, c.get("count", 1), AM_DRAWS, question="ammo", case=c["role"], kind=c["kind"])
        if first:
            b.assert_answered([tag]); first = False
    for c in s["lvlm_cases"]:
        _am_draws(b, s["lists"][c["list"]], 1, AM_DRAWS, question="lvlm", case=c["role"], list=c["list"])


def part_amo(b):
    """Design 15, at the save's place: AM2's actor cases, 100 actors of each base placed (enabled) at the player one at
    a time by the probe's PlacedMany, each inventory written at once and one second later, each actor deleted; the run
    stops at once when the first call does not answer."""
    s = b.inputs["am2"]
    first = True
    for c in s["ammo_cases"]:
        if c["kind"] != "start_actor":
            continue
        a = s["actors"][c["actor"]]
        tag = b.call("PlacedMany", [a.get("plugin", "Fallout4.esm"), a["id"], AM_PLACED], question="ammo",
                     case=c["role"], kind=c["kind"], draws=AM_PLACED, actor=c["actor"])
        b.flush(AM_PLACED * AM_MS_PER_PLACED + DRAW_MARGIN_MS)
        if first:
            b.assert_answered([tag]); first = False


def part_grd(b, reverse=False):
    """Last of a CHAIN (it moves the player). Design 11: the console's load of B1's first cell (its 3 x 3 block holds no
    placed actor), then the player set by the console (z, x, y, z) at most 3 squares at a time along the way the input
    names, each move followed by the platform's wait and the gate, the player's reference read after each; the run
    stops at once (harness) when the player's read did not move after the load or after the first hop. Then the
    stops, one square at a time: the player's reference, then every target's (one placed reference per square of the
    row, four off it, and persistent placed references of the band). GRU takes the stops in the reverse order, on its
    own way."""
    i, s = b.inputs, b.inputs["grd"]
    a = s["start_reverse" if reverse else "start"]
    b.health()
    b.load(f"coc {a['coc']}")
    last = b.call("RefInfo", [b.plugin, PLAYER_REF], question="g_route", square=a["coc_square"], hop=0)
    b.call("Ask", ["player", b.plugin, 0, "cell", a["coc_cell"]], question="g_start", expect_cell=load_order_id(i, a["coc_cell"]))
    b.assert_moved("k0", last, MOVED_MIN)
    for n, h in enumerate(a["hops"], 1):
        b.load(b.refill(), f"player.setpos z {_fmt(h['z'])}", f"player.setpos x {_fmt(h['x'])}",
               f"player.setpos y {_fmt(h['y'])}", f"player.setpos z {_fmt(h['z'])}")
        tag = b.call("RefInfo", [b.plugin, PLAYER_REF], question="g_route", square=h["square"], hop=n)
        b.read_health(at=f"hop{n}")
        if n == 1:
            b.assert_moved(last, tag, MOVED_MIN)
        b.flush()
    for t in (list(reversed(s["stops"])) if reverse else s["stops"]):
        b.load(b.refill(), f"player.setpos z {_fmt(t['z'])}", f"player.setpos x {_fmt(t['x'])}",
               f"player.setpos y {_fmt(t['y'])}", f"player.setpos z {_fmt(t['z'])}")
        m = dict(stop=t["role"], square=t["square"])
        b.call("RefInfo", [b.plugin, PLAYER_REF], question="g_player", cell=load_order_id(i, t["cell"]), **m)
        for x in s["targets"]:
            b.call("RefInfo", [b.plugin, x["ref"]], question="g_target", role=x["role"], kind="temporary",
                   at=x["square"], expect_ref=load_order_id(i, x["ref"]), **m)
        for x in s["persistent"]:
            b.call("RefInfo", [b.plugin, x["ref"]], question="g_target", role=x["role"], kind="persistent",
                   at=x["square"], disabled=x["disabled"], expect_ref=load_order_id(i, x["ref"]), **m)
        b.read_health(at=t["role"])
        b.flush()


def part_b1(b, reverse=False):
    i, s = b.inputs, b.inputs["b1t"]
    by = {c["role"]: c for c in s["cells"]}
    cells = list(reversed(s["cells"])) if reverse else s["cells"]
    b.health()
    for c in cells:
        b.load(f"coc {c['coc']}")
        b.call("Ask", ["player", b.plugin, 0, "cell", c["cell"]], question="tour_cell", cell=c["role"],
               expect_cell=load_order_id(i, c["cell"]))
        b.read_health(at=c["role"])
        b.flush()
        pts = [p for p in s["points"] if p["cell"] == c["role"]]
        for p in (reversed(pts) if reverse else pts):
            z = p["z"] if p["kind"] == "border" else lift_height(by[p["cell"]], p["x"], p["y"])
            b.console(b.refill(), f"player.setpos z {_fmt(z)}", f"player.setpos x {_fmt(p['x'])}",
                      f"player.setpos y {_fmt(p['y'])}", f"player.setpos z {_fmt(z)}", wait=WAIT_SETTLE)
            b.call("Player", [], question="land", role=p["role"], cell=p["cell"], kind=p["kind"], x=float(_fmt(p["x"])),
                   y=float(_fmt(p["y"])), z_set=float(_fmt(z)))
            b.read_health(at=p["role"])
            if p["kind"] == "border":
                b.call("Ask", ["player", b.plugin, 0, "cell", p["expect_cell"]], question="border", role=p["role"],
                       expect_cell=load_order_id(i, p["expect_cell"]), inside=p.get("inside"))
            b.flush()


def safety(step_list, inputs=None):
    """Every reason the steps could harm the player or the save; empty when none. Every console command is the
    plugin's snapshot, a probe call of a function on SAFE_FUNCTIONS (Ask only for sex, a keyword, a cell or a location), a load
    of a cell the private input lists, a console position of the player, or the player's health raised to CELL_HEALTH
    and restored (DM1's). Nothing places, moves or kills an actor other than the player, saves, fires or equips."""
    i = inputs or {}
    cocs = {c["coc"].casefold() for c in (i.get("b1t") or {}).get("cells", [])}
    cocs |= {r["coc"].casefold() for r in (i.get("efs") or {}).get("rows", []) if r.get("coc")}
    cocs |= {(i.get("grd") or {})[k]["coc"].casefold() for k in ("start", "start_reverse") if (i.get("grd") or {}).get(k)}
    if (i.get("sas") or {}).get("coc"):
        cocs.add(i["sas"]["coc"].casefold())
    for key in ("b6s", "b6m"):
        if i.get(key):
            cocs.add(i[key]["coc"].casefold())
    health = i.get("health", "").casefold()
    allowed = {"ospsnap", "qqq"}
    if health:
        allowed |= {f"player.setav {health} {CELL_HEALTH}", f"player.restoreav {health} 1000000"}
    out = []
    for n, s in enumerate(step_list):
        for c in s.get("commands", []):
            low = c.casefold()
            if low in allowed or SETPOS.fullmatch(low):
                continue
            if low.startswith("player.setlevel "):
                if low != f"player.setlevel {(i.get('lvl') or {}).get('level')}":
                    out.append(f"step {n}: a level set that is not LVL's")
                continue
            if low.startswith("player.additem "):
                adds = {f"player.additem {load_order_id(i, w['item']):08x} {w['count']}" for w in (i.get("inv") or {}).get("weights", [])}
                if low not in adds:
                    out.append(f"step {n}: an item added that is not one of INV's weight rows")
                continue
            if low.startswith("set "):
                if low not in b4c_commands(i) | efs_commands(i):
                    out.append(f"step {n}: a set that is not one of B4C's scratch reads")
                continue
            if low.startswith("coc "):
                if low[4:] not in cocs:
                    out.append(f"step {n}: a cell load the input does not list")
                continue
            mv = MOVETO.fullmatch(low)
            if mv:
                refs = {f"{load_order_id(i, a['ref']):08x}" for a in (i.get("b2r") or {}).get("actors", [])}
                refs |= {f"{load_order_id(i, t['ref']):08x}" for t in (i.get("mlt") or {}).get("stops", [])}
                if mv.group(1) not in refs:
                    out.append(f"step {n}: a move of the player to a reference that is not one of B2's actors or MLT's markers")
                continue
            if TOGGLE.fullmatch(low):
                refs = {f"{load_order_id(i, x['parent']):08x}" for x in (i.get("b3r") or {}).get("xesp", [])}
                if low.split(".")[0] not in refs:
                    out.append(f"step {n}: a disable or enable of a reference that is not one of B3's enable parents")
                continue
            m = PROBE_CALL.fullmatch(low)
            if not m:
                out.append(f"step {n}: a console command that is not allowed: {c.split(' ')[0]}")
            elif m.group(1) in ("nativesitems", "nativesequip"):
                nat = (i.get("inv") or {}).get("natives") or {}
                want = ([nat.get("holder"), nat.get("misc")] if m.group(1) == "nativesitems"
                        else [nat.get(r) for r in NATIVE_ROLES[1:]])
                if not nat or not m.group(2).strip().endswith(" ".join(str(x) for x in want)):
                    out.append(f"step {n}: a natives call that is not INV's")
            elif m.group(1) == "draws":
                lv = i.get("lvl") or {}
                ok = {f'{lv.get("holder")} {l["id"]} {c["count"]} {lv.get("draws")}' for c in lv.get("cases") or []
                      for l in [(lv.get("lists") or {}).get(c["list"], {"id": None})]}
                ok |= _am_draw_args(i)
                if not any(m.group(2).strip().endswith(x) for x in ok):
                    out.append(f"step {n}: a Draws call that is not one of LVL's or AM2's cases")
            elif m.group(1) == "placedmany":
                why = _am_placed_refused(m.group(2), i)
                if why:
                    out.append(f"step {n}: {why}")
            elif m.group(1) not in SAFE_FUNCTIONS:
                out.append(f"step {n}: probe function {m.group(1)} is not on the safe list")
            elif m.group(1) == "setglobal" and not _xgc_global(m.group(2), i):
                out.append(f"step {n}: a global set that is not one of B3's non-constant globals")
            elif m.group(1) == "ask" and not any(f'"{w}"' in m.group(2) for w in SAFE_ASK):
                out.append(f"step {n}: an Ask that is not a sex, keyword, cell or location read")
    return out


def _am_draw_args(inputs):
    """The ends of the Draws calls AM2's input allows (plugin, the plugin's empty holder, the record, count, draws)."""
    s = inputs.get("am2") or {}
    out = set()
    def add(rec, count):
        plugin = rec.get("plugin", "Fallout4.esm")
        holder = (s.get("holders") or {}).get(plugin)
        if holder:
            out.add(f'"{plugin.casefold()}" {holder} {rec["id"]} {count} {AM_DRAWS}')
    for c in s.get("ammo_cases") or []:
        if c["kind"] == "direct":
            add(s["items"][c["weapon"]], c.get("count", 1))
        elif c["kind"] == "listed":
            add(s["lists"][c["list"]], c.get("count", 1))
    for c in s.get("lvlm_cases") or []:
        add(s["lists"][c["list"]], 1)
    return out


def _am_placed_refused(args, inputs):
    """Why a PlacedMany call is refused (None when allowed): only AM2's bases, at most AM_PLACED actors, each base
    unaggressive, in no faction hostile to the player's, without script or template flags (AM2's safety)."""
    words = re.findall(r'"[^"]*"|-?[0-9]+', args)[1:]   # after the tag
    actors = (inputs.get("am2") or {}).get("actors") or {}
    if len(words) != 3:
        return "a PlacedMany call that is not plugin, base, count"
    hit = [a for a in actors.values() if a.get("plugin", "Fallout4.esm").casefold() == words[0].strip('"')
           and a["id"] == int(words[1])]
    if not hit:
        return "PlacedMany of a base AM2's input does not name"
    a = hit[0]
    if int(words[2]) > AM_PLACED:
        return "more actors in one PlacedMany call than the design places"
    if a["aggression"] != 0 or a["enemy_to_player"] or a["script"] or a["template_flags"]:
        return "PlacedMany of a base that is not unaggressive, friendly, without script and without template flags"
    return None


def _xgc_global(args, inputs):
    m = re.search(r'"fallout4\.esm" (\d+) (-?\d+)$', args)
    ok = {g["id"] for g in (inputs.get("b3r") or {}).get("globals", []) if not g["constant"]}
    return bool(m) and int(m.group(1)) in ok


def moves(step_list):
    """Whether the steps load a cell, set a position or a value, or place references by the probe (Draws, PlacedMany);
    a CHAIN part that does may only come last."""
    return any(c.casefold().startswith(("coc ", "player.setpos ", "player.setav ", "player.moveto ", "set ", "player.additem ", "player.setlevel "))
               or TOGGLE.fullmatch(c.casefold())
               or any(f'"osp_probe.{f}"' in c.casefold() for f in ("setglobal", "placedmany", "draws"))
               for s in step_list for c in s.get("commands", []))


def steps(part, inputs, log, platform="macos"):
    """(steps, reads) of one part on a platform (macos, linux or windows: the wait after a load); refuses a design
    that safety() does not pass."""
    if part not in PARTS:
        raise ValueError("EX1 part is one of " + ", ".join(PARTS))
    if platform not in LOAD_WAITS:
        raise ValueError("EX1 platform is one of " + ", ".join(LOAD_WAITS))
    check_inputs(inputs, part)
    b = _Builder(inputs, log, LOAD_WAITS[platform])
    b.text += [probe_command("Open", log, "open"), f"wait {WAIT_AFTER_OPEN}", "snapshot start"]
    b.call("Player", [], question="where", phase="start")
    b.flush()
    dict(B2R=part_b2, B3R=part_b3, B6S=part_b6, B1T=part_b1, B1U=lambda x: part_b1(x, reverse=True), AQR=part_aqr,
         XGC=part_xgc, B2X=part_b2x, B2L=part_b2l, AQC=part_aqc, APR=part_apr,
         B6M=lambda x: part_b6(x, "b6m"), B4C=part_b4c, MLT=part_mlt, MLR=lambda x: part_mlt(x, reverse=True),
         QSR=part_qsr, SAS=part_sas, INV=part_inv, LVL=part_lvl, AMD=part_amd, AMO=part_amo, EFS=part_efs, GRD=part_grd, GRU=lambda x: part_grd(x, reverse=True))[part](b)
    b.call("Player", [], question="where", phase="end")
    b.flush(WAIT_AT_END)
    b.text.append("snapshot end")
    b.text.append("qqq")
    st, seg = [], []
    for t in b.text + [None]:
        if isinstance(t, str):
            seg.append(t); continue
        if seg:
            st += parse_sequence("\n".join(seg) + "\n"); seg = []
        if t is not None:
            st.append(t)
    if [i for i, x in enumerate(st) if x.get("quit")] != [len(st) - 1] or len({x["tag"] for x in st if "tag" in x}) != sum("tag" in x for x in st):
        raise ValueError("EX1: one quit at the end and unique snapshot tags")
    refused = safety(st, inputs)
    if refused:
        raise ValueError("EX1 design refused by the safety check: " + "; ".join(refused))
    if part in READ_ONLY_PARTS and moves(st):
        raise ValueError("EX1: a read-only part loads a cell or sets a value")
    return st, b.reads


def wait_seconds(step_list):
    return sum(s.get("wait_ms", 0) for s in step_list) / 1000


BATCH_COST_S = dict(macos=5.7, linux=8.0, windows=7.0)   # the console's cost per batch measured (Windows assumed)
LAUNCH_S = 300


def describe(inputs, platform="macos"):
    """Counts of the design for this input (no names): reads, console batches, the waits' minutes and the expected
    seconds of a run = waits + batches x the platform's cost per batch + the launch (a run's time limit is never the
    waits alone)."""
    out = {}
    for p in PARTS:
        st, reads = steps(p, inputs, "osp_" + "0" * 32, platform)
        batches = sum(1 for s in st if "commands" in s)
        out[p] = dict(reads=len(reads), batches=batches, minutes=round(wait_seconds(st) / 60, 1),
                      expected_seconds=round(wait_seconds(st) + BATCH_COST_S[platform] * batches + LAUNCH_S))
    return out
