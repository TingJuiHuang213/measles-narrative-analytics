"""Offline aggregate analysis. Inputs are private; outputs contain no post-level data."""
import argparse
import collections
import csv
import datetime as dt
import json
import re
from pathlib import Path

import pandas as pd
from scipy.stats import pearsonr, spearmanr

START = dt.date(2026, 9, 1)
END = dt.date(2026, 12, 22)  # exclusive
COMMON_START = dt.date(2026, 9, 6)
COMMON_END = dt.date(2026, 12, 6)
TERM = re.compile(r"\bmeasles\b", re.I)
PA = re.compile(r"\b(?:Pennsylvania|Philadelphia)\b", re.I)
UTC = dt.timezone.utc

def sunday(d):
    return d - dt.timedelta(days=(d.weekday()+1)%7)

def date_utc(value):
    time = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    if time.tzinfo is None:
        raise ValueError("Missing timezone")
    return time.astimezone(UTC).date()

def read_inputs(posts, log):
    audit = collections.Counter()
    seen = set()
    daily = collections.defaultdict(collections.Counter)
    texts = collections.defaultdict(set)
    with open(posts, encoding="utf-8") as f:
        for line in f:
            audit["jsonl_rows"] += 1
            p = json.loads(line)
            uri = p.get("uri")
            if not isinstance(uri, str) or not uri:
                audit["missing_uri"] += 1
                continue
            if uri in seen:
                audit["duplicate_uri"] += 1
                continue
            seen.add(uri)
            r = p.get("record", {})
            if r.get("$type") != "app.bsky.feed.post":
                audit["non_post_record"] += 1
                continue
            try:
                d = date_utc(r["createdAt"])
                if not START <= d < END:
                    audit["outside_created_window"] += 1
                    continue
            except (KeyError, TypeError, ValueError):
                audit["invalid_created_at"] += 1
                continue
            text = r.get("text", "")
            if not isinstance(text, str):
                audit["invalid_text"] += 1
                continue
            c = daily[d]
            c["api_posts"] += 1
            if TERM.search(text):
                c["literal_measles_posts"] += 1
                if PA.search(text):
                    c["pa_mention_posts"] += 1
                if isinstance(r.get("langs"), list) and any(l.lower().split("-")[0] == "en" for l in r["langs"]):
                    c["literal_english_tagged"] += 1
                if r.get("reply"):
                    c["literal_replies"] += 1
                texts[sunday(d)].add(text)
    audit["unique_uris"] = len(seen)
    completed = set()
    log_totals = collections.Counter()
    with open(log, encoding="utf-8") as f:
        for line in f:
            row = json.loads(line)
            d = dt.date.fromisoformat(row["date"])
            log_totals[d] += int(row["unique_posts_added"])
            audit["log_rows"] += 1
            if row["status"] == "completed":
                completed.add(d)
            else:
                audit["log_noncompleted_attempts"] += 1
    dates = [START + dt.timedelta(days=i) for i in range((END-START).days)]
    audit["completed_days"] = len(completed.intersection(dates))
    audit["expected_days"] = len(dates)
    audit["log_unique_posts_added"] = sum(log_totals.values())
    if completed != set(dates):
        raise ValueError("Missing or unexpected completed collection days")
    # A successful search window is not verification of exhaustive platform coverage.
    dframe = pd.DataFrame([{"date":d, "week_start":sunday(d), **daily[d]} for d in dates]).fillna(0)
    cols = ["api_posts", "literal_measles_posts", "pa_mention_posts",
            "literal_english_tagged", "literal_replies"]
    for col in cols:
        if col not in dframe:
            dframe[col] = 0
        dframe[col] = dframe[col].astype(int)
        audit[col] = int(dframe[col].sum())
    audit["log_vs_created_day_mismatches"] = sum(log_totals[d] != daily[d]["api_posts"] for d in dates)
    weekly = dframe.groupby("week_start")[cols].sum()
    weekly["literal_unique_exact_text_week"] = [len(texts[d]) for d in weekly.index]
    audit["literal_unique_exact_text_week"] = int(weekly["literal_unique_exact_text_week"].sum())
    weekly["days_collected"] = dframe.groupby("week_start").size()
    return dframe, weekly, dict(audit)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--posts",required=True,type=Path)
    ap.add_argument("--log",required=True,type=Path)
    ap.add_argument("--baseline",required=True,type=Path,help="Unchanged 2026_aligned.csv from Dec 22 research package")
    ap.add_argument("--out",required=True,type=Path)
    a=ap.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    daily, weekly, audit=read_inputs(a.posts,a.log)
    baseline=pd.read_csv(a.baseline)
    baseline["week_start"]=pd.to_datetime(baseline.pop("week")).dt.date
    baseline=baseline.set_index("week_start")
    common=weekly.join(baseline.rename(columns={"us":"gt_us","pa":"gt_pa","cases":"cdc_us_cases"}),how="inner")
    common=common.loc[COMMON_START:COMMON_END].copy()
    if len(common)!=14 or not common.days_collected.eq(7).all() or common[["gt_us","gt_pa","cdc_us_cases"]].isna().any().any():
        raise ValueError("Expected 14 complete matched weeks")
    metrics=[]
    for x,y in [
        ("literal_measles_posts","gt_us"),("literal_measles_posts","cdc_us_cases"),
        ("api_posts","gt_us"),("api_posts","cdc_us_cases"),
        ("literal_unique_exact_text_week","gt_us"),("literal_unique_exact_text_week","cdc_us_cases"),
        ("gt_us","cdc_us_cases"),("pa_mention_posts","gt_pa")]:
        X,Y=common[x],common[y]
        metrics.append(dict(x=x,y=y,n=len(X),pearson=pearsonr(X,Y).statistic,
            spearman=spearmanr(X,Y).statistic,first_difference_pearson=pearsonr(X.diff().dropna(),Y.diff().dropna()).statistic,
            x_peak_week=X.idxmax(),y_peak_week=Y.idxmax(),peak_lead_weeks=(Y.idxmax()-X.idxmax()).days//7,
            pearson_excluding_nov15=pearsonr(X.drop(dt.date(2026,11,15)),Y.drop(dt.date(2026,11,15))).statistic))
    daily.to_csv(a.out/"bluesky_daily.csv",index=False)
    weekly.to_csv(a.out/"bluesky_weekly.csv")
    common.to_csv(a.out/"aligned_weekly.csv")
    pd.DataFrame(metrics).to_csv(a.out/"comparison_metrics.csv",index=False,float_format="%.6f")
    (a.out/"collection_audit.json").write_text(json.dumps(audit,indent=2,sort_keys=True)+"\n")
    print(json.dumps(audit,indent=2))
    print(common.to_string())
    print(pd.DataFrame(metrics).to_string(index=False))
if __name__=="__main__":
    main()
