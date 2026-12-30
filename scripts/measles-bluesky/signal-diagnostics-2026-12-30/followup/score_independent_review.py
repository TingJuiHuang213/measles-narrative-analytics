"""Score genuine independently entered review decisions; never impute missing rows."""
import argparse,csv,json
from pathlib import Path
from statistics import mean
CODES=set('EQUSIRPO')
def load(path, label_col):
    with open(path,newline='',encoding='utf-8-sig') as f:
        rd=csv.DictReader(f)
        if not {'sample_id',label_col,'uncertain'}.issubset(rd.fieldnames or []): raise ValueError('Missing required fields')
        result={}
        for r in rd:
            k=r['sample_id']; l=set(r[label_col].strip().split(';')); u=r['uncertain']
            if not k or k in result or not l or not l<=CODES or ('O' in l and len(l)>1) or u not in {'0','1'}: raise ValueError(f'Invalid or duplicate decision: {k}')
            result[k]=(l,int(u))
    return result
def score(ai,human):
    if not human or not human.keys()<=ai.keys(): raise ValueError('No valid matched review or unknown sample IDs')
    ids=sorted(human)
    A=[ai[k][0] for k in ids]; H=[human[k][0] for k in ids]
    results={'n_ai':len(ai),'n_independent_human':len(ids),'n_unreviewed':len(ai)-len(ids),'exact_matches':sum(a==h for a,h in zip(A,H)),'exact_rate':mean(a==h for a,h in zip(A,H)),'mean_jaccard':mean(len(a&h)/len(a|h) for a,h in zip(A,H)),'ai_uncertain':sum(ai[k][1] for k in ids),'human_uncertain':sum(human[k][1] for k in ids),'by_code':{}}
    for c in sorted(CODES):
        tp=sum(c in a and c in h for a,h in zip(A,H)); fp=sum(c in a and c not in h for a,h in zip(A,H)); fn=sum(c not in a and c in h for a,h in zip(A,H)); tn=len(ids)-tp-fp-fn
        results['by_code'][c]={'both':tp,'ai_only':fp,'human_only':fn,'neither':tn,'agreement':(tp+tn)/len(ids),'positive_agreement':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None}
    results['limitation']='Agreement, not accuracy; diagnostic sample and single human reviewer. Unreviewed rows excluded.'
    return results
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('review_csv'); p.add_argument('--ai',default='inputs/narrative_pilot_labels.csv');p.add_argument('--out',default='results/new_independent_review.json'); a=p.parse_args()
    result=score(load(a.ai,'labels'),load(a.review_csv,'human_labels'))
    Path(a.out).write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result,indent=2))
