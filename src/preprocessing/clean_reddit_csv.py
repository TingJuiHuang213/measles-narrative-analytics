# -*- coding: utf-8 -*-
"""
清洗 + 標註 Reddit 產出：
- 讀取 output/posts.csv、output/comments.csv
- 加上：post_type（Question/Story/Advice/Other）
       has_keyword、matched_terms
       theme_care_transitions / theme_misinfo_triggers / theme_emotional_language
- 參數由 elderly_config.ini（若存在）或 config.ini 的 [keywords_*]/[regex] 讀取
- 輸出：output/posts_labeled.csv、output/comments_labeled.csv
"""
import os, re, configparser
from pathlib import Path
import pandas as pd

# -------- 工具 --------
def read_cfg():
    cfg = configparser.ConfigParser()
    # 優先用 elderly_config.ini，沒有就用 config.ini
    if Path("elderly_config.ini").exists():
        cfg.read("elderly_config.ini", encoding="utf-8")
    else:
        cfg.read("config.ini", encoding="utf-8")
    return cfg

def split_csv_line(s: str):
    if s is None: return []
    # 允許逗號分隔，也容忍空白與包引號
    parts = [p.strip().strip('"').strip("'") for p in s.split(",")]
    return [p for p in parts if p]

# -------- 標註規則 --------
QUESTION = re.compile(r'(\?\s*$)|\b(what|how|why|should|can|does|do)\b', re.I)
STORY = re.compile(r'\b(i|we)\s+(moved|move|placed)\b.*(assisted living|home care|hospice)', re.I)
ADVICE = re.compile(r'\b(anyone\s+tried|recommend|advice|suggest(ion)?)\b', re.I)

CARE_TRANSITIONS = re.compile(r'assisted living|home care|hospice|move(d)? to', re.I)
MISINFO_TRIGGERS = re.compile(r'miracle cure|natural remedy|tiktok said|ai diagnosis', re.I)
EMO_LANG = re.compile(r'i feel guilty|she keeps falling|won\'t take meds|i\'m overwhelmed', re.I)

def classify_post_type(text: str) -> str:
    t = (text or "").strip()
    if QUESTION.search(t): return "Question"
    if STORY.search(t):   return "Story"
    if ADVICE.search(t):  return "Advice"
    return "Other"

def build_matcher(cfg):
    singles = split_csv_line(cfg.get("keywords_single", "terms", fallback=""))
    phrases = split_csv_line(cfg.get("keywords_phrases", "terms", fallback=""))
    regex_blob = cfg.get("regex", "patterns", fallback="")
    regexes = [r.strip() for r in regex_blob.split(";") if r.strip()]

    def match_text(t: str):
        text = (t or "").lower()
        hits = []
        hits += [w for w in singles if w.lower() in text]
        hits += [p for p in phrases if p.lower() in text]
        for pat in regexes:
            try:
                if re.search(pat, text, re.I):
                    hits.append(f"re:{pat[:30]}...")
            except re.error:
                # 忽略非法 regex
                pass
        # 去重且保順序
        seen, uniq = set(), []
        for h in hits:
            if h not in seen:
                uniq.append(h); seen.add(h)
        return uniq
    return match_text

def label_df(df: pd.DataFrame, matcher):
    # 聚合文字（title/selftext/body 任一存在即可）
    def agg_text(row):
        return " ".join([str(row.get(k, "")) for k in ("title","selftext","body") if k in row])
    texts = df.apply(agg_text, axis=1)

    # 基本分類
    df["post_type"] = texts.apply(classify_post_type)
    mt = texts.apply(matcher)
    df["matched_terms"] = mt.apply(lambda L: "|".join(L))
    df["has_keyword"] = df["matched_terms"].str.len().gt(0)

    # 三個主題標籤
    df["theme_care_transitions"]   = texts.apply(lambda x: 1 if CARE_TRANSITIONS.search(x or "") else 0)
    df["theme_misinfo_triggers"]   = texts.apply(lambda x: 1 if MISINFO_TRIGGERS.search(x or "") else 0)
    df["theme_emotional_language"] = texts.apply(lambda x: 1 if EMO_LANG.search(x or "") else 0)
    return df

def main():
    cfg = read_cfg()
    out_dir = Path(cfg.get("paths","out_dir", fallback="output"))
    posts_p = out_dir / "posts.csv"
    comments_p = out_dir / "comments.csv"
    if not posts_p.exists():
        raise SystemExit(f"找不到 {posts_p}，請先跑 scraper.py")

    matcher = build_matcher(cfg)

    # posts
    dfp = pd.read_csv(posts_p, low_memory=False)
    dfp = label_df(dfp, matcher)
    dfp.to_csv(out_dir / "posts_labeled.csv", index=False)

    # comments（可選）
    if comments_p.exists():
        dfc = pd.read_csv(comments_p, low_memory=False)
        dfc = label_df(dfc, matcher)
        dfc.to_csv(out_dir / "comments_labeled.csv", index=False)

    print("[OK] 標註完成 ->", out_dir)

if __name__ == "__main__":
    main()
