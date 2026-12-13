# SPDX-License-Identifier: MIT OR Apache-2.0
import contextlib
import ctypes
import io
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import run_experiment as h
from experiment_core import parse_sequence
from snapshot_index import Capture
import test_experiment_harness as fixtures
from analyze_e2 import exclude_preparation


class KeyboardTests(unittest.TestCase):
    def console(self):
        return h.Console(types.SimpleNamespace(pid=777,alive=lambda:True),50,mock.Mock())

    def test_map_is_complete_and_uses_physical_ansi_codes(self):
        expected=dict(zip("abcdefghijklmnopqrstuvwxyz",(0,11,8,2,14,3,5,4,34,38,40,37,46,45,31,35,12,15,1,17,32,9,13,7,16,6)))
        expected.update(zip("0123456789",(29,18,19,20,21,23,22,26,28,25)))
        expected[" "]=49
        expected["."]=47  # a jump's console output file name (ANSI period)
        self.assertEqual({c:v[0] for c,v in h.KEY_CODES.items() if c!="_"},expected)
        self.assertEqual(h.KEY_CODES["_"],(27,True))
        self.assertTrue(all(not h.KEY_CODES[c][1] for c in expected))

    def test_each_key_rechecks_focus_and_refuses_on_focus_loss(self):
        console=self.console()
        with mock.patch.object(console,"bring_to_front"),mock.patch.object(h,"front_pid",side_effect=[777,777,888]), \
             mock.patch.object(h,"press_key") as press,mock.patch.object(h.time,"sleep"):
            with self.assertRaisesRegex(RuntimeError,"no further keys"):console.action("qqq",toggle=True)
            self.assertEqual(press.call_args_list,[mock.call(50,False,.15),mock.call(12,False,.06)])
        with mock.patch.object(console,"bring_to_front"),mock.patch.object(h,"front_pid",return_value=888), \
             mock.patch.object(h,"press_key") as press:
            with self.assertRaises(RuntimeError):console.action("qqq")
            press.assert_not_called()

    def test_command_keys_include_shift_enter_and_console_delay(self):
        console=self.console();events=[]
        console.log.side_effect=lambda *a,**kw:events.append(a[0])
        with mock.patch.object(console,"bring_to_front"),mock.patch.object(h,"front_pid",return_value=777) as front, \
             mock.patch.object(h,"press_key",side_effect=lambda *a:events.append("key")) as press,mock.patch.object(h.time,"sleep") as sleep:
            console.execute("bat osp_a1")
        expected=[mock.call(50,False,.15)]+[mock.call(*h.KEY_CODES[c],.06) for c in "bat osp_a1"]+[mock.call(36,False,.06)]
        self.assertEqual(press.call_args_list,expected)
        self.assertEqual(front.call_count,len(expected));sleep.assert_called_once_with(.4)
        self.assertTrue(console.opened);self.assertEqual(console.text_actions,1)
        self.assertEqual(events[:3],["key","console_open","key"])
        with mock.patch.object(h,"press_key") as press:
            with self.assertRaises(ValueError):console.action("arbitrary text")
            press.assert_not_called()

    def test_bring_to_front_success_unavailable_and_exhausted(self):
        console=self.console()
        with mock.patch.object(h,"front_pid",side_effect=[1,777]), \
             mock.patch.object(h.subprocess,"run",return_value=types.SimpleNamespace(returncode=0,stdout="true")) as run, \
             mock.patch.object(h.time,"sleep"):
            console.bring_to_front();self.assertEqual(run.call_count,1)
            self.assertIn("777",run.call_args.args[0][-1])
        for result,message,count in ((types.SimpleNamespace(returncode=1,stdout=""),"unavailable",1),
                                     (types.SimpleNamespace(returncode=0,stdout="none"),"unavailable",1),
                                     (types.SimpleNamespace(returncode=0,stdout="true"),"front",20)):
            with self.subTest(message=message,count=count),mock.patch.object(h,"front_pid",return_value=1), \
                 mock.patch.object(h.subprocess,"run",return_value=result) as run,mock.patch.object(h.time,"sleep"):
                with self.assertRaisesRegex(RuntimeError,message):console.bring_to_front()
                self.assertEqual(run.call_count,count)

    def test_activation_claim_uses_actual_focus_and_system_events(self):
        console=self.console()
        with mock.patch.object(h,"front_pid",side_effect=[1,1,777]),mock.patch.object(h.time,"sleep"), \
             mock.patch.object(h.subprocess,"run",return_value=types.SimpleNamespace(returncode=0,stdout="true")) as run:
            console.bring_to_front()
        self.assertEqual(run.call_count,2)
        self.assertIn("unix id is 777",run.call_args.args[0][-1])

    def test_menu_keys_alternate_space_and_return_held_and_logged_whatever_the_pointer(self):
        console=self.console();console.title_key=36;after=[]
        console.after_key=after.append
        parks=[([720.0,405.0],[720.0,405.0]),RuntimeError("game window bounds unknown; pointer not moved"),
               ([720.0,405.0],[300.0,200.0]),([720.0,405.0],None)]
        with mock.patch.object(console,"action") as action,mock.patch.object(h,"mac_pointer",return_value=[5.0,6.0]), \
             mock.patch.object(h,"mac_park_pointer",side_effect=parks),mock.patch.object(h,"front_pid",return_value=777), \
             mock.patch.object(h,"mac_idle_seconds",return_value=0.4):
            for _ in range(4):self.assertTrue(console.nudge())
        self.assertEqual(console.nudges,4);self.assertEqual(after,[1,2,3,4])
        self.assertEqual(action.call_args_list,[mock.call(),mock.call(keys=(49,),hold=.35),mock.call(),mock.call(keys=(36,),hold=.35),
                                                mock.call(),mock.call(keys=(49,),hold=.35),mock.call(),mock.call(keys=(36,),hold=.35)])
        logged=[c.kwargs for c in console.log.call_args_list if c.args[0]=="title_key"]
        self.assertEqual([(e["sent"],e["count"],e["key"]) for e in logged],
                         [(True,1,"space"),(True,2,"return"),(True,3,"space"),(True,4,"return")])
        self.assertEqual(logged[1]["target"],None);self.assertIn("bounds unknown",logged[1]["pointer_after"])
        self.assertEqual((logged[0]["pointer_before"],logged[0]["front_pid"],logged[0]["idle_s"]),([5.0,6.0],777,0.4))
        with mock.patch.object(console,"action",side_effect=RuntimeError("not yet")):
            self.assertFalse(console.focus(required=False));self.assertFalse(console.nudge())
            with self.assertRaises(RuntimeError):console.focus()
        self.assertEqual(console.nudges,4)
        self.assertEqual(console.log.call_args_list[-1],mock.call("title_key",sent=False,reason="not yet"))

    def test_held_key_native_api_is_fully_fake(self):
        graphics=mock.Mock();core=mock.Mock();graphics.CGEventCreateKeyboardEvent.side_effect=[101,102,103,104]
        with mock.patch.object(h.ctypes,"CDLL",side_effect=[graphics,core]),mock.patch.object(h.time,"sleep") as sleep:
            h.press_key(27,True,.06)
        self.assertEqual(graphics.CGEventCreateKeyboardEvent.call_args_list,
                         [mock.call(None,56,True),mock.call(None,27,True),mock.call(None,27,False),mock.call(None,56,False)])
        self.assertEqual(core.CFRelease.call_args_list,[mock.call(n) for n in (101,102,103,104)])
        self.assertIn(mock.call(.06),sleep.call_args_list)

    def test_interruption_releases_held_key_and_shift(self):
        graphics=mock.Mock();core=mock.Mock();graphics.CGEventCreateKeyboardEvent.return_value=101
        with mock.patch.object(h.ctypes,"CDLL",side_effect=[graphics,core]), \
             mock.patch.object(h.time,"sleep",side_effect=[None,KeyboardInterrupt(),None]):
            with self.assertRaises(KeyboardInterrupt):h.press_key(27,True,.06)
        self.assertEqual(graphics.CGEventCreateKeyboardEvent.call_args_list[-2:],
                         [mock.call(None,27,False),mock.call(None,56,False)])


class SourceTests(unittest.TestCase):
    def fake(self,enabled=True,error=0):
        carbon=mock.Mock();core=mock.Mock()
        carbon.TISCopyCurrentKeyboardInputSource.return_value=1
        carbon.TISGetInputSourceProperty.return_value=11
        def string(value,buffer,*args):buffer.value=b"synthetic.original";return True
        core.CFStringGetCString.side_effect=string
        core.CFStringCreateWithCString.return_value=2;core.CFDictionaryCreate.return_value=3
        carbon.TISCreateInputSourceList.return_value=4;core.CFArrayGetCount.return_value=1 if enabled else 0
        core.CFArrayGetValueAtIndex.return_value=5;carbon.TISSelectInputSource.return_value=error
        return carbon,core,ctypes.c_void_p(10),(20,30)

    def test_query_select_and_release_original_native_objects(self):
        api=self.fake()
        with mock.patch.object(h,"_input_source_api",return_value=api):
            self.assertEqual(h.input_source("synthetic.enabled"),"synthetic.original")
        carbon,core,*_=api
        carbon.TISCreateInputSourceList.assert_called_once_with(3,False)
        carbon.TISSelectInputSource.assert_called_once_with(5)
        self.assertEqual(core.CFRelease.call_args_list,[mock.call(n) for n in (4,3,2,1)])
        api=self.fake()
        with mock.patch.object(h,"_input_source_api",return_value=api):self.assertEqual(h.input_source(),"synthetic.original")
        api[0].TISSelectInputSource.assert_not_called();api[1].CFRelease.assert_called_once_with(1)

    def test_disabled_selection_failure_and_non_text_never_enter_native_api(self):
        for enabled,error,message in ((False,0,"not enabled"),(True,1,"cannot select")):
            api=self.fake(enabled,error)
            with mock.patch.object(h,"_input_source_api",return_value=api):
                with self.assertRaisesRegex(RuntimeError,message):h.input_source("synthetic.disabled")
            self.assertEqual(api[1].CFRelease.call_count,4)
        with mock.patch.object(h,"_input_source_api",side_effect=AssertionError("native boundary")):
            for value in (mock.Mock(),42,[],True):
                with self.assertRaises(TypeError):h.input_source(value)
            for value in ("","não-ascii"):
                with self.assertRaises(ValueError):h.input_source(value)


class ExecutionTests(unittest.TestCase):
    def test_excludes_only_explicit_complete_preparation_pairs(self):
        snapshots={tag:{} for tag in ("ready","p00_heal_000","p00_damage_000","p00_heal_001","p00_damage_001")}
        filtered,tags=exclude_preparation(snapshots,dict(excluded_preparation_tags=["p00_heal_000","p00_damage_000"]))
        self.assertEqual(set(filtered),{"ready","p00_heal_001","p00_damage_001"})
        self.assertEqual(len(tags),2);self.assertEqual(len(snapshots),5)
        for excluded in (["ready"],["p00_heal_000"],["p99_heal_000","p99_damage_000"]):
            with self.assertRaises(ValueError):exclude_preparation(snapshots,dict(excluded_preparation_tags=excluded))

    def test_force_stimulus_preserves_wait_and_capture_boundaries(self):
        steps=parse_sequence("player.forceav synthetic_attribute 0\nwait 500\nsnapshot synthetic\nqqq\n")
        self.assertEqual(steps,[dict(commands=["player.forceav synthetic_attribute 0"]),dict(wait_ms=500),
                                dict(commands=["ospsnap"],tag="synthetic"),dict(quit=True)])

    def test_invalid_settle_and_scan_fail_before_permission_or_plan(self):
        with mock.patch.object(h,"require_accessibility",side_effect=AssertionError("permission")), \
             mock.patch.object(h,"prepare_plan",side_effect=AssertionError("plan")),contextlib.redirect_stderr(io.StringIO()):
            for args in (("--settle-seconds","nan"),("--settle-seconds","-1"),("--console-keycode-scan","128")):
                with self.assertRaises(SystemExit):h.main(["SMOKE",*args])

    def test_wait_for_idle_and_in_bottle_fail_closed(self):
        with mock.patch.object(h.subprocess,"check_output",side_effect=['"HIDIdleTime" = 119000000000','"HIDIdleTime" = 121000000000','synthetic window']), \
             mock.patch.object(h.time,"sleep") as sleep:
            self.assertEqual(h.wait_for_idle(),121);sleep.assert_called_once_with(1)
        with mock.patch.object(h.subprocess,"check_output",return_value="unknown"):
            with self.assertRaises(RuntimeError):h.wait_for_idle()
        with mock.patch.object(h.subprocess,"check_output",side_effect=['"HIDIdleTime" = 121000000000','Problem Reporter']):
            with self.assertRaisesRegex(RuntimeError,"Problem Reporter"):h.wait_for_idle()
        for returncode,text,expected in ((0,"WINEPREFIX=/b/GamesOther",False),(1,"/b/Games/drive_c/Steam",False),
                                         (0,"/b/Games/drive_c/Steam",True),(0,"WINEPREFIX=/b/Games extra",True)):
            with mock.patch.object(h.subprocess,"run",return_value=types.SimpleNamespace(returncode=returncode,stdout=text)):
                self.assertEqual(h.in_bottle(8,"/b/Games"),expected)

    def exercise(self,root,*,startup=False,scan=None,retry=False,fail=False,transition=False,screen=False,world=False,guard_failure=False,diagnostic=False):
        highball,docs,prepared=fixtures.HarnessTests().fixture(root)
        args=types.SimpleNamespace(highball=highball,documents=docs,prepared=prepared,experiment="SMOKE",design="minimal",
            output=root/"runs",console_keycode=50,start_timeout=1,snapshot_timeout=1,run_timeout=60,
            settle_seconds=12,input_source="synthetic.enabled",load_by_startup_command=startup,console_keycode_scan=scan,
            local_save_path=fixtures.TEST_SAVES)
        plan=h.prepare_plan(args);plan["plugin_matches"]=True
        if screen:plan["experiment"]["screen_capture_tags"]=["ready"]
        if diagnostic:plan["diagnostic_capture_tags"]=h.diagnostic_tags(dict(steps=[dict(tag="ready")]),"ready")
        if world:plan["steps"]=[dict(screenshot="synthetic_world"),dict(quit=True)]
        if guard_failure:plan["name"]="e2"
        if retry:plan["steps"]=[dict(commands=["ospsnap"],tag="synthetic"),dict(quit=True)]
        if transition:plan["steps"]=[dict(commands=["coc synthetic_cell"]),dict(wait_ms=12000),
                                    dict(commands=["ospsnap"],tag="synthetic"),dict(quit=True)]
        snapshot_dir=docs/"F4SE/osp-measure";session="synthetic-session"
        class Game:
            def __init__(self,*a):self.pid=777;self.identity=("synthetic","time");self.running=True
            def alive(self):return self.running
            def discover(self):return True
            def stop(self):self.running=False
        counter=[1];attempts=[];calls=[]
        def capture(n,tag,mode="full",event="console_snapshot"):
            value=dict(schema_version=4,session_id=session,sequence=n,event=event,tag=tag,capture_mode=mode,
                       capabilities=dict(light_capture=True),console_commands=["ospsnap","qqq","coc"])
            path=snapshot_dir/(session+"-"+str(n)+".json");path.write_text(json.dumps(value))
        def launch(*a,**kw):
            custom=(docs/"Fallout4Custom.ini").read_text()
            start=Path(plan["game_directory"])/(plan["batch"]+"_start.txt")
            self.assertEqual(start.exists(),startup)
            self.assertIn("sStartingConsoleCommand="+(plan["startup"] if startup else "")+"\n",custom)
            self.assertIn("sLocalSavePath="+fixtures.TEST_SAVES+"\\\n",custom)
            capture(1,"",event="post_load_game");return mock.Mock(pid=778)
        def action(console,command=None,toggle=False,keys=()):
            calls.append((command,toggle,keys,console.title_key))
            if fail:raise RuntimeError("synthetic UI failure")
            if command=="qqq":console.game.running=False
            elif command:
                if transition and command.endswith("_s1"):return
                attempts.append(console.keycode)
                if scan and console.keycode==scan[0]:return
                if retry and command.endswith("_s1") and attempts.count(console.keycode)==2:return
                counter[0]+=1
                tag="synthetic" if command.endswith("_s1") or (transition and command.endswith("_s3")) else "ready"
                capture(counter[0],plan["token"]+":"+tag,"light" if tag!="ready" else "full")
            if toggle:console.opened=not console.opened
        def poll(predicate,seconds,description):
            value=predicate()
            if not value:raise TimeoutError(description)
            return value
        screenshots=[]
        def screenshot(command,**kwargs):
            self.assertEqual(command[:4],["/usr/sbin/screencapture","-x","-t","jpg"])
            self.assertEqual(command[4:6],["-R","10,20,960,540"])
            screenshots.append(command[-1]);return types.SimpleNamespace(returncode=0)
        with mock.patch.object(h,"launch_preflight",return_value=dict(processes={1:'steam.exe'})), \
             mock.patch.object(h,"require_accessibility"),mock.patch.object(h,"process_list",return_value={1:"steam.exe"}), \
             mock.patch.object(h,"in_bottle",return_value=True),mock.patch.object(h,"OwnedGame",Game), \
             mock.patch.object(h.Console,"action",action),mock.patch.object(h,"poll",side_effect=poll), \
             mock.patch.object(h,"input_source",side_effect=["synthetic.original","synthetic.enabled"]) as sources, \
             mock.patch.object(h.subprocess,"Popen",side_effect=launch),mock.patch.object(h.time,"sleep") as sleep, \
             mock.patch.object(h.subprocess,"run",side_effect=screenshot), \
             mock.patch.object(h,"screen_capture_allowed",return_value=True), \
             mock.patch.object(h,"mac_window_bounds",return_value=(10,20,960,540)), \
             mock.patch.object(h,"guard_combat_capture",side_effect=RuntimeError("synthetic blocked world") if guard_failure else None), \
             mock.patch.object(h.signal,"signal"):
            error=None
            try:h.execute(plan,args)
            except RuntimeError as e:error=str(e)
        self.assertEqual(sources.call_args_list,[mock.call("synthetic.enabled"),mock.call("synthetic.original")])
        self.assertFalse((docs/"Fallout4Custom.ini").exists())
        expected=["ready.jpg"] if screen or diagnostic else []
        if world:expected.append("synthetic_world.jpg")
        if guard_failure:expected.append("ready_blocked.jpg")
        if error:expected.append("captures/failure.jpg")  # the window at the failure, before the game is stopped
        self.assertEqual(screenshots,[str(Path(plan["run_directory"])/n) for n in expected])
        self.assertIn(mock.call(12),sleep.call_args_list if not fail else [mock.call(12)])
        result=json.loads((Path(plan["run_directory"])/"result.json").read_text())
        return result,calls,error

    def test_menu_default_no_start_batch_and_legacy_opt_in(self):
        for startup in (False,True):
            with self.subTest(startup=startup),tempfile.TemporaryDirectory() as d:
                result,calls,error=self.exercise(Path(d),startup=startup)
                self.assertIsNone(error);self.assertTrue(result["success"])
                self.assertEqual(calls[0][-1],49 if startup else 36)

    def test_scan_rejected_then_ready_and_single_retries(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),scan=[10,50])
            self.assertIsNone(error);self.assertTrue(result["success"])
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),retry=True)
            self.assertIsNone(error);self.assertTrue(result["success"])
            self.assertEqual(sum(c[0] is not None and c[0].endswith("_s1") for c in calls),2)
            self.assertTrue([c[1] for c in calls if c[0] is not None and c[0].endswith("_s1")][-1])
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),scan=[10])
            self.assertIsNotNone(error);self.assertIn("candidate console key",result["failure"])

    def test_input_source_restored_after_ui_failure(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),fail=True)
            self.assertIsNotNone(error);self.assertFalse(result["success"])

    def test_cell_transition_does_not_toggle_console_during_loading(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),transition=True)
            self.assertIsNone(error);self.assertTrue(result["success"])
            self.assertFalse(any(command is None and toggle for command,toggle,*_ in calls))
            self.assertTrue(next(toggle for command,toggle,*_ in calls if command and command.endswith("_s3")))

    def test_diagnostic_screenshot_is_captured_by_harness_after_confirmed_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),screen=True)
            self.assertIsNone(error);self.assertTrue(result["success"])

    def test_diagnostic_captures_follow_the_named_snapshots_and_leave_the_plan(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),diagnostic=True)
            self.assertIsNone(error);self.assertTrue(result["success"])
            run=next(Path(d,"runs").iterdir())
            events=[json.loads(l) for l in (run/"harness.jsonl").read_text().splitlines()]
            self.assertEqual([e["tag"] for e in events if e["event"]=="diagnostic_capture"],["ready"])
        plan=dict(steps=[dict(commands=["ospsnap"],tag="p00_damage_000"),dict(wait_ms=500),dict(commands=["ospsnap"],tag="p01_damage_000")])
        self.assertEqual(h.diagnostic_tags(plan,"p00_damage_000, p01_damage_000"),["p00_damage_000","p01_damage_000"])
        for bad in ("p99_damage_000","p00_damage_000,p00_damage_000",",",",".join(["p00_damage_000"]*13)):
            with self.assertRaises(ValueError):h.diagnostic_tags(plan,bad)

    def test_world_screenshot_closes_console_and_guard_failure_retains_image_and_cleanup(self):
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),world=True)
            self.assertIsNone(error);self.assertTrue(result["success"])
            self.assertTrue(any(command is None and toggle for command,toggle,*_ in calls))
        with tempfile.TemporaryDirectory() as d:
            result,calls,error=self.exercise(Path(d),guard_failure=True)
            self.assertIn("blocked world",error);self.assertFalse(result["success"])
            self.assertFalse(result["cleanup_errors"])


if __name__=="__main__":unittest.main()
