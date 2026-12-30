import unittest
from score_independent_review import score
class ReviewTest(unittest.TestCase):
    def test_partial(self):
        a={'A':({'U','S'},0),'B':({'R'},0),'C':({'O'},1)}
        h={'A':({'S'},0),'B':({'R'},1)}
        r=score(a,h)
        self.assertEqual(r['n_unreviewed'],1)
        self.assertEqual(r['exact_matches'],1)
        self.assertEqual(r['mean_jaccard'],.75)
        self.assertEqual(r['by_code']['E']['positive_agreement'],None)
    def test_missing(self):
        with self.assertRaises(ValueError):score({'A':({'S'},0)}, {})
    def test_unknown(self):
        with self.assertRaises(ValueError):score({'A':({'S'},0)}, {'Z':({'S'},0)})
if __name__=='__main__':unittest.main()
