"""Offline comparison of 2025 and 2026 Bluesky search-derived series.

The original 2026 common-window outputs and both CDC vintages remain unchanged.
No post text/URI/account is exported. Requires pandas and scipy.
"""
import argparse,collections as C, datetime as dt,json,re,zipfile,statistics,hashlib
from pathlib import Path
import pandas as pd
from scipy.stats import pearsonr,spearmanr

UTC=dt.timezone.utc
TERM=re.compile(r"\bmeasles\b",re.I)
PA=re.compile(r"\b(?:Pennsylvania|Philadelphia)\b",re.I)
START=dt.date(2025,1,5); END=dt.date(2025,12,7)
COUNT_COLS=["api_posts","literal_measles_posts","pa_mention_posts","literal_english_tagged","literal_replies"]
def sunday(d):return d-dt.timedelta(days=(d.weekday()+1)%7)
def utc(s):
    t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("timestamp has no timezone")
    return t.astimezone(UTC)
def read_2025(zip_path):
    audit=C.Counter(); daily=C.defaultdict(C.Counter); texts=C.defaultdict(set); uri=set()
    dates=[START+dt.timedelta(days=i) for i in range((END-START).days)]
    with zipfile.ZipFile(zip_path) as z:
        manifest=json.load(z.open("collection_manifest.json"))
        logs=[json.loads(x) for x in z.open("collection_log.jsonl")]
        keys={dt.date.fromisoformat(r["date"]):r for r in logs}
        assert len(logs)==len(keys)==len(dates) and set(keys)==set(dates)
        assert all(r["status"]=="completed" for r in logs)
        assert manifest["query"]=="measles" and manifest["sort"]=="latest" and manifest["limit"]==100
        assert manifest["all_target_windows_completed"] and manifest["target_days"]==len(dates) and manifest["completed_days"]==len(dates)
        assert manifest["window_start_utc"]==str(START) and manifest["window_end_exclusive_utc"]==str(END)
        assert manifest["missing_target_dates"]==[]
        audit["source_log_rows"]=len(logs);audit["completed_days"]=len(keys)
        audit["source_log_global_unique_added"]=sum(r["unique_posts_added"] for r in logs)
        audit["source_log_within_day_unique_sum"]=sum(r["within_window_unique_uris"] for r in logs)
        audit["source_log_api_rows_sum"]=sum(r["api_rows"] for r in logs)
        audit["source_log_pages_sum"]=sum(r["pages"] for r in logs)
        audit["source_log_reported_hits_sum"]=sum(r["reported_hits_total"] or 0 for r in logs)
        audit["source_log_reported_hits_days"]=sum(r["reported_hits_total"] is not None for r in logs)
        audit["source_log_hits_exceed_unique_days"]=sum(r["reported_hits_exceed_retrieved"] for r in logs)
        ratios=[r["within_window_unique_uris"]/r["reported_hits_total"] for r in logs if r["reported_hits_total"]]
        audit["median_unique_to_reported_hits_ratio"]=statistics.median(ratios)
        audit["min_unique_to_reported_hits_ratio"]=min(ratios)
        audit["max_unique_to_reported_hits_ratio"]=max(ratios)
        audit["days_ratio_below_0_8"]=sum(x<.8 for x in ratios)
        audit["days_ratio_above_1"]=sum(x>1 for x in ratios)
        # Logs and final JSONL were written in date-sorted append order by the collector.
        inferred=((d,r) for d,r in keys.items() for _ in range(r["unique_posts_added"]))
        offsets=C.Counter()
        total_day=C.Counter()
        min_created=None;max_created=None
        with z.open("bluesky_measles.jsonl") as f:
            for line in f:
                audit["jsonl_rows"]+=1
                p=json.loads(line)
                log_date,_=next(inferred)
                u=p.get("uri")
                if not isinstance(u,str) or not u:audit["missing_uri"]+=1;continue
                if u in uri:audit["duplicate_uri"]+=1;continue
                uri.add(u)
                if p.get("record",{}).get("$type")!="app.bsky.feed.post":
                    audit["non_post_record"]+=1;continue
                r=p["record"]
                try:dd=utc(r["createdAt"]).date()
                except (KeyError,ValueError,TypeError):audit["invalid_created_at"]+=1;continue
                min_created=dd if min_created is None else min(min_created,dd)
                max_created=dd if max_created is None else max(max_created,dd)
                offsets[(dd-log_date).days]+=1
                total_day[dd]+=1
                if dd<START or dd>=END:audit["outside_created_window"]+=1;continue
                t=r.get("text","")
                if not isinstance(t,str):audit["invalid_text"]+=1;continue
                c=daily[dd];c["api_posts"]+=1
                if TERM.search(t):
                    c["literal_measles_posts"]+=1
                    if PA.search(t):c["pa_mention_posts"]+=1
                    if isinstance(r.get("langs"),list) and any(l.lower().split("-")[0]=="en" for l in r["langs"]):
                        c["literal_english_tagged"]+=1
                    if r.get("reply"):c["literal_replies"]+=1
                    # Exact-body identity within week, not semantic deduplication.
                    texts[sunday(dd)].add(hashlib.sha256(t.encode("utf-8")).digest())
        assert next(inferred,None) is None
        audit["unique_uris"]=len(uri)
        assert audit["jsonl_rows"]==len(uri)==audit["source_log_global_unique_added"]==manifest["unique_uris"]
        assert audit["source_log_hits_exceed_unique_days"]==manifest["reported_hits_exceed_retrieved_days"]
        audit["query_date_vs_created_records_differ"]=sum(n for delta,n in offsets.items() if delta!=0)
        audit["log_date_vs_created_count_days_differ"]=sum(keys[d]["unique_posts_added"]!=total_day[d] for d in dates)
        output=[{"date":str(d),"week_start":str(sunday(d)),**{k:daily[d][k] for k in COUNT_COLS},
                 "log_unique_posts_added":keys[d]["unique_posts_added"],
                 "log_within_window_unique_uris":keys[d]["within_window_unique_uris"],
                 "log_reported_hits_total":keys[d]["reported_hits_total"],
                 "log_hits_exceed_retrieved":keys[d]["reported_hits_exceed_retrieved"],
                 "log_pages":keys[d]["pages"]} for d in dates]
        daily_df=pd.DataFrame(output)
        weekly=daily_df.groupby("week_start")[COUNT_COLS+["log_unique_posts_added","log_within_window_unique_uris","log_reported_hits_total","log_hits_exceed_retrieved","log_pages"]].sum()
        weekly["literal_unique_exact_text_week"]=[len(texts[dt.date.fromisoformat(w)]) for w in weekly.index]
        weekly["days_collected"]=daily_df.groupby("week_start").size()
        for k in COUNT_COLS:audit[k]=int(daily_df[k].sum())
        audit["literal_unique_exact_text_week"]=int(weekly["literal_unique_exact_text_week"].sum())
        for k in ("duplicate_uri","missing_uri","invalid_created_at","outside_created_window","non_post_record","invalid_text"):audit.setdefault(k,0)
        result={**dict(audit),"min_created_date":str(min_created),"max_created_date":str(max_created),
                "inferred_creation_date_offsets":{str(k):v for k,v in sorted(offsets.items())},
                "collection_first_utc":min(r["collected_at_utc"] for r in logs),
                "collection_last_utc":max(r["collected_at_utc"] for r in logs),
                "coverage_interpretation":"reported_hits_total is an approximate search estimate, not a census or known recall denominator. Compare only as a diagnostic. Query-day attribution is derived from collector's final sorted append order."}
        return daily_df,weekly,result

def metrics(frame,name,series,target):
    # All frames must have contiguous full weeks, unless explicitly defined different series.
    d=frame[[series,target]].dropna()
    x=d[series];y=d[target]
    if len(d)<3:return None
    assert len(d)==len(frame)
    r=pearsonr(x,y).statistic;rho=spearmanr(x,y).statistic
    return dict(window=name,x=series,y=target,n=len(d),pearson=r,spearman=rho,
                first_difference_n=len(d)-1,first_difference_pearson=pearsonr(x.diff().dropna(),y.diff().dropna()).statistic,
                x_peak_week=x.idxmax(),x_peak_value=x.max(),y_peak_week=y.idxmax(),y_peak_value=y.max(),
                peak_lead_weeks=(dt.date.fromisoformat(y.idxmax())-dt.date.fromisoformat(x.idxmax())).days//7)

def lags(frame,name,series,target,max_lag):
    out=[]
    # positive lag: narrative or GT at t vs target at t+lag
    for lag in range(-max_lag,max_lag+1):
        x=frame[series]; y=frame[target].shift(-lag)
        d=pd.concat([x,y],axis=1).dropna()
        out.append(dict(window=name,x=series,y=target,lag_weeks_positive_x_leads=lag,n=len(d),
                        pearson=pearsonr(d.iloc[:,0],d.iloc[:,1]).statistic))
    return out

def main():
    a=argparse.ArgumentParser(description=__doc__)
    for name in ["zip2025","baseline2025","cdc","baseline2026","out"]:a.add_argument("--"+name,required=True,type=Path)
    args=a.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=True)
    daily,w25,audit=read_2025(args.zip2025)
    base=pd.read_csv(args.baseline2025).rename(columns={"week":"week_start","us":"gt_us","cases":"cdc_recovered","SM_peaks_removed":"sm_recovered_peaks_removed","CDC_release":"cdc_recovered_release"}).set_index("week_start")
    cdc=pd.read_csv(args.cdc,encoding="utf-8-sig").rename(columns={"cases":"cdc_later_snapshot"}).set_index("week_start")
    d25=w25.join(base,how="left").join(cdc,how="left")
    assert len(d25)==48 and d25.days_collected.eq(7).all() and d25[["gt_us","cdc_recovered","cdc_later_snapshot"]].notna().all().all()
    d26=pd.read_csv(args.baseline2026).set_index("week_start").copy()
    assert len(d26)==14 and d26.days_collected.eq(7).all() and d26.index.min()=="2026-09-06" and d26.index.max()=="2026-12-06"
    frames={
      "2025_full_48":(d25,["gt_us","cdc_recovered","cdc_later_snapshot"]),
      "2026_prior_14":(d26,["gt_us","cdc_us_cases"]),
      # Same approximate calendar season: 13 Sundays from early Sep to end Nov.
      "2025_sep_nov_13":(d25.loc["2025-09-07":"2025-11-30"],["gt_us","cdc_recovered","cdc_later_snapshot"]),
      "2026_sep_nov_13":(d26.loc["2026-09-06":"2026-11-29"],["gt_us","cdc_us_cases"]),
      # Original paper discusses weeks 5-14 as early phase and primary outbreak window.
      "2025_early_weeks_5_14":(d25.loc["2025-02-02":"2025-04-06"],["gt_us","cdc_recovered","cdc_later_snapshot"])
    }
    metrics_out=[];lag_out=[]
    for name,(d,targets) in frames.items():
        for x in ["literal_measles_posts","api_posts","literal_unique_exact_text_week","literal_english_tagged"]:
            for y in targets:metrics_out.append(metrics(d,name,x,y))
        if name in ("2025_full_48","2026_prior_14"):
            for y in targets:
                lag_out.extend(lags(d,name,"literal_measles_posts",y,4 if name=="2025_full_48" else 3))
        for y in [x for x in targets if x.startswith("cdc")]:
            metrics_out.append(metrics(d,name,"gt_us",y))
    daily.to_csv(out/"bluesky_2025_daily.csv",index=False)
    d25.to_csv(out/"aligned_2025_weekly.csv")
    d26.to_csv(out/"aligned_2026_prior_weekly.csv")
    pd.DataFrame(metrics_out).to_csv(out/"comparison_metrics.csv",index=False,float_format="%.6f")
    pd.DataFrame(lag_out).to_csv(out/"descriptive_lags.csv",index=False,float_format="%.6f")
    (out/"collection_audit_2025.json").write_text(json.dumps(audit,indent=2,sort_keys=True)+"\n")
    print(json.dumps(audit,indent=2))
    m=pd.DataFrame(metrics_out)
    print(m[(m.x=="literal_measles_posts") | (m.x=="gt_us")].to_string(index=False))
    print("weekly peak",d25.loc[d25.literal_measles_posts.idxmax(),["api_posts","literal_measles_posts","gt_us","cdc_recovered","cdc_later_snapshot"]])
if __name__=="__main__":main()
