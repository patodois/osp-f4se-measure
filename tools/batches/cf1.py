# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF1's declaration (docs/batches.md). Confirmation batch 1 (docs/cf1.md): five rules written after C1's, AV1's and
DM1's data, predicted before this run in docs/cf1-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf1.json) are pinned in cf1_design.py and checked by the harness before anything is launched.
Part B uses osp_hits.pex as DM1 did.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf1(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf1",
    design="cf1_design",
    parts=("A", "B"),
    part_help=("CF1: part A (functions 359, 73 and 560, relative levels) or B (the player's energy shots); "
               "docs/cf1.md"),
    hits_parts=("B",),
    build_result=build_result,
    measures=("Confirmation batch 1: functions 359, 73 and 560 with HasKeyword on the base, relative levels, and "
              "the player's energy shots, at points no earlier run read, against predictions fixed before the run"),
    platforms="Windows; part A also macOS/Wine and Linux/Proton",
    run_line=("python3 tools/run_experiment.py CF1 --part A --probe build/probe/osp_probe.pex  # then B, "
              "osp_hits.pex beside the probe"),
)
