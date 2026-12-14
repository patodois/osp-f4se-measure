# Contributor and agent guide

Read [README.md](README.md) first for what the plugin is and how a packet is
run. Keep this file and the README in English.

## Toolchain and checks

- MinGW-w64 (`x86_64-w64-mingw32-g++`, `-objdump`, `-nm`) for the DLL, a
  native C++17 compiler for the host tests, Python 3.9+ with `numpy` and
  `Pillow`.
- The external F4SE 0.6.23 package, read-only, at `F4SE_ROOT`, which has no
  default: `make` and `make inspect` stop until it is passed, and
  `tools/verify_sdk.py` refuses any copy whose 36 pinned files differ. Never
  vendor, modify, relicense or commit any of its files, and never download it
  in CI or from any build step.

Before a change is done:

```sh
make F4SE_ROOT=/path/to/f4se_0_06_23
make test
make inspect F4SE_ROOT=/path/to/f4se_0_06_23
python3 tools/check_public_tree.py
```

`make test` needs neither the SDK nor the game. Tests use synthetic data and
mock every native library, subprocess and signal they do not own.

## Map

| Path | Purpose |
| --- | --- |
| `src/plugin.cpp` | F4SE entry points, version gate, console registration, snapshot, dumps, sequencer glue, all Win32 I/O. |
| `src/foreign_call.S` | The three bridges that call game functions inside a structured-exception scope. |
| `include/osp/layouts.hpp`, `observe.hpp` | Byte layouts and checked reads of game memory. |
| `include/osp/json.hpp`, `sha256.hpp` | JSON writer and SHA-256. |
| `include/osp/settings.hpp`, `console.hpp`, `weapon.hpp` | Snapshot: setting-name list, `control.tag` parsing, equipped weapon (schema 4). |
| `include/osp/nodes.hpp`, `scene.hpp`, `scene3.hpp` | Node and scene dumps (v6 to v8). |
| `include/osp/sequencer.hpp`, `sequencer_layout.hpp` | Packet plan, closed command list, step checks, `run.json` (v9). |
| `tools/osp_packet.py`, `packet_format.py`, `result_format.py` | Packet validation, expansion, analysis and `check`. |
| `packets/nif_backface_cull_v1.signs/v<N>/packet.json` | Measurement packets, one folder per version; a measured version is never edited. |
| `schemas/` | JSON Schemas of packets and results. |
| `tools/node_dump.py`, `scene_dump.py`, `scene3_dump.py`, `bone_proofs.py` | Offline readers of the dumps. |
| `tools/verify_sdk.py`, `sdk-sha256.json` | The SDK pin. |
| `tools/check_public_tree.py`, `.public-tree.cfg` | The public-tree gate. |
| `tools/run_experiment.py`, `experiment_core.py`, `windows_desktop.py`, `linux_desktop.py`, `snapshot_index.py` | The experiment harness ([docs/harness.md](docs/harness.md)): launch, console batches, captures, exact file restoration; the Win32 boundary and the Linux (Proton, X11) boundary. |
| `tools/e1_design.py`, `burst_validation.py`, `m1_design.py`, `analyze_e1.py`, `analyze_e2.py`, `analyze_m1.py`, `analysis_common.py`, `combat_*.py` | Experiment designs, the E1 burst proof and the analyses. |
| `tools/av1_design.py`, `analyze_av1.py` | AV1: level, XP and actor values through the probe and the snapshots ([docs/av1.md](docs/av1.md)). |
| `tools/it1_design.py`, `analyze_it1.py` | IT1: leveled-list draws, start inventories, the item natives and encumbrance through the probe ([docs/it1.md](docs/it1.md)). |
| `tools/c1_design.py`, `analyze_c1.py` | C1: condition functions read by the console and by the Papyrus natives, and three of IT1's open cases ([docs/c1.md](docs/c1.md)). |
| `tools/al1_design.py`, `analyze_al1.py` | AL1: quest alias fills in a new game, and leveled lists with and without the epic-chance global ([docs/al1.md](docs/al1.md)). |
| `tools/dm1_design.py`, `analyze_dm1.py`, `papyrus/osp_hits.psc` | DM1: hits counted by hit events, losses, armour, death, `Kill`, IsDead at start, placed actors' derived values ([docs/dm1.md](docs/dm1.md)). |
| `tools/am1_design.py`, `analyze_am1.py` | AM1: the ammunition that comes with a weapon, and lists with a maximum count and chances, and a list global that is not constant ([docs/am1.md](docs/am1.md)). |
| `tools/ef1_design.py`, `analyze_ef1.py` | EF1: effects of the game's own items and spells (rates, instants, layers, signs, durations, stacking, conditions, AddSpell, rads, start spells, addiction) ([docs/ef1.md](docs/ef1.md)). |
| `tools/pk1_design.py`, `analyze_pk1.py` | PK1: the game's own perks on the player and a placed actor (requirements, abilities, function 277, XP, an item's magnitude and duration, functions 1, 2, 3, 13 and 14, order, tabs run on 0, rank, the damage sites) ([docs/pk1.md](docs/pk1.md)). |
| `tools/cf1_design.py`, `analyze_cf1.py` | CF1: confirmation batch 1, five rules written after C1's, AV1's and DM1's data, predicted before the run at new points; the pre-registration's and the private input's SHA-256 are pinned and checked before launch ([docs/cf1.md](docs/cf1.md), [docs/cf1-preregistration.md](docs/cf1-preregistration.md)). |
| `tools/cf2_design.py`, `analyze_cf2.py` | CF2: confirmation batch 2, three rules written after IT1's and AM1's data (container sums, direct ammunition draws, LVLM first-gave), predicted before the run at new points; the pre-registration's and the private input's SHA-256 are pinned and checked before launch ([docs/cf2.md](docs/cf2.md), [docs/cf2-preregistration.md](docs/cf2-preregistration.md)). |
| `tools/cf3_design.py`, `analyze_cf3.py` | CF3: confirmation batch 3, M1's walk and run speeds in four key directions and the camera at rest predicted at new points; the drop, the jump, a diagonal and sneaking measured; the pre-registration's SHA-256 is pinned and checked before launch ([docs/cf3.md](docs/cf3.md), [docs/cf3-preregistration.md](docs/cf3-preregistration.md)). |
| `tools/cf4_design.py`, `analyze_cf4.py` | CF4: confirmation batch 4, two rules written after DM1's and EF1's data (the dead-at-start flag, the addiction odds) predicted before the run at new points, and two first measurements with their criteria fixed beforehand (the current location after a cell load, the sums of containers never opened with leveled lists); the pre-registration's and the private input's SHA-256 are pinned and checked before launch ([docs/cf4.md](docs/cf4.md), [docs/cf4-preregistration.md](docs/cf4-preregistration.md)). |
| `tools/cf5_design.py`, `analyze_cf5.py` | CF5: confirmation batch 5, five rules written after CF3's and CF4's data (the current location after a cell load, containers with leveled lists read where they stand and in loaded cells, the diagonal, sneaking) predicted before the run at new points; part A through the probe, part B through key holds and node dumps; the pre-registration's and the private input's SHA-256 are pinned and checked before launch ([docs/cf5.md](docs/cf5.md), [docs/cf5-preregistration.md](docs/cf5-preregistration.md)). |
| `tools/batch_registry.py`, `tools/batches/` | The confirmation batches' registry: each batch (CF1, CF2, ...) declared by its own file `tools/batches/cfN.py`, found by listing the folder, so a new batch adds files and edits no shared line ([docs/batches.md](docs/batches.md)). |
| `tools/test_profile.py`, `tp_design.py`, `analyze_tp.py`, `papyrus/test/` | The test profile: our test plugin, its scripts and the plugin list for one run, the guards that keep the measurement install as it was, and TP on the quest lab, at best `observed` ([docs/test-profile.md](docs/test-profile.md), [docs/tp.md](docs/tp.md), [docs/tp1-protocol.md](docs/tp1-protocol.md)). |
| `tools/am2_design.py`, `am2_lists.py`, `analyze_am2.py` | AM2: what AM1 left on ammunition (a use-all list's cause, an actor's own weapon, a list entry of count 2) and on lists with a maximum count naming nested lists; a static safety check ([docs/am2.md](docs/am2.md)). Its models and tests are used by CF20's part W; AM2 itself is not a harness experiment here. |
| `tools/situation.py`, `analyze_jump.py` | JUMP: a situation file (the engine's format) as a console batch, and its read-outs ([docs/harness.md](docs/harness.md#jump-a-situation-file-as-a-console-batch)); a test aid, never game behaviour. |
| `papyrus/osp_probe.psc`, `papyrus/stubs/` | The read-out probe, our own script, and our own signature stubs from the public wiki, one source per function ([docs/harness.md](docs/harness.md#jump-read-outs-through-the-probe)); compiled with Caprica into `build/`, never versioned compiled. |
| `tools/harness_result.py`, `results/` | Publishable experiment summaries and their checker ([format](docs/harness-results.md)). |
| `tests/` | Native unit tests (`*.cpp`) and Python tests, all run by `make test`. |
| `docs/` | Formats ([packet](docs/packet.md), [result](docs/result.md), [snapshot](docs/format.md), dumps), the [sequencer](docs/sequencer.md), [provenance](docs/provenance.md). |

Two version numbers, both from the same DLL: snapshot files write
`plugin_version: 5`, the snapshot metadata version ([docs/format.md](docs/format.md)),
and the sequencer's `run.json` writes `plugin_version: 9`
([docs/sequencer.md](docs/sequencer.md)). Neither names the build; only the
DLL's SHA-256 does (`environment.plugin_dll` in a result).

## Shortest path to a test (no SDK, no game)

```sh
make test   # a native C++17 compiler and python3 with numpy and Pillow
python3 tools/osp_packet.py validate packets/nif_backface_cull_v1.signs/v4/packet.json
```

`make test` exits 0: each native test prints a `PASS:` line and each Python
suite ends with `OK`. `validate` prints
`VALID: nif_backface_cull_v1.signs v4 sha256 ef4c03ea…; 32 parts, 8 screenshots`.
Version 2 (`v2/`) prints `INVALID` on purpose: its template `photo_v1` is
retired, so it can be analysed but not built.

## Rules that hold

- **Clean room.** Never open, disassemble or decompile the game executable or
  its DLLs, never use Address Library, and never read another plugin's or
  library's implementation code. Facts come from the official F4SE 0.6.23
  package; the few permissive layout facts recorded and credited in
  `docs/provenance.md` (CommonLibF4, MIT) are an exception, not permission to
  consult more.
- **Provenance.** Every game address, offset, virtual slot and calling
  convention needs a citation (file and line of the pinned package) in
  `docs/provenance.md` before code uses it. Adding an SDK file means adding its
  hash to `tools/sdk-sha256.json`.
- **Never compile SDK C++ game classes with GCC.** Use checked reads of
  explicit byte layouts and Microsoft x64 function pointers through
  `src/foreign_call.S`. Release every engine fixed string you construct.
- **Missing knowledge gives an explicit incomplete result**, never guessed
  data: a `null` with its reason.
- **No invented engine API.** The SDK publishes no console command runner, no
  argument parser, no frame counter and no hit events. Do not add a command
  runner, frame hook or handler call without a published contract; record what
  is missing instead. Console input reaches the plugin only as `ospsnap` and
  `ospnodes` (no arguments) and the atomic `control.tag` file.
- **Writes stay in the plugin's folders**: `osp::seq::child` guards every path
  under `Data\F4SE\Plugins\osp_measure\runs`, the snapshot files and the log
  stay where `docs/format.md` says. No work in `DllMain`; game reads only on
  the F4SE or console callback thread.
- **Frozen packets.** A packet's criterion is fixed before measurement. Never
  edit a packet version that has been measured or published; add a new
  `v<N>/` version and keep the old one with its results. The closed command
  list lives in both `tools/packet_format.py` and `include/osp/sequencer.hpp`;
  change both and the shared corpus test together. A part file with
  `Screenshot` holds only `Screenshot` and `ospsnap`. Setting names in a packet
  come only from a run's evidence, never from memory. INI settings other than
  the antialiasing requirement are recorded, never required.
- **Results without images.** Results carry numbers and hashes only; a `null`
  needs its reason; `retrospective` results are never admissible.
- **Serialized formats are pinned.** Existing snapshot and dump bytes stay
  identical (the legacy tests pin them); a new field goes into a new schema or
  version.
- **Nothing private in Git**: game files, saves, screenshots or any image,
  run folders, setting-name lists, snapshots, built DLLs, local paths,
  secrets. Put local artifacts under `build/`, which Git ignores. The gate
  rejects them; run it before every commit.
- **Live runs** (the game, Wine, installing the DLL) happen only on explicit
  request from the maintainer. Coding work uses the host tests.

## Commits

Commit as `patodois <patodois@users.noreply.github.com>`, on a branch, only
when `make test` and the gate pass, and end the message with the trailer of
the model that wrote the change (for example
`Co-Authored-By: Claude <noreply@anthropic.com>`). Original code is
MIT OR Apache-2.0; F4SE's terms stay separate.

## Measured results

Measured game formulas live in [results/README.md](results/README.md), one
row per published run with the file name. Cite a result by its file and
commit, with the game version, F4SE version and platform the row gives; one
run is one observation, not a settled rule. A new result file must pass
`python3 tools/harness_result.py check results/*.json` and get a row in the
index ([docs/harness-results.md](docs/harness-results.md)). Only numbers,
formulas, method and hashes go in; never images, saves, game text, record or
cell identifiers, or local paths. The harness that runs the experiments is
`tools/run_experiment.py` ([docs/harness.md](docs/harness.md)); its live runs,
like the packets', happen only on explicit request from the maintainer, and its
private inputs (record identifiers) stay under `build/`. A new experiment fixes
its design and decision rules in a committed document before its first run, as
[docs/m1.md](docs/m1.md) does.

## Measuring on Linux under Proton

The harness runs E1 on Linux under Proton (X11) with the Windows experiment
code; [docs/harness.md](docs/harness.md#linux-under-proton) has the setup and
the commands, and the first result matched Windows exactly
([results/e1-linux-proton-2026-12-12.json](results/e1-linux-proton-2026-12-12.json)).
What a measuring agent must know there:

- Steam Cloud brings the account owner's saves into the prefix's `Saves/`
  and may upload what is written there. Never open, load, copy, move or write
  anything in `Saves/`; the test save lives in a folder of its own named by
  `SLocalSavePath` in the prefix's `Fallout4Custom.ini`, and the harness
  refuses `Saves` or anything inside it.
- No app manifest of the game in the Steam library, so Steam never updates
  it; never create one, never press Play, Install or Update, never change
  Steam's settings.
- The game takes the pointer into its window and confines it. Nothing may
  depend on the pointer's position: the harness sends the title and menu
  keys on a timer (from 15 s after the game process appears, every 5 s, at
  most eight, Space and Return alternating, each held 0.35 s) and only logs
  where the pointer is.
- The way in is Space at the title prompt, Return on CONTINUE (highlighted
  first), Return on the confirmation; the save loads about a minute after the
  launch. Each key and fixed times until the load are captured as JPEG under
  the run folder; read those pictures before changing the key sequence.
- Only the harness starts the game (`proton run f4se_loader.exe`); never run
  `proton`, `wine` or the game by hand, and end only the game PID the harness
  recorded (`--recover` restores the files afterwards).
- A Proton result goes to `results/EXPERIMENT-linux-proton-DATE.json` with a
  platform naming Linux and Proton; `harness_result.py` refuses anything else.


## Measuring on macOS under Wine (Highball)

The same harness drives the game under Wine in a Highball bottle named `Games`
([docs/harness.md](docs/harness.md#macos-under-wine-highball)). What a
measuring agent must know there:

- `Saves/` in the documents folder holds the owner's own saves. Never open,
  load, copy, move or write anything there; the harness refuses it, hashes it
  before and after every run and fails the run if it changed. Pass
  `--local-save-path NAME` for the test save folder (the harness writes it into
  the journaled `Fallout4Custom.ini` for the run only).
- Windows Steam must already be running in the bottle; never log in, never
  touch its settings, store, Play, Install or Update.
- The Accessibility and Screen Recording permissions belong to the owner; the
  harness only reads them (`--preflight`) and refuses to launch without them.
  Never answer a permission prompt.
- Title and menu keys follow the Linux schedule (15 s, then every 5 s, at
  most eight, Space and Return alternating); the pointer is parked once before
  each key and its position never holds a key back. Pictures are JPEG.
- Only the harness starts the game; never run `wine` or the game by hand, and
  end only the game PID the harness recorded (`--recover` restores the files).
- A macOS result goes to `results/EXPERIMENT-macos-wine-DATE.json` with a
  platform naming macOS and Wine; it is a platform check and never changes a
  Windows verdict.
