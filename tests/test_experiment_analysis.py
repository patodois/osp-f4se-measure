# SPDX-License-Identifier: MIT OR Apache-2.0
import copy
from pathlib import Path
import sys
import unittest
import struct

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import analyze_e1 as e1
import analyze_e2 as e2
from analysis_common import fit
from e1_design import make_design


def role_map(roles):
    return {role:{"form_id":"synthetic_"+role} for role in roles}


def snapshot(level,attributes,outcomes,resistance=0):
    rows=[]
    for role,value in {**attributes,**outcomes,"damage_resist":resistance}.items():
        rows.append(dict(form_id="synthetic_"+role,base=value,current=value,maximum=value))
    rows.append(dict(form_id="synthetic_condition",base=100,current=100,maximum=100))
    return dict(player=dict(level=level,actor_values=rows),game_settings=dict(items=[]),tick_ms=1)


class AnalysisTests(unittest.TestCase):
    def test_identifies_synthetic_formula_and_independent_record_base(self):
        design=make_design()
        snapshots={"ready":snapshot(1,{}, {})}
        for point in design["points"]:
            level=point["level"];attributes=point["attributes"]
            outcomes=dict(health=17+4*attributes["endurance"]+(level-1)*(2+.25*attributes["endurance"]),
                          action_points=11+3*attributes["agility"],carry_weight=29+7*attributes["strength"])
            snapshots[point["id"]]=snapshot(level,attributes,outcomes)
            snapshots[point["id"]]["game_settings"]={"status":"omitted_by_request"}
        provenance=dict(actor_values=role_map(e1.SPECIAL+("health","action_points","carry_weight")),
                        base_health=17,health_sources=[{"synthetic":True,"value":8},{"synthetic":True,"value":9}])
        report=e1.analyze(provenance,snapshots,design)
        health=report["models"]["health"]
        self.assertTrue(health["consistent_with_bilinear_model"])
        self.assertTrue(health["record_base_check"]["matches"])
        self.assertAlmostEqual(health["level_gain_at_zero_attributes"],2)
        self.assertAlmostEqual(health["terms"]["level_minus_one*endurance_minus_one"],.25)
        self.assertAlmostEqual(report["models"]["action_points"]["derived_base_at_level_one_zero_attributes"],11)
        bad=copy.deepcopy(snapshots[design["points"][0]["id"]]);bad["player"]["level"]=999
        snapshots[design["points"][0]["id"]]=bad
        self.assertEqual(len(e1.analyze(provenance,snapshots,design)["rejected"]),1)

    def test_missing_and_rank_deficient_data_is_not_certified(self):
        with self.assertRaises(ValueError):fit([[1,1],[1,1]],[2,2])
        report=e1.analyze(dict(actor_values={},base_health=0,health_sources=[]),{},make_design())
        self.assertFalse(report["models"]["health"]["identified"])

    def test_combat_losses_and_conditional_power_fit(self):
        provenance=dict(actor_values=role_map(("health","damage_resist")),weapon_base_damage=4,
                        restore_actor_values=[dict(form_id="synthetic_condition",editor_id="synthetic_condition")],
                        weapon={"form_id":"synthetic_weapon"},armor={"form_id":"synthetic_armor"},
                        weapon_damage_source={"synthetic":True},armor_legacy_rating=2)
        snapshots={}
        for profile,(resistance,loss) in enumerate(((5,6),(20,3))):
            for index in range(3):
                before=snapshot(1,{},dict(health=100),resistance)
                after=copy.deepcopy(before)
                after["player"]["actor_values"][0]["current"]-=loss if index<2 else 2*loss
                snapshots[f"p{profile:02d}_heal_{index:03d}"]=before
                snapshots[f"p{profile:02d}_damage_{index:03d}"]=after
        report=e2.analyze(provenance,snapshots)
        self.assertEqual([r["candidate_damage_per_hit"] for r in report["conditional_hit_estimates"]],[6,3])
        self.assertFalse(report["conditional_hit_estimates"][0]["hit_count_identified"])
        self.assertAlmostEqual(report["resistance_power_fit"]["resistance_exponent"],-.5)
        snapshots["p00_damage_000"]["player"]["actor_values"][-1]["current"]=0
        crippled=e2.analyze(provenance,snapshots)
        self.assertEqual(len(crippled["windows"]),5)
        self.assertTrue(crippled["observations"][0]["crippled"])
        self.assertIn("crippled",crippled["rejected"][0]["reason"])
        snapshots["p00_damage_000"]["player"]["actor_values"][-1]["current"]=100
        missing=e2.analyze({**provenance,"restore_actor_values":[]},snapshots)
        self.assertFalse(missing["windows"]);self.assertEqual(len(missing["rejected"]),6)
        for value in snapshots.values():value["player"]["actor_values"][0]["current"]=100
        zero=e2.analyze(provenance,snapshots)
        self.assertEqual(zero["status"],"inconclusive_no_damage")
        self.assertFalse(zero["windows"]);self.assertEqual(len(zero["observations"]),6)
        self.assertTrue(all("progress unverified" in row["reason"] for row in zero["rejected"]))

    def test_cluster_grouping_does_not_round_values_used_in_power_fit(self):
        provenance=dict(actor_values=role_map(("health","damage_resist")),weapon_base_damage=8,
                        restore_actor_values=[dict(form_id="synthetic_condition",editor_id="synthetic_condition")],
                        weapon=dict(form_id="synthetic"),armor=dict(form_id="synthetic"),
                        weapon_damage_source={},armor_legacy_rating=0)
        snapshots={}
        for profile,resistance in enumerate((10,50,100)):
            loss=6.6*(.15*6.6/resistance)**.365
            for index in range(3):
                before=snapshot(1,{},dict(health=100),resistance);after=copy.deepcopy(before)
                next(r for r in after["player"]["actor_values"] if r["form_id"]=="synthetic_health")["current"]-=loss
                snapshots[f"p{profile:02d}_heal_{index:03d}"]=before
                snapshots[f"p{profile:02d}_damage_{index:03d}"]=after
        report=e2.analyze(provenance,snapshots)
        self.assertAlmostEqual(report["resistance_power_fit"]["resistance_exponent"],-.365,places=9)
        self.assertNotEqual(report["conditional_hit_estimates"][0]["candidate_damage_per_hit"],
                            report["conditional_hit_estimates"][0]["candidate_cluster_mean"])

    def test_time_evidence_rejects_zero_and_separates_crippled_or_missing_conditions(self):
        provenance=dict(restore_actor_values=[dict(form_id="synthetic_condition",editor_id="synthetic")])
        before=snapshot(1,{},dict(health=100));after=copy.deepcopy(before)
        self.assertFalse(e2.window_evidence(provenance,before,after,0)["time_advanced"])
        self.assertTrue(e2.window_evidence(provenance,before,after,1)["time_advanced"])
        after["player"]["actor_values"][-1]["current"]=0
        row=e2.window_evidence(provenance,before,after,1)
        self.assertTrue(row["crippled"]);self.assertTrue(row["body_restored_before"])
        self.assertFalse(e2.window_evidence({},before,after,1)["body_conditions_known"])
        before["player"]["actor_values"][-1]["current"]=10
        self.assertFalse(e2.window_evidence(provenance,before,after,1)["body_restored_before"])


if __name__=="__main__":unittest.main()
