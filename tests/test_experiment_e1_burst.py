# SPDX-License-Identifier: MIT OR Apache-2.0
import contextlib
import ctypes
import io
import json
import os
import signal
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import run_experiment as harness
from snapshot_index import SnapshotIndex
from e1_design import ROLES, make_design, burst_commands
from burst_validation import point_projection, ready_projection, make_proof, require_proof
import test_experiment_harness as fixtures
from test_experiment_analysis import role_map, snapshot
import analyze_e1


class IndexTests(unittest.TestCase):
    def write(self,directory,sequence,tag,event="console_snapshot",session="synthetic"):
        path=directory/f"{session}-{sequence}.json"
        path.write_text(json.dumps(dict(session_id=session,sequence=sequence,tag=tag,event=event)))
        return path

    def test_each_capture_read_once_including_unmatched_polls(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);index=SnapshotIndex(root,set())
            self.write(root,1,"",event="post_load_game")
            original=Path.read_bytes;reads=[]
            def counted(path):
                # Existence probes may raise ENOENT; count successful file reads.
                raw=original(path);reads.append(path.name);return raw
            with mock.patch.object(Path,"read_bytes",counted):
                self.assertIsNotNone(index.find(loaded=True))
                for n in range(2,102):
                    for _ in range(3):self.assertIsNone(index.find(tag=str(n)))
                    self.write(root,n,str(n))
                    capture=index.find(tag=str(n))
                    self.assertEqual(json.loads(capture.raw)["tag"],str(n))
                for _ in range(10):self.assertIsNone(index.find(tag="missing"))
                index.assert_no_extra()
            self.assertEqual(len(reads),101)
            self.assertEqual(len(set(reads)),101)

    def test_gap_wrong_tag_wrong_sequence_and_extra_fail(self):
        for fault in ("gap","tag","sequence","session","extra"):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);index=SnapshotIndex(root,set())
                self.write(root,1,"",event="post_load_game");index.find(loaded=True)
                if fault=="gap":
                    self.write(root,3,"burst");self.assertIsNone(index.find(tag="burst"))
                    with self.assertRaises(ValueError):index.assert_no_extra()
                elif fault=="extra":
                    self.write(root,2,"burst");index.find(tag="burst");self.write(root,3,"burst")
                    with self.assertRaises(ValueError):index.assert_no_extra()
                else:
                    path=self.write(root,2,"bad" if fault=="tag" else "burst")
                    if fault in ("sequence","session"):
                        value=json.loads(path.read_text())
                        value["sequence" if fault=="sequence" else "session_id"]=42 if fault=="sequence" else "other"
                        path.write_text(json.dumps(value))
                    with self.assertRaises(ValueError):index.find(tag="burst")


class DesignTests(unittest.TestCase):
    def test_default_is_44_unique_points_and_sorted_levels(self):
        design=make_design();points=design["points"]
        self.assertEqual(len(points),44)
        self.assertEqual(len({(p["level"],tuple(p["attributes"].values())) for p in points}),44)
        self.assertEqual([p["level"] for p in points],sorted(p["level"] for p in points))
        for purpose,count in (("health",32),("action_points",6),("carry_weight",6)):
            self.assertEqual(sum(purpose in p["purposes"] for p in points),count)
        self.assertEqual(sum(any(s.startswith("negative:") for s in p["purposes"]) for p in points),4)
        self.assertEqual(len(make_design("full")["points"]),3500)
        validation=make_design("validation")
        self.assertEqual(len(validation["points"]),8)
        commands=burst_commands(design,{r:{"editor_id":"synthetic_"+r} for r in ROLES})
        self.assertEqual(commands.count("ospsnap"),44)
        self.assertFalse(any(c.startswith(("wait","snapshot","save")) for c in commands))

    def test_analyzer_uses_plan_ids_and_ready_settings_and_checks_controls(self):
        design=make_design();provenance=dict(actor_values=role_map(ROLES+("health","action_points","carry_weight")),
                                            base_health=17,health_sources=[])
        snapshots={"ready":snapshot(1,{}, {})}
        snapshots["ready"]["game_settings"]["items"]=[dict(name="synthetichealth",found=True,value=17)]
        for i,p in enumerate(design["points"]):
            p["id"]="renamed_"+str(i)
            attrs=p["attributes"];l=p["level"]
            snapshots[p["id"]]=snapshot(l,attrs,dict(health=17+4*attrs["endurance"]+(l-1)*(2+.25*attrs["endurance"]),
                action_points=11+3*attrs["agility"],carry_weight=29+7*attrs["strength"]))
            snapshots[p["id"]]["game_settings"]={"status":"omitted_by_request"}
        report=analyze_e1.analyze(provenance,snapshots,design)
        self.assertEqual(report["planned_samples"],44);self.assertEqual(report["accepted"],44)
        self.assertTrue(report["negative_controls_pass"]);self.assertFalse(report["settings_changed"])
        self.assertIn("synthetichealth",report["models"]["health"]["base_setting_matches"])
        negative=next(p for p in design["points"] if "negative:luck" in p["purposes"])
        for row in snapshots[negative["id"]]["player"]["actor_values"]:
            if row["form_id"]=="synthetic_health":row["maximum"]+=2
        self.assertFalse(analyze_e1.analyze(provenance,snapshots,design)["negative_controls_pass"])
        del snapshots[design["points"][0]["id"]]
        self.assertFalse(analyze_e1.analyze(provenance,snapshots,design)["all_planned_samples_accepted"])


class PermissionTests(unittest.TestCase):
    def test_trusted_preflight_has_no_other_work(self):
        with mock.patch.object(harness,"accessibility_status",return_value={"trusted":True}), \
             mock.patch.object(harness,"screen_capture_allowed",return_value=True), \
             mock.patch.object(harness,"mac_idle_seconds",return_value=130.0), \
             mock.patch.object(harness,"prepare_plan",side_effect=AssertionError("plan")), \
             mock.patch.object(Path,"mkdir",side_effect=AssertionError("write")), \
             contextlib.redirect_stdout(io.StringIO()) as stdout:
            self.assertEqual(harness.main(["--preflight"]),0)
            self.assertTrue(json.loads(stdout.getvalue())["trusted"])

    def test_ax_uses_nonprompting_api(self):
        query=mock.Mock(return_value=False)
        with mock.patch.object(ctypes,"CDLL",return_value=types.SimpleNamespace(AXIsProcessTrusted=query)):
            self.assertFalse(harness.accessibility_status()["trusted"])
            self.assertEqual(query.argtypes,[]);self.assertIs(query.restype,ctypes.c_bool)
            query.assert_called_once_with()

    def test_denied_has_no_writes_profile_lookup_process_or_launch(self):
        with mock.patch.object(harness,"accessibility_status",return_value={"trusted":False}), \
             mock.patch.object(harness,"screen_capture_allowed",return_value=True), \
             mock.patch.object(harness,"mac_idle_seconds",return_value=130.0), \
             mock.patch.object(harness,"prepare_plan",side_effect=AssertionError("read plan before permission")), \
             mock.patch.object(Path,"mkdir",side_effect=AssertionError("write")), \
             mock.patch.object(harness,"process_list",side_effect=AssertionError("process")), \
             mock.patch.object(harness.subprocess,"Popen",side_effect=AssertionError("launch")), \
             contextlib.redirect_stderr(io.StringIO()) as stderr:
            with self.assertRaises(SystemExit):harness.main(["SMOKE"])
            self.assertIn("Accessibility permission denied",stderr.getvalue())
            with self.assertRaises(RuntimeError):harness.execute({},None)
            with contextlib.redirect_stdout(io.StringIO()):self.assertEqual(harness.main(["--preflight"]),1)


class MockRunTests(unittest.TestCase):
    def test_validate_cli_uses_fresh_plans_same_save_and_invalidates_old_proof(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);prepared=root/"build/prepared";prepared.mkdir(parents=True)
            proof=prepared/"burst-validation.json";proof.write_text('{"passed":true}')
            calls=[]
            first=dict(name="e1",save="synthetic.fos",token="first",execution_mode="step")
            second=dict(first,token="second",execution_mode="burst")
            def execute(plan,args):
                self.assertFalse(json.loads(proof.read_text())["passed"])
                calls.append(plan)
                return root/plan["token"]
            with mock.patch.object(harness,"ROOT",root),mock.patch.object(harness,"require_accessibility"), \
                 mock.patch.object(harness,"prepare_plan",side_effect=[first,second]) as prepare, \
                 mock.patch.object(harness,"validation_context",return_value={"synthetic":"context"}), \
                 mock.patch.object(harness,"execute",side_effect=execute),mock.patch.object(harness,"wait_for_idle"), \
                 mock.patch.object(harness,"make_proof",return_value=dict(passed=True)), \
                 mock.patch.object(harness.signal,"signal"),contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(harness.main(["--validate-burst","--prepared",str(prepared),"--output",str(root/"build/runs")]),0)
            self.assertEqual([p["execution_mode"] for p in calls],["step","burst"])
            self.assertEqual(prepare.call_args_list[1].kwargs,dict(validation=True,mode="burst",save="synthetic.fos"))
            self.assertTrue(json.loads(proof.read_text())["passed"])
            self.assertFalse((prepared/".run.lock").exists())

    def test_normal_burst_refuses_missing_proof_before_files_or_launch(self):
        plan=dict(plugin_matches=True,name="e1",execution_mode="burst",validation=False)
        args=types.SimpleNamespace(prepared=Path("/synthetic"))
        with mock.patch.object(harness,"launch_preflight",side_effect=AssertionError('preflight before proof')), \
             mock.patch.object(harness,"require_accessibility"), \
             mock.patch.object(harness,"validation_context",return_value={}), \
             mock.patch.object(harness,"process_list",side_effect=AssertionError("process")), \
             mock.patch.object(Path,"mkdir",side_effect=AssertionError("write")), \
             mock.patch.object(harness.subprocess,"Popen",side_effect=AssertionError("launch")):
            with self.assertRaisesRegex(RuntimeError,"--validate-burst"):harness.execute(plan,args)

    def run_burst(self,root,*,extra=False,missing=False,smoke=False,no_ready=False,validation=True,existing_custom=False,ready_level=1):
        highball,docs,prepared=fixtures.HarnessTests().fixture(root)
        args=types.SimpleNamespace(highball=highball,documents=docs,prepared=prepared,experiment="SMOKE" if smoke else "E1",
            # The overall limit only bounds a mocked run; a slow two-core Windows
            # host needed more than one second for 45 journaled captures.
            design="minimal",output=root/"runs",console_keycode=50,start_timeout=.02,snapshot_timeout=.02,run_timeout=10,
            local_save_path=fixtures.TEST_SAVES)
        plan=harness.prepare_plan(args,validation=validation and not smoke);plan["plugin_matches"]=True
        focused=[]
        custom_path=docs/"Fallout4Custom.ini";original_custom=b"; synthetic\r\n[SaveGame]\r\nbDisableAutoSave=0\r\n"
        if existing_custom:
            custom_path.write_bytes(original_custom);custom_path.chmod(0o640)
            os.utime(custom_path,ns=(1234567890,2234567890));custom_stat=custom_path.stat()
        destination=docs/"F4SE/osp-measure"
        class Game:
            alive_now=True
            def __init__(self,*a):self.pid=999;self.identity=("synthetic/Fallout4.exe","synthetic-time")
            def discover(self):return True
            def alive(self):return self.alive_now
            def stop(self):self.alive_now=False
        def capture(n,tag,mode="light",event="console_snapshot"):
            value=dict(session_id="synthetic",sequence=n,tag=tag,event=event,schema_version=4,capture_mode=mode,
                player=dict(level=ready_level),
                capabilities=dict(light_capture=True),game_settings=dict(complete=True,values_complete=True,items=[]),
                console_commands=["setlevel","setav","ospsnap","qqq"])
            (destination/f"synthetic-{n}.json").write_text(json.dumps(value))
        def launch(*a,**kw):
            custom=(docs/"Fallout4Custom.ini").read_text()
            for line in ("bDisableAutoSave=1","bAllowScriptedAutosave=0","bAllowScriptedForceSave=0","bAlwaysActive=1",
                         "sLocalSavePath="+fixtures.TEST_SAVES+"\\"):
                self.assertIn(line,custom)
            capture(1,"",mode="full",event="post_load_game")
            return mock.Mock(pid=998)
        def action(console,command=None,toggle=False,keys=()):
            if command is None and not toggle:
                focused.append(True);return  # bring-to-front only, no typing
            self.assertTrue(focused,"the game must be brought to the front before any console text")
            if command=="qqq":
                console.game.alive_now=False
                if extra:capture(11,plan["token"]+":burst")
            elif command.endswith("_s0"):
                if not no_ready:capture(2,plan["token"]+":ready",mode="full")
            elif command.endswith("_s1"):
                points=plan["experiment"]["design"]["points"]
                for i,p in enumerate(points[:3] if missing else points):capture(i+3,plan["token"]+":burst")
            else:raise AssertionError(command)
            if toggle:console.opened=not console.opened
        # Every process, UI, signal and launch boundary is mocked.
        with mock.patch.object(harness,"launch_preflight",return_value=dict(processes={1:'steam.exe'})), \
             mock.patch.object(harness,"require_accessibility"), \
             mock.patch.object(harness,"validation_context",return_value={}), \
             mock.patch.object(harness,"require_proof",return_value=dict(ready_settings=dict(values_complete=True,items=[]),ready_player={})), \
             mock.patch.object(harness,"initial_projection",return_value={}), \
             mock.patch.object(harness,"process_list",return_value={1:"/synthetic/steam.exe"}), \
             mock.patch.object(harness,"in_bottle",return_value=True),mock.patch.object(harness,"OwnedGame",Game), \
             mock.patch.object(harness.Console,"action",action),mock.patch.object(harness.subprocess,"Popen",side_effect=launch), \
             mock.patch.object(harness.subprocess,"run",side_effect=AssertionError("unmocked UI/ps")), \
             mock.patch.object(harness.signal,"signal") as handlers,mock.patch.object(harness.os,"kill",side_effect=AssertionError("real signal")):
            failure=None
            try:run=harness.execute(plan,args)
            except RuntimeError as error:failure=str(error);run=Path(plan["run_directory"])
            # Cleanup ignores interrupts only while restoring, then gives the
            # next validation session its caller's handlers back.
            count=len(harness.HANDLED_SIGNALS)
            self.assertEqual([call.args[0] for call in handlers.call_args_list[-count:]],
                             list(harness.HANDLED_SIGNALS))
            if os.name!="nt":self.assertEqual(list(harness.HANDLED_SIGNALS),[signal.SIGINT,signal.SIGTERM,signal.SIGHUP])
            self.assertTrue(all(call.args[1]!=signal.SIG_IGN for call in handlers.call_args_list[-count:]))
        result=json.loads((run/"result.json").read_text())
        if existing_custom:
            after=custom_path.stat()
            self.assertEqual((after.st_atime_ns,after.st_mtime_ns,after.st_mode),(custom_stat.st_atime_ns,custom_stat.st_mtime_ns,custom_stat.st_mode))
            self.assertEqual(custom_path.read_bytes(),original_custom)
        else:self.assertFalse(custom_path.exists())
        self.assertFalse((destination/"control.tag").exists())
        self.assertEqual([p.name for p in Path(plan["game_directory"]).iterdir()],["f4se_loader.exe"])
        return result,failure

    def test_normal_e1_45_captures_three_actions_and_existing_ini_exact_rollback(self):
        with tempfile.TemporaryDirectory() as d:
            result,failure=self.run_burst(Path(d),validation=False,existing_custom=True)
            self.assertIsNone(failure);self.assertTrue(result["burst_validated"])
            self.assertTrue(result["measurement_accepted"])
            self.assertEqual(result["console_text_actions"],3)
            self.assertEqual(len(result["captures"]),45)

    def test_higher_level_save_is_refused_before_stimuli(self):
        with tempfile.TemporaryDirectory() as d:
            result,failure=self.run_burst(Path(d),ready_level=2)
            self.assertIsNotNone(failure);self.assertIn("cannot lower level",result["failure"])
            self.assertEqual(result["console_text_actions"],1)

    def test_burst_three_actions_light_captures_and_exact_count(self):
        with tempfile.TemporaryDirectory() as d:
            result,failure=self.run_burst(Path(d))
            self.assertIsNone(failure);self.assertTrue(result["success"])
            self.assertEqual(result["console_text_actions"],3)
            self.assertEqual(len(result["captures"]),9)  # validation: ready + 8
            self.assertEqual([r["sequence"] for r in result["captures"]],list(range(2,11)))

    def test_missing_extra_and_missing_ready_fail_with_restoration(self):
        for options in (dict(extra=True),dict(missing=True),dict(smoke=True,no_ready=True)):
            with self.subTest(options=options),tempfile.TemporaryDirectory() as d:
                result,failure=self.run_burst(Path(d),**options)
                self.assertFalse(result["success"]);self.assertIsNotNone(failure)
                if options.get("no_ready"):self.assertIn("ABNT2",result["failure"])

    def test_smoke_needs_only_ready_and_quit(self):
        with tempfile.TemporaryDirectory() as d:
            result,failure=self.run_burst(Path(d),smoke=True)
            self.assertIsNone(failure);self.assertEqual(result["console_text_actions"],2)
            self.assertEqual([r["tag"] for r in result["captures"]],["ready"])


class ProofTests(unittest.TestCase):
    def fixture(self,root):
        design=make_design("validation");roles=role_map(ROLES+("health","action_points","carry_weight"))
        paths=[]
        for mode in ("step","burst"):
            path=root/mode;path.mkdir();paths.append(path)
            plan=dict(execution_mode=mode,experiment=dict(design=design),save="synthetic.fos",token=mode)
            (path/"plan.json").write_text(json.dumps(plan))
            (path/"provenance.json").write_text(json.dumps(dict(actor_values=roles)))
            ready=dict(schema_version=4,capture_mode="full",session_id=mode,
                       game_settings=dict(complete=True,values_complete=True,items=[]))
            ready["player"]=snapshot(1,design["points"][0]["attributes"],dict(health=10,action_points=20,carry_weight=30))["player"]
            (path/"ready.json").write_text(json.dumps(ready));captures=[dict(tag="ready",path="ready.json")]
            for point in design["points"]:
                data=snapshot(point["level"],point["attributes"],dict(health=10,action_points=20,carry_weight=30))
                name=point["id"]+".json";(path/name).write_text(json.dumps(data));captures.append(dict(tag=point["id"],path=name))
            (path/"result.json").write_text(json.dumps(dict(success=True,captures=captures)))
        return paths

    def test_proof_replays_exact_evidence_and_rejects_stale_context_or_changes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);step,burst=self.fixture(root);inputs={"synthetic":"hash"}
            proof=make_proof(step,burst,inputs);path=root/"proof.json";path.write_text(json.dumps(proof))
            self.assertTrue(require_proof(path,inputs)["passed"])
            with self.assertRaises(RuntimeError):require_proof(path,{"synthetic":"other"})
            file=burst/"p0000.json";value=json.loads(file.read_text())
            next(row for row in value["player"]["actor_values"] if row["form_id"]=="synthetic_health")["maximum"]+=1
            file.write_text(json.dumps(value))
            with self.assertRaises(RuntimeError):require_proof(path,inputs)
            with self.assertRaises(ValueError):make_proof(step,burst,inputs)

    def test_projection_rejects_unapplied_stimuli_and_missing_ready(self):
        point=make_design("validation")["points"][0];roles=role_map(ROLES+("health","action_points","carry_weight"))
        data=snapshot(99,point["attributes"],dict(health=1,action_points=2,carry_weight=3))
        with self.assertRaises(ValueError):point_projection(data,point,roles)
        with self.assertRaises(ValueError):ready_projection({})

    def test_ready_preserves_raw_unknown_and_incomplete_values_without_losing_coverage(self):
        data=dict(schema_version=4,capture_mode="full",game_settings=dict(complete=True,values_complete=False,
            items=[dict(name="uSynthetic",lookup_completed=True,found=True,type="unknown",type_prefix="u",
                        value=42,raw_u32=42,value_encoding="raw_u32",errors=["synthetic unsupported type"])]))
        result=ready_projection(data)
        self.assertFalse(result["values_complete"])
        self.assertEqual(result["items"][0]["raw_u32"],42)

    def test_ready_compares_string_text_not_its_pointer_bits(self):
        def ready(pointer,text="synthetic"):
            return dict(schema_version=4,capture_mode="full",game_settings=dict(complete=True,values_complete=True,
                items=[dict(name="sSynthetic",lookup_completed=True,found=True,type="string",type_prefix="S",
                            value=text,raw_u32=pointer,value_encoding="decoded",errors=[]),
                       dict(name="uSynthetic",lookup_completed=True,found=True,type="unknown",type_prefix="u",
                            value=pointer,raw_u32=pointer,value_encoding="raw_u32",errors=[])]))
        self.assertNotIn("raw_u32",ready_projection(ready(1))["items"][0])
        self.assertEqual(ready_projection(ready(1))["items"][0],ready_projection(ready(2))["items"][0])
        self.assertNotEqual(ready_projection(ready(1)),ready_projection(ready(2)))
        self.assertNotEqual(ready_projection(ready(1)),ready_projection(ready(1,"other")))

    def test_validation_rejects_reused_session_or_different_save(self):
        for fault in ("save","session"):
            with self.subTest(fault=fault),tempfile.TemporaryDirectory() as d:
                step,burst=self.fixture(Path(d))
                file=burst/("plan.json" if fault=="save" else "ready.json")
                data=json.loads(file.read_text())
                data["save" if fault=="save" else "session_id"]="other.fos" if fault=="save" else "step"
                file.write_text(json.dumps(data))
                with self.assertRaises(ValueError):make_proof(step,burst,{})


if __name__=="__main__":unittest.main()
