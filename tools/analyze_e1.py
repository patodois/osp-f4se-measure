#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
import argparse
import json
import math
from pathlib import Path
from analysis_common import actor_values, fit, load_run, matches_settings, numeric_settings
from experiment_core import write_json
from e1_design import ROLES as SPECIAL
from burst_validation import point_projection


def analyze(provenance,snapshots,design):
    ready=snapshots.get("ready",{})
    settings=numeric_settings(ready)
    observations={};rejected=[];settings_changed=[]
    for point in design["points"]:
        tag=point["id"];snapshot=snapshots.get(tag)
        if snapshot is None:
            rejected.append(dict(tag=tag,reason="missing planned snapshot"));continue
        try:
            projection=point_projection(snapshot,point,provenance["actor_values"])
            observations[tag]=(point,projection)
        except (ValueError,KeyError,TypeError) as error:
            rejected.append(dict(tag=tag,reason=str(error)));continue
        section=snapshot.get("game_settings",{})
        if section.get("status")!="omitted_by_request" and numeric_settings(snapshot)!=settings:
            settings_changed.append(tag)
    models={}
    for role,definition in design["models"].items():
        attribute=definition["attribute"]
        labels=["intercept","level_minus_one",attribute+"_minus_one","level_minus_one*"+attribute+"_minus_one"]
        inputs=[];values=[]
        for point,observed in observations.values():
            if definition["purpose"] not in point["purposes"] and "full" not in point["purposes"]:continue
            level=observed["level"]-1;value=observed["attributes"][attribute]["current"]-1
            inputs.append([1,level,value,level*value]);values.append(observed["outcomes"][role]["maximum"])
        try:
            model=fit(inputs,values);coefficients=model.pop("coefficients")
            model["identified"]=True;model["terms"]=dict(zip(labels,coefficients))
            base=coefficients[0]-coefficients[2];level_gain=coefficients[1]-coefficients[3]
            model["derived_base_at_level_one_zero_attributes"]=base
            model["level_gain_at_zero_attributes"]=level_gain
            model["formula_in_observed_units"]=" + ".join(f"{v:.8g}"+("*"+k if k!="intercept" else "") for k,v in zip(labels,coefficients))
            model["setting_value_matches"]={k:matches_settings(v,settings,(role.replace("_",""),)) for k,v in zip(labels,coefficients)}
            model["base_setting_matches"]=matches_settings(base,settings,(role.replace("_",""),))
            model["level_gain_setting_matches"]=matches_settings(level_gain,settings,("health","avd"))
            model["consistent_with_bilinear_model"]=model["max_abs_residual"]<1e-3 and not settings_changed
            if role=="health":
                model["record_base_check"]=dict(file_value=provenance["base_health"],fitted_base=base,
                    matches=math.isclose(base,provenance["base_health"],abs_tol=1e-3),sources=provenance["health_sources"])
            models[role]=model
        except (ValueError,TypeError) as error:models[role]=dict(identified=False,error=str(error))
    baseline=next((observed for point,observed in observations.values()
                   if point["level"]==1 and all(v==1 for v in point["attributes"].values())),None)
    controls=[]
    for point in design["points"]:
        if not any(p.startswith("negative:") for p in point["purposes"]):continue
        observed=observations.get(point["id"])
        deltas=None if baseline is None or observed is None else {
            role:observed[1]["outcomes"][role]["maximum"]-baseline["outcomes"][role]["maximum"] for role in models}
        controls.append(dict(tag=point["id"],delta=deltas,
                             unchanged=deltas is not None and all(abs(v)<1e-3 for v in deltas.values())))
    controls_pass=all(c["unchanged"] for c in controls)
    planned=len(design["points"])
    return dict(experiment="e1",design=design["kind"],planned_samples=planned,accepted=len(observations),rejected=rejected,
                all_planned_samples_accepted=len(observations)==planned and bool(ready),models=models,
                settings_source="ready",settings_changed=settings_changed,negative_controls=controls,negative_controls_pass=controls_pass,
                scope="Bilinear level/one-attribute models; cross-attribute interactions are not identified.",
                inference="Observed maximum-value fit; setting matches support an inference, not causation.",
                confounders="Loaded-save perks, buffs and setlevel/setav behavior remain; inspect residuals and controls.")


def main():
    parser=argparse.ArgumentParser();parser.add_argument("run",type=Path);args=parser.parse_args()
    result,provenance,snapshots=load_run(args.run)
    plan=json.loads((args.run/"plan.json").read_text())
    report=analyze(provenance,snapshots,plan["experiment"]["design"])
    report.update(harness_success=result["success"],execution_mode=result["execution_mode"],burst_validated=result["burst_validated"])
    report["all_planned_samples_accepted"] &= result["success"] and result["measurement_accepted"]
    report["accepted_measurement"]=bool(report["all_planned_samples_accepted"] and report["negative_controls_pass"] and
        all(m.get("consistent_with_bilinear_model") for m in report["models"].values()) and
        (report["execution_mode"]!="burst" or report["burst_validated"]))
    write_json(args.run/"analysis-e1.json",report);print(args.run/"analysis-e1.json")
    return 0 if report["accepted_measurement"] else 1


if __name__=="__main__":raise SystemExit(main())
