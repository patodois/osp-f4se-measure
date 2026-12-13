# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF13's declaration (docs/batches.md). Confirmation batch 13 (docs/cf13.md): AV1's, E1's and EF1's cases at new bases, values and levels (part V: actor values;
part E: effects, the hit counter beside the probe), predicted before this run in
docs/cf13-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf13.json) are pinned in
cf13_design.py and checked by the harness before anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf13(runs, platform, harness_commit, date)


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
