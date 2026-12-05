# Experiment harness

Original code is MIT OR Apache-2.0. `tools/run_experiment.py` starts the game,
loads the newest save of a test save folder through the main menu, types short
console batches, collects the plugin's snapshots and node dumps, closes the
game and puts every file it touched back. It is separate from the v9 packet
sequencer ([sequencer.md](sequencer.md)). A person starts it; it never saves
the game. Published results it produced: [results/README.md](../results/README.md).

| Experiment | What it measures | Private input | Platforms |
| --- | --- | --- | --- |
| `SMOKE` | Load, one full snapshot, quit. | none | Windows, macOS/Wine |
| `E1` | Maximum health, action points and carry weight against level and attributes ([format](harness-results.md)). | `build/experiments/provenance.json` | Windows, macOS/Wine |
| `E2` | Health lost in short combat windows at four damage resistances. | `provenance.json`, `e2.json`, `e2.sequence.txt` | Windows, macOS/Wine |
| `M1` | Player ground speed, standing jump, camera at rest ([m1.md](m1.md)). | none | Windows only |
| `JUMP` | A situation file as console commands (a test aid): the place and the forced stages, then read-outs ([below](#jump-a-situation-file-as-a-console-batch)). | `--situation FILE` and `--load-order FILE` under `build/` | Windows, macOS/Wine |

## What a run needs

- Fallout 4 1.10.163 with F4SE 0.6.23, started only through `f4se_loader.exe`
  (`--game-dir`, default the Steam folder); Steam already running.
- `osp_measure.dll` installed in `Data\F4SE\Plugins\` and the **same bytes** at
  `build/osp_measure.dll` in this tree: the harness refuses to launch when the
  two SHA-256 differ. Build it with `make F4SE_ROOT=...` (MinGW-w64; see
  [AGENTS.md](../AGENTS.md)) or copy the DLL you installed. The harness needs
  snapshot schema 4 with light capture and the `ospnodes` dumps: the v9 source
  here and the v8 build the published runs used (`30a15d92…`) share that code,
  and the v9 sequencer stays inactive while no packet is installed
  ([sequencer.md](sequencer.md#2-installing-a-packet)). Every recorded run so
  far used the v8 build; none has used a v9 build yet.
- A save folder of your own: on Windows the harness follows `sLocalSavePath`
  of `Fallout4Custom.ini` (`--saves-dir` overrides it) and hashes and loads only
  that folder. E1 needs its newest save to be level 1 (`setlevel` cannot lower
  a level).
- Windows: the logged-in desktop session (for example a scheduled task with
  the interactive user's principal; SSH sessions are refused), 120 s without
  keyboard or mouse input, no error-reporting window. macOS/Wine (Highball):
  the Accessibility permission, Windows Steam open in the same bottle, 120 s
  of input idle.
- Python 3.9+ (standard library only for the harness itself).

## Commands

```sh
python3 tools/run_experiment.py SMOKE --dry-run      # reads only; prints the plan
python3 tools/run_experiment.py SMOKE
python3 tools/run_experiment.py --validate-burst     # two fresh sessions; proof under build/experiments
python3 tools/run_experiment.py E1                   # refused without a matching proof
python3 tools/run_experiment.py E2
python3 tools/run_experiment.py M1                   # Windows only; --m1-design 1 reruns version 1
python3 tools/run_experiment.py JUMP --situation build/jump/S.situation --load-order build/jump/order.json
python3 tools/run_experiment.py JUMP ... --jump-from-menu   # no save: the cell from the main menu
python3 tools/situation.py batch FILE [--load-order FILE]  # prints the sequence; reads only
python3 tools/run_experiment.py --recover RUN        # restore files after a killed run; launches nothing
```

macOS additionally takes `--input-source com.apple.keylayout.US
--console-keycode 50` on a non-US keyboard. Runs land in
`build/experiment-runs/<experiment>-<token>/`, which Git ignores; each ends
with `result.json` and, for E1, E2 and M1, the analysis
(`analysis-<experiment>.json`), which can be rerun alone:
`python3 tools/analyze_m1.py RUN`.

## What it guarantees

- **Files.** Before the launch it journals the exact bytes, mode and times of
  `Fallout4Prefs.ini`, `Fallout4Custom.ini`, `control.tag` and every batch file
  it writes into the game folder; the INIs get audio muted, autosaves and
  save-on-quit off and `bAlwaysActive=1`; all of it is restored on any handled
  exit, and `--recover` restores only bytes the harness wrote.
- **Saves.** The save folder's inventory (size, time, SHA-256) is taken
  before and after and checked at every capture; a change fails the run
  without touching any save. No command in the closed list saves or loads
  (`tools/experiment_core.py`, `validate_command`).
- **Processes.** It adopts only the one new `Fallout4.exe` that started after
  its own launch, and ends only that process (`qqq`; then `WM_CLOSE` and
  `TerminateProcess` on Windows, or signals on macOS), with its identity
  rechecked before each step. Nothing is ever ended by name.
- **Keys.** Keys are held physical scancodes (`SendInput`, set 1) on Windows
  and held CGEvents on macOS, sent only while the owned game window is in
  front; a lost focus stops the run. On Windows the keyboard layout is only
  recorded.

## Private inputs

The repository names no game record. What E1 and E2 need is supplied by the
person who runs them, under `build/experiments/` (Git ignores `build/`):

- `provenance.json`, `actor_values`: for each of `strength`, `perception`,
  `endurance`, `charisma`, `intelligence`, `agility`, `luck`, `health`,
  `action_points`, `carry_weight`, `damage_resist`, an object with the actor
  value's `editor_id` (what the console accepts) and `form_id` (as the
  snapshot writes it). E1's analysis also reads `base_health` and
  `health_sources` (the health contributions stored in the game's player and
  race records) to compare the fitted constant with the data.
- E2 additionally: `e2.json` (name, the sequence file name, the screen-capture
  tags, resistance targets and windows per profile), `e2.sequence.txt` (one
  console command or directive per line: `wait MS`, `snapshot TAG`,
  `screenshot TAG`, `qqq`) and, in `provenance.json`, `weapon`, `armor`,
  `weapon_base_damage`, `weapon_damage_source`, `armor_legacy_rating`,
  `time_probe` and `restore_actor_values` (see `tools/analyze_e2.py`).

The generator that wrote these files for the published runs reads the game's
master file and names records, so it is not in this repository.

## Native Windows

`tools/windows_desktop.py` replaces the macOS desktop boundary with documented
Win32 calls only:

| macOS | Windows |
| --- | --- |
| `ps` command and start time | Toolhelp process list, `QueryFullProcessImageNameW`, `GetProcessTimes` |
| AppKit / System Events activation | `SetForegroundWindow` on a visible window of the owned PID, with thread attach and an Alt tap as fallbacks; `GetForegroundWindow` checked before every key |
| held CGEvent key codes | held `SendInput` set-1 scancodes (`KEYEVENTF_SCANCODE`); console key 0x29 (left of 1), Return 0x1C; M1 holds W (0x11), left Shift (0x2A, version 1), Space (0x39) and taps Caps Lock (0x3A, version 2; its Windows state, `GetKeyState`, is put back after the run) |
| `ioreg` HIDIdleTime | `GetLastInputInfo` |
| Problem Reporter | a visible `WerFault.exe` window blocks the launch |
| Accessibility permission | an interactive desktop (session other than 0 and `OpenInputDesktop`) |
| SIGTERM/SIGKILL | `WM_CLOSE`, then `TerminateProcess` of the owned PID |
| `screencapture` | GDI capture of the game's client area to PNG |

Windows timeouts are longer (SMOKE: start 120 s, work 300 s; others: start
300 s, snapshot 60 s). Text keys are held 0.08 s, the console key 0.15 s.

## JUMP: a situation file as a console batch

A situation file is the engine's format (osp-fo4, `spec/play.md`, Jumping to
a situation): a start, forced quest stages, items, actor values and the like,
and `read` lines. A jump is **a test aid, never game behaviour**, on both
sides. `tools/situation.py` turns the file into the harness sequence: the cell
load alone (`coc CELL_EDITOR_ID`), a wait, the changes in the file's order
(`player.setpos x/y/z`, `player.setangle z`, `setstage`, `additem`, `setav`,
`setlevel`, `moveto` plus `setpos`, `set GLOBAL to V`, `addperk`,
`addtofaction`, `lock`/`unlock`, `fw`, `set gamehour to H`) after a node dump
of the player, a wait, the `jumped` snapshot and a second node dump of the
player, the read-outs (`getstage`,
`getstagedone`, `getquestrunning`, `getobjectivedisplayed`,
`getobjectivecompleted`, `getvmquestvariable`, `getglobalvalue`, `getav`,
`player.getpos`, `player.getangle z`), the `read` snapshot and `qqq`. Records
are written as load-order form IDs from `--load-order` (a JSON object of
plugin file name to index; the run refuses to send any jump command when the
ready snapshot's plugins stand elsewhere), or by editor ID where the console
takes one. What the console cannot express (`seek`) is listed as not applied.
The console's angle is taken as `(90 - HEADING) mod 360` from the engine's
heading (0 along +X): an assumption, not measured.

Each kind the jump adds to the closed list is a full-match pattern
(`JUMP_PATTERNS` in `tools/experiment_core.py`): an editor ID or a form ID,
numbers, a closed set of words; never free text. `set` is a scripting keyword
the console takes outside the SDK command table, so the ready check does not
ask for it there.

The console output file (`scof`): the run names its own file
(`osp_<token>_console.txt`), journals it as absent in the game folder and the
documents folder, copies it into the run as `console.txt` (raw console text,
never published) and removes it in the restoration;
`tools/analyze_jump.py RUN` reads `>> NUMBER` value lines into
`analysis-jump.json` (numbers, method, counts and hashes only). **On the
Windows machine (2026-12-05) the game wrote no such file**: unquoted through
a batch file, typed, or quoted through a batch file, none appeared in either
folder (after the first, none anywhere on the system drive either), so no
console read-out is available there; the analysis says so (`console_file: null`). The position after the
jump is read the existing way instead: the third-person root's world
translation in the player's schema-1 node dumps (as M1 reads it),
`player_position_before_changes` and `player_position_after_jump` in the
analysis. Quest stages, objectives and
variables have no reading the existing way yet.

`--jump-from-menu` loads the cell by the startup console command
(`sStartingConsoleCommand`, journaled and restored like the other INI keys)
from the main menu, so no save is loaded. The game wrote no load or new-game
capture for that load (300 s, with and without the title key), so the run
presses no key, waits `--menu-load-seconds` (150) and goes on to the ready
capture; a save's load capture stops it before any jump command.

## Tests

`python3 tests/run_experiment_tests.py` (part of `make test`) runs every
harness test with the native libraries, subprocesses, launches and signals
blocked; the Windows tests replace the Win32 layer with a fake, and M1's test
runs a whole simulated session against a fake game. It passes on macOS and on
Windows (two POSIX-only tests are skipped there).

## Left out of this repository

- The private-record generator and the E2 sequence generator built on it:
  they name game records and read the game's master file.
- E3 (the VATS indicator read from screenshots) and the setting and scale
  interventions: they need a private description of the game's interface and
  a local text-recognition reader, and they read game text from images.
