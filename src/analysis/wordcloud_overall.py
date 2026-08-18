#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
輸出：
 - artifacts/wordcloud/wordcloud_overall.png
"""

import os, re
import pandas as pd
from unidecode import unidecode
from wordcloud import WordCloud, STOPWORDS

IN_POSTS = "output/posts.csv"
IN_COMMENTS = "output/comments.csv"
OUT_DIR = "artifacts/wordcloud"
os.makedirs(OUT_DIR, exist_ok=True)

def load_text():
    texts = []
    for path in [IN_POSTS, IN_COMMENTS]:
        if not os.path.exists(path): 
            continue
        df = pd.read_csv(path)
        text_col = [c for c in df.columns if "text" in c.lower()]
        if not text_col:
            continue
        texts.extend(df[text_col[0]].astype(str).tolist())
    return texts

def make_wordcloud(texts, out_path):
    text = " ".join([unidecode(str(t)) for t in texts])
    wc = WordCloud(
        width=1600, height=800, background_color="white",
        stopwords=STOPWORDS, max_words=200
    ).generate(text)
    wc.to_file(out_path)
    print(f"[OK] Wordcloud saved to {out_path}")

def main():
    texts = load_text()
    if not texts:
        print("⚠️ No text data found!")
        return
    make_wordcloud(texts, os.path.join(OUT_DIR, "wordcloud_overall.png"))

if __name__ == "__main__":
    main()
