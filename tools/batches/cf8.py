# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF8's declaration (docs/batches.md). Confirmation batch 8 (docs/cf8.md): EX1's land readings at new points (part A,
cell loads and console positions) and CF7's two observed container readings at new bases (part B, placed copies),
predicted before this run in docs/cf8-preregistration.md, whose SHA-256 and the private input's
(build/experiments/cf8.json) are pinned in cf8_design.py and checked by the harness before anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf8(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf8",
    design="cf8_design",
    parts=("AT", "AU", "B"),
    part_help=("CF8: part AT or AU (cell loads and console positions: land heights and cell borders, the tour in the"
               " input order or reversed) or B (placed copies of new container bases); docs/cf8.md"),
    build_result=build_result,
    measures=("Confirmation batch 8: the land readings EX1 supported (the engine's height decode against every "
              "alternative family, the quads' south-west to north-east split, GetParentCell at cell borders), at "
              "new points in two launches, the tour in each order (parts AT and AU, cell loads and console "
              "positions); CF7's two observed container readings at new bases (part B, placed copies)"),
    run_line=("python3 tools/run_experiment.py CF8 --part AT --probe build/probe/osp_probe.pex  # AU in a second "
              "launch; B"),
)
