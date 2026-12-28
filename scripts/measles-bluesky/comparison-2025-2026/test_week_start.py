import unittest
from datetime import date
from compare_bluesky_years import sunday
class WeekStartTests(unittest.TestCase):
    def test_sunday(self): self.assertEqual(sunday(date(2025,1,5)),date(2025,1,5))
    def test_monday(self): self.assertEqual(sunday(date(2025,1,6)),date(2025,1,5))
    def test_saturday(self): self.assertEqual(sunday(date(2025,1,11)),date(2025,1,5))
if __name__=='__main__': unittest.main()
