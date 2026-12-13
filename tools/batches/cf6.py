# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF6's declaration (docs/batches.md). Confirmation batch 6 (docs/cf6.md): the perk rank rule PK1 left unjudged (part
A, PK1's part C route, osp_hits.pex as PK1) and a first measurement of what a never-opened container's record fixes
against what is drawn for it (part B), predicted before this run in docs/cf6-preregistration.md, whose SHA-256 and
the private input's (build/experiments/cf6.json) are pinned in cf6_design.py and checked by the harness before
anything is launched.
"""


def build_result(runs, platform, harness_commit, date):
    import harness_result
    return harness_result.build_cf6(runs, platform, harness_commit, date)


BATCH = dict(
    name="cf6",
    design="cf6_design",
    parts=("A", "B"),
    part_help=("CF6: part A (the player's shots: the perk rank rule, one removal) or B (never-opened containers: "
               "reads and placed copies); docs/cf6.md"),
    hits_parts=("A",),
    build_result=build_result,
    measures=("Confirmation batch 6: the perk rank rule PK1 left unjudged, decided on the hits of five shots a "
              "point (confirmed), and one removal (confirmed: the whole perk goes) (part A); a first measurement of"
              " what a never-opened container's record fixes against what is drawn for it, by reads where it stands"
              " (kept within a run: confirmed) and placed copies of its base (inconclusive: the copies' negative "
              "form IDs were not parsed; repaired after the run) (part B)"),
    run_line=("python3 tools/run_experiment.py CF6 --part A --probe build/probe/osp_probe.pex  # then B (part A: "
              "osp_hits.pex next to the probe)"),
)
