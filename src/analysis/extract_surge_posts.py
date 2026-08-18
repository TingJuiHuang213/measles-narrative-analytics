#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
從 Reddit posts/comments 抽出 'mom' surge 的貼文（Week 44–45）

輸入：
  - output/posts.csv
  - output/comments.csv

輸出：
  - artifacts/mom_trends/mom_surge_weeks44_45_posts.csv
"""

import os
import re
import pandas as pd
from datetime import datetime, timezone
from unidecode import unidecode

# 跟之前一樣的路徑
IN_POSTS = "output/posts.csv"
IN_COMMENTS = "output/comments.csv"

OUT_DIR = "artifacts/mom_trends"
os.makedirs(OUT_DIR, exist_ok=True)
OUT_CSV = os.path.join(OUT_DIR, "mom_surge_weeks44_45_posts.csv")

# 跟 analyze_mom_trends.py 一樣的 family term pattern（只用 mom 就好）
MOM_PATTERNS = [
    r"\bmom'?s?\b",
    r"\bmum'?s?\b",
    r"\bmother'?s?\b",
]

def load_df(path, src):
    """讀取一個 CSV，抽出文字欄位 + 時間欄位，並算出 week。"""
    if not os.path.exists(path):
        print(f"[WARN] {path} not found, skip.")
        return pd.DataFrame()

    df = pd.read_csv(path, low_memory=False)
    df["__source"] = src

    # 自動找文字欄位（跟 analyze_mom_trends.py 一樣邏輯）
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

    # 找時間欄位
    time_cols = ["created_utc", "createdAt", "publishedAt",
                 "published_at", "timestamp", "created"]
    created_col = None
    for c in time_cols:
        if c in df.columns:
            created_col = c
            break

    if created_col is None:
        print(f"[WARN] {src}: 找不到時間欄位，整份略過")
        return pd.DataFrame(columns=["__source", "__text", "__created", "week"])

    def to_dt(v):
        """支援 unix 秒/毫秒 或 ISO 字串 -> pandas datetime（UTC）"""
        try:
            v_float = float(v)
            if v_float > 1e11:  # 可能是毫秒
                v_float = v_float / 1000.0
            return pd.to_datetime(v_float, unit="s", utc=True)
        except Exception:
            try:
                return pd.to_datetime(v, utc=True)
            except Exception:
                return pd.NaT

    df["__created"] = df[created_col].map(to_dt)
    df = df.dropna(subset=["__created"]).copy()

    # ISO 週，例如 2025-W44
    df["week"] = df["__created"].dt.strftime("%G-W%V")

    return df[["__source", "__text", "__created", "week"]].copy()


def add_mom_count(df):
    """計算每一筆裡 'mom/mum/mother' 出現幾次。"""
    if df.empty:
        return df

    pattern = re.compile("|".join(MOM_PATTERNS), flags=re.IGNORECASE)
    df = df.copy()
    df["mom_count"] = df["__text"].str.count(pattern)
    return df


def main():
    # 1) 讀取 posts + comments
    posts = load_df(IN_POSTS, "reddit_post")
    comments = load_df(IN_COMMENTS, "reddit_comment")
    data = pd.concat([posts, comments], ignore_index=True)

    if data.empty:
        print("[WARN] no data loaded, nothing to do.")
        return

    # 2) 加上 mom_count
    data = add_mom_count(data)

    # 3) 只保留有至少 1 次 mom-related 字眼的
    data = data[data["mom_count"] > 0].copy()

    # 4) 篩選 Week 44 & 45
    target_weeks = ["2025-W44", "2025-W45"]
    surge = data[data["week"].isin(target_weeks)].copy()

    if surge.empty:
        print("[WARN] no rows found for weeks 44–45 with mom mentions.")
        return

    # 5) 加一個比較好看的日期欄位（本來 __created 是 datetime）
    surge["date_utc"] = surge["__created"].dt.strftime("%Y-%m-%d %H:%M:%S")

    # 6) 排序：先照 week，再照時間
    surge = surge.sort_values(["week", "__created"])

    # 7) 輸出想給 Andy 看的欄位
    out_cols = ["week", "date_utc", "__source", "mom_count", "__text"]
    surge[out_cols].to_csv(OUT_CSV, index=False)
    print(f"[OK] wrote {OUT_CSV} (rows={len(surge)})")


if __name__ == "__main__":
    main()
