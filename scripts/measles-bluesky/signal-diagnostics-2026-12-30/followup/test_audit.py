"""Independent assertions on the generated audit artifacts."""
import csv,unittest
from pathlib import Path
from datetime import date
ROOT=Path(__file__).resolve().parent
def rows(name):
    with (ROOT/name).open(newline='') as f:return list(csv.DictReader(f))
class AuditTests(unittest.TestCase):
    def test_original_records_preserved(self):
        old=rows('inputs/b1_observed_vintages.csv')
        new=rows('results/national_b1_b2_context.csv')
        k=lambda r:(r['window'],r['public_evidence_date'],r['reported_total'],r['source_url'])
        self.assertEqual(len(new),20)
        self.assertEqual(len({k(r) for r in new}),20)
        self.assertTrue({k(r) for r in old}<={k(r) for r in new})
    def test_no_incomplete_week_join(self):
        for r in rows('results/national_b1_b2_context.csv'):
            if r['week_end_exclusive']:
                lag=(date.fromisoformat(r['public_evidence_date'])-date.fromisoformat(r['week_end_exclusive'])).days
                self.assertTrue(0<=lag<7)
    def test_paired_revision(self):
        pairs=rows('results/sc_revision_audit.csv')
        self.assertEqual(len(pairs),12)
        for r in pairs:
            provisional,final=map(int,[r['provisional_cumulative'],r['final_cumulative']])
            self.assertEqual(int(r['missing_vs_final']),final-provisional)
            self.assertAlmostEqual(float(r['gap_pct_of_final']),100*(final-provisional)/final,places=2)
        jan=[r for r in pairs if r['line_list_date']=='2026-01-06'][0]
        self.assertEqual(int(jan['missing_vs_final']),201)
    def test_reddit_absence_not_zero(self):
        for r in rows('inputs/reddit_sampling_windows.csv'):
            self.assertEqual(r['observed_reddit_submissions'],'')
if __name__=='__main__':unittest.main()
