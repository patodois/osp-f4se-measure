# SPDX-License-Identifier: MIT OR Apache-2.0
"""Several experiment parts in one game launch (`run_experiment.py CHAIN`, docs/harness.md "One launch, several
parts"). What may share a launch, checked before anything is written or launched:

- every part loads the same save through the main menu, with the same game, documents, save folder, plugin
  build and probe build (extra scripts of ours are installed for the whole launch, each name with one hash);
- no part starts from the menu (a new game), holds movement keys or dumps a scene;
- every part but the last only reads (`read_only`): the plugin's snapshot and dumps, console reads and the
  probe's read functions; no move, no cell load, no placed or deleted reference, no set value, no given item;
- no reference whose inventory one part reads is named by any other part (a first inventory read can settle a
  container's contents);
- at most MAX_PARTS parts, each experiment and part once.

While running, each part after the first starts with its own full `ready` snapshot; the player's level, actor
values and equipped weapon must equal the first part's (`state_projection`), or the chain stops there. A part
that fails stops the parts after it; each part keeps its own run folder, probe log, snapshots, result and
analysis. The first part's folder also holds the launch (journal, launcher log, owned game)."""
import re

MAX_PARTS = 6
# Experiments whose parts load the test save and talk only through console batches and the probe.
CHAINABLE = ("av1", "it1", "c1", "al1", "dm1", "am1", "ef1", "pk1", "cf1", "cf2", "ex1")
# Console verbs that only read (the plugin's own two commands and the console's get functions).
READ_ONLY_VERBS = {"ospsnap", "ospnodes", "getav", "getisid", "getcombatstate", "getdistance", "getincell",
                   "getequipped", "getpos", "getangle", "getinfaction", "getfactionrank", "getlocked", "getlocklevel",
                   "getiscurrentweather"}
# Probe functions (papyrus/osp_probe.psc) whose bodies call no function that changes the game: they write the
# run's own user log and read. The others place, delete, give, equip, set, start, kill, move or fire.
READ_ONLY_PROBE = {"open", "mark", "stage", "stagedone", "running", "completed", "objectivedisplayed",
                   "objectivecompleted", "player", "globalvalue", "valueof", "values", "xpforlevel", "level",
                   "inventory", "inventorynear", "holds", "scan", "refinfo", "aliasref", "aliascollection", "clock",
                   "deadref"}
# Ask reads a subject's faction, sex, perk, keyword, cell, location, death or place; its setrank and kill change it.
ASK_CHANGES = {"setrank", "kill"}
# Reads that may settle what a container holds the first time they run.
INVENTORY_PROBE = {"inventory", "inventorynear", "holds"}
CALL = re.compile(r'cgf "osp_probe\.([a-z]+)" "osp_[0-9a-f]{32}"(.*)$')
TOKEN = re.compile(r' ("[^"]*"|-?[0-9]+)')
# Measured per launch on the Windows bench (CF1 to CF4 runs, 2026-12-12): launch to loaded 59-60 s, loaded to
# ready 7 s, quit and restoration 3-19 s; and the 125 s without input the next launch waits for, because the
# harness's own keys reset the idle time.
SAVED_PER_LAUNCH_S = dict(load=60, ready=7, quit=12, idle=125)


def probe_call(command):
    """(function, [arguments]) of a probe call, or None."""
    m = CALL.fullmatch(command.casefold())
    if not m:
        return None
    return m.group(1), [t.strip('"') for t in TOKEN.findall(m.group(2))]


def read_only(steps):
    """Every reason the steps could change the game; empty when they only read."""
    out = []
    for n, s in enumerate(steps):
        for key in ("hold", "scene", "screenshot"):
            if key in s:
                out.append(f"step {n}: {key}")
        for c in s.get("commands", []):
            call = probe_call(c)
            if call:
                if call[0] == "ask" and len(call[1]) > 4:
                    if call[1][4] in ASK_CHANGES:
                        out.append(f"step {n}: probe ask {call[1][4]} changes the game")
                elif call[0] not in READ_ONLY_PROBE:
                    out.append(f"step {n}: probe function {call[0]} changes the game")
                continue
            verb = c.split()[0].casefold().rsplit(".", 1)[-1]
            if verb not in READ_ONLY_VERBS:
                out.append(f"step {n}: console command {verb} is not a read")
    return out


def records(steps, functions=None):
    """(plugin, id) pairs named by probe calls (a quoted plugin file name followed by a whole number)."""
    out = set()
    for s in steps:
        for c in s.get("commands", []):
            call = probe_call(c)
            if not call or (functions is not None and call[0] not in functions):
                continue
            args = call[1]
            for a, b in zip(args, args[1:]):
                if re.fullmatch(r"[a-z0-9_ .-]+\.es[mlp]", a) and re.fullmatch(r"-?[0-9]+", b):
                    out.add((a, int(b)))
    return out


def label(plan):
    e = plan["experiment"]
    return plan["name"].upper() + (" part " + e["part"] if e.get("part") else "")


def check_chain(plans):
    """Raises ValueError with every reason the plans cannot share one launch; returns the chain's summary."""
    why = []
    if not 2 <= len(plans) <= MAX_PARTS:
        why.append(f"a chain has 2 to {MAX_PARTS} parts")
    first = plans[0] if plans else {}
    same = ("save", "documents", "saves_directory", "game_directory", "plugin_build_sha256", "plugin_installed_sha256")
    names = [label(p) for p in plans]
    if len(set(names)) != len(names):
        why.append("a part appears twice")
    pex, extras = None, {}
    for k, p in enumerate(plans):
        e = p["experiment"]
        if p["name"] not in CHAINABLE:
            why.append(f"{names[k]}: not an experiment that can share a launch")
        if e.get("from_menu"):
            why.append(f"{names[k]}: starts from the menu (a new game)")
        for key in same:
            if p.get(key) != first.get(key):
                why.append(f"{names[k]}: {key} differs from the first part")
        if p.get("profile") != first.get("profile"):
            why.append(f"{names[k]}: launch profile differs from the first part")
        probe = e.get("probe")
        if probe:
            if pex is None:
                pex = (probe["pex"], probe["pex_sha256"])
            elif probe["pex_sha256"] != pex[1]:
                why.append(f"{names[k]}: another probe build")
            for x in probe.get("extra", []):
                if extras.setdefault(x["script"], x)["pex_sha256"] != x["pex_sha256"]:
                    why.append(f"{names[k]}: another build of {x['script']}")
        if any("hold" in s or "scene" in s for s in p["steps"]):
            why.append(f"{names[k]}: holds keys or dumps a scene")
        if k < len(plans) - 1:
            why += [f"{names[k]}: {r}" for r in read_only(p["steps"])[:5]]
    for k, p in enumerate(plans):
        mine = records(p["steps"], INVENTORY_PROBE)
        for j, q in enumerate(plans):
            if j != k and mine & records(q["steps"]):
                why.append(f"{names[k]}: a container it reads is also named by {names[j]}")
    if why:
        raise ValueError("these parts cannot share a launch: " + "; ".join(why))
    saved = (len(plans) - 1) * sum(SAVED_PER_LAUNCH_S.values())
    return dict(parts=names, read_only_before_last=True, launches_saved=len(plans) - 1, seconds_saved_estimate=saved,
                probe_extra=sorted(extras))


def session_probe(plans):
    """The probe installed for the whole launch: the common build and every extra script any part needs."""
    probes = [p["experiment"].get("probe") for p in plans if p["experiment"].get("probe")]
    if not probes:
        return None
    extras = {}
    for probe in probes:
        for x in probe.get("extra", []):
            extras.setdefault(x["script"], x)
    return dict(pex=probes[0]["pex"], pex_sha256=probes[0]["pex_sha256"], log=probes[0]["log"],
                extra=[extras[k] for k in sorted(extras)])


def state_projection(snapshot):
    """What must not change between two parts: the player's level, every actor value (base, current, maximum)
    and the equipped weapon, as the full snapshot gives them."""
    player = snapshot.get("player") or {}
    rows = sorted((str(r.get("form_id")), r.get("base"), r.get("current"), r.get("maximum"))
                  for r in player.get("actor_values") or [])
    return dict(level=player.get("level"), actor_values=rows, equipped_weapon=player.get("equipped_weapon"))


def drift(a, b, tolerance=1e-3):
    """Every difference between two projections; empty when the state is the same."""
    out = []
    if a["level"] != b["level"]:
        out.append(f"level {a['level']} -> {b['level']}")
    if a["equipped_weapon"] != b["equipped_weapon"]:
        out.append("equipped weapon changed")
    rows_a, rows_b = {r[0]: r[1:] for r in a["actor_values"]}, {r[0]: r[1:] for r in b["actor_values"]}
    for key in sorted(set(rows_a) | set(rows_b)):
        x, y = rows_a.get(key), rows_b.get(key)
        if x is None or y is None:
            out.append(f"actor value {key} present in one snapshot only")
            continue
        for name, u, v in zip(("base", "current", "maximum"), x, y):
            if (u is None) != (v is None) or (u is not None and abs(float(u) - float(v)) > tolerance):
                out.append(f"actor value {key} {name} {u} -> {v}")
    return out
