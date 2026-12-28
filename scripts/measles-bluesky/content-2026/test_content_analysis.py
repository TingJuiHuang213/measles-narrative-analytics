import unittest,datetime as dt
from content_analysis import sunday,LITERAL,PA,read_posts
class CalendarTests(unittest.TestCase):
    def test_sunday(self): self.assertEqual(sunday(dt.date(2026,11,15)),dt.date(2026,11,15))
    def test_monday(self): self.assertEqual(sunday(dt.date(2026,11,16)),dt.date(2026,11,15))
    def test_saturday(self): self.assertEqual(sunday(dt.date(2026,11,21)),dt.date(2026,11,15))
    def test_literal(self):
        self.assertTrue(LITERAL.search('MEASLES!'))
        self.assertFalse(LITERAL.search('nonmeasleslike'))
    def test_pa(self):
        self.assertTrue(PA.search('Philadelphia'))
        self.assertFalse(PA.search('PA'))
if __name__=='__main__':unittest.main()
