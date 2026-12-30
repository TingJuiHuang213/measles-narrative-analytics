import unittest
import numpy as np
import pandas as pd
from analyze_signals import detector,outcomes,combine,metrics,SMOOTHS
class Test(unittest.TestCase):
 def test_no_future_leak(self):
  s=pd.Series(np.arange(1,45)**1.8+np.sin(np.arange(44))*5)
  for m in SMOOTHS:
   for w in (4,8,12):
    a=detector(s,w,2,m,2)
    for end in (20,30,39):
     pd.testing.assert_frame_equal(a.iloc[:end],detector(s.iloc[:end],w,2,m,2))
     changed=s.copy();changed.iloc[end:]*=200
     pd.testing.assert_frame_equal(a.iloc[:end],detector(changed,w,2,m,2).iloc[:end])
 def test_independent_primary(self):
  d=pd.read_csv('inputs/extended_weekly_aligned.csv')
  for col in ('literal_measles_posts','gt_us_common_scale','cdc_cases'):
   v=np.log(np.maximum(.5,d[col].to_numpy()));f=[]
   for i,x in enumerate(v):
    if i<4:f.append(None);continue
    past=v[i-4:i];med=np.median(past);noise=max(np.log(1.2),1.4826*np.median(abs(past-med)))
    f.append(bool((x-med)/noise>=2))
   expected=[None if i==0 or f[i] is None or f[i-1] is None else bool(f[i] and f[i-1]) for i in range(len(f))]
   actual=detector(d[col]).sustained
   self.assertEqual(expected,[None if pd.isna(x) else bool(x) for x in actual])
 def test_outcome_censor(self):
  y=outcomes(pd.Series([10,8,31,20,30,50]),2,.5,20)
  self.assertTrue(y.iloc[0]);self.assertTrue(y.iloc[1]);self.assertFalse(y.iloc[2]);self.assertTrue(y.iloc[-2:].isna().all())
 def test_alignment_and_fusion(self):
  a=pd.Series([True,False,None,True]);b=pd.Series([False,True,True,True])
  self.assertEqual(combine(a,b,'AND').dropna().tolist(),[False,False,True])
  self.assertEqual(combine(a,b,'OR').dropna().tolist(),[True,True,True])
 def test_reported_output_confusion(self):
  q=pd.read_csv('results/channel_comparison.csv')
  self.assertTrue(((q.tp+q.fp+q.fn+q.tn)==q.n).all())
  self.assertTrue(((q.tp+q.fp)==q.alert_weeks).all())
  self.assertTrue(((q.tp+q.fn)==q.positive_weeks).all())
if __name__=='__main__':unittest.main()
