#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
import argparse
import collections
import math
from pathlib import Path
import re
from analysis_common import actor_values, fit, load_run, matches_settings, numeric_settings
from experiment_core import write_json
from combat_decomposition import baseline_types, decompose
from combat_bounds import compare_candidate_bounds


def ap_progress(before,after,role):
    pair=[]
    for snapshot in (before,after):
        row=next((r for r in snapshot.get("player",{}).get("actor_values",[]) if r.get("form_id")==role.get("form_id")),{})
        pair.append({key:row.get(key) for key in ("current","maximum")})
    valid=all(type(v) in (int,float) and math.isfinite(v) for row in pair for v in row.values())
    advanced=valid and pair[0]["current"]<pair[0]["maximum"]-1e-3 and pair[1]["current"]>pair[0]["current"]+1e-3 and pair[1]["current"]<=pair[1]["maximum"]+1e-3
    return dict(before=pair[0],after=pair[1],advanced=advanced,
                basis="AP regeneration after controlled damage; no AP mutation inside exposure")


def exclude_preparation(snapshots,adjustment):
    excluded=set((adjustment or {}).get("excluded_preparation_tags",[]))
    for tag in excluded:
        if tag not in snapshots:raise ValueError("cannot exclude an unobserved preparation capture")
        if not re.fullmatch(r"p\d+_(heal|damage)_\d+",tag):raise ValueError("invalid preparation exclusion")
        paired=tag.replace("_heal_","_damage_") if "_heal_" in tag else tag.replace("_damage_","_heal_")
        if paired not in excluded:raise ValueError("preparation exclusions must retain whole pairs")
    return {tag:value for tag,value in snapshots.items() if tag not in excluded},sorted(excluded)


def window_evidence(provenance,before,after,loss):
    """Conservative evidence, not a game clock or a hit counter.

    The controlled sequence has no health-changing command between the two
    captures. Positive loss therefore witnesses simulation activity; an equal
    value cannot distinguish a paused tutorial from a missed attack.
    """
    conditions=[]
    selected=provenance.get("restore_actor_values",[])
    for role in selected:
        pair=[]
        for snapshot in (before,after):
            row=next((r for r in snapshot.get("player",{}).get("actor_values",[])
                      if r.get("form_id")==role["form_id"]),{})
            pair.append({key:row.get(key) for key in ("current","maximum")})
        conditions.append(dict(form_id=role["form_id"],editor_id=role["editor_id"],before=pair[0],after=pair[1]))
    known=bool(conditions) and all(type(v) in (int,float) and math.isfinite(v)
        for row in conditions for side in ("before","after") for v in row[side].values())
    restored=known and all(row["before"]["maximum"]>0 and
        math.isclose(row["before"]["current"],row["before"]["maximum"],abs_tol=1e-3) for row in conditions)
    crippled=known and any(row[side]["current"]<=0 for row in conditions for side in ("before","after"))
    evidence=dict(time_advanced=loss>1e-4,independent_time_signal=False,
        time_signal="positive health loss in an isolated NPC-combat interval" if loss>1e-4 else "unverified; zero loss cannot establish simulation progress",
        body_conditions=conditions,body_conditions_known=known,body_restored_before=restored,crippled=crippled)
    if provenance.get("time_probe"):
        ap=ap_progress(before,after,provenance["time_probe"])
        evidence.update(ap_probe=ap,time_advanced=ap["advanced"],independent_time_signal=True,
                        time_signal=ap["basis"] if ap["advanced"] else "unverified AP progression")
    return evidence


def analyze(provenance,snapshots):
    windows, profiles, rejected, observations = [], collections.defaultdict(list), [], []
    settings = numeric_settings(snapshots.get("ready",{}))
    for tag,after in snapshots.items():
        match=re.fullmatch(r"p(\d+)_damage_(\d+)",tag)
        if not match: continue
        before=snapshots.get(f"p{int(match[1]):02d}_heal_{int(match[2]):03d}")
        if not before:
            rejected.append(dict(tag=tag,reason="missing pre-window heal snapshot"));continue
        a,b=actor_values(before,provenance["actor_values"]),actor_values(after,provenance["actor_values"])
        try:
            start,end,resistance=a["health"]["current"],b["health"]["current"],b["damage_resist"]["current"]
            if not all(type(x) in (int,float) and math.isfinite(x) for x in (start,end,resistance)):
                raise ValueError("invalid health/resistance")
            if not math.isclose(start,a["health"]["maximum"],abs_tol=1e-3):
                raise ValueError("healing did not reach observed maximum")
            loss=start-end
            if end<=0 or loss<0: raise ValueError("death or regeneration/healing inside window")
            row=dict(tag=tag,profile=int(match[1]),health_before=start,health_after=end,
                     health_loss=loss,resistance=resistance,tick_ms=after.get("tick_ms"))
            row.update(window_evidence(provenance,before,after,loss));observations.append(row)
            if not row["body_conditions_known"]:raise ValueError("body-condition evidence unavailable")
            if not row["body_restored_before"]:raise ValueError("body conditions not fully restored before exposure")
            if row["crippled"]:raise ValueError("crippled body condition; separate from uncrippled estimates")
            if not row["time_advanced"]:raise ValueError("simulation progress unverified; "+("AP witness absent" if provenance.get("time_probe") else "zero health loss"))
            windows.append(row)
            if loss>1e-4: profiles[int(match[1])].append(row)
        except (ValueError,TypeError,KeyError) as error:
            rejected.append(dict(tag=tag,reason=str(error)))
    estimates=[]
    for profile,rows in sorted(profiles.items()):
        clusters=collections.Counter(round(r["health_loss"],2) for r in rows)
        repeated=[value for value,count in clusters.items() if count>=2]
        candidate=min(repeated) if repeated else clusters.most_common(1)[0][0]
        members=[r["health_loss"] for r in rows if round(r["health_loss"],2)==candidate]
        mean=sum(members)/len(members)
        resistance=sum(r["resistance"] for r in rows)/len(rows)
        estimates.append(dict(profile=profile,positive_windows=len(rows),resistance=resistance,
            diagnostic_only=True,method="legacy smallest repeated aggregate-window cluster; superseded by full decomposition",
            observed_loss_clusters=dict(sorted(clusters.items())),candidate_damage_per_hit=candidate,
            candidate_cluster_mean=mean,candidate_cluster_windows=len(members),
            hit_count_identified=False,assumption="smallest repeated loss cluster corresponds to one ordinary hit",
            base_weapon_damage=provenance["weapon_base_damage"],
            ratio_to_file_weapon_damage=candidate/provenance["weapon_base_damage"]))
    inputs,outcomes=[],[]
    for row in estimates:
        if row["resistance"]>0 and row["candidate_cluster_mean"]>0:
            inputs.append([1,math.log(row["resistance"]/provenance["weapon_base_damage"])])
            outcomes.append(math.log(row["candidate_cluster_mean"]/provenance["weapon_base_damage"]))
    try:
        power=fit(inputs,outcomes)
        scale,exponent=power.pop("coefficients")
        power.update(scale=math.exp(scale),resistance_exponent=exponent,
                     diagnostic_only=True,not_primary_damage_law=True,
                     fit_value_basis="unrounded candidate-cluster mean; two decimals only group observations",
                     setting_value_matches=matches_settings(abs(exponent),settings,("damage","armor","resist")),
                     identified_only_under_hit_cluster_assumption=True)
    except ValueError as error:
        power=dict(identified=False,error=str(error))
    decomposition=decomposition_report(provenance,windows,settings)
    try:
        roles=provenance.get("physical_settings",{})
        bounds=compare_candidate_bounds(windows,decomposition.get("baselines",{}),provenance.get("profile_contexts",{}),
            settings.get(roles.get("factor")),settings.get(roles.get("exponent")),settings.get(roles.get("minimum")),settings.get(roles.get("maximum")))
    except ValueError as error:bounds=dict(complete=False,reason=str(error))
    return dict(experiment="e2",windows=windows,rejected=rejected,observations=observations,conditional_hit_estimates=estimates,
        primary_inference="hit_decomposition and damage_bound_models; legacy smallest-cluster aliases are diagnostics only",
        hit_decomposition=decomposition,damage_bound_models=bounds,
        resistance_power_fit=power,hit_events_available=False,
        status="conditional_estimates" if estimates else "inconclusive_no_damage",
        file_weapon=dict(form_id=provenance["weapon"]["form_id"],base_damage=provenance["weapon_base_damage"],
                         source=provenance["weapon_damage_source"]),
        file_armor=dict(form_id=provenance["armor"]["form_id"],legacy_rating=provenance["armor_legacy_rating"],
                        typed_resistances=provenance.get("armor_damage_type_resistances",[])),
        damage_settings={name:value for name,value in settings.items() if any(w in name.casefold() for w in ("damage","difficulty","armor","resist"))},
        limitations=["No published hit dispatcher: losses are observed per window, hit counts are not known.",
            "AP regeneration, when configured, is an independent activity witness, not an elapsed-game-time clock. Legacy positive-loss witnesses remain conditional; zero loss alone is insufficient.",
            "Body-condition values are preserved per pair. Missing conditions, incomplete pre-window restoration and crippled endpoints are excluded from the uncrippled estimates.",
            "Power attacks, criticals, body parts, difficulty, NPC templates/perks and weapon instance mods may change damage.",
            "Healing occurs before each window; only observed restored maxima are accepted. God mode is not enabled by this experiment.",
            "An already active invulnerability mode, no attack, or ineffective AI can produce zero damage; zero is not inferred weapon damage.",
            "Console snapshots pause play; use harness wait events for exposure, not wall time between snapshots."])


def decomposition_report(provenance,windows,settings):
    roles=provenance.get("physical_settings",{})
    factor=settings.get(roles.get("factor"));exponent=settings.get(roles.get("exponent"))
    if any(type(v) not in (int,float) or not math.isfinite(v) or v<=0 for v in (factor,exponent)):
        return dict(complete=False,reason="private setting roles or decoded ready parameters unavailable")
    contexts=provenance.get("profile_contexts",{})
    family=lambda row:contexts.get(str(row["profile"]),"default")
    baselines={key:baseline_types([w["health_loss"] for w in windows if family(w)==key and w["resistance"]==0]) for key in {family(w) for w in windows}}
    profiles=[]
    for profile in sorted({w["profile"] for w in windows}):
        rows=[w for w in windows if w["profile"]==profile];baseline=baselines[family(rows[0])]
        resistances={w["resistance"] for w in rows}
        if len(resistances)!=1 or not baseline["types"]:
            profiles.append(dict(profile=profile,complete=False,reason="no matching R=0 basis or changing resistance"));continue
        result=decompose([w["health_loss"] for w in rows],baseline["types"],rows[0]["resistance"],factor,exponent)
        unexplained_tags=[w["tag"] for w in rows if w["health_loss"]>1e-4 and not decompose([w["health_loss"]],baseline["types"],w["resistance"],factor,exponent)["groups"][0]["solutions"]]
        profiles.append(dict(profile=profile,context=family(rows[0]),**result,unexplained_windows=unexplained_tags))
    return dict(complete=all(not p.get("unexplained") and p.get("complete",True) for p in profiles) and bool(profiles),
                baselines=baselines,profiles=profiles,factor=factor,exponent=exponent,
                bounds="unbounded reference hypothesis; saturation requires separate candidate-bound comparisons")


def main():
    parser=argparse.ArgumentParser();parser.add_argument("run",type=Path);args=parser.parse_args()
    result,provenance,snapshots=load_run(args.run)
    import json
    adjustment=args.run/"live-adjustment.json"
    adjustment=json.loads(adjustment.read_text()) if adjustment.exists() else None
    snapshots,excluded=exclude_preparation(snapshots,adjustment)
    report=analyze(provenance,snapshots);report["harness_success"]=result["success"]
    report["live_adjustment"]=adjustment;report["excluded_preparation_tags"]=excluded
    plan=json.loads((args.run/"plan.json").read_text());design=plan["experiment"]
    report["planned_windows"]=design["windows_per_profile"]*len(design["resistance_targets"])
    report["all_planned_windows_accepted"]=len(report["windows"])==report["planned_windows"] and result["success"]
    report["eligible_windows"]=report["planned_windows"]-sum("_damage_" in tag for tag in excluded)
    report["all_eligible_windows_accepted"]=len(report["windows"])==report["eligible_windows"] and result["success"]
    report["all_eligible_pairs_observed"]=len(report["observations"])==report["eligible_windows"] and result["success"]
    events=args.run/"harness.jsonl"
    exposure,closed,active={},None,None
    if events.exists():
        for line in events.read_text().splitlines():
            event=json.loads(line)
            if event["event"]=="console_closed":closed=event["monotonic_ns"]
            elif event["event"]=="console_open" and closed is not None:
                active=(event["monotonic_ns"]-closed)/1e6;closed=None
            elif event["event"]=="snapshot" and "_damage_" in event.get("tag",""):
                exposure[event["tag"].split(":",1)[-1]]=active
        for row in report["windows"]:
            row["estimated_unpaused_ms"]=exposure.get(row["tag"]) if plan.get("console_timing")=="toggle_return" else None
    report["exposure_basis"]=("toggle-return timestamps; includes delivery latency, not hit timing" if
        plan.get("console_timing")=="toggle_return" else "unavailable: legacy console-open log includes time typing while paused")
    write_json(args.run/"analysis-e2.json",report);print(args.run/"analysis-e2.json")
    if design.get("probe_only"):
        report.update(status="probe_only_no_combat_inference",all_planned_windows_accepted=None,
                      all_eligible_windows_accepted=None,all_eligible_pairs_observed=None)
        write_json(args.run/"analysis-e2.json",report)
        return 0 if result["success"] else 1
    return 0 if report["all_eligible_pairs_observed"] and report["conditional_hit_estimates"] else 1


if __name__=="__main__":raise SystemExit(main())
