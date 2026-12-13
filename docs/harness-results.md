# Harness experiment summaries, format 1

The harness that produces the runs (`tools/run_experiment.py`, `tools/analyze_e1.py`, `tools/analyze_e2.py`,
`tools/analyze_m1.py`) is described in [harness.md](harness.md). The published E1 and E2 files name the private
commit that ran them (`harness.commit`); this tree's harness is the same code with the private-input generator and
the screenshot-reading experiment left out.

Original code is MIT OR Apache-2.0. The packet result format
([result.md](result.md), schema 1) describes v9 sequencer runs: a packet, its
crops, canaries and verdict. A harness experiment (`tools/run_experiment.py`:
E1, E2, ...) has none of those, so its public record is this smaller summary,
written by `tools/harness_result.py` from a finished run folder (E1, E2 and M1). Structural
schema: [`schemas/harness-result.schema.json`](../schemas/harness-result.schema.json);
`python3 tools/harness_result.py check FILE` is authoritative.

A summary carries numbers, the method, versions and SHA-256 of the private
evidence files only. The run folder itself stays with the person who measured:
its snapshots, plan and provenance hold game record identifiers, local paths
and settings values. `check` refuses a summary containing a local path, an
eight-digit hexadecimal word (a possible form id), a save, archive, plugin or
image file name, or a record or cell keyword.

| Field | Content |
| --- | --- |
| `result_format`, `kind` | 1; `harness_experiment`. |
| `experiment`, `question` | Experiment name and the question in plain words. |
| `game` | `version` and `f4se_version` as the plugin read them in the run's ready snapshot. |
| `platform`, `date_utc` | Where and when it ran, as declared by the person who ran it. |
| `harness` | Repository, commit of the harness that ran, tool and analysis names. |
| `plugin_dll_sha256` | SHA-256 of the installed `osp_measure.dll`. |
| `method` | Design, planned and accepted points, execution mode, burst proof, fit. |
| `models` | E1, per outcome: the formula in level `L` and the attribute letter, the fitted terms (in `L-1`, `X-1`), the largest absolute residual. E2: the loss at each resistance, the prediction from the loss at resistance 0 with the run's own damage-factor and reduction-exponent settings, residuals, the power fit, and what it is conditional on. M1: `ground_speed.per_keys` per key set (speed, intercept, accepted segments, hold times), `jump` (gravity, apex, residuals, airborne samples), `camera_at_rest.dumps` (offset from the feet, frustum near and far, field-of-view words); `verdicts` gives each `osp-fo4` rule id with its assumed value, the measured value and `confirms` or `corrects` under [m1.md](m1.md). AV1 (both parts in one file, `build RUN_A --also RUN_B`): per part the XP curve, base values, XP given and rewards, value changes, derived values per level and relative levels, with the verdicts of [av1.md](av1.md). C1 (every part in one file, `build RUN_A --also RUN_P --also RUN_B`): per part how many console and Papyrus reads answered, each case with both routes' values and its outcome, the row verdicts, and part B's ammunition per weapon list and level, templated actors' inventories and the list-global draws, under [c1.md](c1.md). AL1 (every part in one file, `build RUN_A --also RUN_P --also RUN_B`): per part each alias read (state, quest running and stage, count, members by their place in the engine's list, order, labels) with its verdict, the quest starts and clocks, the globals and set test, and per pair of twin lists the draws' summaries and the five measures' p-values, under [al1.md](al1.md). DM1 (parts A and B in one file, `build RUN_A --also RUN_B`; the pilots are named in the notes): per part every row of [dm1.md](dm1.md) with its numbers, each exposure's drops, hits and loss classes (record identifiers left out, weapons and actors by their roles), the restores, the guard, deaths and fights; `verdicts` holds only the rows each part is designed to judge. AM1 (parts A and B in one file, `build RUN_A --also RUN_B`; the pilot is named in the notes): per part the probe calls, the globals read back, each ammunition case with its counts and every model's p-value, each list case with every LVLG and LVLM rule's p-value, and the claims of [am1.md](am1.md); models added after the runs sit in `after_the_run` and stay out of `verdicts`. EF1 (parts P, A, B and C in one file, `build RUN_A --also RUN_P --also RUN_B --also RUN_C`): per part the design, probe and input hashes, the probe calls, the start reads, the timescale and condition globals, and every rule of [ef1.md](ef1.md) with its cases' numbers (record identifiers left out); the pilot's rules (design 1's analysis and design 2's) are reported only; `verdicts` takes each rule from the part designed to judge it (part C, when present, for the sign and AddSpell rules); part B's addiction by dose sits in `after_the_run`. CF3 (one run): `speeds` per gait (each key set's speed, standard error, intercept, largest residual, accepted segments; the pooled speed; the verdict under [cf3-preregistration.md](cf3-preregistration.md)), `eye` and `frustum` with each rest dump's camera height and words, `measured` (the drop's fits, candidates within 2 standard errors and samples; the jump's fits and samples; the start of a hold, the diagonal and sneaking), and `reported_after_the_run` (fits the pre-registration did not fix: the drop with a starting velocity, the drop's distance from each candidate in standard errors, the jump fit against M1's 5-unit rule), reported, not judged. |
| `negative_controls_pass`, `accepted_measurement`, `status` | From the analysis; a summary with `accepted_measurement: false` is not an accepted measurement (E2 is always false: hits are not observed, and `status` says so; M1 is true only when all five parts were measured, and `status` names any that were not). |
| `human_input_override` | Only when a run was flagged `human_input_suspected` (Linux: an input device plugged in or out during the run, [harness.md](harness.md#linux-under-proton)): the reason given with `--accept-human-input`, how many runs were flagged and how many went into the summary. Without the option such a run is refused. |
| `evidence_sha256` | SHA-256 of `plan.json`, `result.json`, `provenance.json`, `ready.json`, the analysis and (E1) every point capture of the run; M1: `plan.json`, `result.json`, `ready.json`, `harness.jsonl`, the analysis and every node and scene dump. CF3 likewise. |

Make one:

```sh
python3 tools/analyze_e1.py RUN
python3 tools/harness_result.py build RUN --platform "Windows 10 (native)" \
    --harness-commit COMMIT --date 2026-12-05 --out results/e1-windows-2026-12-05.json
python3 tools/harness_result.py check results/*.json
```

Then add a row to [results/README.md](../results/README.md).
