# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF9's declaration (docs/batches.md). Confirmation batch 9 (docs/cf9.md): children whose own flag differs from their
enable chain (part O, cell loads and console toggles) and three rules EX1's design 3 supported (part X: aliases,
globals set and read back, console toggles), predicted before this run in docs/cf9-preregistration.md, whose SHA-256
and the private input's (build/experiments/cf9.json) are pinned in cf9_design.py and checked by the harness before
anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf9(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf9",
    design="cf9_design",
    parts=("O", "X"),
    part_help=("CF9: part O (cell loads and console toggles: children whose own flag differs from their enable "
               "chain) or X (aliases, globals set and read back, console toggles of enable parents); docs/cf9.md"),
    build_result=build_result,
    measures=("Confirmation batch 9: children whose own initially-disabled flag says disabled while their enable "
              "chain says enabled (part O, cell loads and console toggles); reference aliases filled from one "
              "location-ref row, globals set and read back, and console toggles of enable parents reaching their "
              "children, three rules EX1 supported on macOS, at new points (part X)"),
    run_line="python3 tools/run_experiment.py CF9 --part O --probe build/probe/osp_probe.pex  # then X",
)
