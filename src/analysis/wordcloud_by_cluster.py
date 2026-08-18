#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Cluster word clouds with stronger topic discrimination.

Outputs:
- artifacts/wordcloud/cluster_wordcloud_0..11.png
- artifacts/wordcloud/cluster_top_terms.csv
"""

import os
import re
import pandas as pd

from sklearn.feature_extraction.text import TfidfVectorizer, ENGLISH_STOP_WORDS
from sklearn.cluster import KMeans

from wordcloud import WordCloud, STOPWORDS
from unidecode import unidecode

import matplotlib.pyplot as plt


IN_POSTS = "output/posts.csv"
IN_COMMENTS = "output/comments.csv"
OUT_DIR = "artifacts/wordcloud"
N_CLUSTERS = 12
TOP_TERMS_PER_CLUSTER = 30


def load_texts():
    """Load text from posts + comments CSVs into a list of strings."""
    texts = []
    for path in (IN_POSTS, IN_COMMENTS):
        if not os.path.exists(path):
            continue
        df = pd.read_csv(path)
        # try common text columns
        for col in ["text", "body", "title"]:
            if col in df.columns:
                texts.extend(df[col].astype(str).tolist())
                break
    return [t for t in texts if isinstance(t, str) and t.strip()]


URL_RE = re.compile(r"http\S+|www\.\S+")
REDDIT_META_RE = re.compile(r"/r/[A-Za-z0-9_]+|/u/[A-Za-z0-9_]+")
NON_ALPHA_RE = re.compile(r"[^a-z\s]+")


def clean_text(s: str) -> str:
    """Light text cleaning for clustering/wordcloud."""
    s = unidecode(str(s)).lower()
    s = URL_RE.sub(" ", s)
    s = REDDIT_META_RE.sub(" ", s)
    s = NON_ALPHA_RE.sub(" ", s)
    # collapse extra spaces
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_stopwords():
    """Custom stopword set: English stopwords + Reddit/meta +口頭雜訊."""
    custom = {
        # reddit / web
        "https", "http", "www", "com", "reddit", "amp",
        # very generic function words / pronouns
        "im", "ive", "youre", "theyre", "dont", "didnt", "doesnt",
        "cant", "couldnt", "wouldnt", "shouldnt", "isnt", "wasnt",
        "arent", "werent", "wont", "ill", "youll", "theyll",
        "thing", "things", "stuff",
        # filler / hedge words
        "like", "just", "really", "actually", "maybe", "probably",
        "also", "even", "lot", "many", "much", "kind", "sort",
        "think", "know", "feel", "felt", "guess",
        # generic verbs
        "get", "got", "going", "make", "made", "say", "said",
        "see", "seen", "look", "looked", "tell", "told",
        # thread / politeness
        "thanks", "thank", "hi", "hey", "please",
        # very generic medical words that appear everywhere
        "doctor", "dr", "child", "children", "kid", "kids",
        "people", "person", "mom", "mother", "dad", "father",
        "baby",
    }
    # combine sklearn + wordcloud + custom
    sw = set(ENGLISH_STOP_WORDS) | set(STOPWORDS) | custom
    return sw


def cluster_texts(texts):
    """Cluster texts with TF-IDF + KMeans; return labels and vectorizer, X."""
    print(f"[INFO] Clustering {len(texts)} texts with TF-IDF + KMeans ({N_CLUSTERS} clusters)…")

    cleaned = [clean_text(t) for t in texts]

    stop_words = build_stopwords()

    vectorizer = TfidfVectorizer(
        stop_words=list(STOPWORDS),
        ngram_range=(1, 2),       # unigrams + bigrams
        max_features=20000,
        min_df=5,                 # ignore super-rare terms
        max_df=0.5,               # ignore too-common terms
    )
    X = vectorizer.fit_transform(cleaned)

    km = KMeans(
        n_clusters=N_CLUSTERS,
        random_state=42,
        n_init=10,
    )
    labels = km.fit_predict(X)

    return labels, vectorizer, X


def make_wordcloud_for_cluster(cluster_id, texts):
    """Generate and save wordcloud image for one cluster."""
    if not texts:
        print(f"[WARN] Cluster {cluster_id} has no texts, skip.")
        return

    all_text = " ".join(clean_text(t) for t in texts)

    wc = WordCloud(
        background_color="white",
        width=1600,
        height=900,
        max_words=80,
        stopwords=build_stopwords(),
        collocations=False,
    ).generate(all_text)

    out_png = os.path.join(OUT_DIR, f"cluster_wordcloud_{cluster_id}.png")
    plt.figure(figsize=(10, 6))
    plt.imshow(wc, interpolation="bilinear")
    plt.axis("off")
    plt.tight_layout()
    plt.savefig(out_png, dpi=180)
    plt.close()
    print(f"[OK] wrote {out_png} ({len(texts)} texts)")


def export_top_terms(labels, X, vectorizer):
    """Compute top TF-IDF terms per cluster and write CSV."""
    feature_names = vectorizer.get_feature_names_out()
    data = []

    for cid in range(N_CLUSTERS):
        mask = labels == cid
        if mask.sum() == 0:
            continue
        # 平均該群的 TF-IDF
        cluster_vec = X[mask].mean(axis=0)
        # 變成 1D array
        arr = cluster_vec.A1
        top_idx = arr.argsort()[::-1][:TOP_TERMS_PER_CLUSTER]
        for rank, idx in enumerate(top_idx, start=1):
            term = feature_names[idx]
            score = arr[idx]
            data.append(
                {
                    "cluster_id": cid,
                    "rank": rank,
                    "term": term,
                    "tfidf": float(score),
                }
            )

    df = pd.DataFrame(data)
    out_csv = os.path.join(OUT_DIR, "cluster_top_terms.csv")
    df.to_csv(out_csv, index=False)
    print(f"[OK] wrote {out_csv}")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    texts = load_texts()
    if not texts:
        print("[ERROR] No texts found in posts/comments CSVs.")
        return

    labels, vectorizer, X = cluster_texts(texts)

    # 依 cluster 分組文字
    df = pd.DataFrame({"text": texts, "cluster_id": labels})

    for cid in range(N_CLUSTERS):
        cluster_texts_list = df.loc[df["cluster_id"] == cid, "text"].tolist()
        make_wordcloud_for_cluster(cid, cluster_texts_list)

    export_top_terms(labels, X, vectorizer)


if __name__ == "__main__":
    main()
