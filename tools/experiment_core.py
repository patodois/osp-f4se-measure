# SPDX-License-Identifier: MIT OR Apache-2.0
"""Pure planning and reversible file operations; no game launch on import."""
import contextlib
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import time
import uuid


def _replace(source, destination, attempts=40):
    """os.replace; on Windows a reader holding the destination open (the game
    reading control.tag) refuses the rename for a moment, so retry briefly."""
    for attempt in range(attempts):
        try:
            os.replace(source, destination)
            return
        except PermissionError:
            if os.name != "nt" or attempt == attempts - 1:
                raise
            time.sleep(0.05)


def atomic_bytes(path, data, mode=0o600):
    path = Path(path)
    temporary = path.with_name(path.name + ".osp-" + uuid.uuid4().hex + ".tmp")
    try:
        with temporary.open("xb") as stream:
            os.chmod(temporary, mode)
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        _replace(temporary, path)
    finally:
        if temporary.exists(): temporary.unlink()


def write_json(path, value):
    atomic_bytes(path, (json.dumps(value, indent=2, allow_nan=False) + "\n").encode())


def patch_ini(data, updates):
    """Preserve encoding/newlines and unrelated lines; patch duplicate keys too."""
    if data.startswith(b"\xff\xfe"):
        bom, encoding = b"\xff\xfe", "utf-16-le"
    elif data.startswith(b"\xfe\xff"):
        bom, encoding = b"\xfe\xff", "utf-16-be"
    elif data.startswith(b"\xef\xbb\xbf"):
        bom, encoding = b"\xef\xbb\xbf", "utf-8"
    else:
        bom, encoding = b"", "latin-1"
    text = data[len(bom):].decode(encoding)
    newline = "\r\n" if "\r\n" in text else "\n"
    wanted = {(section.casefold(), key.casefold()): (section, key, str(value))
              for (section, key), value in updates.items()}
    seen, section, lines = set(), "", []
    for line in text.splitlines(keepends=True):
        stripped = line.strip()
        match = re.fullmatch(r"\[([^]]+)\](?:\s*[;#].*)?", stripped)
        if match:
            section = match.group(1).casefold()
        key = re.match(r"\s*([^;#=\s][^=]*?)\s*=", line)
        identity = (section, key.group(1).strip().casefold()) if key else None
        if identity in wanted:
            original_key = key.group(1).strip()
            ending = "\r\n" if line.endswith("\r\n") else "\n" if line.endswith("\n") else ""
            line = original_key + "=" + wanted[identity][2] + ending
            seen.add(identity)
        lines.append(line)
    result = "".join(lines)
    missing = {}
    for identity, (section, key, value) in wanted.items():
        if identity not in seen:
            missing.setdefault(section, []).append((key, value))
    for section, keys in missing.items():
        parts = result.splitlines(keepends=True)
        start = next((i for i, line in enumerate(parts)
                      if re.match(r"\s*\[" + re.escape(section) + r"\]\s*(?:[;#].*)?$", line.strip(), re.I)), None)
        added = "".join(key + "=" + value + newline for key, value in keys)
        if start is not None:
            end = next((i for i in range(start + 1, len(parts)) if parts[i].lstrip().startswith("[")), len(parts))
            if end and not parts[end-1].endswith(("\n", "\r")):
                parts[end-1] += newline
            parts.insert(end, added)
            result = "".join(parts)
        else:
            if result and not result.endswith(("\n", "\r")):
                result += newline
            result += newline + "[" + section + "]" + newline + added
    return bom + result.encode(encoding)


def muted_no_autosave(data):
    updates = {("MAIN", "bSaveOn" + trigger): "0" for trigger in ("Pause", "Travel", "Wait", "Rest")}
    updates.update({("General", "bSaveGameOnQuit"): "0", ("SaveGame", "bSaveGameOnQuit"): "0",
                    ("SaveGame", "fAutosaveEveryXMins"): "0", ("AudioMenu", "fAudioMasterVolume"): "0"})
    for index in range(8):
        updates[("AudioMenu", "fVal" + str(index))] = "0"
    return patch_ini(data, updates)


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


class FileTransaction:
    """Persist originals before mutation, restore all files even after failures.

    Each journal entry lists the SHA-256 of every content the harness writes to
    that path (`written_sha256`), journaled before the write. `restore()` at the
    end of the run that staged the files puts the originals back as before.
    `recover()` (a journal left by an interrupted run) refuses a journal already
    restored, and replaces or unlinks a file only while it holds bytes the harness
    wrote; a file already in its original state is left alone, and any other
    content is reported and never touched.
    """
    def __init__(self, journal):
        self.directory = Path(journal)
        self.entries = []

    def stage(self, path, replacement):
        self.stage_many([(path, replacement)])

    def stage_edit(self,path,transform):
        """Remember metadata before reading original bytes for an INI edit."""
        self._remember(path)
        entry=self.entries[-1]
        original=Path(entry["backup"]).read_bytes() if entry["existed"] else b""
        data=transform(original)
        entry["written_sha256"]=[_sha256(data)]
        write_json(self.directory/"journal.json",dict(restored=False,entries=self.entries))
        atomic_bytes(path,data,entry["mode"])

    def stage_many(self, replacements):
        """Journal a whole generated batch set before creating any of its files."""
        pending = []
        for path, replacement in replacements:
            self._remember(path)
            self.entries[-1]["written_sha256"] = [_sha256(replacement)]
            pending.append((Path(path), replacement, self.entries[-1]["mode"]))
        write_json(self.directory / "journal.json", dict(restored=False, entries=self.entries))
        for path, replacement, mode in pending:
            atomic_bytes(path, replacement, mode)

    def watch(self, path):
        """Journal a file the game may create (the console output file) without
        writing it: restore() removes it, and recover() removes it only while
        the journal says it did not exist before the run."""
        if Path(path).exists():
            raise ValueError(f"refusing to watch a file that exists: {path}")
        self._remember(path)
        entry = self.entries[-1]
        entry["written_sha256"] = []
        entry["game_written"] = True
        write_json(self.directory / "journal.json", dict(restored=False, entries=self.entries))

    def rewrite(self, path, data):
        """Write new bytes to a file this transaction staged, journaling them first."""
        path = Path(path).absolute()
        entry = next((e for e in self.entries if e["path"] == str(path)), None)
        if entry is None:
            raise ValueError("file not staged")
        digest = _sha256(data)
        if digest not in entry["written_sha256"]:
            entry["written_sha256"].append(digest)
            write_json(self.directory / "journal.json", dict(restored=False, entries=self.entries))
        atomic_bytes(path, data, entry["mode"])

    def force(self, path):
        """Mark a staged file whose original must come back even when something else (the game) rewrote it
        after the harness: the plugin list of the test profile. recover() keeps the bytes it found beside the
        journal (`N.found`) before it puts the original back."""
        path = Path(path).absolute()
        entry = next((e for e in self.entries if e["path"] == str(path)), None)
        if entry is None:
            raise ValueError("file not staged")
        entry["force_restore"] = True
        write_json(self.directory / "journal.json", dict(restored=False, entries=self.entries))

    def _remember(self, path):
        path = Path(path).absolute()
        if path.is_symlink():
            raise ValueError(f"refusing to replace a symlink: {path}")
        if any(entry["path"] == str(path) for entry in self.entries):
            raise ValueError("file already staged")
        exists = path.exists()
        metadata = path.stat() if exists else None
        backup = self.directory / (str(len(self.entries)) + ".original")
        if exists:
            atomic_bytes(backup, path.read_bytes())
        self.entries.append(dict(path=str(path), existed=exists, backup=str(backup),
                                 mode=stat.S_IMODE(metadata.st_mode) if metadata else 0o600,
                                 atime_ns=metadata.st_atime_ns if metadata else None,
                                 mtime_ns=metadata.st_mtime_ns if metadata else None))

    def restore(self, owned_only=False):
        failures = []
        for entry in reversed(self.entries):
            path = Path(entry["path"])
            try:
                if owned_only and not self._owned(entry, path, failures):
                    continue
                if entry["existed"]:
                    atomic_bytes(path, Path(entry["backup"]).read_bytes(), entry["mode"])
                    os.utime(path, ns=(entry["atime_ns"], entry["mtime_ns"]))
                elif path.exists():
                    path.unlink()  # exact recorded file; never a recursive cleanup
            except OSError as error:
                failures.append(f"{path}: {error}")
        write_json(self.directory / "journal.json", dict(restored=not failures, entries=self.entries, errors=failures))
        if failures:
            raise RuntimeError("INI/file restoration incomplete: " + "; ".join(failures))

    @staticmethod
    def _owned(entry, path, failures):
        """True when the file holds bytes the harness wrote, so restoring it loses nothing; for a forced entry
        (force()), True whenever it differs from its original, after its current bytes are kept beside the journal."""
        written = entry.get("written_sha256")
        if entry.get("force_restore") is True and not path.is_symlink():
            current = path.read_bytes() if path.exists() else None
            original = Path(entry["backup"]).read_bytes() if entry["existed"] else None
            if current == original:
                return False
            if current is not None and _sha256(current) not in (written or []):
                atomic_bytes(Path(entry["backup"]).with_suffix(".found"), current)
            return True
        if entry.get("game_written") is True and entry.get("existed") is False:
            # A file the game created under the harness's own run-token name
            # (watch): absent before the run, so removing it loses nothing.
            return path.exists() and not path.is_symlink()
        if not isinstance(written, list) or not written:
            failures.append(f"{path}: journal does not record the bytes written; left as is")
            return False
        if path.is_symlink():
            failures.append(f"{path}: now a symlink; left as is")
            return False
        current = _sha256(path.read_bytes()) if path.exists() else None
        original = _sha256(Path(entry["backup"]).read_bytes()) if entry["existed"] else None
        if current == original:
            return False  # already in its original state: never written, or restored before
        if current is not None and current not in written:
            failures.append(f"{path}: changed since the harness wrote it; left as is")
            return False
        return True

    @classmethod
    def recover(cls, directory):
        """Restore from a journal left by an interrupted run; refuse one already restored."""
        transaction = cls(directory)
        record = json.loads((transaction.directory / "journal.json").read_text())
        if record.get("restored") is True:
            raise RuntimeError("journal already restored; nothing was changed")
        transaction.entries = record["entries"]
        transaction.restore(owned_only=True)


def save_inventory(directory):
    result = {}
    for path in sorted(Path(directory).iterdir()):
        if path.suffix.casefold() not in (".fos", ".f4se") or not path.is_file():
            continue
        metadata = path.stat()
        result[path.name] = dict(size=metadata.st_size, mtime_ns=metadata.st_mtime_ns,
                                 sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return result


def save_metadata(directory):
    return {p.name:dict(size=p.stat().st_size,mtime_ns=p.stat().st_mtime_ns)
            for p in Path(directory).iterdir() if p.is_file() and p.suffix.casefold() in (".fos",".f4se")}


def latest_save(directory):
    saves = [p for p in Path(directory).iterdir() if p.suffix.casefold() == ".fos" and p.is_file()]
    if not saves:
        raise ValueError("no existing .fos save available")
    return max(saves, key=lambda p: (p.stat().st_mtime_ns, p.name))


# The jump's kinds (JUMP, tools/situation.py): each a closed pattern of the
# whole command, not free text. A reference is the player or a load-order form
# ID; a quest, an editor ID or a form ID; numbers are plain decimals. None of
# them saves, loads or runs a script file.
_REF = r"(?:player|[0-9a-f]{8})"
_FORM = r"[0-9a-f]{8}"
_EDID = r"[a-z][a-z0-9_]{0,99}"
_QUEST = r"(?:" + _EDID + r"|" + _FORM + r")"
_STAGE = r"[0-9]{1,9}"
_NUM = r"-?[0-9]+(?:\.[0-9]+)?"
JUMP_PATTERNS = {
    # quest stage set and get, quest running, objectives
    "setstage": r"setstage " + _QUEST + " " + _STAGE,
    "getstage": r"getstage " + _QUEST,
    "getstagedone": r"getstagedone " + _QUEST + " " + _STAGE,
    "getquestrunning": r"getquestrunning " + _QUEST,
    "getobjectivedisplayed": r"getobjectivedisplayed " + _QUEST + " " + _STAGE,
    "getobjectivecompleted": r"getobjectivecompleted " + _QUEST + " " + _STAGE,
    # quest variables read-out
    "getvmquestvariable": r"getvmquestvariable " + _QUEST + " " + _EDID,
    # globals (the game hour among them); `set` is a script statement, not a table command.
    # C1 (docs/c1.md) also sets a global to the value of one condition function
    # (a closed list of names) of the player, a form ID or the console's picked
    # reference, with one form ID, `male`/`female` or no parameter; EF1 (docs/ef1.md)
    # adds the two effect condition functions (has magic effect, has spell); PK1 (docs/pk1.md)
    # adds an actor value's value and base value, named by its editor ID.
    # EX1 design 6's read-only condition shapes (explore-6, docs/ex1-b4c.md there), ported for the confirmation batches:
    # the item count of a form on a reference (optional prefix as above), and, by quest form ID only, quest running and
    # current stage (no prefix or the player's) and stage done (no prefix, the stage a plain number); and the distance
    # to one reference named by its eight-digit form ID (optional prefix as above). Each only evaluates a condition
    # function into a global the design names; the probe reads the global back. With probe revision 3's change
    # (docs/probe-reads.md): whether a weather, named by its form ID, is the current one, no prefix.
    "set": r"set " + _EDID + " to (?:" + _NUM + r"|(?:" + _REF + r"\.)?(?:(?:getinfaction|getfactionrank|hasperk|"
           r"haskeyword|getincell|getincurrentlocation|getisid|getglobalvalue|hasmagiceffect|hasspell|getitemcount|"
           r"getdistance) " + _FORM + r"|getissex (?:male|female)|(?:getvalue|getbasevalue) " + _EDID + r"|getdead)|"
           r"(?:player\.)?(?:getquestrunning|getstage) " + _FORM + r"|getstagedone " + _FORM + r" [0-9]{1,5}|"
           r"getiscurrentweather " + _FORM + r")",
    "getglobalvalue": r"getglobalvalue " + _EDID,
    # C1: the console's pick by reference ID (docs/c1.md, version 2)
    "prid": r"prid " + _FORM,
    # perks (PK1, docs/pk1.md: also on the console's picked reference, with no prefix)
    "addperk": r"(?:" + _REF + r"\.)?addperk " + _FORM,
    "removeperk": r"(?:" + _REF + r"\.)?removeperk " + _FORM,
    "hasperk": _REF + r"\.hasperk " + _FORM,
    # factions
    "addtofaction": _REF + r"\.addtofaction " + _FORM + r" -?[0-9]{1,3}",
    "removefromfaction": _REF + r"\.removefromfaction " + _FORM,
    "setfactionrank": _REF + r"\.setfactionrank " + _FORM + r" -?[0-9]{1,3}",
    "getinfaction": _REF + r"\.getinfaction " + _FORM,
    "getfactionrank": _REF + r"\.getfactionrank " + _FORM,
    # locks
    "lock": _FORM + r"\.lock [0-9]{1,3}",
    "unlock": _FORM + r"\.unlock",
    "getlocked": _FORM + r"\.getlocked",
    "getlocklevel": _FORM + r"\.getlocklevel",
    # weather
    "fw": r"fw " + _FORM,
    "getiscurrentweather": r"getiscurrentweather " + _FORM,
    # the console output file: only the harness's own name in the game folder
    # DM1 (docs/dm1.md): our hit counter, papyrus/osp_hits.psc, attached to the
    # player by the console's AttachPapyrusScript; only that script, only on the player
    "aps": r"player\.aps osp_hits",
    "scof": r'scof (?:osp_[0-9a-f]{32}_console\.txt|"osp_[0-9a-f]{32}_console\.txt")',
    # the probe (papyrus/osp_probe.psc): only its own functions, the run's own
    # log name, then quoted plain names and decimal whole numbers (AV1's
    # change, rewardxp and placed change the game; docs/av1.md; IT1's draws,
    # spawns, nativesitems, nativesequip and fillto too; docs/it1.md; C1's ask
    # with setrank or kill, and setglobal; docs/c1.md; AL1's startquest and drawsvalue; docs/al1.md;
    # DM1's spawn, gear, fight, wear, setv, fireat, hurt, killslot, remove, statsof and the moves of
    # adoptref and adoptalias; docs/dm1.md; AM1's giveread and placedmany; docs/am1.md; EF1's eftrack,
    # efspells, efaddict and efdose; docs/ef1.md; revision 2's reads, which change nothing: distance, combat,
    # questproperty and queststate; docs/probe-reads.md; revision 3's reads haseffect, lockstate, angle and
    # scriptstate, its registration lockwatch, and its changes lockset and moveref; same page)
    "cgf": r'cgf "(?:osp_probe\.(?:open|mark|stage|stagedone|running|completed|objectivedisplayed|'
           r'objectivecompleted|player|globalvalue|valueof|values|xpforlevel|level|change|rewardxp|placed|'
           r'inventory|inventorynear|inventoryplaced|holds|draws|spawns|nativesitems|nativesequip|fillto|ask|'
           r'setglobal|scan|aliasref|aliascollection|startquest|clock|drawsvalue|refinfo|hitsarm|hitsav|adopt|'
           r'adoptref|adoptalias|spawn|gear|fight|wear|setv|watch|fireat|status|hurt|killslot|remove|statsof|'
           r'deadref|giveread|placedmany|eftrack|efspells|efaddict|efdose|formkind|stageset|questreset|questround|'
           r'queststop|activateref|objective|setcount|settle|toggle|distance|combat|questproperty|queststate|'
           r'haseffect|lockstate|angle|scriptstate|lockwatch|lockset|moveref|'
           r'activation|activationset|furniture|sitstate|keywordremove)'
           # the cell check plugin's diagnostic reads (docs/tp8-protocol.md), each in its own test script
           r'|osp_cc_(?:where\.wheren?|swim\.swim|inside\.inside|attached\.attached))"'
           r' "osp_[0-9a-f]{32}"(?: "[a-z0-9_ .-]{1,128}"| -?[0-9]{1,10}){0,9}',
    # The test profile (docs/test-profile.md): start, stop or reset only a quest of our own test plugins, named by
    # its editor ID, which our case files begin with `osp`. Never a quest of the game.
    "startquest": r"startquest osp[a-z0-9_]{1,60}",
    "stopquest": r"stopquest osp[a-z0-9_]{1,60}",
    "resetquest": r"resetquest osp[a-z0-9_]{1,60}",
}
# Arguments after the log name (the tag counts) of each probe function, as
# papyrus/osp_probe.psc declares them; a call with another count is refused.
PROBE_ARITY = {"open": 0, "mark": 1, "stage": 3, "stagedone": 4, "running": 3, "completed": 3,
               "objectivedisplayed": 4, "objectivecompleted": 4, "player": 1, "globalvalue": 3, "valueof": 5,
               "values": 5, "xpforlevel": 2, "level": 3, "change": 7, "rewardxp": 5, "placed": 5,
               "inventory": 3, "inventorynear": 6, "inventoryplaced": 3, "holds": 5, "draws": 6, "spawns": 4, "nativesitems": 4,
               "nativesequip": 7, "fillto": 5, "ask": 6, "setglobal": 4, "scan": 4, "aliasref": 4,
               "aliascollection": 4, "startquest": 6, "clock": 1, "drawsvalue": 6, "refinfo": 3,
               "hitsarm": 1, "hitsav": 4, "adopt": 4, "adoptref": 5, "adoptalias": 6, "spawn": 6, "gear": 5,
               "fight": 3, "wear": 4, "setv": 4, "watch": 3, "fireat": 6, "status": 2, "hurt": 2, "killslot": 3,
               "remove": 2, "statsof": 3, "deadref": 3, "giveread": 6, "placedmany": 4,
               "eftrack": 7, "efspells": 7, "efaddict": 7, "efdose": 7,
               # the test profile's reads and drives (docs/test-profile.md)
               "formkind": 3, "stageset": 4, "questreset": 4, "questround": 7, "queststop": 3, "activateref": 3,
               # TP2's (docs/tp2-protocol.md)
               "objective": 6, "setcount": 6,
               # the walk gym's (docs/tp5-protocol.md)
               "settle": 1, "toggle": 4,
               # revision 2's reads (docs/probe-reads.md)
               "distance": 5, "combat": 3, "questproperty": 7, "queststate": 4,
               # revision 3's (docs/probe-reads.md)
               "haseffect": 5, "lockstate": 3, "angle": 3, "scriptstate": 7, "lockwatch": 3, "lockset": 4,
               "moveref": 6,
               # revision 4's (docs/probe-reads.md)
               "activation": 3, "activationset": 4, "furniture": 3, "sitstate": 3, "keywordremove": 5,
               # the cell check plugin's (docs/tp8-protocol.md), each the function of its own script
               "where": 4, "wheren": 4, "swim": 1, "inside": 1, "attached": 1}
# The probe's source revision (docs/probe-reads.md): 1 is everything before revision 2's reads. The deployed
# osp_probe.pex is still pinned by its SHA-256 in each run's plan and kit sheet; a new revision means a new .pex.
PROBE_REVISION = 4
# Verbs the game's command table does not list (checked against the ready
# snapshot's catalogue otherwise).
NOT_IN_TABLE = {"set"}


def validate_command(command):
    """Experiments use one explicit console command per line, no script nesting.

    A closed list: what SMOKE, E1, E2 and M1 type, and the jump's kinds, each
    a closed pattern of the whole command (JUMP_PATTERNS). Nothing that saves,
    loads, toggles god mode or runs another script file is accepted."""
    if not isinstance(command, str) or not command or len(command) > 1000 or any(c in command for c in "\r\n;\x00"):
        raise ValueError("invalid/multiple console command")
    verb = command.split()[0].casefold().rsplit(".", 1)[-1]
    if verb in JUMP_PATTERNS:
        if not re.fullmatch(JUMP_PATTERNS[verb], command.casefold()):
            raise ValueError("command does not fit the closed pattern of " + verb)
        if verb == "cgf":
            function = command.casefold().split('"')[1].split(".")[1]
            count = len(re.findall(r' "[^"]*"| -?[0-9]+', command.casefold().split('"osp_', 2)[2].split('"', 1)[1]))
            if count != PROBE_ARITY[function]:
                raise ValueError("a probe call with the wrong number of arguments: " + function)
        return command
    allowed = {"setlevel", "setav", "modav", "forceav", "restoreav", "damageav", "coc", "placeatme", "picklastref",
               "removeallitems", "additem", "equipitem", "startcombat", "stopcombat", "ospsnap", "ospnodes", "qqq",
               "getisid", "getav", "getcombatstate", "getdistance", "getincell", "moveto", "getequipped",
               "getpos", "setpos", "getangle", "setangle", "disable", "enable", "removeitem"}
    if verb not in allowed:
        raise ValueError("command is outside the no-save experiment allowlist: " + verb)
    if verb in ("disable", "enable") and not re.fullmatch(r"[0-9a-f]{8}\.(disable|enable)", command.casefold()):
        # CF9 (and EX1's part XGC) only: one placed reference named by its eight-digit form ID, no argument (no fade
        # flag, no selected reference, never the player); the design names which references (tools/cf9_design.py).
        raise ValueError("disable and enable take one reference by its eight-digit form ID and no argument")
    if verb == "removeitem" and not re.fullmatch(r"(?:player|[0-9a-f]{8})\.removeitem [0-9a-f]{8} [1-9][0-9]{0,4}",
                                                 command.casefold()):
        # Probe revision 3's list change (docs/probe-reads.md): the other half of inventory_set_by_caller_v1. The
        # player or one reference by its eight-digit form ID, one item by its eight-digit form ID, a count of 1 to
        # 99999; no silent flag, no other holder or form.
        raise ValueError("removeitem takes the player or a reference by its form ID, an item by its form ID and a count")
    if verb in ("ospsnap", "ospnodes") and command.split() != [verb]:
        # The plugin's commands take no console arguments (docs/format.md, docs/node-dump.md).
        raise ValueError("ospsnap and ospnodes take no arguments")
    # No tgm: god mode suppresses the very health loss E2 needs to observe.
    return command


def parse_sequence(text):
    """Wait, snapshot and screenshot directives are interpreted by the harness, not the game."""
    steps, batch = [], []
    def flush():
        if batch:
            steps.append({"commands": batch.copy()})
            batch.clear()
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.casefold() == "qqq":
            flush()
            steps.append({"quit": True})
        elif line.casefold().startswith("wait "):
            flush()
            if not re.fullmatch(r"wait\s+[0-9]+",line,re.I):
                raise ValueError(f"invalid wait at line {number}")
            milliseconds = int(line.split()[1])
            if not 0 <= milliseconds <= 60000:
                raise ValueError(f"invalid wait at line {number}")
            steps.append({"wait_ms": milliseconds})
        elif line.casefold().startswith("screenshot "):
            flush();tag=line.split(maxsplit=1)[1]
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,96}",tag):raise ValueError("invalid screenshot tag")
            steps.append({"screenshot":tag})
        elif line.casefold().startswith("snapshot "):
            flush()
            tag = line.split(maxsplit=1)[1]
            if not re.fullmatch(r"[A-Za-z0-9_.:-]{1,96}", tag):
                raise ValueError("invalid snapshot tag")
            steps.append({"commands": ["ospsnap"], "tag": tag})
        else:
            batch.append(validate_command(line))
    flush()
    quits = [i for i, step in enumerate(steps) if step.get("quit")]
    if quits and quits != [len(steps)-1]:
        raise ValueError("qqq is allowed only once at the end")
    if len({s["tag"] for s in steps if "tag" in s}) != sum("tag" in s for s in steps):
        raise ValueError("snapshot tags must be unique")
    return steps


def load_launch_profile(highball):
    root = Path(highball)
    logs = list((root / "logs").glob("*f4se_loader.exe.log"))
    if not logs:
        raise ValueError("no Highball F4SE launch log")
    log = max(logs, key=lambda p: p.stat().st_mtime_ns)
    lines = log.read_text(errors="replace").splitlines()
    engine = re.fullmatch(r"# gin (\S+) bottle=(.+) renderer=(\S+)", lines[0])
    if not engine or len(lines) < 3 or not lines[1].startswith("# wine "):
        raise ValueError("unrecognized Highball launch header")
    engine_id, bottle_name, renderer = engine.groups()
    sync = re.search(r"\bsync=(\S+)", lines[2])
    version = re.search(r"\bwinver=(\S+)", lines[2])
    dpi = re.search(r"\bdpi=(\d+)", lines[2])
    if not sync or not version or not dpi or sync[1] not in ("none", "msync", "esync"):
        raise ValueError("unrecognized resolved sync/winver/dpi")
    engine_root, bottle = root / "engines" / engine_id, root / "bottles" / bottle_name
    manifest = json.loads((engine_root / "manifest.json").read_text())
    metadata = json.loads((bottle / "bottle.json").read_text())
    loader = Path(lines[1][len("# wine "):])
    if not loader.is_relative_to(bottle) or loader.name.casefold() != "f4se_loader.exe":
        raise ValueError("launch path does not belong to logged bottle")
    environment = {}
    for key, value in manifest.get("baseEnv", {}).items():
        environment[key] = value.replace("${frameworks}", str(engine_root / "frameworks"))
    env_keys = {"WINEDLLOVERRIDES", "CX_FWD_COMPAT_GL_CTX", "DXVK_CONFIG_FILE", "DXVK_LOG_PATH", "DXMT_LOG_PATH", "MVK_CONFIG_LOG_LEVEL"}
    for line in lines:
        match = re.match(r"# ([A-Z_]+)=(.*)", line)
        if match and match[1] in env_keys:
            environment[match[1]] = match[2]
        if match and match[1] == "WINEDLLPATH_PREPEND":
            # This engine reads its own WINEDLLPATH_PREPEND. Passing the list as
            # WINEDLLPATH left the renderer DLLs unfound and the game on wined3d,
            # where pipeline creation asserted (observed live, 2026-11-09).
            environment["WINEDLLPATH_PREPEND"] = match[2]
    # Remaining variables as observed in the environment Highball gives the
    # bottle's own wineserver (ps eww): loader path, the audio buffer library when
    # the engine ships it, the frame-generation opt-out, and the sync switches.
    environment.update(WINEPREFIX=str(bottle), WINEESYNC="1" if sync[1] == "esync" else "0",
                       WINEMSYNC="1" if sync[1] == "msync" else "0", DISABLE_LSFGM="1",
                       WINELOADER=str(engine_root / "engine/lib/wine/../../bin/wine"))
    audio = engine_root / "frameworks/libhbaudiobuf.dylib"
    if audio.is_file():
        environment["DYLD_INSERT_LIBRARIES"] = str(audio)
    return dict(platform="macos-wine", log=str(log), engine=str(engine_root), bottle=str(bottle), renderer=renderer,
                sync=sync[1], winver=version[1], dpi=int(dpi[1]),
                bottle_requested_sync=metadata.get("sync"), manifest_arch=manifest.get("arch"),
                wine=str(engine_root / "engine/bin/wine"), loader=str(loader), environment=environment)
