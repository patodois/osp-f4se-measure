#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Publishable summary of one harness experiment run (E1, E2, M1; AV1 from its two parts; IT1 from its parts).

The packet result format (docs/result.md, schema 1) describes v9 sequencer
runs only: packets, crops, canaries. A harness experiment has none of those,
so its public record is this smaller format (docs/harness-results.md,
schemas/harness-result.schema.json). It carries numbers, the method, versions
and SHA-256 of the private evidence files; never images, saves, game text,
record identifiers, place names or local paths. `check` refuses a file that
contains any of them.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import sys

import batch_registry

FORMAT = 1
ROLE_ATTRIBUTE = {"health": "endurance", "action_points": "agility", "carry_weight": "strength"}
# Snapping only rewrites a fitted coefficient as a short decimal when it is
# within this distance; the unrounded value is kept beside it.
SNAP = 1e-9


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def snap(value):
    for places in range(0, 7):
        rounded = round(value, places)
        if abs(rounded - value) <= SNAP:
            return 0.0 if rounded == 0 else rounded
    return value


def _number(value):
    value = snap(value)
    return str(int(value)) if float(value).is_integer() else repr(value)


def formula(role, terms):
    """Plain formula in level L and attribute X, from the (L-1, X-1) fit."""
    a, b, c, d = (snap(terms[k]) for k in sorted(terms, key=_order))
    # a + b(L-1) + c(X-1) + d(L-1)(X-1) = (a-c) + cX + (L-1)((b-d) + dX)
    base, slope = snap(a - c), snap(b - d)
    letter = ROLE_ATTRIBUTE[role][0].upper()
    text = _number(base) + (" + " + _number(c) + letter if c else "")
    if slope or d:
        inner = " + ".join(p for p in ((_number(slope) if slope else ""), (_number(d) + letter if d else "")) if p)
        text += " + (L-1)(" + inner + ")"
    return text


def _order(label):
    return ("intercept", "level_minus_one").index(label) if label in ("intercept", "level_minus_one") else (
        3 if "*" in label else 2)


def proton_run(plan):
    """A run made on Linux under Proton (its plan's launch profile says so)."""
    return (plan.get("profile") or {}).get("platform") == "linux-proton"


def wine_mac_run(plan):
    """A run made on macOS under Wine (Highball): its launch profile says so, or, before the profile named its
    platform, it started the game through a Wine binary in a bottle."""
    profile = plan.get("profile") or {}
    return profile.get("platform") == "macos-wine" or (
        profile.get("platform") is None and "wine" in profile and "bottle" in profile)


def test_profile_run(plan, run=None):
    """A run of the test profile (docs/test-profile.md): our test plugin was loaded. Its summary says so in the
    file name, the platform line and a `profile` key, and never builds as a run of the game as installed."""
    return bool(plan.get("test_profile")) or plan.get("name") == "tp" or (
        run is not None and Path(run).name.startswith("T-"))


def human_input_runs(runs):
    """The runs whose result.json says a person may have touched the machine
    (an input device plugged in or out while the game ran)."""
    return [Path(r) for r in runs if json.loads((Path(r) / "result.json").read_text()).get("human_input_suspected")]


def build(run, platform, harness_commit, date, also=None, accept_human_input=None):
    """The summary of a run (and its other parts). A run flagged for possible
    human input is refused unless `accept_human_input` names the reason, which
    the summary then carries."""
    parts = [run] + ([] if also is None else [also] if isinstance(also, (str, Path)) else list(also))
    flagged = human_input_runs(parts)
    reason = (accept_human_input or "").strip()
    if flagged and not reason:
        raise ValueError("input devices changed during %d of the runs (human_input_suspected); "
                         "build only with an override that names the reason" % len(flagged))
    data = _build(run, platform, harness_commit, date, also)
    if flagged:
        data["human_input_override"] = dict(reason=reason, flagged_runs=len(flagged), runs=len(parts))
    return data


def _build(run, platform, harness_commit, date, also=None):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    if proton_run(plan) and not ("linux" in platform.casefold() and "proton" in platform.casefold()):
        # Never passes as the Windows bench: the platform names Linux and Proton.
        raise ValueError("this run was made on Linux under Proton: --platform must name both")
    if wine_mac_run(plan) and not ("macos" in platform.casefold() and "wine" in platform.casefold()):
        # A platform check, never the Windows bench: the platform names macOS and Wine.
        raise ValueError("this run was made on macOS under Wine: --platform must name both")
    test = test_profile_run(plan, run)
    for other in ([] if also is None else [also] if isinstance(also, (str, Path)) else list(also)):
        if test_profile_run(json.loads((Path(other) / "plan.json").read_text()), other) != test:
            raise ValueError("a test-profile run and a run of the game as installed never build together")
    if test and "test profile" not in platform.casefold():
        raise ValueError("this run was made in the test profile: --platform must say \"test profile\"")
    if not test and "test profile" in platform.casefold():
        raise ValueError("this run was not made in the test profile: --platform must not say so")
    if test and plan["name"] != "tp":
        raise ValueError("a test-profile run builds only as TP")
    result = json.loads((run / "result.json").read_text())
    if test and result.get("profile") != "test":
        raise ValueError("a test-profile run whose result does not say profile test")
    analysis = json.loads((run / ("analysis-" + plan["name"] + ".json")).read_text())
    ready = json.loads((run / "ready.json").read_text())
    if plan["name"] == "tp":
        return build_tp(run, plan, result, analysis, ready, platform, harness_commit, date)
    if plan["name"] == "e2":
        return build_e2(run, plan, result, analysis, ready, platform, harness_commit, date)
    if plan["name"] == "m1":
        return build_m1(run, plan, analysis, ready, platform, harness_commit, date)
    if plan["name"] == "av1":
        return build_av1([run] + ([Path(also)] if also else []), platform, harness_commit, date)
    if plan["name"] == "it1":
        return build_it1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "c1":
        return build_c1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "al1":
        return build_al1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "dm1":
        return build_dm1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "am1":
        return build_am1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "ef1":
        return build_ef1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    if plan["name"] == "pk1":
        return build_pk1([run] + [Path(a) for a in (also or [])], platform, harness_commit, date)
    batch = batch_registry.batches().get(plan["name"])
    if batch is not None:
        # A confirmation batch (tools/batches/cfN.py, docs/batches.md): its declaration's builder, given the run and,
        # for a batch of several parts, each other part's run (--also).
        if batch.build_result is None:
            raise ValueError(batch.label + " has no publishable summary yet (its declaration gives no build_result)")
        runs = [run] + ([Path(a) for a in (also or [])] if batch.also else [])
        return batch.build_result(runs, platform, harness_commit, date)
    if plan["name"] != "e1":
        raise ValueError("only E1, E2 and M1 have a publishable summary so far")
    game, f4se = ready.get("game", {}), ready.get("f4se", {})
    models = {}
    for role, model in analysis["models"].items():
        if not model.get("identified"):
            models[role] = dict(identified=False)
            continue
        terms = model["terms"]
        models[role] = dict(
            identified=True, attribute=ROLE_ATTRIBUTE[role],
            formula=formula(role, terms),
            fit_terms={k.replace(ROLE_ATTRIBUTE[role], "attribute"): v for k, v in terms.items()},
            max_abs_residual=model["max_abs_residual"],
            consistent_with_bilinear_model=model["consistent_with_bilinear_model"])
    evidence = ["plan.json", "result.json", "provenance.json", "ready.json",
                "analysis-" + plan["name"] + ".json"] + [c["path"] for c in result["captures"] if c["tag"] != "ready"]
    return dict(
        result_format=FORMAT, kind="harness_experiment", experiment="E1",
        question="How maximum health, action points and carry weight follow character level and the "
                 "Endurance, Agility and Strength attributes (observed maxima after setlevel/setav).",
        game=dict(version=game.get("runtime_version") or game.get("version"),
                  f4se_version=f4se.get("version") if isinstance(f4se, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit,
                     tool="tools/run_experiment.py", analysis="tools/analyze_e1.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(design=analysis["design"], planned_points=analysis["planned_samples"],
                    accepted_points=analysis["accepted"], execution_mode=analysis["execution_mode"],
                    burst_validated=analysis["burst_validated"],
                    fit="least squares on constant, L-1, X-1 and (L-1)(X-1) per outcome; "
                        "four other attributes at 10 as negative controls"),
        models=models,
        negative_controls_pass=analysis["negative_controls_pass"],
        accepted_measurement=analysis["accepted_measurement"],
        evidence_sha256={name: digest(run / name) for name in evidence},
        notes="Evidence files stay private with the person who measured (they hold game record data).")


def build_e2(run, plan, result, analysis, ready, platform, harness_commit, date):
    """E2: health lost per window at four damage resistances. Hit counts are
    not observed (no hit events), so per-hit damage is conditional on the
    smallest repeated loss being one ordinary hit; the summary says so."""
    game, f4se = ready.get("game", {}), ready.get("f4se", {})
    settings = analysis.get("damage_settings") or {}
    factor = settings.get("fPhysicalDamageFactor")
    exponent = settings.get("fPhysicalArmorDmgReductionExp")
    estimates = sorted(analysis["conditional_hit_estimates"], key=lambda e: e["resistance"])
    calibration = next((e for e in estimates if e["resistance"] == 0), None)
    damage = calibration["candidate_cluster_mean"] if calibration else None
    rows = []
    for e in estimates:
        row = dict(resistance=e["resistance"], windows_with_loss=e["positive_windows"],
                   loss_clusters={k: v for k, v in e["observed_loss_clusters"].items()},
                   smallest_repeated_loss=e["candidate_cluster_mean"],
                   smallest_repeated_loss_windows=e["candidate_cluster_windows"])
        if damage is not None and e["resistance"] > 0 and factor and exponent:
            k = min(max((factor * damage / e["resistance"]) ** exponent, 0.0), 1.0)
            row["predicted_from_zero_resistance"] = damage * k
            row["residual"] = e["candidate_cluster_mean"] - damage * k
        rows.append(row)
    fit = analysis.get("resistance_power_fit") or {}
    evidence = ["plan.json", "result.json", "provenance.json", "ready.json", "analysis-e2.json"]
    return dict(
        result_format=FORMAT, kind="harness_experiment", experiment="E2",
        question="How much health the player loses in short combat windows against one NPC attacker with "
                 "a fixed weapon (file base damage %s), at player damage resistance 0, 10, 50 and 100."
                 % analysis.get("file_weapon", {}).get("base_damage"),
        game=dict(version=game.get("version"), f4se_version=f4se.get("version") if isinstance(f4se, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit,
                     tool="tools/run_experiment.py", analysis="tools/analyze_e2.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(planned_windows=analysis["planned_windows"], accepted_windows=len(analysis["windows"]),
                    rejected_windows=len(analysis["rejected"]),
                    rejection_reasons=sorted({r["reason"] for r in analysis["rejected"]}),
                    exposure=analysis.get("exposure_basis"),
                    note="health and the six body conditions restored before every window; "
                         "no god mode; no hit events, so hits per window are not observed"),
        models=dict(damage_after_resistance=dict(
            identified=bool(fit.get("observations")),
            formula="loss = D * clamp((f * D / R) ^ e, min, max), with D the loss at R = 0",
            settings=dict(physical_damage_factor_f=factor, armour_reduction_exponent_e=exponent,
                          min_reduction=settings.get("fPhysicalMinDamageReduction"),
                          max_reduction=settings.get("fPhysicalMaxDamageReduction")),
            calibrated_D=damage, per_resistance=rows,
            power_fit=dict(scale=fit.get("scale"), resistance_exponent=fit.get("resistance_exponent"),
                           observations=fit.get("observations"), max_abs_residual=fit.get("max_abs_residual")),
            conditional_on="the smallest repeated loss at each resistance being one ordinary hit")),
        negative_controls_pass=None,
        accepted_measurement=False,
        status="conditional: consistent with the formula under the one-hit assumption; hits not observed",
        evidence_sha256={name: digest(run / name) for name in evidence},
        notes="Evidence files stay private with the person who measured (they hold game record data).")


M1_KEYS = {"forward": "W", "forward_shift": "left Shift + W", "forward_after_caps_lock": "W after one Caps Lock tap"}
M1_PARTS = ("walk", "run", "gravity", "eye", "near")


def build_m1(run, plan, analysis, ready, platform, harness_commit, date):
    """M1: ground speed per key set, standing jump, camera at rest. Each part
    carries its own verdict under docs/m1.md; the run is an accepted
    measurement only when every part was measured."""
    game, f4se = ready.get("game", {}), ready.get("f4se", {})
    design = plan["experiment"]["design"]
    speeds = {}
    for gait, g in analysis["gaits"].items():
        speeds[gait] = dict(keys=M1_KEYS.get(gait, gait), measured=g["measured"],
                            planned_segments=g["planned_segments"], accepted_segments=g["accepted_segments"],
                            hold_times_s=g["durations"], reason=g.get("reason"),
                            **{k: g[k] for k in ("speed_units_per_s", "intercept_units", "max_abs_residual") if k in g})
    rejected = sorted({r.get("reason") for r in analysis["segments"] if not r.get("accepted")} - {None})
    arc = analysis["jump"]
    jump = dict(measured=arc.get("measured", False), planned_samples=len(design["jumps"]),
                airborne_samples=arc.get("airborne"), reason=arc.get("reason"),
                **{k: arc[k] for k in ("gravity_units_per_s2", "apex_height", "takeoff_tau_s", "rms_residual",
                                       "max_abs_residual") if k in arc})
    cameras = {name: {k: c.get(k) for k in ("offset", "horizontal_offset", "first_person_by_offset",
                                             "frustum_near", "frustum_far", "world_fov", "first_person_fov",
                                             "camera_complete")}
               for name, c in analysis["cameras"].items()}
    verdicts = {k: dict(v) for k, v in analysis["verdicts"].items()}
    for key in ("walk", "run"):
        if key in verdicts:
            verdicts[key]["keys"] = M1_KEYS.get(verdicts[key]["keys"], verdicts[key]["keys"])
    missing = [k for k in M1_PARTS if k not in verdicts]
    evidence = ["plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-m1.json"]
    evidence += sorted(p.name for p in Path(run).iterdir() if p.name.endswith((".nodes.json", ".scene.json")))
    return dict(
        result_format=FORMAT, kind="harness_experiment", experiment="M1",
        question="How fast the player moves over level ground with W and with left Shift + W, how a standing "
                 "jump rises and falls, where the camera sits over the feet at rest, and the game camera's "
                 "frustum near distance.",
        game=dict(version=game.get("runtime_version") or game.get("version"),
                  f4se_version=f4se.get("version") if isinstance(f4se, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit,
                     tool="tools/run_experiment.py", analysis="tools/analyze_m1.py",
                     decision_rules="docs/m1.md"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(design_sha256=design.get("sha256"), planned_segments=len(design["segments"]),
                    accepted_segments=sum(bool(r.get("accepted")) for r in analysis["segments"]),
                    rejection_reasons=rejected, thresholds=analysis.get("thresholds"),
                    positions="the player's third-person root world translation in node dumps taken with "
                              "the console open (the world paused)",
                    times="the harness's monotonic clock: key down to key up for a hold, Space down to "
                          "console key down for a jump sample"),
        models=dict(ground_speed=dict(identified=all(g["measured"] for g in speeds.values()), per_keys=speeds),
                    jump=dict(jump, identified=jump["measured"]),
                    camera_at_rest=dict(identified="eye" in verdicts and "near" in verdicts, dumps=cameras)),
        verdicts=verdicts,
        design_version=design.get("version"), same_gait=analysis.get("same_gait"),
        verdict_basis="docs/m1.md: the slower measured key set is read as walking (version 2: only when the two "
                      "speeds differ by more than 10 % of the faster); the game's key bindings and always-run "
                      "state are not read",
        negative_controls_pass=None,
        accepted_measurement=not missing,
        status="every part measured" if not missing else "not measured: " + ", ".join(missing),
        evidence_sha256={name: digest(Path(run) / name) for name in evidence},
        notes="Evidence files stay private with the person who measured (they hold record identifiers).")


AV1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-av1.json", "probe-log.json",
                "scripts-before.json", "scripts-after.json")


def build_av1(runs, platform, harness_commit, date):
    """AV1: the two parts (docs/av1.md), each a run from the same level-1 save, in one summary.
    Roles are the private input's labels; the summary keeps them as given, so they must be plain
    words (check() refuses identifiers)."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "av1":
            raise ValueError("an AV1 summary takes AV1 runs only")
        a = json.loads((run / "analysis-av1.json").read_text())
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        if a["part"] in parts:
            raise ValueError("two runs of the same AV1 part")
        names = list(AV1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                          if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        parts[a["part"]] = _av1_part(a)
        parts[a["part"]].update(design_sha256=plan["experiment"]["design_sha256"],
                                probe_sha256=plan["experiment"]["probe"]["pex_sha256"],
                                probe_calls=a.get("probe_log", {}).get("calls"),
                                probe_answered=a.get("probe_log", {}).get("answered"))
    verdicts = {}
    a, b = parts.get("A", {}), parts.get("B", {})
    for key, source in (("xp_curve_part_a", a.get("xp_curve")), ("xp_curve_part_b", b.get("xp_curve")),
                        ("xp_given_console", a.get("xp_console")), ("xp_rewards", a.get("xp_reward")),
                        ("derived_values_to_level_50", b.get("derived")),
                        ("base_values_listed", a.get("base_values", {}).get("listed")),
                        ("base_values_not_listed", a.get("base_values", {}).get("not_listed")),
                        ("relative_levels", b.get("relative_verdict"))):
        if source is not None:
            verdicts[key] = source.get("verdict")
    accepted = bool(parts) and all(v == "confirmed" for v in verdicts.values()) and set(parts) == {"A", "B"}
    return dict(
        result_format=FORMAT, kind="harness_experiment", experiment="AV1",
        question="How much XP each level needs and how XP becomes levels; maximum health, action points and carry "
                 "weight after setlevel through the probe; base actor values against the records; levels of actors "
                 "relative to the player; which part of an actor value the set, damage, restore and modify script "
                 "functions change.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_av1.py", decision_rules="docs/av1.md", design="tools/av1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc) and the plugin's "
                    "player snapshots", start="a level-1 save, never saved; each part a fresh game process"),
        models=parts, verdicts=verdicts, negative_controls_pass=None, accepted_measurement=accepted,
        status="every judged rule confirmed" if accepted else "see verdicts: " + ", ".join(
            f"{k} {v}" for k, v in sorted(verdicts.items())),
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers).")


def _av1_part(a):
    out = {}
    c = a.get("xp_curve")
    if c:
        out["xp_curve"] = dict(verdict=c["verdict"], settings=c["settings"], read=c["read"], checked=c["checked"],
                               agree=c["agree"], total_xp_by_level={str(r["level"]): r["total_xp"] for r in c["totals"]},
                               differ=[r for r in c["totals"] if r["same"] is False])
    if "base_values" in a:
        bv = a["base_values"]
        out["base_values"] = dict(
            listed=dict(bv["listed"], verdict=bv["verdict_records"]),
            not_listed=dict(bv["not_listed"], verdict=bv["verdict_default"]), derived=bv["derived"],
            rows=[{k: r.get(k) for k in ("actor", "av", "placed", "listed", "derived", "expected_base", "base", "value",
                                         "maximum", "placed_level", "snapshot_base", "snapshot_maximum",
                                         "base_as_expected", "reason")} for r in bv["rows"]])
    if "xp_console" in a:
        x = a["xp_console"]
        out["xp_console"] = dict(verdict=x["verdict"], start_experience=x["start_experience"],
                                 experience_is_running_total=x["experience_is_running_total"],
                                 steps=[{k: s[k] for k in ("total_given", "experience", "level", "level_from_curve",
                                                           "probe_level", "probe_experience")} for s in x["steps"]])
    if "xp_reward" in a:
        x = a["xp_reward"]
        out["xp_reward"] = dict(verdict=x["verdict"], settings=x["settings"],
                                variants_matching_every_step=x["variants_matching_every_step"],
                                steps=[{k: s[k] for k in ("amount", "direct", "intelligence", "gain", "hypothesis",
                                                          "matches", "probe_line")} for s in x["steps"]])
    if "changes" in a:
        ch = a["changes"]
        out["changes"] = dict(per_function=ch["per_op"],
                              steps=[{k: s.get(k) for k in ("actor", "av", "op", "amount", "before", "after", "delta",
                                                            "snapshot", "reason")} for s in ch["steps"]],
                              not_separable="a permanent and a temporary modifier move the maximum alike")
    if "levels" in a:
        out["derived"] = dict(a["derived"], verdict=a["derived"]["verdict_within"],
                              points=[{k: p[k] for k in ("level", "snapshot_level", "probe_level", "attributes", "experience",
                                                         "total_xp_for_level", "health", "action_points", "carry_weight")}
                                      for p in a["levels"]])
        out["experience_after_setlevel"] = a["experience_after_setlevel"]
        if "relative_verdict" in a:
            out["relative_verdict"] = a["relative_verdict"]
        out["relative"] = [dict(actor=e["actor"], placed=e["placed"], record=e["record"], read=e["read"],
                                variants_matching_every_point=e["variants_matching_every_point"],
                                non_whole_points=e.get("non_whole_points"),
                                floor_bounds_as_written_post_run=e.get("floor_bounds_as_written"),
                                points=[{k: p[k] for k in ("player_level", "level", "matches")} for p in e["points"]])
                           for e in a["relative"]]
    return out


IT1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-it1.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")


def _short(value):
    """Floats rounded so that no run of 8 digits appears (the checker reads one as a possible form ID)."""
    if isinstance(value, float):
        return round(value, 4 if abs(value) >= 100 else 6)
    if isinstance(value, dict):
        return {k: _short(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_short(v) for v in value]
    return value


def build_it1(runs, platform, harness_commit, date):
    """IT1: the pilot and parts A and B (docs/it1.md), each a run from the same level-1 save, in one summary.
    Items, lists, cases and holders appear by the private input's roles; actor values of the snapshots by an
    index (their names stay in the private evidence)."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "it1":
            raise ValueError("an IT1 summary takes IT1 runs only")
        a = json.loads((run / "analysis-it1.json").read_text())
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        if a["part"] in parts:
            raise ValueError("two runs of the same IT1 part")
        names = list(IT1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                          if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        parts[a["part"]] = _it1_part(a)
        parts[a["part"]].update(design_sha256=plan["experiment"]["design_sha256"],
                                probe_sha256=plan["experiment"]["probe"]["pex_sha256"],
                                inputs_sha256=plan["experiment"]["inputs_sha256"],
                                probe_calls=a.get("probe_log", {}).get("calls"),
                                probe_answered=a.get("probe_log", {}).get("answered"),
                                reported_only=a.get("reported_only"))
    verdicts = {}
    for part in ("A", "B"):
        for d in parts.get(part, {}).get("draws", []):
            verdicts[f"draws_{d['question']}_{d['case']}_level_{d.get('level')}"] = d["verdict"]
    # Design version 3 reads the start inventories at the head of part B; earlier versions in part A (whose reads,
    # kept in the models, found no holder in the save's place).
    start_part = "B" if parts.get("B", {}).get("start") else "A"
    for holder, v in parts.get(start_part, {}).get("start", {}).get("verdicts", {}).items():
        verdicts["start_" + holder] = v
    for native, v in parts.get("B", {}).get("natives", {}).get("verdicts", {}).items():
        verdicts["native_" + native] = v
    for state, v in (parts.get("B", {}).get("encumbrance", {}).get("verdict") or {}).items():
        if state != "offset_-1":
            reads = list(v["over_encumbered"])
            over = "over-encumbered" if reads == [1, 1] else (
                "not over-encumbered" if reads == [0, 0] else "over-encumbered on one read")
            verdicts["encumbrance_" + state] = over + {True: ", slows", False: ", does not slow"}.get(
                v["slows"], ", speed not measured")
    judged = [v for k, v in verdicts.items()]
    accepted = set(parts) >= {"A", "B"} and bool(judged) and all(
        v in ("confirmed", "agrees") for k, v in verdicts.items() if not k.startswith(("start_actor_templated", "encumbrance_")))
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="IT1",
        question="What the game gives when a leveled item list is given to a holder (each kind of list, the "
                 "undocumented fields, the player's level); start inventories of the player, three placed actors and "
                 "three placed containers; what changes at and above the carry weight; GetItemCount, GetContainer and "
                 "IsEquipped around the item natives.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_it1.py", decision_rules="docs/it1.md", design="tools/it1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc), the plugin's player "
                    "snapshots and, for movement, schema-1 node dumps as M1 reads them",
                    draws="AddItem of the list to one placed empty container, read and emptied, 200 times per case "
                          "and level in one session (container resets cannot be forced fast); spawn containers "
                          "placed, read and deleted 200 times",
                    start="a level-1 save, never saved; each part a fresh game process"),
        models=parts, verdicts=verdicts, negative_controls_pass=None, accepted_measurement=accepted,
        status="every judged rule confirmed" if accepted else "see verdicts",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers)."))


def _it1_part(a):
    out = {}
    if "globals" in a:
        out["globals"] = dict(read=a["globals"]["read"], named=a["globals"]["named"],
                              differ_from_record=len(a["globals"]["differ_from_record"]),
                              values=[dict(lists=g["lists"], field=g["field"], value=g["value"])
                                      for g in a.get("global_values", [])])
    if "start" in a:
        out["start"] = dict(verdicts=a["start"]["verdicts"],
                            holders={h: {k: v for k, v in row.items() if k != "holder"}
                                     for h, row in a["start"]["holders"].items()})
    if "draws" in a:
        out["draws"] = [{k: d.get(k) for k in ("question", "case", "phase", "level", "planned", "valid", "invalid",
                                               "left_not_empty", "unknown_forms", "seconds_per_draw", "verdict",
                                               "reason", "consistent", "variants", "distribution", "same_as_draws")}
                        for d in a["draws"]]
        for d in out["draws"]:  # outcomes H0 allows but never drawn: one row when there are many (thousands for some)
            table = d.get("distribution") or []
            unseen = [r for r in table if not r["observed"]]
            if len(table) > 50 and unseen:
                d["distribution"] = [r for r in table if r["observed"]] + [dict(
                    outcome="not drawn", outcomes=len(unseen), observed=0,
                    h0_probability=sum(r["h0_probability"] for r in unseen))]
        out["fields"] = a.get("fields")
    if "natives" in a:
        out["natives"] = a["natives"]
    if "encumbrance" in a:
        e = a["encumbrance"]
        out["encumbrance"] = dict(
            states=[{k: s.get(k) for k in ("state", "offset", "read", "item_weight", "units", "before", "after", "later",
                                            "weight_minus_carry", "speed", "slows")} for s in e["states"]],
            verdict=e["verdict"],
            snapshot_actor_values_changed=[dict(index=i, values=c["values"])
                                           for i, c in enumerate(e["snapshot_actor_values_changed"])],
            segments=[{k: r.get(k) for k in ("id", "gait", "heading_deg", "requested_s", "held_s", "distance", "dz",
                                             "accepted", "reason")} for r in e.get("segments", [])])
    return out


def _c1_neutral_roles(part, inputs):
    """The private input's roles for part B's weapons and templated actors may name things of the game; the summary
    numbers them instead (weapon_list_N, weapon_direct_N for the weapon of list N, templated_N)."""
    b = inputs.get("b") or {}
    names = {}
    for n, c in enumerate(b.get("weapon_lists", []), 1):
        names[c["role"]] = f"weapon_list_{n}"
        weapon = next((e["item"] for e in b["lists"][c["list"]]["entries"] if "item" in e), None)
        for d in b.get("direct", []):
            if d["item"] == weapon:
                names[d["role"]] = f"weapon_direct_{n}"
    for n, t in enumerate(b.get("templated", []), 1):
        names[t["role"]] = f"templated_{n}"
    for row in (part.get("ammo") or {}).get("rows", []):
        row["case"] = names.get(row["case"], row["case"])
    for c in (part.get("ammo") or {}).get("comparisons", []):
        for old, new in sorted(names.items(), key=lambda x: -len(x[0])):
            c["what"] = c["what"].replace(old, new)
    for t in part.get("templated", []):
        t["actor"] = names.get(t["actor"], t["actor"])


C1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-c1.json", "probe-log.json",
               "probe.log", "scripts-before.json", "scripts-after.json")


def build_c1(runs, platform, harness_commit, date):
    """C1: the pilot and parts A and B (docs/c1.md), each a run from the same level-1 save, in one summary.
    Subjects, factions, perks, keywords, locations, lists and items appear by the private input's roles."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "c1":
            raise ValueError("a C1 summary takes C1 runs only")
        a = json.loads((run / "analysis-c1.json").read_text())
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        if a["part"] in parts:
            raise ValueError("two runs of the same C1 part")
        names = list(C1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                          if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        part = {k: a[k] for k in ("console_number_test", "console_route", "papyrus_route", "console_pick", "verdicts",
                                  "ammo", "templated", "global_draws", "lvlm_draws", "player", "q") if k in a}
        if "cases" in a:
            part["cases"] = [{k: c.get(k) for k in ("row", "subject", "case", "expect", "listed_rank", "console",
                                                    "papyrus", "papyrus_base_value", "papyrus_current_location",
                                                    "papyrus_parent_role", "expect_from", "routes_agree", "judged_by", "outcome",
                                                    "console_reasons", "papyrus_reasons") if k in c}
                             for c in a["cases"]]
        if "changes" in a:
            part["changes"] = [{k: c.get(k) for k in ("change", "row", "subject", "value", "line")}
                               for c in a["changes"]]
            for c in part["changes"]:  # the probe's line without the subject's form ID
                if c["line"] and c["line"][0] == "ask":
                    c["line"] = ["ask"] + c["line"][2:]
        part.update(design_sha256=plan["experiment"]["design_sha256"],
                    design_version=plan["experiment"]["design_version"],
                    probe_sha256=plan["experiment"]["probe"]["pex_sha256"],
                    inputs_sha256=plan["experiment"]["inputs_sha256"],
                    probe_calls=a.get("probe_log", {}).get("calls"),
                    probe_answered=a.get("probe_log", {}).get("answered"),
                    reported_only=a.get("reported_only"))
        _c1_neutral_roles(part, plan["experiment"]["inputs"])
        parts[a["part"]] = part
    verdicts = {}
    for number, v in parts.get("A", {}).get("verdicts", {}).items():
        verdicts[f"condition_{number}"] = v["verdict"]
    for t in parts.get("B", {}).get("templated", []):
        verdicts["template_inventory_" + t["actor"]] = t["verdict"]
    for g in parts.get("B", {}).get("global_draws", []):
        verdicts[f"global_list_asked_{g['global_value']}_read_back_{g.get('global_read_back')}"] = g["verdict"]
    for g in parts.get("C", {}).get("lvlm_draws", []):
        verdicts["lvlm_" + g["case"]] = g["verdict"]
    accepted = "A" in parts and bool(verdicts) and all(
        v == "confirmed" for k, v in verdicts.items() if k.startswith("condition_"))
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="C1",
        question="The value the game gives for the condition functions the engine models (in a place, in a "
                 "location, sex, in a faction, faction rank, has a perk, has a keyword, dead, a global's value), read "
                 "by the console's own evaluation and by the Papyrus native of the same meaning; and three of IT1's "
                 "open cases: the ammunition that comes with a weapon from a leveled list, an actor whose base takes "
                 "its inventory from a template, and a list whose global, chance of nothing and maximum count meet.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_c1.py", decision_rules="docs/c1.md", design="tools/c1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc) and the plugin's "
                    "player snapshots",
                    routes="console: a scratch global set to a sentinel, then to the condition function's value "
                           "(set GLOBAL to [REF.]FUNCTION PARAMETER), read by the probe; Papyrus: the native of the "
                           "same meaning, called by the probe",
                    draws="AddItem of the list to one placed empty container, read and emptied, per case and level "
                          "in one session",
                    start="a level-1 save, never saved; each part a fresh game process"),
        models=parts, verdicts=verdicts, negative_controls_pass=None, accepted_measurement=accepted,
        status="every condition row confirmed" if accepted else "see verdicts",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers)."))


AL1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-al1.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")
AL1_ROW_KEYS = ("phase", "target", "row", "state", "quest", "count", "engine_count", "members_read", "complete",
                "end_count", "in_engine_list", "not_in_engine_list", "engine_missing", "same_members", "count_matches",
                "order", "kendall_to", "value", "disabled", "loaded", "created_byte", "base_matches", "equals_source",
                "equals_engine", "labels", "candidate", "verdict")


def _al1_part(a):
    part = {}
    if "alias_rows" in a:
        rows = []
        for r in a["alias_rows"]:
            row = {k: r[k] for k in AL1_ROW_KEYS if k in r}
            if "members" in r:  # each member by its place in the engine's list (None: not in it)
                row["members_engine_index"] = [m["engine_index"] for m in r["members"]]
                row["members_created"] = sum(1 for m in r["members"] if m["created"])
                row["members_disabled"] = sum(1 for m in r["members"] if m["disabled"])
                row["members_loaded"] = sum(1 for m in r["members"] if m["loaded"])
            rows.append(row)
        part.update(alias_rows=rows, starts=a.get("starts"), verdicts=a.get("verdicts"),
                    changes_between_reads=a.get("changes_between_reads"),
                    player_level={k: v.get("level") for k, v in (a.get("player") or {}).items()})
    part["clocks"] = a.get("clocks")
    for k in ("globals", "set_test", "draws"):
        if k in a:
            part[k] = a[k]
    p = a.get("probe_log") or {}
    part.update(probe_calls=p.get("calls"), probe_answered=p.get("answered"), reported_only=a.get("reported_only"))
    return part


def build_al1(runs, platform, harness_commit, date):
    """AL1: the pilot and parts A and B (docs/al1.md) in one summary. Quests, aliases, references, lists and globals
    appear by the private input's neutral roles; references by their place in the engine's list."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "al1":
            raise ValueError("an AL1 summary takes AL1 runs only")
        a = json.loads((run / "analysis-al1.json").read_text())
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        if a["part"] in parts:
            raise ValueError("two runs of the same AL1 part")
        names = list(AL1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                           if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        part = _al1_part(a)
        e = plan["experiment"]
        part.update(design_sha256=e["design_sha256"], design_version=e["design_version"],
                    probe_sha256=e["probe"]["pex_sha256"], inputs_sha256=e["inputs_sha256"],
                    from_menu=e.get("from_menu"))
        parts[a["part"]] = part
    verdicts = {}
    for role, v in (parts.get("A", {}).get("verdicts") or {}).items():
        verdicts[f"row_{v['row']}_{role}"] = v["verdict"]
    for key, v in (parts.get("C", {}).get("verdicts") or {}).items():
        verdicts[f"row_{v['row']}_" + key.replace(" ", "_")] = v["verdict"]
    for d in parts.get("B", {}).get("draws", []):
        if d["phase"] == "record value":
            verdicts[f"lvsg_{d['pair']}_global_{d['global_record_value']}"] = d["verdict"]
        elif d["phase"] == "second value":
            verdicts[f"lvsg_{d['pair']}_global_{d['global_second_value']}_against_{d['global_record_value']}"] = \
                d["against_record_value"]["verdict"]
    if "set_test" in parts.get("B", {}):
        verdicts["constant_global_setvalue"] = parts["B"]["set_test"]["verdict"]["setvalue"]
        verdicts["constant_global_console_set"] = parts["B"]["set_test"]["verdict"]["console"]
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="AL1",
        question="What the game puts in quest aliases in a new game (a settlement parent's workshop collection, the "
                 "same collection of add-on parents, two reference aliases with several candidates, aliases with one "
                 "candidate, a unique actor, a created and an external alias), right after the start and after a "
                 "wait, against the engine's fills; and what the epic-chance global of a leveled item list changes, "
                 "by twin lists drawn with and without it.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_al1.py", decision_rules="docs/al1.md", design="tools/al1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc)",
                    aliases="Quest.GetAlias, then ReferenceAlias.GetReference or RefCollectionAlias.GetCount and "
                            "GetAt, in a new game started from the main menu; quests that do not start with the "
                            "game are started by the probe after the player is moved to their area",
                    draws="AddItem of the list to one placed empty container, read (value, weight, ammunition apart) "
                          "and emptied, per list in one session",
                    start="parts P and A: a new game from the main menu; part B: a level-1 save; never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement="A" in parts and bool(verdicts),
        status="see verdicts",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers)."))


DM1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-dm1.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")
# The rows each part is designed to judge (docs/dm1.md, Design): the others read inconclusive there by design.
# A row of several types is limited to the types the part measures (version 3: radiation in A, energy in B).
DM1_ROWS = {"A": ("1_e2_one_hit", "2_weapons", "3_outside_e2", ("5_damage_types", ("radiation",)), "6_armour",
                  "hit_damage_restorable"),
            "B": ("4_player_attacking", ("5_damage_types", ("energy",)), "7_npc_values", "8_death_at_zero", "9_kill",
                  "10_dead_at_start", "11_event_order")}
DM1_EXPOSURE_KEYS = ("case", "weapon", "seconds", "asked", "armour", "state", "read_resist", "maximum", "polls", "drops",
                     "hits", "hits_from_attacker", "hits_other_weapon", "hits_from_others", "power_hits",
                     "blocked_hits", "single_hit_drops", "drops_without_hit", "drops_with_several_hits",
                     "hits_without_drop", "two_hits_within_e2_window", "classes_plain", "classes_power",
                     "rads_start", "rads_end", "dead_at_end", "attacker_distance", "seconds_per_poll",
                     "event_losses", "d", "d_count", "power_loss")
DM1_ID_KEYS = re.compile(r"(^|_)(id|ids|ref|refs|source|base|quest|alias|form|edid|coc|plugin)$")


def _no_ids(value):
    """A DM1 analysis value without record identifiers: keys naming an id, a reference, a source, a base or a quest
    are dropped wherever they are (the roles and numbers stay)."""
    if isinstance(value, dict):
        return {k: _no_ids(v) for k, v in value.items() if not DM1_ID_KEYS.search(k)}
    if isinstance(value, list):
        return [_no_ids(v) for v in value]
    return value


def _verdict_of(row):
    if "verdict" in row:
        return row["verdict"]
    if "verdicts" in row:
        return row["verdicts"]
    return {k: v.get("verdict") for k, v in row.items() if isinstance(v, dict)}


def build_dm1(runs, platform, harness_commit, date):
    """DM1: parts A and B (docs/dm1.md) in one summary. Weapons, armour, actors and cells appear by the private
    input's neutral roles; record identifiers are left out."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "dm1":
            raise ValueError("a DM1 summary takes DM1 runs only")
        a = json.loads((run / "analysis-dm1.json").read_text())
        if a["part"] not in DM1_ROWS:
            raise ValueError("a DM1 summary takes parts A and B; the pilots are reported in the notes")
        if a["part"] in parts:
            raise ValueError("two runs of the same DM1 part")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        names = list(DM1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                           if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        e = plan["experiment"]
        p = a.get("probe_log") or {}
        part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                    probe_sha256=e["probe"]["pex_sha256"], inputs_sha256=e["inputs_sha256"],
                    probe_calls=p.get("calls"), probe_answered=p.get("answered"), events=p.get("events"),
                    reported_only=a.get("reported_only"), armed=(a.get("setup") or {}).get("armed"),
                    player_died=a.get("player_died"), guard=a.get("guard"),
                    rows={k: _no_ids(v) for k, v in a["rows"].items()},
                    exposures=[_no_ids({k: x[k] for k in DM1_EXPOSURE_KEYS if k in x}) for x in a["exposures"]],
                    restores=a.get("restores"), deaths=_no_ids(a.get("deaths")), fights=_no_ids(a.get("fights")))
        for i, r in enumerate(part["rows"].get("7_npc_values", {}).get("rows", [])):
            r["case"] = f"actor_{i + 1}"  # the input's stat roles may name a kind of actor; numbered instead
        parts[a["part"]] = part
    verdicts = {}
    for name, rows in DM1_ROWS.items():
        for row in rows:
            row, only = row if isinstance(row, tuple) else (row, None)
            if name in parts and row in parts[name]["rows"]:
                v = _verdict_of(parts[name]["rows"][row])
                if isinstance(v, dict):
                    for k, x in v.items():
                        if x is not None and (only is None or k in only):
                            verdicts[f"{name}_{row}_{k}"] = x
                else:
                    verdicts[f"{name}_{row}"] = v
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="DM1",
        question="How much health a hit takes, counted hit by hit through hit events: E2's one-hit reading, the "
                 "loss against the weapon record's base damage, the formula outside E2's resistances and at its "
                 "bounds, worn armour, the player as attacker, energy and radiation; and death at 0 health, Kill, "
                 "IsDead at the start, the events of a death and the derived values of placed actors.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_dm1.py", decision_rules="docs/dm1.md", design="tools/dm1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc) and the hit counter "
                                                   "attached to the player (papyrus/osp_hits.psc): OnHit, OnDying, "
                                                   "OnDeath",
                    hits="part A: one actor attacker held on the player, 60 s exposures, the player's health read "
                         "about every 0.07 s and restored at half; each drop matched to the hit events within "
                         "0.25 s before to 1 s after; only the exposure weapon's hits counted",
                    shots="part B: the player's single shots (Weapon.Fire) at a placed actor whose resistances and "
                          "health the probe sets before each point and reads back",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement="A" in parts and bool(verdicts),
        status="see verdicts",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Rows a part "
              "is not designed to judge read inconclusive in it by design and are left out of the verdicts."))


AM1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-am1.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")
AM1_AMMO_KEYS = ("case", "kind", "count", "planned", "valid", "invalid", "unknown_forms", "level", "weapon_has_lnam",
                 "with_weapon", "with_ammo", "ammo_totals", "at_once", "verdict", "expect", "consistent", "reason")
AM1_LIST_KEYS = ("case", "question", "list", "planned", "valid", "invalid", "unknown_forms", "level", "empty",
                 "items_per_draw", "asked", "read_back", "record_value", "changed", "has_lvlm", "consistent", "verdict",
                 "reason")


def build_am1(runs, platform, harness_commit, date):
    """AM1: parts A and B (docs/am1.md) in one summary. Cases, weapons, lists and ammunition appear by the private
    input's neutral roles; record identifiers are left out; the pilot is named in the notes."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "am1":
            raise ValueError("an AM1 summary takes AM1 runs only")
        a = json.loads((run / "analysis-am1.json").read_text())
        if a["part"] not in ("A", "B"):
            raise ValueError("an AM1 summary takes parts A and B; the pilot is reported in the notes")
        if a["part"] in parts:
            raise ValueError("two runs of the same AM1 part")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        names = list(AM1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                           if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        e = plan["experiment"]
        p = a.get("probe_log") or {}
        ammo = []
        for r in a.get("ammo", []):
            row = {k: r[k] for k in AM1_AMMO_KEYS if k in r}
            row["models"] = {m["model"]: dict(consistent=m["consistent"], p=m["p"]) for m in r.get("models", [])}
            if r.get("after_the_run"):
                row["after_the_run"] = {k: dict(consistent=v["consistent"], p=v["p"])
                                        for k, v in r["after_the_run"].items()}
            ammo.append(row)
        lists = []
        for r in a.get("lists", []):
            row = {k: r[k] for k in AM1_LIST_KEYS if k in r}
            if r.get("variants"):
                row["variants"] = {f"lvlg={x['lvlg']}, lvlm={x['lvlm']}": dict(consistent=x["consistent"], p=x["p"])
                                   for x in r["variants"]}
            if r.get("after_the_run"):
                row["after_the_run"] = {k: dict(consistent=v["consistent"], p=v["p"])
                                        for k, v in r["after_the_run"].items()}
            lists.append(row)
        parts[a["part"]] = _no_ids(dict(
            design_sha256=e["design_sha256"], design_version=e["design_version"],
            probe_sha256=e["probe"]["pex_sha256"], inputs_sha256=e["inputs_sha256"],
            probe_calls=p.get("calls"), probe_answered=p.get("answered"), player=a.get("player"),
            globals=a.get("globals"), changes=[dict(case=c["case"], value=c["value"]) for c in a.get("changes", [])],
            ammo=ammo, ammo_claims=a.get("ammo_claims"), lists=lists, list_claims=a.get("list_claims")))
    verdicts = {}
    for part in parts.values():
        for name, claim in {**(part.get("ammo_claims") or {}), **(part.get("list_claims") or {})}.items():
            if "verdict" in claim:  # claims found after the runs are kept in models, not in the verdicts
                verdicts[name] = claim["verdict"]
        for r in part["ammo"]:
            verdicts["ammo " + r["case"]] = r.get("verdict")
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="AM1",
        question="The ammunition that comes with a weapon given to a container, to the player and to an actor, drawn "
                 "from a list, and in actors' and containers' start inventories, against draws of the weapon's "
                 "ammunition list (LNAM); and use-all lists with a maximum count (LVLM) whose entries carry chances "
                 "of nothing, and a list global (LVLG) that is not constant, set by the probe, and a constant one set "
                 "by the console.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_am1.py", decision_rules="docs/am1.md", design="tools/am1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc): Draws, Spawns, "
                                                   "GiveRead, PlacedMany, GlobalValue, SetGlobal",
                    ammunition="exact models (k draws of LNAM, one draw doubled, the weapon's own kind) tested with "
                               "chi-square on bins in count order, P_MIN 0.001",
                    lists="IT1's evaluator under three LVLG and six LVLM variants, IT1's goodness test; the global's "
                          "value read back before each set of draws",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement="A" in parts and bool(verdicts),
        status="see verdicts",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). The pilot "
              "(part P) ran before and is reported in the run notes, not here."))


EF1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-ef1.json",
                "analysis-ef1-design2.json", "probe-log.json", "probe.log", "scripts-before.json", "scripts-after.json")
EF1_ID_KEYS = re.compile(r"(^|_)(id|ids|ref|refs|form|edid|plugin|mgef)$")
# The part that judges each rule (docs/ef1.md); the pilot judges none. Part C (design 3) replaces part A for the
# sign and AddSpell rules when it is present; part A's verdicts of those two are then reported.
EF1_JUDGED_IN = {"effect_start_spell_lists_v1": "B", "effect_addiction_chance_v1": "B",
                 "effect_list_record_order_v1": "A"}
EF1_JUDGED_IN_C = ("effect_detrimental_negative_v1", "effect_addspell_constant_v1")


def _ef1_scrub(value):
    if isinstance(value, dict):
        return {k: _ef1_scrub(v) for k, v in value.items() if not EF1_ID_KEYS.search(k)}
    if isinstance(value, list):
        return [_ef1_scrub(v) for v in value]
    return value


def _ef1_hazard(add):
    """After the run (reported, not judged): part B's cycles by dose, from the cycles' first addictions; the odds
    before dose i are the fresh doses' odds after the cure plus i times the per-dose rise read in the walk."""
    cyc, fresh, walk = add.get("cycles"), add.get("fresh"), add.get("walk")
    if not (cyc and fresh and walk and walk.get("rows")):
        return None
    rise = walk["rows"][0][3] - walk["rows"][0][2]
    seen_at = cyc["seen_at"]
    top = max(seen_at) if seen_at else 0
    rows = []
    for i in range(top + 1):
        at_risk = sum(1 for x in seen_at if x >= i) + (cyc["cycles"] - cyc["seen"])
        k = sum(1 for x in seen_at if x == i)
        rows.append(dict(dose=i, odds_before=fresh["odds_before"] + rise * i, at_risk=at_risk, addicted=k,
                         rate=round(k / at_risk, 4) if at_risk else None))
    return dict(by_dose=rows, odds_rise_per_dose=rise,
                fitted_after_the_run="p = min(1, max(0, odds_before / 65)), by maximum likelihood over the cycles, "
                                     "the walk and the fresh doses; not judged")


def build_ef1(runs, platform, harness_commit, date):
    """EF1: the pilot and parts A, B and C (docs/ef1.md) in one summary. Items, spells and actor values appear by the
    private input's roles; record identifiers are left out. The pilot is reported (both its design 1 analysis and
    design 2's analysis of the same log); each rule's verdict is the one of the part designed to judge it."""
    parts, evidence, plugin, game = {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "ef1":
            raise ValueError("an EF1 summary takes EF1 runs only")
        a = json.loads((run / "analysis-ef1.json").read_text())
        if a["part"] in parts:
            raise ValueError("two runs of the same EF1 part")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        names = list(EF1_EVIDENCE) + sorted(c["path"] for c in json.loads((run / "result.json").read_text())["captures"]
                                           if c["tag"] != "ready")
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        e = plan["experiment"]
        p = a.get("probe_log") or {}
        part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                    probe_sha256=e["probe"]["pex_sha256"], inputs_sha256=e["inputs_sha256"],
                    probe_log_sha256=p.get("sha256"), probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                    start=a.get("start"), timescale=a.get("timescale"), globals=a.get("globals"),
                    rules=_ef1_scrub(a.get("rules")))
        if a["part"] == "P" and (run / "analysis-ef1-design2.json").is_file():
            d2 = json.loads((run / "analysis-ef1-design2.json").read_text())
            part["rules_design2_analysis"] = _ef1_scrub(d2.get("rules"))
        if a["part"] == "B":
            part["after_the_run"] = dict(addiction=_ef1_hazard((a.get("rules") or {}).get(
                "effect_addiction_chance_v1", {})))
        parts[a["part"]] = part
    verdicts = {}
    for name in sorted({k for x in parts.values() for k in (x["rules"] or {})}):
        if name.startswith("reported"):
            continue
        judge = "C" if name in EF1_JUDGED_IN_C and "C" in parts else EF1_JUDGED_IN.get(name, "A")
        if judge in parts:
            verdicts[name] = parts[judge]["rules"][name].get("verdict")
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="EF1",
        question="Effects of the game's own items and spells on the player: rates, instants, layers, signs, "
                 "durations at two timescales, stacking, entry conditions, AddSpell, DispelSpell, rads against "
                 "health, condition functions 214 and 264, start spells of placed actors, and addiction.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_ef1.py", decision_rules="docs/ef1.md", design="tools/ef1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts), read_outs="the probe's user log (papyrus/osp_probe.psc): EfTrack, EfSpells, "
                                                   "EfAddict (pilot), EfDose (part B), GlobalValue, Spawn, KillSlot",
                    effects="the game's own items consumed, spells cast, added, removed and dispelled, perks added and "
                            "removed, by the probe; actor values, the timescale and condition functions by the console",
                    reads="value, base and percentage every 0.05 s; HasMagicEffect, HasSpell, HasPerk; layer cases "
                          "start restored (design 2)",
                    tolerances="0.75 s on times, 2 on health and action-point totals, 0.01 on levels",
                    addiction="99.9 % Clopper-Pearson interval of the fresh rate; two-proportion test, P_MIN 0.001",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement="A" in parts and "B" in parts,
        status="see verdicts; the pilot is reported only",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). " + (
            "Part C (design 3, the attributes set to 5 first) judges the sign and AddSpell rules; part A's verdicts "
            "of those two, with the attributes at 1, are reported in models.A." if "C" in parts else
            "Part A's sign verdict is unexplained because the attributes started at 1 (docs/ef1.md, design 3); "
            "part C, designed after part A, has not run.")))


PK1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-pk1.json", "probe-log.json",
                "probe.log", "papyrus.log", "scripts-before.json", "scripts-after.json")


def _pk1_misses(rules):
    """After the runs (reported, not judged): part C's shot points left out because one of their three shots read 0
    (a miss, DM1's reading), with the median of the shots that hit and the candidates within tolerance of it."""
    import analyze_pk1
    out = {}
    def walk(name, x):
        for case, c in (x.get("cases") or {}).items():
            why = c.get("left_out") or ""
            if not why.startswith("the shots of the point disagree"):
                continue
            hits = sorted(float(v) for v in why.split(": ", 1)[1].split(", ") if float(v) > 0)
            if not hits or (hits[-1] - hits[0]) > analyze_pk1.SHOT_SPREAD * hits[0] + analyze_pk1.ABS_TOL:
                continue
            mid = hits[len(hits) // 2]
            preds = c.get("predictions") or {}
            out.setdefault(name, {})[case] = dict(
                hits=len(hits), misses=3 - len(hits), loss=round(mid, 4),
                fits=[k for k, v in preds.items() if isinstance(v, (int, float)) and abs(mid - v) <= analyze_pk1.tol(v)])
    for name, x in rules.items():
        if isinstance(x, dict) and name != "reported":
            walk(name, x)
    return out


def build_pk1(runs, platform, harness_commit, date):
    """PK1: the pilots (reported) and parts A, B and C (docs/pk1.md). The parts' reads are judged together, as the
    decision rules say (a rule judged in two parts is judged once, on every case); each pilot is reported with its
    own analysis. Perks, items and actor values appear by the private input's roles; record identifiers are left
    out."""
    import analyze_pk1
    parts, pilots, evidence, plugin, game = [], {}, {}, None, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "pk1":
            raise ValueError("a PK1 summary takes PK1 runs only")
        e = plan["experiment"]
        ready = json.loads((run / "ready.json").read_text()) if (run / "ready.json").is_file() else {}
        g, f = ready.get("game", {}), ready.get("f4se", {})
        if g:
            game = dict(version=g.get("runtime_version") or g.get("version"),
                        f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan.get("plugin_installed_sha256") or plugin
        key = e["part"] if e["part"] != "P" else f"P_design{e['design_version']}"
        if key in evidence:
            raise ValueError("two runs of the same PK1 part")
        evidence[key] = {n: digest(run / n) for n in PK1_EVIDENCE if (run / n).is_file()}
        if e["part"] == "P":
            a = json.loads((run / "analysis-pk1.json").read_text()) if (run / "analysis-pk1.json").is_file() else {}
            pl = a.get("probe_log") or {}
            res = json.loads((run / "result.json").read_text())
            pilots[key] = dict(design_version=e["design_version"], design_sha256=e["design_sha256"],
                               probe_calls=pl.get("calls"), probe_answered=pl.get("answered"),
                               failed=bool(a.get("failed_runs")) or res.get("success") is False,
                               rules=_ef1_scrub({k: v.get("verdict_if_judged") for k, v in (a.get("rules") or {}).items()
                                                 if isinstance(v, dict) and "verdict_if_judged" in v}) or None)
        else:
            parts.append(run)
    a = analyze_pk1.analyse(parts, write=False)
    runs_ = a.get("runs", {})
    models = dict(
        sites=a.get("sites"),
        parts={k: dict(probe_log_sha256=(x.get("probe_log") or {}).get("sha256"),
                       probe_calls=(x.get("probe_log") or {}).get("calls"),
                       probe_answered=(x.get("probe_log") or {}).get("answered"),
                       events=(x.get("probe_log") or {}).get("events"), player_died=x.get("player_died"),
                       xp=x.get("xp"), globals=x.get("globals"), status=x.get("status"))
               for k, x in runs_.items()},
        rules=_ef1_scrub(a.get("rules")), pilots=pilots,
        after_the_runs=dict(shots_with_a_miss=_pk1_misses(a.get("rules") or {})))
    verdicts = {k: v.get("verdict") for k, v in (a.get("rules") or {}).items()
                if isinstance(v, dict) and "verdict" in v}
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="PK1",
        question="The game's own perks on the player and a placed actor: requirements, abilities (archetypes 0 and "
                 "34, held and removed), condition function 277, the XP reward, a consumed item's magnitude and "
                 "duration, entry functions 1, 2, 3, 13 and 14, the order of entries, tabs run on 0, rank, and the "
                 "sites of damage taken and dealt.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_pk1.py", decision_rules="docs/pk1.md", design="tools/pk1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(runs_), design_version=a.get("design_version"), design_sha256=a.get("design_sha256"),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): EfTrack, RewardXP, Watch, FireAt, Setv, "
                              "Spawn, Adopt, Status, GlobalValue; hits counted by osp_hits",
                    effects="the game's own perks added and removed by the probe and by the console (on the player "
                            "and on a picked placed actor); actor values set or forced by the console and read back; "
                            "no plugin of ours",
                    tolerances="0.5 % (at least 0.011) on hit and shot losses and levels; 2 + 0.2 % on item totals, "
                               "1.5 % on rates; 0.02 on XP; 0.1 on HasPerk",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=models, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=all(k in runs_ for k in "ABC") and not a.get("reported_only"),
        status="see verdicts; the pilots are reported only",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Every run "
              "was made on the iMac by the Sol (the Codex agent there). The item cases read nothing: the rads, "
              "forced (pilot 3) or set as the base (part A), never moved under the item, so the item rules stay "
              "inconclusive. Part C's points with one missed shot of three are left out by the decision rules; "
              "their numbers are under models.after_the_runs, reported, not judged."))


CF1_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-cf1.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")


def _cf1_current_locations(run, plan):
    """Reported, not judged: per place and subject, the role (own, parent, grandparent, unrelated, none or another)
    of the current location the Papyrus route's location reads wrote, read from the run's probe log."""
    import analyze_it1
    e = plan["experiment"]
    found = analyze_it1.probe_lines((run / "probe.log").read_bytes().decode("latin-1"))
    places = {p["role"]: p for p in e["inputs"].get("places", [])}
    out = {}
    for r in e["reads"]:
        if r.get("row") != 359 or r.get("route") != "papyrus":
            continue
        lines = found.get(r["tag"], [])
        words = lines[0][1] if lines and lines[0][0] == "ask" else []
        roles = {v: k for k, v in places[r["place"]]["locations"].items()}
        at = int(words[2]) if len(words) == 3 and words[2].isdigit() else None
        role = None if at is None else "none" if at == 0 else roles.get(at, "another")
        out.setdefault(r["place"], {}).setdefault(r["subject"], set()).add(role)
    return {p: {s: sorted(x, key=str) for s, x in subj.items()} for p, subj in out.items()}


def build_cf1(runs, platform, harness_commit, date):
    """CF1: confirmation batch 1, parts A and B (docs/cf1.md), judged against docs/cf1-preregistration.md. A part
    whose run failed is not judged and stays out. Subjects, places, bases and weapons appear by the private input's
    roles; record identifiers are left out."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf1":
            raise ValueError("a CF1 summary takes CF1 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf1.json").is_file():
            raise ValueError("a failed CF1 run is not judged (docs/cf1-preregistration.md, After the run)")
        a = json.loads((run / "analysis-cf1.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF1 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF1_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        rules = {}
        for k, v in a["verdicts"].items():
            if k == "cell_reads":
                rules["place_reads"] = _no_ids(v)
            else:
                rules[k] = _no_ids(v)
            if isinstance(v, dict) and "verdict" in v:
                verdicts[k] = v["verdict"]
        part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                    preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                    probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                    probe_calls=p.get("calls"), probe_answered=p.get("answered"), rules=rules)
        if a["part"] == "A":
            part["current_locations_reported"] = _cf1_current_locations(run, plan)
        parts[a["part"]] = part
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF1",
        question="Confirmation batch 1: five rules written after C1's, AV1's and DM1's data (function 359 for the "
                 "parent and grandparent of the current location, function 73 of -2 for an unlisted faction, "
                 "HasKeyword on an actor base, a relative level's lower bound of 0, typed energy loss), with the "
                 "pending floor rule of relative levels reported apart, read at points no earlier run read against "
                 "predictions fixed before the run.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf1.py", decision_rules="docs/cf1-preregistration.md",
                     design="tools/cf1_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): Ask, GlobalValue (the console's own "
                              "evaluation set into a scratch global), Player, Placed; part B: Setv, FireAt and the "
                              "hit counter (papyrus/osp_hits.psc)",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Every run "
              "was made on the iMac by the Sol (the Codex agent there). current_locations_reported is not judged: "
              "the pre-registration judges function 359 only where the subject's current location is the place's "
              "own. Part B's physical resistances 200 and 100 read back as set after the probe's ModValue fallback "
              "(SetValue left the value at the base, 0); the energy resistances took SetValue. A part's own harness "
              "commit is in harness.commit when the parts ran at different commits; the design, analysis and probe "
              "hashes of each part are in its model."))


# Part A, found after the run from the private records (reported, not judged; numbers by role, no rule drawn).
CF2_NOTES = (
    "Part A, after the run: every one of the 19 save-place containers was found at its record's own reference "
    "(within 0.75 units of the record position). 14 agree exactly; near_18 differs by -0.001 in weight, within the "
    "tolerance. Of the 5 that differ, near_11 and near_19 differ in weight only (-2.0 and -20.0; values exact), "
    "were not listed, and each gap equals count x record weight of one consumable record they hold (20 x 0.1 and "
    "200 x 0.1); other consumables of the same record weight counted in full in other containers. near_1, near_8 "
    "and near_15 differ in weight and value (+23.0 and +413, +30.69 and +2959, +127.70 and +1356), are the only "
    "three the script extender listed (forms and counts equal to the record's entries) and the only three whose "
    "entries include armor with an object template (55 of 109, 13 of 13 and 162 of 338 entries). Causes not "
    "checked, not assumed: per-instance armor data, a weight the game gives some consumables, state the save holds "
    "for these containers. The 7 containers with leveled lists listed nothing; in each, the value read is the fixed "
    "value less the record's list units (17-7, 10-17, 13-52, 85-1, 71-3, 390-3, 240-7), and the weight the fixed "
    "weight less the same number, after a third consumable record (ref_7, 5 x 0.1) and an ammunition entry (ref_5, "
    "0.054) counted 0. Neither pre-registered reading holds; no rule is drawn from these numbers.")


CF2_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-cf2.json", "probe-log.json",
                "probe.log", "scripts-before.json", "scripts-after.json")


def _cf2_reported(run, plan):
    """Added after part A's run (reported, not judged): per container read, whether the script extender listed its
    forms, and the weight and value read less the pre-registered fixed sums; for a container with leveled lists, the
    number of list units its record holds (the sum of the list entries' counts)."""
    import analyze_cf2
    import analyze_it1
    e = plan["experiment"]
    found = analyze_it1.probe_lines((run / "probe.log").read_bytes().decode("latin-1"))
    cs = {c["role"]: c for c in e["inputs"]["containers"]}
    out = {}
    for r in e["reads"]:
        if r.get("question") != "container":
            continue
        got = analyze_cf2.container_read(found.get(r["tag"], []))
        if not got["answered"]:
            out[r["container"]] = dict(answered=False)
            continue
        c = cs[r["container"]]
        row = dict(listed=bool(got.get("listing")), weight_less_fixed=round(got["weight"] - r["w_fixed"], 4),
                   value_less_fixed=got["value"] - r["v_fixed"])
        if c.get("lists"):
            row["list_units"] = sum(x["count"] for x in c["lists"])
        out[r["container"]] = row
    return out


def build_cf2(runs, platform, harness_commit, date):
    """CF2: confirmation batch 2, parts A and B (docs/cf2.md), judged against docs/cf2-preregistration.md. A part
    whose run failed is not judged and stays out. Containers, weapons and lists appear by the private input's roles;
    record identifiers are left out."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf2":
            raise ValueError("a CF2 summary takes CF2 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf2.json").is_file():
            raise ValueError("a failed CF2 run is not judged (docs/cf2-preregistration.md, After the run)")
        a = json.loads((run / "analysis-cf2.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF2 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF2_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        rules = {k: _no_ids(v) for k, v in a["verdicts"].items()}
        for k, v in a["verdicts"].items():
            if isinstance(v, dict) and "verdict" in v:
                verdicts[k] = v["verdict"]
        parts[a["part"]] = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                                probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                                player_levels=a.get("player_levels"), rules=rules)
        if a["part"] == "A":
            parts["A"]["reported_after_the_run"] = _cf2_reported(run, plan)
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF2",
        question="Confirmation batch 2: three rules written after IT1's and AM1's data (a container never opened "
                 "holds its record's fixed sums, with containers holding leveled lists read apart; a weapon given "
                 "directly brings one draw of its ammunition list a unit; a use-all list with a maximum count keeps "
                 "the first entries that gave), read at points no earlier run read against predictions fixed "
                 "before the run.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf2.py", decision_rules="docs/cf2-preregistration.md",
                     design="tools/cf2_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): InventoryNear and Inventory (part A), "
                              "Draws (part B), Player",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Every run "
              "was made on the iMac by the Sol (the Codex agent there). A part's own harness commit is in "
              "harness.commit when the parts ran at different commits; the design, analysis and probe hashes of "
              "each part are in its model. models.A.reported_after_the_run was added after the run: reported, "
              "not judged." + (" " + CF2_NOTES if "A" in parts else "")))


CF4_EVIDENCE = CF2_EVIDENCE[:4] + ("analysis-cf4.json",) + CF2_EVIDENCE[5:]
CF4_NOTES = (
    "Part A, after the run (reported, not judged). Current location: radius_parent held at all 17 cells, but it "
    "predicts the same as own at 16 of them; the one cell that tells them apart (the only one whose parent location "
    "holds a world location radius) is CF1's parent case, read again, from which the candidate was written: the "
    "run is a replication there and no new test of radius_parent. own failed at that cell only; own_or_previous "
    "failed at the 3 cells without a location (none read, not the previous one) and that cell; lcsr_or_parent "
    "failed at the 4 cells whose location has no LCSR but has a parent (own read). IsInLocation of the root location "
    "read 0 in the 3 cells without a location. Loaded containers: 10 of 15 read weight 0 and value 0 with nothing "
    "listed; 5 listed 1 to 14 units of 1 or 2 forms, and in each the weight and value read are the listing's sums of "
    "count x record weight and value with ammunition weighed 0 (one container: 14 units, read 0.1 where all weights "
    "give 0.425); no loaded container read the list units subtracted. The records' chances of none at player level 1 "
    "(LVLD, or the LVLG global's record value, and byte 10 of each entry), computed outside the harness, put the "
    "expected number of loaded containers whose lists give nothing at 9.3 of 15; 10 read empty. Read where they "
    "stand, the 3 containers whose lists cannot give nothing by those chances also read the list units subtracted "
    "with nothing listed. Part B, after the run: every odds value rested at -70; the addiction count read 0 at every "
    "line, two addiction messages showed on screen near the end (the count is reported, not judged).")


def _cf4_reported(run, plan, analysis):
    """Added after the run (reported, not judged): which cells tell the location candidates apart and where each
    fails; the loaded containers' pattern (empty or listed, listing sums with and without the zero class)."""
    v = analysis["verdicts"]
    out = {}
    if analysis["part"] == "A":
        import cf4_design
        cells = [c for c in v["current_location"]["cells"] if c.get("judged")]
        fails = {k: [c["cell"] for c in cells if not c["candidates"][k]] for k in cf4_design.LOCATION_CANDIDATES}
        tours = {t["role"]: t for t in plan["experiment"]["inputs"]["tour"]}
        apart = {}
        for k in cf4_design.LOCATION_CANDIDATES:
            if k == "radius_parent":
                continue
            apart[k] = [c for c in tours if cf4_design.predicted_location("radius_parent", tours[c], -1)
                        != cf4_design.predicted_location(k, tours[c], -1)]
        out["current_location"] = dict(fails=fails, places_telling_radius_parent_apart=apart)
        rows = v["containers_loaded"]["rows"]
        out["containers_loaded"] = dict(
            empty_zero=sum(1 for r in rows if r.get("judged") and not r.get("listed") and r["weight"] == 0
                           and r["value"] == 0),
            listed=sum(1 for r in rows if r.get("judged") and r.get("listed")),
            listed_units=[r["listed"] for r in rows if r.get("judged") and r.get("listed")],
            listing_sums_zero_where_listed=sum(1 for r in rows if r.get("judged") and r.get("listed")
                                               and r["readings"]["listing_sums_zero"]),
            units_subtracted=sum(1 for r in rows if r.get("judged") and r["readings"]["units_off"]))
    else:
        items = v["addiction_odds"]["items"]
        out["addiction_odds"] = dict(rest=v["addiction_odds"]["rest"], lines_out_of_scope=sum(
            it["dose_lines"] - it["judged_doses"] for it in items))
    return out


def build_cf4(runs, platform, harness_commit, date):
    """CF4: confirmation batch 4, parts A and B (docs/cf4.md), judged against docs/cf4-preregistration.md. A part
    whose run failed is not judged and stays out. Cells, actors, containers and items appear by the private input's
    roles; record identifiers are left out."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf4":
            raise ValueError("a CF4 summary takes CF4 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf4.json").is_file():
            raise ValueError("a failed CF4 run is not judged (docs/cf4-preregistration.md, After the run)")
        a = json.loads((run / "analysis-cf4.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF4 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF4_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        rules = {k: _no_ids(x) for k, x in a["verdicts"].items()}
        for k, x in a["verdicts"].items():
            if isinstance(x, dict) and "verdict" in x:
                verdicts[k] = x["verdict"]
        parts[a["part"]] = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                                probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                                player_levels=a.get("player_levels"), rules=rules,
                                reported_after_the_run=_cf4_reported(run, plan, a))
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF4",
        question="Confirmation batch 4: two rules written after DM1's and EF1's data (a placed actor with header flag "
                 "0x200 reads dead at the start; a dose raises its odds actor value by its own entry's magnitude and "
                 "a cure brings it back to its base) read at points no earlier run read against predictions fixed "
                 "before the run; and two first measurements with their criteria fixed before the run (the current "
                 "location after a cell load against four candidate rules; the weight and value of containers with "
                 "leveled lists never opened, where they stand and in loaded cells, against five readings).",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf4.py", decision_rules="docs/cf4-preregistration.md",
                     design="tools/cf4_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): Ask, DeadRef, Inventory and InventoryNear "
                              "after console cell loads (part A); EfDose with the hit counter's actor value slots "
                              "(part B); Player",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; first measurements (current_location, containers_*) are observations, not "
               "confirmations; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Every run "
              "was made on the iMac by the Sol (the Codex agent there). models.*.reported_after_the_run and the text "
              "below were added after the run: reported, not judged. " + CF4_NOTES))


def _cf4_words(data):
    """The CF4 summary with the word the identifier check reserves for record names replaced by "place" in keys and
    text (the input's roles c01... and the numbers stay)."""
    text = json.dumps(data)
    text = re.sub(r"\bcells\b", "places", text)
    text = re.sub(r"\bcell\b", "place", text)
    return _short(json.loads(text))


CF5_EVIDENCE_A = CF2_EVIDENCE[:4] + ("analysis-cf5.json",) + CF2_EVIDENCE[5:]
CF5_EVIDENCE_B = ("plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-cf5.json")
CF5_NOTES = (
    "After the run (reported, not judged). Current location: the radius cell read its own location, not the parent "
    "its parent location's radius gave radius_parent; own held at all 10 judged places, and over CF4 and CF5 together "
    "(27 places) the parent was read at one place only, CF1's. Of the record features the input names, what sets that "
    "place apart from the radius cell read here is open: its own location holds no LCSR where the radius cell's does, "
    "and its parent location's radius is 6000 where the radius cell's is 1600. Read where they stand: units_off held at "
    "all 16, entries in place of units at the 7 whose units equal their entries; the vendor chests whose lists cannot "
    "give nothing by the records' chances at level 1 listed nothing as well. Loaded: 14 of 20 read weight 0 and value "
    "0 with nothing listed (12.1 expected empty from the records' chances, computed outside the harness), 6 listed 1 "
    "to 13 units; the zero class weighed 0 where listed. In the radius place two actors of the game stood near the "
    "player and the screen showed a dialogue menu at one point; the run's reads there were all answered.")


def _cf5_key_sets(o):
    return {k: dict(accepted_segments=d.get("accepted_segments"), planned_segments=d.get("planned_segments"),
                    hold_times=d.get("hold_times"), speed=d.get("speed"), speed_se=d.get("speed_se"),
                    intercept=d.get("intercept"), max_abs_residual=d.get("max_abs_residual"),
                    relative_error=d.get("relative_error"), bearing_error_deg=d.get("bearing_error_deg"),
                    within=d.get("within"))
            for k, d in o["key_sets"].items()}


def _cf5_gait(o):
    return dict(predicted=o["predicted"], verdict=o["verdict"], judged_key_sets=o["judged_key_sets"], needed=o["needed"],
                pooled_speed=o.get("pooled_speed"), pooled_relative_error=o.get("pooled_relative_error"),
                refuted_by=o.get("refuted_by"), per_key_set=_cf5_key_sets(o))


def build_cf5(runs, platform, harness_commit, date):
    """CF5: confirmation batch 5, parts A and B (docs/cf5.md), judged against docs/cf5-preregistration.md. A part
    whose run failed is not judged and stays out. Part A's places and containers appear by the private input's roles;
    part B gives no position of the player in the world (the place is the save's)."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf5":
            raise ValueError("a CF5 summary takes CF5 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf5.json").is_file():
            raise ValueError("a failed CF5 run is not judged (docs/cf5-preregistration.md, After the run)")
        a = json.loads((run / "analysis-cf5.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF5 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        names = CF5_EVIDENCE_A if a["part"] == "A" else CF5_EVIDENCE_B
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in names if (run / n).is_file()}
        common = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                      preregistration_sha256=e["preregistration_sha256"], sequence_sha256=plan.get("sequence_sha256"))
        if a["part"] == "A":
            v = a["verdicts"]
            p = a.get("probe_log") or {}
            cl = v["current_location"]
            location = dict(rule=cl["rule"], verdict=cl["verdict"], judged=cl["judged"], needed=8,
                            radius_places_judged=cl["radius_cells_judged"], outcomes=cl["outcomes"],
                            candidates_hold=cl["candidates_hold"], fails=cl["fails"],
                            places=[dict(role=r["cell"], chosen_to_tell_apart=r["why"], judged=r["judged"],
                                         outcome=r.get("outcome"),
                                         candidates={k: bool(x) for k, x in (r.get("candidates") or {}).items()},
                                         in_root_location=r.get("in_root_location")) for r in cl["cells"]])
            def rows(rs, loaded):
                out = []
                for r in rs:
                    row = dict(role=r["container"], group=r["group"], units=r["units"], entries=r["entries"],
                               fixed_part_above_zero=r["fixed_nonzero"], judged=r["judged"], weight=r["weight"],
                               value=r["value"], units_listed=r["listed"], agrees=r.get("agrees"),
                               readings={k: bool(x) for k, x in (r.get("readings") or {}).items()})
                    if not loaded:
                        row["predicted_weight_value"] = r.get("predicted")
                    out.append(row)
                return out
            st, lo = v["containers_standing"], v["containers_loaded"]
            standing = dict(rule=st["rule"], verdict=st["verdict"], judged=st["judged"],
                            judged_by_group=st["judged_by_group"], units_apart_judged=st["units_apart_judged"],
                            fixed_part_above_zero_judged=st["fixed_nonzero_judged"], disagree=st["disagree"],
                            readings_hold=st["readings_hold"], containers=rows(st["rows"], False))
            loaded = dict(rule=lo["rule"], verdict=lo["verdict"], judged=lo["judged"],
                          listing_something=lo["listing_something"], empty=lo["empty"], disagree=lo["disagree"],
                          readings_hold=lo["readings_hold"], containers=rows(lo["rows"], True))
            for k, x in (("current_location", location), ("containers_standing", standing),
                         ("containers_loaded", loaded)):
                verdicts[x["rule"]] = x["verdict"]
            parts["A"] = dict(common, inputs_sha256=e["inputs_sha256"], probe_sha256=e["probe"]["pex_sha256"],
                              probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                              player_levels=a.get("player_levels"),
                              rules=dict(current_location=location, containers_standing=standing,
                                         containers_loaded=loaded))
        else:
            v = a["verdicts"]
            d, sn = v["diagonal"], v["sneak"]
            dumps = {n: dict(height=(c.get("offset") or [None] * 3)[2], horizontal_offset=c.get("horizontal_offset"),
                             sneaking=c.get("sneaking"), complete=c.get("camera_complete"))
                     for n, c in a["camera_dumps"].items()}
            verdicts[d["rule"]] = d["verdict"]
            verdicts[sn["rule"]] = sn["verdict"]
            parts["B"] = dict(common, movement_sha256=a.get("movement_sha256"),
                              segments_accepted=sum(1 for r in a["segments"] if r.get("accepted")),
                              segments_planned=len(a["segments"]),
                              tolerance=e["design"]["tolerance"],
                              rules=dict(diagonal=dict(rule=d["rule"], verdict=d["verdict"], run=_cf5_gait(d["run"]),
                                                       walk=_cf5_gait(d["walk"])),
                                         sneak=dict(rule=sn["rule"], verdict=sn["verdict"], run=_cf5_gait(sn["run"]),
                                                    walk=_cf5_gait(sn["walk"]), eye=sn["eye"])),
                              camera_dumps=dumps)
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF5",
        question="Confirmation batch 5: five rules written after CF3's and CF4's data, each set as a prediction "
                 "before the run at points no earlier run read: the current location after a console load into an "
                 "interior place (radius_parent); a persistent container with leveled lists read where it stands "
                 "(fixed sums less the list units, nothing listed), ordinary ones and vendor chests; a container with "
                 "leveled lists in a loaded place (the listing's sums); two movement keys held together (one key's "
                 "speed, 45 degrees off); sneaking (205 and 90 units per second, camera 80.486 over the root).",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf5.py", decision_rules="docs/cf5-preregistration.md",
                     design="tools/cf5_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="part A: the probe's user log (papyrus/osp_probe.psc): Ask, Inventory and InventoryNear "
                              "after console loads, Player; part B: node dumps of the player's root and camera "
                              "between timed key holds (M1's and CF3's routes)",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers and positions in "
              "the save's place). Both runs were made on the iMac by the Sol (the Codex agent there). The text below "
              "was added after the run: reported, not judged. " + CF5_NOTES))


CF6_JUDGED_ANALYSIS_SHA256 = "0f5e00756d724e52474989ef13114f35dc8e4c505a81336406e773da03191190"   # pinned for the run
CF6_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf6.json")
CF6_NOTES = (
    "After the run (reported, not judged). Part B's copies: every reference placed during the run printed its form "
    "ID as a negative number (the 0xFF index read as a signed 32-bit integer), and the pinned analysis parsed found "
    "IDs with a digits-only test taken from CF2, where only references of the plugins stood; so all 27 copies read "
    "as not found, the three rules resting on them lacked valid reads and stayed inconclusive. The copies were "
    "placed and answered (27 of 27). Read again with the parse repaired (tools/analyze_cf6.py found_id, a copy "
    "counted only with the 0xFF index), the same criteria give: the listing equal to the record at 30 of 30 judged "
    "reads; the two judged templated bases drew per reference (8 distinct totals among 8 copies each); the "
    "fixed-only base gave the record's sums at 5 of 5; the third templated base, reported only, gave 8 copies equal "
    "to its standing reference. These readings are not verdicts; CF7 confirms them at new points.")


def _cf6_after(run):
    """CF6 part B read again from the raw probe log with the repaired found-ID parse (reported, never judged)."""
    import analyze_cf6
    plan = json.loads((run / "plan.json").read_text())
    e = plan["experiment"]
    found = analyze_cf6.probe_lines((run / "probe.log").read_bytes().decode("latin-1"))
    _, V = analyze_cf6.part_b(found, e["reads"], e["inputs"])
    out = {}
    for rule, x in V.items():
        row = dict(reading=x["verdict"], judged=x["judged"], needed=x["needed"])
        if "cases" in x and rule == analyze_cf6.D.RULES["copies"]:
            row["copies"] = {r: dict(valid=c["valid"], distinct=c["distinct"], reading=c["reading"],
                                     judged=c["judged"]) for r, c in x["cases"].items()}
        out[rule] = row
    return dict(analysis_sha256=digest(Path(analyze_cf6.__file__)), readings=out)


def build_cf6(runs, platform, harness_commit, date):
    """CF6: confirmation batch 6, parts A and B (docs/cf6.md), judged against docs/cf6-preregistration.md by the
    analysis pinned there. A part whose run failed is not judged and stays out. Containers appear by role."""
    parts, evidence, plugin, game, verdicts, after = {}, {}, None, {}, {}, None
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf6":
            raise ValueError("a CF6 summary takes CF6 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf6.json").is_file():
            raise ValueError("a failed CF6 run is not judged (docs/cf6-preregistration.md, After the run)")
        a = json.loads((run / "analysis-cf6.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF6 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF6_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        common = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                      preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                      probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                      probe_calls=p.get("calls"), probe_answered=p.get("answered"))
        v = a["verdicts"]
        for rule, x in v.items():
            verdicts[rule] = x["verdict"]
        if a["part"] == "A":
            points = {k: dict(reads=x["losses"], hits=x["hits"], point=x["value"], skip=x["skip"])
                      for k, x in a["points"].items()}
            rules = {}
            for rule, x in v.items():
                rules[rule] = {k: y for k, y in x.items() if k != "cases"}
                rules[rule]["cases"] = {c: dict(observed=d.get("observed"), predictions=d.get("predictions"),
                                                fits=d.get("fits"), skip=d.get("skip"))
                                        for c, d in x.get("cases", {}).items()}
            parts["A"] = dict(common, control=a["control"], controls_reported=a["controls_reported"],
                              points=points, rules=rules)
        else:
            keep = ("container", "question", "phase", "copy", "answered", "found_own", "valid", "weight", "value",
                    "w_fixed", "v_fixed", "excess_weight", "excess_value", "listed", "listing_equals_record")
            rows = [{k: r.get(k) for k in keep} for r in a["reads"]]
            for r in rows:
                r["role"] = r.pop("container")
            rules = {}
            for rule, x in v.items():
                rules[rule] = {k: y for k, y in x.items() if k not in ("cases", "disagree")}
                rules[rule]["disagree"] = len(x.get("disagree") or [])
                if "cases" in x:
                    rules[rule]["cases"] = {c: {k: y for k, y in d.items() if k != "reads"}
                                            for c, d in x["cases"].items()}
            parts["B"] = dict(common, reads=rows, rules=rules)
            after = _cf6_after(run)
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF6",
        question="Confirmation batch 6: the perk entry's rank rule confirmed at a new perk (each rank sets its own "
                 "value, read on five ranks given one by one and on two given by the console), one removal of a "
                 "ranked perk (the whole perk goes), and four readings on containers with leveled lists: totals "
                 "kept within a run, the listing fixed by the record, one draw per placed reference, and a "
                 "fixed-only base as the control.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf6.py", decision_rules="docs/cf6-preregistration.md",
                     design="tools/cf6_design.py", judged_analysis_sha256=CF6_JUDGED_ANALYSIS_SHA256),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): part A, PK1's hit route with five shots "
                              "per point; part B, InventoryNear where each container stands and InventoryPlaced on "
                              "copies of its base",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a part whose run failed is absent",
        reported_after_run=after,
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Both runs "
              "were made on the iMac by the Sol (the Codex agent there) through the session kit. The text below "
              "was added after the run: reported, not judged. " + CF6_NOTES))


CF7_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf7.json")
CF7_NOTES = (
    "After the run (reported, not judged). The refuted listing: in every one of the 24 templated copies each record "
    "entry was listed at its record count; the copies of n1 and n3 listed besides them ammunition forms the record "
    "does not hold (3 in every n1 copy, 1 in every n3 copy), one for each weapon of those bases with an ammunition "
    "list (WEAP LNAM; the five other weapons have none), each of the kind its list gives and at a count within its list's "
    "range in 32 of 32 cases (ranges 6 to 11, 3 to 7, exactly 100, 5 to 9; read 7 to 11, 3 to 7, 100, 5 to 9), "
    "different between copies where the range allows: one draw of the weapon's list, as the engine's supported AM1 "
    "rule for a weapon a container record holds says. n2, whose weapon also has a list (3 to 7 of the ammunition the "
    "record already holds at 50), listed 50 and nothing else in 8 of 8 copies: no draw, against that rule. The "
    "reading, not the analysis, is wrong: it left out the weapons' ammunition lists. CF6's bases held armor only, "
    "where the reading held. The draw per reference: n2, with no added ammunition, read 5 distinct totals among 8, "
    "so its confirmation does not rest on the ammunition counts.")


def build_cf7(runs, platform, harness_commit, date):
    """CF7: confirmation batch 7, parts A and B (docs/cf7.md), judged against docs/cf7-preregistration.md by the
    analysis pinned there. A part whose run failed is not judged and stays out. Records appear by role only."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf7":
            raise ValueError("a CF7 summary takes CF7 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf7.json").is_file():
            raise ValueError("a failed CF7 run is not judged (docs/cf7-preregistration.md, What any outcome does)")
        a = json.loads((run / "analysis-cf7.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF7 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF7_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        common = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                      preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                      probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                      probe_calls=p.get("calls"), probe_answered=p.get("answered"))
        for rule, x in a["verdicts"].items():
            verdicts[rule] = x["verdict"]
        if a["part"] == "A":
            parts["A"] = dict(common, rules=a["verdicts"], reported=a["reported"])
        else:
            keep = ("container", "copy", "answered", "found_own", "valid", "weight", "value", "w_fixed", "v_fixed",
                    "excess_weight", "excess_value", "listed", "listing_equals_record")
            rows = [{k: r.get(k) for k in keep} for r in a["reads"]]
            for r in rows:
                r["role"] = r.pop("container")
            parts["B"] = dict(common, reads=rows, rules=a["verdicts"])
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF7",
        question="Confirmation batch 7: nine rules an exploration supported on macOS (initial enable flags, "
                 "enable-parent chains, a global's stored value, a placed reference's position) read at new points "
                 "on Windows, and three container readings judged for the first time on placed copies of new bases "
                 "(the listing fixed by the record, one draw per placed reference, a fixed-only base's sums).",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf7.py", decision_rules="docs/cf7-preregistration.md",
                     design="tools/cf7_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): part A, RefInfo and GlobalValue at the "
                              "save's place; part B, InventoryPlaced on copies of each base",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Both runs "
              "were made on the iMac by the Sol (the Codex agent there) through the session kit. Records appear by "
              "role only. The text below was added after the run: reported, not judged. " + CF7_NOTES))


CF8_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf8.json")
CF8_NOTES = (
    "After the run (reported, not judged). Land: in both launches one vertex point and one quad centre rested off every "
    "candidate, the vertex 29.9 and the quad centre 109.5 units above the engine's height, the same in both launches "
    "within 0.01; our walker had found only the land there (one of them in a column with more surfaces than the land, "
    "above the clearance band). Every other placed point rested within 0.14 (vertices) and 0.65 (quad centres) of the "
    "engine's height. Each of the five rules left inconclusive has more judged points than needed and no point at an "
    "alternative: the one point off every candidate is all that keeps it open, under the protocol fixed before the run. "
    "Part B: each templated entry of n1, n2 and n3 (four armor items) has an object template of two combinations, the "
    "default with no modification and one with a keyword and one modification whose property entries include the value; "
    "every one of the 24 copies read its record's sums (32 templated entries), so no copy carried the modification. "
    "CF6's copies that differed held templated items with two or more combinations without a keyword; CF7's held weapons "
    "with templates of 3 to 19 combinations. Which combination a copy drew is not read here; that a combination with a "
    "keyword is not drawn for a copy placed from the console is an observation, not a measured rule. a1 (reported only): "
    "ammunition 6, 3 and 6 against one draw per weapon entry (4 to 12).")


def build_cf8(runs, platform, harness_commit, date):
    """CF8: confirmation batch 8, parts AT, AU (two launches of the land tour) and B (docs/cf8.md), judged against
    docs/cf8-preregistration.md by the analysis pinned there; the land rules across the two launches as that file says.
    A part whose run failed is not judged and stays out. Records and points appear by role only."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf8":
            raise ValueError("a CF8 summary takes CF8 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf8.json").is_file():
            raise ValueError("a failed CF8 run is not judged (docs/cf8-preregistration.md, What any outcome does)")
        a = json.loads((run / "analysis-cf8.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF8 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF8_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        common = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                      preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                      probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                      probe_calls=p.get("calls"), probe_answered=p.get("answered"))
        if a["part"] == "B":
            keep = ("container", "copy", "answered", "found_own", "valid", "weight", "value", "w_fixed", "v_fixed",
                    "excess_weight", "excess_value", "listed", "ammo_counts", "ammo_in_range")
            rows = [{k: r.get(k) for k in keep} for r in a["reads"]]
            for r in rows:
                r["role"] = r.pop("container")
            parts["B"] = dict(common, reads=rows, rules=a["verdicts"], reported=a["reported"])
            for rule, x in a["verdicts"].items():
                verdicts[rule] = x["verdict"]
        else:
            parts[a["part"]] = dict(common, rules=a["verdicts"], reported=a["reported"])
    land = [parts[k] for k in ("AT", "AU") if k in parts]
    if len(land) == 1:
        raise ValueError("the land rules are judged across both launches (AT and AU): one is missing")
    if land:
        if len({(x["design_sha256"], x["inputs_sha256"]) for x in land}) != 1:
            raise ValueError("AT and AU of different designs or inputs")
        for rule in land[0]["rules"]:
            v = [x["rules"][rule]["verdict"] for x in land]
            verdicts[rule] = ("confirmed" if v == ["confirmed"] * 2 else
                              "refuted" if "refuted" in v and "confirmed" not in v else "inconclusive")
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF8",
        question="Confirmation batch 8: the land readings of EX1's tour (stored heights, the quads' split, the cell at "
                 "an exterior border) at new points in two launches on Windows, and CF7's two observed container "
                 "readings (a template drawn per placed copy, a fixed-only base's sums) at new bases.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf8.py", decision_rules="docs/cf8-preregistration.md",
                     design="tools/cf8_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): parts AT and AU, the player's position, "
                              "health and Ask cell after console positions; part B, InventoryPlaced on copies of "
                              "each base",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; the land rules across the two launches; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). The three "
              "runs were made on the iMac by the Sol (the Codex agent there) through the session kit; a recount on "
              "the Mac from copies of the logs (byte-identical to the bench's) gave the bench's analysis files. "
              "Records and points appear by role only. The text below was added after the run: reported, not "
              "judged. " + CF8_NOTES))


CF9_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf9.json")
CF9_NOTES = (
    "After the run (reported, not judged). Part X: of the 38 aliases whose quest was running, 37 held the predicted "
    "reference and one was empty; it is the only one of the 40 that is both a reference collection alias and carries "
    "a voice-type filter (two others are collections and two others carry the filter; all four held their "
    "reference), and it is optional. The records do not say why it is empty; under the protocol fixed before the "
    "run one disagreeing alias leaves the rule open (two refute it). Two quests were not running.")


def build_cf9(runs, platform, harness_commit, date):
    """CF9: confirmation batch 9, parts O and X (docs/cf9.md), each one run judged by itself against
    docs/cf9-preregistration.md by the analysis pinned there. A part whose run failed is not judged and stays out.
    Records appear by role only."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf9":
            raise ValueError("a CF9 summary takes CF9 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf9.json").is_file():
            raise ValueError("a failed CF9 run is not judged (docs/cf9-preregistration.md)")
        a = json.loads((run / "analysis-cf9.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF9 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF9_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        parts[a["part"]] = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                                probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                                rules=a["verdicts"], reported=a["reported"])
        for rule, x in a["verdicts"].items():
            verdicts[rule] = x["verdict"]
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF9",
        question="Confirmation batch 9: a child's own initially-disabled flag against its enable chain where the chain "
                 "starts enabled (part O), and three rules EX1's design 3 supported on macOS at new points: aliases "
                 "filled from a location's location-ref row, globals set at run time, children after a console "
                 "toggle of their parent (part X), on Windows.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf9.py", decision_rules="docs/cf9-preregistration.md",
                     design="tools/cf9_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): RefInfo, AliasRef, SetGlobal and "
                              "GlobalValue, and the player and health at part O's places",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; each part judged by itself; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). The two "
              "runs were made on the iMac by the Sol (the Codex agent there) through the session kit; a recount on "
              "the Mac from copies of the logs (byte-identical to the bench's) gave the bench's analysis files. "
              "Records appear by role only. The text below was added after the run: reported, not judged. "
              + CF9_NOTES))


CF10_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf10.json")
CF10_NOTES = (
    "After the run (reported, not judged). Part A: the eight actors share one level (6), every attribute listed at 0 "
    "and read at a base of 4, health listed 140 and read at a base of 190, action points listed 50 and read at a base "
    "of 150. So the health reading compared one group of eight and says nothing on how health changes with level or "
    "endurance, and the action points reading saw one agility value, so it does not tell the term of 10 per agility "
    "point from a constant. Five attribute reads had a current value above their base (6 at four actors and 5 at one "
    "for two of the seven attributes); the rule concerns the base value. Part B: all 64 level reads were 1, the "
    "level of the list's first entry only, and no actor read another entry in any load; at the player's level 1 the "
    "reading confirms the premise (a level that is one entry's) but does not tell a seeded pick from a fixed first "
    "entry. 48 of the 64 chance trials held a leaf (0.75; the band is 0.75 plus or minus 0.139). Every load reached "
    "the listed place.")


def build_cf10(runs, platform, harness_commit, date):
    """CF10: confirmation batch 10 (docs/cf10.md): part A in one run, judged by itself; part B in one run per launch,
    its rules judged across the launches by the pinned analysis's `across` (docs/cf10-preregistration.md). A failed
    run is not judged and stays out. Records appear by role only."""
    import analyze_cf10
    parts, evidence, plugin, game, verdicts, loads = {}, {}, None, {}, {}, []
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf10":
            raise ValueError("a CF10 summary takes CF10 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf10.json").is_file():
            raise ValueError("a failed CF10 run is not judged (docs/cf10-preregistration.md)")
        a = json.loads((run / "analysis-cf10.json").read_text())
        e = plan["experiment"]
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        p = a.get("probe_log") or {}
        common = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                      preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                      probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                      probe_calls=p.get("calls"), probe_answered=p.get("answered"))
        if a["part"] == "A":
            if "A" in parts:
                raise ValueError("two runs of CF10's part A")
            evidence["part_A"] = {n: digest(run / n) for n in CF10_EVIDENCE if (run / n).is_file()}
            parts["A"] = dict(common, rules=a["verdicts"], reported=a["reported"])
            for rule, x in a["verdicts"].items():
                verdicts[rule] = x["verdict"]
        else:
            k = len(loads) + 1
            evidence[f"part_B/load_{k}"] = {n: digest(run / n) for n in CF10_EVIDENCE if (run / n).is_file()}
            loads.append((common, a))
    if loads:
        if len({(c["design_sha256"], c["inputs_sha256"]) for c, _ in loads}) != 1:
            raise ValueError("CF10 part B loads of different designs or inputs")
        across = analyze_cf10.across([a for _, a in loads])
        c0 = loads[0][0]
        parts["B"] = dict({k: v for k, v in c0.items() if k not in ("sequence_sha256", "probe_calls", "probe_answered")},
                          launches=len(loads), probe_calls=[c["probe_calls"] for c, _ in loads],
                          probe_answered=[c["probe_answered"] for c, _ in loads],
                          loads=[dict(a["load"], player_health=a["reported"]["player_health"]) for _, a in loads],
                          rules=across["verdicts"])
        for rule, x in across["verdicts"].items():
            verdicts[rule] = x["verdict"]
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF10",
        question="Confirmation batch 10: EX1's readings that macOS and Linux supported alike, at points no earlier "
                 "input named, on Windows: placed actors read loaded after a move (attributes, level, action points, "
                 "health, default outfit worn; part A) and one place's leveled actors over several launches (an "
                 "entry's level and the outfit lists' chance of nothing; part B).",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf10.py", decision_rules="docs/cf10-preregistration.md",
                     design="tools/cf10_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): RefInfo, Level, Values, Holds, Ask and "
                              "Inventory",
                    start="a level-1 save, each run a fresh game process, never saved; part B one load per launch"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; part A judged by itself, part B across its launches; a failed run is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). The runs "
              "were made on the iMac by the Sol (the Codex agent there) through the session kit (sessions confirm-13 "
              "and confirm-13b); a recount on the Mac from copies of the logs (byte-identical to the bench's) gave "
              "the bench's analysis files. Records appear by role only. The text below was added after the run: "
              "reported, not judged. " + CF10_NOTES))


CF12_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf12.json")


def build_cf12(runs, platform, harness_commit, date):
    """CF12: confirmation batch 12, one part in one launch (docs/cf12.md), judged against docs/cf12-preregistration.md
    by the analysis pinned there. A failed run is not judged. Records appear by role only."""
    if len(runs) != 1:
        raise ValueError("a CF12 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf12":
        raise ValueError("a CF12 summary takes CF12 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf12.json").is_file():
        raise ValueError("a failed CF12 run is not judged (docs/cf12-preregistration.md)")
    a = json.loads((run / "analysis-cf12.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), rules=a.get("verdicts", {}),
                reported=a.get("reported"))
    verdicts = {rule: x["verdict"] for rule, x in a.get("verdicts", {}).items()}
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF12",
        question="Confirmation batch 12: condition functions (actor value, cell, sex, faction, reference base, global, "
                 "location, keyword) read by the console into the scratch global at subjects no earlier input named, "
                 "and the records a reference answers from (keywords, base object), on Windows.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf12.py", decision_rules="docs/cf12-preregistration.md",
                     design="tools/cf12_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=[a["part"]],
                    read_outs="the probe's user log (papyrus/osp_probe.psc): GlobalValue of the scratch global after "
                              "the console's set (C1's route), and Ask, RefInfo, GlobalValue and Values",
                    start="a level-1 save, one fresh game process, never saved"),
        models={a["part"]: part}, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; a failed run is not judged",
        evidence_sha256={f"part_{a['part']}/{n}": digest(run / n) for n in CF12_EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only."))


CF13_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf13.json")


def build_cf13(runs, platform, harness_commit, date):
    """CF13: confirmation batch 13, parts V and E (docs/cf13.md), each one run judged by itself against
    docs/cf13-preregistration.md by the analysis pinned there. A part whose run failed is not judged and stays out.
    Records appear by role only."""
    parts, evidence, plugin, game, verdicts = {}, {}, None, {}, {}
    for run in runs:
        plan = json.loads((run / "plan.json").read_text())
        if plan["name"] != "cf13":
            raise ValueError("a CF13 summary takes CF13 runs only")
        res = json.loads((run / "result.json").read_text())
        if res.get("success") is not True or not (run / "analysis-cf13.json").is_file():
            raise ValueError("a failed CF13 run is not judged (docs/cf13-preregistration.md)")
        a = json.loads((run / "analysis-cf13.json").read_text())
        e = plan["experiment"]
        if a["part"] in parts:
            raise ValueError("two runs of the same CF13 part")
        if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
            raise ValueError("the analysis and the plan name different pre-registrations")
        ready = json.loads((run / "ready.json").read_text())
        g, f = ready.get("game", {}), ready.get("f4se", {})
        game = dict(version=g.get("runtime_version") or g.get("version"),
                    f4se_version=f.get("version") if isinstance(f, dict) else None)
        plugin = plan["plugin_installed_sha256"]
        evidence["part_" + a["part"]] = {n: digest(run / n) for n in CF13_EVIDENCE if (run / n).is_file()}
        p = a.get("probe_log") or {}
        parts[a["part"]] = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                                probe_calls=p.get("calls"), probe_answered=p.get("answered"),
                                rules={k: dict(verdict=x["verdict"], judged=x.get("judged"), disagree=x.get("disagree"))
                                       for k, x in a["verdicts"].items()})
        for rule, x in a["verdicts"].items():
            verdicts[rule] = x["verdict"]
    return _cf4_words(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF13",
        question="Confirmation batch 13: AV1's, E1's and EF1's routes at new bases, items, spells, values and levels: "
                 "unlisted actor values' defaults, relative levels, the script natives' store, derived values above "
                 "level 50 and attribute 10 and the console's set values (part V); an instant entry's layer, an "
                 "ability, two items of one magic effect, effects on another actor and addiction odds (part E), on "
                 "Windows.",
        game=game, platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf13.py", decision_rules="docs/cf13-preregistration.md",
                     design="tools/cf13_design.py"),
        plugin_dll_sha256=plugin,
        method=dict(parts=sorted(parts),
                    read_outs="the probe's user log (papyrus/osp_probe.psc): Level, Values, Change, RewardXP and "
                              "Placed (part V); EfTrack, EfDose and Adopt with the hit counter (part E)",
                    start="a level-1 save, each part a fresh game process, never saved"),
        models=parts, verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; each part judged by itself; a part whose run failed is absent",
        evidence_sha256={f"{part}/{n}": h for part, files in evidence.items() for n, h in files.items()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only. Five perk rules of the batch were not run (docs/cf13-preregistration.md)."
              + "".join(f" Part {x} is absent: no run of it that ended well (a failed run is not judged)."
                        for x in ("V", "E") if x not in parts)))



CF14_EVIDENCE = ("plan.json", "result.json", "ready.json", "harness.jsonl", "probe.log", "analysis-cf14.json")


def build_cf14(runs, platform, harness_commit, date):
    """CF14: confirmation batch 14, one part (docs/cf14.md), one run judged against docs/cf14-preregistration.md by
    the analysis pinned there. A failed run is not judged. Records appear by role, actors by slot."""
    if len(runs) != 1:
        raise ValueError("a CF14 summary takes its one run")
    run = runs[0]
    plan = json.loads((run / "plan.json").read_text())
    if plan["name"] != "cf14":
        raise ValueError("a CF14 summary takes CF14 runs only")
    res = json.loads((run / "result.json").read_text())
    if res.get("success") is not True or not (run / "analysis-cf14.json").is_file():
        raise ValueError("a failed CF14 run is not judged (docs/cf14-preregistration.md, What any outcome does)")
    a = json.loads((run / "analysis-cf14.json").read_text())
    e = plan["experiment"]
    if e.get("preregistration_sha256") != a.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    ready = json.loads((run / "ready.json").read_text())
    g, f = ready.get("game", {}), ready.get("f4se", {})
    p = a.get("probe_log") or {}
    verdicts = {rule: x["verdict"] for rule, x in a["verdicts"].items()}
    part = dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                preregistration_sha256=e["preregistration_sha256"], inputs_sha256=e["inputs_sha256"],
                probe_sha256=e["probe"]["pex_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                probe_calls=p.get("calls"), probe_answered=p.get("answered"), events=p.get("events"),
                rules=a["verdicts"], player_died=(a.get("reported") or {}).get("player_died"))
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF14",
        question="Confirmation batch 14: the damage model's pending rules (the formula outside DM1, the reduction's "
                 "bounds at another damage, health taken as damage, the hit event of a computed hit, death by a hit, "
                 "armour on an actor other than the player), the perk sites outside PK1, the dead state and the two "
                 "timeline switches for dead actors (version 3: the bodies' place, and effects on an actor other "
                 "than the player), read on Windows at new points.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf14.py", decision_rules="docs/cf14-preregistration.md",
                     design="tools/cf14_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(parts=["A"],
                    read_outs="the probe's user log (papyrus/osp_probe.psc) and the hit counter's events "
                              "(papyrus/osp_hits.psc): Watch, FireAt, Status, KillSlot, Setv, Gear, Fight, Ask",
                    start="a level-1 save, one fresh game process, never saved"),
        models=dict(A=part), verdicts=verdicts, negative_controls_pass=None,
        accepted_measurement=bool(verdicts),
        status="see verdicts; the run judged by itself",
        evidence_sha256={n: digest(run / n) for n in CF14_EVIDENCE if (run / n).is_file()},
        notes="Evidence files stay private with the person who measured (they hold record identifiers). Records "
              "appear by role only, actors by slot."))

def _cf3_after(analysis):
    """CF3, reported after the run (never judged): fits of the measured part that the pre-registration did not fix,
    read from the analysis's own samples, so that what the drop and the jump support can be stated plainly."""
    import cf3_design
    out = {}
    drop = analysis["measured"]["drop"]
    used = [s for s in drop["samples"] if s.get("used") and not s.get("set_aside")]
    if len(used) >= 4:
        coef, inverse = cf3_design.least_squares([[1.0, s["tau_s"], s["tau_s"] ** 2] for s in used],
                                                 [s["fall"] for s in used])
        res = [s["fall"] - (coef[0] + coef[1] * s["tau_s"] + coef[2] * s["tau_s"] ** 2) for s in used]
        s2 = sum(e * e for e in res) / (len(used) - 3)
        out["drop_with_a_starting_velocity"] = dict(
            model="fall = a + b tau + (g/2) tau^2 over the kept samples (no start from rest assumed)",
            gravity=2 * coef[2], gravity_se=2 * math.sqrt(s2 * inverse[2][2]), samples=len(used))
    fit = drop.get("fit") or {}
    if fit.get("gravity_se"):
        out["drop_candidates_in_standard_errors"] = {
            name: (fit["gravity"] - c) / fit["gravity_se"] for name, c in drop["candidates"].items()}
    jump = analysis["measured"]["jump"]
    free = jump.get("free_fit") or {}
    if free:
        out["jump_free_fit_against_m1_rms_rule"] = dict(
            rms_residual=free["rms_residual"], m1_rule=5.0, passes=free["rms_residual"] <= 5.0,
            largest_residual=free["max_abs_residual"])
    heights = [s["height"] for s in jump["samples"] if s.get("used")]
    if heights:
        out["jump_highest_sample"] = max(heights)
    sneak = (analysis["camera"]["dumps"].get("sneak_rest") or {}).get("offset")
    if sneak:
        out["sneak_rest_camera_height"] = sneak[2]
    return out


CF3_KEYS = ("forward", "back", "left", "right")


def build_cf3(run, plan, result, analysis, ready, platform, harness_commit, date):
    """CF3: confirmation batch 3, one run (docs/cf3.md), judged against docs/cf3-preregistration.md. Only the
    analysis's numbers and verdicts, the camera's heights and words, and the measured part's fits; no position of
    the player in the world (the place is the save's)."""
    if result.get("success") is not True:
        raise ValueError("a failed CF3 run is published only with its stop named; this builder takes a run that ended well")
    e = plan["experiment"]
    if e.get("preregistration_sha256") != analysis.get("preregistration_sha256"):
        raise ValueError("the analysis and the plan name different pre-registrations")
    g, f = ready.get("game", {}), ready.get("f4se", {})
    speeds = {}
    for gait in ("walk", "run"):
        sp = analysis["speeds"][gait]
        speeds[gait] = dict(
            rule=sp["rule"], predicted=sp["predicted"], verdict=sp["verdict"],
            judged_key_sets=sp["judged_directions"], needed=e["design"]["min_directions"],
            pooled_speed=sp["pooled_speed"], pooled_relative_error=sp["pooled_relative_error"],
            tolerance_per_key_set=sp["tolerance_per_keys"], tolerance_pooled=sp["tolerance_pooled"],
            per_key_set={k: dict(accepted_segments=d["accepted_segments"], planned_segments=d["planned_segments"],
                                 hold_times=d["hold_times"], speed=d.get("speed"), speed_se=d.get("speed_se"),
                                 intercept=d.get("intercept"), max_abs_residual=d.get("max_abs_residual"),
                                 relative_error=d.get("relative_error"),
                                 bearing_minus_heading_deg=d.get("bearing_minus_heading_deg"))
                         for k, d in sp["directions"].items()})
    cam = analysis["camera"]
    dumps = {n: dict(height=(d.get("offset") or [None] * 3)[2], horizontal_offset=d.get("horizontal_offset"),
                     near=d.get("frustum_near"), far=d.get("frustum_far"), world_fov=d.get("world_fov"),
                     first_person_fov=d.get("first_person_fov"), judged=d.get("judged"))
             for n, d in cam["dumps"].items()}
    m = analysis["measured"]
    drop = m["drop"]
    jump = m["jump"]
    measured = dict(
        drop=dict(samples=len(drop["samples"]), kept=drop.get("kept"), set_aside=drop.get("set_aside"),
                  identified=drop.get("identified"), first_fit=drop.get("first_fit"), fit=drop.get("fit"),
                  candidates=drop["candidates"], within_two_standard_errors=drop.get("fits"),
                  nearest=drop.get("nearest"),
                  per_sample=[dict(requested_s=s["requested_s"], tau_s=s.get("tau_s"), fall=s.get("fall"),
                                   used=s.get("used"), set_aside=s.get("set_aside", False))
                              for s in drop["samples"]]),
        jump=dict(airborne=jump.get("airborne"), free_fit=jump.get("free_fit"),
                  with_drop_gravity=jump.get("with_drop_gravity"),
                  consistent_with_drop=jump.get("consistent_with_drop"),
                  identified_by_count=jump.get("identified"), apex_candidates=jump.get("apex_candidates"),
                  apex_within_five_percent=jump.get("apex_fits"),
                  per_sample=[dict(requested_delay_s=s["requested_delay_s"], tau_s=s.get("tau_s"),
                                   height=s.get("height"), used=s.get("used")) for s in jump["samples"]]),
        start_of_hold={gait: [dict(requested_s=r["requested_s"], held_s=r.get("held_s"), distance=r.get("distance"),
                                   residual_from_forward_line=r.get("residual_from_forward_line"))
                              for r in m[gait + "_short"]["segments"]] for gait in ("run", "walk")},
        diagonal={gait: {k: m[gait + "_diagonal"].get(k) for k in ("speed", "speed_se", "intercept",
                                                                     "ratio_to_gait_speed", "fits", "nearest")}
                  for gait in ("run", "walk")},
        sneak={gait: {k: m["sneak_" + gait].get(k) for k in ("speed", "speed_se", "intercept", "fits", "nearest")}
               for gait in ("run", "walk")})
    names = ["plan.json", "result.json", "ready.json", "harness.jsonl", "analysis-cf3.json"] + sorted(
        p.name for p in run.iterdir() if p.name.endswith((".nodes.json", ".scene.json")))
    return _short(dict(
        result_format=FORMAT, kind="harness_experiment", experiment="CF3",
        question="Confirmation batch 3: the player's walk and run ground speeds in four key directions and the "
                 "first-person camera's height and frustum at rest, predicted from M1 and the player's default "
                 "movement-type record before the run at new points; the drop from rest, the standing jump, the "
                 "start of a hold, a diagonal and sneaking measured with their analysis fixed first.",
        game=dict(version=g.get("runtime_version") or g.get("version"),
                  f4se_version=f.get("version") if isinstance(f, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit, tool="tools/run_experiment.py",
                     analysis="tools/analyze_cf3.py", decision_rules="docs/cf3-preregistration.md",
                     design="tools/cf3_design.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(design_sha256=e["design_sha256"], design_version=e["design_version"],
                    preregistration_sha256=e["preregistration_sha256"], sequence_sha256=plan.get("sequence_sha256"),
                    positions="the player's third-person root in node dumps taken with the console open",
                    times="the harness's monotonic clock: a hold from the last key down to the first key up; a drop "
                          "from the closing console key down to the opening one; a jump from the jump key down to "
                          "the console key down",
                    start="a level-1 save, one game process, never saved",
                    caps_lock="off before the run and after it (four taps)"),
        models=dict(speeds=speeds, eye=cam["eye"], frustum=cam["frustum"], camera_dumps=dumps, measured=measured,
                    reported_after_the_run=_cf3_after(analysis)),
        verdicts=analysis["verdicts"], negative_controls_pass=None,
        accepted_measurement=True,
        status="walk, run, eye height and frustum confirmed; the measured part is observed only",
        evidence_sha256={n: digest(run / n) for n in names},
        notes="Evidence files stay private with the person who measured (they hold positions in the save's place). "
              "The run was made on the iMac by the Sol (the Codex agent there). models.reported_after_the_run was "
              "added after the run: reported, not judged."))


def build_tp(run, plan, result, analysis, ready, platform, harness_commit, date):
    """TP0 to TP4 (docs/tp.md): the test profile's room check and, for TP1 to TP4, each group's verdict (at
    best `observed`; TP3 and TP4 also each rule's outcome); TPW (the walk gym's rest points), TPC (the diagnostic rooms' outcomes) and TPB (the bisection's
    rows) as readings. The test plugin
    by its hashes and its writer's commit only."""
    test = plan["test_profile"]
    part = plan["experiment"]["part"]
    game, f4se = ready.get("game", {}), ready.get("f4se", {})
    room = analysis["cell"]
    models = dict(room_check=dict(passed=room["passed"], complete=room["complete"], mismatches=len(room["mismatches"]),
                                  plugin_index=room["plugin_index"], plugin_last=room["plugin_last"],
                                  forms=room["forms"], stand_z=room["stand_z"]))
    if room.get("stand"):
        models["room_check"]["stand"] = [[_tp_number(v) for v in xyz] for xyz in room["stand"]]
    if room.get("traces"):
        # Revision 4's settle traces at the entry point: the height at once and after 0.25 to 4 s, then x and y.
        models["room_check"]["traces"] = [dict(heights=[_tp_number(v) for v in t[2:10]],
                                               end_xy=[_tp_number(v) for v in t[10:12]]) for t in room["traces"]]
    if part == "W":
        models.update(_tp_walk(analysis["walk"]))
    elif part == "C":
        models.update(_tp_rooms(analysis["cellcheck"]))
    elif part in ("B", "S"):
        models.update(_tp_bisection(analysis["bisection"]))
    elif part == "0":
        models["activations"] = {role: dict(result=a["result"], events=len(a["events"]))
                                 for role, a in analysis["activations"].items()}
    else:
        for name, g in analysis["groups"].items():
            row = dict(verdict=g.get("verdict"), reading=g.get("reading"), rounds=g.get("rounds"), valid=g.get("valid"))
            for key in ("by_code", "functions", "order", "instance", "stageset", "remote", "drives",
                        "forced", "alias_value", "alias_event", "objectives", "stop", "conditions", "disabled",
                        "held", "ran", "load", "cellattach", "trigger", "alias", "start", "shutdown", "required",
                        "load_3d", "moves", "items", "fragments"):
                if key in g:
                    row[key] = _tp_plain(g[key])
            verdicts = [row["verdict"]] if row["verdict"] is not None else []
            verdicts += [v.get("verdict") for k, v in g.items() if isinstance(v, dict) and "verdict" in v]
            verdicts += [v.get("verdict") for v in (g.get("functions") or {}).values() if isinstance(v, dict)]
            if not verdicts or any(v not in ("observed", "inconclusive", "void") for v in verdicts):
                raise ValueError("a test-profile verdict is at best observed")
            models[name] = row
        if part in ("3", "4"):
            # TP3 and TP4 (docs/tp3-preregistration.md, docs/tp4-preregistration.md): each registry rule's reading
            # against the engine's.
            rules = {}
            for rule, r in analysis["rules"].items():
                if r["verdict"] not in ("observed", "inconclusive", "void"):
                    raise ValueError("a test-profile verdict is at best observed")
                rules[rule] = {k: r[k] for k in ("groups", "group", "parts", "engine", "named", "seen_before",
                                                 "readings", "verdict", "outcome", "reading", "why") if k in r}
            models["rules"] = rules
    evidence = ["plan.json", "result.json", "ready.json", "analysis-tp.json", "probe.log", "papyrus.log"]
    return dict(
        result_format=FORMAT, kind="harness_experiment", experiment="TP" + part, profile="test",
        test_plugins=[dict(sha256=t["sha256"], case_sha256=t["case_sha256"], writer_commit=t["writer_commit"])
                      for t in test["plugins"]],
        question="Where the player comes to rest when placed over our walk gym's steps, ramps, slabs, dips, curb, wall, "
                 "door line and boxes (no movement key), against our walk model." if part == "W" else
                 "Why the player does not rest in our rooms: four rooms of one test plugin, the same floor and entry "
                 "point, varying one record field each, read in report mode." if part == "C" else
                 "Which change from our walk gym to our failing room stops the player resting: six single-room test "
                 "plugins loaded together, the walk gym first and last as the control, one change per row." if part == "B" else
                 "Which of our walk gym's references that are neither floor nor entry let its floor hold the player: "
                 "seven single-room test plugins, each the failing floor plus one group, and the walk gym as the "
                 "control." if part == "S" else
                 "The test profile's room check on our quest lab test plugin" + (
            " and whether its activator, which has no model, can be activated." if part == "0" else
            ", then a first observation of a reference's own script entry, the alias quest's forced references, "
            "properties and alias event, objectives, condition functions 56, 72 and 47 with their run-on subjects, "
            "and tp-1's log entry reading at new stages." if part == "2" else
            ", then the pre-registered run of every group on its version 4 (G1 to G14 in one launch), each rule's "
            "engine reading against the reading earlier test-profile runs observed." if part == "3" else
            ", then the pre-registered run on its version 5 (G15 to G19 in one launch): the alias search, condition "
            "flags, reference and alias event handlers, quest stop and start, and the stage set event's item, each "
            "rule's engine reading against the readings named beside it." if part == "4" else
            ", then a first observation of stage log entry selection, operator codes, OR groups, a comparison with a "
            "global, two condition functions, the repeat flag, the startup stage and fragment order and instance."),
        game=dict(version=game.get("runtime_version") or game.get("version"),
                  f4se_version=f4se.get("version") if isinstance(f4se, dict) else None),
        platform=platform, date_utc=date,
        harness=dict(repository="osp-f4se-measure", commit=harness_commit,
                     tool="tools/run_experiment.py", analysis="tools/analyze_tp.py"),
        plugin_dll_sha256=plan["plugin_installed_sha256"],
        method=dict(design_version=plan["experiment"]["design_version"], design_sha256=plan["experiment"]["design_sha256"],
                    protocol_sha256=plan["experiment"]["protocol_sha256"], reads=len(plan["experiment"]["reads"]),
                    outcome_ceiling="observed (test profile; each rule still needs a point in the game as installed)"),
        models=models,
        accepted_measurement=bool(result.get("success")) and room["passed"],
        evidence_sha256={name: digest(run / name) for name in evidence if (run / name).is_file()},
        notes="Test profile: our own test plugin was loaded. Evidence files stay private with the person who measured.")


def _tp_number(value):
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


def _tp_walk(w):
    """The walk gym's readings: counts, the rest point of each placement by our own label, the model's agreement, the
    ramps, the wall's radius bracket, the door, the boxes and toggles, and the repeats."""
    rest = {d["label"] + ("_repeat" if d.get("repeat") else ""): [_tp_number(v) for v in (d["read"] or {}).get("rest") or []]
            for d in w["drops"]}
    return dict(
        counts=w["counts"], rest_points=rest,
        model=dict(compared=w["model"]["compared"], agree=w["model"]["agree"], differ=w["model"]["differ"]),
        ramps=dict(by_angle=w["ramps"]["by_angle"], steepest_holding=w["ramps"]["steepest_holding"],
                   gentlest_sliding=w["ramps"]["gentlest_sliding"]),
        wall=dict(classes=w["wall"]["classes"], radius_above=w["wall"]["radius_above"],
                  radius_at_most=w["wall"]["radius_at_most"], consistent=w["wall"]["consistent"],
                  pushed_to=w["wall"]["pushed_to"]),
        door=dict(classes=w["door"]["classes"], reading=w["door"]["reading"]),
        boxes={k: v["collision"] for k, v in w["boxes"].items()},
        toggles=[dict(enable=t["enable"], before_after=t["line"][1:3], read_after=t["ref_disabled"]) for t in w["toggles"]],
        repeats=w["repeats"])


def _tp_rooms(c):
    """The diagnostic rooms: per room its visits' outcome and lowest height, the floor's 3D and the interior and
    attached reads; then the decision (version 1: the water height; version 2: which single difference)."""
    rooms = {}
    for role, v in c["cells"].items():
        rooms["room_" + role[-1]] = dict(outcome=v["outcome"], visits=v["visits"], swims=v.get("swims"),
                                         visit_outcomes=[x["outcome"] for x in c["visits"] if x["cell"] == role],
                                         min_z=[_tp_number(z) for z in v["min_z"]], floors_3d_all=v["floors_3d_all"],
                                         interior=v["inside"], attached=v["attached"])
    out = dict(rooms=rooms, scripts_void=len(c.get("scripts_logged", [])))
    if c.get("version") == 2:
        out["cause"] = {k: v for k, v in c["cause"].items() if k in ("verdict", "reading", "failing")}
        out["cause"]["failing"] = ["room_" + r[-1] for r in out["cause"].get("failing", [])]
        out["cause"]["prediction"] = c.get("prediction")
    else:
        out["water_height"] = {k: v for k, v in c["water_height"].items() if k in ("verdict", "reading")}
    return out


def _tp_bisection(b):
    """The bisection's rows (docs/tp11-protocol.md): each row's outcome and lowest and highest height, the decision,
    and the run's own variables (the probe's SHA-256, the count of loose test scripts and of test plugins)."""
    rows = {k: dict(outcome=v["outcome"], min_z=_tp_number(v["min_z"]), max_z=_tp_number(v["max_z"]))
            for k, v in b["rows"].items()}
    cause = {k: v for k, v in b["cause"].items() if k in ("verdict", "reading", "row", "holding", "prediction_check",
                                                          "disabled_counts", "minimal_floor")}
    cause["prediction"] = b.get("prediction")
    run = {k: b["run"][k] for k in ("probe_pex_sha256", "loose_scripts", "plugins")}
    return dict(rows=rows, cause=cause, run=run)


def _tp_plain(value):
    """Verdicts and readings only (the free-text reasons stay in the private analysis)."""
    if isinstance(value, dict):
        return {k: _tp_plain(v) for k, v in value.items() if k not in ("why", "values", "items")}
    if isinstance(value, list):
        return [_tp_plain(v) for v in value]
    return value


FORBIDDEN = (
    (re.compile(r"[A-Za-z]:\\\\|[A-Za-z]:/|/Users/|/home/|\\\\Users\\\\", re.I), "local path"),
    (re.compile(r"\b[0-9A-Fa-f]{8}\b"), "possible form id"),
    (re.compile(r"\.(fos|esm|esp|esl|ba2|bsa|png|jpe?g|dds|nif)\b", re.I), "game, save or image file name"),
    (re.compile(r"\bcoc\b|editor_id|form_id|\bcells?\b", re.I), "cell or record identifier"),
)


def check(data):
    """Refuse a summary that carries anything other than numbers, method and hashes."""
    errors = []
    text = json.dumps(data)
    for key in ("result_format", "kind", "experiment", "game", "platform", "harness", "models",
                "accepted_measurement", "evidence_sha256"):
        if key not in data:
            errors.append("missing " + key)
    hashes = data.get("evidence_sha256", {})
    scrubbed = text
    for name, value in hashes.items():
        if not re.fullmatch(r"[0-9a-f]{64}", value):
            errors.append("evidence hash is not SHA-256: " + name)
        scrubbed = scrubbed.replace(value, "")
    scrubbed = scrubbed.replace(data.get("plugin_dll_sha256") or "", "")
    scrubbed = scrubbed.replace((data.get("harness") or {}).get("commit") or "", "")
    if data.get("profile") == "test" or "test_plugins" in data:
        # The test profile: says so, carries the test plugin's hashes, and nothing in it is better than observed.
        if data.get("profile") != "test" or not data.get("test_plugins"):
            errors.append("a test-profile summary carries profile test and its test plugins")
        if "test profile" not in str(data.get("platform", "")).casefold():
            errors.append("a test-profile summary's platform says test profile")
        for t in data.get("test_plugins") or []:
            for key in ("sha256", "case_sha256"):
                if not re.fullmatch(r"[0-9a-f]{64}", str(t.get(key, ""))):
                    errors.append("a test plugin's " + key + " is not SHA-256")
                scrubbed = scrubbed.replace(str(t.get(key, "")), "")
            if not re.fullmatch(r"[0-9a-f]{7,40}", str(t.get("writer_commit", ""))):
                errors.append("a test plugin's writer commit is not a commit")
        if re.search(r'"verdict": "(?:confirmed|refuted|measured)"', text):
            errors.append("a test-profile summary is at best observed")
        if (data.get("method") or {}).get("protocol_sha256"):
            scrubbed = scrubbed.replace(data["method"]["protocol_sha256"], "")
        if (data.get("method") or {}).get("design_sha256"):
            scrubbed = scrubbed.replace(data["method"]["design_sha256"], "")
    for pattern, what in FORBIDDEN:
        for match in pattern.finditer(scrubbed):
            errors.append(what + ": " + match.group(0))
    return errors


# Experiments other than the confirmation batches whose summary builds from several runs (--also), one per part.
MULTI_PART = ("it1", "c1", "al1", "dm1", "am1", "ef1", "pk1")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("build")
    make.add_argument("run", type=Path)
    make.add_argument("--platform", required=True)
    make.add_argument("--harness-commit", required=True)
    make.add_argument("--date", required=True)
    make.add_argument("--out", type=Path, required=True)
    several = [b.label for b in batch_registry.batches().values() if b.also]
    single = [b.label for b in batch_registry.batches().values() if not b.also]
    make.add_argument("--also", type=Path, action="append",
                      help="AV1: the other part's run; " + batch_registry.words([n.upper() for n in MULTI_PART] + several)
                      + ": each other part's run" + (" (" + batch_registry.words(single) + ": one run)" if single else ""))
    make.add_argument("--accept-human-input", metavar="REASON",
                      help="build although a run is flagged human_input_suspected; the reason goes into the summary")
    verify = sub.add_parser("check")
    verify.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build":
        also = args.also
        name = json.loads((args.run / "plan.json").read_text())["name"]
        batch = batch_registry.batches().get(name)
        if also and name not in MULTI_PART and not (batch is not None and batch.also):
            if len(also) > 1:
                raise SystemExit("--also once for AV1")
            also = also[0]
        if proton_run(json.loads((args.run / "plan.json").read_text())) and "-linux-proton-" not in args.out.name:
            raise SystemExit("a run made on Linux under Proton goes to a file named EXPERIMENT-linux-proton-DATE.json")
        if wine_mac_run(json.loads((args.run / "plan.json").read_text())) and "-macos-wine-" not in args.out.name:
            raise SystemExit("a run made on macOS under Wine goes to a file named EXPERIMENT-macos-wine-DATE.json")
        tested = test_profile_run(json.loads((args.run / "plan.json").read_text()), args.run)
        if tested != ("-test-profile-" in args.out.name):
            raise SystemExit("a test-profile run goes to a file named EXPERIMENT-test-profile-DATE.json, and only it")
        try:
            data = build(args.run, args.platform, args.harness_commit, args.date, also, args.accept_human_input)
        except ValueError as error:
            if "human_input_suspected" in str(error):
                raise SystemExit(str(error))
            raise
        errors = check(data)
        if errors:
            print("\n".join(errors), file=sys.stderr)
            return 1
        args.out.write_text(json.dumps(data, indent=2) + "\n")
        print(args.out)
        return 0
    status = 0
    for path in args.files:
        errors = check(json.loads(path.read_text()))
        for error in errors:
            print(f"{path}: {error}", file=sys.stderr)
        status |= bool(errors)
    return status


if __name__ == "__main__":
    raise SystemExit(main())
