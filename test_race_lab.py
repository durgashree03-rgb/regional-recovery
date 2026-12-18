import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from race_lab import race, trial
from cutover import create, state, switch, write, PRIMARY, STANDBY


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "active"
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        create(self.db)

    def test_two_promoters_only_one_wins(self):
        baseline = state(self.db)
        outcomes = race(self.path, [lambda db: switch(db, baseline)] * 2)
        self.assertCountEqual(outcomes, ["committed", "conflict"])
        self.assertEqual(state(self.db), (STANDBY, 2, 0))

    def test_changed_watermark_stops_switch(self):
        before = state(self.db)
        write(self.db, PRIMARY, 1)
        self.assertEqual(race(self.path, [lambda db: switch(db, before)]), ["conflict"])
        self.assertEqual(state(self.db), (PRIMARY, 1, 1))

    def test_old_epoch_cannot_return(self):
        for _ in range(2):
            self.assertEqual(switch(self.db, state(self.db)), [])
        with self.assertRaises(PermissionError):
            write(self.db, PRIMARY, 1)
        self.assertEqual(state(self.db), (PRIMARY, 3, 0))

    def test_race_restore_and_next_write(self):
        for n in (1, 4, 8):
            with self.subTest(workers=n):
                result = trial(n)
                self.assertIn(result["original_writes"], (0, n))
                self.assertEqual(result["stale_rejected"], 2)

    def test_worker_failure_propagates(self):
        with self.assertRaises(sqlite3.OperationalError):
            race(self.path, [lambda db: db.execute("SELECT * FROM absent")])

    def test_switch_first_rejects_all_previous_writers(self):
        self.assertEqual(switch(self.db, state(self.db)), [])
        attempts = race(self.path, [lambda db: write(db, PRIMARY, 1)] * 4)
        self.assertEqual(attempts, ["fenced"] * 4)
        self.assertEqual(state(self.db), (STANDBY, 2, 0))
        write(self.db, STANDBY, 2)
        self.assertEqual(state(self.db), (STANDBY, 2, 1))
