# SPDX-License-Identifier: MIT OR Apache-2.0
"""The test profile (docs/test-profile.md): a test-only data plugin of our own, its loose scripts and the user's
plugin list, written for one run and put back; and the guards that keep the measurement profile byte-identical.

Pure file logic, no launch: run_experiment.py calls it. What it reads and writes:

- the game's `Data\\` top level (our plugin, `osp_test_*.esp`) and `Data\\Scripts\\` (our cell's scripts);
- the user's plugin list (`plugins.txt` in the local application data folder, outside the game folder): the exact
  bytes are journaled by the harness, the file is rewritten as those bytes plus `*PLUGIN` as the last line, and
  put back byte for byte;
- `build/test-profile/baseline.json`: the plugin list's SHA-256 (or its absence) recorded once with no test file
  present, which every later run compares with.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import time

# The third save folder: never the owner's `Saves`, never the measurement profile's test save folder.
TEST_SAVE_FOLDER = "OSPTestSaves"
# Our test plugins and the scripts of their cells (docs/test-plugin.md of the engine repository names them).
TEST_PLUGIN = re.compile(r"osp_test_[a-z0-9_]{1,40}\.esp")
TEST_PLUGIN_PREFIX = "osp_test_"
TEST_SCRIPT = re.compile(r"osp_[a-z0-9_]{1,48}")
# Our scripts of the measurement profile, which the test profile installs too (the probe and the hit counter).
PROBE_SCRIPTS = ("osp_probe", "osp_hits")
BASELINE = Path("build")/"test-profile"/"baseline.json"
PLUGINS_TXT = "plugins.txt"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def file_sha256(path):
    path = Path(path)
    return sha256(path.read_bytes()) if path.is_file() else None


# ------------------------------------------------------------------------------------------- the plugin list

def plugins_folder(local_app_data=None):
    """`%LOCALAPPDATA%\\Fallout4`, where the game keeps the user's plugin list (outside the game folder)."""
    base = local_app_data if local_app_data is not None else os.environ.get("LOCALAPPDATA")
    if not base:
        raise ValueError("the local application data folder is unknown (LOCALAPPDATA); pass --plugins-txt")
    return Path(base)/"Fallout4"


def find_plugins_txt(folder):
    """The plugin list in `folder`, whatever the case of its name (the bench's is `Plugins.txt`); a new
    `plugins.txt` path when there is none. Two files that differ only by case are refused."""
    folder = Path(folder)
    found = [p for p in folder.iterdir() if p.name.casefold() == PLUGINS_TXT] if folder.is_dir() else []
    if len(found) > 1:
        raise ValueError("two plugin lists that differ only by case in " + str(folder))
    return found[0] if found else folder/PLUGINS_TXT


def names_test_plugin(data):
    """Whether plugin-list bytes name any test plugin of ours (active or not)."""
    text = data.decode("latin-1").casefold()
    return TEST_PLUGIN_PREFIX in text


def with_test_plugin(original, plugin):
    """The plugin list for the run: the original bytes unchanged, then `*PLUGIN` as the last line (active), or one
    such line per plugin of a list, in its order. The newline is the file's own (CRLF when it has none). Refused when
    the original names a test plugin already."""
    plugins = [plugin] if isinstance(plugin, str) else list(plugin)
    if not plugins or any(not TEST_PLUGIN.fullmatch(p) for p in plugins) or len(set(plugins)) != len(plugins):
        raise ValueError("a test plugin is named osp_test_NAME.esp")
    if names_test_plugin(original):
        raise ValueError("the plugin list already names a test plugin; recover the last test run first")
    newline = b"\n" if b"\n" in original and b"\r\n" not in original else b"\r\n"
    body = original
    if body and not body.endswith(b"\n"):
        body += newline
    return body + b"".join(b"*" + p.encode("ascii") + newline for p in plugins)


# ------------------------------------------------------------------------------------------- the baseline

def read_baseline(root):
    path = Path(root)/BASELINE
    if not path.is_file():
        return None
    data = json.loads(path.read_text())
    if not isinstance(data, dict) or "plugins_txt_sha256" not in data:
        raise ValueError("build/test-profile/baseline.json is not a baseline")
    return data


def record_baseline(root, game_dir, plugins_txt):
    """Writes the baseline: the plugin list's SHA-256 (None: absent) and the names of the game's own plugin files,
    refused when a test file of ours is present or the list names one (that state is not the measurement install)."""
    problems = test_files(game_dir)
    data = Path(plugins_txt).read_bytes() if Path(plugins_txt).is_file() else None
    if data is not None and names_test_plugin(data):
        problems.append("the plugin list names a test plugin")
    if problems:
        raise RuntimeError("no baseline recorded: " + "; ".join(problems))
    record = dict(plugins_txt=str(plugins_txt), plugins_txt_sha256=None if data is None else sha256(data),
                  plugins_txt_bytes=None if data is None else len(data),
                  data_plugins=sorted(p.name for p in (Path(game_dir)/"Data").iterdir()
                                      if p.is_file() and p.suffix.casefold() in (".esm", ".esp", ".esl")),
                  recorded_utc=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    path = Path(root)/BASELINE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(record, indent=2) + "\n")
    return record


# ------------------------------------------------------------------------------------------- guards

def test_files(game_dir):
    """Test files of ours in the game: test plugins in `Data\\`, and any loose script of ours in `Data\\Scripts\\`
    (the probe's runs install theirs for the run only, so none stays between runs)."""
    data = Path(game_dir)/"Data"
    out = []
    if data.is_dir():
        out += ["test plugin in Data: " + p.name for p in sorted(data.iterdir())
                if p.name.casefold().startswith(TEST_PLUGIN_PREFIX)]
        scripts = data/"Scripts"
        if scripts.is_dir():
            out += ["script of ours in Data\\Scripts: " + p.name for p in sorted(scripts.iterdir())
                    if p.name.casefold().startswith("osp_")]
    return out


def unrestored_test_runs(output):
    """Test-profile run folders (T-*) whose journal was not restored: their files may still be in place."""
    out = []
    output = Path(output)
    if not output.is_dir():
        return out
    for run in sorted(output.glob("T-*")):
        journal = run/"originals"/"journal.json"
        try:
            restored = json.loads(journal.read_text()).get("restored") is True
        except (OSError, ValueError):
            continue  # a run that never journaled anything changed nothing
        if not restored:
            out.append(run.name)
    return out


def measurement_guard(game_dir, plugins_txt, root, output):
    """Problems that refuse a measurement-profile run: a test file of ours in the game, a plugin list that names a
    test plugin or differs from the recorded baseline, a test-profile run left unrestored. Empty when clean."""
    problems = test_files(game_dir)
    path = Path(plugins_txt) if plugins_txt is not None else None
    data = path.read_bytes() if path is not None and path.is_file() else None
    if data is not None and names_test_plugin(data):
        problems.append("the plugin list names a test plugin")
    baseline = read_baseline(root)
    if baseline is not None and path is not None:
        now = None if data is None else sha256(data)
        if now != baseline["plugins_txt_sha256"]:
            problems.append("the plugin list is not the recorded original (SHA-256 %s, baseline %s)"
                            % (now, baseline["plugins_txt_sha256"]))
    problems += ["test run not restored: " + name + " (run --recover on it first)" for name in unrestored_test_runs(output)]
    return problems


# ------------------------------------------------------------------------------------------- manifests

def top_listing(folder):
    """Files of a folder's top level: name -> [size, mtime_ns]; folders by name only (their times move when a
    file inside is added and removed)."""
    folder = Path(folder)
    out = {}
    if not folder.is_dir():
        return out
    for p in sorted(folder.iterdir()):
        if p.is_symlink():
            out[p.name] = "symlink"
        elif p.is_dir():
            out[p.name + "/"] = None
        else:
            st = p.stat()
            out[p.name] = [st.st_size, st.st_mtime_ns]
    return out


def folder_files(folder):
    """Every file of a folder's top level with its size and SHA-256 (the plugin list's folder: a few small files)."""
    folder = Path(folder)
    if not folder.is_dir():
        return {}
    return {p.name: [p.stat().st_size, sha256(p.read_bytes())] for p in sorted(folder.iterdir()) if p.is_file()}


def data_manifest(game_dir, plugins_txt):
    """The design's data manifest: the game folder's and `Data\\`'s top levels, and the plugin list's SHA-256."""
    game = Path(game_dir)
    return dict(game_top=top_listing(game), data_top=top_listing(game/"Data"),
                plugins_txt_sha256=file_sha256(plugins_txt) if plugins_txt is not None else None)


def manifest_changes(before, after):
    """Names that differ between two manifests (`part:name`)."""
    out = []
    for part in ("game_top", "data_top"):
        b, a = before.get(part, {}), after.get(part, {})
        out += [part + ":" + n for n in sorted(set(b) | set(a)) if b.get(n) != a.get(n)]
    if before.get("plugins_txt_sha256") != after.get("plugins_txt_sha256"):
        out.append("plugins_txt")
    return out


def save_folder_metadata(folder):
    """Names, sizes and times of a save folder's files, never their bytes (the owner's saves are never read)."""
    folder = Path(folder)
    if not folder.is_dir():
        return None
    return {p.name: [p.stat().st_size, p.stat().st_mtime_ns] for p in sorted(folder.iterdir()) if p.is_file()}


# ------------------------------------------------------------------------------------------- the plugin's side files

def side_hashes(plugin):
    """`PLUGIN.sha256` beside the plugin (fo4-testplugin's): {file name: SHA-256} of the plugin and its case file."""
    path = Path(str(plugin) + ".sha256")
    out = {}
    for line in path.read_text().splitlines():
        words = line.split()
        if len(words) == 2 and re.fullmatch(r"[0-9a-f]{64}", words[0]):
            out[words[1]] = words[0]
    return out


def load_test_plugin(plugin, expected_sha256):
    """The test plugin and its side files (fo4-testplugin's `build`): checks the plugin's SHA-256 against the one
    the caller pins and the side file names, finds the case file beside it with the SHA-256 the side file names,
    and returns what the plan records. Every file stays under build/ (they name records of the game)."""
    plugin = Path(plugin)
    if not TEST_PLUGIN.fullmatch(plugin.name):
        raise ValueError("a test plugin is named osp_test_NAME.esp")
    data = plugin.read_bytes()
    digest = sha256(data)
    if not re.fullmatch(r"[0-9a-f]{64}", str(expected_sha256 or "").casefold()):
        raise ValueError("--test-plugin-sha256 is the plugin's SHA-256 (64 hexadecimal digits)")
    if digest != expected_sha256.casefold():
        raise ValueError("the test plugin's SHA-256 is %s, not the one given" % digest)
    hashes = side_hashes(plugin)
    if hashes.get(plugin.name) != digest:
        raise ValueError("the plugin's side file (.sha256) does not name these bytes")
    cases = [n for n in hashes if n != plugin.name]
    if len(cases) != 1:
        raise ValueError("the plugin's side file names one case file besides the plugin")
    case = plugin.parent/cases[0]
    if not case.is_file() or sha256(case.read_bytes()) != hashes[cases[0]]:
        raise ValueError("the case file beside the plugin is not the one its side file names")
    ids = json.loads(Path(str(plugin) + ".ids.json").read_text())
    scripts = json.loads(Path(str(plugin) + ".scripts.json").read_text())
    return dict(file=plugin.name, path=str(plugin), sha256=digest, bytes=len(data), case_file=str(case),
                case_sha256=hashes[cases[0]], ids=ids, scripts=sorted({s["script"] for s in scripts}),
                script_uses=scripts)


# ------------------------------------------------------------------------------------------- the ready snapshot

def load_order(ready):
    """The ready snapshot's loaded plugins, as a result carries them (name, kind, index, record flags)."""
    return [dict(name=p.get("name"), kind=p.get("kind"), mod_index=p.get("mod_index"),
                 light_index=p.get("light_index"), record_flags_hex=p.get("record_flags_hex"))
            for p in ready.get("plugins", {}).get("items", [])]


def ready_problems(ready, plugin, index):
    """Why the ready snapshot is not the test profile's load order: our plugin loaded last as a full plugin at
    `index`, flagged neither master (0x1) nor localized (0x80); every other full plugin at 0..index-1 in a row; no
    other test plugin of ours. Empty when it is. Several test plugins (a list): each as one plugin is checked, the
    first at `index` and each next one at the next index, with the ones before it as the game's own."""
    if not isinstance(plugin, str):
        plugins = list(plugin)
        items = ready.get("plugins", {}).get("items", [])
        out = []
        for n, name in enumerate(plugins):
            later = {p.casefold() for p in plugins[n + 1:]}
            earlier = {p.casefold() for p in plugins[:n]}
            seen = [dict(p, name="game" + str(k)) if str(p.get("name", "")).casefold() in earlier else p
                    for k, p in enumerate(items) if str(p.get("name", "")).casefold() not in later]
            out += [f"{name}: {m}" for m in ready_problems(dict(ready, plugins=dict(ready.get("plugins", {}), items=seen)),
                                                           name, index + n)]
        return out
    items = ready.get("plugins", {}).get("items", [])
    if not ready.get("plugins", {}).get("complete", True) or any(p.get("status") == "unreadable" for p in items):
        return ["the snapshot's plugin list is incomplete"]
    ours = [p for p in items if str(p.get("name", "")).casefold() == plugin.casefold()]
    others = [p for p in items if p not in ours]
    out = []
    if len(ours) != 1:
        return ["the test plugin is not loaded"]
    p = ours[0]
    if p.get("kind") != "full" or p.get("mod_index") != index:
        out.append("the test plugin is not the full plugin at index %s (%s %s)" % (index, p.get("kind"), p.get("mod_index")))
    try:
        flags = int(str(p.get("record_flags_hex")), 16)
    except ValueError:
        flags = None
    if flags is None or flags & 0x81:
        out.append("the test plugin's record flags are %s (master or localized)" % p.get("record_flags_hex"))
    if items[-1] is not p:
        out.append("the test plugin is not the last plugin loaded")
    if any(str(o.get("name", "")).casefold().startswith(TEST_PLUGIN_PREFIX) for o in others):
        out.append("another test plugin is loaded")
    full = sorted(o.get("mod_index") for o in others if o.get("kind") == "full")
    if full != list(range(index)):
        out.append("the other full plugins are not at 0..%d in a row" % (index - 1))
    return out
