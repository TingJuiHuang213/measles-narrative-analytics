"""Produce participant-private per-post comparisons and aggregate validation metrics.

The original model labels and independently submitted human labels are immutable inputs.
Recomputes metrics via direct sets and cross-checks the frozen scorer's output.
"""
from pathlib import Path
import csv,json,hashlib
from statistics import mean
ROOT=Path(__file__).resolve().parent
I=ROOT/'inputs'; R=ROOT/'results'
ai_path=I/'narrative_pilot_labels.csv'
human_path=I/'dec30_human_labels.csv'
def read(p,col):
    with p.open(newline='',encoding='utf-8-sig') as f:
        d=list(csv.DictReader(f))
    m={x['sample_id']:(set(x[col].split(';')),x['uncertain']) for x in d}
    assert len(d)==len(m)==16
    return m
a=read(ai_path,'labels'); h=read(human_path,'human_labels')
assert set(a)==set(h)
assert set(a)=={f'{g}{i:02d}' for g in 'ABCD' for i in range(1,5)}
rows=[]
for k in sorted(a):
    al,au=a[k]; hl,hu=h[k]
    rows.append({'sample_id':k,'stratum':k[0],'ai_labels':';'.join(sorted(al)),'human_labels':';'.join(sorted(hl)),
                 'ai_only':';'.join(sorted(al-hl)),'human_only':';'.join(sorted(hl-al)),
                 'exact':int(al==hl),'jaccard':len(al&hl)/len(al|hl),
                 'ai_uncertain':au,'human_uncertain':hu})
result=json.loads((R/'new_independent_review.json').read_text())
assert sum(r['exact'] for r in rows)==result['exact_matches']
assert abs(mean(r['jaccard'] for r in rows)-result['mean_jaccard'])<1e-12
for c,v in result['by_code'].items():
    flags=[(c in a[k][0],c in h[k][0]) for k in a]
    assert [flags.count(x) for x in [(True,True),(True,False),(False,True),(False,False)]]==[v[k] for k in ['both','ai_only','human_only','neither']]
with (R/'new_review_comparison_PRIVATE.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
with (R/'new_review_per_code.csv').open('w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=['code','both','ai_only','human_only','neither','agreement','positive_agreement'])
    w.writeheader();w.writerows([dict(code=c,**v) for c,v in result['by_code'].items()])
summary={'date':'2026-12-30','n_new_paired':16,'n_prior_paired':20,'total_reviewed_across_separate_pilots':36,
         'ai_assignments':sum(len(a[k][0]) for k in a),'human_assignments':sum(len(h[k][0]) for k in h),
         'shared_assignments':sum(len(a[k][0]&h[k][0]) for k in a),
         'by_stratum':{g:{'n':4,'exact':sum(r['exact'] for r in rows if r['stratum']==g),
                         'mean_jaccard':mean(r['jaccard'] for r in rows if r['stratum']==g)} for g in 'ABCD'},
         'frozen_ai_sha256':hashlib.sha256(ai_path.read_bytes()).hexdigest(),
         'human_input_sha256':hashlib.sha256(human_path.read_bytes()).hexdigest(),
         'independent_arithmetic_crosscheck':'PASS',
         'limitation':'Single human reviewer; four diagnostic windows, not a representative sample; separate pilots not pooled; no accuracy or generalizability claim.'}
(R/'new_review_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
