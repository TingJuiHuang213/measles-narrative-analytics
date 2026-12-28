import datetime as dt
import unittest
from build_bluesky_weekly import sunday, date_utc

class TestWeekStart(unittest.TestCase):
    def test_sunday(self):
        self.assertEqual(sunday(dt.date(2026,9,6)),dt.date(2026,9,6))
    def test_monday(self):
        self.assertEqual(sunday(dt.date(2026,9,7)),dt.date(2026,9,6))
    def test_saturday(self):
        self.assertEqual(sunday(dt.date(2026,9,12)),dt.date(2026,9,6))
    def test_utc_conversion(self):
        self.assertEqual(date_utc("2026-09-06T00:30:00+08:00"),dt.date(2026,9,5))
if __name__ == "__main__":
    unittest.main()
