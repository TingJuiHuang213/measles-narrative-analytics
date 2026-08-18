#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
輸入：artifacts/wordcloud/cluster_top_terms.csv
輸出：artifacts/typology/cluster_summary.csv
"""
import os, re
import pandas as pd

TOP_TERMS = "artifacts/wordcloud/cluster_top_terms.csv"
OUT_DIR = "artifacts/typology"
os.makedirs(OUT_DIR, exist_ok=True)

# 簡單關鍵詞到主題的對映（你可依實際資料再調）
THEME_HINTS = [
    ("Caregiving / Family", ["mom","mother","dad","grandma","grandpa","care","help","home","nursing"]),
    ("Vaccine Debate / Policy", ["vaccine","vaccination","autism","cdc","policy","mandate","side","effect"]),
    ("Medical Info / Symptoms", ["fever","rash","cough","symptom","diagnosed","doctor","hospital","treatment"]),
    ("News / Updates", ["outbreak","reported","news","cases","update","spike","surge"]),
    ("Alzheimer’s / Memory", ["alzheimer","amyloid","memory","dementia","loss","confusion"]),
    ("Religion / Coping", ["pray","church","bless","faith"]),
]

def guess_label(top_terms_str):
    s = " " + top_terms_str.lower() + " "
    for label, keys in THEME_HINTS:
        score = sum(1 for k in keys if f" {k} " in s)
        if score >= 2:
            return label
    return "Mixed / General"

def main():
    if not os.path.exists(TOP_TERMS):
        raise SystemExit("Missing artifacts/wordcloud/cluster_top_terms.csv")

    df = pd.read_csv(TOP_TERMS)
    df["label_guess"] = df["top_terms"].map(guess_label)
    out = os.path.join(OUT_DIR, "cluster_summary.csv")
    df.sort_values("cluster_id").to_csv(out, index=False)
    print(f"[OK] wrote {out}")

if __name__ == "__main__":
    main()
