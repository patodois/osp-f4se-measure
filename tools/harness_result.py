#!/usr/bin/env python3
# SPDX-License-Identifier: MIT OR Apache-2.0
"""Publishable summary of one harness experiment run (E1 for now).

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
from pathlib import Path
import re
import sys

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


def build(run, platform, harness_commit, date):
    run = Path(run)
    plan = json.loads((run / "plan.json").read_text())
    result = json.loads((run / "result.json").read_text())
    analysis = json.loads((run / ("analysis-" + plan["name"] + ".json")).read_text())
    ready = json.loads((run / "ready.json").read_text())
    if plan["name"] == "e2":
        return build_e2(run, plan, result, analysis, ready, platform, harness_commit, date)
    if plan["name"] != "e1":
        raise ValueError("only E1 and E2 have a publishable summary so far")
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
    for pattern, what in FORBIDDEN:
        for match in pattern.finditer(scrubbed):
            errors.append(what + ": " + match.group(0))
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("build")
    make.add_argument("run", type=Path)
    make.add_argument("--platform", required=True)
    make.add_argument("--harness-commit", required=True)
    make.add_argument("--date", required=True)
    make.add_argument("--out", type=Path, required=True)
    verify = sub.add_parser("check")
    verify.add_argument("files", nargs="+", type=Path)
    args = parser.parse_args(argv)
    if args.command == "build":
        data = build(args.run, args.platform, args.harness_commit, args.date)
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
