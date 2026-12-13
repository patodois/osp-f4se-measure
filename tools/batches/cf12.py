# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF12's declaration (docs/batches.md). Confirmation batch 12 (docs/cf12.md): condition functions read by the console into the scratch global (C1's route) and
the records a reference answers from, one launch, predicted before this run in
docs/cf12-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf12.json) are pinned in
cf12_design.py and checked by the harness before anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf12(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf12",
    design="cf12_design",
    parts=('A',),
    part_help=('CF12: part A (one launch: condition functions read by the console into the scratch global, and the records a reference answers from); docs/cf12.md'),
    also=False,
    build_result=build_result,
    measures=("Confirmation batch 12: condition functions read by the console into the scratch global (C1's route: actor value, cell, sex, faction, reference base, global, location, keyword) and the records a reference answers from (keywords, base object), at subjects no earlier input named, one launch"),
    run_line='python3 tools/run_experiment.py CF12 --part A --probe build/probe/osp_probe.pex  # one launch',
)
