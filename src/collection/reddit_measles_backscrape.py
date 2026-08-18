import os
import time
import datetime as dt
from typing import List, Dict

import pandas as pd
from dotenv import load_dotenv
from tqdm import tqdm
import praw


# ============
# 1. 初始化 Reddit API
# ============

load_dotenv()  # 會去讀你剛剛那個 .env

CLIENT_ID = os.getenv("REDDIT_CLIENT_ID")
CLIENT_SECRET = os.getenv("REDDIT_CLIENT_SECRET")
USER_AGENT = os.getenv("REDDIT_USER_AGENT")
USERNAME = os.getenv("REDDIT_USERNAME")
PASSWORD = os.getenv("REDDIT_PASSWORD")

reddit = praw.Reddit(
    client_id=CLIENT_ID,
    client_secret=CLIENT_SECRET,
    user_agent=USER_AGENT,
    username=USERNAME,
    password=PASSWORD,
)


# ============
# 2. 工具：以月份切時間區間
# ============

def month_ranges(start_date: dt.date, end_date: dt.date):
    current = dt.date(start_date.year, start_date.month, 1)

    while current <= end_date:
        start_dt = dt.datetime(current.year, current.month, 1)

        if current.month == 12:
            next_month = dt.datetime(current.year + 1, 1, 1)
        else:
            next_month = dt.datetime(current.year, current.month + 1, 1)

        end_dt = next_month - dt.timedelta(seconds=1)
        if end_dt.date() > end_date:
            end_dt = dt.datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59)

        yield start_dt, end_dt

        if current.month == 12:
            current = dt.date(current.year + 1, 1, 1)
        else:
            current = dt.date(current.year, current.month + 1, 1)


def to_unix(dt_obj: dt.datetime) -> int:
    return int(dt_obj.replace(tzinfo=dt.timezone.utc).timestamp())


# ============
# 3. 抓某個時間區間內的 measles 貼文
# ============

def fetch_measles_submissions(start_dt: dt.datetime, end_dt: dt.datetime) -> List[Dict]:
    start_ts = to_unix(start_dt)
    end_ts = to_unix(end_dt)

    query = f"measles AND timestamp:{start_ts}..{end_ts}"
    subreddit = reddit.subreddit("all")

    rows = []
    for submission in subreddit.search(
        query,
        syntax="cloudsearch",
        sort="new",
        limit=None,
    ):
        rows.append(
            {
                "id": submission.id,
                "created_utc": submission.created_utc,
                "created_iso": dt.datetime.fromtimestamp(
                    submission.created_utc, tz=dt.timezone.utc
                ).isoformat(),
                "subreddit": str(submission.subreddit),
                "author": str(submission.author) if submission.author else "[deleted]",
                "title": submission.title,
                "selftext": submission.selftext,
                "score": submission.score,
                "num_comments": submission.num_comments,
                "url": submission.url,
                "permalink": f"https://www.reddit.com{submission.permalink}",
            }
        )

    return rows


# ============
# 4. 主程式：從今年 5 月抓到今天
# ============

def main():
    today = dt.date.today()
    start_date = dt.date(today.year, 5, 1)  # 今年 5/1

    print(f"Back-scraping Reddit measles posts from {start_date} to {today}...")

    all_rows: List[Dict] = []

    for start_dt, end_dt in tqdm(list(month_ranges(start_date, today))):
        label = start_dt.strftime("%Y-%m")
        print(f"\n=== Scraping {label} ===")
        rows = fetch_measles_submissions(start_dt, end_dt)
        print(f"Month {label}: {len(rows)} posts")
        all_rows.extend(rows)
        time.sleep(2)  # 安全一點，避免被 rate limit

    df = pd.DataFrame(all_rows)

    if not df.empty:
        df = df.drop_duplicates(subset="id")
        df = df.sort_values("created_utc")

    os.makedirs("output", exist_ok=True)
    out_path = os.path.join("output", "reddit_measles_may_to_now.csv")
    df.to_csv(out_path, index=False)
    print(f"\nSaved {len(df)} rows to {out_path}")


if __name__ == "__main__":
    main()
