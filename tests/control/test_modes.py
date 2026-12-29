import unittest
from benchmarks.monitor import mode_for, compare_modes


class Modes(unittest.TestCase):
    def test_states(self):
        for state in ("waiting", "awake", "thinking", "talking", "listening"):
            self.assertEqual(mode_for(state, True), "awake")
        self.assertEqual(mode_for("sleep", True), "sleep")
        self.assertIsNone(mode_for("sleep", False))
        self.assertIsNone(mode_for("disabled", True))

    def test_means(self):
        rows = [dict(mode=m, security=s, cpu_pct=c) for m,s,c in (
            ("sleep",True,95), ("sleep",False,2), ("sleep",False,6),
            (None,False,99), ("awake",False,12))]
        stats = compare_modes(rows)
        self.assertEqual(stats["sleep"]["cpu_pct"], 4)
        self.assertEqual(stats["awake"]["cpu_pct"], 12)
        self.assertIsNone(compare_modes([])["awake"]["rss_mib"])
