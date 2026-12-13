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
| `E1` | Maximum health, action points and carry weight against level and attributes ([format](harness-results.md)). | `build/experiments/provenance.json` | Windows, macOS/Wine, Linux/Proton |
| `E2` | Health lost in short combat windows at four damage resistances. | `provenance.json`, `e2.json`, `e2.sequence.txt` | Windows, macOS/Wine |
| `M1` | Player ground speed, standing jump, camera at rest ([m1.md](m1.md)). | none | Windows only |
| `JUMP` | A situation file as console commands (a test aid): the place and the forced stages, then read-outs ([below](#jump-a-situation-file-as-a-console-batch)). | `--situation FILE` and `--load-order FILE` under `build/` | Windows, macOS/Wine |
| `AV1` | Level, XP and actor values through the probe and the snapshots, in two parts ([av1.md](av1.md)). | `build/experiments/av1.json`, `--probe` | Windows |
| `IT1` | Leveled-list draws, start inventories, the item natives and encumbrance through the probe, the snapshots and node dumps, in a pilot and two parts ([it1.md](it1.md)). | `build/experiments/it1.json`, `--probe` | Windows |
| `C1` | Nine condition functions read two ways (the console's own evaluation into a scratch global, and the Papyrus native of the same meaning), and three of IT1's open cases, in a pilot and two parts ([c1.md](c1.md)). | `build/experiments/c1.json`, `--probe` | Windows |
| `AL1` | Quest alias fills read in a new game (references and collections), and twin leveled lists drawn with and without the epic-chance global, in a pilot and two parts ([al1.md](al1.md)). | `build/experiments/al1.json`, `--probe` | Windows |
| `DM1` | Hits counted one by one by hit events (our second script, `osp_hits`, attached to the player by the console), their health losses at many weapons and resistances, armour, death, `Kill`, IsDead at start, the events' order and placed actors' derived values, in a pilot and two parts ([dm1.md](dm1.md)). | `build/experiments/dm1.json`, `--probe` (with `osp_hits.pex` beside it) | Windows |
| `AM1` | The ammunition that comes with a weapon (given to a container, to the player and to a placed actor, drawn from a list, and in placed actors' and containers' start inventories), and use-all lists with a maximum count whose entries may give nothing, and a list global that is not constant, in a pilot and two parts ([am1.md](am1.md)). | `build/experiments/am1.json`, `--probe` | Windows |
| `EF1` | Effects of the game's own items and spells on the player, applied by the probe (consumed, cast, added, removed, dispelled; perks added and removed) and read by the probe and the console's condition functions: rates, instants, layers, signs, durations at two timescales, stacking, conditions at the start, AddSpell, rads against health, start spells and addiction, in a pilot and two parts (design 2 after the pilot) ([ef1.md](ef1.md)). | `build/experiments/ef1.json`, `--probe` (with `osp_hits.pex` beside it) | Windows |
| `PK1` | The game's own perks, given and taken by the probe and by the console (on the player and on a placed actor) and read by the probe and the console's condition functions: requirements, abilities (archetypes 0 and 34, held and removed), function 277, the XP reward, a consumed item's magnitude and duration, functions 1, 2, 3, 13 and 14, the order of entries, tabs run on 0, rank, damage taken and dealt and their sites, in a pilot and three parts ([pk1.md](pk1.md)). | `build/experiments/pk1.json`, `--probe` (with `osp_hits.pex` beside it) | Windows |
| `CF1` | Confirmation batch 1: functions 359, 73 and 560 with HasKeyword on the base, relative levels, and the player's energy shots, at points no earlier run read, against predictions fixed before the run ([cf1.md](cf1.md), [cf1-preregistration.md](cf1-preregistration.md)). | `build/experiments/cf1.json` (its SHA-256 pinned), `--probe` (part B: with `osp_hits.pex` beside it) | Windows; part A also macOS/Wine |
| `CF2` | Confirmation batch 2: containers never opened (fixed entries only, and persistent ones with leveled lists), weapons given directly 1 and 3 units, and use-all lists with a maximum count, at points no earlier run read, against predictions fixed before the run ([cf2.md](cf2.md), [cf2-preregistration.md](cf2-preregistration.md)). | `build/experiments/cf2.json` (its SHA-256 pinned), `--probe` | Windows; part A also macOS/Wine |
| `CF3` | Confirmation batch 3: the walk and run ground speeds in four key directions and the camera at rest, predicted from M1 at new points; the drop from rest, the jump, the start of a hold, a diagonal and sneaking measured with their analysis fixed first ([cf3.md](cf3.md), [cf3-preregistration.md](cf3-preregistration.md)). The drops close the console without the usual pause after its key (`quick_close`). | none (the pre-registration's SHA-256 pinned) | Windows |
| `CF4` | Confirmation batch 4: the dead-at-start flag and the addiction odds predicted at new points; the current location after a cell load and the sums of containers never opened with leveled lists measured for the first time with their criteria fixed beforehand ([cf4.md](cf4.md), [cf4-preregistration.md](cf4-preregistration.md)) |
| `CF5` | Confirmation batch 5: the current location after a cell load (refuted), containers with leveled lists read where they stand (vendor chests included) and in loaded cells, the diagonal and sneaking speeds (confirmed), each `observed` after CF3 or CF4, predicted at new points ([cf5.md](cf5.md), [cf5-preregistration.md](cf5-preregistration.md)) |
| `CF6` | Confirmation batch 6: the perk rank rule PK1 left unjudged, decided on the hits of five shots a point (confirmed), and one removal (confirmed: the whole perk goes) (part A); a first measurement of what a never-opened container's record fixes against what is drawn for it, by reads where it stands (kept within a run: confirmed) and placed copies of its base (inconclusive: the copies' negative form IDs were not parsed; repaired after the run) (part B) ([cf6.md](cf6.md), [cf6-preregistration.md](cf6-preregistration.md)) |
| `CF7` | Confirmation batch 7: nine rules EX1 supported on macOS (initial enable flags, enable-parent chains, globals, placed positions) read at new points by RefInfo and GlobalValue (all nine confirmed) (part A, reads only); three of CF6's container readings judged for the first time on placed copies of new bases (the draw per reference and the fixed-only sums confirmed; the listing refuted: copies of weapon holders also list their weapons' ammunition) (part B) ([cf7.md](cf7.md), [cf7-preregistration.md](cf7-preregistration.md)) |
| `TP` | The test profile on our quest lab test plugin: the smoke cell (part 0: the cell check, the activator with no model) and a first measurement of stage log entries, operator codes, OR groups, a global comparison, two condition functions, the repeat flag, the startup stage and fragment order (part 1), then a reference's own script entry, the alias quest, objectives and condition functions 56, 72 and 47 (part 2); on our walk gym, placements and rest heights (part W); on our talk stage, a smoke of its actor, hello, scenes and greeting (part T); on our cell check plugin, why the player does not rest (part C); at best `observed` ([test-profile.md](test-profile.md), [tp.md](tp.md), [tp1-protocol.md](tp1-protocol.md), [tp2-protocol.md](tp2-protocol.md), [tp4-protocol.md](tp4-protocol.md), [tp5-protocol.md](tp5-protocol.md), [tp7-protocol.md](tp7-protocol.md), [tp8-protocol.md](tp8-protocol.md), [tp9-protocol.md](tp9-protocol.md), [tp10-protocol.md](tp10-protocol.md)) |
| `CF8` | Confirmation batch 8: the land readings EX1 supported (the engine's height decode against every alternative family, the quads' south-west to north-east split, GetParentCell at cell borders), at new points in two launches, the tour in each order (parts AT and AU, cell loads and console positions); CF7's two observed container readings at new bases (part B, placed copies) ([cf8.md](cf8.md), [cf8-preregistration.md](cf8-preregistration.md)) |
| `CF9` | Confirmation batch 9: children whose own initially-disabled flag says disabled while their enable chain says enabled (part O, cell loads and console toggles); reference aliases filled from one location-ref row, globals set and read back, and console toggles of enable parents reaching their children, three rules EX1 supported on macOS, at new points (part X) ([cf9.md](cf9.md), [cf9-preregistration.md](cf9-preregistration.md)) |
| `CF10` | Confirmation batch 10: placed actors read loaded after a move (attributes, level, action points, health, default outfit worn; part A) and one cell's leveled actors over several launches (entry level and outfit chance lists; part B), EX1's B2L and B6M readings that macOS and Linux supported alike, at new points ([cf10.md](cf10.md), [cf10-preregistration.md](cf10-preregistration.md)) |
| `CF12` | Confirmation batch 12: condition functions read by the console into the scratch global (C1's route: actor value, cell, sex, faction, reference base, global, location, keyword) and the records a reference answers from (keywords, base object), at subjects no earlier input named, one launch ([cf12.md](cf12.md), [cf12-preregistration.md](cf12-preregistration.md)) |
| `CF13` | Confirmation batch 13: AV1's, E1's and EF1's routes at new bases, items, spells, values and levels: unlisted actor values' defaults, relative levels, Change and RewardXP, derived values above level 50 and attribute 10 (part V); an instant entry's layer on the body conditions, an ability, two items of one magic effect, effects on another actor, addiction cycles from the cure (part E) ([cf13.md](cf13.md), [cf13-preregistration.md](cf13-preregistration.md)) |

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
- A save folder of your own: the harness follows `sLocalSavePath`
  of `Fallout4Custom.ini` (`--saves-dir` overrides it) and hashes and loads only
  that folder; on Linux and macOS it refuses `Saves` itself, and on macOS
  `--local-save-path NAME` sets the folder for the run only
  ([below](#macos-under-wine-highball)). E1 needs its newest save to be level 1
  (`setlevel` cannot lower a level).
- Windows: the logged-in desktop session (for example a scheduled task with
  the interactive user's principal; SSH sessions are refused), 120 s without
  keyboard or mouse input, no error-reporting window. macOS/Wine (Highball):
  the Accessibility and Screen Recording permissions (never requested by the
  harness), Windows Steam open in the same bottle, 120 s of input idle.
  Linux/Proton: the logged-in X11 session's `DISPLAY` and
  `XAUTHORITY`, `xdotool`, the Linux Steam client running, no app manifest of
  the game in the Steam library, 120 s of input idle ([below](#linux-under-proton)).
- Python 3.9+ (standard library only for the harness itself).

## Commands

```sh
python3 tools/run_experiment.py SMOKE --dry-run      # reads only; prints the plan
python3 tools/run_experiment.py SMOKE
python3 tools/run_experiment.py --validate-burst     # two fresh sessions; proof under build/experiments
python3 tools/run_experiment.py E1                   # refused without a matching proof
python3 tools/run_experiment.py E2
python3 tools/run_experiment.py M1                   # Windows only; --m1-design 1 reruns version 1
python3 tools/run_experiment.py JUMP --situation build/jump/S.situation --load-order build/jump/order.json --probe build/probe/osp_probe.pex
python3 tools/run_experiment.py JUMP ... --jump-from-menu   # no save: the cell from the main menu
python3 tools/run_experiment.py AV1 --av1-part A --probe build/probe/osp_probe.pex   # then --av1-part B
python3 tools/run_experiment.py IT1 --it1-part P --probe build/probe/osp_probe.pex   # then A, then B
python3 tools/run_experiment.py C1 --c1-part P --probe build/probe/osp_probe.pex    # then A, then B
python3 tools/run_experiment.py AL1 --al1-part P --probe build/probe/osp_probe.pex  # then A, then B (P and A: a new game)
python3 tools/run_experiment.py DM1 --dm1-part P --probe build/probe/osp_probe.pex  # then A, then B; osp_hits.pex beside the probe
python3 tools/run_experiment.py AM1 --am1-part P --probe build/probe/osp_probe.pex  # then A, then B
python3 tools/run_experiment.py EF1 --ef1-part P --probe build/probe/osp_probe.pex  # then A, then B; osp_hits.pex beside the probe
python3 tools/run_experiment.py PK1 --pk1-part P --probe build/probe/osp_probe.pex  # then A, B, C; osp_hits.pex beside the probe
python3 tools/run_experiment.py CF1 --cf1-part A --probe build/probe/osp_probe.pex  # then B, osp_hits.pex beside the probe
python3 tools/run_experiment.py CF2 --cf2-part A --probe build/probe/osp_probe.pex  # then B
python3 tools/run_experiment.py CF3
python3 tools/run_experiment.py CF4 --cf4-part A --probe build/probe/osp_probe.pex  # then B (osp_hits.pex next to the probe)
python3 tools/run_experiment.py CF5 --cf5-part A --probe build/probe/osp_probe.pex  # then --cf5-part B (no probe)
python3 tools/run_experiment.py CF6 --cf6-part A --probe build/probe/osp_probe.pex  # then B (part A: osp_hits.pex next to the probe)
python3 tools/run_experiment.py CF7 --cf7-part A --probe build/probe/osp_probe.pex  # then B
python3 tools/run_experiment.py --test-profile-baseline  # once, with no test file present: the plugin list's SHA-256
python3 tools/run_experiment.py TP --profile test --tp-part 0 --probe build/probe/osp_probe.pex --test-plugin build/tp/PLUGIN --test-plugin-sha256 SHA --test-plugin-index N  # then --tp-part 1, and 2 (TP2); the walk gym: --tp-part W; the talk stage: --tp-part T; the cell check plugin: --tp-part C
python3 tools/run_experiment.py CF8 --cf8-part AT --probe build/probe/osp_probe.pex  # AU in a second launch; B
python3 tools/run_experiment.py CF9 --cf9-part O --probe build/probe/osp_probe.pex  # then X
python3 tools/run_experiment.py CF10 --cf10-part A --probe build/probe/osp_probe.pex  # then B, once per launch
python3 tools/run_experiment.py CF12 --cf12-part A --probe build/probe/osp_probe.pex  # one launch
python3 tools/run_experiment.py CF13 --cf13-part V --probe build/probe/osp_probe.pex  # then E (the hit counter beside the probe)
python3 tools/situation.py batch FILE [--load-order FILE]  # prints the sequence; reads only
python3 tools/run_experiment.py --recover RUN        # restore files after a killed run; launches nothing
```

macOS additionally takes `--input-source com.apple.keylayout.US
--console-keycode 50` on a non-US keyboard, and `--local-save-path NAME`
(required unless `sLocalSavePath` already names a test folder). Any platform
takes `--expect-player FILE`, a ready snapshot under `build/` of a run that
loaded the intended save: the run stops at its own ready snapshot, before any
change is sent, when the player's level or base actor values differ. Runs land in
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
  recorded, and an Alt tap sent to take the front back is logged
  (`front_regained`).
- **A silent probe.** A probe batch ends with the probe's `Mark`, whose line
  the probe writes at once. Before every batch the harness reads the probe's
  user log (read only) for the marks of the probe batches sent two or more
  batches earlier, waiting up to `MARK_GRACE_SECONDS` (30 s); a mark still
  missing stops the run at once with `probe silent: mark ...` and nothing more
  is sent. A game menu over the world stops script calls, and a console key
  the game missed sends a batch's text into the world: both silence the probe.
  Replayed over the 54 Windows runs kept on the Mac, it never stops a run whose
  marks all answered, and stops the four runs whose probe went quiet (CF13 part
  E's first run would have stopped 16 minutes earlier).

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
| `ioreg` HIDIdleTime | `GetLastInputInfo`, with the own-input ledger on its input tick (below) |
| Problem Reporter | a visible `WerFault.exe` window blocks the launch |
| Accessibility permission | an interactive desktop (session other than 0 and `OpenInputDesktop`) |
| SIGTERM/SIGKILL | `WM_CLOSE`, then `TerminateProcess` of the owned PID |
| `screencapture` | GDI capture of the game's client area to PNG |

Windows timeouts are longer (SMOKE: start 120 s, work 300 s; others: start
300 s, snapshot 60 s). Text keys are held 0.08 s, the console key 0.15 s.

The 120 s idle guard counts a person's input only on Windows too (2026-12-13).
Keys sent with `SendInput` move `GetLastInputInfo` like a person's, and nothing
in that call tells them apart; a low-level keyboard hook sees an injected
flag, but only while it runs (not for the minutes before a launch) and for
every key a person types as well, so the harness does not install one. It
keeps the macOS ledger (`build/own-input.json`) on the input tick itself:
before each burst of its own input (one console command, a key hold, a menu
key, a pointer park, the Caps Lock restore) it reads `dwTime` and
`GetTickCount`; after the burst and a 0.05 s settle it records `dwTime`, the
tick of the burst's last event. While `dwTime` has not moved since (250 ms of
slack for an event of the burst still in flight), the chain of its own input
goes on and a person's idle time is the time since the chain started plus the
idle time read then; any later input, a wrapped or restarted tick, a wall clock
that disagrees with the tick or a broken ledger give `GetLastInputInfo`'s own
idle time. The launch guard and the wait between sessions use it, and
`--preflight` prints `idle_seconds` and `person_idle_seconds`. A session kit
that waits for idle before each step reads the same ledger of the repository it
runs.

The load through the main menu on Windows. Until 2026-12-12 the harness
pressed Return every 3 s, with no limit, until the save had loaded. CF1's
part B (2026-12-12) started right after part A in the same session: the main
menu came up with another item highlighted, Return opened it (the credits)
instead of CONTINUE, and the run timed out on it; part A, minutes before,
loaded normally. Return acts on the menu item under the pointer when the
pointer rests on one (seen under Proton the same day), and a game that has
run leaves the pointer where it held it. So on Windows the title and menu
keys follow the Linux schedule (below; the same constants): 15 s after the
game process is found, then every 5 s, at most eight: Space first, then Return and Space alternating, each held
0.15 s. Before each key the pointer is put (`SetCursorPos`) on a neutral
point of the game window's client area, three quarters across and down
(scenery to the right of and below the menu list); where it ends up
(`GetCursorPos`) is logged and never stops the key. The only guards are the
owned game and its window in front. After the eighth key the harness
presses nothing more and waits for the load until the timeout, so a wrong
menu screen is left as it is. Each key is logged (`title_key`: the key, the
target, the pointer before and after, the front PID, the idle time). CF1's
part B ran so the same evening: the first key found the pointer over the
left of the window, moved it, and the save loaded after the sixth key.

## Linux under Proton

`tools/linux_desktop.py` is the boundary for the game under Proton on an X11
session (`LINUX` in the harness); the experiment logic is the same code. It
was written after two live sessions (2026-12-12, Ubuntu 24.04, Proton 7.0,
DXVK 1.10.3) in which `proton run f4se_loader.exe` from the game folder reached
the main menu with F4SE and this plugin loaded. On the same day the burst
validation and E1 ran clean under Proton (44 of 44 points, three launches, no
retry) and gave the Windows numbers exactly
([e1-linux-proton-2026-12-12.json](../results/e1-linux-proton-2026-12-12.json)).
E2 (twice), AV1 parts A and B, C1 part C, AM1 parts A and B, PK1 parts A, B
and C, CF1 part A, CF2 part A and CF4 parts A and B followed on 2026-12-12 and 13; what they did and did not establish is in
[results/README.md](../results/README.md). The other experiments and parts
share the code and have not been run there yet.

Which bench decides: the Linux and Mac benches may run first measurements and
explorations as well as repeats, but what they find is at best `observed`,
labelled by platform, and only generates hypotheses. Every confirmation that
changes a verdict of the engine's registry runs on the Windows bench.

`--diagnostic-captures TAG,...` (any platform, at most 12 snapshot tags of the
plan) pictures the screen right after each named snapshot, while the console
is open and the world paused, and logs `diagnostic_capture`; the plan's
experiment, steps and waits are unchanged, so the run still repeats the
published one. It is a diagnostic outside the design (first use: E2's
resistance-0 profile under Proton).

| Windows | Linux |
| --- | --- |
| `f4se_loader.exe` started directly | `proton run f4se_loader.exe` from the game folder, with `STEAM_COMPAT_CLIENT_INSTALL_PATH`, `STEAM_COMPAT_DATA_PATH` (app 377160), `SteamAppId`, `SteamGameId`, `PROTON_LOG=1`, and `PROTON_USE_WINED3D` removed; Proton's log, the DXVK logs and state cache and the shader caches go to `build/proton/` (`--proton-logs`), never the game folder |
| Toolhelp, `QueryFullProcessImageNameW`, `GetProcessTimes` | `/proc`: command line, `comm` (Wine sets it to `Fallout4.exe`), start time in ticks after boot; the run's `OSP_MEASURE_RUN` in the game's environment is recorded, and a process carrying another run's value is never adopted |
| `SetForegroundWindow`, `GetForegroundWindow` | `xdotool search --onlyvisible --pid`, `windowactivate`, `getactivewindow getwindowpid` (Wine sets `_NET_WM_PID`), checked before every key |
| `SendInput` set-1 scancodes | held X key codes through XTEST: the same physical keys (set-1 scancode plus 8 on an evdev X server); console key 49, Return 36, left Shift 50 |
| `GetLastInputInfo` | the MIT-SCREEN-SAVER idle time |
| a `WerFault.exe` window | a `winedbg` process (Wine's crash dialog) |
| `WM_CLOSE`, then `TerminateProcess` | SIGTERM, then SIGKILL, of the owned PID only (as on macOS); the `proton` launcher is waited for (30 s), never signalled |
| GDI capture to PNG | ImageMagick `import` of the game window to JPEG (quality 80), same name with `.jpg` |

Linux-only guards: `--documents` (default the prefix's
`Documents/My Games/Fallout4`) must lie inside the Proton prefix; the save
folder follows `sLocalSavePath` as on Windows and is refused when it is
`Saves` or inside it (Steam Cloud syncs that folder); the launch is refused
while the Steam library holds an app manifest of the game (Steam could update
it); the game folder's file list (sizes and times) is taken before the run and
must be the same after the restoration. Timeouts are the Windows ones; text
keys are held 0.1 s. M1 and IT1 part B (key holds) stay Windows-only.

Input devices: keys a person types reach the game like the harness's own, and
the X idle time cannot tell them apart (XTEST input resets it too). The kernel's
input device list (`/proc/bus/input/devices`, read only) is taken at the start
(`input_devices` in `harness.jsonl`) and read again at most once a second while
the harness waits, before each step and at the end. Each device plugged in or
out logs `input_device_added` or `input_device_removed` with its name, physical
and sysfs paths and the UTC time, and `result.json` gets
`human_input_suspected: true` with the list of changes
(`input_device_changes`; `input_devices_watched` says whether the list could be
read). The run goes on and the game is never stopped for it; a keyboard left
plugged in for the whole run is listed at the start but not flagged.
`harness_result.py build` refuses a flagged run, or a set of parts with one
flagged, unless `--accept-human-input REASON` names why the numbers still hold;
the reason goes into the summary as `human_input_override`.

The load through the main menu under Proton. The first E1 attempt
(2026-12-12) waited 300 s twice with no load: the plugin received no load
message. Two diagnostic launches then showed that the game takes the pointer
into its own window when it starts and confines it to part of the window (it
could not pass screen x 785 nor go above y 167), and that the title prompt
("press any button") is up about 20 s after the start. Both diagnostics were
lost to a harness guard that held menu keys back over the pointer position;
no such guard exists now. On Linux the title and menu keys start 15 s after
the game process is found and follow every 5 s, at most eight: Space first,
then Return and Space alternating, each held 0.35 s (a held Space passed the
title prompt live, a held Return confirmed a menu dialog, an instantaneous
Return did nothing). Before each key the pointer is moved towards a neutral
point of the window (three quarters across and down, scenery to the right of
the menu list); where it ends up is logged and never stops the key. The only
guards are the owned game and its window in front. After the eighth key the
harness presses nothing more and keeps capturing until the timeout, so a
wrong menu screen is pictured rather than pressed through. Each key is
logged (`title_key`: the key, the pointer before and after, the front PID,
the idle time). Until the save has loaded, the game window is captured 1.5 s
after each key (`key-NN.jpg`), at fixed times after the game process is
found (10 s to 600 s, `load-NNNs.jpg`) and once more at a failure, before the
game is stopped: JPEG files under the run folder's `captures/`, each logged
(`screen_capture`) with the front PID, the idle time, the pointer and
whether it lies over the game. After `qqq` the game's exit is awaited 30 s
(10 s on Windows).

What the screen showed in the runs that loaded (2026-12-12, window 960x540,
borderless): an intro logo about 10 s after the start, the title
prompt by about 20 s; a held Space leaves it for the main menu, whose first
entry is CONTINUE (shown only when the save folder holds a save) and is
highlighted; Return on it opens a confirmation inside the menu (Return to
confirm, Esc to cancel), a Space there changes nothing, and Return confirms;
the save then loads, 48 to 64 s after the launch. A run usually sends four
to seven keys; those after the load starts land on the loading screen and do
nothing.

### Preparing a Linux machine

What the runs of 2026-12-12 had in place, and why:

- **An X11 session** of the logged-in user (not Wayland): the harness takes
  its `DISPLAY` and `XAUTHORITY` (with GDM, `/run/user/UID/gdm/Xauthority`),
  and needs `xdotool`, ImageMagick's `import` and the X libraries `libXtst`
  (XTEST keys) and `libXss` (idle time). `tools/run_experiment.py --preflight`
  prints what it found, the idle time and the pointer.
- **Steam for Linux** running and logged in, with the game folder under the
  Steam library's `steamapps/common/Fallout 4/` and its Proton prefix under
  `steamapps/compatdata/377160/`. **No app manifest** of the game
  (`appmanifest_377160.acf`) in the library: without one Steam does not
  update the game, which must stay at 1.10.163; the harness refuses to launch
  while one exists. Never create one, and never press Play or Update.
- **F4SE 0.6.23** in the game folder and `osp_measure.dll` in
  `Data/F4SE/Plugins/`, the same bytes as `build/osp_measure.dll`, as on
  Windows.
- **A save folder of your own.** Steam Cloud downloads the account's saves
  into the prefix's `Documents/My Games/Fallout4/Saves/` and may upload what
  is written there, so a test save must never go there and a run must never
  load from there. Set `SLocalSavePath=SavesTesteOSP\` (any folder name of
  your own, with the trailing backslash) under `[General]` in the prefix's
  `Fallout4Custom.ini`; the game reads and creates that folder under Proton.
  Put the test save and its `.f4se` co-save there. The harness follows that
  setting and refuses `Saves` or any folder inside it. Use a save whose
  plugin list equals the `Data` folder's plugins, so the load raises no
  missing-content prompt.
- **The pointer.** The game takes the X pointer into its own window and
  confines it there; nothing needs setting, and no step depends on where the
  pointer ends up.
- **Idle and the screen.** The harness waits for 120 s without keyboard or
  mouse input before a launch. A desktop that blanks its screen after a
  shorter idle time cannot run it; the measured one blanked after 300 s, so
  the person running it woke the screen with one pointer move, waited 120 s
  and started the command. In the runs the harness's own keys came often
  enough to keep the screen on. Nobody may use the machine while a run is going.
- **Python.** The harness and analyses need only the standard library; a
  virtual environment works if it is called by its path rather than
  activated, so the `python3` that Proton's script finds on `PATH` stays the
  system one.
- Keys go by physical key code, not by the keyboard layout (the runs used a
  Brazilian layout).

The commands are the Windows ones, run from the logged-in desktop's shell
(or with its `DISPLAY` and `XAUTHORITY` exported):

```sh
python3 tools/run_experiment.py --preflight          # trusted, idle time, pointer
python3 tools/run_experiment.py E1 --validate-burst --dry-run   # command ends in: run f4se_loader.exe
python3 tools/run_experiment.py --validate-burst --run-timeout 900
python3 tools/run_experiment.py E1 --run-timeout 900
python3 tools/harness_result.py build RUN --platform "Ubuntu 24.04 (Linux), Proton 7.0" \
    --harness-commit COMMIT --date DATE --out results/e1-linux-proton-DATE.json
```

`harness_result.py` refuses a run made under Proton unless `--platform` names
both Linux and Proton and the file name holds `-linux-proton-`, so such a
result can never pass for the Windows bench. After a harness command that
ended without its own restoration (the shell killed, the machine stopped),
`python3 tools/run_experiment.py --recover RUN`, with no game running, puts
back what that run wrote.

## macOS under Wine (Highball)

The macOS boundary is the part of `tools/run_experiment.py` that runs when
neither `WINDOWS` nor `LINUX` holds: the game under Wine in a Highball bottle
named `Games`, started as `wine f4se_loader.exe` with the environment of
Highball's latest launch log. E1 and E2 ran there in November 2026 with an
earlier plugin build (unpublished, [results/README.md](../results/README.md));
on 2026-12-12 it was brought to the Windows and Linux rules below. On
2026-12-13 this version ran SMOKE, E2, CF1 part A and CF2 part A on a MacBook
(Apple M5, macOS 26.6, Highball's Wine 10.0 engine, DXVK) in one session of
63 minutes: four launches, no retry, every save and file check unchanged.
E2 at R = 0 came out as on Windows (14 of 20 windows with a loss, 6.6 per hit;
Proton showed none), every E2 loss value and every CF1 part A value equals the
Windows run's to the last bit, and CF2 part A differs only where Windows and
Linux also differ from run to run ([results/README.md](../results/README.md)).
Timing was not compared, and the other experiments have not run here. A result
from it is a platform check, published as
`results/EXPERIMENT-macos-wine-DATE.json` with a platform naming macOS and
Wine (`harness_result.py` refuses anything else); it never changes a verdict
from the Windows bench.

| Windows | macOS |
| --- | --- |
| `f4se_loader.exe` started directly | Highball's Wine binary runs `f4se_loader.exe` from the game folder, with the launch log's environment |
| Toolhelp and process times | `ps`; the run's `OSP_MEASURE_RUN` recorded as on the other platforms |
| `SetForegroundWindow`, `GetForegroundWindow` | AppKit activation and `lsappinfo` front PID, checked before every key |
| `SendInput` set-1 scancodes | held CGEvent virtual key codes (ANSI layout: Space 49, Return 36, console 50 with the U.S. input source) |
| `GetLastInputInfo` | `HIDIdleTime` of `ioreg`; the launch is refused under 120 s |
| a `WerFault.exe` window | a Problem Reporter window in front |
| GDI capture to PNG | `screencapture -t jpg` of the game window's region (from System Events), same name with `.jpg`; refused, and the launch with it, without the Screen Recording permission, which is only read (`CGPreflightScreenCaptureAccess`) |

What changed on 2026-12-12, from the Linux and Windows sessions of that day:

- Title and menu keys on the same schedule as Linux: the first 15 s after
  the game process is found, then one every 5 s, at most eight, Space first
  and then Return and Space alternating, each held 0.35 s. Before each key the
  pointer is moved once to three quarters across and down the game window;
  where it ends up is logged and never holds a key back. Until then macOS
  pressed Return every 3 s with no limit.
- JPEG pictures 1.5 s after each of the first thirty keys, at 10 s to 600 s
  after the game process is found until the load, and at a failure, under the
  run's `captures/`, as on Linux.
- The save folder is never `Saves`, which holds the account owner's own
  saves. `--local-save-path NAME` (a letter, then letters, digits or
  underscores, at most 32) writes `sLocalSavePath=NAME\` into the journaled
  `Fallout4Custom.ini` for the run only. The owner's `Saves` folder is hashed
  before and after the run and its sizes and times are checked at every
  capture; the run folder gets only its file count and one digest
  (`owner-saves-before.json`, `owner-saves-after.json`), and any difference
  fails the run with nothing restored or removed.
- The game folder is listed before and after the run (as on Linux); any
  difference is a cleanup error.
- A save loaded again during the run stops every experiment but JUMP before
  its next command, as probe experiments already did on every platform.
- A `f4se_loader.exe` process already running refuses the launch, and the
  harness waits 30 s (not 10) for the game to end after `qqq`.
- `--preflight` prints `trusted` (Accessibility), `screen_capture`,
  `idle_seconds` and `person_idle_seconds`, and fails without either
  permission.
- The 120 s idle guard counts a person's input only (2026-12-13). The
  harness's own keys and pointer moves reset `HIDIdleTime` like a person's, so
  each run used to wait two minutes after the last. Before each burst of its
  own input (one console command, one menu key, one pointer park) the harness
  reads `HIDIdleTime`; when it equals the time since its previous burst ended,
  nothing else came in between and the chain of its own input goes on,
  otherwise a new chain starts. `build/own-input.json` keeps the chain's start,
  the idle time read then and the end of the last burst. The guard then uses
  the time since the chain started plus that idle time, but only while
  `HIDIdleTime` still equals the time since the last burst (within 1.5 s);
  any other input since then, and any break in the chain, falls back to
  `HIDIdleTime` itself. Input during a burst, at most a few seconds, is
  counted as the harness's own.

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
analysis. Quest stages and objectives are read through the probe (below);
the console output file reader stays for a build that writes the file.

`--jump-from-menu` loads the cell by the startup console command
(`sStartingConsoleCommand`, journaled and restored like the other INI keys)
from the main menu, so no save is loaded. The game wrote no load or new-game
capture for that load (300 s, with and without the title key), so the run
presses no key, waits `--menu-load-seconds` (150) and goes on to the ready
capture; a save's load capture stops it before any jump command.

## JUMP read-outs through the probe

The console cannot hand its answers back on 1.10.163 (above), so a jump reads
the game through a script of ours instead: `papyrus/osp_probe.psc`, global
functions that each write one line to a user log of the game's script engine.
No plugin file, quest or property is involved, and nothing a jump's read-outs
call changes the game's state. AV1 ([av1.md](av1.md)) also calls the probe's
four functions that do (set, damage, restore and modify an actor value,
reward XP, place a disabled actor and delete it), in a session never saved.
IT1 ([it1.md](it1.md)) calls the probe's item functions, which add, remove,
drop and equip items and place and delete containers, in a session never
saved. C1 ([c1.md](c1.md)) also sets a scratch global and a faction rank from the
console, places actors with the console, and sets globals, a faction rank and
kills an actor through the probe, in a session never saved. AL1 ([al1.md](al1.md))
moves the player by the console, starts (and stops and starts) quests and draws
leveled lists into a placed container through the probe, in a session never saved. DM1 ([dm1.md](dm1.md))
installs a second script of ours, `osp_hits.pex`, beside the probe (journaled as
absent and removed the same way), attaches it to the player with the console's
`AttachPapyrusScript` (`player.aps osp_hits`, the only form the closed list
takes), and through the probe places, equips, sets, moves, hurts and kills
actors, dresses the player and fires a weapon from the player, in a session
never saved. AM1 ([am1.md](am1.md)) gives weapons to the player and to placed
actors and removes what they brought, places and deletes actors, and sets a
global through the probe and a constant one by the console, in a session never
saved. EF1 ([ef1.md](ef1.md)) installs `osp_hits.pex` as DM1 does and, through the
probe, has the player consume the game's own items, casts, adds, removes and
dispels the game's own spells, adds and removes the game's own perks, places an
actor disabled and deletes it; by the console it changes actor values, the
timescale and a global (set to a condition function's value), in a session never
saved. PK1 ([pk1.md](pk1.md)) installs `osp_hits.pex` as DM1 does and adds
and removes the game's own perks on the player and on a placed actor, by the
probe and by the console (`player.addperk`, `player.removeperk`, and `addperk`
or `removeperk` on the console's picked reference after `picklastref`); it
places, equips and engages actors and fires at a placed actor as DM1 does, and
by the console sets actor values and a global (set to `getvalue` or
`getbasevalue`), in a session never saved. CF1 ([cf1.md](cf1.md)) places
actors at the player by the console, and by the probe disabled and deleted; sets
the player's level and a global (set to a condition function's value) by the
console, and in part B does what DM1's part B does, in a session never saved. CF2
([cf2.md](cf2.md)) only reads containers and the player through the probe, and
in part B places a disabled empty container at the player, gives items into it
and deletes it (AM1's `Draws`), in a session never saved. CF4
([cf4.md](cf4.md)) loads listed interior places by the console, raises and
restores the player's health, reads actors, containers and the player through
the probe, and in part B attaches the hit counter and has the player consume
items and cures (EF1's `EfDose`), in a session never saved. CF5
([cf5.md](cf5.md)) in part A loads listed interior places by the console,
raises and restores the player's health and reads containers and the player
through the probe; in part B it sets the player's heading and holds movement,
Caps Lock and sneak keys as CF3 does; each in a session never saved. CF6
([cf6.md](cf6.md)) in part A does what PK1's part C does (a placed actor,
the player's shots, perks given and taken by the probe and the console); in
part B it reads containers and places copies of container bases at the
player, read and deleted by the probe; each in a session never saved. A
run that starts from a save and
reads through the probe (all of the above but JUMP) stops at the first snapshot
it did not ask for: a save loaded again (the player died and the game reloaded,
as in PK1's first pilot) drops the probe's script instance and log, so nothing
more is sent; the reason names the snapshot and the step. What exists on 1.10.163, and how we know:

| Piece | Exact name | Source |
| --- | --- | --- |
| Console command that calls a global script function | `CallGlobalFunction`, short `cgf`: `cgf "Script.Function" ARG...` (up to ten; strings quoted, numbers plain; the return value is discarded) | the game's own command table (the ready snapshot's `console_commands` lists both names); syntax from the public Creation Kit wiki page `CallGlobalFunction` |
| User log functions | `Debug.OpenUserLog(string)` and `Debug.TraceUser(string, string, int)` | public wiki, `Debug_Script`; live: the log appeared |
| Script log switches | `[Papyrus] bEnableLogging` and `bEnableTrace` (both `0` in the game's own INI) | the game's `Fallout4.ini`; public wiki, `INI_Settings_(Papyrus)` and `Enable_Debug_Logging` |
| Where the logs land | `Documents\My Games\Fallout4\Logs\Script\Papyrus.0.log`, and `...\Logs\Script\User\<name>.0.log` for a user log | public wiki, `Enable_Debug_Logging`; live: both files appeared there |
| A loose script found by the game | only when the scripts folder is among `[Archive] sResourceDataDirsFinal`; the game's own INI lists only `STRINGS\` | live: with the default the script log said it could not open the probe's class, and the same for the script extender's own new classes; with `STRINGS\, SCRIPTS\` the probe ran |

Signatures come from our own stubs in `papyrus/stubs/` (MIT, one public wiki
page per function, nothing from a vendor or script-extender source). The
compiler is Caprica 0.3.0 (MIT), outside this repository:

```bat
Caprica.exe -g fallout4 --ignorecwd -i "papyrus\stubs;papyrus" -o build\probe papyrus\osp_probe.psc
```

run from the repository root with `papyrus\` as the working folder, or with
absolute import folders (the source must sit in one of them). The compiled
`osp_probe.pex` is a build output under `build/`, never versioned.

A run: `python3 tools/run_experiment.py JUMP --situation S --load-order O
--probe build/probe/osp_probe.pex` (the probe is the default read-out;
`--readout console` keeps the console output file way, unused on this build).
The harness, for that run only and journaled like the other files:

- installs the probe as `Data\Scripts\osp_probe.pex` (refused when a file of
  that name is there), lists the scripts folder (name, size, SHA-256) before
  the launch (`scripts-before.json`) and after the restoration
  (`scripts-after.json`), and fails the run when the two differ;
- sets `bEnableLogging=1`, `bEnableTrace=1` and
  `sResourceDataDirsFinal=STRINGS\, SCRIPTS\` in `Fallout4Custom.ini`
  (restored byte for byte). The last one also lets the game load the script
  extender's loose scripts, which it skipped before: a condition of every
  probe run, recorded here;
- refuses to start when `Logs\Script` already holds a file (the game would
  rotate it); after the run copies the probe's log (`probe.log`) and the main
  script log (`papyrus.log`) into the run (raw, never published), removes each
  file the game wrote there by its exact path and the folders it made, and
  fails the run when `Logs\Script` is not back as found. A file the ending
  game still holds is tried again for up to 60 seconds once the game is gone
  (Windows reports a process ended while it still closes its files: a run whose
  game ended by itself left the folder so, 2026-12-13). `--recover` does the
  same for a killed run, and for a run whose files were restored but whose
  script log folder was not.

The sequence (`tools/situation.py`): the cell load and its wait; `Open` (the
run's log, `osp_<token>`) and a wait; every read once (tags `b0`, `b1`, ...)
and a `Mark`, then a wait while the world runs (5 s + 20 ms a call, at most a
minute: the calls queue in the script engine and run only after their batch,
while the console is closed); the changes; the `jumped` snapshot; every read
again (`a0`, ...) and a `Mark`, a wait; the `read` snapshot. `--trace-changes`
puts a read of the player, in a batch of its own between two waits, after
each change (`c0`, ...); `--position-order` (a permutation of `xyza`) and
`--extra-changes FILE` (closed-list commands put before the situation's
changes) are test aids for the start's position.

Each line is `osp TAG KIND VALUE...` or `osp TAG KIND none` (no form of that
kind for the plugin and ID given). Forms go in as the plugin file name and the
ID within it (decimal), so a quest named only by editor ID cannot be read
(`plugin:XXXXXXXX/EDITOR_ID` can); quest variables cannot be read at all (no
script function of the game reads one by name). Calls finish out of order and
the game keeps one spelling per string whatever its case (a tag `b4` came back
`B4`), so `tools/analyze_jump.py RUN` matches lines by tag without case and
writes, per read-out, the value before and after the changes (or null with
the reason), the traced positions, counts and the log's hash
(`analysis-jump.json`). `tools/analyze_jump.py compare RUN TIMELINE [--tsv
OUT]` sets the values after the changes beside the engine's at the end of its
jumped run (its `--timeline`): running, current stage, stage done and
objective displayed per quest, and the player's x, y and z; one row per
read-out and the counts.

The closed pattern of `cgf` (`JUMP_PATTERNS`) takes only the probe's own
functions, the run's log name, and then quoted plain names and decimal whole
numbers, as many as the function declares (`PROBE_ARITY`).

What the probe showed about the start's position (Windows machine,
2026-12-05, two traced runs, the private comparison situation): the first
position command after the cell load landed where it said; after the second
one the player stood at one fixed point with a fixed heading, the same to six
decimals in both orders and after a move to a marker first, a short way off a
piece of furniture the player is placed in at that start (its entry point, by
our reading). With waits between the commands, the ones after that landed
where they said; with all the commands in one batch (the default) the fixed
point and heading are what stays. A fixed point and heading, not a push out
of the geometry: the game's own behaviour, so the batch is unchanged. What
triggers it (the time passed or the second command) is not separated.

## Tests

`python3 tests/run_experiment_tests.py` (part of `make test`) runs every
harness test with the native libraries, subprocesses, launches and signals
blocked; the Windows tests replace the Win32 layer with a fake, and M1's test
runs a whole simulated session against a fake game. The Linux tests replace
`/proc` and X11 with a fake that also plays the game, and run E1's burst
validation, E1 itself, its analysis and its summary through the real console,
key and ownership code. It passes on macOS and on Windows (two POSIX-only tests
are skipped there).

## Left out of this repository

- The private-record generator and the E2 sequence generator built on it:
  they name game records and read the game's master file.
- E3 (the VATS indicator read from screenshots) and the setting and scale
  interventions: they need a private description of the game's interface and
  a local text-recognition reader, and they read game text from images.
