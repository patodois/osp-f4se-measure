# SPDX-License-Identifier: MIT OR Apache-2.0
"""Recovery from the originals journal touches only bytes the harness itself wrote."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
import experiment_core as core  # noqa: E402


class Journal(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.journal = self.root / "originals"
        self.journal.mkdir()
        self.ini, self.batch = self.root / "prefs.ini", self.root / "batch.txt"
        self.ini.write_bytes(b"[Display]\r\nx=1\r\n")

    def tearDown(self):
        self.temporary.cleanup()

    def stage(self):
        transaction = core.FileTransaction(self.journal)
        transaction.stage_edit(self.ini, lambda raw: raw.replace(b"x=1", b"x=2"))
        transaction.stage_many([(self.batch, b"ospsnap\r\n")])
        return transaction

    def record(self):
        return json.loads((self.journal / "journal.json").read_text())

    def test_journal_names_the_bytes_written(self):
        self.stage()
        entries = self.record()["entries"]
        self.assertEqual([e["written_sha256"] for e in entries],
                         [[hashlib.sha256(self.ini.read_bytes()).hexdigest()],
                          [hashlib.sha256(b"ospsnap\r\n").hexdigest()]])

    def test_rewrites_are_journaled_and_recovered(self):
        transaction = self.stage()
        transaction.rewrite(self.batch, b"tm\r\nospsnap\r\n")
        self.assertEqual(len(self.record()["entries"][1]["written_sha256"]), 2)
        with self.assertRaises(ValueError):
            transaction.rewrite(self.root / "other.txt", b"x")
        core.FileTransaction.recover(self.journal)
        self.assertFalse(self.batch.exists())
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=1\r\n")

    def test_second_recovery_is_refused_and_changes_made_since_survive(self):
        self.stage()
        core.FileTransaction.recover(self.journal)
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=1\r\n")
        self.assertFalse(self.batch.exists())
        # Later the person changes the INI and a file appears at the batch path.
        self.ini.write_bytes(b"[Display]\r\nx=7\r\n")
        self.batch.write_bytes(b"someone else's file\r\n")
        with self.assertRaisesRegex(RuntimeError, "already restored"):
            core.FileTransaction.recover(self.journal)
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=7\r\n")
        self.assertEqual(self.batch.read_bytes(), b"someone else's file\r\n")
        self.assertTrue(self.record()["restored"])

    def test_bytes_changed_since_written_are_left_and_reported(self):
        self.stage()
        self.ini.write_bytes(b"[Display]\r\nx=9\r\n")
        with self.assertRaisesRegex(RuntimeError, "changed since the harness wrote it"):
            core.FileTransaction.recover(self.journal)
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=9\r\n")
        self.assertFalse(self.batch.exists())  # the batch file still held the harness's bytes
        record = self.record()
        self.assertFalse(record["restored"])
        self.assertEqual(len(record["errors"]), 1)

    def test_replaced_new_file_is_not_unlinked(self):
        self.stage()
        self.batch.write_bytes(b"not ours\r\n")
        with self.assertRaises(RuntimeError):
            core.FileTransaction.recover(self.journal)
        self.assertEqual(self.batch.read_bytes(), b"not ours\r\n")
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=1\r\n")

    def test_interrupted_restore_can_be_finished(self):
        # A crash after the journal was written: one file already holds its
        # original bytes, the other was never created. Recovery completes.
        self.stage()
        self.ini.write_bytes(b"[Display]\r\nx=1\r\n")
        self.batch.unlink()
        core.FileTransaction.recover(self.journal)
        self.assertTrue(self.record()["restored"])
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=1\r\n")

    def test_journal_without_written_hashes_is_not_applied(self):
        # Journals from before the written bytes were recorded cannot prove
        # ownership; the originals stay in the folder for a manual restore.
        self.stage()
        record = self.record()
        for entry in record["entries"]:
            del entry["written_sha256"]
        core.write_json(self.journal / "journal.json", record)
        with self.assertRaisesRegex(RuntimeError, "does not record the bytes written"):
            core.FileTransaction.recover(self.journal)
        self.assertEqual(self.ini.read_bytes(), b"[Display]\r\nx=2\r\n")
        self.assertEqual(self.batch.read_bytes(), b"ospsnap\r\n")


if __name__ == "__main__":
    unittest.main()
