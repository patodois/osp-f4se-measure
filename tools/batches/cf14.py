# SPDX-License-Identifier: MIT OR Apache-2.0
"""CF14's declaration (docs/batches.md). Confirmation batch 14 (docs/cf14.md): ten pending rules of the damage
model, its perk sites, the dead state and the timeline's dead actors, read with DM1's and PK1's routes (the probe and
the hit counter) at new points, predicted before this run in docs/cf14-preregistration.md, whose SHA-256 and the
private input's (build/experiments/cf14.json) are pinned in cf14_design.py and checked by the harness before
anything is launched.
"""


# CF14 version 2's one run (2026-12-13, Windows), reviewed after it from its raw log: a run the design failed, with
# one rule judged. The analysis pinned for the run keyed the counter's death events by slot, and the run gave a slot
# to a later victim after its holder (the attacker) died, so two of its refutations rest on the earlier holder's
# death; tools/analyze_cf14.py now reads deaths by the slot's holder at the read (holders()). Keyed by the run's
# probe log, so no other run takes this review.
V2_RUN_PROBE_LOG = "9c97a7fb58ddfecf55c3a398dbc70fd7d9df24ce355f567ef496e0701aa940d6"
V2_REVIEW = dict(
    damage_physical_outside_dm1_v1=("inconclusive", "nothing judged: on the player at 10, no hit (the attacker stopped "
        "hitting about 110 s after the run's third guard, over the whole watch); at 200, 5 plain single hits of the 10 "
        "needed; on actors, no hit at all: the attacker never hit a victim, while the version 2 victims (unarmed, of "
        "no faction) hit it 179 times and one killed it"),
    damage_reduction_bounds_v1=("inconclusive", "1 of 2 judged: at 1, 10.89 from 40 hits, the bounded multiplier "
        "(11 x 0.99); at 10000, 1 hit (the attacker 376 units away)"),
    damage_hit_health_damage_v1=("inconclusive", "every base and maximum as set (9 of 9); no restore judged: the watch "
        "restores right after the hit that takes the health under half, so every restore (9) has a hit within 0.25 s "
        "and the criterion cannot be met in this design"),
    damage_model_events_v1=("inconclusive", "no loss on an actor other than the player (no shot hit, no hit of the "
        "attacker on a victim); the counter's control held, 99 of 99 drops on the player matched"),
    damage_death_by_hit_v1=("inconclusive", "the pinned analysis said refuted on one case: the victim spawned into "
        "slot 1 after the attacker died there, read with the attacker's hits and death; read by the slot's holder, no "
        "case is judged (no hit reached any death victim). Not registered"),
    damage_resistance_armour_sum_v1=("inconclusive", "no point judged: none of the player's 76 shots hit (the player "
        "was not faced again after the melee blocks, as PK1's design does before its shots)"),
    perk_damage_sites_outside_pk1_v1=("inconclusive", "no case judged: the shots hit nothing and the fight's perk "
        "victim took no hit"),
    fight_dead_state_v1=("inconclusive", "the pinned analysis said refuted on slot 1, whose death was the attacker's "
        "and whose actor at the read was a later, living victim; read by the slot's holder, the three actors killed "
        "by Kill read dead (3 of 3), reported only since the analysis changed after the run. Not registered"),
    timeline_dead_actor_left_out_v1=("refuted", "3 of the 3 bodies of the actors killed by Kill read enabled and 3D "
        "loaded 30 s after their death (2 needed); the fourth slot the pinned analysis counted is left out, its death "
        "being an earlier holder's"),
    timeline_dead_actor_lying_placeholder_v1=("inconclusive", "the pinned analysis said refuted: 1 of 3 bodies in "
        "place (one 77.6 units across, 64 of them within 1 s of the Kill; one 32.83 up against 32). Held for a run "
        "with the kills spaced apart and no living actor near: every victim was spawned at one point and two living "
        "ones stood 33 to 73 units from the farthest body. Not registered"),
)


# CF14 version 4's one run (2026-12-13, Windows, confirm-26): 166 of 166 probe calls answered and the counter's
# control held (22 of 22 drops on the player matched), but none of the player's 86 shots lowered a target's health.
# Read after the run against every earlier FireAt run on the bench: the same gun, cell, facing and probe call hit 63
# of 64 (DM1), 47 of 60 (PK1) and 47 of 60 (CF6) at one victim base, and 0 in every CF14 run (versions 2 to 4), whose
# victim bases all carry ACBS flag bit 0x20000000. Nothing is judged; version 5 tests that bit and shoots bases
# without it. Keyed by the run's probe log, so no other run takes this review.
V4_RUN_PROBE_LOG = "f553eae7a2066e52918413fdcb74258f4f685b08b60e639a2f5f6abe8e85c1fd"
V4_REVIEW = ("not judged: the targets could not be hit (0 of 86 shots lowered a target's health; every victim base "
             "of the run carries the ACBS bit version 5 tests)")


# CF14 version 5's one run (2026-12-13, Windows, confirm-30): the pinned verdicts stand; the recount from the raw run
# (the same analysis's numbers, read again by case) is added for the three rules left inconclusive. Keyed by the
# run's probe log.
V5_RUN_PROBE_LOG = "043f3eeb68c8d5e5d6f4b4792d261f3e5f49e125bebb4e539dd617820df92b86"
V5_RECOUNT = dict(
    damage_model_events_v1=("31 of 33 shot losses matched one hit event naming the player (90 % and 10 needed); the "
                            "2 others were killing shots that each wrote two such events; no loss without an event"),
    damage_death_by_hit_v1="3 of 3, at the pre-registered minimum: one shot of 26 at health 5, health -21, dead",
    damage_acbs_bit29_no_shot_hit_v1=(
        "with the bit 0 of 18 shots over 3 bases (0 hit events); without it 18 of 18 over 3 bases (the positive "
        "control 10 of 10, the 2+2's two 4 of 4) and the pair's base 3 of 10; the condition that failed is the "
        "pair's base without the bit lowering at least half of its shots; no position was read between shots, so "
        "its misses are not explained"),
    damage_resistance_armour_sum_v1=(
        "0 judged: each weapon's control at the armour's amounts landed 1 of 4 shots (2 in one class needed); the "
        "armoured victim read energy resistance 6, not the record's 5, and its energy loss is the shot model's at 6 "
        "(39.8355 against 39.8351; 42.5763 at 5); its gun loss is the model's at 10 (14.3164)"),
    perk_damage_sites_outside_pk1_v1=(
        "2 judged of 5 needed, both as the engine; single hits not judged: 120 and 52 as the engine, one at "
        "resistance 50 as the factor after resistance (45.9316 against 64.1735), one at 1000 as no candidate; "
        "loss classes full and half split the 4 shots of a point"),
)


def build_result(runs, platform, harness_commit, date):
    import harness_result
    out = harness_result.build_cf14(runs, platform, harness_commit, date)
    if isinstance(out, dict) and out.get("evidence_sha256", {}).get("probe.log") == V2_RUN_PROBE_LOG:
        pinned = out["verdicts"]
        out["verdicts"] = {r: V2_REVIEW[r][0] for r in pinned}
        out["review_after_run"] = dict(
            what=("a run the design failed, with one rule judged: the attacker never hit a victim, the player's shots "
                  "all missed, spawned victims kept their level's health instead of the 5 set, and the analysis "
                  "pinned for the run read one slot's deaths across two holders; the verdicts above are this review's, "
                  "the pinned analysis's are kept in models.A.rules"),
            pinned_verdicts=pinned, reasons={r: V2_REVIEW[r][1] for r in pinned},
            analysis_now="tools/analyze_cf14.py reads deaths by the slot's holder (holders()); rerun on this run it "
                         "gives the same verdicts as the pinned one except damage_death_by_hit_v1 inconclusive (0 "
                         "judged) and fight_dead_state_v1 confirmed (3 of 3), both reported here, not taken")
        out["status"] = ("a run the design failed: one rule judged (timeline_dead_actor_left_out_v1 refuted); the rest "
                         "inconclusive, with what was missing")
        out["accepted_measurement"] = True
    if isinstance(out, dict) and out.get("evidence_sha256", {}).get("probe.log") == V4_RUN_PROBE_LOG:
        pinned = out["verdicts"]
        out["verdicts"] = {r: V4_REVIEW for r in pinned}
        out["review_after_run"] = dict(
            what=("judged nothing: the targets could not be hit. The run answered every call (166 of 166) and the "
                  "counter's control held (22 of 22 drops on the player matched), but none of the player's 86 shots "
                  "lowered a target's health; the pinned analysis's verdicts (all four inconclusive) are kept in "
                  "models.A.rules"),
            pinned_verdicts=pinned,
            after_the_run=("every FireAt run on the bench compared line by line: the same gun, arena, facing "
                           "(read at 0, 8 of 8), probe call and arguments hit 63 of 64 shots (DM1), 47 of 60 (PK1) and "
                           "47 of 60 (CF6) at one victim base, and 0 of 76, 0 of 87 and 0 of 86 in CF14 versions 2, 3 "
                           "and 4, whose victim bases all carry ACBS flag bit 0x20000000 (117 bases of the first master "
                           "carry it); version 5 tests that bit (damage_acbs_bit29_no_shot_hit_v1) and shoots bases "
                           "without it"))
        out["status"] = "judged nothing: the targets could not be hit"
        out["accepted_measurement"] = False
    if isinstance(out, dict) and out.get("evidence_sha256", {}).get("probe.log") == V5_RUN_PROBE_LOG:
        out["recount_after_run"] = dict(V5_RECOUNT)
    return out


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
              "the perk sites outside PK1, the dead state and the timeline's dead actors, at new points; version 3 adds "
              "effects on an actor other than the player (CF13 part E's case); version 4 judges the four version 3 left "
              "inconclusive by the player's shots alone; version 5 first tests ACBS bit 0x20000000 on the shots' "
              "targets"),
    run_line="python3 tools/run_experiment.py CF14 --part A --probe build/probe/osp_probe.pex  # the hit counter beside it",
)
