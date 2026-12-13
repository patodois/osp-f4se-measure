# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF13's declaration (docs/batches.md). Confirmation batch 13 (docs/cf13.md): AV1's, E1's and EF1's cases at new bases, values and levels (part V: actor values;
part E: effects, the hit counter beside the probe), predicted before this run in
docs/cf13-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf13.json) are pinned in
cf13_design.py and checked by the harness before anything is launched.
"""


# Part E's second run (2026-12-13, Windows, harness 9c6f523), reviewed after it from its raw log: the other actor
# read health 40 of 40 (value, base and maximum) through its drift track and its three cases, the console's base and
# damage not taken, so its three heals predict no change, as effects doing nothing on it would: the rule is not
# judged. Keyed by the run's probe log, so no other run takes this review.
E2_RUN_PROBE_LOG = "3003ae077535bfaf5cd3531638531df66e336829c46ea91df03331db2dd8b275"
E2_NOT_JUDGED = dict(effect_other_actors_v1=(
    "not judged: the other actor read health 40 of its 40 (value, base and maximum) in the drift track and in all "
    "three cases (the console's base 500 and damage 300 did not take), so every heal predicts no change, as effects "
    "that do nothing on another actor would; the three agreeing cases cannot tell them apart"))
E2_NOTES = dict(effect_addiction_odds_fit_v1=(
    "4 doses at p = 1 not seen (odds 65 in 3 of the 40 cycles, then 80 in one); seen by odds before the dose: 5: 3 "
    "of 40, 20: 12 of 37, 35: 9 of 25, 50: 9 of 16, 65: 4 of 7, 80: 2 of 3, 95: 1 of 1; log-likelihood -175.1 for "
    "the rule and -81.2 for EF1's logistic (centre 33, scale 11) over the same doses. A dose is seen by "
    "HasMagicEffect within 1 s; read with a one-dose lag the rule still meets 4 impossible events (3 at p = 0)"),
    effect_change_modifier_layer_v1=("6 of 6 disagree: the six conditions at 100, 80, 60, 40, 20 and 70 all read "
    "100 after one instant +100 cast, against 200, 180, 160, 140, 120 and 170"))


def build_result(runs, platform, harness_commit, date):
    import harness_result
    out = harness_result.build_cf13(runs, platform, harness_commit, date)
    ev = out.get("evidence_sha256", {}) if isinstance(out, dict) else {}
    if ev.get("part_E/probe.log") == E2_RUN_PROBE_LOG:
        pinned = dict(out["verdicts"])
        for r in E2_NOT_JUDGED:
            out["verdicts"][r] = "not judged"
        out["review_after_run"] = dict(
            what=("part E's second run, reviewed from its raw log: five rules judged as the pinned analysis gave "
                  "them; one not judged, its precondition (an actor below its base) not met; the pinned analysis's "
                  "verdicts are kept here"),
            pinned_verdicts=pinned, not_judged={r: w for r, w in E2_NOT_JUDGED.items()}, numbers=E2_NOTES)
        out["status"] = ("part E's second run: three rules confirmed, two refuted, one not judged (its precondition "
                         "failed)")
    return out


BATCH = dict(
    name="cf13",
    design="cf13_design",
    parts=('V', 'E'),
    part_help=('CF13: part V (actor values: unlisted defaults, relative levels, Change and RewardXP, derived values above level 50 and attribute 10) or E (effects: layers, an ability, two items of one effect, another actor, addiction cycles); docs/cf13.md'),
    hits_parts=('E',),
    build_result=build_result,
    measures=("Confirmation batch 13: AV1's, E1's and EF1's routes at new bases, items, spells, values and levels: unlisted actor values' defaults, relative levels, Change and RewardXP, derived values above level 50 and attribute 10 (part V); an instant entry's layer on the body conditions, an ability, two items of one magic effect, effects on another actor, addiction cycles from the cure (part E)"),
    run_line='python3 tools/run_experiment.py CF13 --part V --probe build/probe/osp_probe.pex  # then E (the hit counter beside the probe)',
)
