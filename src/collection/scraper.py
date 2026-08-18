#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import os
import re
import csv
import time
import json
import random
import urllib.parse
import urllib.request
import urllib.error
import configparser
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Tuple

import pandas as pd

# =========================================================
# 讀設定
# =========================================================
def load_config(path: str) -> dict:
    cfg = configparser.ConfigParser()
    cfg.read(path, encoding="utf-8")
    if "reddit" not in cfg:
        raise RuntimeError("config.ini 缺少 [reddit] 區塊")

    get = lambda k, d="": cfg["reddit"].get(k, d)

    subreddits_raw = get("subreddits", "").strip()
    if subreddits_raw:
        subreddits = [s.strip() for s in subreddits_raw.split(",") if s.strip()]
    else:
        subreddits = ["eldercare", "caregivers", "agingparents", "Alzheimers", "elderabuse"]

    keywords = [k.strip() for k in get("keywords", "").split(",") if k.strip()]
    if not keywords:
        # 允許空關鍵字 -> 抓整版 new；但若你要強制 keywords，改成 raise
        print("[WARN] keywords 為空，將僅依版面與時間窗抓取 new 貼文。")

    cfg_dict = {
        "subreddits": subreddits,
        "keywords": keywords,  # 可為空
        "max_results_per_query": int(get("max_results_per_query", "200")),
        "output_dir": get("output_dir", "output"),
        "min_delay": float(get("min_delay_seconds", "1.5")),
        "rand_delay": float(get("random_delay_seconds", "2.0")),
        "user_agent": get(
            "user_agent",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
        ),
        "timeout": int(get("timeout_ms", "60000")),
        "months_back": int(get("months_back", "12")),
        "max_comments_per_post": int(get("max_comments_per_post", "200")),
        "query_sort": get("query_sort", "new"),  # new/top/relevance
    }
    return cfg_dict

# =========================================================
# 工具
# =========================================================
def ensure_dir(path: str):
    os.makedirs(path, exist_ok=True)

def sleep_with_jitter(min_s: float, rand_s: float):
    time.sleep(min_s + random.random() * max(0.0, rand_s))

def safe_name(txt: str) -> str:
    t = txt.strip().lower().replace('"', "").replace("'", "")
    t = re.sub(r"\s+", "_", t)
    return re.sub(r"[^a-z0-9_]+", "", t) or "unknown"

# =========================================================
# Reddit 抓取（不用 API key）
# - 貼文列表：/r/<sub>/search.json 或 /r/<sub>/new.json
# - 單篇＋留言：<permalink>.json
# =========================================================
def http_get_json(url: str, ua: str, timeout_ms: int) -> dict:
    headers = {"User-Agent": ua, "Accept": "application/json, text/plain, */*"}
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout_ms / 1000.0) as resp:
        return json.loads(resp.read().decode("utf-8"))

def reddit_search(sub: str, query: str, limit: int, ua: str, timeout_ms: int,
                  min_delay: float, rand_delay: float, cutoff_ts: float,
                  sort: str = "new") -> List[Dict]:
    """
    搜尋或抓 new。回傳基本貼文資料（不含留言）。
    內建：遇到 429 會指數退避，直到成功或達到頁面終點。
    """
    headers = {"User-Agent": ua, "Accept": "application/json, text/plain, */*"}
    results: List[Dict] = []
    after = None
    per_page = 100

    # 指數退避設定
    base_backoff = 30.0    # 首次等 30 秒
    max_backoff  = 600.0   # 最多等到 10 分鐘
    backoff      = base_backoff

    while len(results) < limit:
        # 決定 URL（search 或 new）
        if query:
            q = query.strip()
            if " " in q and not (q.startswith('"') and q.endswith('"')):
                q = f'"{q}"'
            params = {
                "q": q, "sort": sort, "restrict_sr": "1", "include_over_18": "on",
                "limit": str(min(per_page, limit - len(results))), "t": "all"
            }
            if after: params["after"] = after
            url = f"https://www.reddit.com/r/{sub}/search.json?{urllib.parse.urlencode(params)}"
        else:
            params = {"limit": str(min(per_page, limit - len(results)))}
            if after: params["after"] = after
            url = f"https://www.reddit.com/r/{sub}/new.json?{urllib.parse.urlencode(params)}"

        # 帶退避的請求
        while True:
            try:
                data = http_get_json(url, ua, timeout_ms)
                backoff = base_backoff  # 成功重置
                break
            except urllib.error.HTTPError as he:
                if he.code == 429:
                    print(f"[WARN] 429 Too Many Requests /r/{sub} '{query or 'new'}'; cooldown {int(backoff)}s …")
                    time.sleep(backoff)
                    backoff = min(backoff * 2, max_backoff)
                    continue
                else:
                    print(f"[WARN] /r/{sub} '{query or 'new'}' HTTP {he.code}; partial return")
                    return results
            except Exception as e:
                print(f"[WARN] /r/{sub} '{query or 'new'}' 失敗：{e}; partial return")
                return results

        children = data.get("data", {}).get("children", [])
        if not children:
            break

        for ch in children:
            d = ch.get("data", {})
            created_utc = d.get("created_utc")
            if created_utc is None:
                continue
            # 時間窗過濾（按新到舊，遇到小於 cutoff 可直接結束）
            if float(created_utc) < cutoff_ts:
                return results

            results.append({
                "post_id": d.get("id"),
                "title": d.get("title"),
                "selftext": d.get("selftext"),
                "subreddit": d.get("subreddit"),
                "author": d.get("author"),
                "created_utc": d.get("created_utc"),
                "score": d.get("score"),
                "upvote_ratio": d.get("upvote_ratio"),
                "url": f"https://www.reddit.com{d.get('permalink','')}",
                "removed_by_category": d.get("removed_by_category"),
                "num_comments": d.get("num_comments"),
                "permalink": d.get("permalink"),
                "query": query or "",
                "query_type": "phrase" if (" " in (query or "")) else ("keyword" if query else "none"),
            })

        after = data.get("data", {}).get("after")
        if not after or len(results) >= limit:
            break
        sleep_with_jitter(min_delay, rand_delay)

    return results


def fetch_post_and_comments(permalink: str, ua: str, timeout_ms: int,
                            max_comments: int) -> Tuple[Dict, List[Dict]]:
    """
    讀取 <permalink>.json，補齊貼文欄位並抓取留言（扁平化一層）。
    內建：遇到 429 會指數退避，直到成功或放棄。
    """
    if not permalink:
        return {}, []
    url = f"https://www.reddit.com{permalink}.json"

    base_backoff = 30.0
    max_backoff  = 600.0
    backoff      = base_backoff

    while True:
        try:
            data = http_get_json(url, ua, timeout_ms)
            break
        except urllib.error.HTTPError as he:
            if he.code == 429:
                print(f"[WARN] 429 on post {url}; cooldown {int(backoff)}s …")
                time.sleep(backoff)
                backoff = min(backoff * 2, max_backoff)
                continue
            else:
                print(f"[WARN] 單篇抓取 HTTP {he.code} {url}")
                return {}, []
        except Exception as e:
            print(f"[WARN] 單篇抓取失敗 {url}: {e}")
            return {}, []

    post_js = (data[0].get("data", {}).get("children", []) or [{}])[0].get("data", {})
    post_patch = {}
    if post_js:
        post_patch = {
            "upvote_ratio": post_js.get("upvote_ratio"),
            "removed_by_category": post_js.get("removed_by_category"),
            "author": post_js.get("author") or "",
            "score": post_js.get("score"),
            "created_utc": post_js.get("created_utc"),
            "title": post_js.get("title") or "",
            "selftext": post_js.get("selftext") or "",
            "url": f"https://www.reddit.com{post_js.get('permalink','')}",
        }

    comments: List[Dict] = []
    def walk(nodes):
        nonlocal comments
        for n in nodes:
            kind = n.get("kind")
            d = n.get("data", {})
            if kind == "t1":
                comments.append({
                    "comment_id": d.get("id"),
                    "parent_post_id": d.get("link_id", "").replace("t3_", ""),
                    "body": d.get("body"),
                    "author": d.get("author"),
                    "created_utc": d.get("created_utc"),
                    "score": d.get("score"),
                    "url": f"https://www.reddit.com{d.get('permalink','')}",
                })
                if d.get("replies") and isinstance(d["replies"], dict):
                    walk(d["replies"].get("data", {}).get("children", []))
                if len(comments) >= max_comments:
                    return
            elif kind == "more":
                continue
        return

    comment_root = data[1].get("data", {}).get("children", [])
    walk(comment_root)
    if len(comments) > max_comments:
        comments = comments[:max_comments]
    return post_patch, comments


# =========================================================
# 主要流程
# =========================================================
POST_COLUMNS = [
    "post_id","title","selftext","subreddit","author","created_utc",
    "score","upvote_ratio","url","removed_by_category",
    "num_comments","query","query_type"
]
COMMENT_COLUMNS = [
    "comment_id","parent_post_id","body","author","created_utc","score","url"
]

def run(cfg_path: str = "config.ini"):
    cfg = load_config(cfg_path)

    subs = cfg["subreddits"]
    keywords = cfg["keywords"]
    limit = cfg["max_results_per_query"]
    out_dir = cfg["output_dir"]
    ua = cfg["user_agent"]
    timeout_ms = cfg["timeout"]
    min_delay = cfg["min_delay"]
    rand_delay = cfg["rand_delay"]
    months_back = cfg["months_back"]
    max_comments = cfg["max_comments_per_post"]
    sort = cfg["query_sort"]

    ensure_dir(out_dir)
    cutoff_ts = (datetime.now(timezone.utc) - timedelta(days=30*months_back)).timestamp()

    print(f"[INFO] Subreddits: {subs}")
    print(f"[INFO] Keywords: {keywords if keywords else '[none: use new feed]'}")
    print(f"[INFO] Time window: last {months_back} months (cutoff {datetime.fromtimestamp(cutoff_ts, tz=timezone.utc)})")

    all_posts: List[Dict] = []
    all_comments: List[Dict] = []

    queries = keywords if keywords else [""]
    for kw in queries:
        print(f"\n[INFO] === Query: {kw or '(none/new)'} ===")
        for sub in subs:
            print(f"[INFO] Searching /r/{sub} ...")
            base_rows = reddit_search(
                sub=sub, query=kw, limit=limit, ua=ua, timeout_ms=timeout_ms,
                min_delay=min_delay, rand_delay=rand_delay, cutoff_ts=cutoff_ts, sort=sort
            )
            print(f"[INFO]  -> 得到 {len(base_rows)} 篇")

            for r in base_rows:
                # 進入單篇補欄位與抓留言
                patch, comments = fetch_post_and_comments(
                    r.get("permalink",""), ua, timeout_ms, max_comments
                )
                r.update(patch)
                all_posts.append({k: r.get(k) for k in POST_COLUMNS})
                all_comments.extend(comments)

                # 輕度節流
                sleep_with_jitter(min_delay, rand_delay)

            # 版與版之間再休息一下
            sleep_with_jitter(min_delay, rand_delay)

    # === 輸出 ===
    posts_df = pd.DataFrame(all_posts, columns=POST_COLUMNS)
    comments_df = pd.DataFrame(all_comments, columns=COMMENT_COLUMNS)

    posts_path = os.path.join(out_dir, "posts.csv")
    comments_path = os.path.join(out_dir, "comments.csv")
    posts_df.to_csv(posts_path, index=False, quoting=csv.QUOTE_MINIMAL, encoding="utf-8")
    comments_df.to_csv(comments_path, index=False, quoting=csv.QUOTE_MINIMAL, encoding="utf-8")
    print(f"[OK] Saved posts -> {posts_path} ({len(posts_df)})")
    print(f"[OK] Saved comments -> {comments_path} ({len(comments_df)})")

    # quick stats
    quick_lines = []
    if not posts_df.empty and "subreddit" in posts_df.columns:
        sub_counts = posts_df["subreddit"].value_counts().to_dict()
        tmin = pd.to_datetime(posts_df["created_utc"], unit="s", errors="coerce").min()
        tmax = pd.to_datetime(posts_df["created_utc"], unit="s", errors="coerce").max()
        quick_lines.append(f"Posts: {len(posts_df)} | Date range: {tmin} -> {tmax}")
        quick_lines.append("By subreddit (top 20):")
        for k, v in sorted(sub_counts.items(), key=lambda x: -x[1])[:20]:
            quick_lines.append(f"  {k}: {v}")

    if not comments_df.empty:
        quick_lines.append(f"Comments: {len(comments_df)}")

    quick_path = os.path.join(out_dir, "quick_stats.txt")
    with open(quick_path, "w", encoding="utf-8") as f:
        f.write("\n".join(quick_lines))
    print(f"[OK] Wrote {quick_path}")

# =========================================================
# 入口
# =========================================================
if __name__ == "__main__":
    run("elderly_config.ini")
