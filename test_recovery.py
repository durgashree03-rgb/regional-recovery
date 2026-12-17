import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from recovery import PRIMARY, STANDBY, assess, digest, drill, restore


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.page = b"<h1>Ready</h1>"
        self.manifest = {"source": PRIMARY, "destination": STANDBY,
                         "status": "completed", "sha256": digest(self.page)}

    def test_success(self):
        result = drill("healthy")
        self.assertEqual(result["decision"], "promote")
        self.assertFalse(result["previous_preserved"])

    def test_failed_drills_preserve_active_copy(self):
        for scenario, alert in [("stale", "recovery_point"), ("corrupt", "checksum"),
                                ("pending", "snapshot_unavailable")]:
            with self.subTest(scenario=scenario):
                result = drill(scenario)
                self.assertIn(alert, result["alerts"])
                self.assertTrue(result["previous_preserved"])

    def test_thresholds(self):
        self.assertEqual(assess(self.manifest, self.page, 60, 300), [])
        for age, elapsed in [(-1, 1), (61, 1), (1, 301), (1, -1)]:
            self.assertTrue(assess(self.manifest, self.page, age, elapsed))

    def test_wrong_destination(self):
        self.manifest["destination"] = PRIMARY
        self.assertIn("wrong_region", assess(self.manifest, self.page, 1, 1))

    def test_valid_checksum_but_bad_content(self):
        self.manifest["sha256"] = digest(b"error")
        self.assertEqual(assess(self.manifest, b"error", 1, 1), ["content_probe"])

    def test_missing_and_slow_restore(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / PRIMARY).mkdir()
            (root / STANDBY).mkdir()
            self.assertEqual(restore(root, self.manifest, 10), ["snapshot_missing"])
            (root / PRIMARY / "snapshot").write_bytes(self.page)
            ticks = iter([0, 301])
            self.assertEqual(restore(root, self.manifest, 10, ticks.__next__), ["recovery_time"])
            self.assertFalse((root / STANDBY / "index.html").exists())
