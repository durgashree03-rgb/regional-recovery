import sqlite3
import unittest
from contextlib import closing
from tempfile import TemporaryDirectory
from pathlib import Path
from restore_journal import create, PRIMARY, exercise, write, snapshot, recover


class RestoreTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.copy = Path(temp.name) / "copy.db"
        self.target = Path(temp.name) / "restore.db"
        with closing(sqlite3.connect(":memory:")) as db:
            create(db)
            write(db, PRIMARY, 1)
            self.expected = snapshot(db, self.copy)

    def test_reopen_and_write(self):
        self.assertGreaterEqual(exercise(500), 0)

    def test_old_watermark(self):
        with self.assertRaises(ValueError):
            recover(self.copy, self.expected, self.target, 2)
        self.assertFalse(self.target.exists())

    def test_logical_damage(self):
        with closing(sqlite3.connect(self.copy)) as db, db:
            db.execute("UPDATE journal SET region='us-west-2'")
        with self.assertRaises(ValueError):
            recover(self.copy, self.expected, self.target, 1)
        self.assertFalse(self.target.exists())

    def test_gap(self):
        with closing(sqlite3.connect(self.copy)) as db, db:
            db.execute("DELETE FROM journal")
        with self.assertRaises(ValueError):
            recover(self.copy, self.expected, self.target, 1)
        self.assertFalse(self.target.exists())

    def test_existing_target(self):
        self.target.write_bytes(b"preserve")
        with self.assertRaises(ValueError):
            recover(self.copy, self.expected, self.target, 1)
        self.assertEqual(self.target.read_bytes(), b"preserve")

    def test_bad_file(self):
        self.copy.write_bytes(b"corrupted backup")
        with self.assertRaises(sqlite3.DatabaseError):
            recover(self.copy, self.expected, self.target, 1)
        self.assertFalse(self.target.exists())
