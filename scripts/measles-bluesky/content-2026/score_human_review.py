"""Compare manually supplied labels with frozen AI pilot and surface cues; no raw text.
All 64 are required by default. A partial review must be explicitly requested.
"""
import argparse
import json
from pathlib import Path
import pandas as pd
CODES=['E','Q','U','S','I','R','P','O']
MAP={'E':'experience_cue','Q':'question_cue','U':'outbreak_update_cue','S':'source_cue','I':'interpretation_cue','R':'reaction_cue','P':'institution_politics_cue'}
def decode(s):
    a=set(str(s).strip().upper().split(';'))
    if not a or a-set(CODES) or ('O' in a and len(a)>1):raise ValueError('Use semicolon-separated valid labels; O exclusive')
    return a
def agreement(left,right,comparison):
    if not left or len(left)!=len(right):raise ValueError('Nonempty paired labels required')
    results=[]
    for k in CODES:
        a=[k in x for x in left]; b=[k in x for x in right]
        tp=sum(x and y for x,y in zip(a,b));fp=sum(x and not y for x,y in zip(a,b));fn=sum(not x and y for x,y in zip(a,b));tn=len(a)-tp-fp-fn
        results.append({'comparison':comparison,'code':k,'n':len(a),'both_positive':tp,'left_only':fp,'right_only':fn,'both_negative':tn,
            'raw_agreement':(tp+tn)/len(a),'positive_agreement':2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None})
    results.append({'comparison':comparison,'code':'exact_set_match','n':len(left),'raw_agreement':sum(x==y for x,y in zip(left,right))/len(left)})
    return results
def cues(d):
    return [{k for k,v in MAP.items() if getattr(r,v)} or {'O'} for r in d.itertuples()]
def fmt(a):return ';'.join(k for k in CODES if k in a)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package',type=Path,default=Path(__file__).parent);p.add_argument('--human',type=Path);p.add_argument('--allow-partial',action='store_true');p.add_argument('--out',type=Path,required=True);p.add_argument('--details',type=Path);p.add_argument('--summary',type=Path);a=p.parse_args()
    labels=pd.read_csv(a.package/'ai_pilot_labels.csv');cue=pd.read_csv(a.package/'sample_cue_predictions.csv')
    d=labels.rename(columns={'uncertain':'ai_uncertain'}).merge(cue,on='sample_id',validate='1:1')
    assert len(d)==64
    ai=[decode(x) for x in d.ai_labels]
    result=agreement(cues(d),ai,'cue_vs_AI')
    if a.human:
        h=pd.read_csv(a.human,keep_default_na=False)
        if set(h.columns)!={'sample_id','human_labels','uncertain'} or not len(h) or not h.sample_id.is_unique or not set(h.sample_id)<=set(d.sample_id):raise ValueError('Unique valid sample IDs and only the expected three columns required')
        if not a.allow_partial and len(h)!=len(d):raise ValueError('All 64 IDs required, or explicitly specify --allow-partial')
        if not set(h.uncertain)<= {0,1}:raise ValueError('Human uncertainty must be 0 or 1')
        x=d.merge(h.rename(columns={'uncertain':'human_uncertain'}),on='sample_id',validate='1:1')
        ai=[decode(v) for v in x.ai_labels]; hum=[decode(v) for v in x.human_labels]; c=cues(x)
        result+=agreement(ai,hum,'AI_vs_human')+agreement(c,hum,'cue_vs_human')+agreement(c,ai,'cue_vs_AI_reviewed_subset')
        details=[]
        for r,l,b,cu in zip(x.itertuples(),ai,hum,c):
            details.append({'sample_id':r.sample_id,'stratum':r.stratum,'ai_labels':fmt(l),'human_labels':fmt(b),'surface_cues':fmt(cu),'ai_uncertain':r.ai_uncertain,'human_uncertain':r.human_uncertain,'exact_set_match':int(l==b),'ai_only':fmt(l-b),'human_only':fmt(b-l),'set_jaccard':len(l&b)/len(l|b),'cue_exact_set_match':int(cu==b)})
        detail=pd.DataFrame(details)
        summary={'n_ai_pilot':len(d),'n_human_reviewed':len(x),'n_unreviewed':len(d)-len(x),'strata':detail.groupby('stratum').size().to_dict(),'n_ai_uncertain_in_reviewed':int(detail.ai_uncertain.sum()),'n_human_uncertain':int(detail.human_uncertain.sum()),'ai_human_exact_matches':int(detail.exact_set_match.sum()),'ai_human_exact_rate':float(detail.exact_set_match.mean()),'ai_human_mean_jaccard':float(detail.set_jaccard.mean()),'cue_human_exact_matches':int(detail.cue_exact_set_match.sum()),'cue_human_exact_rate':float(detail.cue_exact_set_match.mean()),'scope':'Partial review of first 20 original pilot samples, not representative; one human reviewer, no adjudication or gold standard.' if len(x)==20 and list(x.sample_id)==[f'S{i:03}' for i in range(1,21)] else 'Reviewed subset; no generalization or adjudication.'}
        if a.details:detail.to_csv(a.details,index=False,float_format='%.4f')
        if a.summary:a.summary.write_text(json.dumps(summary,indent=2)+'\n')
    pd.DataFrame(result).to_csv(a.out,index=False,float_format='%.4f')
if __name__=='__main__':main()
