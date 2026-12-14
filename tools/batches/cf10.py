# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF10's declaration (docs/batches.md). Confirmation batch 10 (docs/cf10.md): EX1's B2L and B6M readings that macOS and Linux supported alike (part A: placed
actors read loaded after a move; part B: one cell load per launch), predicted before this run in
docs/cf10-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf10.json) are pinned in
cf10_design.py and checked by the harness before anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf10(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf10",
    design="cf10_design",
    parts=('A', 'B'),
    part_help=("CF10: part A (placed actors read loaded after a move: attributes, level, derived values, default outfit worn) or B (one cell load per launch: leveled actors' level and outfit chance lists); docs/cf10.md"),
    build_result=build_result,
    measures=("Confirmation batch 10: placed actors read loaded after a move (attributes, level, action points, health, default outfit worn; part A) and one cell's leveled actors over several launches (entry level and outfit chance lists; part B), EX1's B2L and B6M readings that macOS and Linux supported alike, at new points"),
    run_line='python3 tools/run_experiment.py CF10 --part A --probe build/probe/osp_probe.pex  # then B, once per launch',
)
