# analyze_typology.py
# 功能：
# - 讀取 output/posts.csv + output/comments.csv
# - 文字清理 → TF-IDF → 自動挑最佳 KMeans 群數（6~12）
# - 產出：artifacts/typology/
#     - typology_clusters.csv          # 每筆文本的群組標籤
#     - typology_summary.json          # 每群：top terms、代表貼文、樣本數
#     - weekly_trends.csv              # 每週 × 群組 的貼文數
#     - cluster_wordcloud_<id>.png     # 每群的詞雲（可選）
# - 可選：如果有 OPENAI_API_KEY，會請 LLM 幫每群命名與寫 2~3 句摘要

import os
import re
import json
import math
import argparse
import warnings
from datetime import datetime
from collections import Counter, defaultdict

import pandas as pd
import numpy as np

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score

# 詞雲可選用（若沒 pillow、matplotlib、wordcloud 等會自動略過）
CAN_WORDCLOUD = True
try:
    from wordcloud import WordCloud
    import matplotlib.pyplot as plt
except Exception:
    CAN_WORDCLOUD = False

# NLTK 停用詞
import nltk
from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# 可選：LLM 命名與摘要
USE_LLM = bool(os.getenv("OPENAI_API_KEY"))
if USE_LLM:
    try:
        from openai import OpenAI
        client = OpenAI()
    except Exception:
        USE_LLM = False

warnings.filterwarnings("ignore")

ART_DIR = os.path.join("artifacts", "typology")
os.makedirs(ART_DIR, exist_ok=True)

def utcparse(x):
    # 嘗試多種欄位名（posts/comments 混合）
    for k in ["created_utc", "createdAt", "publishedAt", "published_at", "timestamp", "created"]:
        if isinstance(x, dict) and k in x:
            x = x[k]
            break
    if isinstance(x, (int, float)):
        # epoch
        return datetime.utcfromtimestamp(x)
    # 字串日期
    try:
        return pd.to_datetime(x, utc=True)
    except Exception:
        return pd.NaT

def load_sources():
    paths = [
        ("reddit", "output/posts.csv"),
        ("youtube", "output/comments.csv"),
    ]
    dfs = []

    for src, p in paths:
        if not os.path.exists(p):
            print(f"[WARN] 找不到檔案：{p}，略過")
            continue

        df = pd.read_csv(p, low_memory=False)
        df["__source"] = src

        # 文字欄位
        possible_text_cols = [
            "title", "selftext", "body", "text", "content",
            "comment", "description", "message", "snippet", "body_text"
        ]
        text_cols = [c for c in possible_text_cols if c in df.columns]
        if not text_cols:
            # 若完全沒有，就 fallback 用第一欄
            text_cols = [df.columns[0]]
            print(f"[WARN] 找不到預設文字欄位，改用第一欄：{text_cols[0]}")

        # 合併文字欄位
        df["__text"] = df[text_cols].astype(str).agg(" ".join, axis=1)

        # 時間欄位 → __created
        time_cols = ["created_utc", "createdAt", "publishedAt", "published_at", "timestamp", "created"]
        found = False
        for c in time_cols:
            if c in df.columns:
                df["__created"] = df[c]
                found = True
                break
        if not found:
            df["__created"] = pd.NaT

        df["__created"] = df["__created"].apply(utcparse)
        dfs.append(df[["__source", "__text", "__created"]].copy())

    if not dfs:
        raise RuntimeError("沒有任何輸入資料（posts.csv / comments.csv 都不存在）")

    data = pd.concat(dfs, ignore_index=True)
    data["__text"] = data["__text"].fillna("").astype(str).str.strip()
    data = data[data["__text"].str.len() > 0].copy()
    data["week"] = data["__created"].dt.strftime("%G-W%V")  # ISO week
    return data

# 基礎清理
URL_RE = re.compile(r"https?://\S+|www\.\S+")
NUM_RE = re.compile(r"\b\d+\b")

DOMAIN_STOP = {
    # 依你領域加強的停用詞（已在前面腳本使用過類似清單）
    "caregiver","caregivers","caregiving","alzheimers","alzheimer",
    "dementia","youtube","http","https","www","com","video",
    "channel","subscribe","amp","u","im","ive","dont","cant","wont",
    "didnt","doesnt","isnt","parent","parents","parenting","askdocs",
    "science","publichealth","medicine","conspiracy","healthanxiety",
    "measles","rougeole","rubeola","sarampión","illness","outbreak"
}

def normalize_text(text, lemmatizer, sw):
    text = text.lower()
    text = URL_RE.sub(" ", text)
    text = NUM_RE.sub(" ", text)
    text = re.sub(r"[^a-z'\s]", " ", text)
    toks = []
    for t in text.split():
        if t in sw or t in DOMAIN_STOP:
            continue
        # 去除太短的 token
        if len(t) < 3:
            continue
        # lemmatize（簡化）
        toks.append(lemmatizer.lemmatize(t))
    return " ".join(toks)

def build_corpus(df):
    nltk_packages = ["stopwords", "wordnet", "omw-1.4"]
    for pkg in nltk_packages:
        try:
            nltk.data.find(f"corpora/{pkg}")
        except LookupError:
            nltk.download(pkg, quiet=True)
    sw = set(stopwords.words("english"))
    lm = WordNetLemmatizer()
    df = df.copy()
    df["clean"] = df["__text"].astype(str).apply(lambda s: normalize_text(s, lm, sw))
    df = df[df["clean"].str.strip().str.len() > 0].copy()
    return df

def choose_k_and_cluster(texts, k_min=6, k_max=12, random_state=42):
    vec = TfidfVectorizer(ngram_range=(1,2), min_df=5, max_df=0.5)
    X = vec.fit_transform(texts)

    best_k, best_score, best_model = None, -1, None
    for k in range(k_min, k_max+1):
        km = KMeans(n_clusters=k, random_state=random_state, n_init="auto")
        labels = km.fit_predict(X)
        # 小心全部同群的極端情況
        if len(set(labels)) < 2:
            continue
        sc = silhouette_score(X, labels, sample_size=min(10000, X.shape[0]))
        if sc > best_score:
            best_k, best_score, best_model = k, sc, (km, vec, X)
    if best_model is None:
        # 退而求其次
        k = 8
        km = KMeans(n_clusters=k, random_state=random_state, n_init="auto")
        labels = km.fit_predict(X)
        return k, -1, (km, vec, X)
    return best_k, best_score, best_model

def top_terms_per_cluster(km, vec, topn=12):
    terms = np.array(vec.get_feature_names_out())
    centers = km.cluster_centers_
    top = {}
    for cid in range(km.n_clusters):
        idx = np.argsort(centers[cid])[::-1][:topn]
        top[cid] = terms[idx].tolist()
    return top

def sample_examples(df, labels, cid, n=5):
    ex = df[labels==cid]
    if ex.empty:
        return []
    # 挑最長、最完整的片段當代表
    ex = ex.assign(len_=ex["__text"].str.len()).sort_values("len_", ascending=False)
    return ex["__text"].head(n).tolist()

def try_llm_name_and_summary(top_terms, examples, k=2):
    if not USE_LLM:
        return None, None
    prompt = f"""
You are helping summarize clusters of social-media posts.
Cluster top terms: {', '.join(top_terms)}.
Representative examples:
{"".join([f"- {t[:300]}\n" for t in examples[:3]])}
Please output two lines only:
1) A concise 2-4 word cluster title (no quotes).
2) A 1-sentence neutral summary (<=30 words).
"""
    try:
        resp = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role":"user","content": prompt}],
            temperature=0.2,
            max_tokens=120,
        )
        text = resp.choices[0].message.content.strip()
        lines = [x.strip() for x in text.splitlines() if x.strip()]
        if len(lines)>=2:
            return lines[0], lines[1]
        return None, None
    except Exception:
        return None, None

def save_wordcloud(words, path_png):
    if not CAN_WORDCLOUD:
        return
    try:
        wc = WordCloud(width=1600, height=900, background_color="white")
        wc.generate(" ".join(words))
        plt.figure(figsize=(12,7))
        plt.imshow(wc, interpolation="bilinear")
        plt.axis("off")
        plt.tight_layout()
        plt.savefig(path_png, dpi=200)
        plt.close()
    except Exception as e:
        print(f"[WARN] 詞雲輸出失敗：{e}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--kmin", type=int, default=6)
    ap.add_argument("--kmax", type=int, default=12)
    ap.add_argument("--per_cluster_examples", type=int, default=5)
    args = ap.parse_args()

    print("[INFO] 讀取資料...")
    raw = load_sources()
    print(f"[OK] 總筆數：{len(raw)}")

    print("[INFO] 清理文字...")
    df = build_corpus(raw)
    print(f"[OK] 清理後可用筆數：{len(df)}")

    print(f"[INFO] 自動挑選最佳群數（{args.kmin}~{args.kmax}）...")
    k, score, model = choose_k_and_cluster(df["clean"].tolist(), args.kmin, args.kmax)
    km, vec, X = model
    labels = km.labels_
    print(f"[OK] 最佳群數：K={k}  silhouette={score:.4f}")

    # 匯出每筆的群組標籤
    out_clusters = raw.loc[df.index, ["__source","__text","__created","week"]].copy()
    out_clusters["cluster"] = labels
    clusters_csv = os.path.join(ART_DIR, "typology_clusters.csv")
    out_clusters.to_csv(clusters_csv, index=False)
    print(f"[OK] 輸出：{clusters_csv}")

    # 每群 top terms、範例、（可選）LLM 標題
    top_terms = top_terms_per_cluster(km, vec, topn=15)
    summary = []
    for cid in range(k):
        examples = sample_examples(out_clusters, labels, cid, n=args.per_cluster_examples)
        title, blurb = try_llm_name_and_summary(top_terms[cid], examples)
        item = {
            "cluster_id": cid,
            "size": int((labels==cid).sum()),
            "top_terms": top_terms[cid],
            "examples": examples,
            "title": title if title else f"Cluster {cid}",
            "summary": blurb if blurb else None
        }
        summary.append(item)

        # 詞雲（可選）
        save_wordcloud(top_terms[cid]*3 + " ".join(examples).split()[:200], 
                       os.path.join(ART_DIR, f"cluster_wordcloud_{cid}.png"))

    # 存 JSON
    summary_json = os.path.join(ART_DIR, "typology_summary.json")
    with open(summary_json, "w", encoding="utf-8") as f:
        json.dump({"k": k, "silhouette": float(score), "clusters": summary}, f, ensure_ascii=False, indent=2)
    print(f"[OK] 輸出：{summary_json}")

    # 週別趨勢
    weekly = out_clusters.groupby(["week","cluster"]).size().reset_index(name="count")
    weekly = weekly.sort_values(["week","cluster"])
    weekly_csv = os.path.join(ART_DIR, "weekly_trends.csv")
    weekly.to_csv(weekly_csv, index=False)
    print(f"[OK] 輸出：{weekly_csv}")

    print("[DONE] Typology 分群分析完成。")

if __name__ == "__main__":
    main()
