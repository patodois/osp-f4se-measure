# SPDX-License-Identifier: MIT OR Apache-2.0
import contextlib,io,json,sys,tempfile
from pathlib import Path
import unittest
from unittest import mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
from combat_decomposition import baseline_types,decompose,transformed,clusters,combinations
from analyze_e2 import ap_progress,window_evidence
from experiment_core import parse_sequence,validate_command,patch_ini,FileTransaction
from combat_bounds import compare_candidate_bounds
from run_experiment import guard_combat_capture
import run_experiment as harness


def snap(ap=40,condition=100):
    return dict(player=dict(actor_values=[dict(form_id="synthetic_ap",current=ap,maximum=80),
        dict(form_id="synthetic_body",current=condition,maximum=100)]))


class RoundSixTests(unittest.TestCase):
    def test_multiple_types_explain_independent_synthetic_losses_and_ambiguity(self):
        baseline=baseline_types([4,6,8,4,6])
        self.assertEqual([r["magnitude"] for r in baseline["types"]],[4,6])
        self.assertTrue(baseline["nonprimitive_candidates"][0]["single_hit_not_excluded_by_zero_resistance_alone"])
        a=4*(.3*4/17)**.45;b=6*(.3*6/17)**.45
        report=decompose([a,a,b,2*a,a+b,3*a,99],baseline["types"],17,.3,.45)
        self.assertEqual(len(report["unexplained"]),1)
        self.assertFalse(report["hit_count_identified"])
        zero=decompose([12],baseline["types"],0,.3,.45)
        self.assertTrue(zero["groups"][0]["ambiguous"])
        self.assertEqual(zero["groups"][0]["simplest"]["candidate_hits"],2)

    def test_clustering_and_normalization_are_explicit_and_bounded(self):
        basis=baseline_types([4.000001,6,8])
        self.assertEqual(basis["types"][1]["normalization_ratio"],"3/2")
        self.assertNotEqual(basis["types"][1]["normalization_residual"],0)
        self.assertEqual(clusters([None,float("nan"),True,-1,0,2,2.00001])[0]["count"],2)
        self.assertEqual(transformed(4,1,.3,.45,(.05,.95)),3.8)
        self.assertAlmostEqual(transformed(4,1e9,.3,.45,(.01,.95)),.04)
        with self.assertRaises(ValueError):transformed(4,-1,.3,.45)
        self.assertEqual(len(combinations([{}]*10)),285)
        self.assertEqual(combinations([]),[])
        with self.assertRaises(ValueError):transformed(4,0,.3,.45,(-1,2))

    def test_candidate_bounds_are_distinguished_by_both_extremes_not_interior_fit(self):
        basis=baseline_types([4,6,8]);windows=[]
        for profile,(resistance,losses) in enumerate(((0,[4,6,8]),(1e-6,[3.48,5.22,6.96]),(1e9,[.68,1.02,1.36]))):
            windows += [dict(profile=profile,resistance=resistance,health_loss=v,tag=f'synthetic_{profile}_{i}') for i,v in enumerate(losses)]
        report=compare_candidate_bounds(windows,{'default':basis},{},.3,.45,.17,.87)
        self.assertEqual(report['models_explaining_all'],['coefficient_limits'])
        self.assertTrue(report['unique_within_candidate_set']);self.assertFalse(report['hit_count_identified'])
        zero=compare_candidate_bounds(windows[:3],{'default':basis},{},.3,.45,.17,.87)
        self.assertGreater(len(zero['models_explaining_all']),1)

    def test_one_unarmed_loss_cluster_does_not_identify_singleton_or_hit_count(self):
        basis=baseline_types([7,7])
        self.assertFalse(basis['hit_types_identified'])
        self.assertEqual([r['divisor'] for r in basis['r0_subdivision_aliases']],[2,3])
        self.assertEqual(basis['r0_subdivision_aliases'][0]['candidate_magnitudes'],[3.5])

    def test_ap_witness_accepts_zero_health_loss_and_rejects_constant_or_missing_ap(self):
        p=dict(time_probe=dict(form_id="synthetic_ap"),restore_actor_values=[dict(form_id="synthetic_body",editor_id="synthetic")])
        row=window_evidence(p,snap(40),snap(45),0)
        self.assertTrue(row["independent_time_signal"]);self.assertTrue(row["time_advanced"])
        self.assertFalse(window_evidence(p,snap(40),snap(40),1)["time_advanced"])
        self.assertFalse(ap_progress(snap(),{},p["time_probe"])["advanced"])
        self.assertFalse(ap_progress(snap(80),snap(81),p["time_probe"])["advanced"])

    def test_guard_stops_on_first_missing_witness_or_crippled_endpoint(self):
        p=dict(time_probe=dict(form_id="synthetic_ap"),restore_actor_values=[dict(form_id="synthetic_body",editor_id="synthetic")])
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'p00_heal_000.json').write_text(json.dumps(snap(40)))
            guard_combat_capture(p,'p00_damage_000',snap(45),root)
            with self.assertRaisesRegex(RuntimeError,"AP witness"):guard_combat_capture(p,'p00_damage_000',snap(40),root)
            with self.assertRaisesRegex(RuntimeError,"body-condition"):guard_combat_capture(p,'p00_damage_000',snap(45,0),root)
            (root/'ap_calibration_before.json').write_text(json.dumps(snap(40)))
            with self.assertRaisesRegex(RuntimeError,"calibration"):guard_combat_capture(p,'ap_calibration_after',snap(40),root)

    def test_screenshots_are_separate_steps_and_damageav_does_not_allow_save_commands(self):
        self.assertEqual(parse_sequence('player.damageav synthetic_ap 30\nscreenshot p00_world_start\nqqq'),
            [dict(commands=['player.damageav synthetic_ap 30']),dict(screenshot='p00_world_start'),dict(quit=True)])
        for line in ('save test','screenshot ../escape','screenshot a.png'):
            with self.assertRaises(ValueError):parse_sequence(line)

    def test_temporary_difficulty_preserves_original_ini_bytes_metadata(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);prefs=root/'prefs.ini';original=b'[GamePlay]\r\niDifficulty=2\r\n'
            prefs.write_bytes(original);before=prefs.stat();journal=root/'journal';journal.mkdir();t=FileTransaction(journal)
            t.stage_edit(prefs,lambda raw:patch_ini(raw,{('GamePlay','iDifficulty'):'3'}))
            self.assertIn(b'iDifficulty=3',prefs.read_bytes());t.restore()
            self.assertEqual(prefs.read_bytes(),original);self.assertEqual(prefs.stat().st_mtime_ns,before.st_mtime_ns)

    def test_difficulty_cannot_affect_e1_or_smoke(self):
        with mock.patch.object(harness,"require_accessibility",side_effect=AssertionError("permission")),contextlib.redirect_stderr(io.StringIO()):
            for experiment in ('E1','SMOKE'):
                with self.assertRaises(SystemExit):harness.main([experiment,'--difficulty','3'])


if __name__=='__main__':unittest.main()
