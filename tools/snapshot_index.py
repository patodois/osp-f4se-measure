# SPDX-License-Identifier: MIT OR Apache-2.0
"""Read each atomically finalized capture once; follow sequence after autoload."""
from dataclasses import dataclass
import json


@dataclass
class Capture:
    path: object
    value: dict
    raw: bytes


class SnapshotIndex:
    def __init__(self, directory, old):
        self.directory, self.seen, self.pending = directory, set(old), {}
        self.session, self.next_sequence = None, None

    def read(self, path):
        if path.name in self.seen:
            return None
        try:
            raw = path.read_bytes()
        except (FileNotFoundError, PermissionError):
            # PermissionError: on Windows the plugin's rename can still hold the
            # new name for a moment; the file is read on a later poll.
            return None
        # The plugin only publishes *.json by atomic rename. A finalized invalid
        # file is an error, not a reason to repeatedly parse it at 10 Hz.
        self.seen.add(path.name)
        value = json.loads(raw)
        if not isinstance(value, dict):
            raise ValueError("snapshot root must be an object: " + str(path))
        return Capture(path, value, raw)

    def find(self, *, tag=None, loaded=False):
        if self.session is not None:
            path = self.directory / f"{self.session}-{self.next_sequence}.json"
            capture = self.pending.pop(path.name, None) or self.read(path)
            if capture is None:
                return None
            value = capture.value
            if value.get("session_id") != self.session or value.get("sequence") != self.next_sequence:
                raise ValueError("snapshot filename/session/sequence mismatch")
            if tag is not None and value.get("tag") != tag:
                raise ValueError("unexpected capture in contiguous sequence: " + str(path))
            self.next_sequence += 1
            return capture
        for path in sorted(self.directory.glob("*.json")):
            capture = self.read(path)
            if capture:
                self.pending[path.name] = capture
        for name, capture in list(self.pending.items()):
            # loaded=True: a save loaded; a tuple names the events that count
            # (a jump from the menu also takes the game's new-game capture).
            events = loaded if isinstance(loaded, tuple) else ("post_load_game",)
            if loaded and capture.value.get("event") not in events:
                continue
            if tag is not None and capture.value.get("tag") != tag:
                continue
            del self.pending[name]
            session, sequence = capture.value.get("session_id"), capture.value.get("sequence")
            if not isinstance(session, str) or type(sequence) is not int:
                raise ValueError("snapshot lacks session/sequence")
            if capture.path.name != f"{session}-{sequence}.json":
                raise ValueError("snapshot filename does not match identity")
            self.session, self.next_sequence = session, sequence + 1
            return capture
        return None

    def find_dump(self, kind, tag):
        """Next node dump of `kind` ("nodes": schema 1, "scene": schema 2) in this
        session; each kind has its own counter from 1 per process."""
        if self.session is None:
            return None
        counters = self.__dict__.setdefault("dump_counters", {})
        number = counters.get(kind, 1)
        path = self.directory / f"{self.session}-{kind}-{number}.json"
        capture = self.read(path)
        if capture is None:
            return None
        value = capture.value
        if value.get("session_id") != self.session or value.get("dump_counter") != number:
            raise ValueError("node dump filename/session/counter mismatch")
        if value.get("tag") != tag:
            raise ValueError("unexpected node dump in contiguous counter: " + str(path))
        counters[kind] = number + 1
        return capture

    def unexpected(self):
        """The next snapshot of this session when it is already there though none was asked (a save loaded again: the
        player died and the game reloaded, or a load by hand); None otherwise. Reads only its existence."""
        if self.session is None:
            return None
        path = self.directory / f"{self.session}-{self.next_sequence}.json"
        return path if path.name not in self.pending and path.exists() else None

    def assert_no_extra(self):
        # One directory scan at completion; assigned files are never reopened.
        for path in self.directory.glob(self.session + "-*.json"):
            if path.name not in self.seen or path.name in self.pending:
                raise ValueError("extra or out-of-order snapshot: " + str(path))
