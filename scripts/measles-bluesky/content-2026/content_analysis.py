"""Exploratory AI-assisted content cues and unsupervised text clusters.
Private Bluesky JSONL or ZIP is required. No individual text, account or URI
is written to aggregate output. Optional local-only blind sample is separate.
All time series and thresholds are fixed before association calculations.
"""
import argparse, collections as C, datetime as dt, hashlib, json, re, zipfile
from pathlib import Path
import numpy as np
import pandas as pd
from scipy.stats import pearsonr
from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.cluster import MiniBatchKMeans
from sklearn.linear_model import LinearRegression
from sklearn.model_selection import LeaveOneOut
from sklearn.metrics import mean_absolute_error
from threadpoolctl import threadpool_limits

UTC=dt.timezone.utc
START=dt.date(2026,9,1); END=dt.date(2026,12,22)
LITERAL=re.compile(r"\bmeasles\b",re.I)
PA=re.compile(r"\b(?:Pennsylvania|Philadelphia)\b",re.I)
URL=re.compile(r'(?:https?://|www\.)[^\s<>]+',re.I)
HANDLE=re.compile(r'(?<!\w)@[\w.\-]+')
EMAIL=re.compile(r'\b[\w.+-]+@[\w.-]+\.[A-Z]{2,}\b',re.I)
# These are surface cues, not ground-truth intent categories. Nonexclusive.
PATTERNS={
 'experience_cue':r"\b(?:i|we|my|our)\b[^.!?\n]{0,65}\b(?:had|caught|contracted|got|have|has|exposed|sick|diagnosed|infected|remember|vaccinated|hospitali[sz]ed|suffered|lived through)\b[^.!?\n]{0,55}\b(?:measles|mmr|vaccin\w*)\b|\b(?:i|we|my|our)\b[^.!?\n]{0,45}\bmeasles\b[^.!?\n]{0,45}\b(?:as a child|when i was|when we were|years ago|last week|last month|hospitali[sz]ed|diagnosed|exposure|infection)\b",
 'question_cue':r"\b(?:what|when|where|why|how|who|which|does|do|did|can|could|is|are|has|have|should|would|anyone|anybody)\b[^?\n]{0,160}\?",
 'outbreak_update_cue':r"\b(?:\d[\d,.]*\s+(?:confirmed\s+|new\s+|reported\s+|measles[- ]related\s+|measles[- ]associated\s+|measles\s+)?(?:cases?|deaths?|fatalities|hospitali[sz]ations?)|(?:cases?|deaths?|fatalities)\s+(?:rose|rise|reached|reach|top|topped|hit|surge|increase|increased|reported|confirmed)|(?:reports?|reported|confirms?|confirmed|announces?|announced)\s+[^.!?\n]{0,45}\b(?:cases?|deaths?|outbreak|measles)|elimination status|measles[- ]free|(?:lost|loses|loss of)\s+[^.!?\n]{0,35}\b(?:status|elimination)|(?:third|fourth|fifth|sixth|second|first|additional|another)\s+(?:measles[- ]related\s+|measles[- ]associated\s+|measles\s+)?death)\b",
 'attribution_cue':r"\b(?:according to|reported by|reports? that|reported that|officials said|officials say|health department said|CDC says|CDC said|PAHO says|news release|via\s+(?:reuters|ap|cnn|bbc|nyt|cdc)|Reuters|Associated Press|Wall Street Journal)\b",
 'interpretation_cue':r"\b(?:because|due to|as a result|therefore|this means|this suggests|which means|explains why|the reason|caused by|consequence of|driven by|thanks to|attribut\w+ to)\b",
 'reaction_cue':r"\b(?:worried|worry|concerned|scared|frightened|terrified|terrifying|horrifying|horrible|heartbreaking|tragic|tragedy|sad|outraged|angry|furious|maddening|disgust\w*|unbelievable|ridiculous|shocking|outrage|appalling)\b",
 'institution_politics_cue':r"\b(?:RFK(?:\s*Jr\.?)?|Kennedy|Trump|HHS|administration|Shapiro|Fetterman|Biden|Congress|Republicans?|Democrats?|GOP|MAGA|government|federal policy|vaccine policy|politic\w*|secretary of health)\b",
 'vaccination_topic':r"\b(?:vaccin\w*|MMR|immuniz\w*|immunis\w*)\b",
 'elimination_topic':r"\b(?:elimination status|measles[- ]free|measles(?: is| was| has been| no longer| is no longer) eliminated|eliminated measles)\b",
 'mortality_topic':r"\b(?:death[s]?|died|dead|fatal(?:ity|ities)?|dying)\b",
 'pregnancy_topic':r"\b(?:congenital|pregnan\w*|newborns?|born with measles|in utero|fetus|foetus)\b",
}
REG={k:re.compile(v,re.I) for k,v in PATTERNS.items()}
CUE_KEYS=list(PATTERNS)[:7]+['source_cue'] # source_cue is link OR textual attribution
TOPIC_KEYS=list(PATTERNS)[7:]
SIGS=['api_posts','literal_posts','english_literal','exact_text_unique_week']+CUE_KEYS+TOPIC_KEYS
WINDOWS=[
 ('Nov 11-13','2026-11-11','2026-11-14',False),
 ('Nov 14','2026-11-14','2026-11-15',False),
 ('Nov 15-16','2026-11-15','2026-11-17',False),
 ('Nov 17-18','2026-11-17','2026-11-19',False),
 ('Nov 19-21','2026-11-19','2026-11-22',False),
 ('Sep 13-19 PA mention','2026-09-13','2026-09-20',True),
 ('Sep 13-19 all','2026-09-13','2026-09-20',False),
]
def sunday(d):return d-dt.timedelta(days=(d.weekday()+1)%7)
def clean(s):
    s=EMAIL.sub(' ',URL.sub(' ',HANDLE.sub(' ',s)))
    return re.sub(r'\s+',' ',s.lower()).strip()
def redact(s):
    s=EMAIL.sub('[EMAIL]',URL.sub('[LINK]',HANDLE.sub('[HANDLE]',s)))
    s=re.sub(r'\b(?:[\w.-]+\.)+(?:com|org|net|gov|social|co|edu|io)/\S*','[LINK]',s,flags=re.I)
    return re.sub(r'\s+',' ',s).strip()
def link(p,t):
    if URL.search(t):return True
    for f in p['record'].get('facets') or []:
        if any(isinstance(x.get('uri'),str) and x['uri'].startswith(('http://','https://')) for x in f.get('features',[])):return True
    for e in (p.get('embed'),p['record'].get('embed')):
        if isinstance(e,dict) and (isinstance(e.get('external'),dict) or isinstance((e.get('media') or {}).get('external'),dict)):return True
    return False
def read_posts(path):
    if zipfile.is_zipfile(path):
        with zipfile.ZipFile(path) as z:
            names=[name for name in z.namelist() if name.rsplit('/',1)[-1]=='bluesky_measles.jsonl']
            if len(names)!=1:raise ValueError('Expected exactly one bluesky_measles.jsonl in ZIP')
            with z.open(names[0]) as f:
                for i,line in enumerate(f,1):yield i,json.loads(line)
    else:
        with path.open(encoding='utf-8') as f:
            for i,line in enumerate(f,1):yield i,json.loads(line)
def keystratum(r):
    d=r['date']
    if '2026-09-13'<=d<'2026-09-20' and r['pa']:return 'PA'
    if '2026-11-11'<=d<'2026-11-14':return 'Nov11-13'
    if d=='2026-11-14':return 'Nov14'
    if '2026-11-15'<=d<'2026-11-17':return 'Nov15-16'
    if '2026-11-17'<=d<'2026-11-19':return 'Nov17-18'
    if '2026-11-19'<=d<'2026-11-22':return 'Nov19-21'
    return 'Other'
def sample_records(records,private_dir):
    # Stable hashed ordering of URI with fixed salt, blind sample ID independent of outcomes.
    # 7 strata x 8 = 56 random English-tagged texts; 8 unique extra experience/question candidates.
    by=C.defaultdict(list)
    for r in records:
        if r['english_literal']:by[keystratum(r)].append(r)
    s=[]; picked=set()
    def choose(rows,n,group):
        elig=[x for x in rows if x['line'] not in picked]
        for x in sorted(elig,key=lambda x:hashlib.sha256(('measles-content-pilot-v1|'+x['uri']).encode()).hexdigest())[:n]:
            s.append((group,x));picked.add(x['line'])
    for g in ('PA','Nov11-13','Nov14','Nov15-16','Nov17-18','Nov19-21','Other'):choose(by[g],8,g)
    en=[r for r in records if r['english_literal']]
    choose([r for r in en if r['experience_cue']],4,'enriched_experience')
    choose([r for r in en if r['question_cue']],4,'enriched_question')
    sample=[];private=[]
    for i,(g,r) in enumerate(s,1):
        ID=f'S{i:03d}'
        sample.append(dict(sample_id=ID,stratum=g,**{k:int(r[k]) for k in CUE_KEYS},**{'topic_cluster':r['cluster']}))
        private.append(dict(sample_id=ID,stratum=g,jsonl_line=r['line'],created_utc=r['created_utc'],redacted_text=redact(r['text'])))
    if private_dir:
        private_dir.mkdir(parents=True,exist_ok=True)
        pd.DataFrame(private).to_csv(private_dir/'PRIVATE_blind_sample.csv',index=False)
    return pd.DataFrame(sample)
def classify_topics(records):
    # Unsupervised, fit only distinct cleaned English-tagged literal bodies; no surveillance data.
    unique=sorted({clean(r['text']) for r in records if r['english_literal'] and clean(r['text'])})
    stop=sorted(set(ENGLISH_STOP_WORDS)|{'measles','http','https','www','com','org','amp','rt','bsky','social'})
    v=TfidfVectorizer(stop_words=stop,ngram_range=(1,2),min_df=15,max_df=.70,max_features=10000,sublinear_tf=True,dtype=np.float32)
    X=v.fit_transform(unique)
    nz=np.asarray(X.getnnz(axis=1)>0).ravel()
    km=MiniBatchKMeans(n_clusters=8,random_state=417,batch_size=2048,n_init=5,max_iter=100)
    with threadpool_limits(limits=2):
        km.fit(X[nz])
        all_en=[r for r in records if r['english_literal']]
        T=v.transform([clean(r['text']) for r in all_en])
        valid=np.asarray(T.getnnz(axis=1)>0).ravel()
        preds=km.predict(T[valid])
    for r in records:r['cluster']='unassigned'
    for r,k in zip([r for r,ok in zip(all_en,valid) if ok],preds):r['cluster']=f'C{k+1}'
    terms=v.get_feature_names_out()
    topic=pd.DataFrame([{'cluster':f'C{i+1}','top_terms':' | '.join(terms[np.argsort(-center)[:18]]),'assigned_english_records':sum(r['cluster']==f'C{i+1}' for r in records)} for i,center in enumerate(km.cluster_centers_)])
    return topic,dict(fit_unique_cleaned_english=len(unique),fit_nonzero_vectors=int(nz.sum()),vocabulary_size=len(terms),clustered_records=int(valid.sum()),unassigned_english=int((~valid).sum()))
def calc_stats(d,window,series):
    X=d[series].to_numpy(float);G=d.gt_us.to_numpy(float);Y=d.cdc_us_cases.to_numpy(float)
    n=len(X)
    r=lambda a,b:float(pearsonr(a,b).statistic) if len(a)>=3 and np.std(a)>0 and np.std(b)>0 else np.nan
    # First differences only between originally consecutive calendar weeks.
    ix=np.array([False]+[int((pd.Timestamp(b)-pd.Timestamp(a)).days)==7 for a,b in zip(d.week_start.iloc[:-1],d.week_start.iloc[1:])])
    difx=np.diff(X,prepend=np.nan)[ix];dify=np.diff(Y,prepend=np.nan)[ix];difg=np.diff(G,prepend=np.nan)[ix]
    # Partial correlation after residualizing both variables against GT; descriptive only.
    design=G[:,None]
    rx=X-LinearRegression().fit(design,X).predict(design)
    ry=Y-LinearRegression().fit(design,Y).predict(design)
    # Leave-one-week-out contemporaneous case reconstruction, not chronological forecast.
    p0=[];p1=[];both=np.c_[G,X]
    for tr,te in LeaveOneOut().split(G):
        p0.append(LinearRegression().fit(design[tr],Y[tr]).predict(design[te])[0])
        p1.append(LinearRegression().fit(both[tr],Y[tr]).predict(both[te])[0])
    return dict(window=window,signal=series,n=n,first_diff_n=int(ix.sum()),pearson_gt=r(X,G),pearson_cdc=r(X,Y),
                firstdiff_gt=r(difx,difg),firstdiff_cdc=r(difx,dify),partial_cdc_given_gt=r(rx,ry),
                loo_gt_only_mae=float(mean_absolute_error(Y,p0)),loo_gt_plus_signal_mae=float(mean_absolute_error(Y,p1)),
                peak_week=d.iloc[int(np.argmax(X))].week_start,peak_count=int(max(X)))
def prior_case_mae(d,window,series):
    # Prior week case values from the later retrospective snapshot, NOT an as-of release.
    # Use the previous calendar week even if omitted in the sensitivity window.
    d=d.dropna(subset=['prior_cdc_reconstructed'])
    base=d[['gt_us','prior_cdc_reconstructed']].to_numpy(float)
    y=d.cdc_us_cases.to_numpy(float); x=d[series].to_numpy(float)
    plus=np.c_[base,x]; p0=[];p1=[]
    for tr,te in LeaveOneOut().split(y):
        p0.append(LinearRegression().fit(base[tr],y[tr]).predict(base[te])[0])
        p1.append(LinearRegression().fit(plus[tr],y[tr]).predict(plus[te])[0])
    return dict(window=window,signal=series,n=len(d),loo_gt_prior_cdc_mae=mean_absolute_error(y,p0),
                loo_gt_prior_cdc_plus_signal_mae=mean_absolute_error(y,p1))

def aggregate(records,api,out):
    f=pd.DataFrame([{k:v for k,v in r.items() if k not in ('text','uri','line','created_utc')} for r in records])
    countcols=['literal_posts','english_literal']+CUE_KEYS+TOPIC_KEYS+['any_cue']
    cc=[f'C{i}' for i in range(1,9)]+['unassigned']
    for c in cc:f['cluster_'+c]=(f.cluster==c).astype(int)
    def ag(g):return {**{k:int(g[k].sum()) for k in countcols+['cluster_'+c for c in cc]},'exact_text_distinct':int(g.text_digest.nunique())}
    daily=[]
    for d in pd.date_range(START,END-dt.timedelta(days=1)):
        dd=d.date().isoformat();g=f[f.date==dd]
        daily.append(dict(date=dd,week_start=sunday(d.date()).isoformat(),api_posts=api[dd],**ag(g)))
    pd.DataFrame(daily).to_csv(out/'daily_content.csv',index=False)
    # Hourly content data for selected event intervals; no account IDs.
    h=[]
    for b,e in [('2026-09-13','2026-09-20'),('2026-11-11','2026-11-22')]:
        for t in pd.date_range(b,e,inclusive='left',freq='h',tz='UTC'):
            hour=t.isoformat();g=f[f.hour==hour]
            h.append(dict(hour_start_utc=hour,**ag(g)))
    pd.DataFrame(h).to_csv(out/'hourly_content.csv',index=False)
    weekly=[]
    for w,g in f.groupby('week_start'):
        weekly.append(dict(week_start=w,api_posts=sum(n for d,n in api.items() if sunday(dt.date.fromisoformat(d)).isoformat()==w),**ag(g)))
    w=pd.DataFrame(weekly).rename(columns={'exact_text_distinct':'exact_text_unique_week'})
    windows=[]
    for name,b,e,pa in WINDOWS:
        sub=f[(f.date>=b)&(f.date<e)]
        if pa:sub=sub[sub.pa]
        windows.append(dict(window=name,**ag(sub)))
    pd.DataFrame(windows).to_csv(out/'event_window_content.csv',index=False)
    return w

def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--posts',type=Path,required=True);a.add_argument('--baseline',type=Path,required=True);a.add_argument('--out',type=Path,required=True)
    a.add_argument('--private-dir',type=Path,help='Optional local private folder outside aggregate output. Contains text and row pointers; never share.')
    args=a.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    if args.private_dir and args.private_dir.resolve().is_relative_to(out.resolve()):raise ValueError('Private folder must be separate from output')
    records=[];api=C.Counter();seen=set();audit=C.Counter()
    for i,p in read_posts(args.posts):
        audit['jsonl_rows']+=1
        uri=p['uri']
        if uri in seen:audit['duplicate_uri']+=1;continue
        seen.add(uri)
        r=p['record'];t=dt.datetime.fromisoformat(r['createdAt'].replace('Z','+00:00')).astimezone(UTC);d=t.date()
        if not START<=d<END:audit['outside_created_window']+=1;continue
        day=d.isoformat();api[day]+=1;text=r.get('text','')
        if not LITERAL.search(text):continue
        en=any(str(l).lower().split('-')[0]=='en' for l in (r.get('langs') or []))
        found={k:bool(v.search(text)) for k,v in REG.items()}
        found['source_cue']=bool(found['attribution_cue'] or link(p,text))
        records.append(dict(line=i,uri=uri,text=text,text_digest=hashlib.sha256(text.encode()).hexdigest(),created_utc=t.isoformat(),date=day,
            hour=t.replace(minute=0,second=0,microsecond=0).isoformat(),week_start=sunday(d).isoformat(),pa=bool(PA.search(text)),
            literal_posts=1,english_literal=int(en),any_cue=int(any(found[k] for k in CUE_KEYS)),**{k:int(v) for k,v in found.items()}))
    audit.update({'unique_uris':len(seen),'api_posts':sum(api.values()),'literal_posts':len(records),'english_literal':sum(r['english_literal'] for r in records)})
    assert len(seen)==80802 and audit['api_posts']==80801 and len(records)==63638 and audit['english_literal']==53611
    topic,topic_audit=classify_topics(records)
    topic.to_csv(out/'topic_clusters.csv',index=False)
    sample=sample_records(records,args.private_dir);sample.to_csv(out/'sample_cue_predictions.csv',index=False)
    w=aggregate(records,api,out)
    w.to_csv(out/'weekly_content_all.csv',index=False)
    base=pd.read_csv(args.baseline)
    d=base.merge(w,on='week_start',suffixes=('_prior',''),validate='1:1')
    assert len(d)==14 and (d.literal_measles_posts==d.literal_posts).all() and (d.api_posts_prior==d.api_posts).all()
    assert (d.literal_english_tagged==d.english_literal).all() and (d.literal_unique_exact_text_week==d.exact_text_unique_week).all()
    d['prior_cdc_reconstructed']=d.cdc_us_cases.shift(1)
    d.to_csv(out/'aligned_weekly_content.csv',index=False)
    # Both preidentified peak-containing weeks, individually and together, in addition to full window.
    frames={'all_14':d,'omit_nov15':d[d.week_start!='2026-11-15'],'omit_nov8_and_nov15':d[~d.week_start.isin(['2026-11-08','2026-11-15'])]}
    signals=SIGS+['cluster_C'+str(i) for i in range(1,9)]
    outrows=[calc_stats(fr,name,k) for name,fr in frames.items() for k in signals]
    pd.DataFrame(outrows).to_csv(out/'content_signal_metrics.csv',index=False,float_format='%.6f')
    pd.DataFrame([prior_case_mae(fr,name,k) for name,fr in frames.items() for k in signals]).to_csv(out/'prior_case_sensitivity.csv',index=False,float_format='%.6f')
    (out/'content_audit.json').write_text(json.dumps({**dict(audit),**topic_audit,'matched_weeks':14,'matched_literal_posts':int(d.literal_posts.sum()),'sample_n':len(sample),'sample_design':'7 fixed strata x 8 English-tagged records, 4 experience + 4 question cue enrichments; not representative','cue_validation':'unvalidated proxies; human review pending','source_purpose':'same original 2026 corpus; no new records or scientific results substituted'},indent=2)+'\n')
    print(topic.to_string(index=False));print('AUDIT',dict(audit),topic_audit,'sample',len(sample))
if __name__=='__main__': main()
