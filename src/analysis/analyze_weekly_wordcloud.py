# analyze_weekly_wordcloud.py
import os, re, json, glob, math, datetime as dt
from collections import Counter, defaultdict

import pandas as pd
import numpy as np

# 允許在沒裝資源時自動抓 NLTK 資源
import nltk
for pkg in ["punkt", "stopwords", "wordnet", "omw-1.4"]:
    try:
        nltk.data.find(f"corpora/{pkg}" if pkg != "punkt" else f"tokenizers/{pkg}")
    except LookupError:
        nltk.download(pkg, quiet=True)

from nltk.corpus import stopwords
from nltk.stem import WordNetLemmatizer

# ---- 使用者可調參數 ----
INPUT_DIR = "output"
ARTIFACT_DIR = "artifacts"
WC_DIR = os.path.join(ARTIFACT_DIR, "wordclouds")
TOP_K_PER_WEEK = 50     # 每週輸出前 K 個字
MIN_TOKEN_LEN = 3       # 只保留長度 >= 3 的 token
MIN_WEEK_DOCS = 10      # 該週至少有多少則貼文才輸出
ADD_STOPWORDS = {
    # 領域雜訊：依你目前設定與常見無意義詞彙
    "caregiver","caregivers","caregiving",
    "alzheimer","alzheimers","dementia",
    "reddit","youtube","http","https","www","com",
    "video","channel","subscribe",
    "amp","u","im","ive","dont","cant","wont","didnt","doesnt","isnt",
    "parent","parents","parenting","askdocs","science","publichealth",
    "medicine","conspiracy","healthanxiety",
    # 可加入你用到的 keyword / subreddit 名稱
    "measles","rougeole","rubeola","sarampion","illness","outbreak",
}

# 有些欄位名稱在不同檔案不一致，這裡做自動偵測
TEXT_CANDIDATES = ["title", "selftext", "body", "text", "content", "comment", "description"]
TS_CANDIDATES   = ["created_utc", "created_at", "createdAt", "published_at", "publishedAt", "timestamp", "created"]

# ---------- 工具 ----------
def coalesce(d, keys):
    for k in keys:
        if k in d and pd.notna(d[k]):
            return d[k]
    return None

def parse_timestamp(v):
    """
    支援多種格式：
    - epoch 秒或毫秒
    - ISO 8601 / RFC 3339 字串
    - 'YYYY-MM-DD ...'
    """
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    try:
        # 數字：可能是秒或毫秒
        if isinstance(v, (int, float)):
            v = int(v)
            # 粗略判斷毫秒
            if v > 10_000_000_000:
                v = v // 1000
            return dt.datetime.utcfromtimestamp(v).replace(tzinfo=dt.timezone.utc)
        # 字串
        s = str(v).strip()
        # ISO 格式
        try:
            return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
        except Exception:
            pass
        # pandas 解析
        return pd.to_datetime(s, utc=True, errors="coerce").to_pydatetime()
    except Exception:
        return None

URL_RE = re.compile(r"https?://\S+")
NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")

def clean_and_tokenize(text, sw, lemm):
    if not isinstance(text, str) or not text.strip():
        return []
    text = text.lower()
    text = URL_RE.sub(" ", text)
    # 你也可以在此加上 emoji 去除等
    tokens = re.split(r"\W+", text)  # 簡單 tokenization（夠快夠用）
    out = []
    for t in tokens:
        if not t or len(t) < MIN_TOKEN_LEN:
            continue
        if t in sw:
            continue
        # 去掉純數字或幾乎沒資訊的 token
        if t.isdigit():
            continue
        # 試著詞形還原
        t = lemm.lemmatize(t)
        if t in sw or len(t) < MIN_TOKEN_LEN:
            continue
        out.append(t)
    return out

def pick_first_nonnull(df, candidates):
    for c in candidates:
        if c in df.columns:
            return c
    return None

# ---------- 讀檔 + 標準化 ----------
def load_all_sources():
    files = []
    # Reddit 抓取檔
    files += glob.glob(os.path.join(INPUT_DIR, "reddit_*_scrape.csv"))
    # 你專案中用到的彙整檔
    files += glob.glob(os.path.join(INPUT_DIR, "posts.csv"))
    files += glob.glob(os.path.join(INPUT_DIR, "comments.csv"))
    # YouTube 清理後檔名
    files += glob.glob(os.path.join(INPUT_DIR, "cleaned_youtube_*.csv"))
    files += glob.glob(os.path.join(INPUT_DIR, "youtube_*_scrape.csv"))

    if not files:
        raise SystemExit(f"[ERROR] 找不到輸入檔，請確認 {INPUT_DIR}/ 是否有 CSV")

    frames = []
    for fp in files:
        try:
            df = pd.read_csv(fp)
        except Exception:
            # 嘗試 utf-8-sig / latin-1
            for enc in ["utf-8-sig","latin-1"]:
                try:
                    df = pd.read_csv(fp, encoding=enc)
                    break
                except Exception:
                    df = None
            if df is None:
                print(f"[WARN] 無法讀取：{fp}")
                continue

        tcol = pick_first_nonnull(df, TS_CANDIDATES)
        xcol = pick_first_nonnull(df, TEXT_CANDIDATES)

        if tcol is None or xcol is None:
            print(f"[WARN] 跳過（缺欄位）: {fp}")
            continue

        tmp = pd.DataFrame({
            "created_raw": df[tcol],
            "text": df[xcol].astype(str).fillna(""),
        })
        tmp["created_dt"] = tmp["created_raw"].apply(parse_timestamp)
        tmp = tmp.dropna(subset=["created_dt"])
        tmp["source"] = os.path.basename(fp)
        frames.append(tmp[["created_dt","text","source"]])

        print(f"[OK] 讀取 {fp}: {len(tmp)} rows")

    if not frames:
        raise SystemExit("[ERROR] 沒有可用資料列")
    all_df = pd.concat(frames, ignore_index=True)
    # 全部轉 UTC，並只保留日期
    all_df["created_dt"] = pd.to_datetime(all_df["created_dt"], utc=True)
    return all_df

# ---------- 依週彙整 ----------
def weekly_bucket(ts):
    # 以 ISO 週為準（周一為一週開始）
    iso = ts.isocalendar()  # (year, week, weekday)
    return f"{iso.year}-W{int(iso.week):02d}"

def main():
    os.makedirs(ARTIFACT_DIR, exist_ok=True)
    os.makedirs(WC_DIR, exist_ok=True)

    df = load_all_sources()
    print(f"[INFO] 合併後：{len(df)} rows")

    # 停用詞
    sw = set(stopwords.words("english"))
    sw |= ADD_STOPWORDS
    # 也把單字母都封掉
    sw |= {chr(c) for c in range(ord('a'), ord('z')+1)}
    lemm = WordNetLemmatizer()

    # 斷詞
    df["tokens"] = df["text"].apply(lambda s: clean_and_tokenize(s, sw, lemm))
    df["week"] = df["created_dt"].apply(weekly_bucket)

    # 刪除空 token 的行
    df = df[df["tokens"].map(len) > 0]

    # 每週彙整
    weekly = []
    for wk, g in df.groupby("week"):
        if len(g) < MIN_WEEK_DOCS:
            continue
        cnt = Counter()
        for toks in g["tokens"]:
            cnt.update(toks)
        total = sum(cnt.values())
        if total == 0:
            continue
        # 取前 K
        top = cnt.most_common(TOP_K_PER_WEEK)
        weekly.append({
            "week": wk,
            "docs": int(len(g)),
            "total_tokens": int(total),
            "top_words": [{"token": t, "freq": int(f)} for t, f in top],
        })

    # 依週排序
    def week_sort_key(w):
        y, wnum = w["week"].split("-W")
        return (int(y), int(wnum))
    weekly.sort(key=week_sort_key)

    # 輸出 JSON + CSV
    json_path = os.path.join(ARTIFACT_DIR, "weekly_wordcloud.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(weekly, f, ensure_ascii=False, indent=2)
    print(f"[OK] 輸出 {json_path}")

    # 平鋪版 CSV（每週一列多欄：token_1, freq_1, token_2, freq_2, ...）
    flat = []
    for row in weekly:
        rec = {"week": row["week"], "docs": row["docs"], "total_tokens": row["total_tokens"]}
        for i, tw in enumerate(row["top_words"], start=1):
            rec[f"token_{i}"] = tw["token"]
            rec[f"freq_{i}"] = tw["freq"]
        flat.append(rec)
    out_csv = os.path.join(ARTIFACT_DIR, "weekly_wordcloud_topk.csv")
    pd.DataFrame(flat).to_csv(out_csv, index=False)
    print(f"[OK] 輸出 {out_csv}")

    # （可選）畫詞雲圖：不指定顏色，matplotlib 預設
    try:
        from wordcloud import WordCloud
        import matplotlib.pyplot as plt

        for row in weekly:
            wc_input = {tw["token"]: tw["freq"] for tw in row["top_words"]}
            if not wc_input:
                continue
            wc = WordCloud(width=1600, height=900, background_color="white")
            wc.generate_from_frequencies(wc_input)
            fig = plt.figure(figsize=(12, 7))
            plt.imshow(wc, interpolation="bilinear")
            plt.axis("off")
            plt.tight_layout(pad=0)
            fn = os.path.join(WC_DIR, f"wordcloud_{row['week']}.png")
            fig.savefig(fn, dpi=160)
            plt.close(fig)
        print(f"[OK] 詞雲 PNG 產出於 {WC_DIR}/")
    except Exception as e:
        print(f"[WARN] 略過畫圖（未安裝 wordcloud/matplotlib 或發生錯誤）：{e}")

    # 簡報摘要
    if weekly:
        print("\n[SUMMARY] 前 3 週預覽：")
        for row in weekly[:3]:
            sample = ", ".join([f"{tw['token']}({tw['freq']})" for tw in row["top_words"][:10]])
            print(f"- {row['week']}  docs={row['docs']}  top: {sample}")
    else:
        print("[INFO] 週資料不足（可能每週貼文太少），未產出。")

if __name__ == "__main__":
    main()
