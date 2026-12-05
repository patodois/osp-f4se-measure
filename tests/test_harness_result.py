# SPDX-License-Identifier: MIT OR Apache-2.0
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"tools"))
import harness_result as h


class HarnessResultTests(unittest.TestCase):
    def test_formula_from_the_shifted_bilinear_fit(self):
        terms = {"intercept": 85.0, "level_minus_one": 3.0000000000001, "endurance_minus_one": 5.0,
                 "level_minus_one*endurance_minus_one": 0.5}
        self.assertEqual(h.formula("health", terms), "80 + 5E + (L-1)(2.5 + 0.5E)")
        terms = {"intercept": 70.0, "level_minus_one": -2e-15, "agility_minus_one": 10.0,
                 "level_minus_one*agility_minus_one": 3e-16}
        self.assertEqual(h.formula("action_points", terms), "60 + 10A")

    def test_check_refuses_paths_ids_files_and_record_words(self):
        good = dict(result_format=1, kind="harness_experiment", experiment="E1", game={}, platform="p",
                    harness=dict(commit="d76fe23"), models={}, accepted_measurement=True,
                    evidence_sha256={"plan.json": "a" * 64})
        self.assertEqual(h.check(good), [])
        for bad in ("C:\\Users\\x", "/Users/x", "0A1B2C3D", "name.fos", "shot.png", "coc", "editor_id", "a cell"):
            data = dict(good, notes=bad)
            self.assertTrue(h.check(data), bad)
        self.assertTrue(h.check(dict(good, evidence_sha256={"x": "short"})))


class E2SummaryTests(unittest.TestCase):
    def test_e2_prediction_from_zero_resistance_and_conditional_status(self):
        import json, tempfile
        with tempfile.TemporaryDirectory() as directory:
            run = Path(directory)
            estimates = [dict(resistance=r, positive_windows=3, observed_loss_clusters={"x": 1},
                              candidate_cluster_mean=m, candidate_cluster_windows=2)
                         for r, m in ((0.0, 6.6), (10.0, 6.6 * (0.15 * 6.6 / 10) ** 0.365))]
            analysis = dict(conditional_hit_estimates=estimates, planned_windows=4, windows=[1, 2], rejected=[],
                            damage_settings=dict(fPhysicalDamageFactor=0.15, fPhysicalArmorDmgReductionExp=0.365),
                            resistance_power_fit=dict(observations=1), file_weapon=dict(base_damage=8))
            files = {"plan.json": dict(name="e2", plugin_installed_sha256="b" * 64), "result.json": dict(captures=[]),
                     "provenance.json": {}, "ready.json": dict(game=dict(version="1.10.163.0"), f4se=dict(version="0.6.23")),
                     "analysis-e2.json": analysis}
            for name, value in files.items():
                (run / name).write_text(json.dumps(value))
            data = h.build(run, "synthetic", "abc1234", "2026-12-05")
            row = data["models"]["damage_after_resistance"]["per_resistance"][1]
            self.assertAlmostEqual(row["residual"], 0, places=12)
            self.assertFalse(data["accepted_measurement"])
            self.assertEqual(h.check(data), [])


if __name__ == "__main__":
    unittest.main()
