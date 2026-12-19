# SPDX-License-Identifier: MIT OR Apache-2.0
"""TP4 (docs/tp4-preregistration.md): the quest lab version 5's inputs and checks, part 4's batches and safety (the
bounded player moves), the analysis' readings on a simulated game that follows the engine and on one that departs,
and the result's rules. Synthetic records and synthetic plugin bytes only."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_tp
import experiment_core as core
import harness_result
import test_profile as tp
import tp_design
from test_experiment_testprofile import LOG, PLUGIN, write_plugin

REPO = Path(__file__).resolve().parents[1]
NEW = [("g_item", "GLOB"), ("acti_search", "ACTI"), ("acti_multi", "ACTI"), ("acti_hidden", "ACTI"),
       ("acti_never", "ACTI"), ("acti_trigger", "ACTI"), ("acti_load", "ACTI"), ("r_search", "REFR"),
       ("r_multi_a", "REFR"), ("r_multi_b", "REFR"), ("r_multi_c", "REFR"), ("r_hidden", "REFR"),
       ("r_trigger", "REFR"), ("r_load", "REFR"), ("q_search", "QUST"), ("q_flags", "QUST"), ("q_trig", "QUST"),
       ("q_stop", "QUST"), ("q_required", "QUST"), ("q_item", "QUST")]
PLACED = dict(r_search=[512, -256, 0], r_multi_a=[768, -512, 0], r_multi_b=[768, -256, 0], r_multi_c=[768, 0, 0],
              r_hidden=[512, -512, 0], r_trigger=[512, 0, 60], r_load=[-512, 0, 0])


def write_lab5(folder):
    """The synthetic lab version 4 with version 5's records added (the shapes TP4 checks); (path, sha, case sha)."""
    plugin, _, _ = write_plugin(folder, lab4=True)
    plugin.write_bytes(plugin.read_bytes() + b" v5")
    ids_file, case_file = folder/(PLUGIN + ".ids.json"), folder/"osp_test_questlab.case.json"
    ids, case = json.loads(ids_file.read_text()), json.loads(case_file.read_text())
    ids += [dict(role=r, signature=s, object_id="%06X" % (0x880 + i), editor_id="ospql" + r)
            for i, (r, s) in enumerate(NEW)]
    isid = lambda base: dict(function=72, op=0, value=1.0, param1="ours:" + base, run_on=0)
    case["globals"].append(dict(role="g_item", value=0.0))
    for role, pos in PLACED.items():
        base = {"r_multi_a": "acti_multi", "r_multi_b": "acti_multi", "r_multi_c": "acti_multi"}.get(
            role, "acti_" + role[2:])
        ref = dict(role=role, base="ours:" + base, position=pos)
        if role == "r_hidden":
            ref["disabled"] = True
        if role == "r_trigger":
            ref["primitive"] = dict(kind=1, bounds=[100.0, 100.0, 100.0])
        case["cells"][0]["references"].append(ref)
    case["quests"] += [
        dict(role="q_search", aliases=[dict(id=0, flags=2, conditions=[isid("acti_search")]),
                                       dict(id=1, flags=2, conditions=[isid("acti_multi")]),
                                       dict(id=2, flags=2, conditions=[isid("acti_hidden")]),
                                       dict(id=3, flags=0x82, conditions=[isid("acti_hidden")])]),
        dict(role="q_item", stages=[dict(stage=10, entries=[
            dict(conditions=[dict(function=74, op=0, value=v, param1="ours:g_item")]) for v in (5.0, 0.0, 7.0)])])]
    ids_file.write_text(json.dumps(ids))
    case_file.write_text(json.dumps(case))
    digest, case_digest = (hashlib.sha256(p.read_bytes()).hexdigest() for p in (plugin, case_file))
    (folder/(PLUGIN + ".sha256")).write_text(f"{digest}  {PLUGIN}\n{case_digest}  {case_file.name}\n")
    return plugin, digest, case_digest


def lab5_inputs(folder, index=2):
    plugin, digest, case_digest = write_lab5(folder)
    with mock.patch.object(tp_design, "LAB5_PLUGIN_SHA256", digest), \
            mock.patch.object(tp_design, "LAB5_CASE_SHA256", case_digest):
        return tp_design.make_inputs(tp.load_test_plugin(plugin, digest), index)


def tp4_log(reads, inputs, departs=False, no3d=False):
    """The user log the probe and our scripts would write: a game that follows the engine's readings, or (departs)
    one that reads a named other candidate in every group."""
    lo = inputs["load_order_base"]
    rid = lambda role: lo | inputs["refs"][role]["id"]
    running = {q: False for q in inputs["quests"]}
    stage = {q: 0 for q in inputs["quests"]}
    done = {q: set() for q in inputs["quests"]}
    out = []
    put = lambda tag, text: out.append(f"[12/13/2026 - 01:00:00AM] osp {tag} {text}")
    ev = lambda text: put("ev", text)
    reftext = lambda role: f"{rid(role)} 1 {lo | inputs['cell_id']} 0 1 0 0 0" if role else "0"
    where = [(512, 0), (512, -256), (0, -256)]
    held = dict(G15=["r_search", "r_multi_c" if departs else "r_multi_a", "r_hidden" if departs else None,
                     "r_hidden"], G16=["r_marker"], G17=["r_trigger"])
    trig = rid("r_trigger")
    for r in reads:
        t, q, role, group = r["tag"], r["question"], r.get("role"), r.get("group")
        if q == "stand":
            put(t, "player 0 -256 0.0 0 0 0 1")
        elif q == "trace":
            put(t, "settle 0 -256 0 0 0 0 0 0 0 0 0 -256 4.1")
        elif q == "arm":
            put(t, "hitsarm 1")
            ev(f"load {rid('r_load')} 0.0")
            ev(f"cellattach {rid('r_load')} 0.0")
        elif q == "formkind":
            put(t, f"formkind {inputs['forms'][role]['id']} {inputs['forms'][role]['kind']}")
        elif q == "ref":
            ref = inputs["refs"][role]
            flag = int(ref.get("disabled", False))
            loaded = 0 if no3d and role == "r_load" else 1 - flag
            x, y, z = ref["position"]
            put(t, f"ref {lo | ref['id']} {ref['base']} {lo | inputs['cell_id']} {flag} {loaded} {x} {y} {z}")
        elif q == "global":
            put(t, f"global {float(inputs['global_defaults'][role])}")
        elif q == "running":
            put(t, f"running {int(running[r.get('quest', role)])}")
        elif q in ("cellcheck", "start", "console", "drive"):
            put(t, "mark 1")
            if q == "console":
                n = r["move"]
                for holder in ("base", "alias"):
                    if n in (0, 1):
                        ev(f"trigger {'enter' if n == 0 else 'leave'} {holder} {trig} 1 0.0")
        elif q == "moved":
            put(t, f"player {where[r['move']][0]} {where[r['move']][1]} 0.0 0 0 0 1")
        elif q == "startcall":
            quest = r.get("quest") or {"running": "q_stop", "required": "q_required"}[r["case"]]
            if r.get("case") == "required" and departs:
                put(t, "start 0 -1 0 0 0")
                continue
            before = int(running[quest])
            running[quest] = True
            if quest == "q_required":
                ev("questinit required 1 0.0")
            put(t, f"start {before} -1 {1 - before} 1 {stage[quest]}")
        elif q == "aliasref":
            put(t, f"aliasref 1 0 {reftext(held[group][r['alias']])}")
        elif q == "reset":
            quest = r["quest"]
            running[quest], stage[quest], done[quest] = True, 0, set()
            if quest == "q_stop":
                ev("questinit stop 0 0 1 0.0")
            put(t, "questreset 0 0 0 0 1")
        elif q == "stageset":
            quest, st = r["quest"], r["stage"]
            put(t, f"stagecall {st}")
            stage[quest] = st
            done[quest].add(st)
            if quest == "q_flags" and not (departs and st == 10):
                ev(f"frag flags {st}_0 {st} 1 1 0.0")
            elif quest == "q_stop":
                ev("frag stop 10 10 1 1 0.0")
            elif quest == "q_item":
                ev("frag item 10_1 10 1 1 0.0")
            put(t, f"stageset 0 0 1 1 {st} 1 1 0.0")
            if quest == "q_item":
                ev(f"stageset item 10 {0 if departs else 1} 0.0")
        elif q == "stop":
            running[r["quest"]] = False
            if not departs:
                ev("shutdown stop 10 1 0 0.0")
            put(t, f"queststop 1 0 {stage[r['quest']]}")
        elif q == "stage":
            put(t, f"stage {stage[r['quest']]}")
        elif q == "stagedone":
            put(t, f"stagedone {int(r['stage'] in done[r['quest']])}")
        else:
            put(t, "player 0 -256 0 0 0 0 1")
    return "\n".join(out) + "\n"


class DesignTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.inputs = lab5_inputs(self.dir/"plugin")

    def test_the_lab_5_reads_its_new_records_and_runs_parts_0_and_4(self):
        i = self.inputs
        self.assertEqual((i["lab"], i["rest_gate"], i["xy_gate"]), (5, True, True))
        self.assertEqual(i["tp4"]["multi"], ["r_multi_a", "r_multi_b", "r_multi_c"])
        self.assertTrue(i["refs"]["r_hidden"]["disabled"])
        self.assertIn("q_item", i["quests"])
        self.assertEqual(i["global_defaults"]["g_item"], 0)
        for part in ("0", "4"):
            steps, reads = tp_design.steps(part, i, LOG)
            self.assertEqual(tp_design.safety(steps, i), [])
            for c in (c for s in steps for c in s.get("commands", [])):
                core.validate_command(c)
            self.assertEqual(len({r["tag"] for r in reads}), len(reads))
        self.assertEqual({r.get("group") for r in reads} - {None}, {"G15", "G16", "G17", "G18", "G19"})
        for part in ("1", "2", "3"):
            with self.assertRaises(ValueError):
                tp_design.steps(part, i, LOG)
        self.assertEqual(tp_design.version_of("4", 5), 401)
        self.assertEqual(tp_design.digest_of("0", 5), tp_design.lab5_digest())
        self.assertEqual(set(tp_design.describe(i)), {"0", "4"})

    def test_part_4_runs_on_the_lab_5_only(self):
        from test_experiment_testprofile import inputs_for
        other, *_ = inputs_for(self.dir/"lab4", lab=4)
        with self.assertRaises(ValueError):
            tp_design.steps("4", other, LOG)
        with self.assertRaises(ValueError):
            tp_design.protocol_of("4", 4)

    def test_the_protocol_is_pinned_and_names_every_rule(self):
        self.assertEqual(tp_design.protocol_of("4", 5), (tp_design.TP4_PROTOCOL, tp_design.TP4_PROTOCOL_SHA256))
        protocol = (REPO/tp_design.TP4_PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(protocol).hexdigest(), tp_design.TP4_PROTOCOL_SHA256)
        for value in (tp_design.lab5_digest(), tp_design.LAB5_PLUGIN_SHA256, tp_design.LAB5_CASE_SHA256,
                      tp_design.LAB5_WRITER_COMMIT):
            self.assertIn(value.encode(), protocol)
        for rule in tp_design.TP4_RULES:
            self.assertIn(("`" + rule + "`").encode(), protocol)

    def test_the_moves_are_bounded_by_axis_number_and_the_lab_5(self):
        steps, _ = tp_design.steps("4", self.inputs, LOG)
        moves = [c for s in steps for c in s.get("commands", []) if c.startswith("player.setpos")]
        self.assertEqual(moves, ["player.setpos x 512", "player.setpos y 0", "player.setpos y -256",
                                 "player.setpos x 0"])
        bad = [dict(commands=[c]) for c in ("player.setpos z 0", "player.setpos x 1025", "player.setpos x 1.5",
                                            "player.setpos x 0; coc x", "player.setangle z 0",
                                            "player.setpos x -99999")]
        self.assertEqual(len(tp_design.safety(bad, self.inputs)), len(bad))
        lab4 = dict(self.inputs, lab=4)
        self.assertEqual(len(tp_design.safety([dict(commands=["player.setpos x 0"])], lab4)), 1)
        self.assertEqual(len(tp_design.safety([dict(commands=["player.setpos x 0"])], None)), 1)

    def test_a_case_that_is_not_the_one_tp4_reads_is_refused(self):
        folder = self.dir/"bad"
        plugin, digest, case_digest = write_lab5(folder)
        case_file = folder/"osp_test_questlab.case.json"
        case = json.loads(case_file.read_text())
        next(q for q in case["quests"] if q["role"] == "q_search")["aliases"][3]["flags"] = 2
        case_file.write_text(json.dumps(case))
        case_digest = hashlib.sha256(case_file.read_bytes()).hexdigest()
        (folder/(PLUGIN + ".sha256")).write_text(f"{digest}  {PLUGIN}\n{case_digest}  {case_file.name}\n")
        with mock.patch.object(tp_design, "LAB5_PLUGIN_SHA256", digest), \
                mock.patch.object(tp_design, "LAB5_CASE_SHA256", case_digest):
            with self.assertRaises(ValueError):
                tp_design.make_inputs(tp.load_test_plugin(plugin, digest), 2)


class AnalysisTests(unittest.TestCase):
    def run_folder(self, **k):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        inputs = lab5_inputs(Path(d.name)/"plugin")
        steps, reads = tp_design.steps("4", inputs, LOG)
        run = Path(d.name)/"T-tp-x"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part="4", reads=reads, inputs=inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=401),
                                                     test_profile=dict(plugins=[dict(file=PLUGIN)]))))
        items = [dict(name="Base.esm", kind="full", mod_index=0), dict(name="Second.esm", kind="full", mod_index=1),
                 dict(name=PLUGIN, kind="full", mod_index=2)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(tp4_log(reads, inputs, **k))
        return run

    def test_a_game_that_follows_the_engine_agrees_on_every_rule(self):
        run = self.run_folder()
        a = analyze_tp.analyse(run)
        self.assertTrue(a["cell"]["passed"], a["cell"])
        self.assertEqual({k: r["outcome"] for k, r in a["rules"].items()}, {k: "agrees" for k in tp_design.TP4_RULES})
        plan = json.loads((run/"plan.json").read_text())
        plan["test_profile"] = dict(plugins=[dict(file=PLUGIN, sha256="a" * 64, case_sha256="b" * 64,
                                                  writer_commit="1fb145f")])
        plan["plugin_installed_sha256"] = "c" * 64
        data = harness_result.build_tp(run, plan, {}, a, {}, "Linux under Proton, test profile", "c", "2026-12-13")
        self.assertEqual(data["experiment"], "TP4")
        self.assertEqual(data["models"]["rules"]["quest_stop_v1"]["outcome"], "agrees")
        self.assertEqual(harness_result.check(data), [])

    def test_a_game_that_departs_names_each_reading(self):
        a = analyze_tp.analyse(self.run_folder(departs=True))
        departs = {k: r["reading"] for k, r in a["rules"].items() if r["outcome"] == "departs"}
        self.assertEqual(departs, dict(quest_alias_match_placement_order_v1="last_placed",
                                       quest_alias_allow_disabled_v1="always", cond_flag_parameters_v1="not_alias",
                                       quest_stop_v1="not_delivered", quest_start_v1="fails",
                                       quest_on_stage_set_v1="first_entry"))
        self.assertTrue(all(r["profile"] == "test" for r in a["rules"].values()))

    def test_onload_without_3d_leaves_the_handler_rule_open(self):
        a = analyze_tp.analyse(self.run_folder(no3d=True))
        self.assertEqual(a["groups"]["G17"]["load"]["verdict"], "inconclusive")
        self.assertEqual(a["groups"]["G17"]["trigger"]["reading"], "delivered")
        self.assertEqual(a["rules"]["vm_event_handlers_v1"]["outcome"], "inconclusive")
        self.assertEqual(a["rules"]["vm_event_alias_scripts_v1"]["outcome"], "agrees")

    def test_a_failed_cell_check_voids_every_rule(self):
        run = self.run_folder()
        text = (run/"probe.log").read_text().replace(" formkind ", " formkind x ", 1)
        (run/"probe.log").write_text(text)
        a = analyze_tp.analyse(run)
        self.assertFalse(a["cell"]["passed"])
        self.assertEqual({r["outcome"] for r in a["rules"].values()}, {"inconclusive"})


if __name__ == "__main__":
    unittest.main()
