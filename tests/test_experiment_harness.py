# SPDX-License-Identifier: MIT OR Apache-2.0
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import experiment_core as core
import run_experiment as harness
from e1_design import ROLES

# macOS: the test save folder the fixture's runs name with --local-save-path.
TEST_SAVES="SavesTesteOSP"

class FileTests(unittest.TestCase):
    def test_ini_encoding_duplicates_and_unrelated_bytes(self):
        original=b"; note\r\n[MAIN]\r\nbSaveOnWait=1\r\n[AudioMenu]\r\nfAudioMasterVolume=1.0\r\nfVal7=.5\r\nuID7=123\r\n[General]\r\nkeep=unchanged\r\n"
        for prefix,encoding in ((b"","latin-1"),(b"\xef\xbb\xbf","utf-8"),(b"\xff\xfe","utf-16-le")):
            value=prefix+original.decode("latin-1").encode(encoding)
            changed=core.muted_no_autosave(value)
            text=changed[len(prefix):].decode(encoding)
            self.assertIn("bSaveOnWait=0\r\n",text)
            self.assertIn("fAudioMasterVolume=0\r\n",text)
            self.assertIn("fVal7=0\r\n",text)
            self.assertIn("uID7=123\r\n",text)
            self.assertEqual(text.count("[General]"),1)
            self.assertIn("keep=unchanged\r\n",text)
        changed=core.patch_ini(b"[A]\nx=1\n[A]\nx=2\n",{("A","x"):0})
        self.assertEqual(changed.count(b"x=0"),2)

    @unittest.skipIf(os.name=="nt","POSIX permission bits; Windows keeps only the read-only flag")
    def test_restore_exact_bytes_mode_mtime_and_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);journal=root/"backups";journal.mkdir()
            existing,new=root/"prefs.ini",root/"new.txt"
            original=b"\xff\xfeA\x00\r\x00\n\x00";existing.write_bytes(original)
            existing.chmod(0o640);os.utime(existing,ns=(1234567890,2234567890))
            metadata=existing.stat()
            transaction=core.FileTransaction(journal)
            transaction.stage_many([(existing,b"changed"),(new,b"temporary")])
            core.FileTransaction.recover(journal)
            self.assertEqual(existing.read_bytes(),original)
            self.assertEqual(existing.stat().st_mtime_ns,metadata.st_mtime_ns)
            self.assertEqual(existing.stat().st_mode&0o777,0o640)
            self.assertFalse(new.exists())
            self.assertTrue(json.loads((journal/"journal.json").read_text())["restored"])

    def test_latest_save_no_mutation_and_save_changes_detected(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for index in range(2):
                p=root/(f"synthetic{index}.fos");p.write_bytes(bytes([index]));os.utime(p,ns=(index+1,index+1))
            before=core.save_inventory(root)
            self.assertEqual(core.latest_save(root).name,"synthetic1.fos")
            self.assertEqual(before,core.save_inventory(root))
            (root/"synthetic1.fos").write_bytes(b"different")
            self.assertNotEqual(before,core.save_inventory(root))

    def test_sequence_rejects_saving_and_nesting(self):
        steps=core.parse_sequence("# synthetic\nplayer.setlevel 2\nwait 10\nsnapshot synthetic\nqqq\n")
        self.assertEqual(steps[-1],{"quit":True})
        self.assertEqual(steps[1],{"wait_ms":10})
        for command in ("save forbidden","quicksave","bat other","player.setlevel 2; save bad","tgm"):
            with self.assertRaises(ValueError):core.parse_sequence(command)
        for source in ("wait -1","wait 60001","wait 4 extra","qqq\nsnapshot bad","snapshot same\nsnapshot same"):
            with self.assertRaises(ValueError):core.parse_sequence(source)


class OwnershipTests(unittest.TestCase):
    @unittest.skipIf(os.name=="nt","POSIX signals; test_experiment_windows covers the Windows stop")
    def test_only_verified_pid_is_signaled_and_reuse_is_ignored(self):
        game=harness.OwnedGame("synthetic","/bottle",{1},lambda *a,**k:None)
        game.pid=999;game.identity=("/bottle/Fallout4.exe","time");game.launched=1000.5
        with mock.patch.object(game,"alive",side_effect=[True,True,False,False]), \
             mock.patch.object(harness,"is_game",return_value=True), \
             mock.patch.object(harness,"started_at",return_value=1001.0),mock.patch.object(harness.os,"kill") as kill:
            game.stop();kill.assert_called_once_with(999,signal.SIGTERM)
        with mock.patch.object(game,"alive",return_value=False),mock.patch.object(harness.os,"kill") as kill:
            game.stop();kill.assert_not_called()
        # A process that started before this run's launch, or whose start time
        # cannot be read, or that is no longer the game image, is never signaled.
        for is_game,started in ((True,900.0),(True,None),(False,1001.0)):
            with mock.patch.object(game,"alive",return_value=True),mock.patch.object(harness,"is_game",return_value=is_game), \
                 mock.patch.object(harness,"started_at",return_value=started),mock.patch.object(harness.os,"kill") as kill:
                with self.assertRaises(RuntimeError):game.stop()
                kill.assert_not_called()

    def test_discovery_adopts_only_the_single_new_game_started_after_launch(self):
        log=lambda *a,**k:None
        def game(launched=1000.5):
            g=harness.OwnedGame("synthetic","/bottle",{1},log);g.launched=launched;return g
        listing={1:"old",7:'C:\\Games\\Fallout4.exe',8:'/bin/zsh -c grep "Fallout4.exe"'}
        comm={7:'C:\\Games\\Fallout4.exe',8:"/bin/zsh"}
        with mock.patch.object(harness,"process_list",return_value=listing), \
             mock.patch.object(harness,"process_comm",side_effect=lambda pid:comm[pid]), \
             mock.patch.object(harness,"process_identity",return_value=("game","time")):
            with mock.patch.object(harness,"started_at",return_value=1002.0):
                g=game();self.assertTrue(g.discover());self.assertEqual(g.pid,7)
            with mock.patch.object(harness,"started_at",return_value=990.0):
                with self.assertRaises(RuntimeError):game().discover()
            with mock.patch.object(harness,"started_at",return_value=1002.0):
                self.assertFalse(harness.OwnedGame("synthetic","/bottle",{1,7},log).discover())
                with self.assertRaises(RuntimeError):game(None).discover()
        two={7:'C:\\Games\\Fallout4.exe',9:'C:\\Other\\Fallout4.exe'}
        with mock.patch.object(harness,"process_list",return_value=two), \
             mock.patch.object(harness,"process_comm",side_effect=lambda pid:two[pid]):
            with self.assertRaises(RuntimeError):game().discover()

    def test_steam_is_recognized_by_its_path_inside_the_bottle(self):
        for output,expected in (("/b/Games/drive_c/Program Files (x86)/Steam/steam.exe \n",True),
                                ("C:\\Steam\\steam.exe WINEPREFIX=/b/Games\n",True),
                                ("/other/drive_c/Steam/steam.exe\n",False)):
            with mock.patch.object(harness.subprocess,"run",return_value=mock.Mock(returncode=0,stdout=output)):
                self.assertEqual(harness.in_bottle(5,"/b/Games"),expected)

    def test_ps_identity_uses_exact_pid_and_command(self):
        with mock.patch.object(harness.subprocess,"run",side_effect=[mock.Mock(returncode=0,stdout="game\n"),mock.Mock(returncode=0,stdout="started\n")]) as run:
            self.assertEqual(harness.process_identity(42),("game","started"))
            self.assertEqual(run.call_args_list[0].args[0],["/bin/ps","-ww","-p","42","-o","command="])
        self.assertTrue(harness.game_command('/wine/preloader "C:\\Program Files\\Fallout4.exe"'))
        self.assertFalse(harness.game_command('/wine/preloader GameOverlayUI.exe "C:\\Fallout4.exe"'))


class HarnessTests(unittest.TestCase):
    def fixture(self,root):
        highball=root/"Highball";engine=highball/"engines/synthetic";bottle=highball/"bottles/Test"
        game=bottle/"drive_c/game";game.mkdir(parents=True)
        (engine/"engine/bin").mkdir(parents=True);(engine/"engine/bin/wine").write_bytes(b"synthetic")
        (engine/"manifest.json").write_text(json.dumps({"arch":"x86_64","baseEnv":{"WINEDEBUG":"fixme-all"}}))
        (bottle/"bottle.json").write_text(json.dumps({"sync":"msync"}))
        loader=game/"f4se_loader.exe";loader.write_bytes(b"synthetic")
        (highball/"logs").mkdir()
        (highball/"logs/test-f4se_loader.exe.log").write_text(f"# gin synthetic bottle=Test renderer=dxvk\n# wine {loader}\n# sync=none (bottle asks msync) winver=win10 dpi=96\n")
        # macOS: the owner's own saves stay in Saves and are never loaded; the
        # test save is in a folder of its own named by --local-save-path.
        docs=root/"Documents";(docs/"Saves").mkdir(parents=True);(docs/TEST_SAVES).mkdir()
        (docs/"Saves/owner.fos").write_bytes(b"owner")
        (docs/TEST_SAVES/"synthetic.fos").write_bytes(b"synthetic")
        (docs/"Fallout4Prefs.ini").write_bytes(b"[AudioMenu]\r\nfAudioMasterVolume=1\r\n")
        prepared=root/"prepared";prepared.mkdir()
        (prepared/"e1.json").write_text(json.dumps({"name":"e1","sequence":"e1.txt","provenance":"provenance.json"}))
        (prepared/"e1.txt").write_text("snapshot synthetic\nqqq\n")
        (prepared/"provenance.json").write_text(json.dumps(dict(actor_values={r:dict(editor_id="synthetic_"+r,form_id="synthetic_"+r) for r in ROLES})))
        return highball,docs,prepared

    def test_dry_run_has_no_writes_process_or_ui(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);highball,docs,prepared=self.fixture(root)
            before={str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()}
            with contextlib.redirect_stdout(io.StringIO()) as stdout, \
                 mock.patch.object(harness,"process_list",side_effect=AssertionError("process call in dry-run")), \
                 mock.patch.object(harness.subprocess,"Popen",side_effect=AssertionError("launch in dry-run")):
                self.assertEqual(harness.main(["E1","--dry-run","--highball",str(highball),"--documents",str(docs),"--prepared",str(prepared),
                                               "--local-save-path",TEST_SAVES]),0)
            display=json.loads(stdout.getvalue())
            self.assertTrue(display["dry_run"])
            self.assertEqual(display["snapshot_count"],45)
            self.assertEqual(display["console_text_actions"],3)
            self.assertEqual(display["wait_ms"],0)
            self.assertEqual((display["local_save_path"],Path(display["save"]).parent.name),(TEST_SAVES,TEST_SAVES))
            self.assertEqual(display["profile"]["platform"],"macos-wine")
            self.assertEqual(before,{str(p):p.read_bytes() for p in root.rglob('*') if p.is_file()})

    def test_launch_failure_restores_all_external_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);highball,docs,prepared=self.fixture(root)
            args=mock.Mock(highball=highball,documents=docs,experiment="E1",design="minimal",prepared=prepared,
                           output=root/"runs",console_keycode=50,start_timeout=0.1,snapshot_timeout=0.1,run_timeout=1,
                           local_save_path=TEST_SAVES)
            plan=harness.prepare_plan(args,validation=True);plan["plugin_matches"]=True
            prefs=(docs/"Fallout4Prefs.ini").read_bytes();saves=core.save_inventory(docs/TEST_SAVES)
            owner=core.save_inventory(docs/"Saves")
            with mock.patch.object(harness,"launch_preflight",return_value=dict(processes={1:'steam.exe'})), \
                 mock.patch.object(harness,"require_accessibility"), \
                 mock.patch.object(harness,"process_list",return_value={1:"/synthetic/steam.exe"}), \
                 mock.patch.object(harness,"in_bottle",return_value=True), \
                 mock.patch.object(harness.subprocess,"Popen",side_effect=RuntimeError("synthetic launch failure")), \
                 mock.patch.object(harness.signal,"signal"):
                with self.assertRaises(RuntimeError):harness.execute(plan,args)
            self.assertEqual((docs/"Fallout4Prefs.ini").read_bytes(),prefs)
            self.assertFalse((docs/"Fallout4Custom.ini").exists())
            self.assertEqual(saves,core.save_inventory(docs/TEST_SAVES))
            self.assertEqual(owner,core.save_inventory(docs/"Saves"))
            self.assertEqual([p.name for p in Path(plan["game_directory"]).iterdir()],["f4se_loader.exe"])
            self.assertTrue(json.loads((Path(plan["run_directory"])/"originals/journal.json").read_text())["restored"])

    def test_hung_load_stops_only_owned_game_and_restores_inis(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);highball,docs,prepared=self.fixture(root)
            args=mock.Mock(highball=highball,documents=docs,experiment="E1",design="minimal",prepared=prepared,
                           output=root/"runs",console_keycode=50,start_timeout=.1,snapshot_timeout=.1,run_timeout=1,
                           local_save_path=TEST_SAVES)
            plan=harness.prepare_plan(args,validation=True);plan["plugin_matches"]=True
            before=(docs/"Fallout4Prefs.ini").read_bytes()
            class Game:
                stopped=False
                def __init__(self,*a):self.pid=999;self.identity=("synthetic/Fallout4.exe","synthetic-time")
                def discover(self):return True
                def stop(self):Game.stopped=True
            with mock.patch.object(harness,"launch_preflight",return_value=dict(processes={1:'steam.exe'})), \
                 mock.patch.object(harness,"require_accessibility"), \
                 mock.patch.object(harness,"process_list",return_value={1:"/synthetic/steam.exe"}), \
                 mock.patch.object(harness,"in_bottle",return_value=True),mock.patch.object(harness,"OwnedGame",Game), \
                 mock.patch.object(harness.subprocess,"Popen",return_value=mock.Mock(pid=998)), \
                 mock.patch.object(harness,"poll",side_effect=[True,TimeoutError("synthetic hung load")]), \
                 mock.patch.object(harness.signal,"signal"),mock.patch.object(harness.os,"kill") as kill:
                with self.assertRaises(RuntimeError):harness.execute(plan,args)
                kill.assert_not_called()
            self.assertTrue(Game.stopped)
            self.assertEqual((docs/"Fallout4Prefs.ini").read_bytes(),before)
            self.assertFalse((docs/"Fallout4Custom.ini").exists())


if __name__=="__main__":unittest.main()
