# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF7's declaration (docs/batches.md). Confirmation batch 7 (docs/cf7.md): EX1's B3R rules at new points (part A,
reads only) and three of CF6's container readings at new bases (part B, placed copies), predicted before this run in
docs/cf7-preregistration.md, whose SHA-256 and the private input's (build/experiments/cf7.json) are pinned in
cf7_design.py and checked by the harness before anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf7(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf7",
    design="cf7_design",
    parts=("A", "B"),
    part_help=("CF7: part A (reads only: initial flags, enable parents, globals, placed positions) or B (placed "
               "copies of new container bases); docs/cf7.md"),
    build_result=build_result,
    measures=("Confirmation batch 7: nine rules EX1 supported on macOS (initial enable flags, enable-parent chains,"
              " globals, placed positions) read at new points by RefInfo and GlobalValue (all nine confirmed) (part"
              " A, reads only); three of CF6's container readings judged for the first time on placed copies of new"
              " bases (the draw per reference and the fixed-only sums confirmed; the listing refuted: copies of "
              "weapon holders also list their weapons' ammunition) (part B)"),
    run_line="python3 tools/run_experiment.py CF7 --part A --probe build/probe/osp_probe.pex  # then B",
)
