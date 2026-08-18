# ✅ 整合版 scraper_main.py：同時處理 Reddit 和 YouTube 關鍵字

from dotenv import load_dotenv
import os
load_dotenv()

import configparser
import os
import time
from scraper import run as run_scraper  # Reddit
from youtube_scraper import main as run_youtube_scraper  # ✅ 新版名稱

print("⚡ 啟動 scraper_main.py")

config = configparser.ConfigParser()
config.read('current_config.ini')

# ===== Reddit =====
reddit_keywords_raw = config.get('ScraperSettings', 'keywords')
reddit_keywords = [k.strip() for k in reddit_keywords_raw.replace('\n', ',').split(',') if k.strip()]

for keyword in reddit_keywords:
    print(f'🔍 開始抓取 Reddit 關鍵字：{keyword}')
    output_csv = f"reddit_{keyword.replace(' ', '_')}_scrape.csv"

    if os.path.exists(output_csv):
        print(f"⚠️ 檔案 {output_csv} 已存在，跳過此關鍵字")
        continue

    config.set('ScraperSettings', 'output_csv', output_csv)
    with open('config_temp.ini', 'w') as temp_config:
        config.write(temp_config)

    run_scraper(cfg_path='tmp_eldercare_new.ini')
    print(f'✅ 已完成 Reddit 關鍵字：{keyword}\n')
    time.sleep(1)

# 清理暫存檔案
if os.path.exists('config_temp.ini'):
    os.remove('config_temp.ini')


# ===== YouTube =====
print("\n==============================")
print("🎥 開始執行 YouTube Scraper ...")
print("==============================\n")

try:
    yt_status = run_youtube_scraper("tmp_eldercare_new.ini")
    if yt_status == 0:
        print("\n✅ YouTube 抓取完成，結果已寫入 output/ 資料夾！")
    else:
        print(f"\n⚠️ YouTube 抓取中途停止（status={yt_status}），請稍後檢查 log。")
except Exception as e:
    print(f"\n❌ YouTube 抓取出錯：{e}")

print('✅ 全部 Reddit + YouTube 關鍵字處理完成！')
