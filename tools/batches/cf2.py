# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF2's declaration (docs/batches.md). Confirmation batch 2 (docs/cf2.md): three rules written after IT1's and AM1's
data, predicted before this run in docs/cf2-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf2.json) are pinned in cf2_design.py and checked by the harness before anything is launched. The
probe alone (no hits script).
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf2(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf2",
    design="cf2_design",
    parts=("A", "B"),
    part_help=("CF2: part A (containers never opened) or B (weapons given directly, use-all lists with a maximum "
               "count); docs/cf2.md"),
    build_result=build_result,
    measures=("Confirmation batch 2: containers never opened (fixed entries only, and persistent ones with leveled "
              "lists), weapons given directly 1 and 3 units, and use-all lists with a maximum count, at points no "
              "earlier run read, against predictions fixed before the run"),
    platforms="Windows; part A also macOS/Wine and Linux/Proton",
    run_line="python3 tools/run_experiment.py CF2 --part A --probe build/probe/osp_probe.pex  # then B",
)
