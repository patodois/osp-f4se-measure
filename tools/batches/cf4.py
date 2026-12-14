# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF4's declaration (docs/batches.md). Confirmation batch 4 (docs/cf4.md): two rules written after DM1's and EF1's
data, predicted before this run, and two first measurements with their criteria fixed beforehand, in
docs/cf4-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf4.json) are pinned in
cf4_design.py and checked by the harness before anything is launched. Part B uses osp_hits.pex as EF1 did.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf4(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf4",
    design="cf4_design",
    parts=("A", "B"),
    part_help=("CF4: part A (the cell tour: dead-at-start flag, current location, containers) or B (addiction odds);"
               " docs/cf4.md"),
    hits_parts=("B",),
    build_result=build_result,
    measures=("Confirmation batch 4: the dead-at-start flag and the addiction odds predicted at new points; the "
              "current location after a cell load and the sums of containers never opened with leveled lists "
              "measured for the first time with their criteria fixed beforehand"),
    platforms="Windows; also Linux/Proton",
    run_line=("python3 tools/run_experiment.py CF4 --part A --probe build/probe/osp_probe.pex  # then B "
              "(osp_hits.pex next to the probe)"),
)
