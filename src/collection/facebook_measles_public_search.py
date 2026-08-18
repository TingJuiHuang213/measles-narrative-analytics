import time
import pandas as pd
from tqdm import tqdm

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager


SEARCH_URL = "https://www.facebook.com/search/posts?q=measles"

SCROLL_TIMES = 15      # 抓多少就看這個，先來 15 次捲動
SCROLL_PAUSE = 2.0     # 每次捲動之後停一下，讓內容載入


def make_driver():
    opts = Options()
    # 用你本機的 Chrome 使用者資料（有空白的地方要跳脫）
    opts.add_argument(
        "--user-data-dir=/Users/huangtingrui/Library/Application\\ Support/Google/Chrome"
    )
    opts.add_argument("--profile-directory=Default")
    opts.add_argument("--start-maximized")

    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=opts,
    )
    return driver


def scrape_public_measles_posts():
    driver = make_driver()
    driver.get(SEARCH_URL)

    time.sleep(5)  # 讓第一批結果載入

    # 捲動多次，讓 FB 多載一點貼文
    for i in range(SCROLL_TIMES):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(SCROLL_PAUSE)

    posts = driver.find_elements(By.XPATH, "//div[@role='article']")
    print(f"Found {len(posts)} article blocks")

    rows = []

    for post in tqdm(posts):
        try:
            text = post.text.strip()
            if not text:
                continue

            # 嘗試抓一個看起來像「貼文連結」的 a tag
            link_el = None
            for a in post.find_elements(By.TAG_NAME, "a"):
                href = a.get_attribute("href") or ""
                if "/posts/" in href or "/groups/" in href:
                    link_el = a
                    break

            url = link_el.get_attribute("href") if link_el else None

            rows.append(
                {
                    "platform": "facebook",
                    "source_type": "search_public",
                    "source_name": None,     # 我們先不拆 page/group，之後再補
                    "post_id": None,         # 之後可由 URL 拆
                    "created_time": None,    # 需要進階 parsing 才拿得到，MVP 先空著
                    "text": text,
                    "link": url,
                }
            )
        except Exception:
            continue

    driver.quit()

    return rows


def main():
    rows = scrape_public_measles_posts()
    print(f"Collected {len(rows)} rows (before de-dup)")

    df = pd.DataFrame(rows)
    # 去掉完全一樣的 text（避免重複）
    if not df.empty:
        df = df.drop_duplicates(subset=["text"])

    out_path = "facebook/output/facebook_measles_public_sample.csv"
    df.to_csv(out_path, index=False)
    print(f"Saved {len(df)} unique rows to {out_path}")


if __name__ == "__main__":
    main()
