# The test profile

A second way to run the harness, beside the measurement profile (the game as installed). It loads our own test-only
data plugins (written by the engine repository's `fo4-testplugin`, a plain plugin with the game's main file as its
only master, records of our own) so that rules no vanilla record exercises cleanly can be read in a setting we
control. Its results are never results about the game as installed: they say `profile: test`, and the best they
reach is `observed`; each rule still needs a point in the game as installed.

`python3 tools/run_experiment.py TP --profile test --test-plugin build/tp/PLUGIN --test-plugin-sha256 SHA256
--test-plugin-index N --probe build/probe/osp_probe.pex --tp-part 0` (then `--tp-part 1`). TP is the only
experiment of the test profile, and the test profile is the only profile of TP.

## What a test-profile run changes, for that run only

Every change is journaled before it is made (`run/originals/journal.json`) and put back at the end, and by
`--recover RUN` after a killed run:

- our plugin in the game's `Data\` (journaled as absent: refused when a file of its name is there, removed after);
- its scripts, compiled from `papyrus/test/` (our own sources), loose in `Data\Scripts\` beside the probe and the hit
  counter (each journaled as absent);
- the user's plugin list (`plugins.txt` in the local application data folder, outside the game folder): its exact
  bytes are journaled, and it is written as those bytes plus `*PLUGIN` as the last line. The game may rewrite it
  while it runs, so this entry is restored by force: the in-process restoration puts the original back whatever the
  file holds, and `--recover` keeps what it found beside the journal (`N.found`) before it does the same;
- `Fallout4Custom.ini`: the measurement profile's keys, plus `sLocalSavePath=OSPTestSaves\`, the test profile's own
  save folder (never the owner's `Saves`, never the measurement profile's test save folder);
- `Fallout4Prefs.ini`: `[Launcher] bEnableFileSelection=1` as well (an assumption from modding practice, not
  measured; the ready gate shows whether the plugin loaded).

## Guards

- Every run, of either profile, is refused before anything is written when a test file of ours is in the game
  (`Data\osp_test_*`, any `Data\Scripts\osp_*`), the plugin list names a test plugin or differs from the recorded
  baseline, or a test-profile run folder (`T-*`) holds a journal not restored.
- The baseline (`build/test-profile/baseline.json`) is the plugin list's SHA-256 recorded once with no test file
  present: `run_experiment.py --test-profile-baseline` (refused otherwise).
- A test-profile run needs the baseline, and records a data manifest (the game folder's and `Data\`'s top levels by
  name, size and time, and the plugin list's SHA-256) and the plugin list folder's files (size and SHA-256) before
  and after; any difference fails the run. A measurement run records the manifest too and logs a difference.
- The owner's `Saves` (and, in the test profile, the measurement save folder) are watched by names, sizes and times
  only, never read; a change stops the run and fails it.
- The ready snapshot must list our plugin last, a full plugin at `--test-plugin-index`, flagged neither master nor
  localized, with the game's own full plugins at 0 .. index-1 in a row; otherwise the run stops before any change.
- Run folders are `T-<experiment>-<token>`; `result.json` carries `profile: test`, the plugin's and its case file's
  SHA-256 and the writer's commit, the test save folder and the ready load order.
- `tools/harness_result.py` builds a test-profile run only as TP, only with a platform line that says
  "test profile" and an output file named `EXPERIMENT-test-profile-DATE.json`, and its `check` refuses a summary
  that says `profile: test` without its plugins' hashes or with any verdict better than `observed`. A run of the
  game as installed never builds with that platform line or file name, and the two never build together.

## The test save

A copy of the measurement profile's level-1 test save, in `Documents\My Games\Fallout4\OSPTestSaves\`, made once
when the bench is prepared (its SHA-256 in the session's pins). The run loads it by CONTINUE and moves the player
to our cell with `coc`.
