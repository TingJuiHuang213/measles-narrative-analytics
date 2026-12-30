"""Past-only calculations on fixed historical, retrospectively retrieved weekly observations."""
import argparse, itertools, json
from pathlib import Path
import numpy as np
import pandas as pd

CHANNELS={'Bluesky':'literal_measles_posts','Search':'gt_us_common_scale','CDC_B2':'cdc_cases'}
SMOOTHS=('raw','mean3','median3','ewma03')
def smooth(s,method):
    if method=='raw': return s.copy()
    if method=='mean3': return s.rolling(3,min_periods=3).mean()
    if method=='median3': return s.rolling(3,min_periods=3).median()
    if method=='ewma03': return s.ewm(alpha=.3,adjust=False).mean()
    raise ValueError(method)
def detector(s,window=4,k=2,method='raw',persist=2):
    # Each transformed observation uses the current completed week and earlier weeks only.
    z=smooth(np.log(s.clip(lower=.5)),method)
    past=z.shift(1)
    base=past.rolling(window,min_periods=window).median()
    mad=past.rolling(window,min_periods=window).apply(lambda xs: np.median(np.abs(xs-np.median(xs))),raw=True)
    noise=(1.4826*mad).clip(lower=np.log(1.2))
    score=(z-base)/noise
    flag=(score>=k).where(score.notna())
    sustained=(flag.astype(float).rolling(persist,min_periods=persist).sum()>=persist).where(flag.astype(float).rolling(persist,min_periods=persist).count()==persist)
    prev=sustained.shift(1)
    onset=(sustained.eq(True)&~prev.eq(True)).where(sustained.notna())
    return pd.DataFrame({'smoothed_log':z,'baseline_log':base,'noise_log':noise,'score':score,'exceeds':flag,'sustained':sustained,'onset':onset})
def outcomes(cases,h=4,fraction=.5,absolute=20):
    # B2 retrospective outcome: any of next h weeks reaches max(+20,+50%) above this week's level.
    future=pd.concat([cases.shift(-i) for i in range(1,h+1)],axis=1)
    target=cases+np.maximum(absolute,fraction*cases)
    return ((future.max(axis=1)>=target)).where(future.notna().all(axis=1))
def metrics(alert,y,mask):
    a=alert[mask].astype(bool); y=y[mask].astype(bool)
    tp=int((a&y).sum());fp=int((a&~y).sum());fn=int((~a&y).sum());tn=int((~a&~y).sum())
    return dict(n=len(y),positive_weeks=int(y.sum()),alert_weeks=int(a.sum()),tp=tp,fp=fp,fn=fn,tn=tn,
                precision=tp/(tp+fp) if tp+fp else np.nan,recall=tp/(tp+fn) if tp+fn else np.nan,
                false_positive_rate=fp/(fp+tn) if fp+tn else np.nan,outcome_prevalence=float(y.mean()) if len(y) else np.nan)
def combine(a,b,kind):
    valid=a.notna()&b.notna()
    return ((a.eq(True)|b.eq(True)) if kind=='OR' else (a.eq(True)&b.eq(True))).where(valid)
def onset(s): return (s.eq(True)&~s.shift(1).eq(True)).where(s.notna())
def main():
    p=argparse.ArgumentParser();p.add_argument('--inputs',type=Path,default=Path('inputs'));p.add_argument('--out',type=Path,default=Path('results'));a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    d=pd.read_csv(a.inputs/'extended_weekly_aligned.csv',parse_dates=['week_start']).set_index('week_start')
    assert len(d)==101 and d.index.is_unique and d.index.to_series().diff().dropna().eq(pd.Timedelta(days=7)).all()
    assert d[list(CHANNELS.values())].notna().all().all()
    outcomes_cols={f'y_h{h}_abs{ab}_rel{rel}':outcomes(d.cdc_cases,h,rel,ab) for h,ab,rel in [(2,20,.5),(4,20,.5),(4,10,.25),(4,40,1),(6,20,.5)]}
    y=outcomes_cols['y_h4_abs20_rel0.5']
    primary=d.copy()
    for c,field in CHANNELS.items():
        q=detector(d[field]);primary=primary.join(q.add_prefix(c+'_'))
        primary[c+'_pct_change']=d[field].pct_change(fill_method=None)
        primary[c+'_log_growth']=np.log(d[field].clip(lower=.5)).diff()
        for meth in SMOOTHS[1:]:primary[c+'_'+meth]=smooth(d[field],meth)
    for name in ['OR','AND']:
        primary[name+'_sustained']=combine(primary.Bluesky_sustained,primary.Search_sustained,name)
        primary[name+'_onset']=onset(primary[name+'_sustained'])
    for n,v in outcomes_cols.items():primary[n]=v
    primary.to_csv(a.out/'weekly_detector.csv')
    events=[]; main_metrics=[]
    for c in ['Bluesky','Search','OR','AND','CDC_B2']:
        state=primary[c+'_sustained']; start=primary[c+'_onset']
        if c!='CDC_B2':
            for mode,alert in [('state',state),('onset',start)]:
                mask=alert.notna()&y.notna()
                main_metrics.append(dict(channel=c,mode=mode,scope='all_eligible',**metrics(alert,y,mask)))
                common=mask&(np.arange(len(d))>=15)
                main_metrics.append(dict(channel=c,mode=mode,scope='common_after_15',**metrics(alert,y,common)))
        for i,t in enumerate(d.index):
            if not bool(start.eq(True).iloc[i]):continue
            end=i
            while end+1<len(d) and state.eq(True).iloc[end+1]:end+=1
            future=d.cdc_cases.iloc[i+1:i+5]
            events.append(dict(channel=c,confirmation_week=t.date(),confirmation_available_no_earlier_than=(t+pd.Timedelta(days=7)).date(),duration_weeks=end-i+1,episode_right_censored=end==len(d)-1,
              b2_cases_at_confirmation=d.cdc_cases.iloc[i],next4_max_b2=int(future.max()) if len(future)==4 else np.nan,future_rise=y.iloc[i],bluesky=d.literal_measles_posts.iloc[i],search=d.gt_us_common_scale.iloc[i]))
    pd.DataFrame(events).to_csv(a.out/'alert_episodes.csv',index=False);pd.DataFrame(main_metrics).to_csv(a.out/'channel_comparison.csv',index=False)
    # Sweep outcome and detector assumptions. Keep all configurations; no selection by performance.
    grid=[]
    for w,k,m,persistence in itertools.product([4,6,8,12],[1.5,2,3],SMOOTHS,[1,2]):
        bs=detector(d.literal_measles_posts,w,k,m,persistence).sustained
        gt=detector(d.gt_us_common_scale,w,k,m,persistence).sustained
        for ch,s in [('Bluesky',bs),('Search',gt),('OR',combine(bs,gt,'OR')),('AND',combine(bs,gt,'AND'))]:
            for n,o in outcomes_cols.items():
                mask=s.notna()&o.notna()&(np.arange(len(d))>=15)
                grid.append(dict(window=w,k=k,smoothing=m,persistence=persistence,channel=ch,outcome=n,**metrics(s,o,mask)))
    pd.DataFrame(grid).to_csv(a.out/'sensitivity_grid.csv',index=False)
    # Wave summaries are retrospective descriptors only; do not feed detector.
    basins=pd.read_csv(a.inputs/'cdc_wave_basins.csv')
    print(basins.columns)
    # use the preserved basin column names.
    rows=[]
    for j,b in basins.iterrows():
        start=pd.Timestamp(b.iloc[1]);end=pd.Timestamp(b.iloc[2])
        wave=d.loc[start:end]
        for c,field in CHANNELS.items():
            s=wave[field]; peak=s.idxmax();v=s.max();pre=s.loc[:peak];post=s.loc[peak:]
            f=primary.loc[start:peak,c+'_onset'];ex=primary.loc[start:peak,c+'_exceeds'];after=post.iloc[1:];half=after[after<=.5*v]
            rows.append(dict(wave=j+1,channel=c,basin_start=start.date(),basin_end=end.date(),peak_week=peak.date(),peak=v,
                 first_past_only_exceed_before_or_at_peak=next((i.date() for i,x in ex.items() if pd.notna(x) and x),None),
                 first_past_only_alert_before_or_at_peak=next((i.date() for i,x in f.items() if pd.notna(x) and x),None),
                 largest_raw_weekly_increase=float(pre.diff().max()),largest_log_increase=float(np.log(pre.clip(lower=.5)).diff().max()),
                 weeks_after_peak_observed=len(after),weeks_to_half_peak=int((half.index[0]-peak).days/7) if len(half) else np.nan,
                 half_peak_observed=bool(len(half)),last_observed_to_peak=float(post.iloc[-1]/v)))
    pd.DataFrame(rows).to_csv(a.out/'wave_dynamics.csv',index=False)
    r=d.literal_measles_posts.corr(d.gt_us_common_scale); rd=np.log(d.literal_measles_posts.clip(lower=.5)).diff().corr(np.log(d.gt_us_common_scale.clip(lower=.5)).diff())
    (a.out/'summary.json').write_text(json.dumps(dict(n_weeks=len(d),level_corr=r,log_change_corr=rd,primary=dict(window=4,k=2,smoothing='raw',persistence=2),n_grid=len(grid)),indent=2))
if __name__=='__main__':main()
