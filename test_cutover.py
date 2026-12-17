import sqlite3
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from cutover import create, state, write, switch, PRIMARY, STANDBY


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = Path(tmp.name) / "lease.db"
        self.db, self.peer = sqlite3.connect(path), sqlite3.connect(path)
        for conn in (self.db, self.peer):
            self.addCleanup(conn.close)
        create(self.db)
        self.initial = state(self.db)

    def test_fail_closed(self):
        for fixture in ("stale", "corrupt", "pending"):
            self.assertTrue(switch(self.db, self.initial, fixture))
            self.assertEqual(state(self.peer), self.initial)

    def test_post_switch_probe(self):
        with self.assertRaises(ConnectionError):
            switch(self.db, self.initial, probe=False)
        self.assertEqual(state(self.peer), self.initial)

    def test_competing_operators(self):
        switch(self.db, self.initial)
        with self.assertRaises(RuntimeError):
            switch(self.peer, self.initial)

    def test_new_data(self):
        write(self.peer, PRIMARY, 1)
        with self.assertRaises(RuntimeError):
            switch(self.db, self.initial)

    def test_failback_fences_old_session(self):
        switch(self.db, self.initial)
        with self.assertRaises(PermissionError):
            write(self.peer, PRIMARY, 1)
        write(self.peer, STANDBY, 2)
        switch(self.db, state(self.db))
        with self.assertRaises(PermissionError):
            write(self.peer, PRIMARY, 1)
        write(self.db, PRIMARY, 3)
        self.assertEqual(state(self.peer), (PRIMARY, 3, 2))

    def test_unknown(self):
        with self.assertRaises(ValueError):
            switch(self.db, self.initial, "typo")
