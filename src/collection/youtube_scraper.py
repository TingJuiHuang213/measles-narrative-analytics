#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import os, sys, csv, logging, argparse, configparser, datetime, requests
from pathlib import Path
from urllib.parse import urlencode
from collections import OrderedDict

# --- env ---
try:
    from dotenv import load_dotenv
    load_dotenv()
except Exception:
    pass

API_KEY = os.getenv("YOUTUBE_API_KEY")
BASE_URL = "https://www.googleapis.com/youtube/v3"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)

class QuotaError(Exception): ...
def rfc3339(dt): return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

def http_get(endpoint, params):
    params = {**params, "key": API_KEY}
    url = f"{BASE_URL}/{endpoint}?{urlencode(params, doseq=True)}"
    r = requests.get(url, timeout=30)
    if r.status_code == 403 and "quotaExceeded" in r.text:
        raise QuotaError("YouTube API quota exceeded")
    r.raise_for_status()
    return r.json()

def read_cfg(path):
    cp = configparser.ConfigParser()
    with open(path, "r", encoding="utf-8") as f: cp.read_file(f)
    return cp

def search_video_ids(q, published_after, region, lang, order, safe_search, cap):
    ids, token = [], None
    while len(ids) < cap:
        p = {
            "part":"id","q":q,"type":"video","maxResults":50,
            "publishedAfter":published_after,"regionCode":region,
            "relevanceLanguage":lang,"order":order
        }
        if safe_search and safe_search.lower() != "none": p["safeSearch"]=safe_search
        if token: p["pageToken"]=token
        data = http_get("search", p)
        ids.extend([it["id"]["videoId"] for it in data.get("items",[]) if it["id"].get("videoId")])
        token = data.get("nextPageToken")
        if not token: break
    # 去重但保序
    return list(OrderedDict.fromkeys(ids))

def fetch_videos_meta(video_ids):
    meta = {}
    for i in range(0, len(video_ids), 50):
        batch = video_ids[i:i+50]
        data = http_get("videos", {
            "part":"snippet,statistics,contentDetails","id":",".join(batch),"maxResults":50
        })
        for it in data.get("items",[]):
            vid = it["id"]; sn=it.get("snippet",{}); st=it.get("statistics",{}); cd=it.get("contentDetails",{})
            meta[vid] = {
                "video_id":vid,
                "video_title":sn.get("title"),
                "video_description":sn.get("description"),
                "video_published_at":sn.get("publishedAt"),
                "channel_id":sn.get("channelId"),
                "channel_title":sn.get("channelTitle"),
                "tags":"|".join(sn.get("tags",[])) if sn.get("tags") else "",
                "duration":cd.get("duration"),
                "view_count":st.get("viewCount"),
                "like_count":st.get("likeCount"),
                "comment_count":st.get("commentCount"),
            }
    return meta

def iter_comments(video_id, limit):
    fetched, token = 0, None
    while fetched < limit:
        p = {"part":"snippet,replies","videoId":video_id,"maxResults":100,"order":"relevance","textFormat":"plainText"}
        if token: p["pageToken"]=token
        data = http_get("commentThreads", p)
        for it in data.get("items",[]):
            top = it["snippet"]["topLevelComment"]
            yield {
                "comment_id":top["id"], "parent_comment_id":"", "is_reply":0,
                "comment_text":top["snippet"].get("textDisplay"),
                "comment_like_count":top["snippet"].get("likeCount"),
                "comment_published_at":top["snippet"].get("publishedAt"),
                "comment_author":top["snippet"].get("authorDisplayName")
            }
            fetched += 1
            if fetched >= limit: return
            for rep in it.get("replies",{}).get("comments",[]):
                yield {
                    "comment_id":rep["id"], "parent_comment_id":top["id"], "is_reply":1,
                    "comment_text":rep["snippet"].get("textDisplay"),
                    "comment_like_count":rep["snippet"].get("likeCount"),
                    "comment_published_at":rep["snippet"].get("publishedAt"),
                    "comment_author":rep["snippet"].get("authorDisplayName")
                }
                fetched += 1
                if fetched >= limit: return
        token = data.get("nextPageToken")
        if not token: break

HEADER = [
    "platform","topic","query","region","language",
    "video_id","video_title","video_url","video_published_at",
    "channel_id","channel_title","tags","duration",
    "view_count","like_count","comment_count",
    "comment_id","parent_comment_id","is_reply","comment_text",
    "comment_like_count","comment_published_at","comment_author"
]

def main(cfg_path):
    if not API_KEY:
        logging.error("Missing YOUTUBE_API_KEY in .env"); return 2
    cfg = read_cfg(cfg_path)

    topic = cfg["core"].get("topic","measles")
    days_back = int(cfg["core"].get("days_back","365"))
    max_videos = int(cfg["core"].get("max_videos","200"))
    comments_per_video = int(cfg["core"].get("comments_per_video","100"))
    dedupe = cfg["core"].getboolean("dedupe", True)

    queries   = [s.strip() for s in cfg["youtube"].get("queries","measles").split(",") if s.strip()]
    regions   = [s.strip() for s in cfg["youtube"].get("regions","US").split(",") if s.strip()]
    languages = [s.strip() for s in cfg["youtube"].get("languages","en").split(",") if s.strip()]
    order = cfg["youtube"].get("order","relevance")
    safe = cfg["youtube"].get("safe_search","none")

    published_after = rfc3339(datetime.datetime.utcnow() - datetime.timedelta(days=days_back))
    out_csv = Path(f"youtube_{topic}_scrape.csv")

    logging.info(f"Output -> {out_csv.resolve()}")
    seen = set(); rows = 0

    with open(out_csv, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f); w.writerow(HEADER)

        for q in queries:
            for r in regions:
                for lang in languages:
                    logging.info(f"Search q='{q}' region={r} lang={lang}")
                    try:
                        ids = search_video_ids(q, published_after, r, lang, order, safe, max_videos)
                    except QuotaError:
                        logging.warning("Quota exceeded during search. Saving progress…"); return 1

                    if dedupe: ids = [v for v in ids if v not in seen]
                    seen.update(ids)
                    if not ids:
                        logging.info("No videos found for this slice."); continue

                    meta = fetch_videos_meta(ids)
                    for vid in ids:
                        m = meta.get(vid, {})
                        url = f"https://www.youtube.com/watch?v={vid}"
                        # 寫入每一則留言一列；若沒留言 API 會自動跳過
                        try:
                            wrote_any = False
                            for c in iter_comments(vid, comments_per_video):
                                w.writerow([
                                    "youtube", topic, q, r, lang,
                                    vid, m.get("video_title"), url, m.get("video_published_at"),
                                    m.get("channel_id"), m.get("channel_title"), m.get("tags"), m.get("duration"),
                                    m.get("view_count"), m.get("like_count"), m.get("comment_count"),
                                    c["comment_id"], c["parent_comment_id"], c["is_reply"], c["comment_text"],
                                    c["comment_like_count"], c["comment_published_at"], c["comment_author"]
                                ])
                                rows += 1; wrote_any = True
                            if not wrote_any:
                                # 至少寫一列只有影片資訊（無留言）
                                w.writerow([
                                    "youtube", topic, q, r, lang,
                                    vid, m.get("video_title"), url, m.get("video_published_at"),
                                    m.get("channel_id"), m.get("channel_title"), m.get("tags"), m.get("duration"),
                                    m.get("view_count"), m.get("like_count"), m.get("comment_count"),
                                    "", "", "", "", "", "", ""
                                ])
                                rows += 1
                        except QuotaError:
                            logging.warning("Quota exceeded while fetching comments. Saving progress…")
                            return 1
                        except Exception as e:
                            logging.exception(f"comments error for {vid}: {e}")
                            continue

    logging.info(f"Done. Rows written: {rows}")
    return 0

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", "-c", default="tmp_measles.ini")
    args = ap.parse_args()
    sys.exit(main(args.config))
