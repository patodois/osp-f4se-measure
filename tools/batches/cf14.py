# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14's declaration (docs/batches.md). Confirmation batch 14 (docs/cf14.md): ten pending rules of the damage
model, its perk sites, the dead state and the timeline's dead actors, read with DM1's and PK1's routes (the probe and
the hit counter) at new points, predicted before this run in docs/cf14-preregistration.md, whose SHA-256 and the
private input's (build/experiments/cf14.json) are pinned in cf14_design.py and checked by the harness before
anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf14(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf14",
    design="cf14_design",
    parts=("A",),
    part_help=("CF14: one part (damage and combat: hits on the player and on actors, the player's shots with perks "
               "and armour, deaths and the dead read later); docs/cf14.md"),
    hits_parts=("A",),
    also=False,
    build_result=build_result,
    measures=("Confirmation batch 14: the damage model's pending rules (the formula outside DM1, the reduction's "
              "bounds, health taken as damage, the hit event of a computed hit, death by a hit, armour on an actor), "
              "the perk sites outside PK1, the dead state and the timeline's dead actors, at new points"),
    run_line="python3 tools/run_experiment.py CF14 --part A --probe build/probe/osp_probe.pex  # the hit counter beside it",
)
