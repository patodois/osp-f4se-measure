# Measured results: Fallout 4 game formulas

Results measured in the running game with our measuring plugin and an
experiment harness, `tools/run_experiment.py` with its analysis scripts ([docs/harness.md](../docs/harness.md)).
Each file gives the SHA-256 of the plugin build that ran. The E1 and E2 runs used a v8 build from the
project's private history (`30a15d92…`); this tree's v9 source has the same snapshot and node-dump code
(v9 adds the packet sequencer, inactive without an installed packet), so the harness can drive a build of it; that combination has not been run yet.
The `Harness commit` column names the commit that ran, which for E1 and E2 is in that private history.

 Game: Fallout 4 1.10.163.0. Script extender: F4SE 0.6.23. Each file
holds numbers, the method, versions and SHA-256 of the private evidence only
([format](../docs/harness-results.md)); `python3 tools/harness_result.py check
results/*.json` verifies that. One run is one observation, not a settled rule.

L is the character level; E, A and S are the Endurance, Agility and Strength
attributes (1 to 10). Formulas are for the maximum value (base plus
attribute and level contributions) observed after `setlevel` and `setav`.

| Experiment | What was measured | Formula / numbers | Game | F4SE | Platform | Harness commit | Date | File |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | Maximum health vs level and Endurance | 80 + 5E + (L-1)(2.5 + 0.5E); 44 points, levels 1 to 50, largest residual 6e-14 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E1 | Maximum action points vs level and Agility | 60 + 10A (no level term); largest residual 1e-13 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E1 | Maximum carry weight vs level and Strength | 200 + 10S (no level term); largest residual 6e-14 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e1-windows-2026-12-05.json](e1-windows-2026-12-05.json) |
| E2 (conditional) | Health lost per hit from one NPC attacker vs player damage resistance R = 0, 10, 50, 100 | loss = D x (0.15 D / R)^0.365 with D = 6.6 (loss at R = 0): observed 2.8376, 1.5770, 1.2245 vs predicted 2.8376, 1.5770, 1.2245 (residuals under 5e-6); power fit exponent -0.365 over three resistances. Conditional: hits per window are not observed; the smallest repeated loss is taken as one hit | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 88dd78a | 2026-12-05 | [e2-windows-2026-12-05.json](e2-windows-2026-12-05.json) |
| M1 v2 | Player ground speed, forward key alone, level ground | 373.7 units/s (least-squares slope over 12 accepted segments of 1.5 to 3 s; intercept -38.3 units; largest residual 7.0 units) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | fb5c351 | 2026-12-05 | [m1-windows-2026-12-05-v2.json](m1-windows-2026-12-05-v2.json) |
| M1 v2 | Player ground speed, forward key after one Caps Lock tap | 92.6 units/s (16 accepted segments of 0.75 to 3 s; intercept -2.0 units; largest residual 1.3 units) | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | fb5c351 | 2026-12-05 | [m1-windows-2026-12-05-v2.json](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 | First-person camera height over the third-person root, at rest | 120.49 units in all four dumps of two runs; horizontal offset 0 | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 | Game camera frustum near and far words, first person at rest | near 15, far 12000 in all four dumps | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |
| M1 v1, v2 (inconclusive) | Standing jump: gravity and apex | Not settled. v1: fit gravity 1123 units/s^2 (standard error about 207), apex 79.5, rms 4.96 (passes the 5-unit rule by 0.04); v2: rms 17.6, fails. Highest sample in each run 82.2 and 82.4 units above the ground | 1.10.163.0 | 0.6.23 | Windows 10 (native, no Wine) | 9efbaca, fb5c351 | 2026-12-05 | [v1](m1-windows-2026-12-05-v1.json), [v2](m1-windows-2026-12-05-v2.json) |

Method for E1: one level-1 save; 44 points, each setting the level and all
seven attributes, one changed attribute at a time; Perception, Charisma,
Intelligence and Luck at 10 as negative controls (no effect seen); a
step-by-step versus single-batch proof on eight points in two fresh game
processes before the measurement; least-squares fit of constant, L-1, X-1 and
(L-1)(X-1) per outcome.

Method for E2: one attacker with a fixed weapon (file base damage 8) and the
player at four damage-resistance values, 20 windows of 0.5 s each; health and
the six body conditions restored before every window; no god mode. 68 of 80
windows accepted (12 with zero loss rejected: zero loss cannot show that the
game advanced). 0.15 and 0.365 are the running game's physical damage factor
and armour damage-reduction exponent settings, read in the same run. The
summary's `accepted_measurement` is false on purpose: without hit events the
per-hit reading rests on the one-hit assumption.

Prior, unpublished: the same E1 formulas, and the same E2 losses at R = 0, 10
and 50 (R = 100 was not reached there), were measured in November 2026 on
macOS under Wine (Highball) with an earlier plugin build; those runs have no
result file in this repository, so they are not a second published
observation.

Method for M1 ([docs/m1.md](../docs/m1.md), decision rules fixed before each
version's run): one save, level ground; timed key holds between node dumps
taken with the console open (the world paused); positions are the player's
third-person root. Speed is the slope of distance against hold time, so the
start and stop show in the intercept, not in the speed. Version 1 met
obstacles ahead of the save's spot at two headings (its out/back pairs there
were rejected as blocked) and left Shift did not change the speed, so its
speeds are not measured; version 2 goes away from those obstacles first and
uses a Caps Lock tap for the second key set. The labels "walk" and "run" in
the summaries are the rule's reading (the slower and the faster key set); the
game's key bindings were not read. The jump's times run from the jump key to
the console key, and the frame at which the console actually pauses the
world varies by more than the method allows: one sample in version 2 sits 60
units below its neighbours at the same delay.
