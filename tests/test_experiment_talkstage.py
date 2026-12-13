# SPDX-License-Identifier: MIT OR Apache-2.0
"""The talk stage's design and analysis (docs/tp7-protocol.md): the drives and their safety, the cell gate with the
global from the case, and the readings on a simulated game whose actor greets by priority and whose scenes log their
phases. Synthetic records, synthetic plugin bytes."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_tp
import analyze_tt
import test_profile as tp
import tp_design
import tt_design

REPO = Path(__file__).resolve().parents[1]
LOG = "osp_" + "0123456789abcdef" * 2
ROLES = [("g_gate", "GLOB"), ("stage", "CELL"), ("r_floor", "REFR"), ("r_entry", "REFR"), ("r_marker", "REFR"),
         ("a_actor", "ACHR"), ("q_high", "QUST"), ("q_low", "QUST"), ("q_scenes", "QUST"), ("t_hello", "DIAL"),
         ("l_hello", "INFO"), ("s_phases", "SCEN"), ("vt", "VTYP"), ("npc", "NPC_")]


def write_stage(folder):
    folder.mkdir(parents=True, exist_ok=True)
    plugin = folder/tt_design.PLUGIN_FILE
    plugin.write_bytes(b"synthetic talk stage bytes")
    ids = [dict(role=r, signature=s, object_id="%06X" % (0x800 + i)) for i, (r, s) in enumerate(ROLES)]
    greet = lambda role: [dict(role="t_" + role, subtype="GREE", lines=[dict(role="l_" + role, stage_fields=[10, 20])])]
    case = dict(masters=["Synthetic.esm"], globals=[dict(role="g_gate", value=0.0)],
                cells=[dict(role="stage", references=[dict(role="r_floor", base="Synthetic.esm:000101", position=[0, 0, 0]),
                                                      dict(role="r_entry", base="Synthetic.esm:000102", position=[0, -256, 0]),
                                                      dict(role="r_marker", base="Synthetic.esm:000103", position=[256, 256, 0])],
                            actors=[dict(role="a_actor", base="ours:npc", position=[0, 128, 0])])],
                quests=[dict(role="q_high", priority=90, topics=greet("high")), dict(role="q_low", priority=10, topics=greet("low")),
                        dict(role="q_scenes", priority=50, topics=[])])
    case_bytes = json.dumps(case).encode()
    (folder/"osp_test_talkstage.case.json").write_bytes(case_bytes)
    (folder/(plugin.name + ".ids.json")).write_text(json.dumps(ids))
    (folder/(plugin.name + ".scripts.json")).write_text(json.dumps([dict(script="osp_ts_frag_high")]))
    digest, case_digest = hashlib.sha256(plugin.read_bytes()).hexdigest(), hashlib.sha256(case_bytes).hexdigest()
    (folder/(plugin.name + ".sha256")).write_text(f"{digest}  {plugin.name}\n{case_digest}  osp_test_talkstage.case.json\n")
    return plugin, digest, case_digest


def stage_inputs(folder):
    plugin, digest, case_digest = write_stage(folder)
    with mock.patch.object(tt_design, "PLUGIN_SHA256", digest), mock.patch.object(tt_design, "CASE_SHA256", case_digest):
        return tt_design.make_inputs(tp.load_test_plugin(plugin, digest), 7)


def stage_log(reads, inputs, greet_low_first=False, dead=False):
    """The user log of a game in which the hello comes near the actor, the phases scene begins with its quest and
    waits for the gate, and the greeting is the running quest's of higher priority."""
    lo, out = inputs["load_order_base"], []
    actor = lo | inputs["actor"]["id"]
    running = dict(q_high=False, q_low=False, q_scenes=False)
    done = {q: set() for q in running}
    places = 0
    for r in reads:
        t, q, role = r["tag"], r["question"], r.get("role")
        ev = lambda text: out.append("osp ev " + text)
        if q == "stand":
            out.append(f"osp {t} player 0 -256 0 0 0 0 1")
        elif q == "formkind":
            out.append(f"osp {t} formkind {inputs['forms'][role]['id']} {inputs['forms'][role]['kind']}")
        elif q == "ref":
            ref = inputs["refs"][role]
            out.append(f"osp {t} ref {lo | ref['id']} {ref['base']} {lo | inputs['cell_id']} 0 1 "
                       + " ".join(str(v) for v in ref["position"]))
        elif q == "running":
            out.append(f"osp {t} running {int(running[r.get('quest', role)])}")
        elif q == "global":
            out.append(f"osp {t} global 0.0")
        elif q == "actor":
            out.append(f"osp {t} deadref {int(dead)} 0 1 {actor} {inputs['actor']['base']} {lo | inputs['cell_id']} 0 1 0 128 0")
        elif q == "stage":
            out.append(f"osp {t} stage {max(done[r['quest']] or {0})}")
        elif q == "stagedone":
            out.append(f"osp {t} stagedone {int(r['stage'] in done[r['quest']])}")
        elif q in tt_design_drives():
            out.append(f"osp {t} mark 1")
            if q == "console":
                places += 1
                if places == 1:
                    ev(f"line hello {actor} 1.0")
                if places == 2:
                    ev("scene timers phase5end 30.0"); ev("scene timers end 30.1")
            elif q == "gate":
                ev("scene phases phase1end 9.0"); ev("frag scenes 30_0 30 1 1 9.1"); ev("frag scenes 40_0 40 1 1 9.5")
                ev("frag scenes 50_0 50 1 1 9.6"); ev("frag scenes 70_0 70 1 1 10.0"); ev("scene phases end 10.0")
                done["q_scenes"] |= {30, 40, 50, 70}
            elif q == "activate":
                pick = "low" if (greet_low_first or not running["q_high"]) and running["q_low"] else "high"
                ev(f"frag {pick} 10_0 10 1 1 20.0"); ev(f"frag {pick} 20_0 20 1 1 22.0")
                done["q_" + pick] |= {10, 20}
        elif q == "startcall":
            running[r["quest"]] = True
            out.append(f"osp {t} start 0 -1 1 1 0")
            if r["quest"] == "q_high":
                out.append(f"osp {t} startref 0 {actor} {inputs['actor']['base']} {lo | inputs['cell_id']} 0 1 0 128 0")
                ev(f"talk init {actor}")
            if r["quest"] == "q_scenes":
                ev("scene phases begin 5.0"); ev("scene phases phase0begin 5.0")
        elif q == "stagecall":
            out.append(f"osp {t} stageset 0 0 1 1 {r['stage']} 1 1 0.0")
            if r["stage"] == 100:
                ev("frag scenes 100_0 100 1 1 12.0"); ev("scenestart timers 1 12.0"); ev("scene timers begin 12.0")
            elif r.get("nth") == 1:
                ev("frag scenes 120_0 120 1 1 15.0")
            done["q_scenes"].add(r["stage"])
        elif q == "stopcall":
            running[r["quest"]] = False
            out.append(f"osp {t} queststop 1 0 20")
        elif q == "activatecall":
            out.append(f"osp {t} activate 1 20.0")
        elif q == "setglobal":
            out.append(f"osp {t} setglobal 0.0 1.0")
        else:
            out.append(f"osp {t} mark 1")
    return "\n".join(out) + "\n"


def tt_design_drives():
    return analyze_tt.DRIVES


class TalkStageTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(); self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.inputs = stage_inputs(self.dir/"plugin")

    def test_the_protocol_is_pinned(self):
        text = (REPO/tt_design.PROTOCOL).read_bytes()
        self.assertEqual(hashlib.sha256(text).hexdigest(), tt_design.PROTOCOL_SHA256)
        for value in (tt_design.design_digest(), tt_design.PLUGIN_SHA256, tt_design.CASE_SHA256, tt_design.WRITER_COMMIT):
            self.assertIn(value.encode(), text)

    def test_inputs_and_safety(self):
        i = self.inputs
        self.assertEqual(i["greetings"]["q_high"]["priority"], 90)
        self.assertNotIn("a_actor", i["ref_roles"])           # the actor is read, not gated
        self.assertEqual(i["forms"]["a_actor"]["kind"], "reference")
        self.assertEqual(i["forms"]["l_hello"]["kind"], "form")
        st, reads = tt_design.steps("T", i, LOG)
        self.assertEqual(tt_design.safety(st, i), [])
        self.assertLessEqual(tt_design.describe(i)["T"]["expected_minutes"], 20)
        bad = [dict(commands=["player.setpos z 300"]), dict(commands=["setstage osptsscenes 110"]),
               dict(commands=[f'cgf "osp_probe.SetCount" "{LOG}" "k1" "A.esm" 1 "B.esm" 2 3'])]
        self.assertEqual(len(tt_design.safety(bad, i)), 3)
        with self.assertRaises(ValueError):
            tt_design.steps("W", i, LOG)

    def run_folder(self, **k):
        st, reads = tt_design.steps("T", self.inputs, LOG)
        run = self.dir/"T-tp-t"; run.mkdir()
        (run/"plan.json").write_text(json.dumps(dict(experiment=dict(part="T", reads=reads, inputs=self.inputs,
                                                                      design_sha256="d", protocol_sha256="p",
                                                                      design_version=1),
                                                     test_profile=dict(plugins=[dict(file=tt_design.PLUGIN_FILE)]))))
        items = [dict(name=f"S{n}.esm", kind="full", mod_index=n) for n in range(7)] + [
            dict(name=tt_design.PLUGIN_FILE, kind="full", mod_index=7)]
        (run/"ready.json").write_text(json.dumps(dict(plugins=dict(items=items))))
        (run/"probe.log").write_text(stage_log(reads, self.inputs, **k))
        return run

    def test_the_readings_on_a_simulated_game(self):
        a = analyze_tp.analyse(self.run_folder())
        self.assertTrue(a["cell"]["passed"], a["cell"])
        t = a["talk"]
        self.assertEqual(t["actor"]["reading"], "there_loaded_alive")
        self.assertTrue(t["alias"]["holds_actor"])
        self.assertEqual(t["hello"]["reading"], "near")
        self.assertTrue(t["phases"]["begins_with_quest"] and t["phases"]["waits_for_gate"] and t["phases"]["ended"])
        self.assertTrue(t["phases"]["actor_speaks"])
        self.assertEqual(t["timers"]["stage120"], [["120_0"], []])
        self.assertTrue(t["timers"]["ended_after_move"])
        self.assertEqual((t["greeting"]["1"]["reading"], t["greeting"]["2"]["reading"]), ("high", "low"))
        self.assertIn("greeting high then low", analyze_tt.summary(a))

    def test_a_dead_actor_and_a_failed_cell_check(self):
        a = analyze_tp.analyse(self.run_folder(dead=True))
        self.assertEqual(a["talk"]["actor"]["reading"], "not_as_written")
        a["void"] = True
        self.assertEqual(analyze_tt.summary(a), "readings void (cell check)")


if __name__ == "__main__":
    unittest.main()
