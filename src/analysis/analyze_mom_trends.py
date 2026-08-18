#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
輸入：output/posts.csv, output/comments.csv
輸出：
  - artifacts/mom_trends/family_trends.csv
  - artifacts/mom_trends/mom_trend_over_weeks.png
  - artifacts/mom_trends/family_trends_over_weeks.png
"""

import os, re
import pandas as pd
from datetime import datetime, timezone
from unidecode import unidecode
import matplotlib.pyplot as plt

IN_POSTS = "output/posts.csv"
IN_COMMENTS = "output/comments.csv"
OUT_DIR = "artifacts/mom_trends"
os.makedirs(OUT_DIR, exist_ok=True)

FAMILY_TERMS = {
    "mom": [r"\bmom'?s?\b", r"\bmum'?s?\b", r"\bmother'?s?\b"],
    "dad": [r"\bdad'?s?\b", r"\bfather'?s?\b"],
    "daughter": [r"\bdaughter'?s?\b"],
    "son": [r"\bson'?s?\b"],
    "grandma": [r"\bgrandma'?s?\b", r"\bgrandmother'?s?\b"],
    "grandpa": [r"\bgrandpa'?s?\b", r"\bgrandfather'?s?\b"],
}

def load_df(path, src):
    if not os.path.exists(path):
        return pd.DataFrame()
    df = pd.read_csv(path, low_memory=False)
    df["__source"] = src

    # 自動找文字欄位
    text_cols_cand = [
        "title", "selftext", "body", "text", "content",
        "comment", "description", "message", "snippet", "body_text"
    ]
    text_cols = [c for c in text_cols_cand if c in df.columns]
    if not text_cols:
        text_cols = [df.columns[0]]
        print(f"[WARN] {src}: 找不到常見文字欄位，fallback -> {text_cols[0]}")

    df["__text"] = df[text_cols].astype(str).agg(" ".join, axis=1)
    df["__text"] = df["__text"].fillna("").map(lambda s: unidecode(str(s)).lower())

    # 時間欄位統一
    time_cols = ["created_utc", "createdAt", "publishedAt", "published_at",
                 "timestamp", "created"]
    created = None
    for c in time_cols:
        if c in df.columns:
            created = c
            break
    if created is None:
        # 沒時間就略過
        return pd.DataFrame(columns=["__source", "__text", "__created", "week"])

    def to_dt(v):
        # 支援 UNIX 秒/毫秒 或 ISO
        try:
            v = float(v)
            # 粗略判斷：大於 10^11 可能是毫秒
            if v > 1e11:
                v = v / 1000.0
            return pd.to_datetime(v, unit="s", utc=True)
        except Exception:
            try:
                return pd.to_datetime(v, utc=True)
            except Exception:
                return pd.NaT

    df["__created"] = df[created].map(to_dt)
    df = df.dropna(subset=["__created"]).copy()

    # ISO 週標籤（例如 2025-W45）
    df["week"] = df["__created"].dt.strftime("%G-W%V")

    return df[["__source", "__text", "__created", "week"]].copy()

def count_terms_per_week(df, patterns):
    rows = []
    for term, regexes in patterns.items():
        combined = re.compile("|".join(regexes), flags=re.IGNORECASE)

        tmp = df.copy()
        tmp[term] = tmp["__text"].str.count(combined)

        grp = tmp.groupby("week")[term].sum().reset_index()
        rows.append(grp)

    # 合併每個 term 的週統計：一個 week 只出現一次，每個 term 一欄
    wide = None
    for r in rows:
        term = r.columns[1]  # 第二欄就是這個 term 的欄名
        if wide is None:
            wide = r.rename(columns={term: term})
        else:
            wide = wide.merge(r, on="week", how="outer")

    wide = wide.fillna(0).sort_values("week")

    # 新增：該 ISO 週的星期一日期，給 Andy 一個明確 time point
    wide["week_start_date"] = pd.to_datetime(
        wide["week"] + "-1", format="%G-W%V-%u"
    ).dt.date

    return wide


def plot_trend(wide, out_png, focus=None, title=""):
    plt.figure(figsize=(14, 6))

    # 要合併的欄位（例如 mom/mother/mum）
    if focus:
        terms = focus
    else:
        terms = FAMILY_TERMS

    existing_terms = [t for t in terms if t in wide.columns]
    if not existing_terms:
        print("[WARN] No family-term columns found in data.")
        return

    # 把這些欄位在每週加總成一條線
    mom_series = wide[existing_terms].sum(axis=1)

    # x 軸還是用週標籤（比較短），CSV 裡另外有 week_start_date
    plt.plot(wide["week"], mom_series, marker="o", label="mom")

    plt.title(title)
    plt.xlabel("ISO Week")
    plt.ylabel("Count")
    plt.legend(loc="upper left", fontsize=10)
    plt.xticks(rotation=60, fontsize=7)
    plt.tight_layout()
    plt.savefig(out_png, dpi=200)
    plt.close()

def main():
    posts = load_df(IN_POSTS, "reddit_posts")
    comments = load_df(IN_COMMENTS, "reddit_comments")
    data = pd.concat([posts, comments], ignore_index=True)
    data = data.sort_values("week")

    wide = count_terms_per_week(data, FAMILY_TERMS)
    out_csv = os.path.join(OUT_DIR, "family_trends.csv")
    wide.to_csv(out_csv, index=False)
    print(f"[OK] wrote {out_csv} (rows={len(wide)})")

    # 只畫 mom
    plot_trend(
        wide,
        os.path.join(OUT_DIR, "mom_trend_over_weeks.png"),
        focus=["mom"],
        title="‘mom’ per week",
    )

    # 畫所有 family terms
    plot_trend(
        wide,
        os.path.join(OUT_DIR, "family_trends_over_weeks.png"),
        focus=None,
        title="Family terms per week (all)",
    )

if __name__ == "__main__":
    main()
